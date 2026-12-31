"""Device model and the single place that decides whether a disk may be offered."""
import re
from dataclasses import dataclass, field
from typing import List, Tuple

MIN_USB_BYTES = 8 * 10 ** 9      # Valve: USB must be >= 8 GB
LARGE_DISK_WARN = 512 * 10 ** 9


def human_size(n: int) -> str:
    v = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if v < 1000 or unit == "TB":
            return ("%.0f %s" if v >= 10 or unit == "B" else "%.1f %s") % (v, unit)
        v /= 1000.0
    raise AssertionError  # pragma: no cover


@dataclass(frozen=True)
class Device:
    id: str                      # "/dev/sdb" or "PhysicalDrive2"
    path: str                    # path opened for writing
    platform: str                # "linux" / "windows"
    size: int
    model: str = ""
    vendor: str = ""
    transport: str = ""          # usb / sata / nvme / mmc / ...
    removable: bool = False      # flagged removable/hotplug/USB/SD-class
    dev_type: str = "disk"
    read_only: bool = False
    system: bool = False         # holds the running OS (/, /boot, /home, C:\ ...)
    system_reason: str = ""
    mounted: Tuple[Tuple[str, str], ...] = ()   # (partition path or letter, mountpoint)
    warnings: Tuple[str, ...] = field(default=())

    def label(self) -> str:
        name = self.model
        if self.vendor and not name.lower().startswith(self.vendor.lower()):
            name = (self.vendor + " " + name).strip()
        return ("%s %s" % (name or "Unknown device", human_size(self.size))).strip()


def exclusion_reasons(d: Device, min_size: int = MIN_USB_BYTES,
                      allow_fixed_disk: bool = False) -> List[str]:
    """i18n keys explaining why a device must NOT be offered; empty list = eligible."""
    why = []
    if d.system:
        why.append("excl_system_disk")
    if d.dev_type != "disk":
        why.append("excl_not_a_disk")
    if d.read_only:
        why.append("excl_read_only")
    if not d.removable and not allow_fixed_disk:
        why.append("excl_fixed_disk")
    if d.size < max(min_size, MIN_USB_BYTES):
        why.append("excl_too_small")
    return why


def eligible(devices, min_size: int = MIN_USB_BYTES, allow_fixed_disk: bool = False):
    """Safe devices only. A system disk is excluded even with allow_fixed_disk."""
    return [d for d in devices if not exclusion_reasons(d, min_size, allow_fixed_disk)]


def large_warning(size: int, removable_flag: bool) -> Tuple[str, ...]:
    return ("warn_large_disk",) if size > LARGE_DISK_WARN else ()


_ID_OK = re.compile(r"^(/dev/(sd[a-z]+|vd[a-z]+|nvme\d+n\d+|mmcblk\d+)|PhysicalDrive\d+)$")


def is_safe_id(device_id: str) -> bool:
    """Only ids of this exact shape may ever be placed in a command line."""
    return bool(_ID_OK.match(device_id or ""))
