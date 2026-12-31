"""Minimal pure-Python PNG encoder (RGBA, 8-bit, stdlib only)."""
import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(kind: bytes, data: bytes) -> bytes:
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def png_bytes(width: int, height: int, rgba: bytes) -> bytes:
    """Encode width*height*4 bytes of RGBA pixels as a PNG file."""
    if width < 1 or height < 1 or len(rgba) != width * height * 4:
        raise ValueError("pixel buffer does not match %dx%d RGBA" % (width, height))
    stride = width * 4
    raw = b"".join(b"\x00" + rgba[y * stride:(y + 1) * stride] for y in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return SIGNATURE + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b"")
