"""Start the GUI, or explain (stderr, exit 2) why it cannot. Imports tkinter lazily so the CLI works without it."""
import os
import sys

from .. import i18n

USAGE = 2


def _import_tk():
    import tkinter
    return tkinter


def has_display(env=None, platform=None) -> bool:
    env, platform = os.environ if env is None else env, platform or sys.platform
    if platform.startswith("linux") or platform.startswith("freebsd"):
        return bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))
    return True


def run(lang=None, env=None, err=None, platform=None) -> int:
    err = err or sys.stderr
    env = os.environ if env is None else env
    lang = lang or i18n.detect_language(env)
    try:
        tk = _import_tk()
    except ImportError:
        print(i18n.t("gui_no_tkinter", lang), file=err)
        return USAGE
    if not has_display(env, platform):
        print(i18n.t("gui_no_display", lang), file=err)
        return USAGE
    try:
        from .app import App
        app = App(lang=lang, env=env)
    except tk.TclError:
        print(i18n.t("gui_no_display", lang), file=err)
        return USAGE
    app.mainloop()
    return 0
