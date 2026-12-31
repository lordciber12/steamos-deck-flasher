"""Wizard logic with no GUI dependency: steps, state, Next/Back gating and the write-progress model."""
import os
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from . import runner
from .confirm import confirmation_matches
from .device_model import Device, eligible

STEPS = ("welcome", "image", "usb", "write", "done")
FAMILIES = ("deck", "machine", "frame")
DEFAULT_KINDS = ("privilege", "command", "write", "command", "verify")
SIM_DEVICE = Device("/dev/sim0", "/dev/sim0", "linux", 64 * 10 ** 9, model="Simulated USB", vendor="Demo",
                    transport="usb", removable=True)


@dataclass
class WizardState:
    step: str = "welcome"
    family: str = ""
    eula_accepted: bool = False
    image_source: str = "download"        # download / local
    image_path: str = ""
    image_size: int = 0                   # decompressed size when known (from the integrity check)
    download_state: str = "idle"          # idle / running / done / failed
    download_fraction: float = 0.0
    integrity: str = "unknown"            # unknown / checking / ok / bad
    chips: tuple = ()
    devices: tuple = ()
    device: Optional[Device] = None
    typed: str = ""
    simulate: bool = True
    write_state: str = "idle"             # idle / running / done / failed
    write_kinds: Tuple[str, ...] = DEFAULT_KINDS
    write_index: int = 0
    write_fraction: float = 0.0
    error: str = ""


def write_weights(kinds) -> List[float]:
    """Share of the overall bar per plan step: write 75%, verify 20%, everything else splits 5%."""
    base = {"write": .75, "verify": .20}
    others = [k for k in kinds if k not in base]
    w = [base.get(k, .05 / len(others) if others else 0) for k in kinds]
    total = sum(w)
    return [x / total for x in w] if total else [1.0 / len(kinds)] * len(kinds)


class WizardController:
    def __init__(self, env=None):
        self.env = os.environ if env is None else env
        self.simulation_locked = runner.resolve_simulation(False, self.env)   # env var forces ON
        self.state = WizardState(simulate=True)
        self.listeners = []  # type: List[Callable[[], None]]

    # -- plumbing -----------------------------------------------------
    def subscribe(self, cb):
        self.listeners.append(cb)

    def _changed(self):
        for cb in list(self.listeners):
            cb()

    def set_simulate(self, value: bool) -> bool:
        """Returns the resulting value. Turning simulation off is refused when the env var locks it on."""
        self.state.simulate = True if self.simulation_locked else bool(value)
        self._changed()
        return self.state.simulate

    def reset(self):
        self.state = WizardState(simulate=self.state.simulate)
        self._changed()

    # -- welcome ------------------------------------------------------
    def select_family(self, family: str):
        if family not in FAMILIES:
            raise ValueError("unknown family: %r" % family)
        s = self.state
        if family != s.family:
            s.family = family
            self._clear_image()
        self._changed()

    def _clear_image(self):
        s = self.state
        s.image_path, s.image_size, s.download_state, s.download_fraction = "", 0, "idle", 0.0
        s.integrity, s.chips = "unknown", ()
        self._clear_device_confirmation()

    def _clear_device_confirmation(self):
        self.state.typed = ""

    # -- image --------------------------------------------------------
    def accept_eula(self, accepted: bool):
        self.state.eula_accepted = bool(accepted)
        self._changed()

    def can_download(self) -> bool:
        s = self.state
        return bool(s.family and s.eula_accepted and s.download_state != "running")

    def set_image_source(self, source: str):
        if source not in ("download", "local"):
            raise ValueError(source)
        if source != self.state.image_source:
            self.state.image_source = source
            self._clear_image()
        self._changed()

    def begin_download(self) -> bool:
        if not self.can_download():
            return False
        s = self.state
        s.image_source, s.download_state, s.download_fraction, s.error = "download", "running", 0.0, ""
        s.image_path, s.integrity, s.chips = "", "unknown", ()
        self._changed()
        return True

    def download_progress(self, done: int, total: int):
        self.state.download_fraction = min(1.0, done / total) if total else 0.0
        self._changed()

    def download_finished(self, path: str):
        s = self.state
        s.download_state, s.download_fraction, s.image_path = "done", 1.0, path
        s.integrity, s.chips = "unknown", ()
        self._clear_device_confirmation()
        self._changed()

    def download_failed(self, message: str):
        self.state.download_state, self.state.error = "failed", message
        self._changed()

    def download_cancelled(self):
        s = self.state
        s.download_state, s.download_fraction, s.error = "idle", 0.0, ""
        self._changed()

    def set_local_image(self, path: str):
        s = self.state
        s.image_source, s.image_path, s.download_state = "local", path, "idle"
        s.integrity, s.chips, s.image_size = "unknown", (), 0
        self._clear_device_confirmation()
        self._changed()

    def integrity_checking(self):
        self.state.integrity = "checking"
        self._changed()

    def apply_integrity(self, result, chips):
        """result: integrity.ArchiveResult; chips: integrity.chips(...). Any 'bad' chip blocks Next."""
        s = self.state
        bad = (not result.intact) or any(c.level == "bad" for c in chips)
        s.integrity, s.chips = ("bad" if bad else "ok"), tuple(chips)
        s.image_size = 0 if bad else int(result.image_size or 0)
        self._clear_device_confirmation()
        self._changed()

    # -- usb ----------------------------------------------------------
    def set_devices(self, devices):
        """Keep only devices that are safe to offer (engine rules: never the system disk)."""
        s = self.state
        s.devices = tuple(eligible(devices, s.image_size))
        if s.device and s.device.id not in {d.id for d in s.devices}:
            s.device, s.typed = None, ""
        self._changed()

    def select_device(self, device_id: str) -> bool:
        s = self.state
        match = [d for d in s.devices if d.id == device_id]
        if not match:
            return False
        if s.device is None or s.device.id != device_id:
            s.typed = ""
        s.device = match[0]
        self._changed()
        return True

    def set_typed(self, text: str):
        self.state.typed = text
        self._changed()

    @property
    def device_confirmed(self) -> bool:
        s = self.state
        return bool(s.device and confirmation_matches(s.typed, s.device, s.devices))

    # -- write --------------------------------------------------------
    def begin_write(self, kinds=DEFAULT_KINDS) -> bool:
        s = self.state
        if s.step != "write" or not self.device_confirmed or s.integrity != "ok" or s.write_state == "running":
            return False
        s.write_state, s.write_kinds, s.write_index, s.write_fraction, s.error = "running", tuple(kinds), 0, 0.0, ""
        self._changed()
        return True

    def write_progress(self, index: int, fraction: float):
        s = self.state
        s.write_index = max(0, min(index, len(s.write_kinds) - 1))
        s.write_fraction = max(0.0, min(1.0, fraction))
        self._changed()

    @property
    def write_overall(self) -> float:
        s = self.state
        if s.write_state == "done":
            return 1.0
        w = write_weights(s.write_kinds)
        return min(1.0, sum(w[:s.write_index]) + w[s.write_index] * s.write_fraction)

    def finish_write(self, ok: bool, error: str = ""):
        s = self.state
        s.write_state, s.error = ("done" if ok else "failed"), ("" if ok else error)
        self._changed()

    # -- navigation ---------------------------------------------------
    def blocked_reason(self) -> Optional[str]:
        """i18n key explaining why Next is disabled, or None when it may proceed."""
        s = self.state
        if s.step == "welcome":
            return None if s.family else "gate_pick_family"
        if s.step == "image":
            if s.download_state == "running":
                return "gate_downloading"
            if s.image_source == "download" and not s.eula_accepted and not s.image_path:
                return "gate_eula"
            if not s.image_path:
                return "gate_need_image"
            return {"ok": None, "bad": "gate_integrity_bad", "checking": "gate_checking"}.get(s.integrity, "gate_check_integrity")
        if s.step == "usb":
            if s.integrity != "ok":
                return "gate_integrity_bad"
            if s.device is None:
                return "gate_pick_device"
            return None if self.device_confirmed else "gate_confirm_device"
        if s.step == "write":
            return {"done": None, "running": "gate_writing", "failed": "gate_write_failed"}.get(s.write_state, "gate_write_not_done")
        return "gate_last"

    def can_next(self) -> bool:
        return self.blocked_reason() is None and self.state.step != STEPS[-1]

    def next(self) -> bool:
        if not self.can_next():
            return False
        self.state.step = STEPS[STEPS.index(self.state.step) + 1]
        self._changed()
        return True

    def can_back(self) -> bool:
        s = self.state
        return s.step not in ("welcome", "done") and s.write_state != "running"

    def back(self) -> bool:
        if not self.can_back():
            return False
        self.state.step = STEPS[STEPS.index(self.state.step) - 1]
        self._changed()
        return True

    # -- result page --------------------------------------------------
    def boot_instruction_keys(self) -> Tuple[str, ...]:
        """i18n keys for the final page: how to boot the USB, then what the recovery menu options do."""
        first = "boot_steps" if self.state.family in ("deck", "") else "boot_steps_generic"
        return (first, "choose_option")

    # -- preview helper for placeholder pages (simulation only) --------
    def preview_complete_step(self) -> bool:
        """Fill the current step with simulated data so the foundation UI can be walked through."""
        s = self.state
        if not s.simulate:
            return False
        from .integrity import ArchiveResult, chips
        if s.step == "welcome" and not s.family:
            self.select_family("deck")
        elif s.step == "image":
            self.accept_eula(True)
            self.set_local_image("simulated-image.img.bz2")
            res = ArchiveResult(True, "0" * 64, "1" * 64, 3 * 10 ** 9)
            self.apply_integrity(res, chips(res))
        elif s.step == "usb":
            self.set_devices([SIM_DEVICE])
            self.select_device(SIM_DEVICE.id)
            self.set_typed(SIM_DEVICE.id)
        elif s.step == "write":
            s.write_state = "done"
            self._changed()
        return True
