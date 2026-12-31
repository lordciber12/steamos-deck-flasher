import os
import struct
import unittest
import zlib

from steamos_deck_flasher.gui import icon, pngwriter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def parse_png(data):
    """Return (width, height, pixels_rgba) after checking signature, every chunk CRC and layout."""
    assert data[:8] == pngwriter.SIGNATURE, "bad signature"
    pos, chunks = 8, []
    while pos < len(data):
        (n,) = struct.unpack(">I", data[pos:pos + 4])
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + n]
        (crc,) = struct.unpack(">I", data[pos + 8 + n:pos + 12 + n])
        assert crc == zlib.crc32(kind + body) & 0xFFFFFFFF, "bad CRC in " + kind.decode()
        chunks.append((kind, body))
        pos += 12 + n
    assert [k for k, _ in chunks][0] == b"IHDR" and chunks[-1][0] == b"IEND"
    w, h, depth, ctype = struct.unpack(">IIBB", chunks[0][1][:10])
    assert (depth, ctype) == (8, 6)
    raw = zlib.decompress(b"".join(b for k, b in chunks if k == b"IDAT"))
    assert len(raw) == h * (1 + 4 * w)
    return w, h, raw


class PngWriterTests(unittest.TestCase):
    def test_valid_png(self):
        px = bytes([255, 0, 0, 255, 0, 255, 0, 128] * 2)        # 2x2
        w, h, raw = parse_png(pngwriter.png_bytes(2, 2, px))
        self.assertEqual((w, h), (2, 2))
        self.assertEqual(raw[1:9], px[:8])

    def test_rejects_bad_buffer(self):
        with self.assertRaises(ValueError):
            pngwriter.png_bytes(2, 2, b"\0" * 5)
        with self.assertRaises(ValueError):
            pngwriter.png_bytes(0, 1, b"")


class LogoTests(unittest.TestCase):
    def test_runtime_icon(self):
        w, h, raw = parse_png(icon.icon_png(32))
        self.assertEqual((w, h), (32, 32))
        corner, centre = raw[1:5], raw[1 + 4 * 32 * 16 + 4 * 16:][:4]   # first pixel / middle row pixel
        self.assertEqual(corner[3], 0)                                   # rounded tile: transparent corner
        self.assertEqual(centre[3], 255)

    def test_asset_png_valid_and_in_sync(self):
        with open(os.path.join(ROOT, "assets", "logo.png"), "rb") as fh:
            data = fh.read()
        self.assertEqual(parse_png(data)[:2], (256, 256))
        self.assertEqual(data, icon.icon_png(256), "run tools/make_logo.py to refresh assets/logo.png")

    def test_svg_asset(self):
        with open(os.path.join(ROOT, "assets", "logo.svg"), encoding="utf-8") as fh:
            svg = fh.read()
        for needle in ("#0b1220", "#1a9fff", "#19d3c5", "<svg"):
            self.assertIn(needle, svg)


if __name__ == "__main__":
    unittest.main()
