"""TIDE quick controls and Studio panel editor. No shell or elevated commands."""

import os
import re
import subprocess as sp
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QFont, QPixmap
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QGridLayout,
    QSlider,
    QFrame,
    QCheckBox,
    QApplication,
    QMessageBox,
)
import design as d
from studio import label, button, row, stylesheet


def call(*args):
    env = dict(os.environ, LC_ALL="C")
    p = sp.run(
        args, capture_output=True, timeout=4, text=True, errors="replace", env=env
    )
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout or "Device unavailable").strip()[:220])
    return p.stdout.strip()


def read(*args):
    try:
        return call(*args)
    except (OSError, RuntimeError, sp.SubprocessError):
        return ""


def inspect_devices():
    wifi = read("nmcli", "radio", "wifi")
    active = read(
        "nmcli",
        "-t",
        "--escape",
        "no",
        "-f",
        "TYPE,NAME",
        "connection",
        "show",
        "--active",
    )
    networks = [line.partition(":") for line in active.splitlines()]
    wifi_name = next((v for k, _, v in networks if k == "802-11-wireless"), "")
    wired = next((v for k, _, v in networks if k == "802-3-ethernet"), "")
    vpn = next((v for k, _, v in networks if k in ("vpn", "wireguard")), "")
    ips = read("nmcli", "-g", "IP4.ADDRESS", "device", "show").splitlines()
    ip = next((x for x in ips if x and not x.startswith("127.")), "")
    bt = re.search(r"Powered:\s*(yes|no)", read("bluetoothctl", "show"))
    devices = (
        read("bluetoothctl", "devices", "Connected").splitlines()
        if bt and bt[1] == "yes"
        else []
    )
    volume = read("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
    mic = read("wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@")
    match = re.search(r"Volume:\s*([0-9.]+)", volume)
    light = read("brightnessctl", "-c", "backlight", "-m", "info").split(",")
    brightness = light[3].rstrip("%") if len(light) > 3 else ""
    battery = "No battery detected"
    for folder in sorted(Path("/sys/class/power_supply").glob("BAT*")):
        try:
            battery = (
                (folder / "capacity").read_text().strip()
                + "%   ·   "
                + (folder / "status").read_text().strip()
            )
            break
        except OSError:
            pass
    return dict(
        wifi=wifi,
        network=wifi_name or wired or ("Disconnected" if wifi else "Unavailable"),
        ip=ip,
        vpn=vpn or "No VPN active",
        bluetooth=bt[1] if bt else "",
        devices=", ".join(" ".join(x.split()[2:]) for x in devices),
        volume=round(float(match[1]) * 100) if match else None,
        mute="MUTED" in volume,
        mic=("Muted" if "MUTED" in mic else "On") if mic else "Unavailable",
        brightness=int(brightness) if brightness.isdigit() else None,
        battery=battery,
    )


def palette(s):
    return s["themes"][s["theme"]]


def trim(s, n=29):
    return s[: n - 1] + "…" if len(s) > n else s


class Controls(QWidget):
    def __init__(self, core, s, example=None, parent=None):
        super().__init__(parent)
        self.core = core
        self.s = s
        self.setObjectName("controls")
        self.setWindowTitle("TIDE  /  Quick settings")
        if parent is None:
            self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setFixedWidth(412)
        p = palette(s)
        self.data = {}
        self.setStyleSheet(
            stylesheet("#" + p["accent"])
            + """
        QWidget#controls {background:#BASE;border:1px solid #395053;border-radius:15px;}
        QWidget#controls QLabel {background:transparent;color:#FG;}
        QWidget#controls QLabel#section {color:#ACC;}
        QWidget#controls QLabel#note {color:#b2c5c8;font-size:12px;}
        QWidget#controls QPushButton {padding:8px 11px;border-radius:9px;font-size:13px;}
        QWidget#controls QPushButton[on="true"] {background:#ACC;color:#11191e;font-weight:bold;}
        QSlider::groove:horizontal {height:6px;background:#3a4e55;border-radius:3px;}
        QSlider::sub-page:horizontal {background:#ACC;border-radius:3px;}
        QSlider::handle:horizontal {width:14px;background:#ACC;margin:-4px 0;border-radius:7px;}
        """.replace("ACC", p["accent"])
            .replace("BASE", p["base"])
            .replace("FG", p["text"])
        )
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(8)
        v.addLayout(
            row(
                label("≋   QUICK SETTINGS", "section"),
                None,
                button("Refresh", self.refresh),
                button("×", self.close),
            )
        )
        self.demo = example is not None
        self.meters = None
        if s["flags"]["Resource buttons"]:
            from monitor import create_quick

            create_quick(self, v)
        self.conn = label("Checking devices…")
        self.netinfo = label("", "note")
        self.wifi = button("Wi-Fi", lambda: self.radio("wifi"))
        v.addLayout(
            row(
                self.wifi,
                button(
                    "Join network",
                    lambda: self.launch("kitty", "-e", "nmtui", "connect"),
                ),
                button("Edit profiles", lambda: self.launch("nm-connection-editor")),
            )
        )
        v.addWidget(self.conn)
        v.addWidget(self.netinfo)
        self.bt = button("Bluetooth", lambda: self.radio("bluetooth"))
        self.dev = label("", "note")
        v.addLayout(
            row(
                self.bt,
                button("Pair devices", lambda: self.launch("blueman-manager")),
                None,
            )
        )
        v.addWidget(self.dev)
        v.addWidget(label("SOUND  /  DISPLAY", "section"))
        self.sliders = {}
        for k, title in (("volume", "Volume"), ("brightness", "Brightness")):
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0 if k == "volume" else 2, 100)
            val = label("—")
            val.setFixedWidth(46)
            text = label(title)
            text.setFixedWidth(92)
            slider.valueChanged.connect(lambda x, t=val: t.setText(f"{x}%"))
            delay = QTimer(slider)
            delay.setSingleShot(True)
            delay.setInterval(300)
            delay.timeout.connect(
                lambda key=k, sl=slider: self.set_level(key, sl.value())
            )
            slider.valueChanged.connect(lambda x, t=delay: t.start())
            v.addLayout(row(text, slider, val))
            self.sliders[k] = (slider, val, delay)
        self.mute = button(
            "Mute",
            lambda: self.command("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"),
        )
        self.mic = button(
            "Mic",
            lambda: self.command(
                "wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"
            ),
        )
        v.addLayout(
            row(
                self.mute, self.mic, button("Mixer", lambda: self.launch("pavucontrol"))
            )
        )
        v.addWidget(label("SYSTEM", "section"))
        self.batt = label("", "note")
        v.addWidget(self.batt)
        v.addLayout(
            row(
                button("Panel", lambda: self.launch(core.BIN, "panel")),
                button("Quiet mode", lambda: self.launch(core.BIN, "quiet")),
                button("Lock", lambda: self.launch(core.BIN, "lock")),
                button("Power", lambda: self.launch(core.BIN, "power")),
            )
        )
        if s["plus"]["enabled"]["panel_tools"]:
            tools = [
                button(title, lambda a=act: self.launch(core.BIN, a))
                for act, title in (
                    ("devices", "Devices"),
                    ("capture-tools", "Capture"),
                    ("history", "History"),
                )
                if s["plus"]["enabled"][act]
            ]
            v.addLayout(
                row(*tools, button("More", lambda: self.launch(core.BIN, "extensions")))
            )
        self.status = label("", "note")
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        if not self.demo:
            for widget in (
                self.wifi,
                self.bt,
                self.mute,
                self.mic,
                *(s[0] for s in self.sliders.values()),
            ):
                widget.setEnabled(False)
        if self.demo:
            self.display(example)
            self.status.setText("Preview  ·  example device readings")
            self.setAttribute(Qt.WA_TransparentForMouseEvents)
            for child in self.findChildren(QWidget):
                child.setFocusPolicy(Qt.NoFocus)
            return
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.pending = []
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.poll)
        self.clock.start(125)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(7000)
        self.refresh()

    def refresh(self):
        if not self.demo and not self.pending:
            self.pending.append(self.worker.submit(inspect_devices))

    def poll(self):
        while self.pending and self.pending[0].done():
            job = self.pending.pop(0)
            try:
                data = job.result()
                if isinstance(data, dict):
                    self.display(data)
                else:
                    self.status.setText("Updated")
            except Exception as e:
                self.status.setText(trim(str(e), 98))

    def display(self, data):
        self.data = data
        for key, b, name, on in (
            ("wifi", self.wifi, "Wi-Fi", "enabled"),
            ("bluetooth", self.bt, "Bluetooth", "yes"),
        ):
            b.setEnabled(bool(data[key]))
            b.setProperty("on", data[key] == on)
            b.setText(
                name + ("  On" if data[key] == on else "  Off" if data[key] else "  —")
            )
            b.style().unpolish(b)
            b.style().polish(b)
        self.conn.setText(trim(data["network"], 42))
        self.conn.setToolTip(data["network"])
        self.netinfo.setText(
            trim("    ·    ".join(filter(None, [data["ip"], data["vpn"]])), 48)
        )
        self.dev.setText(
            trim(
                data["devices"]
                or (
                    "No connected devices"
                    if data["bluetooth"]
                    else "Adapter unavailable"
                ),
                45,
            )
        )
        self.dev.setToolTip(data["devices"])
        for k, (slider, val, delay) in self.sliders.items():
            n = data[k]
            slider.setEnabled(n is not None)
            if not slider.isSliderDown() and not delay.isActive():
                slider.blockSignals(True)
                slider.setValue(n or 0)
                slider.blockSignals(False)
                val.setText("—" if n is None else f"{n}%")
        self.mute.setText("Unmute" if data["mute"] else "Mute")
        self.mute.setEnabled(data["volume"] is not None)
        self.mic.setText("Mic  ·  " + data["mic"])
        self.mic.setEnabled(data["mic"] != "Unavailable")
        self.batt.setText("Battery    " + data["battery"])

    def command(self, *args):
        if self.demo:
            return
        self.status.setText("Updating…")
        self.pending.extend(
            [self.worker.submit(call, *args), self.worker.submit(inspect_devices)]
        )

    def radio(self, k):
        if not self.data.get(k):
            return
        on = self.data[k] in ("enabled", "yes")
        if (
            on
            and QMessageBox.question(
                self,
                "Turn off " + k + "?",
                "This disconnects devices using this radio. Continue?",
            )
            != QMessageBox.Yes
        ):
            return
        self.command(
            *(("nmcli", "radio", "wifi") if k == "wifi" else ("bluetoothctl", "power")),
            "off" if on else "on",
        )

    def set_level(self, key, value):
        if key == "volume":
            self.command(
                "wpctl",
                "set-volume",
                "-l",
                "1",
                "@DEFAULT_AUDIO_SINK@",
                str(value) + "%",
            )
        else:
            self.command("brightnessctl", "-c", "backlight", "set", str(value) + "%")

    def launch(self, *args):
        if self.demo:
            return
        try:
            self.core.open_app(list(args))
            self.close()
        except OSError as e:
            self.status.setText(str(e))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if not self.demo:
            self.clock.stop()
            self.timer.stop()
            if self.meters:
                self.meters.close()
            self.worker.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(event)


def run(core):
    app = QApplication(["tide-control"])
    app.setDesktopFileName("tide-control")
    win = Controls(core, core.state())
    win.show()
    app.exec()


class Switch(QCheckBox):
    """A native checkbox with a keyboard-accessible switch indicator."""

    def __init__(self, title, flag, window):
        super().__init__(title)
        self.setChecked(window.s["flags"][flag])
        self.setAccessibleName(title)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(34)
        self.setMinimumWidth(max(165, self.fontMetrics().horizontalAdvance(title) + 78))
        self.toggled.connect(lambda checked: window.s["flags"].update({flag: checked}))
        self.window_ref = window

    def hitButton(self, p):
        return self.rect().contains(p)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        active = self.isChecked()
        accent = QColor("#" + palette(self.window_ref.s)["accent"])
        if self.hasFocus():
            p.setPen(accent)
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 6, 6)
            p.setPen(Qt.NoPen)
        top = (self.height() - 20) / 2
        p.setBrush(accent if active else QColor("#44555e"))
        p.drawRoundedRect(QRectF(5, top, 35, 20), 10, 10)
        p.setBrush(QColor("#0c1a1c") if active else QColor("#d4e0e2"))
        p.drawEllipse(QRectF(23 if active else 8, top + 3, 14, 14))
        p.setPen(QColor("#e7f2f3" if active else "#aebfc3"))
        p.drawText(
            self.rect().adjusted(50, 0, -2, 0),
            Qt.AlignVCenter | Qt.AlignLeft,
            self.text(),
        )


def editor(win, v):
    win.switches = {}

    def make(key, text=None):
        w = Switch(text or key, key, win)
        win.switches[key] = w
        return w

    v.setSpacing(10)
    v.addLayout(
        row(
            make("Show panel", "Show panel"),
            None,
            button("Preview desktop", lambda: preview(win)),
            button("Reset switches", lambda: reset(win)),
        )
    )
    titles = [
        "01   /   LEFT     ·     WORKSPACES",
        "02   /   APPS, TIME & MONITORING",
        "03   /   RIGHT     ·     CONNECTIONS",
        "04   /   WINDOW BEHAVIOR",
    ]
    captions = {
        "Keep 1–5": "Always show 1–5",
        "Extra desktops": "Dynamic 6–10",
        "Media title": "Media player",
        "Show resources": "CPU & RAM",
        "Resource buttons": "Monitor buttons",
        "Show tray": "System tray",
        "Mouse controls": "Super + drag",
        "Swipe desktops": "Trackpad swipe",
        "Resize edges": "Drag borders",
        "Float new apps": "Float new apps",
    }
    for i, (_, group) in enumerate(d.PANEL_GROUPS):
        card = QFrame()
        card.setObjectName("panelGroup")
        card.setStyleSheet(
            "QFrame#panelGroup{border:1px solid #2d4148;border-radius:12px;background:#152228;}"
        )
        grid = QGridLayout(card)
        grid.setHorizontalSpacing(5)
        grid.setVerticalSpacing(1)
        grid.setContentsMargins(12, 10, 12, 9)
        grid.addWidget(label(titles[i], "section"), 0, 0, 1, 4)
        for j, k in enumerate(group):
            w = make(k, captions.get(k))
            w.setMinimumWidth(max(w.minimumWidth(), 168))
            grid.addWidget(w, 1 + j // 4, j % 4)
        for j in range(4):
            grid.setColumnStretch(j, 1)
        v.addWidget(card)
    hint = label(
        "Turn off Float new apps for automatic tiling. Super + V toggles the focused window.",
        "note",
    )
    hint.setWordWrap(True)
    v.addWidget(hint)
    v.addSpacing(5)
    v.addWidget(
        label(
            "Super + F6   Quick settings      F7   Panel      F8   Window mode      F9   Monitor     ·     Hold Super",
            "note",
        )
    )
    v.addStretch()


def reset(win):
    flags = d.defaults()["flags"]
    for k, w in win.switches.items():
        w.setChecked(flags[k])


def preview(win):
    win.desktop = Desktop(win.core, win.s)
    win.desktop.showFullScreen()


# Deliberately isolated preview data. No live readout or command uses these values.
EXAMPLE = dict(
    wifi="enabled",
    network="Studio Wi-Fi",
    ip="192.0.2.42/24",
    vpn="No VPN active",
    bluetooth="yes",
    devices="Studio headphones",
    volume=58,
    mute=False,
    mic="On",
    brightness=68,
    battery="82%   ·   Discharging",
)


class Desktop(QWidget):
    """Preview pending layout choices without opening a Wayland session."""

    def __init__(self, core, s):
        super().__init__()
        self.s = s
        self.bar = d.panel_config(s)
        self.pal = palette(s)
        self.setWindowTitle("TIDE Desktop preview")
        self.image = QPixmap(str(core.wall(self.pal["wall"])))
        self.show_controls = s["flags"]["Quick settings"] and s["flags"]["Show panel"]
        self.controls = Controls(core, s, EXAMPLE, self)
        self.controls.adjustSize()
        self.controls.setVisible(self.show_controls)
        self.setFocusPolicy(Qt.StrongFocus)

    def resizeEvent(self, event):
        self.controls.move(
            self.width() - self.controls.width() - 15,
            64
            if self.bar["position"] == "top"
            else self.height() - self.controls.height() - 64,
        )
        super().resizeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        elif event.key() == Qt.Key_Space:
            self.controls.setVisible(not self.controls.isVisible())

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.close()
        else:
            self.controls.setVisible(not self.controls.isVisible())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#" + self.pal["base"]))
        if not self.image.isNull():
            fit = self.s["choices"]["Wallpaper fit"]
            if fit == "tile":
                p.drawTiledPixmap(self.rect(), self.image)
            else:
                size = (
                    self.image.size()
                    if fit == "center"
                    else self.image.size().scaled(
                        self.size(),
                        {
                            "fit": Qt.KeepAspectRatio,
                            "stretch": Qt.IgnoreAspectRatio,
                        }.get(fit, Qt.KeepAspectRatioByExpanding),
                    )
                )
                target = self.rect()
                target.setSize(size)
                target.moveCenter(self.rect().center())
                p.drawPixmap(target, self.image)
        base = QColor("#" + self.pal["base"])
        accent = QColor("#" + self.pal["accent"])
        ink = QColor("#" + self.pal["text"])
        base.setAlphaF(self.s["sliders"]["Panel opacity %"] / 100)

        def pill(x, y, w, h, color, r):
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(x, y, w, h), r, r)

        def text(x, y, w, h, txt, color, sz=15, mono=True):
            font = QFont("JetBrainsMono Nerd Font" if mono else "DejaVu Sans")
            font.setPixelSize(sz)
            font.setWeight(QFont.DemiBold)
            p.setFont(font)
            p.setPen(color)
            p.drawText(QRectF(x, y, w, h), Qt.AlignCenter, txt)

        f = self.s["flags"]
        top = self.bar["position"] == "top"
        if f["Show panel"]:
            factor = min(1.35, self.width() / 1590)
            p.save()
            p.scale(factor, factor)
            width = self.width() / factor
            y = 9 if top else self.height() / factor - 49
            items = {
                "custom/tide": [("≋ TIDE", 81, accent)],
                "hyprland/workspaces": [
                    (str(i), 33, ink)
                    for i in ([1, 2, 3, 4, 5] if f["Keep 1–5"] else [1, 2, 4])
                    + ([7] if f["Extra desktops"] else [])
                ],
                "wlr/taskbar": [
                    ("", 34, QColor("#ffaa60")),
                    ("", 34, accent),
                    ("", 34, QColor("#83caff")),
                    ("", 34, QColor("#cbb0ff")),
                ],
                "clock": [],
                "mpris": [("  Evening ride", 152, accent)],
                "cpu": [("CPU 12%", 77, ink)],
                "memory": [("RAM 35%", 77, ink)],
                "network": [("  92%", 74, ink)],
                "bluetooth": [(" 1", 49, accent)],
                "pulseaudio": [("  58%", 78, ink)],
                "backlight": [("󰃠 68%", 70, ink)],
                "battery": [("  82%", 78, ink)],
                "tray": [("", 33, ink)],
                "custom/controls": [("", 36, accent)],
                "custom/power": [("⏻", 36, accent)],
            }
            if f["Date"]:
                items["clock"].append(("Thu 31 Dec", 110, ink))
            if f["Clock"]:
                items["clock"].append(
                    (
                        "19:24" if self.s["choices"]["Clock"] == "24h" else "07:24 PM",
                        89,
                        ink,
                    )
                )
            groups = [
                [i for mod in self.bar["modules-" + pos] for i in items[mod]]
                for pos in ("left", "center", "right")
            ]
            span = [sum(i[1] for i in g) + 24 if g else 0 for g in groups]
            room = max(width, 2 * max(span[0], span[2]) + span[1] + 60)
            if room > width:
                p.scale(width / room, width / room)
                y = y * room / width if top else (y + 49) * room / width - 49
                width = room
            for pos in ("left", "center", "right"):
                group = [i for mod in self.bar["modules-" + pos] for i in items[mod]]
                if not group:
                    continue
                w = sum(i[1] for i in group) + 24
                x = {"left": 12, "right": width - w - 12, "center": (width - w) / 2}[
                    pos
                ]
                pill(x, y, w, 40, base, 20)
                x += 12
                for val, span, color in group:
                    if val == "2":
                        pill(x + 1, y + 6, span - 2, 28, accent, 14)
                        color = QColor("#" + self.pal["base"])
                    if val == "":
                        pill(x + 1, y + 5, span - 2, 30, QColor("#36ffffff"), 9)
                    text(
                        x,
                        y,
                        span,
                        40,
                        val,
                        color,
                        18 if len(val) == 1 and not val.isnumeric() else 15,
                    )
                    x += span
            p.restore()
        hint = (
            "TIDE   /   PREVIEW     ·     Space   Quick settings     ·     Esc   Close"
        )
        y = self.height() - 51 if top else 16
        pill(16, y, 465, 34, base, 17)
        text(16, y, 465, 34, hint, ink, 12, False)
