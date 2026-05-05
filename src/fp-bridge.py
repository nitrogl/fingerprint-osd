#!/usr/bin/env python3
import os
import subprocess
import logging
import dbus
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


def get_active_graphical_sessions():
    """Return list of (uid, session_bus_addr) for active graphical sessions via logind."""
    system_bus = dbus.SystemBus()
    login1 = system_bus.get_object("org.freedesktop.login1", "/org/freedesktop/login1")
    manager = dbus.Interface(login1, "org.freedesktop.login1.Manager")

    sessions = []
    for session_id, uid, username, seat, path in manager.ListSessions():
        try:
            session_obj = system_bus.get_object("org.freedesktop.login1", str(path))
            props = dbus.Interface(session_obj, "org.freedesktop.DBus.Properties")
            session_type = str(props.Get("org.freedesktop.login1.Session", "Type"))
            state = str(props.Get("org.freedesktop.login1.Session", "State"))
            if session_type in ("x11", "wayland", "mir") and state == "active":
                bus_addr = f"unix:path=/run/user/{uid}/bus"
                sessions.append((int(uid), bus_addr))
                log.info(f"Found active graphical session: uid={uid} user={username} type={session_type}")
        except Exception as e:
            log.warning(f"Could not inspect session {session_id}: {e}")
    return sessions


def emit_to_sessions(signal_name, *str_args):
    """Send a signal to all active graphical sessions."""
    sessions = get_active_graphical_sessions()
    if not sessions:
        log.warning("No active graphical sessions found")
        return

    for uid, bus_addr in sessions:
        env = os.environ.copy()
        env["DBUS_SESSION_BUS_ADDRESS"] = bus_addr

        cmd = [
            "/bin/dbus-send",
            "--session",
            "--type=signal",
            "/fp",
            f"it.metere.FPTrigger.{signal_name}",
        ] + [f"string:{a}" for a in str_args]

        def drop(u=uid):
            os.setuid(u)

        try:
            result = subprocess.run(
                cmd,
                preexec_fn=drop,
                env=env,
                capture_output=True,
                text=True,
                timeout=3,
            )
            if result.returncode != 0:
                log.error(f"dbus-send failed for uid={uid}: {result.stderr.strip()}")
            else:
                log.info(f"Sent {signal_name} to uid={uid}")
        except Exception as e:
            log.error(f"Failed to emit to uid={uid}: {e}")


def handle_verify_start(*args, **kwargs):
    log.debug("VerifyStart received")
    emit_to_sessions("Scan")


def handle_verify_status(result, done, **kwargs):
    """
    result values: verify-match, verify-no-match, verify-retry-scan,
    verify-swipe-too-short, verify-finger-not-centered,
    verify-remove-and-retry, verify-disconnected, verify-unknown-error
    """
    log.debug(f"VerifyStatus received: result={result} done={done}")
    emit_to_sessions("ScanResult", str(result))


def handle_verify_finger_selected(finger, **kwargs):
    log.debug(f"VerifyFingerSelected: {finger}")
    emit_to_sessions("Scan")


DBusGMainLoop(set_as_default=True)
bus = dbus.SystemBus()

bus.add_signal_receiver(
    handle_verify_start,
    dbus_interface="net.reactivated.Fprint.Device",
    signal_name="VerifyStart",
)
bus.add_signal_receiver(
    handle_verify_status,
    dbus_interface="net.reactivated.Fprint.Device",
    signal_name="VerifyStatus",
)
bus.add_signal_receiver(
    handle_verify_finger_selected,
    dbus_interface="net.reactivated.Fprint.Device",
    signal_name="VerifyFingerSelected",
)

log.info("fp-bridge running, waiting for fprint signals...")
GLib.MainLoop().run()
