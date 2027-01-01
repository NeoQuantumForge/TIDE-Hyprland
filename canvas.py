"""Movable, resizable local dashboard with explicit layout persistence."""

import json
import time
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut, QColor
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QSizeGrip,
    QCalendarWidget,
    QMdiArea,
    QPlainTextEdit,
    QWidget,
    QVBoxLayout,
    QSpinBox,
    QMessageBox,
)
import monitor as m
import panel
import atlas
from studio import label, button, row, stylesheet

CLOCKS = {
    "Date",
    "Clock",
    "UTC",
    "Calendar",
    "Stopwatch",
    "Timer",
    "Notes",
    "Theme",
    "Shortcuts",
    "Favorites",
}
SYSTEM = {"Battery", "Volume", "Media", "Windows", "Workspace"}


def desktop(enabled):
    data = {}
    if "Battery" in enabled:
        battery = m.safe(psutil.sensors_battery)
        data["Battery"] = (
            m.percent(battery.percent) + ("  ·  AC" if battery.power_plugged else "")
            if battery
            else m.NA
        )
    if "Volume" in enabled:
        data["Volume"] = (
            panel.read("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@") or m.NA
        )
    if "Media" in enabled:
        data["Media"] = (
            panel.read("playerctl", "metadata", "--format", "{{artist}}  ·  {{title}}")
            or "No media"
        )
    for name, source in [("Windows", "clients"), ("Workspace", "activeworkspace")]:
        if name in enabled:
            try:
                value = json.loads(panel.read("hyprctl", "-j", source))
                data[name] = (
                    str(sum(bool(c.get("mapped")) for c in value))
                    if name == "Windows"
                    else str(value["name"])
                )
            except (KeyError, ValueError, TypeError):
                data[name] = m.NA
    return data


def metrics(data):
    ram = data["memory"]
    disk = data["disks"].get("/", {})
    links = data["links"]
    name = m.default_link(links)
    link = links.get(name, {})
    cpu = dict(m.details("cpu", data, None, "/"))
    counters = link.get("counters")
    return {
        "CPU": cpu["In use"],
        "Clock speed": cpu["Mean clock"],
        "Load": cpu["Load · 1/5/15 min"],
        "Temperature": cpu["Peak sensor"],
        "CPU cores": "   ".join(
            f"{i + 1}   {m.percent(v)}" for i, v in enumerate(data["cores"])
        )
        or m.NA,
        "Memory": m.percent(data["ram"]),
        "Free RAM": m.size(getattr(ram, "available", None)),
        "Swap": m.percent(getattr(data["swap"], "percent", None)),
        "Uptime": duration(data["uptime"]) if data["uptime"] is not None else m.NA,
        "Download": m.speed(link.get("rx")),
        "Upload": m.speed(link.get("tx")),
        "Interface": name or "Offline",
        "Traffic": m.size(counters.bytes_recv + counters.bytes_sent)
        if counters
        else m.NA,
        "Disk space": m.size(disk.get("avail")) + " free",
        "Disk read": m.speed(disk.get("read")),
        "Disk write": m.speed(disk.get("write")),
        "Processes": "\n".join(
            f"{t[0]}  ·  {m.size(t[3])}"
            for t in sorted(data["tasks"], key=lambda t: -t[3])[:6]
        )
        or m.NA,
    }


def duration(seconds):
    hours, rem = divmod(max(0, int(seconds)), 3600)
    return f"{hours:02}:{rem // 60:02}:{rem % 60:02}"


class Handle(QLabel):
    def __init__(self, name):
        super().__init__("⠿   " + name.upper())
        self.setObjectName("section")
        self.setCursor(Qt.OpenHandCursor)
        self.anchor = None

    def mousePressEvent(self, e):
        self.anchor = e.globalPosition().toPoint() - self.frame.pos()

    def mouseReleaseEvent(self, e):
        self.anchor = None

    def mouseMoveEvent(self, e):
        if self.anchor is None:
            return
        point = e.globalPosition().toPoint() - self.anchor
        self.frame.move(max(0, point.x()), max(0, point.y()))


class Canvas(QWidget):
    def __init__(self, core, s):
        super().__init__()
        self.core = core
        self.s = s
        self.setObjectName("surface")
        self.setStyleSheet(
            stylesheet("#" + s["themes"][s["theme"]]["accent"])
            + """
            QWidget#card {background:#152127;border:1px solid #304047;border-radius:12px;}
            QCalendarWidget QWidget {background:#152127;color:#d4eef7;}
            QCalendarWidget QMenu {background:#0b1216;}
            QCalendarWidget QToolButton {color:#d4eef7;background:#193038;}
            QMdiSubWindow {background:transparent;}
        """
        )
        self.setWindowTitle("TIDE  /  Canvas")
        self.resize(1100, 700)
        self.enabled = set(s["plus"]["widgets"])
        self.frames = {}
        self.fields = {}
        self.plots = {}
        self.start = None
        self.deadline = None
        self.feed = None
        self.worker = None
        self.job = None
        self.path = core.ROOT / "canvas.json"
        self.notes = core.ROOT / "notes.txt"
        self.saved = {}
        if self.path.is_file():
            try:
                self.saved = json.loads(self.path.read_text())
            except ValueError:
                pass
        v = QVBoxLayout(self)
        self.info = label("Drag a title or resize a corner", "note")
        v.addLayout(
            row(
                label("≋  CANVAS", "brand"),
                self.info,
                None,
                button("Tile", self.tile),
                button("Save layout", self.save, "main"),
                button("Close", self.close),
            )
        )
        self.area = QMdiArea()
        self.area.setBackground(QColor("#0b1216"))
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        v.addWidget(self.area)
        if not self.enabled:
            self.info.setText("Choose widgets in Studio → Extensions")
        for k in s["plus"]["widgets"]:
            tile = QWidget()
            tile.setObjectName("card")
            box = QVBoxLayout(tile)
            box.setContentsMargins(14, 13, 14, 8)
            handle = Handle(k)
            box.addWidget(handle)
            if k == "Notes":
                self.edit = QPlainTextEdit()
                self.edit.setPlaceholderText(
                    "Private local notes · click Save layout to keep"
                )
                if self.notes.is_file():
                    self.edit.setPlainText(self.notes.read_text())
                box.addWidget(self.edit)
            elif k == "Calendar":
                box.addWidget(QCalendarWidget())
            else:
                title = label("—")
                title.setWordWrap(True)
                title.setAlignment(Qt.AlignCenter)
                title.setStyleSheet(
                    "font-size:16px"
                    if k
                    in ("CPU cores", "Processes", "Shortcuts", "Favorites", "Media")
                    else "font-size:25px;font-weight:bold"
                )
                self.fields[k] = title
                box.addWidget(title, 1)
            if k in ("CPU", "Memory", "Download", "Upload"):
                plot = m.Plot("#" + s["themes"][s["theme"]]["accent"])
                plot.setMinimumHeight(70)
                plot.network = k in ("Download", "Upload")
                self.plots[k] = plot
                box.addWidget(plot)
            if k == "Timer":
                self.minutes = QSpinBox()
                self.minutes.setRange(1, 720)
                self.minutes.setValue(25)
                self.minutes.setSuffix(" min")
                box.addLayout(
                    row(
                        self.minutes,
                        button("Start", self.count),
                        button("Reset", self.reset_timer),
                    )
                )
            if k == "Stopwatch":
                box.addLayout(
                    row(
                        button(
                            "Start", lambda: setattr(self, "start", time.monotonic())
                        ),
                        button("Stop", lambda: setattr(self, "start", None)),
                    )
                )
            if k == "Media":
                box.addLayout(
                    row(
                        *(
                            button(
                                title,
                                lambda cmd=cmd: self.core.open_app(["playerctl", cmd]),
                            )
                            for title, cmd in [
                                ("Prev", "previous"),
                                ("Play", "play-pause"),
                                ("Next", "next"),
                            ]
                        )
                    )
                )
            tile.setWindowTitle(k)
            frame = self.area.addSubWindow(tile, Qt.SubWindow | Qt.FramelessWindowHint)
            handle.frame = frame
            box.addLayout(row(None, QSizeGrip(frame)))
            self.frames[k] = frame
            frame.setMinimumSize(225, 130)
            tile.show()
        self.update_fields(
            {
                "Theme": s["theme"],
                "Shortcuts": "\n".join(
                    c["key"] + "   " + c["name"] for c in s["combos"]
                ),
            }
        )
        if "Favorites" in self.enabled:
            try:
                stars = json.loads((core.ROOT / "favorites.json").read_text())
            except (OSError, ValueError):
                stars = []
            self.update_fields(
                {
                    "Favorites": "\n".join(
                        atlas.title(k) for k in stars[:10] if isinstance(k, str)
                    )
                    or "Press F in the gallery"
                }
            )
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.clock.start(1000)
        if self.enabled - SYSTEM - CLOCKS:
            self.feed = m.Feed(
                self,
                lambda data: self.measure(data) if data else None,
                True,
            )
            self.feed.interval = 5 if s["plus"]["mode"] == "Battery saver" else 2
        if self.enabled & SYSTEM:
            self.worker = ThreadPoolExecutor(max_workers=1)
        self.tick()
        QTimer.singleShot(0, self.restore)

    def measure(self, data):
        values = metrics(data)
        self.update_fields(values)
        link = data["links"].get(m.default_link(data["links"]), {})
        now = time.monotonic()
        for k, plot in self.plots.items():
            if k in ("CPU", "Memory"):
                try:
                    val = float(values[k].strip("% "))
                except ValueError:
                    val = None
            else:
                val = link.get("rx" if k == "Download" else "tx")
            plot.points = [pt for pt in plot.points if now - pt[0] < 60] + [
                (now, val, None)
            ]
            plot.update()

    def update_fields(self, data):
        for key, value in data.items():
            if key in self.fields:
                self.fields[key].setText(value)

    def reset_timer(self):
        self.deadline = None
        self.fields["Timer"].setText(duration(self.minutes.value() * 60))

    def count(self):
        self.deadline = time.monotonic() + 60 * self.minutes.value()

    def tick(self):
        now = datetime.now()
        stamp = time.monotonic()
        self.update_fields(
            {
                "Clock": now.strftime(
                    "%H:%M:%S" if self.s["choices"]["Clock"] == "24h" else "%I:%M:%S %p"
                ),
                "Date": now.strftime("%A  ·  %d %b"),
                "UTC": datetime.now(timezone.utc).strftime("%H:%M:%S"),
            }
        )
        if self.start is not None:
            self.update_fields({"Stopwatch": duration(stamp - self.start)})
        if self.deadline is not None:
            self.update_fields({"Timer": duration(self.deadline - stamp + 0.99)})
            if stamp >= self.deadline:
                self.deadline = None
                self.update_fields({"Timer": "Time is up"})
                QApplication.beep()
        elif "Timer" in self.fields and self.fields["Timer"].text() != "Time is up":
            self.update_fields({"Timer": duration(self.minutes.value() * 60)})
        if self.worker:
            if self.job and self.job.done():
                if not self.job.exception():
                    self.update_fields(self.job.result())
                self.job = None
            if not self.job:
                self.job = self.worker.submit(desktop, self.enabled)

    def tile(self):
        width = max(265, self.area.width() // (3 if len(self.frames) > 4 else 2) - 9)
        cols = max(1, self.area.width() // width)
        for i, frame in enumerate(self.frames.values()):
            frame.showNormal()
            frame.setGeometry(i % cols * width, i // cols * 285, width - 8, 277)

    def restore(self):
        self.tile()
        for key, frame in self.frames.items():
            box = self.saved.get(key)
            if (
                isinstance(box, list)
                and len(box) == 4
                and all(type(n) == int and 0 <= n <= 12000 for n in box)
            ):
                frame.setGeometry(*box)

    def save(self):
        try:
            self.saved.update(
                {
                    k: list(frame.geometry().getRect())
                    for k, frame in self.frames.items()
                }
            )
            self.core.atomic(self.path, json.dumps(self.saved))
            if "Notes" in self.enabled:
                self.core.atomic(self.notes, self.edit.toPlainText())
                self.edit.document().setModified(False)
            self.info.setText("Saved on this device")
        except OSError as exc:
            QMessageBox.warning(self, "Canvas", str(exc))

    def closeEvent(self, e):
        if "Notes" in self.enabled and self.edit.document().isModified():
            if (
                QMessageBox.question(self, "Notes", "Discard unsaved notes?")
                == QMessageBox.No
            ):
                e.ignore()
                return
        self.clock.stop()
        if self.feed:
            self.feed.close()
        if self.worker:
            self.worker.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(e)


def run(core, s):
    app = QApplication(["tide-canvas"])
    app.setDesktopFileName("tide-canvas")
    app.setStyleSheet(stylesheet("#" + s["themes"][s["theme"]]["accent"]))
    win = Canvas(core, s)
    QShortcut(QKeySequence("Escape"), win, activated=win.close)
    win.showMaximized()
    app.exec()
