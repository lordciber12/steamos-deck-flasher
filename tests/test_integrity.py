import bz2
import hashlib
import os
import tempfile
import unittest
import zipfile

from steamos_deck_flasher import integrity as I

def rd(p):
    with open(p, "rb") as f:
        return f.read()


def wr(p, b):
    with open(p, "wb") as f:
        f.write(b)


IMG = os.urandom(70000) + b"\0" * 50000


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        self.bz = os.path.join(self.d, "a.img.bz2")
        with open(self.bz, "wb") as f:
            f.write(bz2.compress(IMG))
        self.zp = os.path.join(self.d, "a.img.zip")
        with zipfile.ZipFile(self.zp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("steamdeck-repair.img", IMG)

    def tearDown(self):
        self.tmp.cleanup()


class ArchiveTests(Base):
    def test_bz2_ok(self):
        r = I.check_archive(self.bz)
        self.assertTrue(r.intact)
        self.assertEqual(r.image_sha256, hashlib.sha256(IMG).hexdigest())
        self.assertEqual(r.archive_sha256, I.sha256_file(self.bz))
        self.assertEqual(r.image_size, len(IMG))

    def test_zip_ok(self):
        r = I.check_archive(self.zp)
        self.assertTrue(r.intact)
        self.assertEqual(r.image_sha256, hashlib.sha256(IMG).hexdigest())

    def test_bz2_truncated(self):
        p = os.path.join(self.d, "t.img.bz2")
        data = rd(self.bz)
        wr(p, data[:len(data) // 2])
        r = I.check_archive(p)
        self.assertFalse(r.intact)
        self.assertTrue(r.error)

    def test_bz2_bitflip(self):
        data = bytearray(rd(self.bz))
        data[len(data) // 2] ^= 0xFF
        p = os.path.join(self.d, "f.img.bz2")
        wr(p, bytes(data))
        self.assertFalse(I.check_archive(p).intact)

    def test_zip_corrupt(self):
        data = bytearray(rd(self.zp))
        data[60] ^= 0xFF
        p = os.path.join(self.d, "f.img.zip")
        wr(p, bytes(data))
        self.assertFalse(I.check_archive(p).intact)

    def test_not_an_archive(self):
        p = os.path.join(self.d, "x.img.bz2")
        wr(p, b"hello")
        self.assertFalse(I.check_archive(p).intact)

    def test_missing_file(self):
        self.assertFalse(I.check_archive(os.path.join(self.d, "no.img.bz2")).intact)

    def test_unsupported_extension(self):
        r = I.check_archive(os.path.join(self.d, "x.tar.gz"))
        self.assertFalse(r.intact)

    def test_zip_without_img(self):
        p = os.path.join(self.d, "n.img.zip")
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("readme.txt", "x")
        self.assertFalse(I.check_archive(p).intact)

    def test_empty_bz2(self):
        p = os.path.join(self.d, "e.img.bz2")
        wr(p, bz2.compress(b""))
        self.assertFalse(I.check_archive(p).intact)

    def test_progress(self):
        seen = []
        I.check_archive(self.bz, progress=seen.append)
        self.assertEqual(seen[-1], len(IMG))


class HashTests(unittest.TestCase):
    H = hashlib.sha256(b"x").hexdigest()

    def test_normalize(self):
        self.assertEqual(I.normalize_hash(self.H.upper()), self.H)
        self.assertEqual(I.normalize_hash("  sha256:" + self.H), self.H)
        self.assertEqual(I.normalize_hash(self.H + "  file.img.bz2\n"), self.H)
        for bad in ("", "abc", "z" * 64, self.H[:-1], self.H + "0", None):
            self.assertIsNone(I.normalize_hash(bad))

    def test_compare(self):
        self.assertTrue(I.compare_hash(self.H.upper(), self.H))
        self.assertFalse(I.compare_hash(self.H, hashlib.sha256(b"y").hexdigest()))
        self.assertFalse(I.compare_hash("", ""))
        self.assertFalse(I.compare_hash("bogus", "bogus"))

    def test_uses_constant_time_compare(self):
        import unittest.mock as m
        with m.patch("steamos_deck_flasher.integrity.hmac.compare_digest", return_value=True) as cd:
            I.compare_hash(self.H, self.H)
        self.assertTrue(cd.called)


class ChipTests(Base):
    def keys(self, cs):
        return [c.key for c in cs]

    def test_no_user_hash(self):
        r = I.check_archive(self.bz)
        cs = I.chips(r)
        self.assertEqual(self.keys(cs), ["chip_archive_intact", "chip_no_valve_hash"])
        self.assertEqual(cs[-1].level, "warn")

    def test_user_hash_match_archive_and_image(self):
        r = I.check_archive(self.bz)
        self.assertEqual(I.matches_user_hash(r, r.archive_sha256), "archive")
        self.assertEqual(I.matches_user_hash(r, r.image_sha256), "image")
        self.assertIn("chip_user_hash_match", self.keys(I.chips(r, r.image_sha256)))

    def test_user_hash_mismatch_and_invalid(self):
        r = I.check_archive(self.bz)
        self.assertIn("chip_user_hash_mismatch", self.keys(I.chips(r, "0" * 64)))
        self.assertIn("chip_user_hash_invalid", self.keys(I.chips(r, "nothex")))

    def test_damaged(self):
        r = I.ArchiveResult(False, error="boom")
        self.assertEqual(I.chips(r)[0].key, "chip_archive_damaged")

    def test_valve_chip_always_present(self):
        r = I.check_archive(self.bz)
        for uh in (None, r.archive_sha256, "0" * 64):
            self.assertIn("chip_no_valve_hash", self.keys(I.chips(r, uh)))


if __name__ == "__main__":
    unittest.main()
