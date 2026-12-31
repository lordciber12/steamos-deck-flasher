import hashlib
import os
import subprocess
import tempfile
import threading
import unittest
from unittest import mock

from steamos_deck_flasher import i18n, runner, wizard, write_ctl
from steamos_deck_flasher.device_model import Device
from steamos_deck_flasher.integrity import ArchiveResult, chips
from steamos_deck_flasher.write_ctl import DONE, FAILED, PENDING, RUNNING, WriteController, map_error
from tests.test_runner import FakeDisk

GB = 10 ** 9
IMG = os.urandom(3000) + b"tail"
STICK = Device("/dev/sdb", "/dev/sdb", "linux", 64 * GB, model="Ultra", vendor="SanDisk", transport="usb",
               removable=True, mounted=(("/dev/sdb1", "/media/a"),))


class Rig:
    """A wizard parked on the write step with a good image and a typed confirmation, plus fakes for the system."""

    def __init__(self, test, simulate=True, env=None, confirm=True, device=STICK):
        tmp = tempfile.TemporaryDirectory()
        test.addCleanup(tmp.cleanup)
        self.img = os.path.join(tmp.name, "a.img")
        with open(self.img, "wb") as f:
            f.write(IMG)
        wz = self.wz = wizard.WizardController(env={} if env is None else env)
        wz.set_simulate(simulate)
        wz.select_family("deck")
        wz.set_local_image(self.img)
        res = ArchiveResult(True, "a" * 64, hashlib.sha256(IMG).hexdigest(), len(IMG))
        wz.apply_integrity(res, chips(res))
        wz.state.step = "usb"
        wz.set_devices([device])
        wz.select_device(device.id)
        if confirm:
            wz.set_typed(device.id)
        wz.state.step = "write"
        self.disk, self.cmds, self.opens = FakeDisk(), [], []
        self.sha = hashlib.sha256(IMG).hexdigest()

    def run_cmd(self, argv, **kw):
        self.cmds.append(list(argv))

    def open_device(self, path, mode, **kw):
        self.opens.append((path, mode))
        return self.disk

    def ctl(self, **kw):
        kw.setdefault("pace", 0)
        kw.setdefault("lister", lambda: [STICK])
        kw.setdefault("run_cmd", self.run_cmd)
        kw.setdefault("open_device", self.open_device)
        kw.setdefault("privileged", lambda: True)
        kw.setdefault("expected_sha256", lambda: self.sha)
        return WriteController(self.wz, **kw)


def finish(ctl):
    ctl.wait()
    ctl.pump()


class SimulationTests(unittest.TestCase):
    def test_simulation_never_touches_subprocess_or_devices(self):
        rig = Rig(self)
        with mock.patch("subprocess.run") as sr, mock.patch("subprocess.Popen") as po, mock.patch("os.system") as osys, \
                mock.patch("os.open") as oso, mock.patch("builtins.open", side_effect=AssertionError("open!")):
            ctl = WriteController(rig.wz, pace=0, run_cmd=None, open_device=None)    # real defaults, resolved under the patch
            self.assertTrue(ctl.start())
            finish(ctl)
        self.assertEqual(rig.wz.state.write_state, "done")
        self.assertFalse(sr.called or po.called or osys.called or oso.called)
        self.assertTrue(ctl.simulated and ctl.result.simulated)
        self.assertTrue(all(l.startswith(("SIMULATED", "RUN")) for l in ctl.log))

    def test_injected_fakes_are_never_called_in_simulation(self):
        rig = Rig(self)
        ctl = rig.ctl()
        ctl.start()
        finish(ctl)
        self.assertEqual((rig.cmds, rig.opens), ([], []))
        self.assertEqual(rig.disk.getvalue(), b"")

    def test_env_lock_forces_simulation_even_if_switch_off(self):
        rig = Rig(self, simulate=False, env={runner.ENV_SIMULATE: "1"})
        self.assertTrue(rig.wz.state.simulate)
        ctl = rig.ctl()
        self.assertTrue(ctl.will_simulate)
        ctl.start()
        finish(ctl)
        self.assertEqual((rig.cmds, rig.opens, rig.wz.state.write_state), ([], [], "done"))

    def test_simulated_device_cannot_be_written_for_real(self):
        rig = Rig(self, simulate=True, device=wizard.SIM_DEVICE)
        rig.wz.set_simulate(False)               # user flips the switch off with the demo device still selected
        ctl = rig.ctl(lister=lambda: [])
        ctl.start()
        finish(ctl)
        self.assertEqual((ctl.error_key, rig.opens, rig.cmds), ("write_err_safety", [], []))


class DemoDeviceTests(unittest.TestCase):
    def test_demo_device_plays_back_a_plan_in_simulation(self):
        rig = Rig(self, device=wizard.SIM_DEVICE)
        ctl = rig.ctl()
        self.assertTrue(ctl.start())
        finish(ctl)
        self.assertEqual(rig.wz.state.write_state, "done")
        texts = " ".join(i.text for i in ctl.items())
        self.assertIn("/dev/sim0", texts)
        self.assertNotIn("sdz", texts)
        self.assertEqual((rig.cmds, rig.opens), ([], []))


class GateTests(unittest.TestCase):
    def test_needs_typed_confirmation_and_write_step(self):
        rig = Rig(self, confirm=False)
        ctl = rig.ctl()
        self.assertFalse(ctl.start())
        self.assertEqual(rig.wz.state.write_state, "idle")
        rig.wz.set_typed("/dev/sdb")
        rig.wz.state.step = "usb"
        self.assertFalse(ctl.start())
        rig.wz.state.step = "write"
        self.assertTrue(ctl.start())
        self.assertFalse(ctl.start())             # not twice while running
        finish(ctl)

    def test_wrong_typed_text_does_not_start_a_real_write(self):
        rig = Rig(self, simulate=False, confirm=False)
        rig.wz.set_typed("yes")
        ctl = rig.ctl()
        self.assertFalse(ctl.start())
        self.assertEqual((rig.cmds, rig.opens), ([], []))


class RealRunTests(unittest.TestCase):
    def test_real_write_runs_plan_and_verifies(self):
        rig = Rig(self, simulate=False)
        ctl = rig.ctl()
        self.assertFalse(ctl.will_simulate)
        self.assertTrue(ctl.start())
        finish(ctl)
        self.assertEqual(rig.wz.state.write_state, "done")
        self.assertEqual(rig.cmds, [["umount", "/dev/sdb1"], ["sync"]])
        self.assertTrue(rig.disk.getvalue().startswith(IMG))
        self.assertTrue(ctl.result.verified and not ctl.simulated)
        self.assertEqual(ctl.statuses, [DONE] * 5)

    def test_missing_root_is_a_clear_error_and_nothing_runs(self):
        rig = Rig(self, simulate=False)
        ctl = rig.ctl(privileged=lambda: False)
        ctl.start()
        finish(ctl)
        self.assertEqual((rig.wz.state.write_state, ctl.error_key), ("failed", "need_root_linux"))
        self.assertEqual((rig.cmds, rig.opens), ([], []))
        self.assertIn("never asks", ctl.error_text("en"))            # no auto-elevation, no password prompt
        self.assertTrue(ctl.error_text("es"))

    def test_missing_admin_on_windows_key(self):
        win = Device("PhysicalDrive2", "\\\\.\\PhysicalDrive2", "windows", 64 * GB, model="Ultra", transport="usb",
                     removable=True)
        rig = Rig(self, simulate=False, device=win)
        ctl = rig.ctl(privileged=lambda: False, lister=lambda: [win])
        ctl.start()
        finish(ctl)
        self.assertEqual(ctl.error_key, "need_admin_windows")

    def test_device_gone_is_a_safety_error(self):
        rig = Rig(self, simulate=False)
        ctl = rig.ctl(lister=lambda: [])
        ctl.start()
        finish(ctl)
        self.assertEqual((ctl.error_key, rig.opens), ("write_err_safety", []))

    def test_command_failure_mapped(self):
        rig = Rig(self, simulate=False)

        def boom(argv, **kw):
            raise subprocess.CalledProcessError(32, argv)
        ctl = rig.ctl(run_cmd=boom)
        ctl.start()
        finish(ctl)
        self.assertEqual(ctl.error_key, "write_err_command")
        self.assertIn("umount", ctl.error_detail)
        self.assertEqual(ctl.statuses[1], FAILED)
        self.assertEqual(rig.opens, [])

    def test_readback_mismatch_is_reported_as_verify_failure(self):
        rig = Rig(self, simulate=False)

        class Corrupt(FakeDisk):
            def read(self, n=-1):
                return bytes(b ^ 1 for b in super().read(n))
        rig.disk = Corrupt()
        ctl = rig.ctl()
        ctl.start()
        finish(ctl)
        self.assertEqual((rig.wz.state.write_state, ctl.error_key), ("failed", "write_err_verify"))
        self.assertEqual(ctl.statuses[-1], FAILED)

    def test_image_differing_from_checked_hash_aborts(self):
        rig = Rig(self, simulate=False)
        ctl = rig.ctl(expected_sha256=lambda: "0" * 64)
        ctl.start()
        finish(ctl)
        self.assertEqual(ctl.error_key, "write_err_runner")

    def test_failed_run_can_be_retried(self):
        rig = Rig(self, simulate=False)
        ctl = rig.ctl(privileged=lambda: False)
        ctl.start()
        finish(ctl)
        ctl.privileged = lambda: True
        self.assertTrue(ctl.start())
        finish(ctl)
        self.assertEqual((rig.wz.state.write_state, ctl.error_key), ("done", ""))


class CancelTests(unittest.TestCase):
    def test_cancel_simulation(self):
        rig = Rig(self)
        ctl = rig.ctl(pace=5)                     # would take far too long; cancel must interrupt the wait
        self.assertTrue(ctl.start())
        ctl.cancel()
        finish(ctl)
        self.assertEqual((rig.wz.state.write_state, ctl.error_key), ("failed", "write_cancelled"))
        self.assertIsNone(ctl.result)

    def test_cancel_real_stops_before_writing(self):
        rig = Rig(self, simulate=False)
        holder = []

        def cancelling(argv, **kw):
            rig.cmds.append(list(argv))
            holder[0].cancel()
        ctl = rig.ctl(run_cmd=cancelling)
        holder.append(ctl)
        ctl.start()
        finish(ctl)
        self.assertEqual(ctl.error_key, "write_cancelled")
        self.assertEqual(rig.cmds, [["umount", "/dev/sdb1"]])        # sync never ran
        self.assertEqual(rig.disk.getvalue(), b"")

    def test_cancel_when_idle_is_harmless(self):
        rig = Rig(self)
        ctl = rig.ctl()
        ctl.cancel()
        self.assertTrue(ctl.start())
        finish(ctl)
        self.assertEqual(rig.wz.state.write_state, "done")


class ProgressTests(unittest.TestCase):
    def test_checklist_follows_plan_steps(self):
        rig = Rig(self)
        ctl = rig.ctl()
        self.assertTrue(ctl.prepare())
        items = ctl.items("en")
        self.assertEqual([i.status for i in items], [PENDING] * 5)
        self.assertEqual([s.key for s in ctl.plan.steps], ["privilege", "unmount", "write", "sync", "verify"])
        self.assertIn("/dev/sdb1", items[1].text)
        self.assertNotEqual(items[2].text, ctl.items("es")[2].text)

    def test_overall_progress_is_monotonic_and_ends_at_one(self):
        rig = Rig(self)
        gate = threading.Event()
        ctl = rig.ctl(pace=0.01)
        seen, statuses = [], []
        rig.wz.subscribe(lambda: (seen.append(rig.wz.write_overall), statuses.append(tuple(ctl.statuses))))
        ctl.start()
        while rig.wz.state.write_state == "running":
            ctl.pump()
            gate.wait(0.005)
        ctl.wait()
        ctl.pump()
        self.assertEqual(seen, sorted(seen))
        self.assertEqual(rig.wz.write_overall, 1.0)
        self.assertGreater(len(set(seen)), 5)                      # it really ticked, not one jump
        self.assertEqual(rig.wz.state.write_kinds, ("privilege", "command", "write", "command", "verify"))
        self.assertTrue(any(st[2] == RUNNING for st in statuses))
        self.assertEqual(ctl.statuses, [DONE] * 5)

    def test_real_progress_reports_write_and_verify_fractions(self):
        rig = Rig(self, simulate=False)
        ctl = rig.ctl()
        fr = []
        rig.wz.subscribe(lambda: fr.append((rig.wz.state.write_index, rig.wz.state.write_fraction)))
        ctl.start()
        finish(ctl)
        self.assertIn((2, 1.0), fr)
        self.assertIn((4, 1.0), fr)

    def test_stale_messages_are_dropped(self):
        rig = Rig(self)
        ctl = rig.ctl()
        ctl.q.put((99, "done", None))
        self.assertEqual(ctl.pump(), 0)


class ErrorMappingTests(unittest.TestCase):
    def test_mapping(self):
        from steamos_deck_flasher import writer
        cases = [
            (runner.NeedsPrivilege("need_root_linux"), "", "need_root_linux"),
            (writer.WriteCancelled("x"), "write", "write_cancelled"),
            (runner.SafetyError("x"), "", "write_err_safety"),
            (PermissionError(13, "denied"), "write", "need_root_linux"),
            (runner.RunnerError("bad"), "verify", "write_err_verify"),
            (runner.RunnerError("bad"), "write", "write_err_runner"),
            (subprocess.CalledProcessError(1, ["umount", "/dev/sdb1"]), "command", "write_err_command"),
            (EOFError("short"), "write", "write_err_image"),
            (writer.WriteError("full"), "write", "write_err_io"),
            (OSError(5, "io"), "write", "write_err_io"),
            (ValueError("?"), "", "write_err_unknown"),
        ]
        for exc, kind, key in cases:
            self.assertEqual(map_error(exc, kind)[0], key, exc)
        self.assertEqual(map_error(PermissionError(), "write", "windows")[0], "need_admin_windows")

    def test_every_error_key_has_both_languages(self):
        for k in ("write_cancelled", "write_err_plan", "write_err_safety", "write_err_verify", "write_err_runner",
                  "write_err_command", "write_err_io", "write_err_image", "write_err_unknown", "need_root_linux"):
            for lang in i18n.LANGS:
                self.assertTrue(i18n.t(k, lang, detail="x"))


if __name__ == "__main__":
    unittest.main()
