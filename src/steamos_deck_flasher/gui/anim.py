"""Pure animation maths (no tkinter): easing curves, colour blending, a time-based tween."""
import math
from typing import Callable, Tuple


def clamp01(t: float) -> float:
    return 0.0 if t < 0 else 1.0 if t > 1 else float(t)


def linear(t: float) -> float:
    return clamp01(t)


def ease_in_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 4 * t * t * t if t < 0.5 else 1 - math.pow(-2 * t + 2, 3) / 2


def ease_out_cubic(t: float) -> float:
    return 1 - (1 - clamp01(t)) ** 3


def ease_out_back(t: float) -> float:
    c1, c3 = 1.70158, 2.70158
    t = clamp01(t)
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


EASINGS = {"linear": linear, "in_out": ease_in_out_cubic, "out": ease_out_cubic, "back": ease_out_back}


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def hex_to_rgb(colour: str) -> Tuple[int, int, int]:
    c = colour.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        raise ValueError("bad colour: %r" % colour)
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def rgb_to_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def blend(c1: str, c2: str, t: float) -> str:
    """Linear RGB blend of two #rrggbb colours; t=0 -> c1, t=1 -> c2 (t is clamped)."""
    t = clamp01(t)
    a, b = hex_to_rgb(c1), hex_to_rgb(c2)
    return rgb_to_hex([lerp(a[i], b[i], t) for i in range(3)])


class Tween:
    """Value moving from start to end over duration seconds; feed it elapsed time."""

    def __init__(self, start: float, end: float, duration: float,
                 easing: Callable[[float], float] = ease_in_out_cubic):
        self.start, self.end, self.duration, self.easing = start, end, max(duration, 0.0), easing

    def value_at(self, elapsed: float) -> float:
        if self.duration <= 0:
            return self.end
        return lerp(self.start, self.end, self.easing(elapsed / self.duration))

    def done(self, elapsed: float) -> bool:
        return elapsed >= self.duration


def approach(current: float, target: float, dt: float, rate: float = 8.0) -> float:
    """Exponential smoothing step toward target (frame-rate independent); snaps when very close."""
    k = 1 - math.exp(-rate * max(dt, 0.0))
    nxt = current + (target - current) * k
    return target if abs(target - nxt) < 1e-3 else nxt
