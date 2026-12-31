# Changelog

## 0.1.0 (unreleased) — step 3: docs and release prep
- `README.md` (English) and `README.es.md` (Spanish), cross-linked: logo, badges, features, how it works, real screenshots and mockups (each labelled), install, CLI examples for every subcommand with exit codes, safety model, honest integrity section (Valve publishes no hash), "Verified vs NOT verified", prior art, how to boot, roadmap, contributing, "Support the project" (plain TODO placeholders, no invented URLs) and the CI note.
- New docs: `docs/HOW_IT_WORKS.md`, `docs/PACKAGING.md` (wheel, release zip, optional PyInstaller recipe: documentation only, never run), `SECURITY.md` (private contact is a TODO for the owner), `CONTRIBUTING.md`.
- `tools/make_mockups.py` writes hand-authored SVG mockups of the five pages to `docs/mockups/` (marked "not a screenshot" inside each file; colours and strings come from `theme.py` / `i18n.py`).
- `tools/build_release.py` builds `dist/steamos-deck-flasher-<version>.zip` (allow-list, sorted, fixed timestamps) and `dist/SHA256SUMS`; `--wheel` also builds the wheel. `dist/` is gitignored. Nothing is signed or uploaded.
- `ci/FUNDING.yml.example` (template; the owner copies it to `.github/FUNDING.yml`). The CI workflow template `ci/github-workflows/tests.yml` still has to be copied to `.github/workflows/` by the owner; no CI has run.
- Tests: `tests/test_docs.py` (every local file or link the READMEs and docs reference exists, the two READMEs are cross-linked and mention every CLI subcommand, mockups are well-formed SVG and generation is reproducible) and `tests/test_release.py` (zip contents and exclusions, reproducible bytes, SHA256SUMS).
- `pip install .` and `python -m pip wheel . --no-deps` were run successfully on Python 3.13 (setuptools prints a deprecation warning about the `license = {text = ...}` table; it still builds). Not verified: Python 3.8, Windows, real USB, real Steam Deck, real Valve image download, human visual review of screenshots and mockups, CI.

## 0.1.0 (unreleased) — step 2B-2b: Done page
- `gui/pages/done.py` + non-tk `done_ctl.DoneController`: final screen with boot instructions. Steam Deck: power off, plug in the USB, hold Volume Down + press Power (release at the chime), choose the USB; then the recovery-menu options: Re-image (WIPES EVERYTHING), Repair (tries to keep games and data), Recovery tools. Steam Machine / Steam Frame get a generic variant that points to Valve's recovery page (https://help.steampowered.com/en/faqs/view/1B71-EDF2-EB6D-2BB3) instead of Deck key combinations; Steam Frame also gets a note that Valve documents a QDL method, which this tool does not perform (mention only).
- After a simulated run the page says so in the title and a banner (nothing written, no device touched, the USB will NOT boot) and titles the instructions "how you would boot it after a real write". The banner claims "written and verified by read-back" only when the write page's controller reports a real run; if that is unknown it assumes simulation. "Start over" resets the wizard (simulation choice kept); "Close" quits.
- i18n ES + EN (`done_*` keys; Valve's menu labels Re-image / Repair stay in English); `i18n.RECOVERY_HELP_URL`. `app.py` registers the page.
- Tests: `tests/test_done_ctl.py` (controller, i18n parity of the new keys) and `tests/test_gui_done.py` (Tk, skipped without a display): walks all five pages through the real page widgets in simulation with a fake downloader/image and a fake device lister, checks no command/device call happens, the simulation banner, Steam Frame variant, ES switch, start over, and that the page fits at the 900x600 minimum window size.
- `tools/screenshot.py` now also captures `page-4-write.png` and `page-5-done.png` (simulated run; both captured under xvfb, text checked with OCR, no human visual review).
- Not verified: wording of the Steam Machine / Steam Frame variants against Valve's page (it is rendered with JavaScript and could not be read from the build environment, so those variants are deliberately generic), real USB, real Steam Deck, Windows, Python 3.8.

## 0.1.0 (unreleased) — step 2B-2a: Write page
- `gui/pages/write.py` + non-tk `write_ctl.WriteController`: runs the plan through `runner.run_plan` in a worker thread (animated progress bar, step checklist from the plan steps, log pane, cancel). Simulation by default and forced by `STEAMOS_DECK_FLASHER_SIMULATE=1`; in simulation no command is run and no device is opened. A real write needs the simulation switch OFF and the typed device confirmation from the USB page. Missing root/admin shows the existing `need_root_linux` / `need_admin_windows` message; the app never elevates itself. Errors are mapped to i18n keys (ES + EN); the demo device is refused for real writes.
- Tests: `tests/test_write_ctl.py` (progress, cancel, error mapping, no subprocess/device use in simulation) and `tests/test_gui_write.py` (Tk, skipped without a display). Not verified: real USB, real image, Windows, human visual review. Done page is still a placeholder; no screenshot yet.

## 0.1.0 (unreleased) — step 2B-1: Image and USB pages
- `gui/pages/image.py`: Steam EULA checkbox (unchecked by default, link to Valve's page) gates the Download button; download runs in a worker thread with a queue (animated progress bar, speed/ETA, cancel); or pick a local `.img.bz2` / `.img.zip` / `.img`. Integrity chips: archive intact (green), matches the hash you supplied (green), NOT compared with a Valve hash (amber, always shown), damaged / mismatch / invalid hash (red). Optional expected SHA-256 field (re-evaluated without re-hashing). Next stays disabled until the check passes.
- `gui/pages/usb.py`: device cards (model, id, bus, size) from `devices.py`, safe removable drives only and large enough for the image; nothing preselected; Refresh; empty-state illustration; simulation switch on the page; Next on a selected card opens the `DarkModal` that requires the exact device id (no yes / all). The confirmation is asked again every time the page is entered.
- Non-tk controllers with tests: `image_ctl.ImageController` (injectable downloader/checker/resolver) and `usb_ctl.UsbController` (injectable device lister).
- `imagefile`: raw `.img` files are accepted (no internal checksum, so the chip says "readable", not "intact"). `WizardController.download_cancelled()`. `App(deps=...)` injects page collaborators; `Page.before_next()` / `Page.next_enabled()` hooks.
- i18n ES + EN for both pages; `AnimatedProgressBar` cancels its timer on destroy; `tools/screenshot.py` takes a page name; new screenshots `page-2-image.png`, `page-3-usb.png` (simulated data).
- Known limits: more than about four device cards overflow the page at the minimum window size (no scrolling yet); device listing runs on the GUI thread; the real download has only been tested with a fake downloader; no real USB/Valve image/Windows run.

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
