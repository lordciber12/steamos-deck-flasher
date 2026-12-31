"""Welcome page: pick the Steam device family with three hover-glow cards."""
import tkinter as tk

from ...wizard import FAMILIES
from .. import icons, theme
from ..app import Page
from ..widgets import Card

ICON = {"deck": "handheld", "machine": "machine", "frame": "headset"}


class WelcomePage(Page):
    step = "welcome"

    def build(self):
        self.title = tk.Label(self, bg=theme.BG, fg=theme.TEXT, font=theme.FONT_H1)
        self.title.pack(pady=(26, 6))
        self.sub = tk.Label(self, bg=theme.BG, fg=theme.MUTED, font=theme.FONT, wraplength=560)
        self.sub.pack()
        row = tk.Frame(self, bg=theme.BG)
        row.pack(expand=True)
        self.cards = {}
        for fam in FAMILIES:
            card = Card(row, 220, 250, self._content(fam), lambda f=fam: self.app.wizard.select_family(f))
            card.pack(side="left", padx=10)
            self.cards[fam] = card

    def _content(self, fam):
        def draw(c, w, h, glow):
            selected = self.app.wizard.state.family == fam
            col = theme.TEAL if selected else theme.BLUE
            icons.draw(c, ICON[fam], w / 2, 82, 84, col if glow > .02 else theme.MUTED if not selected else col)
            c.create_text(w / 2, 150, text=self.t("family_" + fam), fill=theme.TEXT, font=theme.FONT_H2)
            c.create_text(w / 2, 192, text=self.t("family_%s_desc" % fam), fill=theme.MUTED, font=theme.FONT_SMALL,
                          width=w - 56, justify="center")
            if selected:
                c.create_oval(w - 44, 16, w - 20, 40, fill=theme.TEAL, outline="")
                icons.draw(c, "check", w - 32, 28, 14, "#04101f")
        return draw

    def refresh(self):
        self.title.configure(text=self.t("welcome_title"))
        self.sub.configure(text=self.t("welcome_sub"))
        for fam, card in self.cards.items():
            card.set_selected(self.app.wizard.state.family == fam)
