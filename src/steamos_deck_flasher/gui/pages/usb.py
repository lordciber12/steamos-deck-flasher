"""USB page: safe-device cards, refresh, empty state, simulation switch, typed-id confirmation modal on Next."""
import tkinter as tk

from ...device_model import human_size
from ...usb_ctl import UsbController
from .. import icons, theme
from ..app import Page
from ..widgets import Card, DarkModal, RoundedButton, Switch

CARD_W, CARD_H = 560, 70


class UsbPage(Page):
    step = "usb"

    def build(self):
        lister = self.app.deps.get("lister")
        self.ctl = UsbController(self.app.wizard, *([lister] if lister else []))
        self._sig, self.modal = None, None
        self.title = tk.Label(self, bg=theme.BG, fg=theme.TEXT, font=theme.FONT_H1)
        self.title.pack(pady=(14, 2))
        self.sub = tk.Label(self, bg=theme.BG, fg=theme.MUTED, font=theme.FONT, wraplength=600)
        self.sub.pack()
        bar = tk.Frame(self, bg=theme.BG)
        bar.pack(pady=(10, 4))
        self.refresh_btn = RoundedButton(bar, "", self.rescan, 120, 34, primary=False)
        self.refresh_btn.pack(side="left", padx=(0, 18))
        self.sim_label = tk.Label(bar, bg=theme.BG, fg=theme.TEXT, font=theme.FONT_BOLD)
        self.sim_switch = Switch(bar, self.app.wizard.state.simulate, self.app._on_sim, locked=self.app.wizard.simulation_locked)
        self.sim_switch.pack(side="right")
        self.sim_label.pack(side="right", padx=8)
        self.sim_hint = tk.Label(self, bg=theme.BG, fg=theme.AMBER, font=theme.FONT_SMALL)
        self.sim_hint.pack()
        self.list = tk.Frame(self, bg=theme.BG)
        self.list.pack(pady=8)
        self.note = tk.Label(self, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL, wraplength=600)
        self.note.pack()

    def on_show(self):
        self.ctl.reset_confirmation()       # a fresh typed confirmation is required every time this page is entered
        self.rescan()

    def rescan(self):
        self.ctl.scan()
        self.refresh()

    # -- Next opens the typed confirmation ----------------------------------------
    def next_enabled(self, default):
        return default or self.ctl.can_continue()

    def before_next(self):
        d = self.ctl.selected()
        if d is None or self.app.wizard.device_confirmed:
            return d is None                # nothing chosen: swallow; confirmed: let the wizard advance
        if self.modal is not None:
            return True
        self.modal = DarkModal(
            self.app, self.t("modal_title"), self.t("modal_message", label=d.label(), device=d.id), self.ctl.validator(),
            self._modal_done, self.t("btn_confirm"), self.t("btn_cancel"), self.t("modal_prompt", device=d.id))
        return True

    def _modal_done(self, ok):
        typed, self.modal = self.modal.var.get(), None
        if ok and self.ctl.confirm(typed):
            self.app.wizard.next()

    # -- drawing --------------------------------------------------------------------
    def refresh(self):
        self.ctl.apply()
        s = self.app.wizard.state
        size = human_size(self.ctl.required_bytes)
        self.title.configure(text=self.t("usb_title"))
        self.sub.configure(text=self.t("usb_sub", size=size))
        self.refresh_btn.set_text(self.t("btn_refresh"))
        self.sim_label.configure(text=self.t("sim_switch"))
        if self.sim_switch.value != s.simulate:
            self.sim_switch.set_value(s.simulate)
        self.sim_hint.configure(text=self.t("sim_page_hint" if s.simulate else "real_page_hint"),
                                fg=theme.AMBER if s.simulate else theme.RED)
        cards = self.ctl.cards()
        sig = (tuple(cards), self.app.lang, size, self.ctl.error, len(self.ctl.excluded()))
        if sig != self._sig:
            self._sig = sig
            self._draw_list(cards, size)
        hidden = len(self.ctl.excluded())
        self.note.configure(text=self.t("usb_error", error=self.ctl.error) if self.ctl.error
                            else self.t("usb_hidden", n=hidden) if hidden else "",
                            fg=theme.RED if self.ctl.error else theme.MUTED)

    def _draw_list(self, cards, size):
        for w in self.list.winfo_children():
            w.destroy()
        self.cards = {}
        if not cards:
            self._empty(size)
        for info in cards:
            card = Card(self.list, CARD_W, CARD_H, self._content(info), lambda i=info.id: self._pick(i))
            card.pack(pady=3)
            card.set_selected(info.selected)
            self.cards[info.id] = card

    def _pick(self, device_id):
        self.ctl.select(device_id)

    def _content(self, info):
        def draw(c, w, h, glow):
            col = theme.TEAL if info.selected else theme.BLUE
            icons.draw(c, "usb", 42, h / 2, 34, col)
            name = info.title or self.t("unknown_device")
            c.create_text(76, h / 2 - 12, text=name, anchor="w", fill=theme.TEXT, font=theme.FONT_H2)
            tag = "  (%s)" % self.t("usb_simulated") if info.simulated else ""
            c.create_text(76, h / 2 + 12, text="%s  -  %s%s" % (info.id, info.bus, tag), anchor="w", fill=theme.MUTED,
                          font=theme.FONT_SMALL)
            c.create_text(w - 70, h / 2, text=info.size, anchor="e", fill=theme.TEXT, font=theme.FONT_H2)
            if info.selected:
                c.create_oval(w - 54, h / 2 - 12, w - 30, h / 2 + 12, fill=theme.TEAL, outline="")
                icons.draw(c, "check", w - 42, h / 2, 14, "#04101f")
        return draw

    def _empty(self, size):
        box = tk.Frame(self.list, bg=theme.BG)
        box.pack(pady=18)
        c = tk.Canvas(box, width=130, height=110, bg=theme.BG, highlightthickness=0)
        c.pack()
        c.create_oval(10, 10, 120, 100, outline=theme.BORDER, dash=(4, 4), width=2)
        icons.draw(c, "usb", 65, 55, 56, theme.MUTED)
        tk.Label(box, text=self.t("usb_empty_title"), bg=theme.BG, fg=theme.TEXT, font=theme.FONT_H2).pack(pady=(6, 2))
        tk.Label(box, text=self.t("usb_empty_body", size=size), bg=theme.BG, fg=theme.MUTED, font=theme.FONT,
                 wraplength=460).pack()
