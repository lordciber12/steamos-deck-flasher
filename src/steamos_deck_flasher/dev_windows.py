"""Parse PowerShell JSON describing physical disks (Get-Disk + partition drive letters)."""
import json
from typing import List

from .device_model import Device, large_warning

POWERSHELL_LIST = (
    "Get-Disk | ForEach-Object { $d = $_; [pscustomobject]@{ Number=$d.Number; "
    "FriendlyName=$d.FriendlyName; Model=$d.Model; Size=$d.Size; BusType=[string]$d.BusType; "
    "IsBoot=$d.IsBoot; IsSystem=$d.IsSystem; IsReadOnly=$d.IsReadOnly; "
    "DriveLetters=@(Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue | "
    "Where-Object DriveLetter | ForEach-Object { [string]$_.DriveLetter }) } } "
    "| ConvertTo-Json -Compress"
)
POWERSHELL_ARGV = ["powershell", "-NoProfile", "-NonInteractive", "-Command", POWERSHELL_LIST]

# Get-Disk BusType: enum name or number (7=USB 12=SD 13=MMC 17=NVMe 11=SATA 8=RAID)
_BUS_NUM = {"1": "SCSI", "3": "ATA", "7": "USB", "8": "RAID", "11": "SATA",
            "12": "SD", "13": "MMC", "17": "NVMe"}
_REMOVABLE_BUS = {"USB", "SD", "MMC"}


def _flag(v) -> bool:
    return v in (True, 1, "1", "true", "True")


def _int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def parse_disks(text: str) -> List[Device]:
    text = (text or "").strip().lstrip("\ufeff")
    if not text:
        return []
    data = json.loads(text)
    if isinstance(data, dict):   # ConvertTo-Json emits a bare object for a single disk
        data = [data]
    out = []
    for d in data:
        if not isinstance(d, dict) or d.get("Number") is None:
            continue
        num = _int(d.get("Number"))
        bus = str(d.get("BusType") or "").strip()
        bus = _BUS_NUM.get(bus, bus).upper() if bus else ""
        letters = d.get("DriveLetters") or []
        if isinstance(letters, str):
            letters = [letters]
        letters = [str(x).upper() for x in letters if x]
        sysdisk = _flag(d.get("IsBoot")) or _flag(d.get("IsSystem")) or "C" in letters
        reason = ("IsBoot/IsSystem" if (_flag(d.get("IsBoot")) or _flag(d.get("IsSystem")))
                  else "C:\\") if sysdisk else ""
        removable = bus in _REMOVABLE_BUS
        warns = list(large_warning(_int(d.get("Size")), removable))
        model = (d.get("Model") or d.get("FriendlyName") or "").strip()
        out.append(Device(
            id="PhysicalDrive%d" % num, path="\\\\.\\PhysicalDrive%d" % num, platform="windows",
            size=_int(d.get("Size")), model=model, transport=bus.lower(), removable=removable,
            dev_type="disk", read_only=_flag(d.get("IsReadOnly")), system=sysdisk,
            system_reason=reason, mounted=tuple((l + ":\\", l + ":\\") for l in letters),
            warnings=tuple(warns)))
    return out
