# How it works

A technical walkthrough of SteamOS Deck Flasher 0.1.0. It describes the code as it is; everything here has only been exercised in simulation (see [Verified vs NOT verified](../README.md#verified-vs-not-verified)).

## Layers

The engine has no GUI dependency; the GUI is a thin layer over non-tk controllers that are unit-tested without a display. Everything is standard library only.

| Layer | Modules in `src/steamos_deck_flasher/` | Job |
|---|---|---|
| Policy | `urlpolicy` | HTTPS-only, one allowed host (Valve's image host), no credentials in URLs, port 443 only. |
| Catalog | `catalog` | Parses Valve's recovery directory index, newest image per family (`deck`, `machine`, `frame`). If the index can't be read it uses one pinned fallback entry flagged "may be stale". |
| Download | `download` | Resumable (`.part` file + HTTP Range), progress/speed/ETA, cancel, policy re-checked on every redirect. |
| Integrity | `integrity`, `imagefile` | Opens `.img.bz2` / `.img.zip` / raw `.img`, fully decompresses, SHA-256 of the archive and of the image, optional user-supplied hash, status chips. |
| Devices | `dev_linux`, `dev_windows`, `devices`, `device_model` | Parses `lsblk --json` (Linux) and PowerShell `Get-Disk` JSON (Windows) into `Device` records; `exclusion_reasons` is the single place that decides whether a disk may be offered. |
| Confirmation | `confirm`, `usb_ctl` | Typed-confirmation matching. |
| Plan and run | `plan`, `runner`, `writer` | Builds an ordered list of steps (argument lists), runs them, writes the image, reads it back. |
| Wizard logic | `wizard`, `image_ctl`, `usb_ctl`, `write_ctl`, `done_ctl` | Step state, Next/Back gating, worker threads and queues; no tkinter. |
| GUI | `gui/` | tkinter widgets, theme, pages (`welcome`, `image`, `usb`, `write`, `done`). Imported lazily so the CLI never needs tkinter. |
| Strings | `i18n` | English and Spanish; a test enforces that both have the same keys and placeholders. |
| CLI | `cli` | `argparse` front end with documented exit codes; every network, device and terminal dependency is injectable for tests. |

## The flow

### 1. Catalog and download

`catalog.load_catalog` fetches `https://steamdeck-images.steamos.cloud/recovery/`, recognises file names such as `steamdeck-repair-<date>.<build>-<version>.img.bz2`, and picks the newest per family, preferring the requested format. Unknown links are ignored. The download is only allowed after the EULA is accepted (GUI checkbox, or `--accept-valve-eula`), goes to `<dest>/<name>.part` and is renamed on completion. A transfer that ends short of `Content-Length` is an error and can be resumed by running it again. The GUI downloads into `~/Downloads`.

### 2. Integrity

`integrity.check_archive` streams the whole archive through its decoder (bz2 and zip verify their own CRCs while decoding), then hashes it. It reports the SHA-256 of the archive, the SHA-256 and size of the decompressed image, and, for zip, runs `testzip`. Valve publishes no hash, so the status chips always include "NOT compared against a Valve-published hash". If you supply a SHA-256 it is compared in constant time with both the archive hash and the image hash. See [Integrity](../README.md#integrity-what-is-and-is-not-checked).

### 3. Devices

`dev_linux.parse_lsblk` and `dev_windows.parse_disks` produce `Device` values. `device_model.exclusion_reasons` then refuses a device when any of these hold:

- it holds the running system (Linux: it or a descendant is mounted at a critical location or is swap; Windows: boot/system flag or `C:`),
- it is not a plain disk, or is read-only,
- it is not removable (unless `--allow-fixed-disk`; the system disk stays refused regardless),
- it is smaller than 8 GB or than the image.

There is no model-specific detection of a Steam Deck's internal drive: it is excluded because it is fixed and holds the running system. Large drives (over 512 GB), USB drives not flagged removable, and SD-slot devices (`mmcblk*`) get warnings rather than refusals.

### 4. Confirmation

The GUI modal wants the exact device id. The CLI (`confirm.py`) accepts the exact id or the model + size label when no other connected device has the same label. Common "yes" words and empty input are refused.

### 5. Plan

`plan.build_plan` re-checks the device, requires a strictly shaped id (`/dev/sdX`, `/dev/vdX`, `/dev/nvmeXnY`, `/dev/mmcblkN`, `PhysicalDriveN`) and emits steps:

- Linux: privilege check, one `umount <partition>` per mounted partition, write, `sync`, verify.
- Windows: privilege check, a PowerShell `Clear-Disk -RemoveData -RemoveOEM` for that disk number, write, verify.

Commands are tuples of arguments, run without a shell.

### 6. Run

`runner.run_plan`:

- **Simulation** (the default, and forced when `STEAMOS_DECK_FLASHER_SIMULATE` is truthy): appends one `SIMULATED ...` line per step and returns. No command is run, no device is opened.
- **Real run**: requires root/Administrator (otherwise raises with a message telling you to restart it yourself with those rights; it never elevates), requires a fresh device re-listing that still matches id and size and is still eligible, then executes the steps. The write step decompresses the image on the fly and writes it from offset 0 in 4 MiB blocks, padding the final block to a 512-byte sector, then `fsync`s. It aborts if the written byte count or SHA-256 differs from the image that was checked. The verify step reads the same number of bytes back from the device and compares the SHA-256; a mismatch is a failure.

Cancelling stops between blocks and may leave the drive partly written.

### 7. GUI

`gui/app.py` owns the window, the language and simulation switches, and animated page transitions. Each page reads and writes `WizardController` state and uses its own controller for the work. Next is gated by the wizard (`gate_*` messages explain why it is disabled): family chosen, EULA accepted before download, image checked and intact, device chosen and typed confirmation matching, write finished. The simulation switch is on by default and locked on by the environment variable.

## Network traffic

Only two kinds of request exist: reading Valve's recovery index and downloading an image from the same host. There is no telemetry, update check or account.

## Tests

`python -m unittest discover` runs the unit tests (engine, controllers, i18n parity, README/doc references, release builder). The Tk smoke tests in `tests/test_gui_*.py` skip themselves without a display and run under `xvfb-run`. Nothing in the suite touches a real block device or the real network.
