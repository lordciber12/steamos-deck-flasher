# Changelog

## 0.1.0 (unreleased) — step 2A: GUI foundation (no real pages yet)
- `gui/` package (tkinter, imported lazily so the CLI never needs it): dark `theme`, pure `anim` (easing, colour blend, tween), vector `icons`, and `widgets` (RoundedButton, Card with hover glow, AnimatedProgressBar, StatusChip, Switch, StepSidebar, DarkModal for typed confirmation, Toast).
- `wizard.WizardController`: pure-Python steps welcome -> image -> usb -> write -> done with Next/Back gating (EULA before download, image integrity, typed device confirmation), write-progress model, simulation flag (default ON; `STEAMOS_DECK_FLASHER_SIMULATE=1` locks it ON).
- `gui/app.py`: main window (min 900x600), animated page transitions, Enter = next / Esc = back, ES/EN and simulation switches; placeholder pages except Welcome (3 device-family cards). Placeholders offer a simulation-only "preview" button so the wizard can be walked through.
- `python -m steamos_deck_flasher` with no arguments, or `steamos-deck-flasher gui`, opens the GUI; without tkinter or a display it prints a friendly message to stderr and exits 2.
- `assets/logo.svg`, `assets/logo.png` (regenerate with `tools/make_logo.py`, pure-Python PNG writer, no Pillow) and a runtime window icon from the same renderer. `tools/screenshot.py` captures `docs/screenshots/page-1-welcome.png` (simulated data).
- i18n: ES + EN GUI strings (brand names exempt from the "ES differs from EN" test).
- Not verified: real USB, real Steam Deck, real Windows, real image, human visual review, Python 3.8.

## 0.1.0 (unreleased) — step 1: engine, no GUI
- `catalog`: parse Valve's official recovery-image index, newest per family, https + host allow-list, pinned fallback marked "may be stale".
- `download`: resumable (Range), allow-list re-checked on every redirect, progress/speed/ETA, cancel.
- `integrity`: full archive decompress check (bz2/zip CRC), SHA-256 of archive and image, optional user-supplied hash, honest status chips (Valve publishes no hash).
- `devices`: Linux (`lsblk` JSON) and Windows (PowerShell JSON) parsers; system/boot disks are never offered; fixed disks only with `--allow-fixed-disk`.
- `writer`/`plan`/`runner`: block-wise raw write, fsync, read-back SHA-256 verification; simulation by default.
- `confirm`: typed device id or model+size; no default, no yes-to-all.
- `cli`: `catalog`, `download`, `verify`, `list-devices`, `write`, `version`; tested exit codes.
- `i18n`: English and Spanish with a parity test.
- Not verified yet: real USB, real Steam Deck, real Windows, real image download, real boot.
