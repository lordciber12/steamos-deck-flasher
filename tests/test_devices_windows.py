import json
import unittest

from steamos_deck_flasher import devices as D

GB = 10 ** 9


def wd(n, size, bus, **kw):
    d = {"Number": n, "FriendlyName": "Disk%d" % n, "Model": "Model%d" % n, "Size": size,
         "BusType": bus, "IsBoot": False, "IsSystem": False, "IsReadOnly": False, "DriveLetters": []}
    d.update(kw)
    return d


def parse(*ds):
    return {d.id: d for d in D.parse_disks(json.dumps(list(ds)))}


class WindowsTests(unittest.TestCase):
    def test_boot_disk_never_offered(self):
        devs = parse(wd(0, 512 * GB, "NVMe", IsBoot=True, IsSystem=True, DriveLetters=["C"]),
                     wd(1, 64 * GB, "USB", DriveLetters=["E"]))
        self.assertTrue(devs["PhysicalDrive0"].system)
        self.assertEqual([d.id for d in D.eligible(devs.values(), allow_fixed_disk=True)], ["PhysicalDrive1"])

    def test_c_drive_letter_alone_makes_system(self):
        devs = parse(wd(0, 512 * GB, "SATA", DriveLetters=["c", "D"]))
        self.assertTrue(devs["PhysicalDrive0"].system)
        self.assertEqual(devs["PhysicalDrive0"].system_reason, "C:\\")

    def test_issystem_only(self):
        devs = parse(wd(3, 64 * GB, "USB", IsSystem=True))
        self.assertEqual(D.eligible(devs.values(), allow_fixed_disk=True), [])

    def test_bus_types(self):
        devs = parse(wd(1, 64 * GB, "USB"), wd(2, 64 * GB, "SD"), wd(3, 64 * GB, "MMC"),
                     wd(4, 1000 * GB, "NVMe"), wd(5, 1000 * GB, "SATA"), wd(6, 64 * GB, 7), wd(7, 1000 * GB, 17))
        self.assertEqual(sorted(d.id for d in D.eligible(devs.values())),
                         ["PhysicalDrive1", "PhysicalDrive2", "PhysicalDrive3", "PhysicalDrive6"])
        self.assertEqual(len(D.eligible(devs.values(), allow_fixed_disk=True)), 7)

    def test_single_object_not_array(self):
        out = D.parse_disks(json.dumps(wd(2, 32 * GB, "USB")))
        self.assertEqual([d.path for d in out], ["\\\\.\\PhysicalDrive2"])

    def test_bom_empty_and_junk_entries(self):
        self.assertEqual(D.parse_disks(""), [])
        self.assertEqual(D.parse_disks("\ufeff[]"), [])
        self.assertEqual(len(D.parse_disks(json.dumps([{"foo": 1}, wd(1, 32 * GB, "USB")]))), 1)

    def test_read_only_and_small(self):
        devs = parse(wd(1, 64 * GB, "USB", IsReadOnly=True), wd(2, 4 * GB, "USB"))
        self.assertEqual(D.exclusion_reasons(devs["PhysicalDrive1"]), ["excl_read_only"])
        self.assertEqual(D.exclusion_reasons(devs["PhysicalDrive2"]), ["excl_too_small"])

    def test_letters_as_string_and_mounted(self):
        d = D.parse_disks(json.dumps([wd(1, 64 * GB, "USB", DriveLetters="e")]))[0]
        self.assertEqual(d.mounted, (("E:\\", "E:\\"),))

    def test_find_device_case_insensitive(self):
        devs = D.parse_disks(json.dumps([wd(2, 64 * GB, "USB")]))
        self.assertIsNotNone(D.find_device(devs, "physicaldrive2"))
        self.assertIsNone(D.find_device(devs, "PhysicalDrive3"))

    def test_list_devices_windows_command(self):
        seen = []
        D.list_devices(run=lambda a: seen.append(a) or "[]", platform="windows")
        self.assertEqual(seen[0][0], "powershell")
        self.assertIn("Get-Disk", seen[0][-1])

    def test_ids(self):
        self.assertTrue(D.is_safe_id("PhysicalDrive12"))
        self.assertFalse(D.is_safe_id("PhysicalDrive1; calc"))


if __name__ == "__main__":
    unittest.main()
