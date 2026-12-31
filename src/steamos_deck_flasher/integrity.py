"""Integrity checks. Honest scope: detects corruption; Valve publishes no hash to compare."""
import hashlib
import hmac
import re
import zipfile
from dataclasses import dataclass
from typing import Callable, List, Optional

from .imagefile import CHUNK, ImageFormatError, detect_format, open_image

_HEX64 = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class ArchiveResult:
    intact: bool
    archive_sha256: str = ""
    image_sha256: str = ""
    image_size: int = 0
    error: str = ""


@dataclass(frozen=True)
class Chip:
    key: str      # i18n key
    level: str    # ok / bad / warn / info


def sha256_file(path: str, progress: Optional[Callable[[int], None]] = None) -> str:
    h, n = hashlib.sha256(), 0
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
            n += len(b)
            if progress:
                progress(n)
    return h.hexdigest()


def check_archive(path: str, fmt: str = "",
                  progress: Optional[Callable[[int], None]] = None) -> ArchiveResult:
    """Fully decompress (bz2 CRC / zip CRC are checked by the decoders) and hash both forms."""
    try:
        fmt = fmt or detect_format(path)
        archive_sha = sha256_file(path)
        h, size = hashlib.sha256(), 0
        with open_image(path, fmt) as s:
            for b in iter(lambda: s.read(CHUNK), b""):
                h.update(b)
                size += len(b)
                if progress:
                    progress(size)
        if size == 0:
            return ArchiveResult(False, archive_sha, error="archive contains no data")
        if fmt == "zip":
            with zipfile.ZipFile(path) as z:
                bad = z.testzip()
                if bad:
                    return ArchiveResult(False, archive_sha, error="CRC error in %s" % bad)
        return ArchiveResult(True, archive_sha, h.hexdigest(), size)
    except (OSError, EOFError, ValueError, zipfile.BadZipFile, ImageFormatError) as exc:
        return ArchiveResult(False, error="%s: %s" % (type(exc).__name__, exc))


def normalize_hash(text: str) -> Optional[str]:
    t = (text or "").strip().lower()
    if t.startswith("sha256:"):
        t = t[7:].strip()
    t = t.split()[0] if t.split() else ""  # tolerate "<hash>  filename" lines
    return t if _HEX64.match(t) else None


def compare_hash(expected: str, actual: str) -> bool:
    """Constant-time comparison; invalid expected input never matches."""
    e, a = normalize_hash(expected), normalize_hash(actual)
    if e is None or a is None:
        return False
    return hmac.compare_digest(e.encode(), a.encode())


def matches_user_hash(result: ArchiveResult, expected: str) -> Optional[str]:
    """Return 'archive' or 'image' if the supplied hash matches that form, else None."""
    if compare_hash(expected, result.archive_sha256):
        return "archive"
    if compare_hash(expected, result.image_sha256):
        return "image"
    return None


def chips(result: ArchiveResult, user_hash: Optional[str] = None) -> List[Chip]:
    """Status chips. The 'no Valve hash' chip is always present: we never claim authenticity."""
    out = [Chip("chip_archive_intact", "ok") if result.intact
           else Chip("chip_archive_damaged", "bad")]
    if user_hash:
        if normalize_hash(user_hash) is None:
            out.append(Chip("chip_user_hash_invalid", "bad"))
        elif matches_user_hash(result, user_hash):
            out.append(Chip("chip_user_hash_match", "ok"))
        else:
            out.append(Chip("chip_user_hash_mismatch", "bad"))
    out.append(Chip("chip_no_valve_hash", "warn"))
    return out
