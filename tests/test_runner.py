import bz2
import hashlib
import io
import os
import tempfile
import unittest
from unittest import mock

from steamos_deck_flasher import plan as P
from steamos_deck_flasher import runner as R
from steamos_deck_flasher.device_model import Device

GB = 10 ** 9
IMG = os.urandom(3000) + b"tail"


def dev(**kw):
    d = dict(id="/dev/sdb", path="/dev/sdb", platform="linux", size=64 * GB, model="Ultra",
             transport="usb", removable=True, mounted=(("/dev/sdb1", "/media/a"),))
    d.update(kw)
    return Device(**d)


class FakeDisk(io.BytesIO):
    def close(self):
        self.flush()

    def __exit__(self, *a):
        return None


class Sim(unittest.TestCase):
    def test_default_is_simulation_and_touches_nothing(self):
        plan = P.build_plan(dev(), "/nonexistent.img.bz2", 1000)
        with mock.patch("subprocess.run") as sr, mock.patch("subprocess.Popen") as po, \
                mock.patch("builtins.open", side_effect=AssertionError("open!")), \
                mock.patch("os.system") as osys:
            res = R.run_plan(plan, env={})
        self.assertTrue(res.simulated and res.ok)
        self.assertFalse(sr.called or po.called or osys.called)
        self.assertEqual(len(res.log), len(plan.steps))
        self.assertTrue(all(l.startswith("SIMULATED") for l in res.log))
        self.assertIn("SIMULATED unmount umount /dev/sdb1", res.log)

    def test_env_forces_simulation_even_if_real_requested(self):
        plan = P.build_plan(dev(), "x.img.bz2")
        calls = []
        res = R.run_plan(plan, simulate=False, env={R.ENV_SIMULATE: "1"},
                         run_cmd=lambda *a, **k: calls.append(a), open_device=lambda *a, **k: calls.append(a))
        self.assertTrue(res.simulated)
        self.assertEqual(calls, [])

    def test_resolve(self):
        self.assertTrue(R.resolve_simulation(None, {}))
        self.assertTrue(R.resolve_simulation(True, {}))
        self.assertFalse(R.resolve_simulation(False, {}))
        self.assertFalse(R.resolve_simulation(False, {R.ENV_SIMULATE: "0"}))
        for v in ("1", "true", "YES", " on "):
            self.assertTrue(R.resolve_simulation(False, {R.ENV_SIMULATE: v}))

    def test_windows_simulation(self):
        d = Device(id="PhysicalDrive2", path="\\\\.\\PhysicalDrive2", platform="windows", size=64 * GB,
                   removable=True)
        res = R.run_plan(P.build_plan(d, "x.img.zip"), env={})
        self.assertTrue(res.simulated)
        self.assertTrue(any("clear_disk" in l for l in res.log))


class Real(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.img = os.path.join(self.tmp.name, "a.img.bz2")
        with open(self.img, "wb") as f:
            f.write(bz2.compress(IMG))
        self.disk = FakeDisk()
        self.cmds = []
        self.plan = P.build_plan(dev(), self.img, len(IMG))

    def tearDown(self):
        self.tmp.cleanup()

    def go(self, **kw):
        args = dict(simulate=False, env={}, run_cmd=lambda argv, **k: self.cmds.append(argv),
                    open_device=lambda path, mode, buffering=0: self.disk,
                    privileged=lambda: True, revalidate=lambda d: d)
        args.update(kw)
        return R.run_plan(self.plan, **args)

    def test_full_real_run_with_fake_device(self):
        res = self.go()
        self.assertTrue(res.ok and res.verified and not res.simulated)
        self.assertEqual(self.disk.getvalue()[:len(IMG)], IMG)
        self.assertEqual(res.sha256, hashlib.sha256(IMG).hexdigest())
        self.assertEqual(self.cmds, [["umount", "/dev/sdb1"], ["sync"]])

    def test_needs_privilege(self):
        with self.assertRaises(R.NeedsPrivilege) as cm:
            self.go(privileged=lambda: False)
        self.assertEqual(str(cm.exception), "need_root_linux")
        self.assertEqual(self.cmds, [])

    def test_windows_privilege_key(self):
        self.assertEqual(R.privilege_message_key("windows"), "need_admin_windows")

    def test_requires_revalidate(self):
        with self.assertRaises(R.SafetyError):
            self.go(revalidate=None)
        self.assertEqual(self.cmds, [])

    def test_revalidate_device_gone_or_changed(self):
        for fresh in (None, dev(size=32 * GB), dev(id="/dev/sdc", path="/dev/sdc"), dev(system=True)):
            with self.assertRaises(R.SafetyError):
                self.go(revalidate=lambda d, f=fresh: f)
        self.assertEqual(self.cmds, [])

    def test_verification_failure_is_reported(self):
        class Bad(FakeDisk):
            def read(self, n=-1):
                b = super().read(n)
                return bytes([b[0] ^ 1]) + b[1:] if b else b
        self.disk = Bad()
        with self.assertRaises(R.RunnerError):
            self.go()

    def test_checked_image_mismatch_aborts(self):
        with self.assertRaises(R.RunnerError):
            self.go(expected_image_sha256="0" * 64)

    def test_privilege_probe_does_not_elevate(self):
        with mock.patch("subprocess.run") as sr:
            R.is_privileged("linux")
        self.assertFalse(sr.called)


if __name__ == "__main__":
    unittest.main()
