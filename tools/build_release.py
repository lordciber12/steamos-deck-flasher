#!/usr/bin/env python3
"""Build a release archive and SHA256SUMS in dist/ (standard library only; dist/ is gitignored).

    python tools/build_release.py                 # dist/steamos-deck-flasher-<version>.zip + dist/SHA256SUMS
    python tools/build_release.py --wheel         # also build the wheel with `python -m pip wheel . --no-deps`
    python tools/build_release.py --out some/dir

The zip is a source archive: a fixed allow-list of project files under one top-level directory, sorted, with
fixed timestamps, so the same tree gives the same bytes. It never contains a SteamOS image, caches, build output
or anything outside the allow-list. SHA256SUMS lists every file in the output directory (sha256sum format).
Nothing is signed or uploaded: publishing a release is a manual step for the owner.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INCLUDE_DIRS = ("src", "tests", "tools", "docs", "assets", "ci")
INCLUDE_FILES = ("README.md", "README.es.md", "LICENSE", "CHANGELOG.md", "SECURITY.md", "CONTRIBUTING.md",
                 "pyproject.toml", ".gitignore")
SKIP_DIRS = {"__pycache__", ".git", "dist", "build", ".pytest_cache", ".mypy_cache"}
SKIP_SUFFIXES = (".pyc", ".pyo", ".part", ".img", ".bz2")
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def read_version(root=ROOT):
    with open(os.path.join(root, "src", "steamos_deck_flasher", "__init__.py"), encoding="utf-8") as f:
        m = re.search(r'^__version__\s*=\s*"([^"]+)"', f.read(), re.M)
    if not m:
        raise SystemExit("cannot find __version__")
    return m.group(1)


def collect(root=ROOT):
    """Relative POSIX paths of the files that go into the archive, sorted."""
    found = []
    for name in INCLUDE_FILES:
        if os.path.isfile(os.path.join(root, name)):
            found.append(name)
    for top in INCLUDE_DIRS:
        for base, dirs, files in os.walk(os.path.join(root, top)):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.endswith(".egg-info"))
            for fn in files:
                if fn.endswith(SKIP_SUFFIXES):
                    continue
                found.append(os.path.relpath(os.path.join(base, fn), root).replace(os.sep, "/"))
    return sorted(set(found))


def build_zip(out_dir, root=ROOT):
    version = read_version(root)
    prefix = "steamos-deck-flasher-%s" % version
    path = os.path.join(out_dir, prefix + ".zip")
    os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in collect(root):
            info = zipfile.ZipInfo(prefix + "/" + rel, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(os.path.join(root, rel), "rb") as f:
                z.writestr(info, f.read())
    return path


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_sums(out_dir):
    """Write SHA256SUMS for every other file in out_dir; returns its path."""
    lines = ["%s  %s" % (sha256_file(os.path.join(out_dir, n)), n)
             for n in sorted(os.listdir(out_dir)) if n != "SHA256SUMS" and os.path.isfile(os.path.join(out_dir, n))]
    path = os.path.join(out_dir, "SHA256SUMS")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return path


def build_wheel(out_dir, root=ROOT):
    subprocess.check_call([sys.executable, "-m", "pip", "wheel", ".", "--no-deps", "-w", out_dir], cwd=root)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(ROOT, "dist"), help="output directory (default: dist/)")
    ap.add_argument("--wheel", action="store_true", help="also build the wheel (needs pip and network for build isolation)")
    args = ap.parse_args(argv)
    zpath = build_zip(args.out)
    print("wrote " + zpath)
    if args.wheel:
        build_wheel(args.out)
    print("wrote " + write_sums(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
