"""Image page: Steam EULA gate, download (worker thread) or local file, integrity chips, optional expected hash."""
import os
import tkinter as tk
import webbrowser
from tkinter import filedialog, ttk

from ... import i18n
from ...device_model import human_size
from ...image_ctl import ImageController, speed_text
from .. import theme
from ..app import Page
from ..widgets import AnimatedProgressBar, RoundedButton, StatusChip

POLL_MS = 80


class ImagePage(Page):
    step = "image"

    def build(self):
        d = self.app.deps
        self.ctl = ImageController(self.app.wizard, **{k: d[k] for k in ("downloader", "checker", "resolver", "dest_dir")
                                                       if k in d})
        self._chips_sig = None
        self.title = tk.Label(self, bg=theme.BG, fg=theme.TEXT, font=theme.FONT_H1)
        self.title.pack(pady=(6, 0))
        self.sub = tk.Label(self, bg=theme.BG, fg=theme.MUTED, font=theme.FONT, wraplength=600)
        self.sub.pack()
        box = tk.Frame(self, bg=theme.BG)
        box.pack(pady=4)
        self.eula_var = tk.BooleanVar(value=False)          # unchecked by default
        self.eula_box = ttk.Checkbutton(box, variable=self.eula_var, command=self._eula_clicked)
        self.eula_box.pack(anchor="w")
        self.eula_link = tk.Label(box, bg=theme.BG, fg=theme.BLUE, font=theme.FONT_SMALL, cursor="hand2")
        self.eula_link.pack(anchor="w", padx=24)
        self.eula_link.bind("<Button-1>", lambda e: webbrowser.open(i18n.EULA_URL))
        row = tk.Frame(box, bg=theme.BG)
        row.pack(anchor="w", pady=(10, 4))
        self.dl_btn = RoundedButton(row, "", self.ctl.start_download, 140, 38)
        self.dl_btn.pack(side="left")
        self.cancel_btn = RoundedButton(row, "", self.ctl.cancel, 110, 38, primary=False)
        self.bar = AnimatedProgressBar(box, 560, 14)
        self.bar.pack(anchor="w", pady=(2, 2))
        self.status = tk.Label(box, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL, anchor="w", justify="left", wraplength=560)
        self.status.pack(anchor="w")
        local = tk.Frame(box, bg=theme.BG)
        local.pack(anchor="w", fill="x", pady=(6, 0))
        self.local_hint = tk.Label(local, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL)
        self.local_hint.pack(side="left")
        self.local_btn = RoundedButton(local, "", self._pick_local, 200, 34, primary=False)
        self.local_btn.pack(side="right")
        self.exp_label = tk.Label(box, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL)
        self.exp_label.pack(anchor="w", pady=(6, 1))
        self.exp_var = tk.StringVar()
        self.exp_var.trace_add("write", lambda *_: self.ctl.set_expected(self.exp_var.get()))
        tk.Entry(box, textvariable=self.exp_var, bg=theme.SURFACE_HI, fg=theme.TEXT, insertbackground=theme.TEXT, relief="flat",
                 font=theme.FONT_SMALL, width=72, highlightthickness=1, highlightbackground=theme.BORDER,
                 highlightcolor=theme.BLUE).pack(anchor="w", ipady=4)
        self.chip_box = tk.Frame(box, bg=theme.BG)
        self.chip_box.pack(anchor="w", pady=(6, 0))
        self.note = tk.Label(box, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL, wraplength=560, justify="left")
        self.note.pack(anchor="w")
        self._job = None
        self.bind("<Destroy>", self._stop_poll, add="+")
        self._poll()

    def _stop_poll(self, event):
        if event.widget is self and self._job is not None:
            self.after_cancel(self._job)
            self._job = None

    def _poll(self):
        self.ctl.pump()
        self._job = self.after(POLL_MS, self._poll)

    def _eula_clicked(self):
        self.ctl.set_eula(self.eula_var.get())

    def _pick_local(self):
        path = filedialog.askopenfilename(title=self.t("pick_title"), filetypes=[("SteamOS image", "*.bz2 *.zip *.img")])
        if path:
            self.ctl.use_local(path)

    def refresh(self):
        s, c = self.app.wizard.state, self.ctl
        self.title.configure(text=self.t("image_title"))
        self.sub.configure(text=self.t("image_sub"))
        self.eula_box.configure(text=self.t("eula_check"))
        self.eula_link.configure(text=self.t("eula_link", url=i18n.EULA_URL))
        if self.eula_var.get() != s.eula_accepted:
            self.eula_var.set(s.eula_accepted)
        running = s.download_state == "running"
        self.dl_btn.set_text(self.t("btn_download"))
        self.dl_btn.set_enabled(c.can_download())
        self.cancel_btn.set_text(self.t("btn_cancel"))
        if running and not self.cancel_btn.winfo_ismapped():
            self.cancel_btn.pack(side="left", padx=10)
        elif not running and self.cancel_btn.winfo_ismapped():
            self.cancel_btn.pack_forget()
        self.local_hint.configure(text=self.t("local_hint"))
        self.local_btn.set_text(self.t("btn_pick_local"))
        self.exp_label.configure(text=self.t("expected_label") + "  -  " + self.t("expected_hint"))
        self.bar.set_value(s.download_fraction if s.download_state in ("running", "done") else 0)
        self.status.configure(text=self._status_text(s, c), fg=theme.RED if s.download_state == "failed" or c.error_key else theme.MUTED)
        self._chips(s)
        self.note.configure(text=self.t("integrity_note") if s.chips else "")

    def _status_text(self, s, c):
        if c.error_key:
            return self.t(c.error_key)
        if s.download_state == "failed":
            return self.t("dl_failed", error=s.error)
        p = c.progress
        if s.download_state == "running" and p is not None:
            done = human_size(p.done)
            head = self.t("dl_running", done=done, total=human_size(p.total)) if p.total else self.t("dl_running_unknown", done=done)
            speed, eta = speed_text(p)
            return head + "\n" + self.t("dl_speed_eta", speed=speed, eta=eta)
        if s.download_state == "running":
            return self.t("dl_running_unknown", done=human_size(0))
        if s.integrity == "checking":
            return self.t("check_running", done=human_size(c.check_done))
        if s.image_path:
            return self.t("image_current", name=os.path.basename(s.image_path))
        return self.t("image_none")

    def _chips(self, s):
        view = self.ctl.chip_view()
        sig = (tuple(view), self.app.lang)
        if sig == self._chips_sig:
            return
        self._chips_sig = sig
        for w in self.chip_box.winfo_children():
            w.destroy()
        for key, kind in view:
            StatusChip(self.chip_box, self.t(key), kind).pack(anchor="w", pady=1)
