# steamos-deck-flasher
Free, open-source (MIT) Windows + Linux dark-UI wizard to make a Steam Deck / SteamOS recovery USB: official Valve image, EULA step, integrity checks, safe typed-device write + read-back verify. Simulation by default.

## Run

    python -m steamos_deck_flasher        # opens the GUI (same as: steamos-deck-flasher gui)
    steamos-deck-flasher --help           # command-line engine

The GUI needs Python's tkinter and a display; without them it prints a message to stderr and exits 2.
Set `STEAMOS_DECK_FLASHER_SIMULATE=1` to lock simulation ON. Status: pages 1-3 (Welcome, Image, USB drive) are real; Write and Done are still placeholders.

![Welcome page, simulated data](docs/screenshots/page-1-welcome.png)
![Image page, simulated data](docs/screenshots/page-2-image.png)
![USB page, simulated data](docs/screenshots/page-3-usb.png)

## Tests

    PYTHONPATH=src python -m unittest discover                 # GUI smoke tests skip without a display
    xvfb-run -a python -m unittest discover                    # with a virtual display
