#!/usr/bin/env python3
"""Save a screenshot of a wizard page with simulated data (needs a display + ImageMagick `import`).

    xvfb-run -a -s "-screen 0 1000x660x24" python tools/screenshot.py docs/screenshots/page-1-welcome.png welcome
    xvfb-run -a -s "-screen 0 1000x660x24" python tools/screenshot.py docs/screenshots/page-2-image.png image
    xvfb-run -a -s "-screen 0 1000x660x24" python tools/screenshot.py docs/screenshots/page-3-usb.png usb
    xvfb-run -a -s "-screen 0 1000x660x24" python tools/screenshot.py docs/screenshots/page-4-write.png write
    xvfb-run -a -s "-screen 0 1000x660x24" python tools/screenshot.py docs/screenshots/page-5-done.png done

Data is simulated: the image page checks a tiny generated archive; the USB page shows only the simulated device;
the write and done pages come from a simulated run of the real controllers (no command is run, no device is opened).
"""
import bz2
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ["STEAMOS_DECK_FLASHER_SIMULATE"] = "1"

from steamos_deck_flasher.gui.app import App  # noqa: E402


def settle(app, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.update()
        time.sleep(0.02)


def main(out: str, page: str = "welcome") -> int:
    with tempfile.TemporaryDirectory() as tmp:
        app = App(lang="en", env=dict(os.environ), deps={"lister": lambda: [], "pace": 0.05})
        app.geometry("1000x660+0+0")
        wz = app.wizard
        wz.select_family("deck")
        if page in ("image", "usb", "write", "done"):
            path = os.path.join(tmp, "steamdeck-repair-demo.img.bz2")
            with open(path, "wb") as f:
                f.write(bz2.compress(os.urandom(200000) + bytes(300000)))
            wz.accept_eula(True)
            ctl = app.pages["image"].ctl
            ctl.use_local(path)
            ctl.wait()
            ctl.pump()
            wz.state.step = "image"
            wz._changed()
            if page in ("usb", "write", "done"):
                wz.state.image_size = 3 * 10 ** 9      # pretend a real-sized image so the size rule is visible
                wz.state.step = "usb"
                wz._changed()
                settle(app, 0.6)
                app.pages["usb"].cards["/dev/sim0"].command()
            if page in ("write", "done"):
                wz.set_typed("/dev/sim0")             # what the typed confirmation modal would have stored
                wz.state.step = "write"
                wz._changed()
                settle(app, 0.6)
                app.pages["write"].start_btn.invoke()
                end = time.monotonic() + 20
                while wz.state.write_state != "done" and time.monotonic() < end:
                    settle(app, 0.1)
            if page == "done":
                wz.next()
        settle(app, 1.2)
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        code = subprocess.call(["import", "-window", hex(app.winfo_id()), out])
        app.destroy()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "docs/screenshots/page-1-welcome.png",
                  sys.argv[2] if len(sys.argv) > 2 else "welcome"))
