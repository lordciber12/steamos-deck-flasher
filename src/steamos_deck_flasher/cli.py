"""Command line interface."""
import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from . import __version__, catalog, confirm, devices, download, i18n, integrity, plan, runner
from .device_model import MIN_USB_BYTES, exclusion_reasons, human_size
from .urlpolicy import OFFICIAL, UrlNotAllowed

OK, ERROR, USAGE, EULA_REQUIRED, INTEGRITY_FAILED, SAFETY_REFUSED, NOT_CONFIRMED, NEEDS_ADMIN = \
    0, 1, 2, 3, 4, 5, 6, 7
CANCELLED = 130


@dataclass
class Deps:
    """Everything touching the network, devices or the terminal; tests replace these."""
    load_catalog: Callable = catalog.load_catalog
    download: Callable = download.download
    list_devices: Callable = devices.list_devices
    ask: Callable[[str], str] = input
    env: dict = field(default_factory=lambda: dict(os.environ))
    privileged: Optional[Callable[[], bool]] = None
    run_cmd: Callable = subprocess.run
    open_device: Callable = open
    launch_gui: Optional[Callable] = None     # lang=..., env=... -> exit code; default: gui.launch.run


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="steamos-deck-flasher",
                                description="Make a SteamOS recovery USB from Valve's official image (simulation by default).")
    p.add_argument("--lang", choices=i18n.LANGS, help="message language (default: from environment)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("version", help="print the version")
    sub.add_parser("gui", help="open the graphical wizard (also the default with no arguments)")
    c = sub.add_parser("catalog", help="list official images")
    c.add_argument("--offline", action="store_true", help="skip the network; use the pinned fallback")
    c.add_argument("--all", action="store_true", help="show every image, not only the newest per device family")
    c.add_argument("--format", choices=("bz2", "zip"), default="bz2")
    c.add_argument("--json", action="store_true")
    d = sub.add_parser("download", help="download the official image (needs --accept-valve-eula)")
    d.add_argument("--accept-valve-eula", action="store_true", help="I have read and accept the Steam EULA")
    d.add_argument("--family", choices=catalog.FAMILIES, default="deck")
    d.add_argument("--format", choices=("bz2", "zip"), default="bz2")
    d.add_argument("--dest", default=".", help="destination directory")
    d.add_argument("--url", help="explicit image URL (must still be on the official host)")
    d.add_argument("--offline", action="store_true")
    v = sub.add_parser("verify", help="check an image archive")
    v.add_argument("path")
    v.add_argument("--sha256", help="expected SHA-256 you obtained elsewhere (archive or decompressed image)")
    ld = sub.add_parser("list-devices", help="list target devices that are safe to offer")
    ld.add_argument("--allow-fixed-disk", action="store_true", help="also list non-removable disks (never the system disk)")
    ld.add_argument("--all", action="store_true", help="show every disk with the reason it is refused")
    ld.add_argument("--json", action="store_true")
    w = sub.add_parser("write", help="print the write plan; with --write and typed confirmation, run it")
    w.add_argument("--image", required=True)
    w.add_argument("--device", required=True, help="e.g. /dev/sdb or PhysicalDrive2")
    w.add_argument("--write", action="store_true", help="go on to confirmation (otherwise only the plan is printed)")
    w.add_argument("--no-simulate", action="store_true",
                   help="really write (otherwise the run is a simulation; STEAMOS_DECK_FLASHER_SIMULATE=1 always simulates)")
    w.add_argument("--allow-fixed-disk", action="store_true")
    w.add_argument("--sha256", help="expected SHA-256 you obtained elsewhere")
    return p


def main(argv: Optional[List[str]] = None, deps: Optional[Deps] = None, out=None, err=None) -> int:
    out, err = out or sys.stdout, err or sys.stderr
    deps = deps or Deps()
    if argv is None:
        argv = sys.argv[1:] or ["gui"]          # `python -m steamos_deck_flasher` opens the GUI
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as e:
        return int(e.code) if isinstance(e.code, int) else USAGE
    lang = args.lang or i18n.detect_language(deps.env)

    def say(key, stream=out, **kw):
        print(i18n.t(key, lang, **kw), file=stream)
    try:
        return _COMMANDS[args.cmd](args, deps, out, err, lang, say)
    except KeyboardInterrupt:
        print("cancelled", file=err)
        return CANCELLED


def _cmd_version(args, deps, out, err, lang, say):
    print("steamos-deck-flasher " + __version__, file=out)
    return OK


def _cmd_gui(args, deps, out, err, lang, say):
    launch = deps.launch_gui
    if launch is None:
        from .gui import launch as _launch
        launch = lambda **kw: _launch.run(err=err, **kw)  # noqa: E731
    return launch(lang=lang, env=deps.env)


def _cmd_catalog(args, deps, out, err, lang, say):
    cat = deps.load_catalog(offline=args.offline)
    if cat.stale:
        say("catalog_stale", err, reason=cat.warning)
    if args.all:
        items = sorted(cat.entries, key=lambda e: (e.family, e.sort_key()), reverse=True)
    else:
        items = sorted(catalog.newest_per_family(cat.entries, args.format).values(), key=lambda e: e.family)
    if args.json:
        rows = [dict(family=e.family, name=e.name, url=e.url, version=".".join(map(str, e.version)),
                     build="%s.%d" % (e.build_date, e.build), format=e.fmt, size=e.size, stale=e.stale)
                for e in items]
        print(json.dumps(rows, indent=2), file=out)
    else:
        for e in items:
            size = human_size(e.size) if e.size else "?"
            print("%-8s %-10s %s.%-3d %-4s %-8s %s%s" % (
                e.family, ".".join(map(str, e.version)) or "-", e.build_date, e.build, e.fmt, size, e.url,
                "  (may be stale)" if e.stale else ""), file=out)
    return OK


def _cmd_download(args, deps, out, err, lang, say):
    if not args.accept_valve_eula:
        say("eula_text", err, url=i18n.EULA_URL)
        say("eula_required", err, url=i18n.EULA_URL)
        return EULA_REQUIRED
    if args.url:
        url = args.url
    else:
        cat = deps.load_catalog(offline=args.offline)
        if cat.stale:
            say("catalog_stale", err, reason=cat.warning)
        best = catalog.newest_per_family(cat.entries, args.format).get(args.family)
        if best is None:
            print("no image found for family %s" % args.family, file=err)
            return ERROR
        url = best.url
    try:
        OFFICIAL.check(url)
        os.makedirs(args.dest, exist_ok=True)
        dest = os.path.join(args.dest, os.path.basename(url.split("?")[0]) or "image.img.bz2")
        last = [-1]

        def prog(p):
            pct = int(100 * p.done / p.total) if p.total else 0
            if pct != last[0] and pct % 5 == 0:
                last[0] = pct
                print("  %3d%%  %s/s" % (pct, human_size(int(p.speed))), file=err)
        deps.download(url, dest, progress=prog)
    except UrlNotAllowed as exc:
        print("refused: %s" % exc, file=err)
        return SAFETY_REFUSED
    except download.DownloadError as exc:
        print("download failed: %s" % exc, file=err)
        return ERROR
    say("download_done", path=dest)
    print("Next: steamos-deck-flasher verify " + dest, file=out)
    return OK


def _print_chips(chips, out, lang):
    for c in chips:
        print("[%s] %s" % (c.level.upper(), i18n.t(c.key, lang)), file=out)
    print(i18n.t("integrity_note", lang), file=out)


def _cmd_verify(args, deps, out, err, lang, say):
    res = integrity.check_archive(args.path)
    _print_chips(integrity.chips(res, args.sha256), out, lang)
    if res.intact:
        print("archive sha256: " + res.archive_sha256, file=out)
        print("image sha256:   " + res.image_sha256, file=out)
        print("image size:     %d bytes" % res.image_size, file=out)
    else:
        print("error: " + res.error, file=err)
    if not res.intact or (args.sha256 and not integrity.matches_user_hash(res, args.sha256)):
        return INTEGRITY_FAILED
    return OK


def _cmd_list(args, deps, out, err, lang, say):
    devs = deps.list_devices()
    shown = []
    for d in devs:
        why = exclusion_reasons(d, MIN_USB_BYTES, args.allow_fixed_disk)
        if not why or args.all:
            shown.append((d, why))
    if args.json:
        print(json.dumps([dict(id=d.id, path=d.path, label=d.label(), size=d.size, transport=d.transport,
                               removable=d.removable, eligible=not why, reasons=why, warnings=list(d.warnings))
                          for d, why in shown], indent=2), file=out)
        return OK
    if not shown:
        say("no_devices")
    for d, why in shown:
        line = "%-16s %s" % (d.id, d.label())
        if why:
            line += "  REFUSED: " + "; ".join(i18n.t(k, lang) for k in why)
        elif d.warnings:
            line += "  ! " + "; ".join(i18n.t(k, lang) for k in d.warnings)
        print(line, file=out)
    return OK


def _cmd_write(args, deps, out, err, lang, say):
    devs = deps.list_devices()
    dev = devices.find_device(devs, args.device)
    if dev is None:
        say("device_unknown", err, device=args.device)
        return SAFETY_REFUSED
    why = exclusion_reasons(dev, MIN_USB_BYTES, args.allow_fixed_disk)
    if why:
        say("device_refused", err, device=dev.id, reasons="; ".join(i18n.t(k, lang) for k in why))
        return SAFETY_REFUSED
    image_size, image_sha = None, ""
    if args.write:
        res = integrity.check_archive(args.image)
        _print_chips(integrity.chips(res, args.sha256), out, lang)
        if not res.intact or (args.sha256 and not integrity.matches_user_hash(res, args.sha256)):
            return INTEGRITY_FAILED
        image_size, image_sha = res.image_size, res.image_sha256
    try:
        pl = plan.build_plan(dev, args.image, image_size, allow_fixed_disk=args.allow_fixed_disk)
    except plan.PlanError as exc:
        print("refused: %s" % exc, file=err)
        return SAFETY_REFUSED
    say("plan_header", label=dev.label(), device=dev.id)
    for s in pl.steps:
        print("  - " + i18n.t("step_" + s.key, lang, **dict(s.params)), file=out)
    if not args.write:
        say("dry_run_notice")
        return OK
    simulate = runner.resolve_simulation(not args.no_simulate, deps.env)
    priv = deps.privileged or (lambda: runner.is_privileged(dev.platform))
    if not simulate and not priv():
        print(i18n.t(runner.privilege_message_key(dev.platform), lang), file=err)
        return NEEDS_ADMIN
    say("wipe_warning", label=dev.label(), device=dev.id)
    prompt = i18n.t("confirm_prompt", lang, device=dev.id, label=dev.label())
    if not confirm.prompt_confirmation(dev, devs, deps.ask, prompt):
        say("not_confirmed")
        return NOT_CONFIRMED
    try:
        r = runner.run_plan(
            pl, simulate=simulate, env=deps.env, run_cmd=deps.run_cmd, open_device=deps.open_device,
            privileged=priv, expected_image_sha256=image_sha,
            revalidate=lambda d: devices.find_device(deps.list_devices(), d.id))
    except runner.NeedsPrivilege as exc:
        print(i18n.t(str(exc), lang), file=err)
        return NEEDS_ADMIN
    except (runner.RunnerError, OSError, subprocess.SubprocessError) as exc:
        say("write_failed", err, error=exc)
        return ERROR
    if r.simulated:
        for line in r.log:
            print("  " + line, file=out)
        say("sim_notice")
        return OK
    say("write_ok")
    say("boot_steps")
    say("choose_option")
    return OK


_COMMANDS = {"version": _cmd_version, "gui": _cmd_gui, "catalog": _cmd_catalog, "download": _cmd_download,
             "verify": _cmd_verify, "list-devices": _cmd_list, "write": _cmd_write}


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
