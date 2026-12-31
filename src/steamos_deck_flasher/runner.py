"""Run a Plan. SIMULATION is the default: it only records steps and touches nothing."""
import os
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from . import imagefile, writer
from .device_model import Device, exclusion_reasons
from .plan import Plan, Step

ENV_SIMULATE = "STEAMOS_DECK_FLASHER_SIMULATE"


class RunnerError(Exception):
    pass


class NeedsPrivilege(RunnerError):
    """Raised with an i18n key as the message; we never elevate by ourselves."""


class SafetyError(RunnerError):
    pass


@dataclass
class RunResult:
    simulated: bool
    ok: bool = False
    log: List[str] = field(default_factory=list)
    bytes_written: int = 0
    sha256: str = ""
    verified: bool = False


def resolve_simulation(simulate: Optional[bool] = None, env=None) -> bool:
    """True unless the caller explicitly passes False AND the env var does not force it."""
    env = os.environ if env is None else env
    if str(env.get(ENV_SIMULATE, "")).strip().lower() in ("1", "true", "yes", "on"):
        return True
    return True if simulate is None else bool(simulate)


def is_privileged(platform: Optional[str] = None) -> bool:
    platform = platform or ("windows" if sys.platform.startswith("win") else "linux")
    if platform == "windows":
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
        except Exception:
            return False
    return hasattr(os, "geteuid") and os.geteuid() == 0


def privilege_message_key(platform: str) -> str:
    return "need_admin_windows" if platform == "windows" else "need_root_linux"


def run_plan(plan: Plan, *, simulate: Optional[bool] = None, env=None,
             run_cmd: Callable = subprocess.run,
             open_device: Callable = open,
             privileged: Optional[Callable[[], bool]] = None,
             revalidate: Optional[Callable[[Device], Optional[Device]]] = None,
             expected_image_sha256: str = "",
             progress: Optional[Callable[[str, int], None]] = None,
             cancel: Optional[Callable[[], bool]] = None) -> RunResult:
    sim = resolve_simulation(simulate, env)
    res = RunResult(simulated=sim)
    if sim:
        for s in plan.steps:
            res.log.append("SIMULATED %s %s" % (s.key, " ".join(s.argv) if s.argv else ""))
        res.ok = True
        return res
    if not (privileged or (lambda: is_privileged(plan.device.platform)))():
        raise NeedsPrivilege(privilege_message_key(plan.device.platform))
    if revalidate is None:
        raise SafetyError("a fresh device re-check is required for real writes")
    fresh = revalidate(plan.device)
    if fresh is None or fresh.id != plan.device.id or fresh.size != plan.device.size \
            or exclusion_reasons(fresh, plan.image_size or 0, not plan.device.removable):
        raise SafetyError("the device changed or is no longer safe to write; start again")
    for step in plan.steps:
        _exec(step, plan, res, run_cmd, open_device, expected_image_sha256, progress, cancel)
        res.log.append("DONE %s" % step.key)
    res.ok = res.verified
    return res


def _exec(step: Step, plan: Plan, res: RunResult, run_cmd, open_device, expected_sha,
          progress, cancel) -> None:
    def prog(phase):
        return (lambda n: progress(phase, n)) if progress else None
    if step.kind == "command":
        run_cmd(list(step.argv), check=True, capture_output=True, timeout=300)
    elif step.kind == "write":
        with imagefile.open_image(plan.image_path) as src, open_device(plan.device.path, "r+b", buffering=0) as dev:
            r = writer.write_stream(src, dev, limit=plan.device.size, progress=prog("write"), cancel=cancel)
        res.bytes_written, res.sha256 = r.bytes_written, r.sha256
        if plan.image_size and r.bytes_written != plan.image_size:
            raise RunnerError("image size differs from the checked image; aborting")
        if expected_sha and r.sha256 != expected_sha:
            raise RunnerError("image content differs from the checked image; aborting")
    elif step.kind == "verify":
        with open_device(plan.device.path, "rb", buffering=0) as dev:
            v = writer.verify_readback(dev, res.bytes_written, res.sha256,
                                       progress=prog("verify"), cancel=cancel)
        res.verified = v.ok
        if not v.ok:
            raise RunnerError("read-back verification FAILED: the device does not match the image")
