#!/usr/bin/env python3
"""Regenerate assets/logo.png with the pure-Python PNG writer (no Pillow). assets/logo.svg is hand-written."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from steamos_deck_flasher.gui.icon import icon_png  # noqa: E402


def main() -> int:
    out = os.path.join(ROOT, "assets", "logo.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(icon_png(256))
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
