"""Parse `lsblk --json -b -o NAME,PATH,SIZE,MODEL,VENDOR,TRAN,RM,HOTPLUG,TYPE,MOUNTPOINTS,PKNAME`."""
import json
import re
from typing import Dict, Iterator, List, Tuple

from .device_model import Device, large_warning

LSBLK_ARGV = ["lsblk", "--json", "-b", "-o",
              "NAME,PATH,SIZE,MODEL,VENDOR,TRAN,RM,HOTPLUG,TYPE,MOUNTPOINTS,PKNAME"]

_CRIT_EXACT = {"/", "[SWAP]"}
_CRIT_PREFIX = ("/boot", "/efi", "/esp", "/home", "/var", "/usr", "/etc", "/opt",
                "/nix", "/sysroot", "/usr")
_SD = re.compile(r"^mmcblk\d+$")


def _flag(v) -> bool:
    return v in (True, 1, "1", "true", "True")


def _int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _mounts(node: dict) -> List[str]:
    mps = node.get("mountpoints")
    if mps is None:
        mps = [node.get("mountpoint")]
    return [m for m in mps if m]


def is_critical_mount(mp: str) -> bool:
    return mp in _CRIT_EXACT or any(mp == p or mp.startswith(p + "/") for p in _CRIT_PREFIX)


def _walk(nodes, parent="") -> Iterator[Tuple[dict, str]]:
    for n in nodes:
        yield n, parent or (n.get("pkname") or "")
        yield from _walk(n.get("children") or [], n.get("name") or "")


def parse_lsblk(text: str) -> List[Device]:
    """All TYPE=disk-like top-level devices (loop/rom/etc. are kept with their type, flagged later)."""
    data = json.loads(text)
    flat = list(_walk(data.get("blockdevices") or []))
    kids = {}  # type: Dict[str, List[dict]]
    for n, parent in flat:
        if parent:
            kids.setdefault(parent, []).append(n)

    def descendants(name: str, seen=None) -> List[dict]:
        seen = seen if seen is not None else set()
        out = []
        for c in kids.get(name, []):
            if c.get("name") in seen:
                continue
            seen.add(c.get("name"))
            out.append(c)
            out += descendants(c.get("name"), seen)
        return out

    devices = []
    for n, parent in flat:
        if parent:
            continue
        name = n.get("name") or ""
        path = n.get("path") or "/dev/" + name
        sub = descendants(name)
        mounts = [(x.get("path") or "/dev/" + (x.get("name") or ""), m)
                  for x in [n] + sub for m in _mounts(x)]
        crit = [m for _, m in mounts if is_critical_mount(m)]
        tran = (n.get("tran") or "").strip().lower()
        typ = (n.get("type") or "").strip().lower()
        rm, hot = _flag(n.get("rm")), _flag(n.get("hotplug"))
        removable = rm or hot or tran == "usb" or bool(_SD.match(name))
        warns = list(large_warning(_int(n.get("size")), removable))
        if tran == "usb" and not rm:
            warns.append("warn_usb_not_flagged_removable")
        if _SD.match(name):
            warns.append("warn_sd_slot")
        devices.append(Device(
            id=path, path=path, platform="linux", size=_int(n.get("size")),
            model=(n.get("model") or "").strip(), vendor=(n.get("vendor") or "").strip(),
            transport=tran, removable=removable, dev_type=typ,
            system=bool(crit), system_reason=crit[0] if crit else "",
            mounted=tuple(x for x in mounts if x[1] != "[SWAP]"),
            warnings=tuple(warns)))
    return devices
