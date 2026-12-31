"""Logo rasteriser: handheld + USB stick + arrow, steel-blue -> teal on dark. Mirrors assets/logo.svg."""
from .pngwriter import png_bytes

BG = (11, 18, 32)
BLUE = (26, 159, 255)
TEAL = (25, 211, 197)
LIGHT = (207, 232, 255)


def _rrect(cx, cy, hw, hh, r):
    def inside(x, y):
        dx, dy = abs(x - cx) - (hw - r), abs(y - cy) - (hh - r)
        if dx <= 0 or dy <= 0:
            return abs(x - cx) <= hw and abs(y - cy) <= hh
        return dx * dx + dy * dy <= r * r
    return inside


def _circle(cx, cy, r):
    return lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def _tri(a, b, c):
    def inside(x, y):
        d1 = (x - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (y - b[1])
        d2 = (x - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (y - c[1])
        d3 = (x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])
        return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))
    return inside


def _grad(x, y):
    t = max(0.0, min(1.0, (x + y) / 1.6 - 0.1))
    return tuple(int(BLUE[i] + (TEAL[i] - BLUE[i]) * t) for i in range(3))


def _solid(c):
    return lambda x, y: c


# (inside, colour) painted in order, in unit coordinates 0..1
SHAPES = [
    (_rrect(.5, .5, .5, .5, .22), _solid(BG)),
    (_rrect(.5, .37, .36, .17, .09), _grad),                 # handheld body
    (_rrect(.5, .37, .17, .11, .03), _solid(BG)),             # screen
    (_circle(.235, .35, .045), _solid(BG)),                   # left stick
    (_circle(.765, .33, .028), _solid(BG)),                   # buttons
    (_circle(.765, .41, .028), _solid(BG)),
    (_rrect(.36, .75, .17, .075, .035), _grad),               # usb body
    (_rrect(.60, .75, .07, .042, .01), _solid(LIGHT)),        # usb plug
    (_rrect(.35, .75, .05, .03, .01), _solid(BG)),            # usb label
    (_rrect(.80, .79, .024, .075, .01), _grad),               # arrow shaft
    (_tri((.80, .62), (.73, .70), (.87, .70)), _grad),        # arrow head
]


def _sample(x, y):
    """Colour of the topmost shape at (x, y), or None outside the rounded tile."""
    if not SHAPES[0][0](x, y):
        return None
    top = BG
    for inside, colour in SHAPES[1:]:
        if inside(x, y):
            top = colour(x, y)
    return top


def render_rgba(size: int, aa: int = 3) -> bytes:
    out = bytearray()
    offs = [(i + .5) / aa for i in range(aa)]
    for py in range(size):
        for px in range(size):
            acc, hits = [0, 0, 0], 0
            for oy in offs:
                for ox in offs:
                    c = _sample((px + ox) / size, (py + oy) / size)
                    if c is not None:
                        hits += 1
                        for i in range(3):
                            acc[i] += c[i]
            if hits:
                out += bytes([acc[0] // hits, acc[1] // hits, acc[2] // hits, 255 * hits // (aa * aa)])
            else:
                out += b"\0\0\0\0"
    return bytes(out)


def icon_png(size: int = 64) -> bytes:
    """PNG bytes for the window icon (generated at runtime; no file needed)."""
    return png_bytes(size, size, render_rgba(size, 3 if size <= 128 else 2))
