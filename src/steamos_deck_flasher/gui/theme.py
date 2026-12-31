"""Dark palette, fonts and ttk styles. Colours are plain #rrggbb strings."""

BG = "#0b1220"
SURFACE = "#111a2e"
SURFACE_HI = "#17233d"
BORDER = "#22304f"
TEXT = "#e8eefc"
MUTED = "#8c9bbd"
BLUE = "#1a9fff"
TEAL = "#19d3c5"
GREEN = "#2ee6a0"
AMBER = "#ffb020"
RED = "#ff5470"

PALETTE = {"bg": BG, "surface": SURFACE, "surface_hi": SURFACE_HI, "border": BORDER, "text": TEXT,
           "muted": MUTED, "blue": BLUE, "teal": TEAL, "green": GREEN, "amber": AMBER, "red": RED}

FAMILY = "Segoe UI"          # Tk falls back to a default sans-serif when the family is missing
FONT = (FAMILY, 10)
FONT_SMALL = (FAMILY, 9)
FONT_BOLD = (FAMILY, 10, "bold")
FONT_H1 = (FAMILY, 22, "bold")
FONT_H2 = (FAMILY, 13, "bold")


def apply(root) -> None:
    """Configure the root window and ttk widgets (Entry, Checkbutton, Scrollbar) for the dark theme."""
    from tkinter import ttk
    root.configure(bg=BG)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:  # pragma: no cover - theme always exists on stock Tk
        pass
    style.configure(".", background=BG, foreground=TEXT, font=FONT, bordercolor=BORDER)
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("TCheckbutton", background=BG, foreground=TEXT, focuscolor=BG)
    style.map("TCheckbutton", background=[("active", BG)], indicatorcolor=[("selected", TEAL), ("!selected", SURFACE_HI)])
    style.configure("TEntry", fieldbackground=SURFACE_HI, foreground=TEXT, insertcolor=TEXT, bordercolor=BORDER)
    style.configure("Vertical.TScrollbar", background=SURFACE_HI, troughcolor=BG, bordercolor=BG, arrowcolor=MUTED)
