"""Tk smoke tests for the Write page. Skipped without tkinter or a display (run under xvfb-run)."""
import hashlib
import unittest

from steamos_deck_flasher.integrity import ArchiveResult, chips
from tests.test_gui_pages import STICK, wait_for
from tests.test_gui_smoke import HAVE_GUI, pump


@unittest.skipUnless(HAVE_GUI, "needs tkinter and a display (try: xvfb-run -a python -m unittest)")
class WritePageSmoke(unittest.TestCase):
    def make(self, simulate=True, **deps):
        from steamos_deck_flasher.gui.app import App
        self.calls = []
        base = {"lister": lambda: [STICK], "pace": 0.03, "privileged": lambda: False,
                "run_cmd": lambda *a, **k: self.calls.append(a), "open_device": lambda *a, **k: self.calls.append(a)}
        base.update(deps)
        app = App(lang="en", env={}, deps=base)
        self.addCleanup(app.destroy)
        wz = app.wizard
        wz.set_simulate(simulate)
        wz.select_family("deck")
        wz.set_local_image("x.img")
        res = ArchiveResult(True, "a" * 64, hashlib.sha256(b"x").hexdigest(), 3 * 10 ** 9)
        wz.apply_integrity(res, chips(res))
        wz.state.step = "usb"
        wz.set_devices([STICK])
        wz.select_device(STICK.id)
        wz.set_typed(STICK.id)
        wz.state.step = "write"
        wz._changed()
        pump(app, .45)
        return app

    def test_simulated_run_ticks_checklist_and_enables_next(self):
        app = self.make()
        page = app.pages["write"]
        self.assertEqual(app.current, "write")
        self.assertTrue(page.start_btn.enabled)
        self.assertFalse(app.next_btn.enabled)
        self.assertEqual(len(page.steps_box.winfo_children()), 4)       # privilege, write, sync, verify
        page.start_btn.invoke()
        self.assertTrue(wait_for(app, lambda: app.wizard.state.write_state == "done"))
        pump(app, .2)
        self.assertEqual(app.wizard.write_overall, 1.0)
        self.assertEqual(page.bar.target, 1.0)
        self.assertEqual(page.pct.cget("text"), "100%")
        self.assertIn("SIMULATION", page.msg.cget("text"))
        self.assertTrue(app.next_btn.enabled)
        self.assertEqual(self.calls, [])                                # nothing was run or opened
        self.assertIn("SIMULATED write", page.logbox.get("1.0", "end"))

    def test_cancel_button_stops_the_run(self):
        app = self.make(pace=5)
        page = app.pages["write"]
        page.start_btn.invoke()
        pump(app, .2)
        self.assertTrue(page.cancel_btn.winfo_ismapped())
        self.assertFalse(app.back_btn.enabled)
        page.cancel_btn.invoke()
        self.assertTrue(wait_for(app, lambda: app.wizard.state.write_state == "failed"))
        pump(app, .2)
        self.assertEqual(page.ctl.error_key, "write_cancelled")
        self.assertTrue(app.back_btn.enabled)
        self.assertFalse(app.next_btn.enabled)

    def test_real_mode_without_root_shows_clear_error(self):
        app = self.make(simulate=False)
        page = app.pages["write"]
        self.assertIn("REAL WRITE", page.sub.cget("text"))
        page.start_btn.invoke()
        self.assertTrue(wait_for(app, lambda: app.wizard.state.write_state == "failed"))
        pump(app, .2)
        self.assertIn("needs root", page.msg.cget("text"))
        self.assertEqual(self.calls, [])

    def test_language_switch_retranslates(self):
        app = self.make()
        page = app.pages["write"]
        en = page.title.cget("text")
        app.toggle_lang()
        pump(app, .1)
        self.assertNotEqual(page.title.cget("text"), en)


if __name__ == "__main__":
    unittest.main()
