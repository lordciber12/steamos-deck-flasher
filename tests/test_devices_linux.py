import json
import unittest

from steamos_deck_flasher import devices as D

GB = 10 ** 9


def disk(name, size, typ="disk", tran=None, rm=False, hot=False, model="M", vendor=None,
         mounts=None, children=None):
    return {"name": name, "path": "/dev/" + name, "size": size, "model": model, "vendor": vendor,
            "tran": tran, "rm": rm, "hotplug": hot, "type": typ,
            "mountpoints": mounts or [None], "pkname": None, "children": children}


def part(name, size, mounts=None, children=None, typ="part", parent=""):
    return {"name": name, "path": "/dev/" + name, "size": size, "model": None, "vendor": None,
            "tran": None, "rm": False, "hotplug": False, "type": typ,
            "mountpoints": mounts or [None], "pkname": parent, "children": children}


def parse(*nodes):
    return {d.id: d for d in D.parse_lsblk(json.dumps({"blockdevices": list(nodes)}))}


def ids(devs, **kw):
    return sorted(d.id for d in D.eligible(devs.values(), **kw))


class LinuxTests(unittest.TestCase):
    def laptop(self):
        return parse(
            disk("nvme0n1", 512 * GB, tran="nvme", model="Samsung SSD", children=[
                part("nvme0n1p1", GB, ["/boot/efi"]), part("nvme0n1p2", 500 * GB, ["/"])]),
            disk("sda", 64 * GB, tran="usb", rm=True, hot=True, model="Ultra", vendor="SanDisk "),
            disk("sdb", 2000 * GB, tran="usb", hot=True, model="Backup SSD", children=[
                part("sdb1", 2000 * GB, ["/run/media/me/Backup"])]),
            disk("mmcblk0", 128 * GB, model=None, children=[part("mmcblk0p1", 128 * GB)]),
            disk("loop0", 100 * GB, typ="loop", mounts=["/snap/core"]),
            disk("sr0", 2 * GB, typ="rom", tran="sata", rm=True),
            disk("sdc", 4 * GB, tran="usb", rm=True, model="Tiny"),
        )

    def test_system_disk_never_offered_even_with_fixed(self):
        devs = self.laptop()
        self.assertTrue(devs["/dev/nvme0n1"].system)
        self.assertNotIn("/dev/nvme0n1", ids(devs, allow_fixed_disk=True))
        self.assertNotIn("/dev/nvme0n1", ids(devs))

    def test_default_offers_removable_only(self):
        self.assertEqual(ids(self.laptop()), ["/dev/mmcblk0", "/dev/sda", "/dev/sdb"])

    def test_usb_ssd_offered_with_warning(self):
        d = self.laptop()["/dev/sdb"]
        self.assertIn("warn_large_disk", d.warnings)
        self.assertEqual(d.mounted, (("/dev/sdb1", "/run/media/me/Backup"),))
        self.assertEqual(d.transport, "usb")

    def test_sd_card_reader_offered(self):
        d = self.laptop()["/dev/mmcblk0"]
        self.assertTrue(d.removable)
        self.assertIn("warn_sd_slot", d.warnings)

    def test_loop_and_rom_excluded(self):
        devs = self.laptop()
        for k in ("/dev/loop0", "/dev/sr0"):
            self.assertIn("excl_not_a_disk", D.exclusion_reasons(devs[k], allow_fixed_disk=True))

    def test_too_small(self):
        devs = self.laptop()
        self.assertEqual(D.exclusion_reasons(devs["/dev/sdc"]), ["excl_too_small"])

    def test_min_size_from_image(self):
        devs = self.laptop()
        self.assertNotIn("/dev/sda", ids(devs, min_size=100 * GB))

    def test_nvme_fixed_needs_flag(self):
        devs = parse(disk("nvme1n1", 1000 * GB, tran="nvme"))
        self.assertEqual(ids(devs), [])
        self.assertEqual(ids(devs, allow_fixed_disk=True), ["/dev/nvme1n1"])
        self.assertEqual(D.exclusion_reasons(devs["/dev/nvme1n1"]), ["excl_fixed_disk"])

    def test_sata_fixed(self):
        devs = parse(disk("sdd", 1000 * GB, tran="sata"))
        self.assertEqual(ids(devs), [])

    def test_luks_lvm_children_mounting_root(self):
        crypt = part("cryptroot", 100 * GB, ["/"], typ="crypt", parent="sda3")
        lvm = part("vg-home", 50 * GB, ["/home"], typ="lvm", parent="sda3")
        devs = parse(disk("sda", 200 * GB, tran="sata", children=[
            part("sda3", 150 * GB, children=[crypt, lvm])]))
        self.assertTrue(devs["/dev/sda"].system)
        self.assertEqual(ids(devs, allow_fixed_disk=True), [])

    def test_usb_stick_with_luks_mounting_home_is_system(self):
        devs = parse(disk("sdb", 64 * GB, tran="usb", rm=True, children=[
            part("sdb1", 64 * GB, children=[part("luks", 60 * GB, ["/home"], typ="crypt", parent="sdb1")])]))
        self.assertTrue(devs["/dev/sdb"].system)
        self.assertEqual(ids(devs, allow_fixed_disk=True), [])

    def test_swap_counts_as_system(self):
        devs = parse(disk("sde", 64 * GB, tran="usb", rm=True, children=[
            part("sde1", GB, ["[SWAP]"])]))
        self.assertTrue(devs["/dev/sde"].system)

    def test_steam_deck_internal_disks(self):
        gb = GB
        devs = parse(
            disk("nvme0n1", 512 * gb, tran="nvme", model="Deck NVMe", children=[
                part("nvme0n1p1", gb, ["/efi"]), part("nvme0n1p4", 5 * gb, ["/"]),
                part("nvme0n1p5", 5 * gb), part("nvme0n1p6", 256 * 10 ** 6, ["/var"]),
                part("nvme0n1p8", 450 * gb, ["/home"])]),
            disk("mmcblk0", 256 * gb, children=[part("mmcblk0p1", 256 * gb, ["/run/media/deck/SD"])]),
            disk("sda", 32 * gb, tran="usb", rm=True, hot=True))
        self.assertEqual(ids(devs, allow_fixed_disk=True), ["/dev/mmcblk0", "/dev/sda"])
        self.assertEqual(devs["/dev/nvme0n1"].system_reason, "/efi")

    def test_home_only_disk_is_system(self):
        devs = parse(disk("sdf", 1000 * GB, tran="sata", children=[part("sdf1", 1000 * GB, ["/home/deck/x"])]))
        self.assertTrue(devs["/dev/sdf"].system)

    def test_mount_named_like_prefix_not_confused(self):
        devs = parse(disk("sdg", 64 * GB, tran="usb", rm=True, children=[
            part("sdg1", 64 * GB, ["/homestuff", "/run/media/x"])]))
        self.assertFalse(devs["/dev/sdg"].system)

    def test_old_lsblk_string_flags_and_mountpoint(self):
        text = json.dumps({"blockdevices": [{"name": "sdh", "size": str(64 * GB), "rm": "1",
                                             "hotplug": "1", "type": "disk", "tran": "usb",
                                             "mountpoint": None, "children": [
                                                 {"name": "sdh1", "mountpoint": "/mnt/x", "type": "part"}]}]})
        d = D.parse_lsblk(text)[0]
        self.assertEqual((d.id, d.size, d.removable, d.mounted), ("/dev/sdh", 64 * GB, True, (("/dev/sdh1", "/mnt/x"),)))

    def test_flat_listing_with_pkname(self):
        flat = [disk("sdi", 64 * GB, tran="usb", rm=True),
                dict(part("sdi1", GB, ["/"], parent="sdi"))]
        d = D.parse_lsblk(json.dumps({"blockdevices": flat}))
        self.assertEqual(len(d), 1)
        self.assertTrue(d[0].system)

    def test_label_and_ids(self):
        d = self.laptop()["/dev/sda"]
        self.assertEqual(d.label(), "SanDisk Ultra 64 GB")
        self.assertTrue(D.is_safe_id("/dev/sdb"))
        for bad in ("/dev/sdb; rm -rf /", "sdb", "/dev/sda1", "/dev/../etc", "", "PhysicalDrive", "/dev/loop0"):
            self.assertFalse(D.is_safe_id(bad), bad)

    def test_garbage_input_raises(self):
        with self.assertRaises(ValueError):
            D.parse_lsblk("not json")

    def test_empty(self):
        self.assertEqual(D.parse_lsblk('{"blockdevices": []}'), [])

    def test_list_devices_uses_injected_runner(self):
        seen = []
        out = D.list_devices(run=lambda argv: seen.append(argv) or '{"blockdevices": []}', platform="linux")
        self.assertEqual(out, [])
        self.assertEqual(seen[0][0], "lsblk")
        self.assertIn("MOUNTPOINTS", seen[0][-1])


if __name__ == "__main__":
    unittest.main()
