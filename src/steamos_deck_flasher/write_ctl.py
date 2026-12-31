"""Write-page logic with no GUI dependency: runs the plan in a worker thread, models progress, maps errors.

The worker never touches the wizard; it posts messages that pump() applies on the GUI thread.
Simulation (the default, forced by STEAMOS_DECK_FLASHER_SIMULATE=1) never calls run_cmd or open_device.
"""
import dataclasses
import queue
import subprocess
import threading
import zipfile
from dataclasses import dataclass
from typing import Callable, List, Optional

from . import devices as devmod, i18n, imagefile, plan as planmod, runner, writer
from .wizard import SIM_DEVICE

PENDING, RUNNING, DONE, FAILED = "pending", "running", "done", "failed"


@dataclass(frozen=True)
class ItemView:
    text: str
    status: str       # pending / running / done / failed


def map_error(exc: BaseException, kind: str = "", platform: str = "linux"):
    """-> (i18n key, detail). `kind` is the plan step kind that was running. Privilege is never auto-elevated."""
    if isinstance(exc, runner.NeedsPrivilege):
        return str(exc), ""
    if isinstance(exc, writer.WriteCancelled):
        return "write_cancelled", ""
    if isinstance(exc, runner.SafetyError):
        return "write_err_safety", str(exc)
    if isinstance(exc, PermissionError):
        return runner.privilege_message_key(platform), ""
    if isinstance(exc, runner.RunnerError):
        return ("write_err_verify" if kind == "verify" else "write_err_runner"), str(exc)
    if isinstance(exc, subprocess.CalledProcessError):
        cmd = exc.cmd[0] if isinstance(exc.cmd, (list, tuple)) and exc.cmd else str(exc.cmd)
        return "write_err_command", "%s (exit %s)" % (cmd, exc.returncode)
    if isinstance(exc, (imagefile.ImageFormatError, EOFError, zipfile.BadZipFile)):
        return "write_err_image", str(exc)
    if isinstance(exc, (writer.WriteError, OSError, subprocess.SubprocessError)):
        return "write_err_io", str(exc) or type(exc).__name__
    return "write_err_unknown", "%s: %s" % (type(exc).__name__, exc)


def _build_plan(device, image_path, image_size):
    """build_plan(), except the demo device: its id is deliberately not a real device shape, so the plan is built on a
    placeholder id and relabelled. Such a plan is only ever played back (real runs refuse the demo device)."""
    if device.id != SIM_DEVICE.id:
        return planmod.build_plan(device, image_path, image_size)
    alias = "/dev/sdz"
    p = planmod.build_plan(dataclasses.replace(device, id=alias, path=alias), image_path, image_size)
    fix = lambda t: tuple(x.replace(alias, device.id) for x in t)     # noqa: E731
    steps = tuple(dataclasses.replace(st, argv=fix(st.argv) if st.argv else None,
                                      params=tuple((k, v.replace(alias, device.id)) for k, v in st.params))
                  for st in p.steps)
    return planmod.Plan(device, image_path, image_size, steps)


def _forbidden(what):
    def f(*a, **k):
        raise AssertionError("%s must not be used in simulation" % what)
    return f


class WriteController:
    def __init__(self, wizard, lister: Optional[Callable] = None, run_cmd: Optional[Callable] = None,
                 open_device: Optional[Callable] = None, privileged: Optional[Callable[[], bool]] = None,
                 expected_sha256: Callable[[], str] = lambda: "", pace: float = 0.2):
        self.wizard, self.privileged, self.expected_sha256 = wizard, privileged, expected_sha256
        self.lister = lister or devmod.list_devices
        self._run_cmd = run_cmd or subprocess.run         # looked up now, not at import
        self._open_device, self.pace = open_device or open, pace
        self.q = queue.Queue()
        self.plan = None              # type: Optional[planmod.Plan]
        self.statuses = []            # type: List[str]
        self.log = []                 # type: List[str]
        self.error_key, self.error_detail, self.result = "", "", None
        self.simulated = True
        self._gen, self._cancel, self._thread = 0, threading.Event(), None

    # -- plan preview ---------------------------------------------------------
    def prepare(self) -> bool:
        """Build the plan for the chosen device (idempotent while running). False when there is nothing to show."""
        s = self.wizard.state
        if s.write_state == "running":
            return self.plan is not None
        if s.write_state != "failed":
            self.error_key, self.error_detail = "", ""
        if s.device is None or not s.image_path:
            self.plan, self.statuses = None, []
            return False
        try:
            self.plan = _build_plan(s.device, s.image_path, s.image_size or None)
        except planmod.PlanError as exc:
            self.plan, self.statuses = None, []
            self.error_key, self.error_detail = "write_err_plan", str(exc)
            return False
        if len(self.statuses) != len(self.plan.steps):
            self.statuses = [PENDING] * len(self.plan.steps)
        return True

    @property
    def will_simulate(self) -> bool:
        return runner.resolve_simulation(self.wizard.state.simulate, self.wizard.env)

    @property
    def running(self) -> bool:
        return self.wizard.state.write_state == "running"

    def items(self, lang: str = "en") -> List[ItemView]:
        if self.plan is None:
            return []
        return [ItemView(i18n.t("step_" + st.key, lang, **dict(st.params)), self.statuses[i])
                for i, st in enumerate(self.plan.steps)]

    def error_text(self, lang: str = "en") -> str:
        return i18n.t(self.error_key, lang, detail=self.error_detail) if self.error_key else ""

    # -- actions --------------------------------------------------------------
    def start(self) -> bool:
        """Begin the plan. Needs the write step, a good image and the typed device confirmation from the USB page."""
        wz, s = self.wizard, self.wizard.state
        if s.step != "write" or s.write_state == "running" or not wz.device_confirmed or s.integrity != "ok":
            return False
        self.error_key, self.error_detail, self.result, self.log = "", "", None, []
        if not self.prepare():
            wz.finish_write(False, self.error_key or "write_err_plan")
            return False
        sim = self.will_simulate
        if not wz.begin_write(tuple(st.kind for st in self.plan.steps)):
            return False
        self.simulated = sim
        self.statuses = [PENDING] * len(self.plan.steps)
        self._gen += 1
        self._cancel = threading.Event()
        self._thread = threading.Thread(target=self._job, args=(self._gen, self._cancel, self.plan, sim,
                                                                 self.expected_sha256() or ""), daemon=True)
        self._thread.start()
        return True

    def cancel(self):
        if self.running:
            self._cancel.set()

    def wait(self, timeout: float = 10.0):
        if self._thread is not None:
            self._thread.join(timeout)

    # -- worker thread (no wizard access) -------------------------------------
    def _job(self, gen, cancel, plan, sim, expected):
        post = lambda kind, data=None: self.q.put((gen, kind, data))   # noqa: E731
        cur = {"i": -1}
        size = plan.image_size or 0

        def goto(i):
            if i > cur["i"]:
                cur["i"] = i
                st = plan.steps[i]
                post("step", i)
                post("log", "RUN %s %s" % (st.key, " ".join(st.argv) if st.argv else ""))

        def kind_index(kind, after):
            for i in range(max(after, 0), len(plan.steps)):
                if plan.steps[i].kind == kind:
                    return i
            return max(after, 0)

        def run_cmd(argv, **kw):
            if cancel.is_set():
                raise writer.WriteCancelled("cancelled before running a command")
            goto(kind_index("command", cur["i"] + 1))
            return self._run_cmd(argv, **kw)

        def progress(phase, n):
            goto(kind_index(phase, max(cur["i"], 0)))
            post("frac", (cur["i"], min(1.0, n / size) if size else 0.0))

        try:
            if sim:
                res = runner.run_plan(plan, simulate=True, env=self.wizard.env, run_cmd=_forbidden("run_cmd"),
                                      open_device=_forbidden("open_device"))
                for i, line in enumerate(res.log):
                    self._sim_step(i, plan, line, goto, post, cancel)
            else:
                if plan.device.id == SIM_DEVICE.id:
                    raise runner.SafetyError("the simulated device cannot be written for real")
                res = runner.run_plan(
                    plan, simulate=False, env=self.wizard.env, run_cmd=run_cmd, open_device=self._open_device,
                    privileged=self.privileged, expected_image_sha256=expected, progress=progress,
                    cancel=cancel.is_set, revalidate=lambda d: devmod.find_device(list(self.lister()), d.id))
                if not res.ok:
                    raise runner.RunnerError("read-back verification FAILED: the device does not match the image")
            post("done", res)
        except BaseException as exc:       # every failure ends as a visible, mapped error
            key, detail = map_error(exc, plan.steps[cur["i"]].kind if cur["i"] >= 0 else "", plan.device.platform)
            post("fail", (cur["i"], key, detail))

    def _sim_step(self, i, plan, line, goto, post, cancel):
        goto(i)
        post("log", line)
        ticks = 10 if plan.steps[i].kind in ("write", "verify") else 1
        for n in range(1, ticks + 1):
            if cancel.wait(self.pace if ticks == 1 else self.pace / 2):
                raise writer.WriteCancelled("cancelled")
            if ticks > 1:
                post("frac", (i, n / ticks))

    # -- GUI thread -------------------------------------------------------------
    def pump(self) -> int:
        n, wz = 0, self.wizard
        while True:
            try:
                gen, kind, data = self.q.get_nowait()
            except queue.Empty:
                return n
            if gen != self._gen:
                continue
            n += 1
            if kind == "step":
                for j in range(len(self.statuses)):
                    self.statuses[j] = DONE if j < data else RUNNING if j == data else PENDING
                wz.write_progress(data, 0.0)
            elif kind == "frac":
                wz.write_progress(*data)
            elif kind == "log":
                self.log.append(data)
            elif kind == "done":
                self.result = data
                self.statuses = [DONE] * len(self.statuses)
                wz.finish_write(True)
            elif kind == "fail":
                i, self.error_key, self.error_detail = data
                if 0 <= i < len(self.statuses):
                    self.statuses[i] = FAILED
                self.log.append("FAILED: %s %s" % (self.error_key, self.error_detail))
                wz.finish_write(False, self.error_key)
