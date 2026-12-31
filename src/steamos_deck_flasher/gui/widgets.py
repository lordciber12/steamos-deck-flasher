"""Custom dark widgets drawn on tk.Canvas. Colours/animation maths come from theme.py / anim.py."""
import time
import tkinter as tk

from . import anim, icons, theme


class Animation:
    """Drives step(value) from 0..1 with easing on the Tk event loop; cancel() stops it."""

    def __init__(self, widget, duration, step, easing=anim.ease_in_out_cubic, on_done=None):
        self.widget, self.step, self.easing, self.on_done = widget, step, easing, on_done
        self.duration, self.t0, self.job = duration, time.monotonic(), None
        live = widget.__dict__.get("_live_anims")
        if live is None:      # first animation on this widget: cancel pending ticks when it is destroyed
            live = widget._live_anims = set()
            widget.bind("<Destroy>", lambda e: [a.cancel() for a in list(live)] if e.widget is widget else None, add="+")
        live.add(self)
        self._tick()

    def _tick(self):
        t = (time.monotonic() - self.t0) / self.duration if self.duration > 0 else 1.0
        try:
            self.step(self.easing(t))
            if t >= 1:
                self.job = None
                self.widget._live_anims.discard(self)
                if self.on_done:
                    self.on_done()
            else:
                self.job = self.widget.after(16, self._tick)
        except tk.TclError:   # widget destroyed mid-animation
            self.job = None

    def cancel(self):
        self.widget._live_anims.discard(self)
        if self.job is not None:
            try:
                self.widget.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None


def round_rect(c, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


class _Hover(tk.Canvas):
    """Canvas with an animated 0..1 hover amount; subclasses implement paint()."""

    def __init__(self, master, width, height, **kw):
        super().__init__(master, width=width, height=height, bg=kw.pop("bg", theme.BG), highlightthickness=0, bd=0, **kw)
        self.w, self.h, self.hover, self._anim = width, height, 0.0, None
        self.bind("<Enter>", lambda e: self._to(1.0))
        self.bind("<Leave>", lambda e: self._to(0.0))

    def _to(self, target):
        if self._anim:
            self._anim.cancel()
        start = self.hover

        def step(v):
            self.hover = anim.lerp(start, target, v)
            self.paint()
        self._anim = Animation(self, 0.18, step, anim.ease_out_cubic)

    def paint(self):  # pragma: no cover
        raise NotImplementedError


class RoundedButton(_Hover):
    def __init__(self, master, text, command=None, width=120, height=40, primary=True, bg=theme.BG):
        super().__init__(master, width, height, bg=bg)
        self.text, self.command, self.primary, self.enabled, self.pressed = text, command, primary, True, False
        self.configure(cursor="hand2")
        self.bind("<ButtonPress-1>", lambda e: self._press(True))
        self.bind("<ButtonRelease-1>", self._release)
        self.paint()

    def _press(self, down):
        self.pressed = down and self.enabled
        self.paint()

    def _release(self, e):
        was = self.pressed
        self._press(False)
        if was and 0 <= e.x <= self.w and 0 <= e.y <= self.h:
            self.invoke()

    def invoke(self):
        if self.enabled and self.command:
            self.command()

    def set_text(self, text):
        self.text = text
        self.paint()

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        self.configure(cursor="hand2" if enabled else "arrow")
        self.paint()

    def paint(self):
        self.delete("all")
        if not self.enabled:
            fill, fg, edge = theme.SURFACE, theme.MUTED, theme.BORDER
        elif self.primary:
            fill = anim.blend(theme.BLUE, theme.TEAL, self.hover)
            fill = anim.blend(fill, theme.BG, 0.18 if self.pressed else 0)
            fg, edge = "#04101f", fill
        else:
            fill = anim.blend(theme.SURFACE, theme.SURFACE_HI, self.hover)
            fg, edge = theme.TEXT, anim.blend(theme.BORDER, theme.BLUE, self.hover)
        round_rect(self, 1, 1, self.w - 1, self.h - 1, self.h / 2.2, fill=fill, outline=edge)
        self.create_text(self.w / 2, self.h / 2, text=self.text, fill=fg, font=theme.FONT_BOLD)


class Card(_Hover):
    """Clickable card with a glowing border on hover; content(canvas, w, h, hover) draws its inside."""

    def __init__(self, master, width, height, content, command=None):
        super().__init__(master, width, height)
        self.content, self.command, self.selected = content, command, False
        self.configure(cursor="hand2")
        self.bind("<Button-1>", lambda e: command and command())
        self.paint()

    def set_selected(self, selected):
        self.selected = bool(selected)
        self.paint()

    def paint(self):
        self.delete("all")
        glow = 1.0 if self.selected else self.hover
        for i, (pad, k) in enumerate(((0, .35), (2, .6), (4, 1.0))):    # soft outer glow
            if glow > 0.02:
                round_rect(self, pad, pad, self.w - pad, self.h - pad, 20 - pad,
                           outline=anim.blend(theme.BG, theme.TEAL if self.selected else theme.BLUE, glow * k * .45),
                           fill="", width=2)
        fill = anim.blend(theme.SURFACE, theme.SURFACE_HI, max(self.hover, .6 if self.selected else 0))
        edge = anim.blend(theme.BORDER, theme.TEAL if self.selected else theme.BLUE, glow)
        round_rect(self, 6, 6, self.w - 6, self.h - 6, 16, fill=fill, outline=edge, width=2)
        self.content(self, self.w, self.h, glow)


class AnimatedProgressBar(_Hover):
    def __init__(self, master, width=420, height=14):
        super().__init__(master, width, height)
        self.target, self.shown, self._last, self._job = 0.0, 0.0, None, None
        self.bind("<Destroy>", self._stop, add="+")
        self.paint()

    def _stop(self, event):
        if event.widget is self and self._job is not None:
            self.after_cancel(self._job)
            self._job = None

    def set_value(self, fraction):
        self.target = anim.clamp01(fraction)
        if self._job is None:
            self._last = time.monotonic()
            self._step()

    def _step(self):
        now = time.monotonic()
        try:
            self.shown = anim.approach(self.shown, self.target, now - self._last, 6.0)
            self._last = now
            self.paint()
            self._job = None if self.shown == self.target else self.after(16, self._step)
        except tk.TclError:
            self._job = None

    def paint(self):
        self.delete("all")
        r = self.h / 2
        self.create_line(r, r, self.w - r, r, fill=theme.SURFACE_HI, width=self.h, capstyle="round")
        if self.shown > 0.002:
            x = r + (self.w - 2 * r) * self.shown
            self.create_line(r, r, x, r, fill=anim.blend(theme.BLUE, theme.TEAL, self.shown),
                             width=self.h, capstyle="round")


_CHIP = {"green": theme.GREEN, "amber": theme.AMBER, "red": theme.RED}
LEVEL_KIND = {"ok": "green", "warn": "amber", "bad": "red", "info": "amber"}


class StatusChip(tk.Canvas):
    def __init__(self, master, text, kind="green", width=None):
        self.kind, self.text = kind, text
        w = width or 40 + 7 * len(text)
        super().__init__(master, width=w, height=30, bg=theme.BG, highlightthickness=0, bd=0)
        col = _CHIP[kind]
        round_rect(self, 1, 1, w - 1, 29, 14, fill=anim.blend(theme.BG, col, .14), outline=anim.blend(theme.BG, col, .5))
        self.create_oval(11, 11, 19, 19, fill=col, outline="")
        self.create_text(28, 15, text=text, fill=theme.TEXT, font=theme.FONT_SMALL, anchor="w")


class Switch(_Hover):
    """Pill toggle with an animated knob; command(bool) is called on user toggles."""

    def __init__(self, master, value=False, command=None, locked=False):
        super().__init__(master, 46, 24)
        self.value, self.command, self.locked, self.pos = bool(value), command, locked, float(bool(value))
        self.configure(cursor="arrow" if locked else "hand2")
        self.bind("<Button-1>", lambda e: self.toggle())
        self.paint()

    def set_value(self, value):
        self.value = bool(value)
        start = self.pos
        Animation(self, 0.18, lambda v: (setattr(self, "pos", anim.lerp(start, float(self.value), v)), self.paint()))

    def toggle(self):
        if not self.locked:
            self.set_value(not self.value)
            if self.command:
                self.command(self.value)

    def paint(self):
        self.delete("all")
        track = anim.blend(theme.SURFACE_HI, theme.TEAL, self.pos * (.55 if self.locked else 1))
        round_rect(self, 1, 1, 45, 23, 11, fill=track, outline=theme.BORDER)
        x = 12 + 22 * self.pos
        self.create_oval(x - 8, 4, x + 8, 20, fill=theme.TEXT, outline="")


STEP_ICONS = {"welcome": "handheld", "image": "download", "usb": "usb", "write": "disk", "done": "check"}


class StepSidebar(tk.Canvas):
    """Vertical step list; each step is done (teal check), active (blue, highlighted) or todo (dim)."""
    ROW = 52

    def __init__(self, master, steps, labels, width=220):
        super().__init__(master, width=width, height=self.ROW * len(steps) + 20, bg=theme.BG, highlightthickness=0)
        self.steps, self.labels, self.w, self.active, self._blend = list(steps), labels, width, steps[0], 1.0
        self._anim = None
        self.paint()

    def set_active(self, step):
        if step == self.active:
            return
        self.active, self._blend = step, 0.0
        if self._anim:
            self._anim.cancel()
        self._anim = Animation(self, 0.3, lambda v: (setattr(self, "_blend", v), self.paint()), anim.ease_out_cubic)

    def set_labels(self, labels):
        self.labels = labels
        self.paint()

    def paint(self):
        self.delete("all")
        ai = self.steps.index(self.active)
        for i, s in enumerate(self.steps):
            y = 10 + i * self.ROW + self.ROW / 2
            state = "done" if i < ai else "active" if i == ai else "todo"
            if state == "active":
                round_rect(self, 6, y - 22, self.w - 6, y + 22, 14,
                           fill=anim.blend(theme.BG, theme.SURFACE_HI, self._blend), outline="")
                self.create_rectangle(6, y - 12, 9, y + 12, fill=theme.BLUE, outline="")
            if i < len(self.steps) - 1:
                self.create_line(32, y + 20, 32, y + self.ROW - 20, fill=theme.TEAL if state == "done" else theme.BORDER, width=2)
            col = {"done": theme.TEAL, "active": theme.BLUE, "todo": theme.MUTED}[state]
            self.create_oval(18, y - 14, 46, y + 14, outline=col, fill=theme.SURFACE if state != "done" else anim.blend(theme.BG, theme.TEAL, .25), width=2)
            icons.draw(self, "check" if state == "done" else STEP_ICONS[s], 32, y, 16, col, "ic")
            self.create_text(58, y, text=self.labels[s], anchor="w", fill=theme.TEXT if state != "todo" else theme.MUTED,
                             font=theme.FONT_BOLD if state == "active" else theme.FONT)


class DarkModal(tk.Toplevel):
    """Typed-confirmation dialog. on_result(True) only when validator(text) is true and the user confirms."""

    def __init__(self, master, title, message, validator, on_result, ok_text="Confirm", cancel_text="Cancel", prompt=""):
        super().__init__(master, bg=theme.BG)
        self.validator, self.on_result, self._closed = validator, on_result, False
        self.title(title)
        self.transient(master)
        self.resizable(False, False)
        box = tk.Frame(self, bg=theme.SURFACE, highlightbackground=theme.RED, highlightthickness=2, padx=28, pady=22)
        box.pack(padx=2, pady=2)
        head = tk.Canvas(box, width=40, height=40, bg=theme.SURFACE, highlightthickness=0)
        head.pack()
        icons.draw(head, "warning", 20, 20, 34, theme.AMBER)
        tk.Label(box, text=title, bg=theme.SURFACE, fg=theme.TEXT, font=theme.FONT_H2).pack(pady=(6, 4))
        tk.Label(box, text=message, bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONT, wraplength=420, justify="center").pack()
        if prompt:
            tk.Label(box, text=prompt, bg=theme.SURFACE, fg=theme.TEXT, font=theme.FONT_SMALL).pack(pady=(14, 2))
        self.var = tk.StringVar()
        self.entry = tk.Entry(box, textvariable=self.var, bg=theme.SURFACE_HI, fg=theme.TEXT, insertbackground=theme.TEXT,
                              relief="flat", font=theme.FONT, width=34, highlightthickness=1, highlightbackground=theme.BORDER,
                              highlightcolor=theme.BLUE)
        self.entry.pack(pady=(0, 14), ipady=6)
        row = tk.Frame(box, bg=theme.SURFACE)
        row.pack()
        RoundedButton(row, cancel_text, self.cancel, 120, 38, primary=False, bg=theme.SURFACE).pack(side="left", padx=6)
        self.ok = RoundedButton(row, ok_text, self.confirm, 120, 38, bg=theme.SURFACE)
        self.ok.pack(side="left", padx=6)
        self.ok.set_enabled(False)
        self.var.trace_add("write", lambda *_: self.ok.set_enabled(self.validator(self.var.get())))
        self.bind("<Return>", lambda e: self.confirm())
        self.bind("<Escape>", lambda e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.update_idletasks()
        x = master.winfo_rootx() + (master.winfo_width() - self.winfo_reqwidth()) // 2
        y = master.winfo_rooty() + (master.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry("+%d+%d" % (max(x, 0), max(y, 0)))
        self.entry.focus_set()
        try:
            self.grab_set()
        except tk.TclError:   # pragma: no cover - grab can fail if the window is not yet viewable
            pass

    def _close(self, result):
        if self._closed:
            return
        self._closed = True
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        self.on_result(result)

    def confirm(self):
        if self.validator(self.var.get()):
            self._close(True)

    def cancel(self):
        self._close(False)


class Toast(tk.Canvas):
    """Transient message that slides up from the bottom of `master` and fades out by sliding away."""

    def __init__(self, master, text, kind="green", ms=2600):
        col = _CHIP.get(kind, theme.BLUE)
        super().__init__(master, width=20 + 8 * len(text) + 30, height=44, bg=theme.BG, highlightthickness=0)
        round_rect(self, 1, 1, int(self["width"]) - 1, 43, 14, fill=theme.SURFACE_HI, outline=col, width=2)
        self.create_oval(14, 17, 24, 27, fill=col, outline="")
        self.create_text(34, 22, text=text, fill=theme.TEXT, font=theme.FONT, anchor="w")
        self.place(relx=0.5, rely=1.0, y=60, anchor="s")
        Animation(self, 0.25, lambda v: self.place_configure(y=int(60 - 100 * v)), anim.ease_out_back,
                  on_done=lambda: self.after(ms, self.dismiss))

    def dismiss(self):
        try:
            Animation(self, 0.2, lambda v: self.place_configure(y=int(-40 + 100 * v)), anim.ease_in_out_cubic,
                      on_done=self.destroy)
        except tk.TclError:
            pass
