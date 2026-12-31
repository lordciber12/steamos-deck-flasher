#!/usr/bin/env python3
"""Save a screenshot of the welcome page with simulated data (needs a display + ImageMagick `import`).

    xvfb-run -a -s "-screen 0 1000x660x24" python tools/screenshot.py docs/screenshots/page-1-welcome.png
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ["STEAMOS_DECK_FLASHER_SIMULATE"] = "1"

from steamos_deck_flasher.gui.app import App  # noqa: E402


def main(out: str) -> int:
    app = App(lang="en", env=dict(os.environ))
    app.geometry("1000x660+0+0")
    app.wizard.select_family("deck")
    end = time.monotonic() + 1.2
    while time.monotonic() < end:           # let animations settle
        app.update()
        time.sleep(0.02)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    code = subprocess.call(["import", "-window", hex(app.winfo_id()), out])
    app.destroy()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "docs/screenshots/page-1-welcome.png"))
