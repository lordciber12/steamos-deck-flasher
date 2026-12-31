"""Done page: success screen with boot instructions. States plainly when the run was only a simulation."""
import tkinter as tk
import webbrowser

from ...done_ctl import DoneController
from .. import icons, theme
from ..app import Page
from ..widgets import RoundedButton


class DonePage(Page):
    step = "done"

    def build(self):
        self.ctl = DoneController(self.app.wizard, self._write_was_simulated)
        head = tk.Frame(self, bg=theme.BG)
        head.pack(pady=(0, 0))
        self.icon = tk.Canvas(head, width=34, height=34, bg=theme.BG, highlightthickness=0)
        self.icon.pack(side="left", padx=(0, 8))
        self.title = tk.Label(head, bg=theme.BG, fg=theme.TEXT, font=theme.FONT_H1)
        self.title.pack(side="left")
        self.banner = tk.Label(self, bg=theme.SURFACE, font=theme.FONT_BOLD, justify="left", padx=12, pady=3,
                               highlightthickness=2)
        self.banner.pack(pady=(2, 4), padx=20, fill="x")
        cols = tk.Frame(self, bg=theme.BG)
        cols.pack(padx=20, fill="x")
        cols.columnconfigure((0, 1), weight=1, uniform="c")
        self.left = tk.Frame(cols, bg=theme.BG)
        self.left.grid(row=0, column=0, sticky="nw", padx=(0, 10))
        self.right = tk.Frame(cols, bg=theme.BG)
        self.right.grid(row=0, column=1, sticky="nw")
        self.notes = tk.Label(self, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL, justify="left")
        self.notes.pack(padx=20, pady=(4, 0), anchor="w")
        row = tk.Frame(self, bg=theme.BG)
        row.pack(padx=20, pady=(2, 0), fill="x")
        self.close_btn = RoundedButton(row, "", self.app.destroy, 90, 34, primary=False)
        self.close_btn.pack(side="right")
        self.again_btn = RoundedButton(row, "", self.start_over, 140, 34, primary=False)
        self.again_btn.pack(side="right", padx=8)
        self.link = tk.Label(row, bg=theme.BG, fg=theme.BLUE, font=theme.FONT_SMALL, cursor="hand2", justify="left")
        self.link.pack(side="left")
        self.link.bind("<Button-1>", lambda e: webbrowser.open(self.ctl.view().help_url))
        self._sig, self._wrap = None, 0
        self.bind("<Configure>", self._resize)

    def _col(self):
        return max(180, (self._wrap - 40 - 10) // 2 - 6) if self._wrap else 300

    def _resize(self, event):
        """Wrap text to the page width (the window can be resized down to the minimum size)."""
        if event.widget is not self or abs(event.width - self._wrap) < 4:
            return
        self._wrap = event.width
        col = self._col()
        self.banner.configure(wraplength=event.width - 40 - 26)
        self.notes.configure(wraplength=event.width - 40)
        self.link.configure(wraplength=max(200, event.width - 40 - 260))
        for box in (self.left, self.right):
            for w in box.winfo_children():
                w.configure(wraplength=col)

    def _write_was_simulated(self):
        ctl = getattr(getattr(self.app, "pages", {}).get("write"), "ctl", None)   # pages is not set while building
        return True if ctl is None else ctl.simulated

    def start_over(self):
        self.ctl.start_over()

    def refresh(self):
        v = self.ctl.view()
        sig = (v, self.app.lang, self.ctl.device_text())
        if sig == self._sig:
            return
        self._sig = sig
        txt = lambda k: self.ctl.text(k, self.app.lang)   # noqa: E731
        col = theme.AMBER if v.simulated else theme.GREEN
        self.icon.delete("all")
        icons.draw(self.icon, "check", 17, 17, 28, col)
        self.title.configure(text=txt(v.title_key))
        self.banner.configure(text=txt(v.banner_key), fg=col, highlightbackground=col)
        for box in (self.left, self.right):
            for w in box.winfo_children():
                w.destroy()
        tk.Label(self.left, text=txt(v.boot_title_key), bg=theme.BG, fg=theme.TEXT, font=theme.FONT_BOLD,
                 wraplength=self._col(), justify="left").pack(anchor="w", pady=(0, 4))
        for i, key in enumerate(v.steps, 1):
            tk.Label(self.left, text="%d. %s" % (i, txt(key)), bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL,
                     wraplength=self._col(), justify="left").pack(anchor="w", pady=1)
        tk.Label(self.right, text=txt("done_menu_title"), bg=theme.BG, fg=theme.TEXT, font=theme.FONT_BOLD,
                 wraplength=self._col(), justify="left").pack(anchor="w", pady=(0, 4))
        for i, (name, desc) in enumerate(v.options):
            danger = i == 0
            tk.Label(self.right, text=txt(name), bg=theme.BG, fg=theme.RED if danger else theme.TEXT,
                     font=theme.FONT_BOLD).pack(anchor="w")
            tk.Label(self.right, text=txt(desc), bg=theme.BG, fg=theme.RED if danger else theme.MUTED,
                     font=theme.FONT_SMALL, wraplength=self._col(), justify="left").pack(anchor="w", pady=(0, 3))
        self.notes.configure(text="\n".join(txt(k) for k in v.notes))
        self.link.configure(text=txt("done_help_link"))
        self.again_btn.set_text(txt("done_btn_again"))
        self.close_btn.set_text(txt("done_btn_close"))
