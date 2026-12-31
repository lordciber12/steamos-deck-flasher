"""Real Tk smoke tests for pages 1-3 (welcome, image, usb). Skipped without tkinter or a display."""
import bz2
import os
import tempfile
import time
import unittest

from steamos_deck_flasher.device_model import Device
from tests.test_gui_smoke import HAVE_GUI, pump
from tests.test_image_ctl import IMG, fake_downloader

GB = 10 ** 9
STICK = Device("/dev/sdb", "/dev/sdb", "linux", 64 * GB, model="Ultra", vendor="SanDisk", transport="usb", removable=True)
SYSTEM = Device("/dev/sda", "/dev/sda", "linux", 512 * GB, model="SSD", transport="sata", system=True)


def wait_for(app, cond, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not cond():
        pump(app, .05)
    return cond()


@unittest.skipUnless(HAVE_GUI, "needs tkinter and a display (try: xvfb-run -a python -m unittest)")
class PagesSmoke(unittest.TestCase):
    def make(self, devices=(STICK, SYSTEM), lang="en", simulate=False):
        from steamos_deck_flasher.gui.app import App
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        deps = {"downloader": fake_downloader(bz2.compress(IMG)), "resolver": lambda f: "https://x/a.img.bz2",
                "dest_dir": tmp.name, "lister": lambda: list(devices)}
        app = App(lang=lang, env={}, deps=deps)
        self.addCleanup(app.destroy)
        app.wizard.set_simulate(simulate)
        app.update()
        return app

    def goto(self, app, step):
        app.wizard.state.step = step
        app.wizard._changed()
        pump(app, .45)

    def test_image_page_eula_gate_download_and_chips(self):
        app = self.make()
        app.wizard.select_family("deck")
        app.go_next()
        pump(app, .45)
        page = app.pages["image"]
        self.assertEqual(app.current, "image")
        self.assertFalse(page.eula_var.get())                 # unchecked by default
        self.assertFalse(page.dl_btn.enabled)                 # Download disabled until ticked
        page.dl_btn.invoke()
        self.assertEqual(app.wizard.state.download_state, "idle")
        self.assertFalse(app.next_btn.enabled)
        page.eula_box.invoke()                                # a real click on the checkbox
        pump(app, .1)
        self.assertTrue(page.dl_btn.enabled)
        page.dl_btn.invoke()
        self.assertTrue(wait_for(app, lambda: app.wizard.state.integrity == "ok"))
        pump(app, .2)
        kinds = [(c.kind) for c in page.chip_box.winfo_children()]
        self.assertEqual(kinds, ["green", "amber"])
        self.assertTrue(app.next_btn.enabled)
        page.exp_var.set("0" * 64)                            # wrong expected hash -> red, Next blocked
        pump(app, .2)
        self.assertEqual([c.kind for c in page.chip_box.winfo_children()], ["green", "red", "amber"])
        self.assertFalse(app.next_btn.enabled)
        page.exp_var.set("")
        pump(app, .2)
        self.assertTrue(app.next_btn.enabled)

    def test_image_page_local_file(self):
        app = self.make()
        app.wizard.select_family("deck")
        self.goto(app, "image")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.img.bz2")
            with open(p, "wb") as f:
                f.write(bz2.compress(IMG))
            app.pages["image"].ctl.use_local(p)
            self.assertTrue(wait_for(app, lambda: app.wizard.state.integrity == "ok"))
        self.assertTrue(app.next_btn.enabled)

    def test_usb_cards_filter_select_and_typed_modal(self):
        app = self.make()
        app.wizard.select_family("deck")
        from steamos_deck_flasher.integrity import ArchiveResult, chips
        res = ArchiveResult(True, "a" * 64, "b" * 64, 3 * GB)
        app.wizard.accept_eula(True)
        app.wizard.set_local_image("x.img.bz2")
        app.wizard.apply_integrity(res, chips(res))
        self.goto(app, "usb")
        page = app.pages["usb"]
        self.assertEqual(list(page.cards), ["/dev/sdb"])      # system disk never shown
        self.assertIsNone(app.wizard.state.device)            # nothing preselected
        self.assertFalse(app.next_btn.enabled)
        page.cards["/dev/sdb"].command()
        pump(app, .1)
        self.assertTrue(app.next_btn.enabled)
        app.go_next()                                          # opens the modal instead of advancing
        pump(app, .1)
        self.assertEqual(app.wizard.state.step, "usb")
        modal = page.modal
        self.assertIsNotNone(modal)
        for wrong in ("yes", "all", "/dev/sdc", "Ultra"):
            modal.var.set(wrong)
            modal.confirm()
            self.assertIsNotNone(page.modal, wrong)
            self.assertFalse(modal.ok.enabled)
        modal.var.set("/dev/sdb")
        self.assertTrue(modal.ok.enabled)
        modal.confirm()
        pump(app, .45)
        self.assertEqual(app.wizard.state.step, "write")
        self.assertTrue(app.wizard.device_confirmed)

    def test_usb_modal_cancel_stays(self):
        app = self.make()
        app.wizard.select_family("deck")
        from steamos_deck_flasher.integrity import ArchiveResult, chips
        res = ArchiveResult(True, "a" * 64, "b" * 64, 3 * GB)
        app.wizard.set_local_image("x.img.bz2")
        app.wizard.apply_integrity(res, chips(res))
        self.goto(app, "usb")
        app.pages["usb"].cards["/dev/sdb"].command()
        app.go_next()
        app.pages["usb"].modal.cancel()
        pump(app, .2)
        self.assertEqual(app.wizard.state.step, "usb")
        self.assertFalse(app.wizard.device_confirmed)

    def test_usb_empty_state_refresh_and_simulation_switch(self):
        devices = []
        app = self.make(devices)
        app.wizard.select_family("deck")
        self.goto(app, "usb")
        page = app.pages["usb"]
        self.assertEqual(page.cards, {})
        self.assertTrue(page.list.winfo_children())            # empty-state illustration is drawn
        devices.append(STICK)
        page.refresh_btn.invoke()
        pump(app, .1)
        self.assertEqual(list(page.cards), ["/dev/sdb"])
        self.assertFalse(page.sim_switch.value)
        page.sim_switch.toggle()                               # simulation switch on the page itself
        pump(app, .3)
        self.assertTrue(app.wizard.state.simulate)
        self.assertEqual(sorted(page.cards), ["/dev/sdb", "/dev/sim0"])

    def test_language_switch_on_pages(self):
        app = self.make()
        app.wizard.select_family("deck")
        self.goto(app, "image")
        en = app.pages["image"].title.cget("text")
        self.goto(app, "usb")
        en_usb = app.pages["usb"].title.cget("text")
        app.toggle_lang()
        pump(app, .1)
        self.assertNotEqual(app.pages["image"].title.cget("text"), en)
        self.assertNotEqual(app.pages["usb"].title.cget("text"), en_usb)

    def test_walk_pages_1_to_3_via_preview(self):
        app = self.make(simulate=True)
        for step in ("image", "usb"):
            if app.wizard.state.step == "welcome":
                app.wizard.select_family("deck")
            else:
                app.preview_step()
            app.go_next()
            pump(app, .45)
            self.assertEqual(app.current, step)


if __name__ == "__main__":
    unittest.main()
