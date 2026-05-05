"""
config.py — configuration loading and constants for fp-overlay.

Config file is searched in priority order:
  1. ~/.config/fingerprint-osd/fp-overlay.ini   (per-user override)
  2. /etc/fingerprint-osd/fp-overlay.ini         (system-wide, installed by deb)
  3. <script dir>/fp-overlay.ini                     (dev / in-tree fallback)
"""

import os
import configparser

# ---------------------------------------------------------------------------
# File search paths
# ---------------------------------------------------------------------------

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

DEFAULT_ICON_CANDIDATES = [
    os.path.join(_SCRIPT_DIR, "fingerprint.svg"),                          # bundled (primary)
    "/usr/share/icons/breeze/apps/48/fingerprint-gui.svg",                 # breeze fallback
    os.path.join(_SCRIPT_DIR, "fingerprint-gui.svg"),                      # dev fallback
]

CONFIG_CANDIDATES = [
    os.path.expanduser("~/.config/fingerprint-osd/fp-overlay.ini"),
    "/etc/fingerprint-osd/fp-overlay.ini",
    os.path.join(_SCRIPT_DIR, "fp-overlay.ini"),
]

# ---------------------------------------------------------------------------
# D-Bus result → internal state key
# ---------------------------------------------------------------------------

DBUS_TO_STATE: dict[str, str] = {
    "verify-match":               "match",
    "verify-no-match":            "no_match",
    "verify-retry-scan":          "retry",
    "verify-swipe-too-short":     "too_short",
    "verify-finger-not-centered": "not_centered",
    "verify-remove-and-retry":    "remove_retry",
    "verify-disconnected":        "disconnected",
    "verify-unknown-error":       "unknown_error",
}

# States that mean the verification attempt is over — overlay auto-dismisses.
TERMINAL_STATES: frozenset[str] = frozenset({
    "match", "no_match", "disconnected", "unknown_error",
})

# ---------------------------------------------------------------------------
# Anchor name → (x_fraction, y_fraction) of screen
# ---------------------------------------------------------------------------

ANCHORS: dict[str, tuple[float, float]] = {
    "center":        (0.5, 0.5),
    "top-left":      (0.0, 0.0),
    "top-center":    (0.5, 0.0),
    "top-right":     (1.0, 0.0),
    "middle-left":   (0.0, 0.5),
    "middle-right":  (1.0, 0.5),
    "bottom-left":   (0.0, 1.0),
    "bottom-center": (0.5, 1.0),
    "bottom-right":  (1.0, 1.0),
}

# ---------------------------------------------------------------------------
# Built-in defaults (used when no .ini is found or a key is missing)
# ---------------------------------------------------------------------------

DEFAULTS: dict[str, dict[str, str]] = {
    "icon": {
        "path":     "",
        "size":     "128",
        "offset_x": "36",
        "offset_y": "36",
    },
    "position": {
        "anchor":        "center",
        "offset_x":      "0",
        "offset_y":      "0",
        "window_width":  "200",
        "window_height": "200",
    },
    "timing": {
        "dismiss_delay_ms": "2500",
    },
    "tint": {
        "alpha": "180",
    },
    "label": {
        "y":                    "164",
        "height":               "30",
        "font_size":            "14",
        "font_bold":            "true",
        "background_alpha_hex": "bb",
    },
    "states": {
        "scanning.text":             "Scanning\u2026",
        "scanning.background":       "#000000",
        "scanning.text_colour":      "#ffffff",
        "match.text":                "Match",
        "match.background":          "#ee0000",
        "match.text_colour":         "#ffffff",
        "no_match.text":             "No match",
        "no_match.background":       "#ee0000",
        "no_match.text_colour":      "#ffffff",
        "retry.text":                "Try again",
        "retry.background":          "#eeee00",
        "retry.text_colour":         "#ffffff",
        "too_short.text":            "Too short",
        "too_short.background":      "#eeee00",
        "too_short.text_colour":     "#ffffff",
        "not_centered.text":         "Centre finger",
        "not_centered.background":   "#eeee00",
        "not_centered.text_colour":  "#ffffff",
        "remove_retry.text":         "Retry",
        "remove_retry.background":   "#eeee00",
        "remove_retry.text_colour":  "#ffffff",
        "disconnected.text":         "Error",
        "disconnected.background":   "#ee0000",
        "disconnected.text_colour":  "#ffffff",
        "unknown_error.text":        "Error",
        "unknown_error.background":  "#ee0000",
        "unknown_error.text_colour": "#ffffff",
    },
}

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load() -> configparser.ConfigParser:
    """Load config from the first matching candidate path, falling back to defaults."""
    cfg = configparser.ConfigParser()
    cfg.read_dict(DEFAULTS)

    config_file = next((p for p in CONFIG_CANDIDATES if os.path.exists(p)), None)
    if config_file:
        try:
            cfg.read(config_file)
            print(f"Config loaded from: {config_file}", flush=True)
        except configparser.Error as e:
            print(f"Config file error in {config_file}: {e}", flush=True)
            print("Falling back to built-in defaults.", flush=True)
            cfg = configparser.ConfigParser()
            cfg.read_dict(DEFAULTS)
    else:
        print("No config file found — using built-in defaults.", flush=True)

    return cfg

def resolve_icon_path(cfg: configparser.ConfigParser) -> str:
    """
    Return the path to the SVG icon, raising FileNotFoundError if none exists.
    Checks [icon] path from config first, then DEFAULT_ICON_CANDIDATES.
    """
    explicit = cfg.get("icon", "path").strip()
    if explicit:
        path = os.path.expanduser(explicit)
        if os.path.exists(path):
            return path
        raise FileNotFoundError(f"Icon path set in config does not exist: {path}")

    candidate = next((p for p in DEFAULT_ICON_CANDIDATES if os.path.exists(p)), None)
    if candidate:
        return candidate

    raise FileNotFoundError(
        "Fingerprint icon not found. Set [icon] path in the config."
    )


def state_appearance(cfg: configparser.ConfigParser, state_key: str) -> tuple[str, str, str]:
    """Return (text, background_hex, text_colour_hex) for a given state key."""
    s = cfg["states"]
    return (
        s.get(f"{state_key}.text",        ""),
        s.get(f"{state_key}.background",  "#000000"),
        s.get(f"{state_key}.text_colour", "#ffffff"),
    )

def _get_int(self, section: str, key: str, fallback: int) -> int:
    try:
        return self._cfg.getint(section, key)
    except (ValueError, configparser.Error) as e:
        print(f"Config warning: [{section}] {key} is invalid ({e}), using {fallback}", flush=True)
        return fallback

def _get_bool(self, section: str, key: str, fallback: bool) -> bool:
    try:
        return self._cfg.getboolean(section, key)
    except (ValueError, configparser.Error) as e:
        print(f"Config warning: [{section}] {key} is invalid ({e}), using {fallback}", flush=True)
        return fallback
