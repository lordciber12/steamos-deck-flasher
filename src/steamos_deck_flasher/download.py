"""Resumable download. https + host allow-list enforced on the URL and on every redirect."""
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Optional

from .urlpolicy import OFFICIAL, UrlPolicy

CHUNK = 256 * 1024


class DownloadError(Exception):
    pass


class DownloadCancelled(DownloadError):
    pass


@dataclass(frozen=True)
class Progress:
    done: int
    total: Optional[int]
    speed: float             # bytes/second, smoothed
    eta: Optional[float]     # seconds, None if unknown


class _PolicyRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, policy: UrlPolicy):
        self.policy = policy

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.policy.check(newurl)  # raises UrlNotAllowed before any connection
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url, headers, policy, timeout):
    opener = urllib.request.build_opener(_PolicyRedirect(policy))
    h = {"User-Agent": "steamos-deck-flasher"}
    h.update(headers)
    return opener.open(urllib.request.Request(url, headers=h), timeout=timeout)


def download(url: str, dest: str, *, policy: UrlPolicy = OFFICIAL,
             progress: Optional[Callable[[Progress], None]] = None,
             cancel: Optional[Callable[[], bool]] = None, timeout: float = 30.0,
             clock: Callable[[], float] = time.monotonic) -> str:
    """Download to `dest` (via dest + '.part', resuming with Range). Returns dest."""
    policy.check(url)
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0
    headers = {"Range": "bytes=%d-" % have} if have else {}
    try:
        resp = _open(url, headers, policy, timeout)
    except urllib.error.HTTPError as e:
        if e.code == 416 and have:
            m = re.match(r"bytes \*/(\d+)$", e.headers.get("Content-Range", ""))
            if m and int(m.group(1)) == have:  # already complete
                os.replace(part, dest)
                return dest
            os.remove(part)
            return download(url, dest, policy=policy, progress=progress, cancel=cancel,
                            timeout=timeout, clock=clock)
        raise DownloadError("HTTP %d" % e.code)
    except urllib.error.URLError as e:
        raise DownloadError("network error: %s" % e.reason)
    with resp:
        policy.check(resp.geturl())
        length = resp.headers.get("Content-Length")
        length = int(length) if length and length.isdigit() else None
        if resp.status == 206 and have:
            mode, done = "ab", have
            total = have + length if length is not None else None
        else:  # server ignored Range (200): start over
            mode, done = "wb", 0
            total = length
        start, base, last = clock(), done, clock()
        speed = 0.0
        with open(part, mode) as f:
            while True:
                if cancel and cancel():
                    raise DownloadCancelled("cancelled")
                try:
                    chunk = resp.read(CHUNK)
                except OSError as e:
                    raise DownloadError("read error: %s" % e)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                now = clock()
                inst = len(chunk) / max(now - last, 1e-9)
                speed = inst if speed == 0.0 else 0.8 * speed + 0.2 * inst
                last = now
                if progress:
                    eta = (total - done) / speed if total is not None and speed > 0 else None
                    progress(Progress(done, total, speed, eta))
    if total is not None and done != total:
        raise DownloadError("incomplete download (%d of %d bytes); run again to resume" % (done, total))
    os.replace(part, dest)
    return dest
