import io
import sys
import unittest
from unittest import mock

from steamos_deck_flasher import cli, i18n
from steamos_deck_flasher.gui import launch


class LaunchTests(unittest.TestCase):
    def test_no_tkinter_is_friendly_exit_2(self):
        err = io.StringIO()
        with mock.patch.object(launch, "_import_tk", side_effect=ImportError("no tkinter")):
            code = launch.run(lang="en", env={"DISPLAY": ":0"}, err=err)
        self.assertEqual(code, 2)
        self.assertIn("tkinter", err.getvalue())
        self.assertIn("--help", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())

    def test_no_tkinter_message_is_localised(self):
        err = io.StringIO()
        with mock.patch.object(launch, "_import_tk", side_effect=ImportError):
            launch.run(lang="es", env={}, err=err)
        self.assertEqual(err.getvalue().strip(), i18n.ES["gui_no_tkinter"])

    def test_no_display_is_friendly_exit_2(self):
        err = io.StringIO()
        with mock.patch.object(launch, "_import_tk", return_value=mock.Mock()):
            code = launch.run(lang="en", env={}, err=err, platform="linux")
        self.assertEqual(code, 2)
        self.assertEqual(err.getvalue().strip(), i18n.EN["gui_no_display"])

    def test_has_display(self):
        self.assertFalse(launch.has_display({}, "linux"))
        self.assertTrue(launch.has_display({"DISPLAY": ":0"}, "linux"))
        self.assertTrue(launch.has_display({"WAYLAND_DISPLAY": "wayland-0"}, "linux"))
        self.assertTrue(launch.has_display({}, "win32"))

    def test_tcl_error_when_opening_window_is_exit_2(self):
        class FakeTk:
            class TclError(Exception):
                pass
        err = io.StringIO()
        fake_app = mock.Mock(side_effect=FakeTk.TclError("couldn't connect to display"))
        with mock.patch.object(launch, "_import_tk", return_value=FakeTk), \
                mock.patch.dict(sys.modules, {"steamos_deck_flasher.gui.app": mock.Mock(App=fake_app)}):
            code = launch.run(lang="en", env={"DISPLAY": ":99"}, err=err)
        self.assertEqual(code, 2)
        self.assertIn("display", err.getvalue())


class CliGuiTests(unittest.TestCase):
    def test_gui_subcommand_calls_launcher(self):
        seen = {}

        def fake(lang, env):
            seen.update(lang=lang)
            return 0
        code = cli.main(["--lang", "es", "gui"], cli.Deps(launch_gui=fake, env={}), io.StringIO(), io.StringIO())
        self.assertEqual((code, seen), (0, {"lang": "es"}))

    def test_no_args_opens_gui(self):
        calls = []
        with mock.patch.object(sys, "argv", ["steamos-deck-flasher"]):
            code = cli.main(None, cli.Deps(launch_gui=lambda lang, env: calls.append(1) or 0, env={}),
                            io.StringIO(), io.StringIO())
        self.assertEqual((code, calls), (0, [1]))

    def test_explicit_empty_argv_is_still_a_usage_error(self):
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(cli.main([], cli.Deps(env={}), io.StringIO(), io.StringIO()), 2)

    def test_default_launcher_without_tkinter_exits_2_on_stderr(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(launch, "_import_tk", side_effect=ImportError):
            code = cli.main(["gui"], cli.Deps(env={"DISPLAY": ":0"}), out, err)
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("tkinter", err.getvalue())

    def test_default_launcher_without_display_exits_2(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(launch, "_import_tk", return_value=mock.Mock()), \
                mock.patch.object(launch, "has_display", return_value=False):
            code = cli.main(["gui"], cli.Deps(env={}), out, err)
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertIn("display", err.getvalue())


if __name__ == "__main__":
    unittest.main()
