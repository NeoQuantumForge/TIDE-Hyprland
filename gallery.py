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
    path = core.raw_wall(name)
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 60_000_000:
        return QImage()
    if size.width() > width:
        reader.setScaledSize(
            QSize(width, max(1, round(size.height() * width / size.width())))
        )
    return reader.read()


def inventory(core):
    entries = {k: atlas.group(k) for k in atlas.BUILTIN}
    for k in sorted(
        atlas.EXTERNAL,
        key=lambda k: (atlas.group(k).casefold(), atlas.title(k).casefold()),
    ):
        if atlas.external_path(k).is_file() and core.raw_wall(k).is_file():
            entries[k] = atlas.group(k)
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
        self.groups = list(dict.fromkeys(self.all.values()))
        self.group = self.all.get(self.original, self.groups[0])
        self.items = [k for k in self.all if self.all[k] == self.group]
        self.positions = {}
        self.clean = False
        self.message = ""
        self.targets = []
        self.last_mouse = None
        self.wheel_delta = 0
        self.thumb = OrderedDict()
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
        self.positions[self.group] = name
        self.message = ""
        while len(self.thumb) > 40:
            self.thumb.popitem(last=False)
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
            self.thumb[name] = self.image.scaled(
                456, 720, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            self.thumb.move_to_end(name)
            if not self.studio and self.saved != name:
                self.idle.start(700)
        self.queue = [
            key
            for n in range(1, min(len(self.items), 6))
            for offset in (n, -n)
            if (key := self.items[(self.anchor + offset) % len(self.items)])
            not in self.thumb
        ]
        self.preload.start(5)
        title = atlas.title(name)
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
        previous = self.positions.get(group)
        self.select(
            self.selected
            if self.selected in subset
            else previous
            if previous in subset
            else subset[0]
        )

    def cycle_group(self, direction):
        current = self.all[self.selected]
        self.group_by(
            self.groups[(self.groups.index(current) + direction) % len(self.groups)]
        )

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
            self.version = self.core.apply(
                self.s, self.version, refresh=self.s["plus"]["enabled"]["accent"]
            )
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
        elif k == Qt.Key_D:
            target = atlas.counterpart(self.selected)
            if target in self.all:
                folder = self.all[target]
                self.positions[folder] = target
                self.group_by(folder)
            else:
                self.message = (
                    "Install both JaKooLit Dynamic folders to switch paired scenes"
                )
                self.update()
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
            sz = QImageReader(str(self.core.raw_wall(self.selected))).size()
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
            p.drawText(
                rect,
                Qt.AlignCenter,
                p.fontMetrics().elidedText(content, Qt.ElideMiddle, int(rect.width())),
            )

        def pill(rect, color=QColor(9, 19, 26, 194), radius=11):
            p.setPen(Qt.NoPen if radius == 13 else QPen(QColor(238, 255, 255, 46), 1))
            p.setBrush(color)
            p.drawRoundedRect(rect, radius, radius)

        def target(rect, key):
            self.targets.append((rect, key))

        shade = QLinearGradient(0, 0, 0, h)
        for pos, a in [(0, 84), (0.46, 95), (1, 122)]:
            shade.setColorAt(pos, QColor(3, 13, 22, a))
        p.fillRect(self.rect(), shade)
        scale = min(1.55, min(w / 1300, h / 756))
        mid = h * 0.5
        n = len(self.items)
        bw = min(w - 16, max(211, len(self.group) * 9 + 140))
        box = QRectF(center - bw / 2, max(5, mid - 171 * scale - 42), bw, 42)
        pill(box)
        text(
            box.adjusted(36, 0, -76, 0),
            self.group.replace("/", "  /  "),
            14,
            "#f3fcff",
            True,
        )
        for offset, sign, key in [
            (0, "‹", "-"),
            (bw - 80, "›", "+"),
            (bw - 40, "★" if self.selected in self.stars else "☆", "*"),
        ]:
            b = QRectF(box.x() + offset, box.y(), 40, 42)
            text(
                b,
                sign,
                22,
                "#ffdf85" if key == "*" and self.selected in self.stars else "#e0f4f6",
            )
            target(b, key)
        slots = []
        limit = 1 if n == 2 else min(4, (n - 1) // 2)
        for j in range(-limit, limit + 1):
            if j < 0 and (-j) * 2 == n:
                continue
            index = abs(j)
            dx = [0, 145, 265, 377, 475][index]
            cw = [192, 174, 166, 152, 142][index] * scale
            ch = [284, 247, 223, 204, 188][index] * scale
            x = center + (dx if j > 0 else -dx) * scale
            slots.append((j, QRectF(x - cw / 2, mid - ch / 2, cw, ch)))
        slots.sort(key=lambda pair: -abs(pair[0]))
        for step, rect in slots:
            if rect.right() < 0 or rect.left() > w:
                continue
            name = self.items[(self.anchor + step) % len(self.items)]
            active = name == self.selected
            if active and step:
                rect = QRectF(rect.left(), mid - 142 * scale, rect.width(), 284 * scale)
            pic = self.thumb.get(name)
            for spread in (11, 7, 4, 1):
                pill(
                    rect.adjusted(-spread, 2 - spread, spread, 5 + spread),
                    QColor(0, 5, 14, 21),
                    13,
                )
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
                    QColor("#adfbff") if active else QColor(255, 255, 255, 92),
                    3 if active else 1,
                )
            )
            p.drawPath(path)
            target(rect, name)
        title = atlas.title(self.selected)
        label = f"{title}   ·   {self.all[self.selected]}   /   {self.index + 1:02} of {n:02}"
        bw = min(w - 20, max(244, len(label) * 8 + 28))
        info = QRectF(center - bw / 2, mid + 166 * scale, bw, 42)
        pill(info)
        text(info.adjusted(10, 0, -10, 0), label, 14)
        hint = "← →   Browse       ↑ ↓   Folder       F   Star       R   Shuffle       Enter   Keep       Esc   Undo"
        if w < 650:
            hint = "← → Browse    ↑ ↓ Folder    F Star    Enter Keep    Esc Undo"
        if self.all[self.selected].startswith("JaKooLit/Dynamic") and w > 650:
            hint = "← → Browse     ↑ ↓ Folder     D Light / Dark     F Star     Enter Keep     Esc Undo"
        if self.message:
            hint = self.message
        bw = min(w - 16, 630)
        footer = QRectF(center - bw / 2, h - 66, bw, 42)
        if footer.y() > info.bottom() + 3 or self.message:
            pill(footer)
            text(footer.adjusted(6, 0, -6, 0), hint, 13 if w > 620 else 10)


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
