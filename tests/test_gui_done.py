"""Tk smoke tests for the Done page and an end-to-end walk of all five pages in simulation.
Skipped without tkinter or a display (run under xvfb-run). Uses a fake image download and fake devices only."""
import bz2
import tempfile
import unittest

from tests.test_gui_pages import STICK, wait_for
from tests.test_gui_smoke import HAVE_GUI, pump
from tests.test_image_ctl import IMG, fake_downloader


@unittest.skipUnless(HAVE_GUI, "needs tkinter and a display (try: xvfb-run -a python -m unittest)")
class DonePageSmoke(unittest.TestCase):
    def make(self, lang="en", simulate=True):
        from steamos_deck_flasher.gui.app import App
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.calls = []
        deps = {"downloader": fake_downloader(bz2.compress(IMG)), "resolver": lambda f: "https://x/a.img.bz2",
                "dest_dir": tmp.name, "lister": lambda: [STICK], "pace": 0.02, "privileged": lambda: True,
                "run_cmd": lambda *a, **k: self.calls.append(a), "open_device": lambda *a, **k: self.calls.append(a)}
        app = App(lang=lang, env={}, deps=deps)
        self.addCleanup(app.destroy)
        app.wizard.set_simulate(simulate)
        app.update()
        return app

    def walk_to_done(self, app, family="deck"):
        """Drive the real pages with the mouse-equivalent calls; nothing is pre-filled except the family card click."""
        app.pages["welcome"].cards[family].command()
        app.go_next()
        pump(app, .45)
        image = app.pages["image"]
        image.eula_box.invoke()
        pump(app, .1)
        image.dl_btn.invoke()
        self.assertTrue(wait_for(app, lambda: app.wizard.state.integrity == "ok"))
        app.go_next()
        pump(app, .45)
        usb = app.pages["usb"]
        usb.cards[STICK.id].command()
        pump(app, .1)
        app.go_next()
        pump(app, .1)
        usb.modal.var.set(STICK.id)
        usb.modal.confirm()
        pump(app, .45)
        self.assertEqual(app.current, "write")
        app.pages["write"].start_btn.invoke()
        self.assertTrue(wait_for(app, lambda: app.wizard.state.write_state == "done"))
        pump(app, .2)
        app.go_next()
        pump(app, .45)

    def test_walk_all_five_pages_in_simulation(self):
        app = self.make()
        seen = [app.current]
        self.assertEqual(seen, ["welcome"])
        self.walk_to_done(app)
        self.assertEqual(app.current, "done")
        self.assertEqual(app.sidebar.active, "done")
        self.assertEqual(self.calls, [])                       # no command run, no device opened
        page = app.pages["done"]
        self.assertTrue(page.ctl.simulated)
        self.assertIn("ONLY A SIMULATION", page.banner.cget("text"))
        self.assertIn("NOT boot", page.banner.cget("text"))
        self.assertIn("simulation", page.title.cget("text").lower())
        self.assertFalse(app.next_btn.enabled)
        self.assertFalse(app.back_btn.enabled)
        shown = " ".join(w.cget("text") for box in (page.left, page.right) for w in box.winfo_children())
        for needle in ("Volume Down", "Power", "Re-image", "WIPES EVERYTHING", "Repair", "Recovery tools"):
            self.assertIn(needle, shown)

    def test_other_families_and_language(self):
        app = self.make()
        self.walk_to_done(app, "frame")
        page = app.pages["done"]
        self.assertIn("QDL", page.notes.cget("text"))
        self.assertNotIn("Volume Down", " ".join(w.cget("text") for w in page.left.winfo_children()))
        en_title = page.title.cget("text")
        app.toggle_lang()
        pump(app, .1)
        self.assertNotEqual(page.title.cget("text"), en_title)
        self.assertIn("SIMULACI", page.banner.cget("text"))
        self.assertEqual(page.again_btn.text, "Empezar de nuevo")

    def test_real_mode_page_shows_success_not_simulation(self):
        app = self.make(simulate=False)
        app.wizard.state.family = "deck"
        app.pages["write"].ctl.simulated = False               # as after a real, verified write (fake devices here)
        app.wizard.state.device = STICK
        app.wizard.state.step = "done"
        app.wizard._changed()
        pump(app, .45)
        page = app.pages["done"]
        self.assertIn("verified by read-back", page.banner.cget("text"))
        self.assertIn("/dev/sdb", page.banner.cget("text"))
        self.assertNotIn("SIMULATION", page.banner.cget("text"))

    def test_content_fits_at_minimum_window_size_in_both_languages(self):
        for family in ("deck", "frame"):
            for lang in ("en", "es"):
                app = self.make(lang=lang)
                app.geometry("900x600")
                app.wizard.select_family(family)
                app.wizard.state.device = STICK
                app.wizard.state.step = "done"
                app.wizard._changed()
                pump(app, .5)
                page = app.pages["done"]
                self.assertLessEqual(page.winfo_reqheight(), page.winfo_height(), (family, lang))

    def test_start_over_returns_to_welcome(self):
        app = self.make()
        self.walk_to_done(app)
        app.pages["done"].again_btn.invoke()
        pump(app, .45)
        self.assertEqual(app.current, "welcome")
        self.assertEqual(app.wizard.state.family, "")
        self.assertFalse(app.pages["image"].eula_var.get())
        self.assertFalse(app.next_btn.enabled)


if __name__ == "__main__":
    unittest.main()
