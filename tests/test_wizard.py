import unittest

from steamos_deck_flasher import i18n, runner, wizard
from steamos_deck_flasher.device_model import Device
from steamos_deck_flasher.integrity import ArchiveResult, chips

GB = 10 ** 9
GOOD = ArchiveResult(True, "a" * 64, "b" * 64, 3 * GB)
BAD = ArchiveResult(False, error="truncated")


def usb(i="/dev/sdb", size=64 * GB, model="Ultra", **kw):
    kw.setdefault("removable", True)
    return Device(i, i, "linux", size, model=model, vendor="SanDisk", transport="usb", **kw)


SYSTEM = Device("/dev/nvme0n1", "/dev/nvme0n1", "linux", 512 * GB, model="NVMe", system=True)


def ctl(env=None):
    return wizard.WizardController(env={} if env is None else env)


def at_image(c, family="deck"):
    c.select_family(family)
    assert c.next()


def with_good_image(c):
    at_image(c)
    c.accept_eula(True)
    c.set_local_image("x.img.bz2")
    c.apply_integrity(GOOD, chips(GOOD))


def at_usb(c):
    with_good_image(c)
    assert c.next()


class Welcome(unittest.TestCase):
    def test_starts_blocked_until_family(self):
        c = ctl()
        self.assertEqual((c.state.step, c.blocked_reason(), c.can_next()), ("welcome", "gate_pick_family", False))
        self.assertFalse(c.next())
        self.assertEqual(c.state.step, "welcome")

    def test_each_family_unlocks_next(self):
        for fam in wizard.FAMILIES:
            c = ctl()
            c.select_family(fam)
            self.assertTrue(c.next())
            self.assertEqual(c.state.step, "image")

    def test_unknown_family_rejected(self):
        with self.assertRaises(ValueError):
            ctl().select_family("switch")

    def test_changing_family_clears_image(self):
        c = ctl()
        with_good_image(c)
        c.select_family("frame")
        self.assertEqual((c.state.image_path, c.state.integrity), ("", "unknown"))

    def test_same_family_keeps_image(self):
        c = ctl()
        with_good_image(c)
        c.select_family("deck")
        self.assertEqual(c.state.integrity, "ok")

    def test_no_back_on_first_step(self):
        self.assertFalse(ctl().back())


class ImageGating(unittest.TestCase):
    def setUp(self):
        self.c = ctl()
        at_image(self.c)

    def test_download_needs_eula(self):
        self.assertFalse(self.c.can_download())
        self.assertFalse(self.c.begin_download())
        self.assertEqual(self.c.state.download_state, "idle")
        self.assertEqual(self.c.blocked_reason(), "gate_eula")
        self.c.accept_eula(True)
        self.assertTrue(self.c.can_download())
        self.assertTrue(self.c.begin_download())
        self.assertEqual(self.c.state.download_state, "running")

    def test_unticking_eula_blocks_download_again(self):
        self.c.accept_eula(True)
        self.c.accept_eula(False)
        self.assertFalse(self.c.begin_download())

    def test_no_second_download_while_running(self):
        self.c.accept_eula(True)
        self.c.begin_download()
        self.assertFalse(self.c.can_download())
        self.assertEqual(self.c.blocked_reason(), "gate_downloading")

    def test_download_progress_and_finish_still_needs_integrity(self):
        self.c.accept_eula(True)
        self.c.begin_download()
        self.c.download_progress(50, 200)
        self.assertEqual(self.c.state.download_fraction, .25)
        self.c.download_progress(1, 0)
        self.assertEqual(self.c.state.download_fraction, 0.0)
        self.c.download_finished("/tmp/a.img.bz2")
        self.assertEqual(self.c.blocked_reason(), "gate_check_integrity")
        self.assertFalse(self.c.next())

    def test_download_failure(self):
        self.c.accept_eula(True)
        self.c.begin_download()
        self.c.download_failed("boom")
        self.assertEqual((self.c.state.download_state, self.c.state.error), ("failed", "boom"))
        self.assertEqual(self.c.blocked_reason(), "gate_need_image")
        self.assertTrue(self.c.can_download())                       # retry allowed

    def test_local_file_needs_no_eula_but_needs_integrity(self):
        self.c.set_local_image("/home/u/steamdeck-repair.img.bz2")
        self.assertEqual(self.c.blocked_reason(), "gate_check_integrity")
        self.c.integrity_checking()
        self.assertEqual(self.c.blocked_reason(), "gate_checking")
        self.c.apply_integrity(GOOD, chips(GOOD))
        self.assertTrue(self.c.next())
        self.assertEqual(self.c.state.step, "usb")

    def test_bad_archive_blocks(self):
        self.c.set_local_image("x")
        self.c.apply_integrity(BAD, chips(BAD))
        self.assertEqual((self.c.state.integrity, self.c.blocked_reason()), ("bad", "gate_integrity_bad"))
        self.assertFalse(self.c.next())

    def test_user_hash_mismatch_blocks_even_if_intact(self):
        self.c.set_local_image("x")
        self.c.apply_integrity(GOOD, chips(GOOD, "0" * 64))
        self.assertEqual(self.c.state.integrity, "bad")
        self.assertFalse(self.c.can_next())

    def test_user_hash_match_passes_and_warn_chip_does_not_block(self):
        self.c.set_local_image("x")
        self.c.apply_integrity(GOOD, chips(GOOD, "b" * 64))
        self.assertEqual(self.c.state.integrity, "ok")
        self.assertIn("warn", [ch.level for ch in self.c.state.chips])

    def test_empty_local_path_blocks(self):
        self.c.set_local_image("")
        self.assertFalse(self.c.can_next())

    def test_switching_source_resets_image(self):
        self.c.set_local_image("x")
        self.c.apply_integrity(GOOD, chips(GOOD))
        self.c.set_image_source("download")
        self.assertEqual((self.c.state.image_path, self.c.state.integrity), ("", "unknown"))
        with self.assertRaises(ValueError):
            self.c.set_image_source("ftp")

    def test_back_returns_to_welcome(self):
        self.assertTrue(self.c.back())
        self.assertEqual(self.c.state.step, "welcome")


class UsbGating(unittest.TestCase):
    def setUp(self):
        self.c = ctl()
        at_usb(self.c)
        self.sdb = usb()

    def test_system_and_small_devices_never_offered(self):
        small = usb("/dev/sdc", 4 * GB)
        fixed = usb("/dev/sdd", removable=False)
        self.c.set_devices([SYSTEM, small, fixed, self.sdb])
        self.assertEqual([d.id for d in self.c.state.devices], ["/dev/sdb"])
        self.assertFalse(self.c.select_device("/dev/nvme0n1"))
        self.assertIsNone(self.c.state.device)

    def test_must_pick_then_type(self):
        self.c.set_devices([self.sdb])
        self.assertEqual(self.c.blocked_reason(), "gate_pick_device")
        self.assertTrue(self.c.select_device("/dev/sdb"))
        self.assertEqual(self.c.blocked_reason(), "gate_confirm_device")
        self.assertFalse(self.c.next())

    def test_typed_id_confirms(self):
        self.c.set_devices([self.sdb])
        self.c.select_device("/dev/sdb")
        self.c.set_typed("/dev/sdb")
        self.assertTrue(self.c.device_confirmed)
        self.assertTrue(self.c.next())
        self.assertEqual(self.c.state.step, "write")

    def test_typed_label_confirms(self):
        self.c.set_devices([self.sdb])
        self.c.select_device("/dev/sdb")
        self.c.set_typed("sandisk ultra 64 gb")
        self.assertTrue(self.c.device_confirmed)

    def test_refused_answers(self):
        self.c.set_devices([self.sdb])
        self.c.select_device("/dev/sdb")
        for text in ("", " ", "y", "yes", "yes to all", "ok", "all", "/dev/sdc", "/dev/sd", "sdb", "/dev/SDB"):
            self.c.set_typed(text)
            self.assertFalse(self.c.device_confirmed, repr(text))
            self.assertFalse(self.c.can_next())

    def test_ambiguous_label_needs_the_id(self):
        twin = usb("/dev/sdc")
        self.c.set_devices([self.sdb, twin])
        self.c.select_device("/dev/sdb")
        self.c.set_typed("SanDisk Ultra 64 GB")
        self.assertFalse(self.c.device_confirmed)
        self.c.set_typed("/dev/sdb")
        self.assertTrue(self.c.device_confirmed)

    def test_changing_device_clears_typed_text(self):
        self.c.set_devices([self.sdb, usb("/dev/sdc", model="Other")])
        self.c.select_device("/dev/sdb")
        self.c.set_typed("/dev/sdb")
        self.c.select_device("/dev/sdc")
        self.assertEqual(self.c.state.typed, "")
        self.assertFalse(self.c.can_next())

    def test_reselecting_same_device_keeps_typed_text(self):
        self.c.set_devices([self.sdb])
        self.c.select_device("/dev/sdb")
        self.c.set_typed("/dev/sdb")
        self.c.select_device("/dev/sdb")
        self.assertTrue(self.c.device_confirmed)

    def test_device_unplugged_clears_selection(self):
        self.c.set_devices([self.sdb])
        self.c.select_device("/dev/sdb")
        self.c.set_typed("/dev/sdb")
        self.c.set_devices([])
        self.assertEqual((self.c.state.device, self.c.state.typed), (None, ""))
        self.assertFalse(self.c.can_next())

    def test_new_image_check_requires_retyping(self):
        self.c.set_devices([self.sdb])
        self.c.select_device("/dev/sdb")
        self.c.set_typed("/dev/sdb")
        self.c.apply_integrity(GOOD, chips(GOOD))
        self.assertEqual(self.c.state.typed, "")

    def test_image_larger_than_drive_not_offered(self):
        self.c.state.image_size = 70 * GB
        self.c.set_devices([self.sdb])
        self.assertEqual(self.c.state.devices, ())


class WriteAndDone(unittest.TestCase):
    def setUp(self):
        self.c = ctl()
        at_usb(self.c)
        self.c.set_devices([usb()])
        self.c.select_device("/dev/sdb")
        self.c.set_typed("/dev/sdb")
        self.c.next()

    def test_next_blocked_until_write_done(self):
        self.assertEqual(self.c.blocked_reason(), "gate_write_not_done")
        self.assertFalse(self.c.next())

    def test_begin_write_requires_write_step_and_confirmation(self):
        self.c.set_typed("")
        self.assertFalse(self.c.begin_write())
        self.c.set_typed("/dev/sdb")
        self.assertTrue(self.c.begin_write())
        self.assertFalse(self.c.begin_write())                      # not twice

    def test_back_locked_while_writing(self):
        self.c.begin_write()
        self.assertFalse(self.c.back())
        self.assertEqual(self.c.blocked_reason(), "gate_writing")
        self.assertFalse(self.c.can_next())

    def test_progress_model(self):
        kinds = ("privilege", "command", "write", "sync", "verify")
        self.c.begin_write(kinds)
        w = wizard.write_weights(kinds)
        self.assertAlmostEqual(sum(w), 1.0)
        self.assertGreater(w[2], w[4])
        self.assertGreater(w[4], w[0])
        seen = []
        for i in range(len(kinds)):
            for f in (0, .5, 1):
                self.c.write_progress(i, f)
                seen.append(self.c.write_overall)
        self.assertEqual(seen, sorted(seen))
        self.assertAlmostEqual(seen[0], 0.0)
        self.assertAlmostEqual(seen[-1], 1.0)
        self.c.write_progress(99, 7)                                # clamped
        self.assertLessEqual(self.c.write_overall, 1.0)

    def test_weights_edge_cases(self):
        self.assertEqual(wizard.write_weights(("write",)), [1.0])
        self.assertAlmostEqual(sum(wizard.write_weights(("command", "command"))), 1.0)

    def test_failure_blocks_and_allows_retry(self):
        self.c.begin_write()
        self.c.finish_write(False, "io error")
        self.assertEqual((self.c.blocked_reason(), self.c.state.error), ("gate_write_failed", "io error"))
        self.assertTrue(self.c.back())
        self.c.next()
        self.assertTrue(self.c.begin_write())

    def test_success_reaches_done_and_done_is_final(self):
        self.c.begin_write()
        self.c.finish_write(True)
        self.assertEqual(self.c.write_overall, 1.0)
        self.assertTrue(self.c.next())
        self.assertEqual(self.c.state.step, "done")
        self.assertFalse(self.c.can_next())
        self.assertFalse(self.c.next())
        self.assertFalse(self.c.can_back())
        self.c.reset()
        self.assertEqual((self.c.state.step, self.c.state.family), ("welcome", ""))

    def test_boot_instructions(self):
        self.assertEqual(self.c.boot_instruction_keys(), ("boot_steps", "choose_option"))
        self.assertIn("Volume Down", i18n.EN["boot_steps"])
        self.assertIn("WIPES", i18n.EN["choose_option"])
        self.c.select_family("frame")
        self.assertEqual(self.c.boot_instruction_keys()[0], "boot_steps_generic")


class Simulation(unittest.TestCase):
    def test_default_on_and_can_be_turned_off_without_env(self):
        c = ctl()
        self.assertTrue(c.state.simulate)
        self.assertFalse(c.simulation_locked)
        self.assertFalse(c.set_simulate(False))
        self.assertTrue(c.set_simulate(True))

    def test_env_locks_simulation_on(self):
        for val in ("1", "true", "YES", "on"):
            c = ctl({runner.ENV_SIMULATE: val})
            self.assertTrue(c.simulation_locked, val)
            self.assertTrue(c.set_simulate(False), val)
            self.assertTrue(c.state.simulate)

    def test_other_env_values_do_not_lock(self):
        for val in ("", "0", "no"):
            c = ctl({runner.ENV_SIMULATE: val})
            self.assertFalse(c.simulation_locked, val)

    def test_reset_keeps_simulation_choice(self):
        c = ctl()
        c.set_simulate(False)
        c.reset()
        self.assertFalse(c.state.simulate)

    def test_preview_helper_is_simulation_only_and_still_gated(self):
        c = ctl()
        c.set_simulate(False)
        self.assertFalse(c.preview_complete_step())
        c.set_simulate(True)
        for step in wizard.STEPS[:-1]:
            self.assertEqual(c.state.step, step)
            self.assertTrue(c.preview_complete_step())
            self.assertTrue(c.next(), step)
        self.assertEqual(c.state.step, "done")


class Plumbing(unittest.TestCase):
    def test_listeners_called(self):
        c, calls = ctl(), []
        c.subscribe(lambda: calls.append(1))
        c.select_family("deck")
        c.next()
        self.assertGreaterEqual(len(calls), 2)

    def test_every_gate_reason_has_text_in_both_languages(self):
        reasons = {"gate_pick_family", "gate_eula", "gate_need_image", "gate_downloading", "gate_check_integrity",
                   "gate_checking", "gate_integrity_bad", "gate_pick_device", "gate_confirm_device", "gate_writing",
                   "gate_write_failed", "gate_write_not_done", "gate_last"}
        for k in reasons:
            self.assertIn(k, i18n.EN)
            self.assertIn(k, i18n.ES)
        for s in wizard.STEPS:
            self.assertIn("nav_" + s, i18n.EN)
        for f in wizard.FAMILIES:
            for k in ("family_" + f, "family_%s_desc" % f):
                self.assertIn(k, i18n.ES)


if __name__ == "__main__":
    unittest.main()
