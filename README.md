# Fingerprint OSD

`fingerprint-osd` is a lightweight fingerprint authentication on-screen display (OSD) for Linux desktops.

![Screenshot of the overlay by fingerprint-osd](fingerprint-osd.png)

When fingerprint authentication is triggered via [fprintd](https://fprint.freedesktop.org/), an overlay appears over the screen. It updates in real time to reflect your interactions with the fingerprint reader:

| Result | Colour |
|---|---|
| Accepted | 🟢 Green |
| Rejected | 🔴 Red |
| Retry / swipe issue | 🟠 Amber |
| Error / disconnected | ⚪ Grey |

> ___NOTE___ This tool provides visual feedback only. It never grants, mediates, or verifies authentication itself.
> The D-Bus signals it listens to are unauthenticated and could be triggered by any process running as the same user, which is intentional and expected for a cosmetic overlay.

---

## Usage note

If you already have your fingerprints enrolled and working, you may want to add them for `sudo` operations (you can easily do it through PAM configuration). Well... if you do, in the terminal, a message is printed out conveniently; however, if you run a program from the graphical interface that runs `sudo`, you wouldn't get any feedback. The right solution would be to use `pkexec`, but another solution is to get the visual feedback with *fingerprint-osd*!


## Architecture

Two components talk over D-Bus:

```
fprintd (system bus)
    │
    │  VerifyStart / VerifyStatus / VerifyFingerSelected
    ▼
fp-bridge  (system service, root)
    │
    │  discovers active graphical session via logind
    │  drops UID, sends signal to /run/user/{uid}/bus
    ▼
fp-overlay  (user service, autostarted at login)
    │
    └─ renders Qt overlay on screen
```

No username is hardcoded. The bridge discovers whoever has an active graphical session via `org.freedesktop.login1`.

### Customisation

You might want to use different icons (look for `SVG` ones) or feedback text and colours.
You can customise some configuration by creating the file `~/.config/fingerprint-osd/fp-overlay.ini`.
You can make a copy from `/etc`:

```
mkdir -p ~/.config/fingerprint-osd/
cp /etc/fingerprint-osd/fp-overlay.ini ~/.config/fingerprint-osd/.
```

Then modify its content with an editor.

---

## Requirements

- Python 3
- `python3-dbus`
- `python3-gi`
- `python3-xlib`
- `python3-pyqt5` + `python3-pyqt5.qtsvg`
- `fprintd`

---

## Installation

### From .deb (recommended)

```bash
sudo dpkg -i fingerprint-osd_1.0.0-1_all.deb
sudo apt-get install -f   # fix any missing dependencies
```

The system bridge starts automatically. The overlay will launch at your next graphical login. To start the overlay immediately without logging out:

```bash
PYTHONPATH=/usr/lib/fingerprint-osd /usr/bin/python3 -m fp_overlay
```

### Building the .deb yourself

```bash
sudo apt install devscripts debhelper
cd fingerprint-osd
dpkg-buildpackage -us -uc -b
```

---

## Services

| Service | Type | Managed by |
|---|---|---|
| `fp-bridge.service` | System | systemd (auto-enabled on install) |
| `fp-overlay.service` | User | Available for `systemctl --user enable` |

Check bridge status:
```bash
systemctl status fp-bridge.service
journalctl -u fp-bridge.service -f
```

---

## Testing

Fire a test signal manually (as yourself, session bus):

```bash
dbus-send --session --type=signal /fp it.metere.FPTrigger.Scan
dbus-send --session --type=signal /fp it.metere.FPTrigger.ScanResult string:verify-match
dbus-send --session --type=signal /fp it.metere.FPTrigger.ScanResult string:verify-no-match
```
