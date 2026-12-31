"""Open the decompressed image stream from a .img.bz2 / .img.zip archive or a raw .img file."""
import bz2
import contextlib
import zipfile
from typing import BinaryIO, Iterator

CHUNK = 4 * 1024 * 1024


class ImageFormatError(Exception):
    pass


def detect_format(path: str) -> str:
    low = path.lower()
    if low.endswith(".bz2"):
        return "bz2"
    if low.endswith(".zip"):
        return "zip"
    if low.endswith(".img"):
        return "raw"
    raise ImageFormatError("unsupported image type (expected .img.bz2, .img.zip or .img)")


@contextlib.contextmanager
def open_image(path: str, fmt: str = "") -> Iterator[BinaryIO]:
    """Yield a readable stream of the raw disk image. Corruption raises OSError/EOFError/BadZipFile."""
    fmt = fmt or detect_format(path)
    if fmt == "bz2":
        with bz2.open(path, "rb") as f:
            yield f
    elif fmt == "zip":
        with zipfile.ZipFile(path) as z:
            imgs = [i for i in z.infolist() if i.filename.lower().endswith(".img") and not i.is_dir()]
            if len(imgs) != 1:
                raise ImageFormatError("zip must contain exactly one .img file")
            with z.open(imgs[0]) as f:
                yield f
    elif fmt == "raw":
        with open(path, "rb") as f:
            yield f
    else:
        raise ImageFormatError("unknown format: %s" % fmt)
