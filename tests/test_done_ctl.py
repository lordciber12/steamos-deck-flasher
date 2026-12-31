import string
import unittest

from steamos_deck_flasher import done_ctl, i18n, wizard
from steamos_deck_flasher.done_ctl import DoneController
from tests.test_write_ctl import STICK


def make(family="deck", simulated=None, device=STICK):
    wz = wizard.WizardController(env={})
    if family:
        wz.select_family(family)
    wz.state.device = device
    return wz, DoneController(wz, None if simulated is None else (lambda: simulated))


class DoneControllerTests(unittest.TestCase):
    def test_unknown_simulation_state_is_treated_as_simulation(self):
        _, c = make()
        self.assertTrue(c.simulated)
        self.assertEqual(c.view().banner_key, "done_banner_sim")

    def test_simulation_view_says_so_clearly(self):
        _, c = make(simulated=True)
        v = c.view()
        self.assertEqual((v.title_key, v.banner_key, v.boot_title_key),
                         ("done_title_sim", "done_banner_sim", "done_boot_title_sim"))
        for lang in i18n.LANGS:
            banner = c.text(v.banner_key, lang)
            self.assertTrue(banner.startswith(("THIS WAS ONLY A SIMULATION", "ESTO FUE SOLO UNA SIMULACI")), banner)
        self.assertIn("NOT boot", c.text(v.banner_key, "en"))
        self.assertNotIn("verified", c.text(v.banner_key, "en").lower())

    def test_real_view_names_the_device(self):
        _, c = make(simulated=False)
        v = c.view()
        self.assertEqual((v.title_key, v.banner_key), ("done_title_real", "done_banner_real"))
        self.assertIn("/dev/sdb", c.text(v.banner_key, "en"))
        self.assertIn("verified by read-back", c.text(v.banner_key, "en"))

    def test_deck_steps_and_options(self):
        _, c = make("deck")
        v = c.view()
        text = " ".join(c.text(k) for k in v.steps)
        self.assertIn("Volume Down", text)
        self.assertIn("Power", text)
        self.assertIn("USB", text)
        self.assertEqual(v.notes, ())
        names = [c.text(n) for n, _ in v.options]
        self.assertEqual(names, ["Re-image", "Repair", "Recovery tools"])
        self.assertIn("WIPES EVERYTHING", c.text(v.options[0][1]))
        self.assertIn("keep your games and data", c.text(v.options[1][1]))

    def test_machine_and_frame_variants(self):
        for fam, qdl in (("machine", False), ("frame", True)):
            _, c = make(fam)
            v = c.view()
            self.assertEqual(v.steps, done_ctl.OTHER_STEPS)
            self.assertNotIn("Volume Down", " ".join(c.text(k) for k in v.steps))
            self.assertIn("Steam " + fam.capitalize(), c.text(v.steps[0]))
            self.assertIn("done_note_other", v.notes)
            self.assertEqual("done_note_frame_qdl" in v.notes, qdl)
            self.assertTrue(v.help_url.startswith("https://help.steampowered.com/"))
        _, c = make("frame")
        self.assertIn("QDL", c.text("done_note_frame_qdl"))
        self.assertIn("does not do it", c.text("done_note_frame_qdl"))     # mentioned only, never performed

    def test_no_family_falls_back_to_deck(self):
        _, c = make("")
        self.assertEqual(c.view().family, "deck")

    def test_start_over_resets_but_keeps_simulation_choice(self):
        wz, c = make("frame", simulated=True)
        wz.set_simulate(False)
        c.start_over()
        self.assertEqual((wz.state.step, wz.state.family, wz.state.device), ("welcome", "", None))
        self.assertFalse(wz.state.simulate)

    def test_all_done_keys_exist_in_both_languages_with_same_placeholders(self):
        keys = {k for k in i18n.EN if k.startswith("done_")}
        self.assertGreater(len(keys), 20)
        for k in keys:
            self.assertIn(k, i18n.ES)
            f = lambda s: {x for _, x, _, _ in string.Formatter().parse(s) if x}   # noqa: E731
            self.assertEqual(f(i18n.EN[k]), f(i18n.ES[k]), k)
        _, c = make("frame", simulated=False)
        v = c.view()
        used = {v.title_key, v.banner_key, v.boot_title_key, "done_menu_title", "done_help_link", "done_btn_again",
                "done_btn_close", *v.steps, *v.notes, *[k for o in v.options for k in o]}
        for lang in i18n.LANGS:
            for k in used:
                self.assertTrue(c.text(k, lang).strip())
                self.assertNotIn("{", c.text(k, lang))


if __name__ == "__main__":
    unittest.main()
