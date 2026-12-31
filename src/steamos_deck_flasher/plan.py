"""Build the ordered, inspectable list of steps. Commands are argv lists (never shell strings)."""
import re
from dataclasses import dataclass
from typing import Optional, Tuple

from .device_model import Device, exclusion_reasons, is_safe_id

_PART_PATH = re.compile(r"^/dev/[A-Za-z0-9_.\-/]+$")


class PlanError(Exception):
    pass


@dataclass(frozen=True)
class Step:
    key: str                              # i18n key "step_<key>"
    kind: str                             # privilege / command / write / verify
    argv: Optional[Tuple[str, ...]] = None
    params: Tuple[Tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Plan:
    device: Device
    image_path: str
    image_size: Optional[int]
    steps: Tuple[Step, ...]

    def commands(self):
        return [s.argv for s in self.steps if s.argv]


def build_plan(device: Device, image_path: str, image_size: Optional[int] = None,
               min_size: int = 0, allow_fixed_disk: bool = False) -> Plan:
    why = exclusion_reasons(device, max(min_size, image_size or 0), allow_fixed_disk)
    if why:
        raise PlanError("device not allowed: " + ", ".join(why))
    if not is_safe_id(device.id):
        raise PlanError("unsafe device id")
    dev = (("device", device.id),)
    steps = [Step("privilege", "privilege", params=dev)]
    if device.platform == "windows":
        num = device.id[len("PhysicalDrive"):]
        ps = ("Get-Disk -Number %s | Where-Object PartitionStyle -ne 'RAW' | "
              "Clear-Disk -RemoveData -RemoveOEM -Confirm:$false" % int(num))
        steps.append(Step("clear_disk", "command",
                          ("powershell", "-NoProfile", "-NonInteractive", "-Command", ps), dev))
    else:
        for part, mp in device.mounted:
            if not _PART_PATH.match(part) or ".." in part:
                raise PlanError("unsafe partition path")
            steps.append(Step("unmount", "command", ("umount", part), (("partition", part), ("mountpoint", mp))))
    steps.append(Step("write", "write", params=dev))
    if device.platform == "linux":
        steps.append(Step("sync", "command", ("sync",)))
    steps.append(Step("verify", "verify", params=dev))
    return Plan(device, image_path, image_size, tuple(steps))
