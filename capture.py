"""Explicit screenshots only. Region cancel never writes a file or clipboard."""

from datetime import datetime
from pathlib import Path
import re
import shutil
import signal
import subprocess as sp
import tempfile
from uuid import uuid4


def region():
    proc = sp.run(["slurp"], capture_output=True, text=True)
    geometry = proc.stdout.strip()
    if proc.returncode or not geometry:
        return None
    if not re.fullmatch(r"-?\d+,-?\d+ \d+x\d+", geometry):
        raise ValueError("Unexpected selection")
    return geometry


def window(core):
    import json

    active = json.loads(core.control("-j", "activewindow"))
    if not active:
        raise ValueError("No focused window")
    x, y = active["at"]
    w, h = active["size"]
    return f"{int(x)},{int(y)} {int(w)}x{int(h)}"


def grab(box=None):
    data = sp.check_output(["grim", *(["-g", box] if box else []), "-"], timeout=20)
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid screenshot")
    return data


def directory(kind):
    root = Path.home() / ("Pictures" if kind == "PICTURES" else "Videos")
    if shutil.which("xdg-user-dir"):
        out = sp.run(["xdg-user-dir", kind], capture_output=True, text=True, timeout=3)
        folder = Path(out.stdout.strip())
        if not out.returncode and folder.is_absolute() and folder != Path.home():
            root = folder
    path = root / ("Screenshots" if kind == "PICTURES" else "Screencasts")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def filename():
    return datetime.now().strftime("TIDE-%Y%m%d-%H%M%S-") + uuid4().hex[:6]


def save(data):
    folder = directory("PICTURES")
    with tempfile.NamedTemporaryFile(
        prefix=filename() + "-", suffix=".png", dir=folder, delete=False
    ) as f:
        f.write(data)
    if shutil.which("notify-send"):
        sp.run(["notify-send", "TIDE · Screenshot saved", Path(f.name).name])
    return Path(f.name)


def copy(data, mime="image/png"):
    sp.run(["wl-copy", "--type", mime], input=data, check=True)


def edit(data, s):
    from PySide6.QtCore import Qt, QRect, QByteArray, QBuffer, QIODevice
    from PySide6.QtGui import QPixmap, QPainter, QPen, QColor
    from PySide6.QtWidgets import (
        QApplication,
        QLabel,
        QWidget,
        QVBoxLayout,
        QMessageBox,
    )
    from studio import button, row, stylesheet

    class Markup(QLabel):
        def __init__(self):
            super().__init__()
            self.pic = QPixmap()
            if not self.pic.loadFromData(data):
                raise ValueError("PNG decode failed")
            self.stack = []
            self.start = None
            self.black = False
            self.setScaledContents(True)
            self.setPixmap(self.pic)
            self.setFixedSize(
                self.pic.size().scaled(
                    app.primaryScreen().availableSize() * 0.76, Qt.KeepAspectRatio
                )
            )

        def point(self, e):
            p = e.position().toPoint()
            p.setX(round(p.x() * self.pic.width() / self.width()))
            p.setY(round(p.y() * self.pic.height() / self.height()))
            return p

        def mousePressEvent(self, e):
            self.start = self.point(e)

        def mouseMoveEvent(self, e):
            if self.start is not None:
                self.setPixmap(self.draw(e))

        def draw(self, e):
            pix = self.pic.copy()
            painter = QPainter(pix)
            rect = QRect(self.start, self.point(e)).normalized()
            if self.black == "arrow":
                import math

                painter.setPen(QPen(QColor("#ff6647"), 5))
                tip = self.point(e)
                painter.drawLine(self.start, tip)
                angle = math.atan2(self.start.y() - tip.y(), self.start.x() - tip.x())
                for a in (angle - 0.5, angle + 0.5):
                    painter.drawLine(
                        tip.x(),
                        tip.y(),
                        round(tip.x() + 25 * math.cos(a)),
                        round(tip.y() + 25 * math.sin(a)),
                    )
            elif self.black == "tint":
                painter.fillRect(rect, QColor("#70ffe879"))
            elif self.black:
                painter.fillRect(rect, Qt.black)
            else:
                painter.setPen(QPen(QColor("#ff6647"), 5))
                painter.drawRect(rect)
            painter.end()
            return pix

        def mouseReleaseEvent(self, e):
            if self.start is None:
                return
            self.stack = (self.stack + [self.pic])[-6:]
            self.pic = self.draw(e)
            self.setPixmap(self.pic)
            self.start = None

        def undo(self):
            if self.stack:
                self.pic = self.stack.pop()
                self.setPixmap(self.pic)

        def finish(self, fn):
            try:
                buf = QByteArray()
                file = QBuffer(buf)
                file.open(QIODevice.WriteOnly)
                if not self.pic.save(file, "PNG"):
                    raise ValueError("PNG encode failed")
                fn(bytes(buf))
                ui.close()
            except Exception as e:
                QMessageBox.warning(ui, "Capture", str(e))

    app = QApplication(["tide-markup"])
    ui = QWidget()
    ui.setObjectName("surface")
    ui.setStyleSheet(stylesheet("#" + s["themes"][s["theme"]]["accent"]))
    ui.setWindowTitle("TIDE  /  Drag a rectangle to highlight or redact")
    v = QVBoxLayout(ui)
    image = Markup()
    v.addWidget(image, alignment=Qt.AlignCenter)
    v.addLayout(
        row(
            button("Highlight", lambda: setattr(image, "black", False)),
            button("Arrow", lambda: setattr(image, "black", "arrow")),
            button("Tint", lambda: setattr(image, "black", "tint")),
            button("Redact", lambda: setattr(image, "black", True)),
            button("Undo", image.undo),
            button("Copy", lambda: image.finish(copy)),
            button("Save", lambda: image.finish(save), "main"),
        )
    )
    ui.show()
    app.exec()


def record(box, audio=None):
    from PySide6.QtWidgets import QApplication, QPushButton
    from PySide6.QtCore import QTimer

    dest = directory("VIDEOS") / (filename() + ".mkv")
    app = QApplication(["tide-recording"])
    app.setDesktopFileName("tide-recording")
    btn = QPushButton("   ●   Recording region   ·   Stop and save   ")
    btn.setStyleSheet("background:#381824;color:#ffd5de;padding:14px;font-size:16px")
    btn.setWindowTitle("TIDE · Recording")
    proc = sp.Popen(
        [
            "wf-recorder",
            *(["--audio=" + audio] if audio else []),
            "-g",
            box,
            "-f",
            str(dest),
        ]
    )
    btn.clicked.connect(btn.close)
    timer = QTimer(btn)
    timer.timeout.connect(lambda: btn.close() if proc.poll() is not None else None)
    timer.start(500)
    btn.show()
    try:
        app.exec()
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            try:
                proc.wait(15)
            except sp.TimeoutExpired:
                proc.terminate()
                proc.wait()
    if (
        proc.returncode not in (0, -signal.SIGINT)
        or not dest.exists()
        or not dest.stat().st_size
    ):
        raise ValueError(
            "Recording failed. Check wf-recorder and the selected display."
        )
    if shutil.which("notify-send"):
        sp.run(["notify-send", "TIDE · Recording saved", dest.name])


def run(core, s, action):
    if action == "full":
        return save(grab())
    if action == "shot":
        box = region()
        return save(grab(box)) if box else None
    enabled = s["plus"]["enabled"]
    actions = [
        "Region · mark up",
        "Region · save",
        "Window · save visible area",
        "All displays · save",
        "Region · pin",
        "Region · copy",
    ]
    if enabled["ocr"]:
        actions.append("Region · copy text")
    if enabled["record"]:
        actions.append("Region · record video")
        actions.extend(
            [
                "Region · video with microphone",
                "Region · video with desktop sound",
                "Region · save after 5 seconds",
            ]
        )
    choice = core.menu("Capture", actions)
    if choice not in actions:
        return
    if choice == "Region · pin":
        return core.main(["snip"])
    if choice == "All displays · save":
        return save(grab())
    if choice.startswith("Window"):
        return save(grab(window(core)))
    box = region()
    if not box:
        return
    if "video with" in choice:
        mic = choice.endswith("microphone")
        source = sp.check_output(
            ["pactl", "get-default-source" if mic else "get-default-sink"],
            text=True,
            timeout=5,
        ).strip()
        if not source:
            raise ValueError("No audio device")
        return record(box, source if mic else source + ".monitor")
    if choice.endswith("after 5 seconds"):
        import time

        time.sleep(5)
        return save(grab(box))
    if choice.endswith("record video"):
        return record(box)
    data = grab(box)
    if choice.endswith("mark up"):
        return edit(data, s)
    if choice.endswith("copy text"):
        result = sp.check_output(
            ["tesseract", "stdin", "stdout"], input=data, timeout=45
        )
        if not result.strip():
            raise ValueError("No text detected")
        return copy(result, "text/plain")
    if choice.endswith("copy"):
        return copy(data)
    return save(data)
