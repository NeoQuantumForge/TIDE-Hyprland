"""Frameless, transient reference pictures. No image history written to disk."""

import subprocess
from pathlib import Path
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPainter, QImage, QImageReader, QPixmap
from PySide6.QtWidgets import QApplication, QWidget, QFileDialog, QMenu, QInputDialog


def read(path):
    source = Path(path)
    if not source.is_file() or source.stat().st_size > 64 * 1024**2:
        raise ValueError("Choose an image under 64 MiB.")
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if (
        bytes(reader.format()) not in (b"png", b"jpeg", b"webp", b"bmp", b"gif")
        or not size.isValid()
        or size.width() * size.height() > 40000000
    ):
        raise ValueError("Unsupported image or more than 40 megapixels.")
    return reader.read()


class Pin(QWidget):
    def __init__(self, image):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setWindowTitle("TIDE • Pin")
        self.setAttribute(Qt.WA_TranslucentBackground)
        if image.isNull():
            raise ValueError("No readable image found.")
        self.photo = QPixmap.fromImage(image)
        self.setMinimumSize(24, 24)
        self.fit()

    def fit(self):
        box = self.screen().availableSize()
        self.resize(
            self.photo.size().scaled(
                QSize(
                    min(self.photo.width(), int(box.width() * 0.55)),
                    min(self.photo.height(), int(box.height() * 0.65)),
                ),
                Qt.KeepAspectRatio,
            )
        )

    def scale_to(self, width):
        screen = self.screen().availableSize()
        ratio = self.photo.height() / self.photo.width()
        width = max(24, min(round(width), screen.width(), int(screen.height() / ratio)))
        self.resize(width, max(24, round(width * ratio)))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        target = self.photo.size().scaled(self.size(), Qt.KeepAspectRatio)
        rect = self.rect()
        rect.setSize(target)
        rect.moveCenter(self.rect().center())
        p.drawPixmap(rect, self.photo)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.windowHandle().startSystemMove()
        if event.button() == Qt.MiddleButton:
            self.close()

    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.pixelDelta().y()
        if delta:
            self.scale_to(self.width() * (1.1 if delta > 0 else 1 / 1.1))

    def precise(self):
        width, ok = QInputDialog.getInt(
            self,
            "Image size",
            "Width in pixels",
            self.width(),
            24,
            self.screen().availableSize().width(),
        )
        if ok:
            self.scale_to(width)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        for text, fn in [
            ("Set width…    W", self.precise),
            ("Fit    0", self.fit),
            ("Copy image    C", self.copy),
            ("Close    Esc", self.close),
        ]:
            menu.addAction(text, fn)
        menu.exec(event.globalPos())

    def copy(self):
        QApplication.clipboard().setPixmap(self.photo)

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key_Escape, Qt.Key_Q):
            self.close()
        elif key == Qt.Key_C:
            self.copy()
        elif key == Qt.Key_W:
            self.precise()
        elif key == Qt.Key_0:
            self.fit()
        elif key in (Qt.Key_Plus, Qt.Key_Equal):
            self.scale_to(self.width() * 1.1)
        elif key == Qt.Key_Minus:
            self.scale_to(self.width() / 1.1)


def run(action, args, core):
    ident = "tide-studio" if action == "pin" else "tide-pin"
    app = QApplication([ident])
    app.setDesktopFileName(ident)
    if action == "pin":
        filename = QFileDialog.getOpenFileName(
            None,
            "Pin a reference",
            str(Path.home()),
            "Images (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.PNG *.JPG *.JPEG *.WEBP)",
        )[0]
        if filename:
            core.open_app([core.BIN, "view", filename])
        return
    if action == "snip":
        region = subprocess.run(["slurp"], text=True, capture_output=True)
        if region.returncode or not region.stdout.strip():
            return
        image = QImage.fromData(
            subprocess.check_output(["grim", "-g", region.stdout.strip(), "-"])
        )
    elif action == "clipboard":
        # Wayland may withhold the Qt clipboard from a window without focus.
        formats = subprocess.check_output(
            ["wl-paste", "--list-types"], text=True, timeout=4
        ).splitlines()
        mime = next(
            (
                t
                for t in ("image/png", "image/jpeg", "image/webp", "image/bmp")
                if t in formats
            ),
            None,
        )
        if not mime:
            raise ValueError("Copy an image first.")
        image = QImage.fromData(
            subprocess.check_output(["wl-paste", "-n", "-t", mime], timeout=8)
        )
    else:
        image = read(args[0])
    win = Pin(image)
    win.show()
    app.exec()
