"""Main window: step sidebar, animated page container, Back/Next, language and simulation switches."""
import base64
import tkinter as tk

from .. import i18n
from ..wizard import STEPS, WizardController
from . import anim, theme
from .icon import icon_png
from .widgets import Animation, RoundedButton, StatusChip, StepSidebar, Switch, Toast

MIN_W, MIN_H = 900, 600


class Page(tk.Frame):
    """Base class: subclasses implement build() once and refresh() whenever state or language changes."""
    step = ""

    def __init__(self, master, app):
        super().__init__(master, bg=theme.BG)
        self.app = app
        self.build()
        self.refresh()

    def t(self, key, **kw):
        return self.app.t(key, **kw)

    def build(self):
        pass

    def refresh(self):
        pass

    def on_show(self):
        pass

    def before_next(self):
        """Return True to swallow a Next click (e.g. the page opens a confirmation modal first)."""
        return False

    def next_enabled(self, default):
        """Let a page keep Next clickable when it does its own gating; `default` is wizard.can_next()."""
        return default


class PlaceholderPage(Page):
    """Foundation stand-in for pages built in later steps."""

    def build(self):
        from . import icons
        from .widgets import STEP_ICONS
        self.pad = tk.Frame(self, bg=theme.BG)
        self.pad.place(relx=.5, rely=.45, anchor="center")
        c = tk.Canvas(self.pad, width=96, height=96, bg=theme.BG, highlightthickness=0)
        c.pack()
        icons.draw(c, STEP_ICONS[self.step], 48, 48, 72, theme.BLUE)
        self.title = tk.Label(self.pad, bg=theme.BG, fg=theme.TEXT, font=theme.FONT_H1)
        self.title.pack(pady=(10, 2))
        self.body = tk.Label(self.pad, bg=theme.BG, fg=theme.MUTED, font=theme.FONT, wraplength=460)
        self.body.pack()
        self.preview = RoundedButton(self.pad, "", self.app.preview_step, 300, 40, primary=False)
        self.preview.pack(pady=(18, 4))
        self.hint = tk.Label(self.pad, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL)
        self.hint.pack()

    def refresh(self):
        self.title.configure(text=self.t("nav_" + self.step))
        self.body.configure(text=self.t("placeholder_body"))
        self.preview.set_text(self.t("preview_btn"))
        self.preview.set_enabled(self.app.wizard.state.simulate)
        self.hint.configure(text=self.t("preview_hint"))


def make_page_class(step):
    return type("Placeholder_" + step, (PlaceholderPage,), {"step": step})


class App(tk.Tk):
    def __init__(self, wizard=None, lang=None, env=None, deps=None):
        super().__init__()
        self.deps = dict(deps or {})     # injectable collaborators for pages (downloader, checker, lister, ...)
        self.wizard = wizard or WizardController(env)
        self.lang = lang if lang in i18n.LANGS else i18n.detect_language(env)
        self.current, self._trans, self._busy = None, None, False
        theme.apply(self)
        self.title(i18n.t("app_title", self.lang))
        self.geometry("1000x660")
        self.minsize(MIN_W, MIN_H)
        self._icon = tk.PhotoImage(master=self, data=base64.b64encode(icon_png(64)))
        self.iconphoto(True, self._icon)
        self._build_layout()
        self.pages = self._build_pages()
        self.bind_all("<Return>", lambda e: self._key(self.go_next))
        self.bind_all("<Escape>", lambda e: self._key(self.go_back))
        self.wizard.subscribe(self.sync)
        self.sync()

    # -- construction -------------------------------------------------
    def _build_layout(self):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        side = tk.Frame(self, bg=theme.BG, width=240)
        side.grid(row=0, column=0, sticky="ns", padx=(14, 0), pady=14)
        brand = tk.Frame(side, bg=theme.BG)
        brand.pack(anchor="w", pady=(4, 18), padx=6)
        self._logo = tk.PhotoImage(master=self, data=base64.b64encode(icon_png(48)))
        tk.Label(brand, image=self._logo, bg=theme.BG).pack(side="left")
        self.brand_label = tk.Label(brand, bg=theme.BG, fg=theme.TEXT, font=theme.FONT_H2, justify="left")
        self.brand_label.pack(side="left", padx=10)
        self.sidebar = StepSidebar(side, STEPS, self._labels())
        self.sidebar.pack(anchor="w")
        main = tk.Frame(self, bg=theme.BG)
        main.grid(row=0, column=1, sticky="nsew", padx=14, pady=14)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)
        top = tk.Frame(main, bg=theme.BG)
        top.grid(row=0, column=0, sticky="ew")
        self.lang_btn = RoundedButton(top, "", self.toggle_lang, 56, 30, primary=False)
        self.lang_btn.pack(side="right")
        self.sim_switch = Switch(top, self.wizard.state.simulate, self._on_sim, locked=self.wizard.simulation_locked)
        self.sim_switch.pack(side="right", padx=(8, 14))
        self.sim_switch.bind("<Button-1>", self._sim_clicked, add="+")
        self.sim_label = tk.Label(top, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL)
        self.sim_label.pack(side="right")
        self.badge_box = tk.Frame(top, bg=theme.BG)
        self.badge_box.pack(side="left")
        self.stage = tk.Frame(main, bg=theme.BG)
        self.stage.grid(row=1, column=0, sticky="nsew", pady=8)
        foot = tk.Frame(main, bg=theme.BG)
        foot.grid(row=2, column=0, sticky="ew")
        self.hint = tk.Label(foot, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL, anchor="w")
        self.hint.pack(side="left")
        self.next_btn = RoundedButton(foot, "", self.go_next, 130, 42)
        self.next_btn.pack(side="right")
        self.back_btn = RoundedButton(foot, "", self.go_back, 110, 42, primary=False)
        self.back_btn.pack(side="right", padx=10)

    def _build_pages(self):
        from .pages.done import DonePage
        from .pages.image import ImagePage
        from .pages.usb import UsbPage
        from .pages.welcome import WelcomePage
        from .pages.write import WritePage
        real = {"welcome": WelcomePage, "image": ImagePage, "usb": UsbPage, "write": WritePage, "done": DonePage}
        pages = {}
        for s in STEPS:
            cls = real.get(s) or make_page_class(s)
            pages[s] = cls(self.stage, self)
        return pages

    # -- helpers ------------------------------------------------------
    def t(self, key, **kw):
        return i18n.t(key, self.lang, **kw)

    def _labels(self):
        return {s: self.t("nav_" + s) for s in STEPS}

    def toast(self, text, kind="amber"):
        Toast(self, text, kind)

    def _key(self, action):
        w = self.focus_get()
        if w is not None and w.winfo_toplevel() is not self:
            return                              # a modal owns the keyboard
        if isinstance(w, (tk.Entry, tk.Text)):
            return
        action()

    # -- actions ------------------------------------------------------
    def go_next(self):
        page = self.pages.get(self.wizard.state.step)
        if page is not None and page.before_next():
            return
        self.wizard.next()

    def go_back(self):
        self.wizard.back()

    def preview_step(self):
        self.wizard.preview_complete_step()

    def toggle_lang(self):
        self.lang = "en" if self.lang == "es" else "es"
        self.title(self.t("app_title"))
        self.sync(force_text=True)

    def _on_sim(self, value):
        self.wizard.set_simulate(value)

    def _sim_clicked(self, _e):
        if self.wizard.simulation_locked:
            self.toast(self.t("sim_locked"), "amber")

    # -- state -> UI --------------------------------------------------
    def sync(self, force_text=False):
        wz = self.wizard
        step = wz.state.step
        self.brand_label.configure(text="SteamOS\nDeck Flasher")
        self.sidebar.set_labels(self._labels())
        self.sidebar.set_active(step)
        self.lang_btn.set_text(self.t("lang_switch"))
        self.sim_label.configure(text=self.t("sim_switch"))
        if self.sim_switch.value != wz.state.simulate:
            self.sim_switch.set_value(wz.state.simulate)
        for w in self.badge_box.winfo_children():
            w.destroy()
        StatusChip(self.badge_box, self.t("sim_badge" if wz.state.simulate else "real_badge"),
                   "amber" if wz.state.simulate else "red").pack()
        self.back_btn.set_text(self.t("btn_back"))
        self.next_btn.set_text(self.t("btn_next"))
        self.back_btn.set_enabled(wz.can_back())
        self.next_btn.set_enabled(self.pages[step].next_enabled(wz.can_next()) and step != STEPS[-1])
        reason = wz.blocked_reason()
        self.hint.configure(text=self.t(reason) if reason and step != "done" else "")
        if step != self.current:
            self.show_page(step)
        for p in self.pages.values():
            p.refresh()

    def show_page(self, step):
        new, old = self.pages[step], self.pages.get(self.current)
        direction = 1 if old is None or STEPS.index(step) >= STEPS.index(self.current) else -1
        if self._trans:
            self._trans.cancel()
            self._finish_transition()
        self.current = step
        if old is None or old is new:
            new.place(relx=0, rely=0, relwidth=1, relheight=1)
            new.on_show()
            return
        self._old = old
        new.place(relx=direction, rely=0, relwidth=1, relheight=1)
        new.lift()

        def frame(v):
            new.place_configure(relx=direction * (1 - v))
            old.place_configure(relx=-direction * v * .3)
        self._trans = Animation(self, 0.3, frame, anim.ease_in_out_cubic, on_done=self._finish_transition)
        new.on_show()

    def _finish_transition(self):
        old = getattr(self, "_old", None)
        if old is not None and old is not self.pages[self.current]:
            old.place_forget()
        self.pages[self.current].place_configure(relx=0)
        self._old, self._trans = None, None
