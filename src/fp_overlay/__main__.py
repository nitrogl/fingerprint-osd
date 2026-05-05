"""
__main__.py — entry point for fp-overlay.

Run as:
    python3 -m fp_overlay
or via the installed wrapper:
    fp-overlay
"""

import signal
import sys
import os

from PyQt5 import QtWidgets
from dbus.mainloop.pyqt5 import DBusQtMainLoop

from . import config as cfg_mod
from .overlay import Overlay
from .listener import Listener


def main():
    session_type = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if session_type == "wayland":
        print(
            "Warning: Wayland detected — click-through (XShape) not supported.",
            flush=True,
        )

    signal.signal(signal.SIGINT, signal.SIG_DFL)

    # DBusQtMainLoop must be set before QApplication is constructed
    DBusQtMainLoop(set_as_default=True)
    app = QtWidgets.QApplication(sys.argv)

    cfg      = cfg_mod.load()
    overlay  = Overlay(cfg)
    _listener = Listener(overlay)  # noqa: F841 — kept alive by reference

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
