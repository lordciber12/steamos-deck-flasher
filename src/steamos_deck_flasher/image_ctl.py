"""Image-page logic with no GUI dependency: EULA gating, download/check worker, chip mapping."""
import os
import queue
import threading
from typing import Callable, List, Optional

from . import catalog, download as dl, imagefile, integrity
from .device_model import human_size
from .i18n import EULA_URL  # noqa: F401  (re-exported for the page)

LEVEL_KIND = {"ok": "green", "warn": "amber", "bad": "red", "info": "amber"}
LOCAL_SUFFIXES = (".img.bz2", ".img.zip", ".img")


def default_dest_dir() -> str:
    return os.path.join(os.path.expanduser("~"), "Downloads")


def default_resolver(family: str) -> str:
    """Newest official image URL for `family` (network; runs in the worker thread)."""
    best = catalog.newest_per_family(catalog.load_catalog().entries).get(family)
    if best is None:
        raise dl.DownloadError("no image found for family %s" % family)
    return best.url


def is_local_image(path: str) -> bool:
    return (path or "").lower().endswith(LOCAL_SUFFIXES)


def format_eta(seconds: Optional[float]) -> str:
    if seconds is None:
        return "?"
    s = int(max(0, seconds))
    return "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60) if s >= 3600 else "%d:%02d" % (s // 60, s % 60)


def speed_text(p: "dl.Progress") -> str:
    """Language-neutral 'speed / ETA' numbers, e.g. ('12 MB/s', '3:05')."""
    return human_size(int(p.speed)) + "/s", format_eta(p.eta)


def map_chips(result, user_hash: str, raw: bool = False) -> List["integrity.Chip"]:
    """Engine chips; a raw .img has no internal checksum, so it gets a 'readable' chip instead of 'intact'."""
    out = integrity.chips(result, user_hash or None)
    if raw and result.intact:
        out[0] = integrity.Chip("chip_raw_readable", "ok")
    return out


class ImageController:
    """Drives the WizardController from a worker thread via a queue. Call pump() from the GUI thread."""

    def __init__(self, wizard, downloader: Callable = dl.download, checker: Callable = integrity.check_archive,
                 resolver: Callable[[str], str] = default_resolver, dest_dir: Optional[str] = None):
        self.wizard, self.downloader, self.checker, self.resolver = wizard, downloader, checker, resolver
        self.dest_dir = dest_dir or default_dest_dir()
        self.q = queue.Queue()
        self.expected = ""
        self.result = None
        self.raw = False
        self.progress = None          # latest dl.Progress while downloading
        self.check_done = 0           # bytes decompressed so far during the check
        self.error_key = ""
        self._gen, self._cancel, self._thread = 0, threading.Event(), None

    # -- EULA / hash input ---------------------------------------------
    def set_eula(self, accepted: bool):
        self.wizard.accept_eula(accepted)

    @property
    def eula_accepted(self) -> bool:
        return self.wizard.state.eula_accepted

    def can_download(self) -> bool:
        return self.wizard.can_download()

    def set_expected(self, text: str):
        """Re-derive the chips from the last check; the hash is never re-computed."""
        self.expected = (text or "").strip()
        if self.result is not None and self.wizard.state.integrity in ("ok", "bad"):
            self.wizard.apply_integrity(self.result, map_chips(self.result, self.expected, self.raw))

    # -- actions --------------------------------------------------------
    def start_download(self) -> bool:
        if not self.can_download():          # EULA unticked (or no family / already running): nothing starts
            return False
        self.wizard.begin_download()
        self.error_key, self.progress, self.result = "", None, None
        gen = self._new_job()
        family = self.wizard.state.family
        self._spawn(self._download_job, gen, family)
        return True

    def use_local(self, path: str) -> bool:
        if not is_local_image(path):
            self.error_key = "err_unsupported_file"
            self.wizard.state.error = self.error_key
            self.wizard._changed()
            return False
        self.error_key, self.result = "", None
        self._cancel.set()                   # drop any running download
        self.wizard.set_local_image(path)
        self.wizard.integrity_checking()
        self._spawn(self._check_job, self._new_job(), path)
        return True

    def cancel(self):
        if self.wizard.state.download_state == "running":
            self._cancel.set()

    def _new_job(self) -> int:
        self._gen += 1
        self._cancel = threading.Event()
        self.check_done = 0
        return self._gen

    def _spawn(self, fn, gen, arg):
        self._thread = threading.Thread(target=fn, args=(gen, self._cancel, arg), daemon=True)
        self._thread.start()

    def wait(self, timeout: float = 10.0):
        """Join the worker (tests)."""
        if self._thread is not None:
            self._thread.join(timeout)

    # -- worker threads (no wizard access here) ----------------------------
    def _download_job(self, gen, cancel, family):
        try:
            url = self.resolver(family)
            dest = os.path.join(self.dest_dir, os.path.basename(url.split("?")[0]) or "image.img.bz2")
            os.makedirs(self.dest_dir, exist_ok=True)
            path = self.downloader(url, dest, progress=lambda p: self.q.put((gen, "progress", p)),
                                   cancel=cancel.is_set)
            self.q.put((gen, "downloaded", path))
        except dl.DownloadCancelled:
            self.q.put((gen, "cancelled", None))
            return
        except Exception as exc:              # network, URL policy, disk: all end as a visible failure
            self.q.put((gen, "failed", str(exc)))
            return
        self._check_job(gen, cancel, path)

    def _check_job(self, gen, cancel, path):
        try:
            res = self.checker(path, progress=lambda n: self.q.put((gen, "checking", n)))
        except Exception as exc:
            res = integrity.ArchiveResult(False, error=str(exc))
        self.q.put((gen, "checked", (path, res)))

    # -- GUI thread --------------------------------------------------------
    def pump(self) -> int:
        """Apply queued worker messages to the wizard. Returns how many were applied (stale ones are dropped)."""
        n, wz = 0, self.wizard
        while True:
            try:
                gen, kind, data = self.q.get_nowait()
            except queue.Empty:
                return n
            if gen != self._gen:
                continue
            n += 1
            if kind == "progress":
                self.progress = data
                wz.download_progress(data.done, data.total or 0)
            elif kind == "downloaded":
                wz.download_finished(data)
                wz.integrity_checking()
            elif kind == "checking":
                self.check_done = data
                wz._changed()
            elif kind == "checked":
                path, res = data
                self.result, self.raw = res, imagefile_raw(path)
                wz.apply_integrity(res, map_chips(res, self.expected, self.raw))
            elif kind == "cancelled":
                self.progress = None
                wz.download_cancelled()
            elif kind == "failed":
                wz.download_failed(data)

    # -- view model ----------------------------------------------------------
    def chip_view(self):
        """[(i18n key, colour kind)] for the chips currently shown."""
        return [(c.key, LEVEL_KIND[c.level]) for c in self.wizard.state.chips]


def imagefile_raw(path: str) -> bool:
    try:
        return imagefile.detect_format(path) == "raw"
    except imagefile.ImageFormatError:
        return False
