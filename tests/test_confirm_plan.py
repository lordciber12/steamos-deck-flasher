import unittest

from steamos_deck_flasher import confirm as C
from steamos_deck_flasher import plan as P
from steamos_deck_flasher.device_model import Device, MIN_USB_BYTES

GB = 10 ** 9


def lin(id="/dev/sdb", **kw):
    d = dict(id=id, path=id, platform="linux", size=64 * GB, model="Ultra", vendor="SanDisk",
             transport="usb", removable=True, mounted=(("/dev/sdb1", "/media/a"), ("/dev/sdb2", "/media/b")))
    d.update(kw)
    return Device(**d)


def win(n=2, **kw):
    d = dict(id="PhysicalDrive%d" % n, path="\\\\.\\PhysicalDrive%d" % n, platform="windows",
             size=64 * GB, model="Flash Disk", transport="usb", removable=True)
    d.update(kw)
    return Device(**d)


class ConfirmTests(unittest.TestCase):
    def test_exact_id(self):
        self.assertTrue(C.confirmation_matches("/dev/sdb", lin()))
        self.assertTrue(C.confirmation_matches("  /dev/sdb \n", lin()))

    def test_wrong_id(self):
        for t in ("/dev/sdc", "sdb", "/dev/SDB", "/dev/sdb1", "/dev/sd"):
            self.assertFalse(C.confirmation_matches(t, lin()), t)

    def test_windows_forms(self):
        for t in ("PhysicalDrive2", "physicaldrive2", "\\\\.\\PhysicalDrive2"):
            self.assertTrue(C.confirmation_matches(t, win()), t)
        self.assertFalse(C.confirmation_matches("PhysicalDrive3", win()))
        self.assertFalse(C.confirmation_matches("PhysicalDrive20", win()))

    def test_no_default_no_yes(self):
        for t in ("", "  ", "y", "yes", "YES", "all", "yes to all", "*", "sí", None):
            self.assertFalse(C.confirmation_matches(t, lin()), t)

    def test_model_and_size(self):
        d = lin()
        self.assertTrue(C.confirmation_matches("SanDisk Ultra 64 GB", d))
        self.assertTrue(C.confirmation_matches("sandisk ultra 64gb", d))
        self.assertFalse(C.confirmation_matches("SanDisk Ultra 32 GB", d))
        self.assertFalse(C.confirmation_matches("SanDisk Ultra", d))

    def test_model_ambiguous_requires_id(self):
        a, b = lin("/dev/sdb"), lin("/dev/sdc")
        self.assertFalse(C.confirmation_matches("SanDisk Ultra 64 GB", a, [a, b]))
        self.assertTrue(C.confirmation_matches("/dev/sdb", a, [a, b]))

    def test_prompt(self):
        self.assertTrue(C.prompt_confirmation(lin(), ask=lambda p: "/dev/sdb"))
        self.assertFalse(C.prompt_confirmation(lin(), ask=lambda p: ""))

        def eof(p):
            raise EOFError
        self.assertFalse(C.prompt_confirmation(lin(), ask=eof))

    def test_prompt_asks_once(self):
        calls = []
        C.prompt_confirmation(lin(), ask=lambda p: calls.append(p) or "nope")
        self.assertEqual(len(calls), 1)


class PlanTests(unittest.TestCase):
    def test_linux_plan(self):
        p = P.build_plan(lin(), "img.bz2", 5 * GB)
        self.assertEqual([s.key for s in p.steps],
                         ["privilege", "unmount", "unmount", "write", "sync", "verify"])
        self.assertEqual(p.commands(), [("umount", "/dev/sdb1"), ("umount", "/dev/sdb2"), ("sync",)])

    def test_windows_plan(self):
        p = P.build_plan(win(), "img.zip")
        self.assertEqual([s.key for s in p.steps], ["privilege", "clear_disk", "write", "verify"])
        argv = p.commands()[0]
        self.assertEqual(argv[0], "powershell")
        self.assertIn("Clear-Disk", argv[-1])
        self.assertIn("-Number 2", argv[-1])

    def test_refuses_system_disk_even_with_fixed(self):
        with self.assertRaises(P.PlanError):
            P.build_plan(lin(system=True, removable=False), "i", allow_fixed_disk=True)

    def test_refuses_fixed_without_flag(self):
        with self.assertRaises(P.PlanError):
            P.build_plan(lin(removable=False), "i")
        P.build_plan(lin(removable=False), "i", allow_fixed_disk=True)

    def test_refuses_too_small_for_image(self):
        with self.assertRaises(P.PlanError):
            P.build_plan(lin(size=8 * GB), "i", image_size=9 * GB)
        P.build_plan(lin(size=MIN_USB_BYTES), "i", image_size=5 * GB)

    def test_refuses_unsafe_ids(self):
        for bad in ("/dev/sdb; reboot", "/dev/loop0", "C:"):
            with self.assertRaises(P.PlanError):
                P.build_plan(lin(id=bad, path=bad), "i")

    def test_refuses_unsafe_partition_path(self):
        with self.assertRaises(P.PlanError):
            P.build_plan(lin(mounted=(("/dev/sdb1 -f", "/x"),)), "i")
        with self.assertRaises(P.PlanError):
            P.build_plan(lin(mounted=(("/dev/../etc", "/x"),)), "i")

    def test_no_shell_strings(self):
        for pl in (P.build_plan(lin(), "i"), P.build_plan(win(), "i")):
            for argv in pl.commands():
                self.assertIsInstance(argv, tuple)


if __name__ == "__main__":
    unittest.main()
