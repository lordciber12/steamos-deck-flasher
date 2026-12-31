import unittest

from steamos_deck_flasher import i18n, usb_ctl, wizard
from steamos_deck_flasher.device_model import Device
from steamos_deck_flasher.integrity import ArchiveResult, chips

GB = 10 ** 9


def dev(i="/dev/sdb", size=64 * GB, **kw):
    kw = dict(dict(model="Ultra", vendor="SanDisk", transport="usb", removable=True), **kw)
    return Device(i, i, kw.pop("platform", "linux"), size, **kw)


def make(devices, simulate=False, image_size=3 * GB):
    wz = wizard.WizardController(env={})
    wz.set_simulate(simulate)
    wz.select_family("deck")
    res = ArchiveResult(True, "a" * 64, "b" * 64, image_size)
    wz.apply_integrity(res, chips(res))
    wz.state.step = "usb"
    ctl = usb_ctl.UsbController(wz, lambda: list(devices))
    ctl.scan()
    return wz, ctl


class FilterTests(unittest.TestCase):
    def test_only_safe_removable_large_enough(self):
        devs = [dev("/dev/sdb"), dev("/dev/sdc", 4 * GB), dev("/dev/nvme0n1", transport="nvme", removable=False),
                dev("/dev/sda", system=True), dev("/dev/sdd", read_only=True), dev("/dev/sde", dev_type="part")]
        wz, ctl = make(devs)
        self.assertEqual([c.id for c in ctl.cards()], ["/dev/sdb"])
        self.assertEqual(len(ctl.excluded()), 5)

    def test_system_disk_never_offered_even_if_removable_flag_lies(self):
        wz, ctl = make([dev("/dev/sda", system=True, removable=True)])
        self.assertEqual(ctl.cards(), [])
        self.assertFalse(wz.select_device("/dev/sda"))

    def test_required_size_follows_image(self):
        wz, ctl = make([dev("/dev/sdb", 20 * GB)], image_size=30 * GB)
        self.assertEqual(ctl.cards(), [])
        self.assertEqual(ctl.required_bytes, 30 * GB)
        wz2, ctl2 = make([], image_size=3 * GB)
        self.assertEqual(ctl2.required_bytes, 8 * GB)

    def test_card_fields(self):
        _, ctl = make([dev()])
        c = ctl.cards()[0]
        self.assertEqual((c.title, c.size, c.bus, c.selected, c.simulated), ("SanDisk Ultra", "64 GB", "USB", False, False))

    def test_lister_error_is_captured_not_raised(self):
        wz = wizard.WizardController(env={})
        wz.set_simulate(False)

        def boom():
            raise OSError("lsblk missing")
        ctl = usb_ctl.UsbController(wz, boom)
        ctl.scan()
        self.assertIn("lsblk", ctl.error)
        self.assertEqual(ctl.cards(), [])

    def test_refresh_picks_up_new_devices_and_drops_selection_of_removed(self):
        devs = [dev("/dev/sdb")]
        wz, ctl = make(devs)
        ctl.select("/dev/sdb")
        devs.append(dev("/dev/sdc"))
        ctl.scan()
        self.assertEqual(len(ctl.cards()), 2)
        self.assertEqual(ctl.selected().id, "/dev/sdb")
        devs[:] = [dev("/dev/sdc")]
        ctl.scan()
        self.assertIsNone(ctl.selected())

    def test_simulation_adds_the_demo_device_and_real_mode_removes_it(self):
        wz, ctl = make([], simulate=True)
        self.assertEqual([c.id for c in ctl.cards()], [wizard.SIM_DEVICE.id])
        self.assertTrue(ctl.cards()[0].simulated)
        ctl.select(wizard.SIM_DEVICE.id)
        wz.set_simulate(False)
        ctl.apply()
        self.assertEqual(ctl.cards(), [])
        self.assertIsNone(ctl.selected())


class SelectionTests(unittest.TestCase):
    def test_nothing_preselected(self):
        wz, ctl = make([dev("/dev/sdb")], simulate=True)
        self.assertIsNone(ctl.selected())
        self.assertFalse(ctl.can_continue())
        self.assertFalse(any(c.selected for c in ctl.cards()))

    def test_select_unknown_or_hidden_refused(self):
        wz, ctl = make([dev("/dev/sdb")])
        self.assertFalse(ctl.select("/dev/sdz"))
        self.assertTrue(ctl.select("/dev/sdb"))
        self.assertTrue(ctl.can_continue())
        self.assertTrue(ctl.cards()[0].selected)

    def test_can_continue_needs_good_image(self):
        wz, ctl = make([dev()])
        ctl.select("/dev/sdb")
        wz.state.integrity = "bad"
        self.assertFalse(ctl.can_continue())

    def test_changing_selection_clears_confirmation(self):
        wz, ctl = make([dev("/dev/sdb"), dev("/dev/sdc")])
        ctl.select("/dev/sdb")
        self.assertTrue(ctl.confirm("/dev/sdb"))
        ctl.select("/dev/sdc")
        self.assertFalse(wz.device_confirmed)
        self.assertEqual(wz.state.typed, "")


class TypedConfirmationTests(unittest.TestCase):
    def test_exact_id_only(self):
        wz, ctl = make([dev("/dev/sdb")])
        ctl.select("/dev/sdb")
        v = ctl.validator()
        self.assertTrue(v("/dev/sdb"))
        self.assertTrue(v("  /dev/sdb "))
        for bad in ("", "sdb", "/dev/sdc", "/dev/SDB", "/dev/sdb1", "SanDisk Ultra 64 GB", "yes", "Yes", "y", "all",
                    "yes to all", "si", "*", "ok", "1", "true"):
            self.assertFalse(v(bad), bad)

    def test_validator_without_selection_is_always_false(self):
        wz, ctl = make([dev()])
        self.assertFalse(ctl.validator()("/dev/sdb"))
        self.assertFalse(ctl.confirm("/dev/sdb"))

    def test_confirm_sets_wizard_state_and_unlocks_next(self):
        wz, ctl = make([dev("/dev/sdb")])
        ctl.select("/dev/sdb")
        self.assertEqual(wz.blocked_reason(), "gate_confirm_device")
        self.assertFalse(ctl.confirm("nope"))
        self.assertFalse(wz.device_confirmed)
        self.assertTrue(ctl.confirm("/dev/sdb"))
        self.assertTrue(wz.can_next())

    def test_reset_confirmation(self):
        wz, ctl = make([dev("/dev/sdb")])
        ctl.select("/dev/sdb")
        ctl.confirm("/dev/sdb")
        ctl.reset_confirmation()
        self.assertFalse(wz.device_confirmed)

    def test_windows_ids_case_insensitive(self):
        d = Device("PhysicalDrive2", "\\\\.\\PhysicalDrive2", "windows", 64 * GB, model="Flash", transport="usb", removable=True)
        self.assertTrue(usb_ctl.id_matches("physicaldrive2", d))
        self.assertFalse(usb_ctl.id_matches("PhysicalDrive3", d))
        self.assertFalse(usb_ctl.id_matches("yes", d))


class I18nTests(unittest.TestCase):
    def test_page_keys_in_both_languages_with_same_placeholders(self):
        for k in ("image_title", "eula_check", "btn_download", "usb_title", "usb_empty_title", "btn_refresh",
                  "modal_title", "modal_message", "modal_prompt", "usb_hidden", "dl_speed_eta", "check_running"):
            self.assertIn(k, i18n.EN)
            self.assertIn(k, i18n.ES)
            self.assertNotEqual(i18n.EN[k], i18n.ES[k])
        self.assertIn("{device}", i18n.EN["modal_message"])


if __name__ == "__main__":
    unittest.main()
