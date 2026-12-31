"""Raw write of a decompressed image to a file-like target, plus read-back verification."""
import hashlib
import hmac
import io
import os
from dataclasses import dataclass
from typing import BinaryIO, Callable, Optional

BLOCK = 4 * 1024 * 1024
SECTOR = 512


class WriteError(Exception):
    pass


class WriteCancelled(WriteError):
    pass


@dataclass(frozen=True)
class WriteResult:
    bytes_written: int   # image bytes (excluding zero padding to sector size)
    sha256: str


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    sha256: str
    bytes_read: int


def _read_full(src: BinaryIO, n: int) -> bytes:
    parts, got = [], 0
    while got < n:
        b = src.read(n - got)
        if not b:
            break
        parts.append(b)
        got += len(b)
    return b"".join(parts)


def _write_all(dst: BinaryIO, data: bytes) -> None:
    view, off = memoryview(data), 0
    while off < len(view):
        n = dst.write(view[off:])
        if n is None:       # buffered writers return None-free ints; raw may return None on EAGAIN
            raise WriteError("target did not accept data")
        if n == 0:
            raise WriteError("target accepted 0 bytes (device full or gone)")
        off += n


def _fsync(f: BinaryIO) -> None:
    f.flush()
    try:
        os.fsync(f.fileno())
    except (AttributeError, io.UnsupportedOperation):
        pass  # in-memory target


def write_stream(src: BinaryIO, dst: BinaryIO, *, limit: Optional[int] = None,
                 block: int = BLOCK, align: int = SECTOR,
                 progress: Optional[Callable[[int], None]] = None,
                 cancel: Optional[Callable[[], bool]] = None) -> WriteResult:
    """Copy src to dst from offset 0 in fixed blocks; pad the tail to `align`; fsync at the end."""
    if block % align:
        raise ValueError("block must be a multiple of align")
    h, total = hashlib.sha256(), 0
    dst.seek(0)
    while True:
        if cancel and cancel():
            raise WriteCancelled("cancelled; the target is partially written")
        chunk = _read_full(src, block)
        if not chunk:
            break
        total += len(chunk)
        if limit is not None and total > limit:
            raise WriteError("image is larger than the target device")
        h.update(chunk)
        if len(chunk) % align:
            chunk += b"\0" * (align - len(chunk) % align)
        _write_all(dst, chunk)
        if progress:
            progress(total)
    _fsync(dst)
    return WriteResult(total, h.hexdigest())


def verify_readback(dev: BinaryIO, length: int, expected_sha256: str, *, block: int = BLOCK,
                    align: int = SECTOR,
                    progress: Optional[Callable[[int], None]] = None,
                    cancel: Optional[Callable[[], bool]] = None) -> VerifyResult:
    """Re-read `length` bytes from the target and compare SHA-256 with what was written."""
    h, done = hashlib.sha256(), 0
    dev.seek(0)
    while done < length:
        if cancel and cancel():
            raise WriteCancelled("cancelled during verification")
        want = min(block, length - done)
        padded = want + (-want % align)   # raw devices need sector-aligned reads
        data = _read_full(dev, padded)
        if len(data) < want:
            return VerifyResult(False, h.hexdigest(), done + len(data))
        h.update(data[:want])
        done += want
        if progress:
            progress(done)
    digest = h.hexdigest()
    ok = hmac.compare_digest(digest.encode(), (expected_sha256 or "").lower().encode())
    return VerifyResult(ok, digest, done)
