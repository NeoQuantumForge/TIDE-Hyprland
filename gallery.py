"""TIDE wallpaper carousel. Qt previews, per-profile selection, local favorites."""

import json
import re
from random import choice
from collections import OrderedDict
from PySide6.QtCore import Qt, QTimer, QRectF, QSize, QLockFile
from PySide6.QtGui import (
    QColor,
    QImage,
    QImageReader,
    QPainter,
    QPen,
    QFont,
    QPainterPath,
    QLinearGradient,
)
from PySide6.QtWidgets import QApplication, QDialog
import atlas


def preview(core, name, width):
    if name in atlas.INDEX:
        return atlas.paint(name, width)
    path = core.HERE / (name + ".webp") if name in atlas.EXTRA else core.wall(name)
    reader = QImageReader(str(path))
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 40_000_000:
        return QImage()
    if size.width() > width:
        reader.setScaledSize(
            QSize(width, max(1, round(size.height() * width / size.width())))
        )
    return reader.read()


def inventory(core):
    # Interleave the prints so adjacent selections explore different styles.
    entries = {**atlas.BASE, **atlas.EXTRA}
    for i in range(6):
        for name, (group, n) in atlas.INDEX.items():
            if i == n:
                entries[name] = group
    for item in sorted((core.ROOT / "images").glob("*.png")):
        if re.fullmatch("[0-9a-f]{64}", item.stem) and item.is_file():
            entries[item.stem] = "Imported"
    return entries


class Carousel(QDialog):
    def __init__(self, core, s, studio=False):
        super().__init__()
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setWindowTitle("TIDE  /  Wallpaper carousel")
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.core = core
        self.studio = studio
        self.version = core.LIVE.resolve()
        self.s = s
        self.profile = s["theme"]
        self.original = self.saved = self.selected = s["themes"][self.profile]["wall"]
        self.accent = QColor("#" + s["themes"][self.profile]["accent"])
        self.all = inventory(core)
        self.favpath = core.ROOT / "favorites.json"
        try:
            data = json.loads(self.favpath.read_text())
            self.stars = (
                {n for n in data if isinstance(n, str) and n in self.all}
                if isinstance(data, list)
                else set()
            )
        except (OSError, ValueError):
            self.stars = set()
        self.groups = ["All", *sorted(set(self.all.values())), "Favorites"]
        self.group = "All"
        self.items = list(self.all)
        self.clean = False
        self.message = ""
        self.targets = []
        self.last_mouse = None
        self.wheel_delta = 0
        self.thumb = {}
        self.cache = OrderedDict()
        self.queue = []
        self.preload = QTimer(self)
        self.preload.setSingleShot(True)
        self.preload.timeout.connect(self.build_next)
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.timeout.connect(self.persist)
        self.resize(1280, 720)
        self.select(self.original if self.original in self.items else self.items[0])

    def select(self, name, hover=False):
        # Keep the strip still under the pointer, otherwise the next mouse
        # event would land on a different card after each forced recenter.
        if not hover:
            self.anchor = self.items.index(name)
        self.idle.stop()
        self.selected = name
        self.index = self.items.index(name)
        self.message = ""
        if name not in self.cache:
            self.cache[name] = preview(
                self.core, name, min(2560, max(1280, self.screen().size().width()))
            )
            if len(self.cache) > 4:
                self.cache.popitem(last=False)
        self.cache.move_to_end(name)
        self.image = self.cache[name]
        if self.image.isNull():
            self.message = "Image unavailable   ·   Choose another"
        else:
            self.thumb[name] = self.image.scaledToWidth(456, Qt.SmoothTransformation)
            if not self.studio and self.saved != name:
                self.idle.start(700)
        self.queue = [
            key
            for n in range(1, 10)
            for offset in (n, -n)
            if (key := self.items[(self.anchor + offset) % len(self.items)])
            not in self.thumb
        ]
        self.preload.start(5)
        title = name if self.all[name] != "Imported" else "Imported " + name[:8]
        self.setAccessibleName(
            f"{title}, {self.all[name]}, {self.index + 1} of {len(self.items)}"
        )
        self.update()

    def at(self, step):
        return self.items[(self.index + step) % len(self.items)]

    def move_by(self, step):
        self.select(self.at(step))

    def build_next(self):
        while self.queue:
            name = self.queue.pop(0)
            if name not in self.thumb:
                self.thumb[name] = preview(self.core, name, 376)
                self.update()
                self.preload.start(2)
                break

    def group_by(self, group):
        subset = [
            n
            for n, c in self.all.items()
            if group == "All"
            or c == group
            or (group == "Favorites" and n in self.stars)
        ]
        if not subset:
            self.message = "Press F to add a favorite"
            self.update()
            return
        self.group = group
        self.items = subset
        self.select(self.selected if self.selected in subset else subset[0])

    def cycle_group(self, direction):
        groups = [x for x in self.groups if self.stars or x != "Favorites"]
        self.group_by(groups[(groups.index(self.group) + direction) % len(groups)])

    def favorite(self):
        updated = self.stars ^ {self.selected}
        try:
            self.core.ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.core.atomic(self.favpath, json.dumps(sorted(updated)))
        except OSError:
            self.message = "Could not save favorites"
            self.update()
            return
        self.stars = updated
        if self.group == "Favorites":
            self.group_by("Favorites" if self.stars else "All")
        self.update()

    def persist(self):
        self.idle.stop()
        if self.studio or self.saved == self.selected:
            return True
        if self.image.isNull():
            return False
        profile = self.s["themes"][self.profile]
        profile["wall"] = self.selected
        try:
            self.version = self.core.apply(self.s, self.version, refresh=False)
            self.saved = self.selected
            self.message = ""
        except Exception as e:
            profile["wall"] = self.saved
            self.message = str(e).splitlines()[0][:88] or "Could not save"
            self.update()
            return False
        self.update()
        return True

    def accept(self):
        if not self.image.isNull() and self.persist():
            super().accept()

    def reject(self):
        self.idle.stop()
        if not self.studio and self.saved != self.original:
            self.group_by("All")
            if self.original in self.items:
                self.select(self.original)
                if not self.persist() and self.version == self.core.LIVE.resolve():
                    return
        super().reject()

    def done(self, result):
        self.preload.stop()
        self.idle.stop()
        super().done(result)

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key_Escape:
            self.reject()
        elif k in (Qt.Key_Enter, Qt.Key_Return):
            self.accept()
        elif k in (Qt.Key_Left, Qt.Key_H):
            self.move_by(-1)
        elif k in (Qt.Key_Right, Qt.Key_L):
            self.move_by(1)
        elif k in (Qt.Key_Down, Qt.Key_PageDown):
            self.cycle_group(1)
        elif k in (Qt.Key_Up, Qt.Key_PageUp):
            self.cycle_group(-1)
        elif k == Qt.Key_Home:
            self.select(self.items[0])
        elif k == Qt.Key_End:
            self.select(self.items[-1])
        elif k == Qt.Key_F:
            self.favorite()
        elif k == Qt.Key_G:
            self.group_by("All" if self.group == "Favorites" else "Favorites")
        elif k == Qt.Key_A:
            self.group_by("All")
        elif k == Qt.Key_R and len(self.items) > 1:
            self.select(choice([n for n in self.items if n != self.selected]))
        elif k == Qt.Key_Space:
            self.clean = not self.clean
            self.update()
        else:
            super().keyPressEvent(e)

    def wheelEvent(self, e):
        delta = e.angleDelta()
        self.wheel_delta += delta.y() or -delta.x()
        while abs(self.wheel_delta) >= 120:
            step = 1 if self.wheel_delta < 0 else -1
            self.move_by(step)
            self.wheel_delta += 120 * step
        e.accept()

    def hit(self, pos):
        return next(
            (name for box, name in reversed(self.targets) if box.contains(pos)), None
        )

    def mouseMoveEvent(self, e):
        pos = e.position()
        if (
            self.last_mouse is not None
            and (pos - self.last_mouse).manhattanLength() < 3
        ):
            return
        self.last_mouse = pos
        hit = self.hit(pos)
        self.setCursor(Qt.PointingHandCursor if hit else Qt.ArrowCursor)
        if hit in self.all and hit != self.selected:
            self.select(hit, hover=True)

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.reject()
            return
        if e.button() != Qt.LeftButton:
            return
        hit = self.hit(e.position())
        if hit == "*":
            self.favorite()
        elif hit == "+":
            self.cycle_group(1)
        elif hit == "-":
            self.cycle_group(-1)
        elif hit == "?":
            self.group_by("All" if self.group == "Favorites" else "Favorites")
        elif hit in self.all and hit != self.selected:
            self.select(hit)
        else:
            self.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        try:
            self.draw(p)
        finally:
            p.end()

    def draw(self, p):
        w, h = self.width(), self.height()
        center = w / 2
        self.targets = []
        bg = QColor("#091019")
        p.fillRect(self.rect(), bg)

        def cover(rect, image, mode="fill"):
            if image.isNull():
                return
            iw, ih = image.width(), image.height()
            rx, ry = rect.width() / iw, rect.height() / ih
            f = min(rx, ry) if mode == "fit" else max(rx, ry)
            if mode == "stretch":
                dest = rect
            else:
                dest = QRectF(0, 0, iw * f, ih * f)
                dest.moveCenter(rect.center())
            p.save()
            p.setClipRect(rect, Qt.IntersectClip)
            p.drawImage(dest, image)
            p.restore()

        fit = self.s["choices"]["Wallpaper fit"]
        if fit in ("tile", "center") and not self.image.isNull():
            # Match the native dimensions for these two modes.
            if self.selected in atlas.INDEX:
                sz = QSize(3840, 2160)
            else:
                path = (
                    self.core.HERE / (self.selected + ".webp")
                    if self.selected in atlas.EXTRA
                    else self.core.wall(self.selected)
                )
                sz = QImageReader(str(path)).size()
            if sz.isValid() and min(sz.width(), sz.height()) > 0:
                if fit == "tile":
                    from PySide6.QtGui import QPixmap

                    p.drawTiledPixmap(
                        self.rect(), QPixmap.fromImage(self.image.scaled(sz))
                    )
                else:
                    box = QRectF(0, 0, sz.width(), sz.height())
                    box.moveCenter(self.rect().center())
                    cover(box, self.image)
        else:
            cover(QRectF(self.rect()), self.image, fit)
        if self.clean and not self.message:
            return

        def text(rect, content, size=14, color="#f7fcff", bold=False):
            font = QFont("DejaVu Sans")
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(color))
            p.drawText(rect, Qt.AlignCenter, content)

        def pill(rect, color=QColor(8, 16, 24, 221), radius=19):
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(rect, radius, radius)

        def target(rect, key):
            self.targets.append((rect, key))

        shade = QLinearGradient(0, 0, 0, h)
        for pos, a in [(0, 65), (0.28, 0), (0.64, 15), (1, 110)]:
            shade.setColorAt(pos, QColor(4, 12, 22, a))
        p.fillRect(self.rect(), shade)
        box = QRectF(center - 149, 26, 298, 42)
        pill(box)
        text(box.adjusted(39, 0, -83, 0), self.group, 14, "white", True)
        for offset, sign, key in [
            (0, "‹", "-"),
            (210, "›", "+"),
            (252, "★" if self.group == "Favorites" else "☆", "?"),
        ]:
            b = QRectF(box.x() + offset, 26, 42, 42)
            text(b, sign, 22, self.accent)
            target(b, key)
        scale = min(1.2, max(0.64, min(w / 1410, h / 830)))
        mid = h * 0.54
        n = len(self.items)
        limit = min(9, n // 2)

        def side(j):
            return (138 - 8 * min(6, j), 218 - 17 * min(7, j))

        left = center - 76 * scale
        right = center + 76 * scale
        slots = [(0, QRectF(left, mid - 122 * scale, 152 * scale, 244 * scale))]
        for j in range(1, limit + 1):
            cw, ch = side(j)
            cw *= scale
            ch *= scale
            left -= cw + 7 * scale
            right += 7 * scale
            if 2 * j != n:
                slots.append((-j, QRectF(left, mid - ch / 2, cw, ch)))
            slots.append((j, QRectF(right, mid - ch / 2, cw, ch)))
            right += cw
        for step, rect in reversed(slots):
            if rect.right() < 0 or rect.left() > w:
                continue
            name = self.items[(self.anchor + step) % len(self.items)]
            active = name == self.selected
            if active and step:
                rect = QRectF(rect.left(), mid - 122 * scale, rect.width(), 244 * scale)
            pic = self.thumb.get(name)
            pill(rect.translated(0, 5), QColor(0, 0, 0, 78), 9)
            path = QPainterPath()
            path.addRoundedRect(rect, 9, 9)
            p.save()
            p.setClipPath(path)
            p.fillRect(rect, bg)
            if pic is not None:
                cover(rect, pic)
            if not active:
                p.fillRect(rect, QColor(0, 6, 12, min(139, 23 + abs(step) * 14)))
            if name in self.stars:
                text(
                    QRectF(rect.left() + 4, rect.top() + 3, 27, 25), "★", 16, "#ffdf85"
                )
            p.restore()
            p.setBrush(Qt.NoBrush)
            p.setPen(
                QPen(
                    self.accent if active else QColor(255, 255, 255, 56),
                    3 if active else 1,
                )
            )
            p.drawPath(path)
            target(rect, name)
        title = (
            self.selected
            if self.all[self.selected] != "Imported"
            else "Imported " + self.selected[:8]
        )
        info = QRectF(center - 178, mid + 122 * scale + 18, 356, 62)
        pill(info, radius=15)
        text(info.adjusted(40, 5, -40, -29), title, 17, "white", True)
        text(
            info.adjusted(20, 31, -20, -5),
            f"{self.all[self.selected]}     /     {self.index + 1:02} of {n:02}",
            12,
            self.accent,
        )
        fav = QRectF(info.right() - 49, info.top() + 10, 40, 40)
        text(fav, "★" if self.selected in self.stars else "☆", 23, self.accent)
        target(fav, "*")
        hint = "← →   Browse      ↑ ↓   Genre      F   Star      G   Favorites      R   Shuffle      Space   Hide      Enter   Keep      Esc   Undo"
        if w < 840:
            hint = "← →  Browse    ↑ ↓  Genre    F  Star    Space  Hide    Enter  Keep    Esc  Undo"
        if self.message:
            hint = self.message
        footer = QRectF(center - min(w - 20, 850) / 2, h - 62, min(w - 20, 850), 36)
        pill(footer)
        text(footer, hint, 12 if w > 570 else 10)


def run(core):
    app = QApplication(["tide-gallery"])
    app.setDesktopFileName("tide-gallery")
    core.ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = QLockFile(str(core.ROOT / "gallery.lock"))
    if not lock.tryLock(0):
        return
    try:
        with core.exclusive():
            window = Carousel(core, core.state())
        window.showFullScreen()
        app.exec()
    finally:
        lock.unlock()
