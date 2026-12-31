# Contributing

Thanks for helping. Right now the most valuable contribution is **testing on real hardware** (a real USB drive, a real Steam Deck, real Windows, Python 3.8) and reporting what happened, good or bad. Use a drive that holds nothing you care about.

## Setup

Python 3.8+ and nothing else: the project has no runtime or test dependencies.

```
git clone https://github.com/lordciber12/steamos-deck-flasher
cd steamos-deck-flasher
PYTHONPATH=src python -m unittest discover          # GUI smoke tests are skipped without a display
xvfb-run -a python -m unittest discover             # Linux, with a virtual display
```

`pip install .` also works (it installs the `steamos-deck-flasher` command and the `steamos_deck_flasher` package).

## Ground rules

- **Safety first.** Anything that decides whether a disk is offered lives in `device_model.exclusion_reasons`; do not add a second path around it. Simulation must stay the default. Keep the typed confirmation, the EULA gate and the post-write read-back.
- **Tests never touch real devices or the real network.** Inject fakes (see `cli.Deps`, the `deps=` argument of the GUI `App`, and the fixtures in `tests/`).
- **Standard library only** unless there is a very good reason; discuss it in an issue first.
- **Python 3.8 compatible syntax and typing** (no `X | Y` unions, no `match`, use `typing.List` etc.).
- **Strings in two languages.** Add every new user-facing string to both `EN` and `ES` in `i18n.py`; a test checks they stay in sync. Keep Valve's own menu labels in English.
- **Be honest in docs.** Do not claim something was verified unless you ran it; say what you did not run.
- **Never commit a SteamOS image** or any Valve binary. Do not add telemetry of any kind.
- `.github/` is not edited by automated tooling here; workflow templates live in `ci/`.

## Useful commands

```
python tools/make_mockups.py                                    # regenerate docs/mockups/*.svg
xvfb-run -a -s "-screen 0 1000x660x24" python tools/screenshot.py docs/screenshots/page-1-welcome.png welcome   # needs ImageMagick
python tools/make_logo.py                                       # regenerate assets/logo.*
python tools/build_release.py                                   # dist/ zip + SHA256SUMS (see docs/PACKAGING.md)
```

## Pull requests

Keep them small and focused, describe what you ran and what you could not run, and add or update tests. By contributing you agree your work is released under the project's [MIT license](LICENSE).
