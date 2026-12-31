#!/usr/bin/env python3
"""Write hand-authored SVG mockups of the five wizard pages to docs/mockups/ (standard library only).

    python tools/make_mockups.py            # writes docs/mockups/page-N-*.svg
    python tools/make_mockups.py OUT_DIR    # or somewhere else

These are ILLUSTRATIONS drawn from the theme colours and the English strings in i18n.py. They are not
screenshots (real ones are in docs/screenshots/, made by tools/screenshot.py) and every file says so.
"""
import os
import sys
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from steamos_deck_flasher.gui import theme  # noqa: E402  (tkinter is imported lazily, not needed here)
from steamos_deck_flasher.i18n import EN  # noqa: E402

W, H = 1000, 660
SIDEBAR = 210
FONT = "Segoe UI, Helvetica, Arial, sans-serif"
STEPS = ("nav_welcome", "nav_image", "nav_usb", "nav_write", "nav_done")
FILES = ("page-1-welcome.svg", "page-2-image.svg", "page-3-usb.svg", "page-4-write.svg", "page-5-done.svg")
NOTE = "Mockup / illustration, not a screenshot"


def t(x, y, text, size=14, fill=theme.TEXT, weight="normal", anchor="start"):
    return ('<text x="%s" y="%s" font-size="%s" fill="%s" font-weight="%s" text-anchor="%s">%s</text>'
            % (x, y, size, fill, weight, anchor, escape(text)))


def wrap(text, width):
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    return lines + ([cur] if cur else [])


def para(x, y, text, width, size=13, fill=theme.MUTED, lh=19):
    return "".join(t(x, y + i * lh, ln, size, fill) for i, ln in enumerate(wrap(text, width)))


def box(x, y, w, h, fill=theme.SURFACE, stroke=theme.BORDER, r=12, sw=1):
    return ('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"/>'
            % (x, y, w, h, r, fill, stroke, sw))


def button(x, y, w, label, primary=True, h=36):
    if primary:
        return box(x, y, w, h, "url(#grad)", "none", 18) + t(x + w / 2, y + 23, label, 14, theme.BG, "bold", "middle")
    return box(x, y, w, h, theme.SURFACE_HI, theme.BORDER, 18) + t(x + w / 2, y + 23, label, 14, theme.TEXT, "normal", "middle")


def chip(x, y, w, label, color):
    return (box(x, y, w, 30, theme.SURFACE, color, 15) + '<circle cx="%s" cy="%s" r="5" fill="%s"/>' % (x + 18, y + 15, color)
            + t(x + 32, y + 20, label, 12, theme.TEXT))


def frame(index, body, simulation=True):
    px = SIDEBAR + 36
    side = [box(0, 0, SIDEBAR, H, theme.SURFACE, theme.BORDER, 0),
            '<rect x="24" y="24" width="44" height="44" rx="12" fill="url(#grad)"/>',
            t(80, 44, "SteamOS", 15, theme.TEXT, "bold"), t(80, 62, "Deck Flasher", 15, theme.TEXT, "bold")]
    for i, key in enumerate(STEPS):
        y = 120 + i * 54
        cur = i == index
        if cur:
            side.append(box(12, y - 22, SIDEBAR - 24, 40, theme.SURFACE_HI, theme.BLUE, 10))
        side.append('<circle cx="40" cy="%s" r="11" fill="%s"/>' % (y - 2, theme.BLUE if cur else (theme.TEAL if i < index else theme.BORDER)))
        side.append(t(40, y + 2, str(i + 1), 12, theme.BG if (cur or i < index) else theme.MUTED, "bold", "middle"))
        side.append(t(64, y + 3, EN[key], 14, theme.TEXT if cur else theme.MUTED, "bold" if cur else "normal"))
    badge = EN["sim_badge"] if simulation else EN["real_badge"]
    side.append(box(24, H - 110, 130, 28, theme.SURFACE_HI, theme.AMBER if simulation else theme.RED, 14))
    side.append(t(89, H - 91, badge, 12, theme.AMBER if simulation else theme.RED, "bold", "middle"))
    foot = [box(SIDEBAR, H - 70, W - SIDEBAR, 70, theme.BG, theme.BORDER, 0),
            button(px, H - 53, 100, EN["btn_back"], False),
            button(W - 36 - 120, H - 53, 120, EN["btn_next"] if index < 4 else EN["done_btn_close"])]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="%s" '
            'role="img" aria-label="%s">'
            '<defs><linearGradient id="grad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="%s"/>'
            '<stop offset="1" stop-color="%s"/></linearGradient></defs>'
            '<rect width="%d" height="%d" fill="%s"/>%s%s%s%s'
            '<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="end">%s</text></svg>\n'
            % (W, H, W, H, FONT, escape(NOTE + ": " + EN[STEPS[index]] + " page"), theme.BLUE, theme.TEAL, W, H, theme.BG,
               "".join(side), "".join(foot), body, "", W - 14, H - 6, theme.MUTED, NOTE))


def title(sub_key, title_key, **fmt):
    px = SIDEBAR + 36
    return (t(px, 70, EN[title_key], 26, theme.TEXT, "bold")
            + para(px, 98, EN[sub_key].format(**fmt), 95, 13))


def page_welcome():
    px, out = SIDEBAR + 36, [title("welcome_sub", "welcome_title")]
    for i, fam in enumerate(("deck", "machine", "frame")):
        x = px + i * 245
        sel = fam == "deck"
        out.append(box(x, 170, 225, 250, theme.SURFACE_HI if sel else theme.SURFACE, theme.TEAL if sel else theme.BORDER, 16, 2 if sel else 1))
        out.append('<rect x="%s" y="196" width="60" height="44" rx="12" fill="url(#grad)"/>' % (x + 20))
        out.append(t(x + 20, 280, EN["family_" + fam], 18, theme.TEXT, "bold"))
        out.append(para(x + 20, 306, EN["family_%s_desc" % fam], 26, 13))
    out.append(t(px, 470, EN["gate_pick_family"], 13, theme.MUTED))
    return frame(0, "".join(out))


def page_image():
    px, out = SIDEBAR + 36, [title("image_sub", "image_title")]
    out += [box(px, 140, 700, 150), box(px + 22, 162, 20, 20, theme.TEAL, theme.TEAL, 5),
            t(px + 28, 178, "\u2713", 14, theme.BG, "bold"),
            t(px + 54, 178, EN["eula_check"], 14, theme.TEXT, "bold"),
            t(px + 54, 202, EN["eula_link"].format(url="https://store.steampowered.com/steamos/download/?ver=steamdeck"), 11, theme.BLUE),
            button(px + 22, 226, 140, EN["btn_download"]),
            t(px + 182, 250, EN["local_hint"], 12, theme.MUTED),
            button(px + 482, 226, 196, EN["btn_pick_local"], False)]
    out += [t(px, 330, EN["expected_label"], 12, theme.MUTED), box(px, 340, 700, 34, theme.SURFACE_HI, theme.BORDER, 8),
            t(px + 12, 362, EN["expected_hint"], 12, theme.MUTED)]
    out += [chip(px, 396, 700, EN["chip_archive_intact"], theme.GREEN),
            chip(px, 434, 700, EN["chip_no_valve_hash"], theme.AMBER)]
    out.append(para(px, 490, EN["integrity_note"], 100, 12))
    return frame(1, "".join(out))


def page_usb():
    px, out = SIDEBAR + 36, [title("usb_sub", "usb_title", size="8 GB")]
    out += [button(W - 36 - 110, 40, 110, EN["btn_refresh"], False)]
    for i, (name, ident, size, sel) in enumerate((("Example USB stick", "/dev/sdX", "32 GB", True),
                                                 ("Another USB stick", "/dev/sdY", "64 GB", False))):
        y = 150 + i * 96
        out.append(box(px, y, 700, 80, theme.SURFACE_HI if sel else theme.SURFACE, theme.TEAL if sel else theme.BORDER, 14, 2 if sel else 1))
        out.append('<rect x="%s" y="%s" width="40" height="22" rx="5" fill="url(#grad)"/>' % (px + 22, y + 29))
        out.append(t(px + 78, y + 34, name, 16, theme.TEXT, "bold"))
        out.append(t(px + 78, y + 56, "%s   \u00b7   USB   \u00b7   %s" % (ident, size), 12, theme.MUTED))
    out.append(para(px, 380, "Illustration: the real list shows the drives found on your machine. "
                    "System, fixed, read-only and too-small drives are hidden; nothing is preselected.", 100, 12))
    # confirmation modal
    out += [box(px + 130, 430, 440, 110, theme.SURFACE_HI, theme.RED, 14, 2),
            t(px + 150, 458, EN["modal_title"], 15, theme.RED, "bold"),
            t(px + 150, 480, EN["modal_prompt"].format(device="/dev/sdX"), 12, theme.TEXT),
            box(px + 150, 492, 260, 30, theme.BG, theme.BORDER, 6), t(px + 160, 512, "/dev/sd", 12, theme.MUTED),
            button(px + 424, 490, 130, EN["btn_confirm"], True, 32)]
    return frame(2, "".join(out))


def page_write():
    px, out = SIDEBAR + 36, [title("write_sub_sim", "write_title")]
    out += [box(px, 150, 700, 18, theme.SURFACE_HI, theme.BORDER, 9),
            '<rect x="%s" y="150" width="%s" height="18" rx="9" fill="url(#grad)"/>' % (px, 700 * 0.62),
            t(px, 192, "62%", 14, theme.TEXT, "bold"), t(px + 700, 192, EN["write_step_of"].format(n=3, total=5), 12, theme.MUTED, "normal", "end")]
    steps = ((EN["step_privilege"], theme.GREEN), (EN["step_unmount"], theme.GREEN), (EN["step_write"], theme.BLUE),
             (EN["step_sync"], theme.BORDER), (EN["step_verify"], theme.BORDER))
    vals = {"device": "/dev/sdX", "partition": "/dev/sdX1", "mountpoint": "/media/usb"}
    for i, (txt, col) in enumerate(steps):
        y = 226 + i * 30
        out.append('<circle cx="%s" cy="%s" r="7" fill="%s"/>' % (px + 8, y - 4, col))
        out.append(t(px + 26, y, txt.format(**vals), 13, theme.TEXT if col != theme.BORDER else theme.MUTED))
    out += [box(px, 400, 700, 120, theme.BG, theme.BORDER, 10), t(px + 14, 422, EN["write_log_title"], 12, theme.MUTED, "bold")]
    for i, ln in enumerate(("SIMULATED privilege", "SIMULATED unmount /dev/sdX1", "SIMULATED write")):
        out.append(t(px + 14, 446 + i * 20, ln, 12, theme.MUTED))
    return frame(3, "".join(out))


def page_done():
    px, out = SIDEBAR + 36, [t(SIDEBAR + 36, 70, EN["done_title_sim"], 26, theme.TEXT, "bold")]
    out += [box(px, 90, 700, 64, theme.SURFACE, theme.AMBER, 12), para(px + 16, 114, EN["done_banner_sim"], 105, 12, theme.AMBER, 17)]
    out.append(t(px, 190, EN["done_boot_title_sim"].format(name=EN["family_deck"]), 16, theme.TEXT, "bold"))
    for i in range(4):
        y = 218 + i * 26
        out.append('<circle cx="%s" cy="%s" r="10" fill="%s"/>' % (px + 10, y - 4, theme.BLUE))
        out.append(t(px + 10, y, str(i + 1), 11, theme.BG, "bold", "middle"))
        out.append(t(px + 32, y, EN["done_deck_%d" % (i + 1)], 13, theme.TEXT))
    out.append(t(px, 346, EN["done_menu_title"], 16, theme.TEXT, "bold"))
    for i, k in enumerate(("reimage", "repair", "tools")):
        x = px + i * 238
        col = theme.RED if k == "reimage" else theme.BORDER
        out.append(box(x, 362, 224, 100, theme.SURFACE, col, 12))
        out.append(t(x + 16, 392, EN["done_opt_" + k], 15, theme.TEXT, "bold"))
        out.append(para(x + 16, 414, EN["done_opt_%s_d" % k], 28, 12))
    return frame(4, "".join(out))


def main(out_dir=None):
    out_dir = out_dir or os.path.join(ROOT, "docs", "mockups")
    os.makedirs(out_dir, exist_ok=True)
    pages = (page_welcome, page_image, page_usb, page_write, page_done)
    for name, fn in zip(FILES, pages):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(fn())
        print("wrote " + os.path.join(out_dir, name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
