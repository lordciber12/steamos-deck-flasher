# steamos-deck-flasher
Free, open-source (MIT) Windows + Linux dark-UI wizard to make a Steam Deck / SteamOS recovery USB: official Valve image, EULA step, integrity checks, safe typed-device write + read-back verify. Simulation by default.

## Run

    python -m steamos_deck_flasher        # opens the GUI (same as: steamos-deck-flasher gui)
    steamos-deck-flasher --help           # command-line engine

The GUI needs Python's tkinter and a display; without them it prints a message to stderr and exits 2.
Set `STEAMOS_DECK_FLASHER_SIMULATE=1` to lock simulation ON. Status: all five pages (Welcome, Image, USB drive, Write, Done) are real. Everything has been exercised only in simulation with fake devices and a fake image; no real USB, Steam Deck or Windows run has been done.

![Welcome page, simulated data](docs/screenshots/page-1-welcome.png)
![Image page, simulated data](docs/screenshots/page-2-image.png)
![USB page, simulated data](docs/screenshots/page-3-usb.png)
![Write page, simulated run](docs/screenshots/page-4-write.png)
![Done page after a simulated run](docs/screenshots/page-5-done.png)

## Tests

    PYTHONPATH=src python -m unittest discover                 # GUI smoke tests skip without a display
    xvfb-run -a python -m unittest discover                    # with a virtual display
