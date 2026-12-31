import bz2
import hashlib
import os
import tempfile
import unittest

from steamos_deck_flasher import download as dl, i18n, image_ctl, imagefile, integrity, wizard

IMG = os.urandom(40000) + b"\0" * 20000
SHA = hashlib.sha256(IMG).hexdigest()


def fake_downloader(payload, calls=None):
    """Writes `payload` to dest, reporting progress; honours cancel like the real downloader."""
    def run(url, dest, progress=None, cancel=None, **kw):
        if calls is not None:
            calls.append(url)
        with open(dest, "wb") as f:
            for i in range(4):
                if cancel and cancel():
                    raise dl.DownloadCancelled("cancelled")
                f.write(payload[i * len(payload) // 4:(i + 1) * len(payload) // 4])
                if progress:
                    progress(dl.Progress((i + 1) * len(payload) // 4, len(payload), 1e6, 3.0))
        return dest
    return run


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        self.wz = wizard.WizardController(env={})
        self.wz.select_family("deck")
        self.calls = []
        self.payload = bz2.compress(IMG)
        self.ctl = image_ctl.ImageController(self.wz, fake_downloader(self.payload, self.calls),
                                             resolver=lambda fam: "https://x/steamdeck-%s.img.bz2" % fam,
                                             dest_dir=self.d)

    def settle(self):
        self.ctl.wait()
        self.ctl.pump()

    def local(self, name="a.img.bz2", data=None):
        p = os.path.join(self.d, name)
        with open(p, "wb") as f:
            f.write(bz2.compress(IMG) if data is None else data)
        return p


class EulaGatingTests(Base):
    def test_unchecked_by_default_and_download_refused(self):
        self.assertFalse(self.ctl.eula_accepted)
        self.assertFalse(self.ctl.can_download())
        self.assertFalse(self.ctl.start_download())
        self.assertEqual(self.calls, [])
        self.assertEqual(self.wz.state.download_state, "idle")

    def test_ticking_enables_and_unticking_disables(self):
        self.ctl.set_eula(True)
        self.assertTrue(self.ctl.can_download())
        self.ctl.set_eula(False)
        self.assertFalse(self.ctl.can_download())

    def test_no_download_without_a_family(self):
        c = wizard.WizardController(env={})
        ic = image_ctl.ImageController(c, fake_downloader(b"x", self.calls))
        ic.set_eula(True)
        self.assertFalse(ic.start_download())

    def test_eula_url_is_valves_page(self):
        self.assertEqual(i18n.EULA_URL, "https://store.steampowered.com/steamos/download/?ver=steamdeck")
        self.assertIn(i18n.EULA_URL, i18n.EN["eula_text"].format(url=i18n.EULA_URL))


class DownloadFlowTests(Base):
    def test_download_then_check_ok(self):
        self.ctl.set_eula(True)
        self.assertTrue(self.ctl.start_download())
        self.assertEqual(self.wz.state.download_state, "running")
        self.wz.state.step = "image"
        self.assertEqual(self.wz.blocked_reason(), "gate_downloading")
        self.settle()
        s = self.wz.state
        self.assertEqual(self.calls, ["https://x/steamdeck-deck.img.bz2"])
        self.assertEqual((s.download_state, s.integrity, s.image_size), ("done", "ok", len(IMG)))
        self.assertEqual(os.path.dirname(s.image_path), self.d)
        self.assertEqual([c.key for c in s.chips], ["chip_archive_intact", "chip_no_valve_hash"])
        self.wz.state.step = "image"
        self.assertTrue(self.wz.can_next())

    def test_progress_is_recorded(self):
        self.ctl.set_eula(True)
        self.ctl.start_download()
        self.ctl.wait()
        self.ctl.pump()
        self.assertEqual(self.ctl.progress.total, len(self.payload))
        self.assertEqual(self.wz.state.download_fraction, 1.0)

    def test_cancel(self):
        started = []

        def slow(url, dest, progress=None, cancel=None, **kw):
            started.append(1)
            while not cancel():
                pass
            raise dl.DownloadCancelled("cancelled")
        ic = image_ctl.ImageController(self.wz, slow, resolver=lambda f: "https://x/a.img.bz2", dest_dir=self.d)
        ic.set_eula(True)
        ic.start_download()
        ic.cancel()
        ic.wait()
        ic.pump()
        self.assertEqual(self.wz.state.download_state, "idle")
        self.assertEqual(self.wz.state.image_path, "")
        self.assertTrue(ic.can_download())

    def test_failure_is_reported(self):
        def boom(*a, **k):
            raise dl.DownloadError("HTTP 503")
        ic = image_ctl.ImageController(self.wz, boom, resolver=lambda f: "https://x/a.img.bz2", dest_dir=self.d)
        ic.set_eula(True)
        ic.start_download()
        ic.wait()
        ic.pump()
        self.assertEqual(self.wz.state.download_state, "failed")
        self.assertIn("503", self.wz.state.error)

    def test_resolver_error_is_reported(self):
        def bad(f):
            raise RuntimeError("offline")
        ic = image_ctl.ImageController(self.wz, fake_downloader(b"x"), resolver=bad, dest_dir=self.d)
        ic.set_eula(True)
        ic.start_download()
        ic.wait()
        ic.pump()
        self.assertEqual((self.wz.state.download_state, self.wz.state.error), ("failed", "offline"))

    def test_corrupt_download_is_red_and_blocks_next(self):
        ic = image_ctl.ImageController(self.wz, fake_downloader(self.payload[:100]), resolver=lambda f: "https://x/a.img.bz2",
                                       dest_dir=self.d)
        ic.set_eula(True)
        ic.start_download()
        ic.wait()
        ic.pump()
        self.assertEqual(self.wz.state.integrity, "bad")
        self.assertEqual(ic.chip_view()[0], ("chip_archive_damaged", "red"))
        self.wz.state.step = "image"
        self.assertEqual(self.wz.blocked_reason(), "gate_integrity_bad")


class LocalAndChipTests(Base):
    def test_local_bz2_zip_img(self):
        import zipfile
        zp = os.path.join(self.d, "z.img.zip")
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("x.img", IMG)
        for path in (self.local(), zp, self.local("raw.img", IMG)):
            self.assertTrue(self.ctl.use_local(path), path)
            self.settle()
            self.assertEqual((self.wz.state.integrity, self.wz.state.image_size), ("ok", len(IMG)), path)

    def test_unsupported_extension_rejected(self):
        self.assertFalse(self.ctl.use_local(self.local("a.txt", b"x")))
        self.assertEqual(self.ctl.error_key, "err_unsupported_file")
        self.assertEqual(self.wz.state.image_path, "")

    def test_raw_img_gets_readable_chip_not_intact(self):
        self.ctl.use_local(self.local("raw.img", IMG))
        self.settle()
        self.assertEqual(self.ctl.chip_view()[0], ("chip_raw_readable", "green"))

    def test_chip_mapping_colours(self):
        self.ctl.use_local(self.local())
        self.settle()
        self.assertEqual(self.ctl.chip_view(), [("chip_archive_intact", "green"), ("chip_no_valve_hash", "amber")])

    def test_expected_hash_match_green_and_mismatch_red_without_rehash(self):
        self.ctl.use_local(self.local())
        self.settle()
        self.ctl.set_expected(SHA)
        self.assertEqual(self.ctl.chip_view()[1], ("chip_user_hash_match", "green"))
        self.assertEqual(self.wz.state.integrity, "ok")
        self.ctl.set_expected("0" * 64)
        self.assertEqual(self.ctl.chip_view()[1], ("chip_user_hash_mismatch", "red"))
        self.assertEqual(self.wz.state.integrity, "bad")
        self.ctl.set_expected("nothex")
        self.assertEqual(self.ctl.chip_view()[1], ("chip_user_hash_invalid", "red"))
        self.ctl.set_expected("")
        self.assertEqual(self.wz.state.integrity, "ok")
        self.assertEqual(self.ctl.chip_view()[-1], ("chip_no_valve_hash", "amber"))

    def test_expected_hash_entered_before_check_is_used(self):
        self.ctl.set_expected("sha256:" + SHA)
        self.ctl.use_local(self.local())
        self.settle()
        self.assertEqual(self.ctl.chip_view()[1], ("chip_user_hash_match", "green"))

    def test_next_gated_by_integrity(self):
        self.wz.state.step = "image"
        self.ctl.use_local(self.local())
        self.assertFalse(self.wz.can_next())            # still checking
        self.settle()
        self.assertTrue(self.wz.can_next())
        self.ctl.set_expected("0" * 64)
        self.assertFalse(self.wz.can_next())

    def test_damaged_local_file_is_red(self):
        self.ctl.use_local(self.local("bad.img.bz2", b"not bzip2 at all"))
        self.settle()
        self.assertEqual(self.wz.state.integrity, "bad")
        self.assertEqual(self.ctl.chip_view()[0], ("chip_archive_damaged", "red"))

    def test_stale_results_are_dropped(self):
        a, b = self.local("a.img.bz2"), self.local("b.img.bz2", b"junk")
        self.ctl.use_local(a)
        self.ctl.wait()
        self.ctl.use_local(b)              # a's queued result belongs to an older job
        self.settle()
        self.assertEqual(self.wz.state.image_path, b)
        self.assertEqual(self.wz.state.integrity, "bad")

    def test_all_chip_keys_exist_in_both_languages(self):
        for k in ("chip_raw_readable", "chip_archive_intact", "chip_user_hash_match", "chip_no_valve_hash"):
            self.assertIn(k, i18n.ES)
            self.assertIn(k, i18n.EN)
        self.assertIn("NOT compared", i18n.EN["chip_no_valve_hash"])


class HelperTests(unittest.TestCase):
    def test_eta_and_speed(self):
        self.assertEqual(image_ctl.format_eta(None), "?")
        self.assertEqual(image_ctl.format_eta(65), "1:05")
        self.assertEqual(image_ctl.format_eta(3725), "1:02:05")
        self.assertEqual(image_ctl.speed_text(dl.Progress(1, 2, 12e6, 5))[0], "12 MB/s")

    def test_is_local_image(self):
        for n in ("a.img.bz2", "A.IMG.ZIP", "x.img"):
            self.assertTrue(image_ctl.is_local_image(n))
        for n in ("a.bz2", "a.iso", "", None):
            self.assertFalse(image_ctl.is_local_image(n))

    def test_raw_format_support(self):
        self.assertEqual(imagefile.detect_format("a.IMG"), "raw")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.img")
            with open(p, "wb") as f:
                f.write(b"abc")
            with imagefile.open_image(p) as s:
                self.assertEqual(s.read(), b"abc")
            self.assertEqual(integrity.check_archive(p).image_size, 3)


if __name__ == "__main__":
    unittest.main()
