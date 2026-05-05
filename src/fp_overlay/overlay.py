"""
overlay.py — the translucent fingerprint OSD QWidget.

Responsibilities:
  - Render the SVG icon with an optional tint circle
  - Show/update/hide a status label pill via CSS
  - Position itself on screen according to config
  - Make itself click-through via the X11 SHAPE extension
  - Auto-dismiss after a configurable delay for terminal states
"""

import configparser
from PyQt5 import QtCore, QtGui, QtWidgets, QtSvg

from . import config as cfg_mod


class Overlay(QtWidgets.QWidget):

    def __init__(self, cfg: configparser.ConfigParser, parent=None):
        super().__init__(parent, QtCore.Qt.Tool)
        self._cfg = cfg

        self._setup_window()
        self._setup_renderer()
        self._setup_label()
        self._setup_dismiss_timer()

        self._tint_colour: str | None = None

    # ------------------------------------------------------------------
    # Setup helpers (called once from __init__)
    # ------------------------------------------------------------------

    def _setup_window(self):
        self.setWindowTitle("")
        self.setWindowFlags(
            QtCore.Qt.Tool |
            QtCore.Qt.FramelessWindowHint |
            QtCore.Qt.WindowStaysOnTopHint |
            QtCore.Qt.X11BypassWindowManagerHint
        )
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        w = self._cfg._get_int("position", "window_width")
        h = self._cfg._get_int("position", "window_height")
        self.resize(w, h)

    def _setup_renderer(self):
        icon_path = cfg_mod.resolve_icon_path(self._cfg)
        self._renderer = QtSvg.QSvgRenderer(icon_path)

    def _setup_label(self):
        w = self._cfg._get_int("position", "window_width")
        y = self._cfg._get_int("label", "y")
        h = self._cfg._get_int("label", "height")
        self._label = QtWidgets.QLabel("", self)
        self._label.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self._label.setGeometry(0, y, w, h)
        self._label.setAlignment(QtCore.Qt.AlignCenter)
        self._label.hide()

    def _setup_dismiss_timer(self):
        self._dismiss_timer = QtCore.QTimer()
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.hide)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _position_window(self):
        anchor_name = self._cfg.get("position", "anchor").strip().lower()
        ax, ay = cfg_mod.ANCHORS.get(anchor_name, (0.5, 0.5))
        screen = QtWidgets.QApplication.primaryScreen().geometry()
        off_x  = self._cfg._get_int("position", "offset_x")
        off_y  = self._cfg._get_int("position", "offset_y")
        x = int(screen.x() + screen.width()  * ax - self.width()  * ax) + off_x
        y = int(screen.y() + screen.height() * ay - self.height() * ay) + off_y
        self.move(x, y)

    def _apply_label(self, text: str, bg_hex: str, fg_hex: str):
        if not text:
            self._label.hide()
            return
        alpha = self._cfg.get("label", "background_alpha_hex")
        size  = self._cfg._get_int("label", "font_size")
        bold  = self._cfg._get_bool("label", "font_bold")
        w = self._cfg._get_int("position", "window_width")
        y = self._cfg._get_int("label", "y")
        h = bg_hex.lstrip('#') + alpha
        bg_rgba = tuple(int(h[i:i+2], 16) for i in (0, 2, 4, 6))
        self._label.setText(text)
        self._label.setStyleSheet(f"""
            QLabel {{
                background-color: rgba{bg_rgba};
                color: {fg_hex};
                font-size: {size}pt;
                font-weight: {"bold" if bold else "normal"};
                border-radius: 5px;
                padding: 2px 14px;
            }}
        """)
        self._label.show()
        self._label.adjustSize()
        self._label.move((w - self._label.width())//2, y)

    def _set_click_through(self):
        """
        Set an empty X11 input shape so the X server routes all pointer
        events to whatever window is underneath.
        Must be called after show() — winId() is only valid once the
        native window exists.
        """
        try:
            from Xlib import X, display as xdisplay
            from Xlib.ext import shape
            d   = xdisplay.Display()
            win = d.create_resource_object("window", int(self.winId()))
            win.shape_rectangles(
                operation=shape.SO.Set,
                destination_kind=shape.SK.Input,
                x_offset=0,
                y_offset=0,
                rectangles=[],
                ordering=X.Unsorted,
            )
            d.flush()
        except Exception as e:
            print(f"set_click_through unavailable: {e}", flush=True)

    # ------------------------------------------------------------------
    # Public API (called by Listener)
    # ------------------------------------------------------------------

    def show_scanning(self):
        """Show the overlay in the neutral scanning state."""
        self._dismiss_timer.stop()
        text, bg, fg = cfg_mod.state_appearance(self._cfg, "scanning")
        self._tint_colour = bg
        self._apply_label(text, bg, fg)
        self._position_window()
        self.show()
        self.raise_()
        self.repaint()
        self._set_click_through()

    def show_result(self, dbus_result: str):
        """Update the overlay to reflect a completed fprint verification result."""
        state_key = cfg_mod.DBUS_TO_STATE.get(dbus_result, "unknown_error")
        text, bg, fg = cfg_mod.state_appearance(self._cfg, state_key)
        self._tint_colour = bg
        self._apply_label(text, bg, fg)
        self.repaint()

        if state_key in cfg_mod.TERMINAL_STATES:
            delay = self._cfg._get_int("timing", "dismiss_delay_ms")
            self._dismiss_timer.stop()
            self._dismiss_timer.start(delay)

    # ------------------------------------------------------------------
    # Qt paint event
    # ------------------------------------------------------------------

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)

        ox = self._cfg._get_int("icon", "offset_x")
        oy = self._cfg._get_int("icon", "offset_y")
        sz = self._cfg._get_int("icon", "size")

        if self._tint_colour:
            alpha = self._cfg._get_int("tint", "alpha")
            c = QtGui.QColor(self._tint_colour)
            c.setAlpha(alpha)
            painter.setBrush(c)
            painter.setPen(QtCore.Qt.NoPen)
            painter.drawEllipse(QtCore.QRectF(ox, oy, sz, sz))

        self._renderer.render(painter, QtCore.QRectF(ox, oy, sz, sz))
