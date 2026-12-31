import hashlib
import io
import os
import tempfile
import unittest

from steamos_deck_flasher import writer as W

DATA = os.urandom(10 * 512 + 100)  # not sector aligned


class Trickle(io.BytesIO):
    """Returns tiny reads, like a decompressor might."""
    def read(self, n=-1):
        return super().read(min(n, 7) if n and n > 0 else n)


class ShortWrite(io.BytesIO):
    def write(self, b):
        return super().write(bytes(b[:100])) if len(b) > 100 else super().write(b)


class WriteTests(unittest.TestCase):
    def test_roundtrip_and_hash(self):
        dst = io.BytesIO()
        r = W.write_stream(io.BytesIO(DATA), dst, block=1024)
        self.assertEqual(r.bytes_written, len(DATA))
        self.assertEqual(r.sha256, hashlib.sha256(DATA).hexdigest())
        out = dst.getvalue()
        self.assertEqual(out[:len(DATA)], DATA)
        self.assertEqual(len(out) % 512, 0)
        self.assertEqual(set(out[len(DATA):]), {0})

    def test_trickling_source_and_short_writes(self):
        dst = ShortWrite()
        r = W.write_stream(Trickle(DATA), dst, block=1024)
        self.assertEqual(dst.getvalue()[:len(DATA)], DATA)
        self.assertEqual(r.sha256, hashlib.sha256(DATA).hexdigest())

    def test_fixed_block_size(self):
        sizes = []

        class Rec(io.BytesIO):
            def write(self, b):
                sizes.append(len(b))
                return super().write(b)
        W.write_stream(io.BytesIO(DATA), Rec(), block=1024)
        self.assertEqual(sizes[:-1], [1024] * 5)
        self.assertEqual(sizes[-1] % 512, 0)

    def test_progress(self):
        seen = []
        W.write_stream(io.BytesIO(DATA), io.BytesIO(), block=1024, progress=seen.append)
        self.assertEqual(seen[-1], len(DATA))
        self.assertEqual(seen, sorted(seen))

    def test_cancel(self):
        n = []
        with self.assertRaises(W.WriteCancelled):
            W.write_stream(io.BytesIO(DATA), io.BytesIO(), block=1024,
                           cancel=lambda: n.append(1) or len(n) > 2)

    def test_limit(self):
        with self.assertRaises(W.WriteError):
            W.write_stream(io.BytesIO(DATA), io.BytesIO(), limit=100)

    def test_zero_accept_fails(self):
        class Dead(io.BytesIO):
            def write(self, b):
                return 0
        with self.assertRaises(W.WriteError):
            W.write_stream(io.BytesIO(DATA), Dead())

    def test_bad_block(self):
        with self.assertRaises(ValueError):
            W.write_stream(io.BytesIO(DATA), io.BytesIO(), block=1000)

    def test_real_file_fsync(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "dev.bin")
            with open(p, "wb") as f:
                f.truncate(len(DATA) + 4096)
            with open(p, "r+b", buffering=0) as f:
                r = W.write_stream(io.BytesIO(DATA), f, block=2048)
                v = W.verify_readback(f, r.bytes_written, r.sha256, block=2048)
            self.assertTrue(v.ok)
            self.assertEqual(os.path.getsize(p), len(DATA) + 4096)


class VerifyTests(unittest.TestCase):
    def written(self):
        dst = io.BytesIO()
        r = W.write_stream(io.BytesIO(DATA), dst, block=1024)
        return dst, r

    def test_ok(self):
        dst, r = self.written()
        v = W.verify_readback(dst, r.bytes_written, r.sha256, block=1024)
        self.assertTrue(v.ok)
        self.assertEqual(v.bytes_read, len(DATA))

    def test_detects_flipped_byte(self):
        dst, r = self.written()
        buf = bytearray(dst.getvalue())
        buf[3000] ^= 1
        v = W.verify_readback(io.BytesIO(bytes(buf)), r.bytes_written, r.sha256, block=1024)
        self.assertFalse(v.ok)
        self.assertNotEqual(v.sha256, r.sha256)

    def test_detects_short_device(self):
        dst, r = self.written()
        v = W.verify_readback(io.BytesIO(dst.getvalue()[:2000]), r.bytes_written, r.sha256, block=1024)
        self.assertFalse(v.ok)

    def test_wrong_expected_hash(self):
        dst, r = self.written()
        self.assertFalse(W.verify_readback(dst, r.bytes_written, "0" * 64).ok)

    def test_padding_beyond_length_ignored(self):
        dst, r = self.written()
        buf = bytearray(dst.getvalue())
        buf[-1] = 0xAA  # inside the padding, not image data
        self.assertTrue(W.verify_readback(io.BytesIO(bytes(buf)), r.bytes_written, r.sha256).ok)

    def test_verify_cancel_and_progress(self):
        dst, r = self.written()
        seen = []
        W.verify_readback(dst, r.bytes_written, r.sha256, block=1024, progress=seen.append)
        self.assertEqual(seen[-1], len(DATA))
        with self.assertRaises(W.WriteCancelled):
            W.verify_readback(dst, r.bytes_written, r.sha256, cancel=lambda: True)


if __name__ == "__main__":
    unittest.main()
