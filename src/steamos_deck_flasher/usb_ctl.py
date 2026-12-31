"""USB-page logic with no GUI dependency: device listing, safe filtering, selection and typed confirmation."""
from dataclasses import dataclass
from typing import Callable, List, Optional

from . import devices as devmod
from .device_model import MIN_USB_BYTES, Device, exclusion_reasons, human_size
from .wizard import SIM_DEVICE

_REFUSED = {"y", "yes", "ok", "all", "yes to all", "si", "sí", "*", "true", "1"}


@dataclass(frozen=True)
class CardInfo:
    id: str
    title: str        # vendor + model
    size: str         # "64 GB"
    bus: str          # "USB" / "SD" / ...
    selected: bool
    simulated: bool
    warnings: tuple   # i18n keys


def id_matches(typed: str, device: Device) -> bool:
    """Exact device id only (Linux case-sensitive; Windows case-insensitive). Never 'yes' / 'all'."""
    t = (typed or "").strip()
    if not t or t.lower() in _REFUSED:
        return False
    if device.platform == "windows":
        return t.lower() in {device.id.lower(), device.path.lower()}
    return t == device.id


def bus_name(d: Device) -> str:
    t = (d.transport or "").lower()
    return {"usb": "USB", "mmc": "SD/MMC", "sd": "SD/MMC", "nvme": "NVMe", "sata": "SATA"}.get(t, t.upper() or "?")


def title(d: Device) -> str:
    """Vendor + model ('' when the OS reports neither; the page then shows a translated 'Unknown device')."""
    name = d.model
    if d.vendor and not name.lower().startswith(d.vendor.lower()):
        name = (d.vendor + " " + name).strip()
    return name


class UsbController:
    def __init__(self, wizard, lister: Callable[[], List[Device]] = devmod.list_devices):
        self.wizard, self.lister = wizard, lister
        self.raw = []                 # type: List[Device]
        self.error = ""

    # -- listing ------------------------------------------------------------
    def scan(self):
        """Ask the OS for devices (errors are shown, never raised) and apply the safety filter."""
        try:
            self.raw, self.error = list(self.lister()), ""
        except Exception as exc:
            self.raw, self.error = [], str(exc) or type(exc).__name__
        self.apply()

    def apply(self):
        """Push raw + (simulated device when simulation is ON) through the wizard's safety filter."""
        s = self.wizard.state
        devs = list(self.raw) + ([SIM_DEVICE] if s.simulate else [])
        want = [d.id for d in devmod.eligible(devs, s.image_size)]
        if want != [d.id for d in s.devices]:         # only notify when something changed
            self.wizard.set_devices(devs)

    def excluded(self) -> list:
        s = self.wizard.state
        return [(d, exclusion_reasons(d, s.image_size)) for d in self.raw if exclusion_reasons(d, s.image_size)]

    @property
    def required_bytes(self) -> int:
        return max(self.wizard.state.image_size, MIN_USB_BYTES)

    # -- selection ----------------------------------------------------------
    def cards(self) -> List[CardInfo]:
        s = self.wizard.state
        sel = s.device.id if s.device else None
        return [CardInfo(d.id, title(d), human_size(d.size), bus_name(d), d.id == sel, d.id == SIM_DEVICE.id, d.warnings)
                for d in s.devices]

    def select(self, device_id: str) -> bool:
        return self.wizard.select_device(device_id)

    def selected(self) -> Optional[Device]:
        return self.wizard.state.device

    # -- confirmation -------------------------------------------------------
    def reset_confirmation(self):
        if self.wizard.state.typed:
            self.wizard.set_typed("")

    def can_continue(self) -> bool:
        """Next is clickable once a device is chosen (it then opens the typed confirmation)."""
        s = self.wizard.state
        return s.integrity == "ok" and s.device is not None

    def validator(self) -> Callable[[str], bool]:
        d = self.selected()
        return lambda typed: d is not None and id_matches(typed, d)

    def confirm(self, typed: str) -> bool:
        """Record the confirmation in the wizard only if the exact id was typed."""
        d = self.selected()
        if d is None or not id_matches(typed, d):
            return False
        self.wizard.set_typed(d.id)
        return self.wizard.device_confirmed
