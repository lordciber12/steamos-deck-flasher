"""Vector icons drawn on a tk.Canvas (stroke style). draw(canvas, name, cx, cy, size, color, tag)."""
import math

# Each drawer receives (c, u, color, tag, w): u(x, y) maps unit coords (-0.5..0.5) to canvas pixels, w = stroke width.


def _line(c, u, pts, color, tag, w, **kw):
    flat = [v for p in pts for v in u(*p)]
    return c.create_line(*flat, fill=color, width=w, capstyle="round", joinstyle="round", tags=tag, **kw)


def _box(c, u, x1, y1, x2, y2, color, tag, w, fill=""):
    (a, b), (d, e) = u(x1, y1), u(x2, y2)
    return c.create_rectangle(a, b, d, e, outline=color, fill=fill, width=w, tags=tag)


def _ring(c, u, x, y, r, color, tag, w, fill=""):
    (a, b), (d, e) = u(x - r, y - r), u(x + r, y + r)
    return c.create_oval(a, b, d, e, outline=color, fill=fill, width=w, tags=tag)


def _rr(c, u, x1, y1, x2, y2, r, color, tag, w):
    pts = []
    for cx, cy, a0 in ((x2 - r, y1 + r, -90), (x2 - r, y2 - r, 0), (x1 + r, y2 - r, 90), (x1 + r, y1 + r, 180)):
        for i in range(7):
            a = math.radians(a0 + 15 * i)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append(pts[0])
    return _line(c, u, pts, color, tag, w)


def handheld(c, u, color, tag, w):
    _rr(c, u, -.5, -.22, .5, .22, .16, color, tag, w)
    _box(c, u, -.2, -.13, .2, .13, color, tag, w)
    _ring(c, u, -.35, -.04, .06, color, tag, w)
    _ring(c, u, .35, -.07, .035, color, tag, w, fill=color)
    _ring(c, u, .35, .06, .035, color, tag, w, fill=color)


def usb(c, u, color, tag, w):
    _rr(c, u, -.5, -.14, .22, .14, .05, color, tag, w)
    _box(c, u, .22, -.09, .5, .09, color, tag, w)
    _line(c, u, [(-.34, 0), (-.1, 0)], color, tag, w)


def download(c, u, color, tag, w):
    _line(c, u, [(0, -.45), (0, .18)], color, tag, w)
    _line(c, u, [(-.22, -.05), (0, .18), (.22, -.05)], color, tag, w)
    _line(c, u, [(-.42, .2), (-.42, .42), (.42, .42), (.42, .2)], color, tag, w)


def check(c, u, color, tag, w):
    _line(c, u, [(-.4, .02), (-.12, .3), (.42, -.3)], color, tag, w + 1)


def warning(c, u, color, tag, w):
    _line(c, u, [(0, -.45), (.5, .4), (-.5, .4), (0, -.45)], color, tag, w)
    _line(c, u, [(0, -.12), (0, .16)], color, tag, w)
    _ring(c, u, 0, .29, .018, color, tag, w, fill=color)


def shield(c, u, color, tag, w):
    _line(c, u, [(0, -.5), (.4, -.34), (.4, .02), (0, .5), (-.4, .02), (-.4, -.34), (0, -.5)], color, tag, w)
    _line(c, u, [(-.16, 0), (-.04, .14), (.18, -.12)], color, tag, w)


def disk(c, u, color, tag, w):
    _rr(c, u, -.5, -.3, .5, .3, .1, color, tag, w)
    _line(c, u, [(-.5, .12), (.5, .12)], color, tag, w)
    _ring(c, u, .32, .21, .03, color, tag, w, fill=color)


def arrow(c, u, color, tag, w):
    _line(c, u, [(-.45, 0), (.45, 0)], color, tag, w)
    _line(c, u, [(.15, -.3), (.45, 0), (.15, .3)], color, tag, w)


def globe(c, u, color, tag, w):
    _ring(c, u, 0, 0, .45, color, tag, w)
    _ring(c, u, 0, 0, .2, color, tag, w)
    _line(c, u, [(-.45, 0), (.45, 0)], color, tag, w)
    _line(c, u, [(0, -.45), (0, .45)], color, tag, w)


def power(c, u, color, tag, w):
    _line(c, u, [(0, -.48), (0, -.05)], color, tag, w)
    pts = [(.3 * math.sin(math.radians(a)) * 1.3, -.3 * math.cos(math.radians(a)) * 1.3 + .1) for a in range(-50, 231, 20)]
    _line(c, u, pts, color, tag, w)


def machine(c, u, color, tag, w):
    _rr(c, u, -.34, -.5, .34, .5, .08, color, tag, w)
    _line(c, u, [(-.2, -.3), (.2, -.3)], color, tag, w)
    _ring(c, u, 0, .3, .05, color, tag, w, fill=color)


def headset(c, u, color, tag, w):
    _rr(c, u, -.5, -.25, .5, .2, .16, color, tag, w)
    _line(c, u, [(-.14, .2), (-.06, .08), (.06, .08), (.14, .2)], color, tag, w)


ICONS = {f.__name__: f for f in (handheld, usb, download, check, warning, shield, disk, arrow, globe, power,
                                 machine, headset)}
REQUIRED = ("handheld", "usb", "download", "check", "warning", "shield", "disk", "arrow", "globe", "power")


def draw(canvas, name, cx, cy, size, color, tag="icon"):
    """Draw icon `name` centred at (cx, cy) fitting a size x size box; items get `tag`."""
    fn = ICONS[name]
    s = size * 0.9

    def u(x, y):
        return cx + x * s, cy + y * s
    fn(canvas, u, color, tag, max(1.5, size / 14.0))


def recolor(canvas, tag, color):
    """Change the colour of every item of an icon drawn with `tag`."""
    for item in canvas.find_withtag(tag):
        kind = canvas.type(item)
        if kind == "line":
            canvas.itemconfigure(item, fill=color)
        else:
            if canvas.itemcget(item, "outline"):
                canvas.itemconfigure(item, outline=color)
            if canvas.itemcget(item, "fill"):
                canvas.itemconfigure(item, fill=color)
