"""Real Tk smoke tests. Skipped cleanly when tkinter or a display is unavailable (run under xvfb-run)."""
import time
import unittest

try:
    import tkinter as tk
except ImportError:  # pragma: no cover
    tk = None

from steamos_deck_flasher import runner, wizard
from steamos_deck_flasher.gui import icons, theme


def _display_ok():
    if tk is None:
        return False
    try:
        r = tk.Tk()
        r.destroy()
        return True
    except tk.TclError:
        return False


HAVE_GUI = _display_ok()


def pump(root, seconds=.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.01)


@unittest.skipUnless(HAVE_GUI, "needs tkinter and a display (try: xvfb-run -a python -m unittest)")
class GuiSmoke(unittest.TestCase):
    def make(self, env=None, lang="en", deps=None):
        from steamos_deck_flasher.gui.app import App
        app = App(lang=lang, env={} if env is None else env, deps={"lister": lambda: [], **(deps or {})})
        self.addCleanup(app.destroy)
        app.update()
        return app

    def test_window_basics(self):
        app = self.make()
        self.assertEqual(app.minsize(), (900, 600))
        self.assertEqual(app.cget("bg"), theme.BG)
        self.assertEqual(app.wizard.state.step, "welcome")
        self.assertFalse(app.next_btn.enabled)
        self.assertFalse(app.back_btn.enabled)

    def test_welcome_cards_select_and_unlock_next(self):
        app = self.make()
        page = app.pages["welcome"]
        self.assertEqual(sorted(page.cards), sorted(wizard.FAMILIES))
        page.cards["frame"].command()
        pump(app, .1)
        self.assertEqual(app.wizard.state.family, "frame")
        self.assertTrue(page.cards["frame"].selected)
        self.assertFalse(page.cards["deck"].selected)
        self.assertTrue(app.next_btn.enabled)

    def test_hover_animates(self):
        app = self.make()
        card = app.pages["welcome"].cards["deck"]
        card.event_generate("<Enter>")
        pump(app, .4)
        self.assertGreater(card.hover, .9)
        card.event_generate("<Leave>")
        pump(app, .4)
        self.assertLess(card.hover, .1)

    def test_enter_and_escape_navigate(self):
        app = self.make()
        app.wizard.select_family("deck")
        app.event_generate("<Return>")
        app.focus_force()
        app.update()
        app._key(app.go_next)
        pump(app, .5)
        self.assertEqual(app.wizard.state.step, "image")
        app._key(app.go_back)
        pump(app, .5)
        self.assertEqual(app.wizard.state.step, "welcome")

    def test_walk_through_all_pages_with_transitions(self):
        app = self.make()
        for expected in wizard.STEPS[1:]:
            app.preview_step()
            app.go_next()
            pump(app, .45)
            self.assertEqual(app.current, expected)
            self.assertEqual(app.sidebar.active, expected)
            self.assertEqual(app.pages[expected].winfo_manager(), "place")
        self.assertEqual(sum(1 for p in app.pages.values() if p.winfo_manager()), 1)

    def test_language_switch_changes_text(self):
        app = self.make(lang="en")
        en = app.pages["welcome"].title.cget("text")
        app.toggle_lang()
        self.assertEqual(app.lang, "es")
        self.assertNotEqual(app.pages["welcome"].title.cget("text"), en)
        self.assertEqual(app.next_btn.text, "Siguiente")

    def test_simulation_switch_and_env_lock(self):
        app = self.make()
        app.sim_switch.toggle()
        self.assertFalse(app.wizard.state.simulate)
        app = self.make({runner.ENV_SIMULATE: "1"})
        app.sim_switch.toggle()
        self.assertTrue(app.wizard.state.simulate)
        self.assertTrue(app.sim_switch.value)

    def test_all_icons_draw_and_recolor(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        c = tk.Canvas(root, width=80, height=80)
        for name in icons.ICONS:
            c.delete("all")
            icons.draw(c, name, 40, 40, 60, theme.BLUE, "t")
            self.assertGreater(len(c.find_withtag("t")), 0, name)
            icons.recolor(c, "t", theme.TEAL)
        for name in icons.REQUIRED:
            self.assertIn(name, icons.ICONS)

    def test_widgets(self):
        from steamos_deck_flasher.gui import widgets
        root = tk.Tk()
        self.addCleanup(root.destroy)
        hits = []
        b = widgets.RoundedButton(root, "Go", lambda: hits.append(1))
        b.pack()
        b.invoke()
        b.set_enabled(False)
        b.invoke()
        self.assertEqual(hits, [1])
        bar = widgets.AnimatedProgressBar(root)
        bar.pack()
        bar.set_value(.8)
        pump(root, 1.5)
        self.assertAlmostEqual(bar.shown, .8, places=2)
        for kind in ("green", "amber", "red"):
            widgets.StatusChip(root, "chip " + kind, kind).pack()
        widgets.Toast(root, "hello")
        root.update()

    def test_dark_modal_needs_exact_typed_text(self):
        from steamos_deck_flasher.gui.widgets import DarkModal
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.update()
        results = []
        m = DarkModal(root, "Erase?", "All data will be lost", lambda s: s == "/dev/sdb", results.append)
        m.update()
        self.assertFalse(m.ok.enabled)
        m.var.set("yes")
        m.confirm()
        self.assertEqual(results, [])
        m.var.set("/dev/sdb")
        self.assertTrue(m.ok.enabled)
        m.confirm()
        self.assertEqual(results, [True])
        m2 = DarkModal(root, "Erase?", "x", lambda s: True, results.append)
        m2.cancel()
        self.assertEqual(results, [True, False])

    def test_step_sidebar_states(self):
        app = self.make()
        sb = app.sidebar
        self.assertEqual(sb.active, "welcome")
        app.wizard.select_family("deck")
        app.go_next()
        pump(app, .4)
        self.assertEqual(sb.active, "image")
        self.assertGreater(len(sb.find_withtag("ic")), 0)


if __name__ == "__main__":
    unittest.main()
