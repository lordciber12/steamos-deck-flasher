"""Parse Valve's official recovery-image directory index and pick the newest image."""
import re
import urllib.request
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from .urlpolicy import OFFICIAL, OFFICIAL_HOST, UrlPolicy

INDEX_URL = "https://%s/recovery/" % OFFICIAL_HOST
LATEST_DECK_URL = INDEX_URL + "steamdeck-repair-latest.img.bz2"
FAMILIES = ("deck", "machine", "frame")
_PREFIX = {"steamdeck": "deck", "steammachine": "machine", "steamframe": "frame"}

_NAME = re.compile(
    r"^(steamdeck|steammachine|steamframe)-(?:(oobe)-)?(repair|recovery)-"
    r"(\d{8})(?:\.(\d+))?(?:-(\d+(?:\.\d+)*))?\.img\.(bz2|zip)$"
)
_ROW = re.compile(r'<a\s+href="([^"?#/][^"?#]*)"[^>]*>[^<]*</a>([^\n<]*)', re.I)
_SIZE = re.compile(r"\s(\d+(?:\.\d+)?)\s*([KMGT]?)(?:i?B)?\s*$", re.I)
_MULT = {"": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3, "T": 1024 ** 4}


@dataclass(frozen=True)
class Entry:
    name: str
    url: str
    family: str          # deck / machine / frame
    kind: str            # repair / recovery
    oobe: bool
    build_date: str      # YYYYMMDD
    build: int
    version: Tuple[int, ...]   # SteamOS version, e.g. (3, 8, 14)
    fmt: str             # bz2 / zip
    size: Optional[int] = None  # compressed bytes if the index shows it
    stale: bool = False  # True for the pinned fallback

    def sort_key(self):
        return (self.build_date, self.build, self.version, self.oobe)


def parse_name(name: str, base: str = INDEX_URL) -> Optional[Entry]:
    m = _NAME.match(name)
    if not m:
        return None
    prefix, oobe, kind, date, build, ver, fmt = m.groups()
    version = tuple(int(x) for x in ver.split(".")) if ver else ()
    return Entry(name, base + name, _PREFIX[prefix], kind, bool(oobe), date,
                 int(build or 0), version, fmt)


def _parse_size(tail: str) -> Optional[int]:
    m = _SIZE.search(" " + tail)
    if not m:
        return None
    return int(float(m.group(1)) * _MULT[m.group(2).upper()])


def parse_index(html: str, base: str = INDEX_URL,
                policy: UrlPolicy = OFFICIAL) -> List[Entry]:
    """Return every recognised image in the index (unknown links are ignored)."""
    policy.check(base)
    out = []
    for href, tail in _ROW.findall(html):
        e = parse_name(href, base)
        if e is None:
            continue
        out.append(_with_size(e, _parse_size(tail)))
    return out


def _with_size(e: Entry, size: Optional[int]) -> Entry:
    return Entry(e.name, e.url, e.family, e.kind, e.oobe, e.build_date, e.build,
                 e.version, e.fmt, size, e.stale)


def newest_per_family(entries: List[Entry], fmt: str = "bz2") -> Dict[str, Entry]:
    """Newest entry per family; the preferred format wins ties and is preferred overall."""
    best = {}  # type: Dict[str, Entry]
    for e in entries:
        cur = best.get(e.family)
        if cur is None or (e.sort_key(), e.fmt == fmt) > (cur.sort_key(), cur.fmt == fmt):
            best[e.family] = e
    return best


# Pinned fallback: used only when the live index cannot be read. May be stale.
_FALLBACK_NAME = "steamdeck-oobe-repair-20260707.10-3.8.14.img.bz2"


def fallback_entries() -> List[Entry]:
    e = parse_name(_FALLBACK_NAME)
    assert e is not None
    return [Entry(e.name, e.url, e.family, e.kind, e.oobe, e.build_date, e.build,
                  e.version, e.fmt, None, True)]


@dataclass(frozen=True)
class Catalog:
    entries: List[Entry]
    source: str  # "live" or "fallback"
    warning: str = ""

    @property
    def stale(self) -> bool:
        return self.source != "live"


def _http_fetch(url: str) -> str:
    OFFICIAL.check(url)
    req = urllib.request.Request(url, headers={"User-Agent": "steamos-deck-flasher"})
    with urllib.request.urlopen(req, timeout=20) as r:
        OFFICIAL.check(r.geturl())
        return r.read(4 * 1024 * 1024).decode("utf-8", "replace")


def load_catalog(fetch: Optional[Callable[[str], str]] = None,
                 offline: bool = False) -> Catalog:
    """Live index when possible; otherwise the pinned fallback (flagged stale)."""
    if offline:
        return Catalog(fallback_entries(), "fallback", "offline mode")
    try:
        entries = parse_index((fetch or _http_fetch)(INDEX_URL))
        if entries:
            return Catalog(entries, "live")
        return Catalog(fallback_entries(), "fallback", "index had no recognisable images")
    except Exception as exc:  # network, TLS, parse: all fall back, visibly
        return Catalog(fallback_entries(), "fallback", "could not read index: %s" % exc)
