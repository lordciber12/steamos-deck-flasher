import string
import unittest

from steamos_deck_flasher import i18n
from steamos_deck_flasher import plan


def fields(s):
    return {f for _, f, _, _ in string.Formatter().parse(s) if f}


class I18nTests(unittest.TestCase):
    def test_key_parity(self):
        self.assertEqual(set(i18n.EN), set(i18n.ES))

    def test_placeholder_parity(self):
        for k in i18n.EN:
            self.assertEqual(fields(i18n.EN[k]), fields(i18n.ES[k]), k)

    def test_nothing_empty_and_spanish_differs(self):
        brands = {"app_title", "family_deck", "family_machine", "family_frame",
                  "done_opt_reimage", "done_opt_repair"}   # product names and Valve's on-screen menu labels are not translated
        same = [k for k in i18n.EN if i18n.EN[k] == i18n.ES[k] and k not in brands]
        self.assertEqual(same, [])
        for lang in i18n.LANGS:
            self.assertTrue(all(v.strip() for v in i18n.STRINGS[lang].values()))

    def test_t_formats_and_falls_back(self):
        self.assertIn("/dev/sdb", i18n.t("step_write", "es", device="/dev/sdb"))
        self.assertEqual(i18n.t("nope"), "nope")
        self.assertEqual(i18n.t("sim_notice", "xx"), i18n.EN["sim_notice"])

    def test_detect(self):
        self.assertEqual(i18n.detect_language({"LANG": "es_ES.UTF-8"}), "es")
        self.assertEqual(i18n.detect_language({"LANG": "de_DE"}), "en")
        self.assertEqual(i18n.detect_language({"STEAMOS_DECK_FLASHER_LANG": "es", "LANG": "en_US"}), "es")
        self.assertEqual(i18n.detect_language({}), "en")

    def test_keys_used_by_engine_exist(self):
        keys = ["chip_archive_intact", "chip_archive_damaged", "chip_user_hash_match", "chip_user_hash_mismatch",
                "chip_user_hash_invalid", "chip_no_valve_hash"]
        for k in keys:
            self.assertIn(k, i18n.EN)
        for r in ("excl_system_disk", "excl_not_a_disk", "excl_read_only", "excl_fixed_disk", "excl_too_small",
                  "warn_large_disk", "warn_usb_not_flagged_removable", "warn_sd_slot"):
            self.assertIn(r, i18n.EN)
        for k in ("need_root_linux", "need_admin_windows"):
            self.assertIn(k, i18n.EN)

    def test_every_plan_step_has_text(self):
        from tests.test_confirm_plan import lin, win
        for d in (lin(), win()):
            for s in plan.build_plan(d, "i").steps:
                self.assertIn("step_" + s.key, i18n.EN)
                i18n.EN["step_" + s.key].format(**dict(s.params))

    def test_honesty_strings(self):
        self.assertIn("NOT compared", i18n.EN["chip_no_valve_hash"])
        self.assertIn("Volume Down", i18n.EN["boot_steps"])
        self.assertIn("WIPES", i18n.EN["choose_option"])
        self.assertIn(i18n.EULA_URL, i18n.EN["eula_text"].format(url=i18n.EULA_URL))


if __name__ == "__main__":
    unittest.main()
