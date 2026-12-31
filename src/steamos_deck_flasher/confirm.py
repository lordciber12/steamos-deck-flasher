"""Typed confirmation: the user must type the exact device id, or model + size. No default."""
import re
from typing import Callable, Iterable, Optional

from .device_model import Device

_REFUSED = {"y", "yes", "ok", "all", "yes to all", "si", "sí", "*", "true", "1"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s or "").lower()


def _id_forms(d: Device):
    forms = {d.id}
    if d.platform == "windows":
        forms |= {d.path, d.id.lower(), d.path.lower()}
    return forms


def confirmation_matches(typed: str, device: Device, others: Iterable[Device] = ()) -> bool:
    """True only for the exact id (Linux: case-sensitive) or an unambiguous model+size label."""
    typed = (typed or "").strip()
    if not typed or typed.lower() in _REFUSED:
        return False
    if device.platform == "windows":
        if typed.lower() in {f.lower() for f in _id_forms(device)}:
            return True
    elif typed == device.id:
        return True
    if device.model and _norm(typed) == _norm(device.label()):
        twins = [o for o in others if o.id != device.id and _norm(o.label()) == _norm(device.label())]
        return not twins
    return False


def prompt_confirmation(device: Device, others: Iterable[Device] = (),
                        ask: Callable[[str], str] = input,
                        prompt: str = "") -> bool:
    """Ask exactly once. Empty input, EOF and anything else means NO."""
    try:
        typed = ask(prompt or "Type %s (or '%s') to confirm: " % (device.id, device.label()))
    except (EOFError, KeyboardInterrupt):
        return False
    return confirmation_matches(typed, device, others)
