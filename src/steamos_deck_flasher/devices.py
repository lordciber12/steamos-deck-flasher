"""Device discovery facade. Commands are only run when asked (never in unit tests)."""
import subprocess
import sys
from typing import Callable, List, Optional

from .device_model import (Device, MIN_USB_BYTES, eligible, exclusion_reasons,  # noqa: F401
                           human_size, is_safe_id)
from .dev_linux import LSBLK_ARGV, parse_lsblk
from .dev_windows import POWERSHELL_ARGV, parse_disks


def list_devices(run: Optional[Callable[[List[str]], str]] = None,
                 platform: Optional[str] = None) -> List[Device]:
    """All block devices seen by the OS (unfiltered). `run` is injectable for tests."""
    platform = platform or ("windows" if sys.platform.startswith("win") else "linux")

    def default_run(argv):
        return subprocess.run(argv, check=True, capture_output=True, text=True, timeout=60).stdout
    run = run or default_run
    if platform == "windows":
        return parse_disks(run(POWERSHELL_ARGV))
    return parse_lsblk(run(LSBLK_ARGV))


def find_device(devices: List[Device], device_id: str) -> Optional[Device]:
    for d in devices:
        if d.id == device_id or (d.platform == "windows" and d.id.lower() == device_id.lower()):
            return d
    return None
