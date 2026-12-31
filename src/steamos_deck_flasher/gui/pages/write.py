"""Write page: animated progress bar, step checklist from the plan, log pane, cancel. Never auto-elevates."""
import os
import tkinter as tk

from ...write_ctl import DONE, FAILED, RUNNING, WriteController
from .. import icons, theme
from ..app import Page
from ..widgets import AnimatedProgressBar, RoundedButton

POLL_MS = 60


class WritePage(Page):
    step = "write"

    def build(self):
        d = self.app.deps
        kw = {k: d[k] for k in ("lister", "run_cmd", "open_device", "privileged", "expected_sha256", "pace") if k in d}
        kw.setdefault("expected_sha256", self._image_sha)
        self.ctl = WriteController(self.app.wizard, **kw)
        self._sig = None
        self.title = tk.Label(self, bg=theme.BG, fg=theme.TEXT, font=theme.FONT_H1)
        self.title.pack(pady=(6, 0))
        self.sub = tk.Label(self, bg=theme.BG, fg=theme.AMBER, font=theme.FONT, wraplength=620)
        self.sub.pack()
        self.target = tk.Label(self, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL)
        self.target.pack(pady=(2, 6))
        self.bar = AnimatedProgressBar(self, 560, 16)
        self.bar.pack()
        self.pct = tk.Label(self, bg=theme.BG, fg=theme.TEXT, font=theme.FONT_BOLD)
        self.pct.pack()
        self.steps_box = tk.Frame(self, bg=theme.BG)
        self.steps_box.pack(pady=6)
        self.msg = tk.Label(self, bg=theme.BG, fg=theme.MUTED, font=theme.FONT, wraplength=620, justify="center")
        self.msg.pack()
        row = tk.Frame(self, bg=theme.BG)
        row.pack(pady=6)
        self.start_btn = RoundedButton(row, "", self.ctl.start, 190, 40)
        self.start_btn.pack(side="left", padx=6)
        self.cancel_btn = RoundedButton(row, "", self.ctl.cancel, 120, 40, primary=False)
        self.log_title = tk.Label(self, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_SMALL)
        self.log_title.pack(anchor="w", padx=60)
        self.logbox = tk.Text(self, height=6, width=74, bg=theme.SURFACE, fg=theme.MUTED, relief="flat", font=("Courier", 9),
                              state="disabled", highlightthickness=1, highlightbackground=theme.BORDER)
        self.logbox.pack(padx=60, fill="x")
        self._job, self._nlog = None, 0
        self.bind("<Destroy>", self._stop_poll, add="+")
        self._poll()

    def _image_sha(self):
        """Decompressed-image SHA-256 from the Image page's integrity check (the runner re-checks it while writing)."""
        res = getattr(getattr(self.app.pages.get("image"), "ctl", None), "result", None)
        return res.image_sha256 if res is not None and res.intact else ""

    def _stop_poll(self, event):
        if event.widget is self and self._job is not None:
            self.after_cancel(self._job)
            self._job = None

    def _poll(self):
        if self.ctl.pump():
            self.refresh()
        self._job = self.after(POLL_MS, self._poll)

    def on_show(self):
        self.ctl.prepare()
        self.refresh()

    def refresh(self):
        s, c = self.app.wizard.state, self.ctl
        if s.step == "write" and s.write_state != "running":
            c.prepare()
        sim = c.will_simulate
        self.title.configure(text=self.t("write_title"))
        if sim:
            self.sub.configure(text=self.t("write_sub_sim"), fg=theme.AMBER)
        elif s.device is not None:
            self.sub.configure(text=self.t("write_sub_real", label=s.device.label(), device=s.device.id), fg=theme.RED)
        self.target.configure(text=self.t("write_target", image=os.path.basename(s.image_path) or "-"))
        self.bar.set_value(self.app.wizard.write_overall if s.write_state != "idle" else 0)
        pct = int(self.app.wizard.write_overall * 100) if s.write_state != "idle" else 0
        self.pct.configure(text=self.t("write_pct", pct=pct))
        self._draw_steps(c.items(self.app.lang))
        running = s.write_state == "running"
        self.start_btn.set_text(self.t("btn_write_sim" if sim else "btn_write_start"))
        self.start_btn.set_enabled(not running and s.write_state != "done" and self.app.wizard.device_confirmed)
        self.cancel_btn.set_text(self.t("btn_cancel"))
        if running and not self.cancel_btn.winfo_ismapped():
            self.cancel_btn.pack(side="left", padx=6)
        elif not running and self.cancel_btn.winfo_ismapped():
            self.cancel_btn.pack_forget()
        if c.error_key and s.write_state != "running":
            self.msg.configure(text=c.error_text(self.app.lang), fg=theme.RED)
        elif s.write_state == "done":
            self.msg.configure(text=self.t("sim_notice" if c.simulated else "write_ok"), fg=theme.GREEN)
        else:
            self.msg.configure(text=self.t("write_cancel_note") if running else "", fg=theme.MUTED)
        self.log_title.configure(text=self.t("write_log_title"))
        self._draw_log()

    def _draw_steps(self, items):
        sig = (tuple(items), self.app.lang)
        if sig == self._sig:
            return
        self._sig = sig
        for w in self.steps_box.winfo_children():
            w.destroy()
        for it in items:
            r = tk.Frame(self.steps_box, bg=theme.BG)
            r.pack(anchor="w", pady=1)
            c = tk.Canvas(r, width=22, height=22, bg=theme.BG, highlightthickness=0)
            c.pack(side="left")
            col = {DONE: theme.GREEN, RUNNING: theme.BLUE, FAILED: theme.RED}.get(it.status, theme.BORDER)
            c.create_oval(3, 3, 19, 19, outline=col, width=2, fill=col if it.status in (DONE, FAILED) else "")
            if it.status == DONE:
                icons.draw(c, "check", 11, 11, 10, "#04101f")
            tk.Label(r, text=it.text, bg=theme.BG, font=theme.FONT_SMALL,
                     fg=theme.TEXT if it.status in (RUNNING, DONE) else theme.MUTED).pack(side="left", padx=6)

    def _draw_log(self):
        lines = self.ctl.log
        if len(lines) == self._nlog:
            return
        self.logbox.configure(state="normal")
        if len(lines) < self._nlog:
            self.logbox.delete("1.0", "end")
            self._nlog = 0
        self.logbox.insert("end", "".join(l + "\n" for l in lines[self._nlog:]))
        self.logbox.see("end")
        self.logbox.configure(state="disabled")
        self._nlog = len(lines)
