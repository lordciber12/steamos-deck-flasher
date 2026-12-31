# Packaging

Nothing here publishes anything. Releases, tags, PyPI uploads and signing are manual steps for the repository owner.

## Install from source

```
pip install .
```

`pyproject.toml` uses setuptools (>= 61) with the `src/` layout; there are no runtime dependencies and the console script is `steamos-deck-flasher`. `pip install .` needs network access the first time, to fetch setuptools for the isolated build (or use `--no-build-isolation` with setuptools already installed).

## Wheel

```
python -m pip wheel . --no-deps -w dist
```

This produces `dist/steamos_deck_flasher-<version>-py3-none-any.whl`. `build/`, `dist/` and `*.egg-info/` are gitignored.

## Release zip and checksums

```
python tools/build_release.py            # dist/steamos-deck-flasher-<version>.zip and dist/SHA256SUMS
python tools/build_release.py --wheel    # also builds the wheel into dist/
```

The zip is a source archive built from an allow-list of project files (sources, tests, tools, docs, screenshots, CI templates, licence and README files) with sorted entries and fixed timestamps. It excludes caches, build output and anything that looks like an image (`.img`, `.bz2`). `SHA256SUMS` is in `sha256sum` format; check it with `sha256sum -c SHA256SUMS` (Linux) or `Get-FileHash` (Windows). The checksums only let people detect a damaged or altered download; nothing is signed.

## Optional: standalone executable with PyInstaller

**This recipe is documentation only. It has not been run**, and no executable is built or shipped by this project. If you try it, you are the first; please report how it went.

`__main__.py` uses a relative import, so give PyInstaller a tiny launcher script instead of pointing it at that file. Create `launch_flasher.py` (outside the package; do not commit it):

```
import sys
from steamos_deck_flasher.cli import main
sys.exit(main())
```

`main()` with no arguments opens the GUI, like `python -m steamos_deck_flasher`. `tkinter` must be available in the Python you build with.

```
python -m pip install pyinstaller
python -m pip install .
pyinstaller --onefile --name steamos-deck-flasher launch_flasher.py
```

Notes:

- Build on each target OS; PyInstaller does not cross-compile. Expect Windows antivirus tools to be suspicious of unsigned one-file executables that write to raw disks.
- For a Windows build you probably want `--windowed` (no console), but then the CLI output is not visible; consider building two executables.
- Real writes still need root / Administrator; the executable does not elevate itself either. On Windows you may add `--uac-admin` so Windows asks for elevation at start-up, which is a packaging choice outside what the program itself does.
- Do not bundle any SteamOS image.
- `*.spec` and `*.manifest` files are gitignored.
