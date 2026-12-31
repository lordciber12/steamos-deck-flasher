import bz2
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from steamos_deck_flasher import cli, runner
from steamos_deck_flasher.cli import Deps
from steamos_deck_flasher.device_model import Device
from steamos_deck_flasher import catalog as C
from tests.fixture_index import INDEX_HTML

GB = 10 ** 9
IMG = os.urandom(5000)


def devs():
    return [
        Device("/dev/sdb", "/dev/sdb", "linux", 64 * GB, model="Ultra", vendor="SanDisk", transport="usb",
               removable=True, mounted=(("/dev/sdb1", "/media/x"),)),
        Device("/dev/nvme0n1", "/dev/nvme0n1", "linux", 512 * GB, model="NVMe", transport="nvme",
               system=True, system_reason="/"),
        Device("/dev/sdc", "/dev/sdc", "linux", 1000 * GB, model="Fixed", transport="sata"),
    ]


def run(argv, **kw):
    out, err = io.StringIO(), io.StringIO()
    kw.setdefault("env", {})
    kw.setdefault("list_devices", devs)
    code = cli.main(argv, Deps(**kw), out, err)
    return code, out.getvalue(), err.getvalue()


class CliBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.img = os.path.join(self.tmp.name, "a.img.bz2")
        with open(self.img, "wb") as f:
            f.write(bz2.compress(IMG))

    def tearDown(self):
        self.tmp.cleanup()


class Basics(CliBase):
    def test_version(self):
        code, out, _ = run(["version"])
        self.assertEqual((code, out.strip()), (0, "steamos-deck-flasher 0.1.0"))

    def test_usage_errors_exit_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(run([])[0], 2)
            self.assertEqual(run(["bogus"])[0], 2)
            self.assertEqual(run(["write", "--image", "x"])[0], 2)

    def test_catalog(self):
        code, out, _ = run(["catalog"], load_catalog=lambda offline=False: C.load_catalog(lambda u: INDEX_HTML))
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip().splitlines()), 3)
        self.assertIn("3.8.14", out)

    def test_catalog_json_all_and_stale_warning(self):
        code, out, err = run(["catalog", "--json", "--all"], load_catalog=lambda offline=False: C.load_catalog(offline=True))
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)[0]["stale"])
        self.assertIn("stale", err)

    def test_catalog_spanish(self):
        _, _, err = run(["--lang", "es", "catalog"], load_catalog=lambda offline=False: C.load_catalog(offline=True))
        self.assertIn("obsoleta", err)


class Download(CliBase):
    def cat(self, offline=False):
        return C.load_catalog(lambda u: INDEX_HTML)

    def test_eula_required(self):
        called = []
        code, _, err = run(["download"], load_catalog=self.cat, download=lambda *a, **k: called.append(1))
        self.assertEqual(code, cli.EULA_REQUIRED)
        self.assertEqual(called, [])
        self.assertIn("EULA", err)
        self.assertIn("store.steampowered.com", err)

    def test_download_with_acceptance(self):
        seen = []
        code, out, _ = run(["download", "--accept-valve-eula", "--dest", self.tmp.name],
                           load_catalog=self.cat, download=lambda url, dest, progress=None: seen.append((url, dest)))
        self.assertEqual(code, 0)
        self.assertEqual(seen[0][0], "https://steamdeck-images.steamos.cloud/recovery/steamdeck-oobe-repair-20260707.10-3.8.14.img.bz2")
        self.assertTrue(seen[0][1].startswith(self.tmp.name))

    def test_family_and_format(self):
        seen = []
        run(["download", "--accept-valve-eula", "--family", "frame", "--dest", self.tmp.name],
            load_catalog=self.cat, download=lambda url, dest, progress=None: seen.append(url))
        self.assertIn("steamframe", seen[0])

    def test_explicit_url_must_be_official(self):
        seen = []
        code, _, err = run(["download", "--accept-valve-eula", "--url", "https://evil.example/a.img.bz2"],
                           download=lambda *a, **k: seen.append(1))
        self.assertEqual(code, cli.SAFETY_REFUSED)
        self.assertEqual(seen, [])

    def test_download_error_exit_1(self):
        from steamos_deck_flasher.download import DownloadError

        def boom(*a, **k):
            raise DownloadError("x")
        code, _, err = run(["download", "--accept-valve-eula", "--dest", self.tmp.name],
                           load_catalog=self.cat, download=boom)
        self.assertEqual(code, 1)

    def test_no_entry_for_family(self):
        code, _, _ = run(["download", "--accept-valve-eula", "--family", "frame", "--dest", self.tmp.name],
                         load_catalog=lambda offline=False: C.load_catalog(offline=True),
                         download=lambda *a, **k: None)
        self.assertEqual(code, 1)


class Verify(CliBase):
    def test_ok(self):
        code, out, _ = run(["verify", self.img])
        self.assertEqual(code, 0)
        self.assertIn("NOT compared against a Valve-published hash", out)
        self.assertIn("Archive intact", out)

    def test_matching_user_hash(self):
        import hashlib
        h = hashlib.sha256(IMG).hexdigest()
        code, out, _ = run(["verify", self.img, "--sha256", h])
        self.assertEqual(code, 0)
        self.assertIn("Matches the hash you supplied", out)

    def test_mismatching_user_hash(self):
        code, out, _ = run(["verify", self.img, "--sha256", "0" * 64])
        self.assertEqual(code, cli.INTEGRITY_FAILED)

    def test_damaged(self):
        with open(self.img, "r+b") as f:
            f.truncate(50)
        code, _, err = run(["verify", self.img])
        self.assertEqual(code, cli.INTEGRITY_FAILED)
        self.assertIn("error", err)


class ListDevices(CliBase):
    def test_default(self):
        code, out, _ = run(["list-devices"])
        self.assertEqual(code, 0)
        self.assertIn("/dev/sdb", out)
        self.assertNotIn("nvme0n1", out)
        self.assertNotIn("/dev/sdc", out)

    def test_allow_fixed_still_hides_system(self):
        _, out, _ = run(["list-devices", "--allow-fixed-disk"])
        self.assertIn("/dev/sdc", out)
        self.assertNotIn("nvme0n1", out)

    def test_all_explains(self):
        _, out, _ = run(["list-devices", "--all"])
        self.assertIn("REFUSED", out)
        self.assertIn("running system", out)

    def test_json(self):
        _, out, _ = run(["list-devices", "--json", "--all"])
        data = {d["id"]: d for d in json.loads(out)}
        self.assertTrue(data["/dev/sdb"]["eligible"])
        self.assertFalse(data["/dev/nvme0n1"]["eligible"])

    def test_none(self):
        _, out, _ = run(["list-devices"], list_devices=lambda: [])
        self.assertIn("No safe target", out)


class Write(CliBase):
    def w(self, extra, ask="/dev/sdb", **kw):
        return run(["write", "--image", self.img, "--device", "/dev/sdb"] + extra,
                   ask=lambda p: ask, **kw)

    def test_plan_only_by_default(self):
        asked = []
        code, out, _ = run(["write", "--image", self.img, "--device", "/dev/sdb"], ask=lambda p: asked.append(p))
        self.assertEqual(code, 0)
        self.assertEqual(asked, [])
        self.assertIn("Unmount /dev/sdb1", out)
        self.assertIn("Nothing was done", out)

    def test_unknown_device(self):
        code, _, err = run(["write", "--image", self.img, "--device", "/dev/sdz"])
        self.assertEqual(code, cli.SAFETY_REFUSED)

    def test_system_disk_refused_even_with_fixed_flag(self):
        code, _, err = run(["write", "--image", self.img, "--device", "/dev/nvme0n1", "--allow-fixed-disk", "--write"],
                           ask=lambda p: "/dev/nvme0n1")
        self.assertEqual(code, cli.SAFETY_REFUSED)
        self.assertIn("running system", err)

    def test_fixed_needs_flag(self):
        code, _, _ = run(["write", "--image", self.img, "--device", "/dev/sdc"])
        self.assertEqual(code, cli.SAFETY_REFUSED)
        code, _, _ = run(["write", "--image", self.img, "--device", "/dev/sdc", "--allow-fixed-disk"])
        self.assertEqual(code, 0)

    def test_write_flag_simulates_after_confirmation(self):
        with mock.patch("subprocess.run") as sr, mock.patch("steamos_deck_flasher.runner.imagefile.open_image") as oi:
            code, out, _ = self.w(["--write"])
        self.assertEqual(code, 0)
        self.assertIn("SIMULATION", out)
        self.assertFalse(sr.called or oi.called)

    def test_wrong_confirmation(self):
        for typed in ("", "yes", "/dev/sdc", "sdb"):
            code, out, _ = self.w(["--write"], ask=typed)
            self.assertEqual(code, cli.NOT_CONFIRMED, typed)
            self.assertIn("Nothing was done", out)

    def test_model_size_confirmation(self):
        self.assertEqual(self.w(["--write"], ask="SanDisk Ultra 64 GB")[0], 0)

    def test_damaged_image_blocks(self):
        with open(self.img, "r+b") as f:
            f.truncate(30)
        asked = []
        code, _, _ = run(["write", "--image", self.img, "--device", "/dev/sdb", "--write"],
                         ask=lambda p: asked.append(p))
        self.assertEqual(code, cli.INTEGRITY_FAILED)
        self.assertEqual(asked, [])

    def test_user_hash_mismatch_blocks(self):
        self.assertEqual(self.w(["--write", "--sha256", "1" * 64])[0], cli.INTEGRITY_FAILED)

    def test_real_mode_needs_admin_and_never_prompts_for_password(self):
        asked = []
        code, _, err = run(["write", "--image", self.img, "--device", "/dev/sdb", "--write", "--no-simulate"],
                           ask=lambda p: asked.append(p), privileged=lambda: False)
        self.assertEqual(code, cli.NEEDS_ADMIN)
        self.assertEqual(asked, [])
        self.assertIn("never asks for or stores a password", err)

    def test_env_forces_simulation_over_no_simulate(self):
        with mock.patch("subprocess.run") as sr:
            code, out, _ = self.w(["--write", "--no-simulate"], env={runner.ENV_SIMULATE: "1"}, privileged=lambda: True)
        self.assertEqual(code, 0)
        self.assertIn("SIMULATION", out)
        self.assertFalse(sr.called)

    def test_real_mode_with_fakes_end_to_end(self):
        cmds = []

        class Dev(io.BytesIO):
            def __exit__(self, *a):
                return None
        disk = Dev()
        code, out, _ = self.w(["--write", "--no-simulate"], privileged=lambda: True,
                              run_cmd=lambda argv, **k: cmds.append(argv), open_device=lambda *a, **k: disk)
        self.assertEqual(code, 0)
        self.assertEqual(disk.getvalue()[:len(IMG)], IMG)
        self.assertIn("Volume Down", out)
        self.assertEqual(cmds, [["umount", "/dev/sdb1"], ["sync"]])

    def test_real_mode_verify_failure_exit_1(self):
        class Bad(io.BytesIO):
            def __exit__(self, *a):
                return None

            def read(self, n=-1):
                b = super().read(n)
                return b"\xff" + b[1:] if b and b[0] != 0xff else b[:0] + b
        disk = Bad()
        code, _, err = self.w(["--write", "--no-simulate"], privileged=lambda: True,
                              run_cmd=lambda *a, **k: None, open_device=lambda *a, **k: disk)
        self.assertEqual(code, 1)
        self.assertIn("Write failed", err)

    def test_spanish_output(self):
        code, out, _ = run(["--lang", "es", "write", "--image", self.img, "--device", "/dev/sdb"])
        self.assertIn("solo el plan", out)


if __name__ == "__main__":
    unittest.main()
