"""
listener.py — D-Bus session bus listener for org.example.FPTrigger signals.

Receives:
  Scan        — fingerprint scan started; tells Overlay to show scanning state
  ScanResult  — verification finished; passes result string to Overlay
"""

import dbus
from PyQt5 import QtCore

from .overlay import Overlay


class Listener:

    def __init__(self, overlay: Overlay):
        self._overlay = overlay
        bus = dbus.SessionBus()
        bus.add_signal_receiver(
            self._on_scan,
            signal_name="Scan",
            dbus_interface="org.example.FPTrigger",
            path="/fp",
        )
        bus.add_signal_receiver(
            self._on_result,
            signal_name="ScanResult",
            dbus_interface="org.example.FPTrigger",
            path="/fp",
        )
        print("Listening for org.example.FPTrigger signals\u2026", flush=True)

    # ------------------------------------------------------------------
    # Signal handlers
    # ------------------------------------------------------------------

    def _on_scan(self, *args):
        # Small delay ensures the Qt event loop is settled before painting
        QtCore.QTimer.singleShot(100, self._overlay.show_scanning)

    def _on_result(self, result, *args):
        r = str(result)
        QtCore.QTimer.singleShot(100, lambda: self._overlay.show_result(r))
