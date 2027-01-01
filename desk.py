"""On-demand workspace, launcher and device tools. All IPC uses validated selectors."""

import json
from pathlib import Path
import re
import shlex
import subprocess as sp
from PySide6.QtCore import Qt, QTimer, QMimeData, QSize
from PySide6.QtGui import QDrag, QPixmap, QIcon, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QGridLayout,
    QListWidget,
    QListWidgetItem,
    QLineEdit,
    QAbstractItemView,
    QTabWidget,
)
import harbor as h
from studio import button, row, label, stylesheet, installed_apps


def address(value):
    if not re.fullmatch("0x[0-9a-fA-F]{1,16}", value):
        raise ValueError("Invalid window")
    return '"address:' + value + '"'


def dispatch(core, action):
    result = core.control("dispatch", "hl.dsp." + action)
    if result and result.lower() != "ok":
        raise RuntimeError(result)


def move(core, addr, n):
    if type(n) != int or not 1 <= n <= 10:
        raise ValueError("Unknown workspace")
    dispatch(
        core, f"window.move({{window={address(addr)},workspace={n},follow=false}})"
    )


def focus(core, addr):
    dispatch(core, "focus({window=" + address(addr) + "})")


def clients(core):
    return [
        c
        for c in json.loads(core.control("-j", "clients"))
        if c.get("mapped", True)
        and c.get("class") != "tide-overview"
        and c["workspace"]["id"] > 0
    ]


def title(c, p):
    return c["class"] if p["enabled"]["private"] else c["title"] or c["class"]


def command(core, s):
    import design

    entries = {}
    for name, cmd in installed_apps().items():
        entries["App    ·    " + name] = shlex.split(cmd)
    for c in s["combos"]:
        entries["Group    ·    " + c["name"] + "    " + c["key"]] = [
            core.BIN,
            "launch",
            c["id"],
        ]
    for name in design.THEMES:
        entries["Theme    ·    " + name] = [core.BIN, "theme", name]
    for action in (
        "settings",
        "extensions",
        "gallery",
        "monitor",
        "control",
        "panel",
        "help",
        "lock",
        "power",
    ):
        entries["TIDE    ·    " + action] = [core.BIN, action]
    for name, (_, desc, cmd) in h.TOOLS.items():
        if s["plus"]["enabled"][name] and name != "search":
            entries["TIDE    ·    " + desc] = [core.BIN, cmd]
    for i, c in enumerate(clients(core)):
        entries[f"Window {i + 1}    ·    " + title(c, s["plus"])] = (
            "window",
            c["address"],
        )
    if s["plus"]["enabled"]["files"]:
        for folder in ("Documents", "Downloads", "Pictures", "Desktop"):
            for file in sorted((Path.home() / folder).glob("*"))[:250]:
                if (
                    not file.name.startswith(".")
                    and file.is_file()
                    and not file.is_symlink()
                    and file.suffix.lower()
                    in (
                        ".md",
                        ".txt",
                        ".pdf",
                        ".png",
                        ".jpg",
                        ".webp",
                        ".odt",
                        ".docx",
                        ".mp4",
                        ".csv",
                    )
                ):
                    entries["File    ·    " + folder + " / " + file.name] = [
                        "xdg-open",
                        str(file),
                    ]
    entries = {k: v for k, v in entries.items() if not any(ch in k for ch in "\n\r\0")}
    picked = entries.get(core.menu("Spotlight", list(entries)))
    if isinstance(picked, tuple):
        focus(core, picked[1])
    elif picked:
        core.open_app(picked)


SLOTS = {
    "Maximize work area": (0, 0, 4, 2),
    "Wide right": (1, 0, 3, 2),
    "Left rail": (0, 0, 1, 2),
    "Left half": (0, 0, 2, 2),
    "Right half": (2, 0, 2, 2),
    "Reading column": (1, 0, 2, 2),
    "Top left": (0, 0, 2, 1),
    "Top right": (2, 0, 2, 1),
    "Bottom left": (0, 1, 2, 1),
    "Bottom right": (2, 1, 2, 1),
    "Wide left": (0, 0, 3, 2),
    "Right rail": (3, 0, 1, 2),
}


def geometry(m, slot, gap):
    l, t, r, b = m["reserved"]
    w, height = m["width"], m["height"]
    if m["transform"] % 2:
        w, height = height, w
    w = (w / m["scale"] - l - r) / 4
    height = (height / m["scale"] - t - b) / 2
    x, y, a, c = SLOTS[slot]
    return (
        round(m["x"] + l + x * w + gap),
        round(m["y"] + t + y * height + gap),
        max(1, round(a * w - 2 * gap)),
        max(1, round(c * height - 2 * gap)),
    )


def areas(m, percent, gap):
    """Return two non-overlapping rectangles in logical screen coordinates."""
    if type(percent) != int or not 15 <= percent <= 85:
        raise ValueError("Use a split between 15 and 85 percent")
    x, y, w, h = geometry(m, "Maximize work area", 0)
    left = round(w * percent / 100)
    if min(left, w - left, h) <= 2 * gap:
        raise ValueError("Too little space for that gap")
    return (x + gap, y + gap, left - 2 * gap, h - 2 * gap), (
        x + left + gap,
        y + gap,
        w - left - 2 * gap,
        h - 2 * gap,
    )


def position(core, addr, bounds):
    selector = address(addr)
    x, y, w, height = bounds
    dispatch(core, 'window.float({action="set",window=' + selector + "})")
    for mode, a, b in [("resize", w, height), ("move", x, y)]:
        dispatch(
            core, f"window.{mode}({{window={selector},x={a},y={b},relative=false}})"
        )


def snap(core, s):
    active = json.loads(core.control("-j", "activewindow"))
    if not active:
        raise ValueError("Focus a window first")
    selector = address(active["address"])
    monitor = next(
        m
        for m in json.loads(core.control("-j", "monitors"))
        if m["id"] == active["monitor"]
    )
    dest = core.menu(
        "Layout",
        [
            "Pair with another window",
            "Custom left",
            "Custom right",
            *SLOTS,
            "Return to tiling",
        ],
    )
    if not dest:
        return
    if dest == "Return to tiling":
        dispatch(core, 'window.float({action="unset",window=' + selector + "})")
        return
    gap = s["sliders"]["Inside gap"]
    if dest in SLOTS:
        return position(core, active["address"], geometry(monitor, dest, gap))
    other = None
    if dest == "Pair with another window":
        options = {
            f"{i + 1}   {' '.join(title(c, s['plus']).split())[:75]}": c["address"]
            for i, c in enumerate(clients(core))
            if c["workspace"]["id"] == active["workspace"]["id"]
            and c["address"] != active["address"]
            and not c.get("hidden")
            and not c.get("pinned")
        }
        if not options:
            raise ValueError("Open another window on this workspace first")
        other = options.get(core.menu("Right window", list(options)))
        if not other:
            return
        address(other)
    ratios = {
        f"{n}%   /   {100 - n}%": n
        for n in [
            75,
            70,
            67,
            60,
            50,
            40,
            33,
            30,
            25,
            *[
                x
                for x in range(15, 86)
                if x not in (75, 70, 67, 60, 50, 40, 33, 30, 25)
            ],
        ]
    }
    percent = ratios.get(core.menu("Left / right split", list(ratios)))
    if percent is None:
        return
    left, right = areas(monitor, percent, gap)
    position(core, active["address"], right if dest == "Custom right" else left)
    if other:
        position(core, other, right)


class Board(QListWidget):
    def __init__(self, owner, n):
        super().__init__()
        self.owner = owner
        self.n = n
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.itemActivated.connect(self.pick)
        self.setIconSize(QSize(66, 44))

    def pick(self, item):
        self.owner.act(lambda: focus(self.owner.core, item.data(Qt.UserRole)))

    def startDrag(self, actions):
        item = self.currentItem()
        if not item:
            return
        drag = QDrag(self)
        data = QMimeData()
        data.setText(item.data(Qt.UserRole))
        drag.setMimeData(data)
        self.owner.dragging = True
        try:
            drag.exec(Qt.MoveAction)
        finally:
            self.owner.dragging = False

    def dragEnterEvent(self, e):
        if isinstance(e.source(), Board) and e.source().owner is self.owner:
            e.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        if not isinstance(e.source(), Board) or e.source().owner is not self.owner:
            return
        self.owner.act(
            lambda: move(self.owner.core, e.mimeData().text(), self.n), False
        )
        e.acceptProposedAction()
        self.owner.refresh()


from PySide6.QtWidgets import QCheckBox, QComboBox, QSpinBox, QGraphicsOpacityEffect
from PySide6.QtCore import QPropertyAnimation, QRectF
from PySide6.QtGui import QPainter, QColor, QPainterPath, QPen


class Miniature(QWidget):
    """Repaint the actual window geometry over the current wallpaper."""

    def __init__(self, view, number):
        super().__init__()
        self.view = view
        self.number = number
        self.setMinimumHeight(60)
        self.setMaximumHeight(220)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        self.view.buttons[self.number].click()

    def paintEvent(self, e):
        v = self.view
        n = self.number
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.setClipPath(path)
        p.fillRect(self.rect(), QColor("#0a191e"))
        if v.back.isChecked() and not v.wall.isNull():
            pix = v.wall.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
            p.drawPixmap(
                (self.width() - pix.width()) // 2,
                (self.height() - pix.height()) // 2,
                pix,
            )
        p.fillRect(self.rect(), QColor(4, 15, 19, 78 if n == v.active else 139))
        for c in v.visible:
            if c["workspace"]["id"] != n or not c.get("size") or not c.get("at"):
                continue
            m = v.outputs.get(c.get("monitor"))
            if not m:
                continue
            mw, mh = m["width"], m["height"]
            if m.get("transform", 0) % 2:
                mw, mh = mh, mw
            sx = self.width() * m["scale"] / mw
            sy = self.height() * m["scale"] / mh
            r = QRectF(
                (c["at"][0] - m["x"]) * sx,
                (c["at"][1] - m["y"]) * sy,
                c["size"][0] * sx,
                c["size"][1] * sy,
            )
            sub = QPainterPath()
            sub.addRoundedRect(r, 5, 5)
            p.save()
            p.setClipPath(sub, Qt.IntersectClip)
            icon = v.images.get(c["address"])
            if icon:
                p.drawPixmap(r.toRect(), icon.pixmap(600, 360))
            else:
                p.fillRect(r, QColor(12, 28, 36, 208))
                size = min(36, int(min(r.width(), r.height()) * 0.6))
                if size > 0:
                    a = QIcon.fromTheme(c["class"].lower())
                    a.paint(
                        p,
                        int(r.center().x() - size / 2),
                        int(r.center().y() - size / 2),
                        size,
                        size,
                    )
            p.restore()
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(v.tint if n == v.active else "#90aeb2"), 1))
            p.drawPath(sub)
        p.end()


class Overview(QWidget):
    def __init__(self, core, s):
        super().__init__()
        self.core = core
        self.p = s["plus"]
        self.setObjectName("surface")
        self.dragging = False
        self.setWindowTitle("TIDE  /  Overview")
        self.resize(1220, 684)
        self.data = None
        v = QVBoxLayout(self)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Find a window")
        v.addLayout(
            row(
                label("≋  OVERVIEW", "brand"),
                None,
                self.filter,
                button("Close", self.close),
            )
        )
        self.info = label(
            "Drag a window between desktops   /   Double-click to focus   /   Alt + number to switch",
            "note",
        )
        v.addWidget(self.info)
        self.outputs = {}
        self.visible = []
        self.active = 0
        self.tint = "#" + s["themes"][s["theme"]]["accent"]
        self.motion = s["flags"]["Animations"]
        self.wall = QPixmap(
            str(core.wall(s["themes"][s["theme"]]["wall"]))
        ).scaledToWidth(850, Qt.SmoothTransformation)
        self.occupied = QCheckBox("Occupied only")
        self.occupied.setChecked(True)
        self.back = QCheckBox("Wallpaper")
        self.back.setChecked(True)
        self.columns = QSpinBox()
        self.columns.setRange(1, 5)
        self.columns.setValue(3)
        self.output = QComboBox()
        self.output.addItem("All displays", None)
        self.extra = row(
            self.occupied,
            self.back,
            None,
            self.output,
            label("Columns", "note"),
            self.columns,
        )
        v.addLayout(self.extra)
        self.boards = {}
        self.mini = {}
        self.grid = QGridLayout()
        self.grid.setSpacing(9)
        self.buttons = {}
        for n in range(1, 11):
            b = Board(self, n)
            self.boards[n] = b

            def go(n=n):
                self.act(lambda: dispatch(core, f"focus({{workspace={n}}})"))

            btn = button(str(n) + "    " + self.p["labels"].get(str(n), ""), go)
            QShortcut(QKeySequence("Alt+" + str(n % 10)), self, activated=go)
            self.buttons[n] = btn
            self.mini[n] = Miniature(self, n)
            b.setMinimumHeight(48)
            b.setIconSize(QSize(28, 28))
            b.setStyleSheet(
                "QListWidget{background:#142128;border:1px solid #263b44;border-radius:10px;padding:3px} QListWidget::item{padding:3px;}"
            )
        from PySide6.QtWidgets import QScrollArea

        area = QScrollArea()
        area.setWidgetResizable(True)
        container = QWidget()
        container.setLayout(self.grid)
        area.setWidget(container)
        v.addWidget(area, 1)
        self.columns.valueChanged.connect(self.rearrange)
        self.occupied.toggled.connect(self.rearrange)
        self.back.toggled.connect(lambda: [z.update() for z in self.mini.values()])
        self.output.currentIndexChanged.connect(self.refilter)
        self.filter.textChanged.connect(self.search)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.images = {}
        if self.p["enabled"]["preview"] and not self.p["enabled"]["private"]:
            self.snapshots()
        self.refresh()
        self.timer.start(1400)

    def refilter(self):
        self.data = None
        self.refresh()

    def rearrange(self, *args):
        while self.grid.count():
            self.grid.takeAt(0)
        ids = [
            n
            for n, b in self.boards.items()
            if b.count() or self.active == n or not self.occupied.isChecked()
        ]
        cols = min(self.columns.value(), max(1, len(ids)))
        for r in range(30):
            self.grid.setRowStretch(r, 0)
        for n, b in self.boards.items():
            for j, item in enumerate([self.buttons[n], self.mini[n], b]):
                if n not in ids:
                    item.hide()
                if n in ids:
                    i = ids.index(n)
                    self.grid.addWidget(item, i // cols * 3 + j, i % cols)
                    item.show()
                    self.grid.setRowStretch(i // cols * 3 + j, [0, 5, 3][j])
                    self.mini[n].setMinimumHeight(120)
            self.mini[n].update()

    def snapshots(self):
        # Only the visible pixels on currently mapped outputs are available to grim.
        import capture

        try:
            active = {
                m["activeWorkspace"]["id"]
                for m in json.loads(self.core.control("-j", "monitors"))
            }
            pic = QPixmap()
            if not active or not pic.loadFromData(capture.grab()):
                return
            monitors = json.loads(self.core.control("-j", "monitors"))
            left = min(m["x"] for m in monitors)
            top = min(m["y"] for m in monitors)
            scale = max(m["scale"] for m in monitors)
            for c in clients(self.core):
                if c["workspace"]["id"] not in active or c.get("hidden"):
                    continue
                x, y = c["at"]
                w, height = c["size"]
                pix = pic.copy(
                    round((x - left) * scale),
                    round((y - top) * scale),
                    round(w * scale),
                    round(height * scale),
                )
                self.images[c["address"]] = QIcon(
                    pix.scaled(600, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
        except (ValueError, RuntimeError, OSError, sp.SubprocessError) as e:
            self.info.setText(str(e)[:120])

    def act(self, fn, close=True):
        try:
            fn()
            if close:
                self.close()
        except Exception as e:
            self.info.setText(str(e)[:125])

    def search(self):
        for b in self.boards.values():
            for i in range(b.count()):
                item = b.item(i)
                item.setHidden(
                    self.filter.text().casefold() not in item.text().casefold()
                )

    def refresh(self):
        if self.dragging:
            return
        try:
            current = json.loads(self.core.control("-j", "activeworkspace"))["id"]
            rows = [
                c
                for c in clients(self.core)
                if not (
                    c.get("class") == "tide-listening"
                    and c.get("title", "").startswith("TIDE-widget-")
                )
            ]
            try:
                displays = json.loads(self.core.control("-j", "monitors"))
                self.outputs = {m["id"]: m for m in displays}
                ids = [self.output.itemData(i) for i in range(1, self.output.count())]
                if list(self.outputs) != ids:
                    prev = self.output.currentData()
                    self.output.blockSignals(True)
                    self.output.clear()
                    self.output.addItem("All displays", None)
                    for mid, m in self.outputs.items():
                        self.output.addItem(m["name"], mid)
                    self.output.setCurrentIndex(max(0, self.output.findData(prev)))
                    self.output.blockSignals(False)
            except (StopIteration, ValueError, KeyError, RuntimeError, OSError):
                self.outputs = {}
            self.visible = [
                c
                for c in rows
                if self.output.currentData() is None
                or self.output.currentData() == c.get("monitor")
            ]
            entries = [
                (c["workspace"]["id"], c["address"], title(c, self.p), c["class"])
                for c in self.visible
            ]
        except Exception as e:
            self.info.setText(str(e)[:125])
            return
        snapshot = (
            current,
            entries,
            [(c.get("at"), c.get("size"), c.get("monitor")) for c in self.visible],
            self.outputs,
        )
        if self.data == snapshot:
            return
        self.data = snapshot
        self.active = current
        for n, b in self.boards.items():
            b.clear()
            btn = self.buttons[n]
            btn.setObjectName("main" if n == current else "")
            btn.style().polish(btn)
        for n, addr, name, app in entries:
            if n not in self.boards:
                continue
            item = QListWidgetItem(
                self.images.get(addr, QIcon.fromTheme(app.lower())), name
            )
            item.setData(Qt.UserRole, addr)
            self.boards[n].addItem(item)
        self.search()
        self.rearrange()
        if self.motion and current in self.mini and self.isVisible():
            card = self.mini[current]
            effect = QGraphicsOpacityEffect(card)
            card.setGraphicsEffect(effect)
            fade = QPropertyAnimation(effect, b"opacity", effect)
            fade.setDuration(175)
            fade.setStartValue(0.55)
            fade.setEndValue(1.0)
            fade.start()


class Devices(QWidget):
    def __init__(self, core, s):
        super().__init__()
        self.setWindowTitle("TIDE  /  Device center")
        self.setObjectName("surface")
        self.resize(670, 490)
        self.status = label("", "note")
        self.status.setWordWrap(True)
        self.tabs = QTabWidget()
        self.lists = {}
        v = QVBoxLayout(self)
        v.addLayout(
            row(
                label("≋  DEVICES", "brand"),
                None,
                button("Refresh", self.refresh),
                button("Close", self.close),
            )
        )
        v.addWidget(self.tabs)
        for name, actions in [
            (
                "Connections",
                [
                    ("Connect", "up"),
                    ("Disconnect", "down"),
                    ("New Wi-Fi", "nm-applet"),
                    ("Profiles", "nm-connection-editor"),
                ],
            ),
            (
                "Bluetooth",
                [
                    ("Connect", "connect"),
                    ("Disconnect", "disconnect"),
                    ("Pair", "blueman-manager"),
                ],
            ),
            ("Output", [("Use output", "sink"), ("Mixer", "pavucontrol")]),
            ("Input", [("Use mic", "source"), ("Mixer", "pavucontrol")]),
            ("Power", [("Use profile", "profile")]),
        ]:
            page = QWidget()
            box = QVBoxLayout(page)
            lst = QListWidget()
            self.lists[name] = lst
            box.addWidget(lst)
            box.addLayout(
                row(
                    *(
                        button(t, lambda a=a, lst=lst: self.action(a, lst))
                        for t, a in actions
                    )
                )
            )
            self.tabs.addTab(page, name)
        v.addWidget(self.status)
        self.core = core
        self.worker = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.finish)
        self.timer.start(120)
        self.refresh()

    def refresh(self, cmd=None):
        from concurrent.futures import ThreadPoolExecutor

        if self.worker:
            return
        self.status.setText("Checking devices…")
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.pending = self.worker.submit(devices, cmd)

    def finish(self):
        if not self.worker or not self.pending.done():
            return
        self.worker.shutdown(wait=False)
        self.worker = None
        try:
            for name, rows in self.pending.result().items():
                lst = self.lists[name]
                lst.clear()
                for key, desc in rows:
                    item = QListWidgetItem(desc)
                    item.setData(Qt.UserRole, key)
                    lst.addItem(item)
                if not rows:
                    lst.addItem("Unavailable or no devices found")
            self.status.setText(
                "Connections lists saved profiles, including VPNs. Select an entry to change it."
            )
        except Exception as exc:
            self.status.setText(str(exc)[:250])

    def action(self, a, lst):
        if self.worker:
            return
        if a in ("nm-applet", "nm-connection-editor", "blueman-manager", "pavucontrol"):
            try:
                self.core.open_app(
                    ["kitty", "-e", "nmtui", "connect"] if a == "nm-applet" else [a]
                )
            except OSError as exc:
                self.status.setText(str(exc))
            return
        key = lst.currentItem().data(Qt.UserRole) if lst.currentItem() else None
        if not key:
            return
        if a in ("up", "down"):
            cmd = ["nmcli", "-w", "10", "connection", a, "uuid", key]
        elif a in ("connect", "disconnect"):
            cmd = ["bluetoothctl", a, key]
        elif a == "profile":
            cmd = ["powerprofilesctl", "set", key]
        else:
            cmd = ["pactl", "set-default-" + a, key]
        self.refresh(cmd)


def devices(cmd=None):
    import panel

    if cmd:
        proc = sp.run(cmd, timeout=15, capture_output=True, text=True)
        if proc.returncode:
            raise RuntimeError(proc.stderr or proc.stdout)
    result = {k: [] for k in ("Connections", "Bluetooth", "Input", "Output", "Power")}
    for line in panel.read(
        "nmcli", "-t", "-f", "UUID,TYPE,DEVICE,NAME", "connection", "show"
    ).splitlines():
        values = line.split(":", 3)
        if len(values) == 4 and re.fullmatch("[a-fA-F0-9-]{36}", values[0]):
            key, kind, device, name = values
            result["Connections"].append((key, f"{name}    ·    {kind}    {device}"))
    for line in panel.read("bluetoothctl", "devices", "Paired").splitlines():
        parts = line.split(maxsplit=2)
        if len(parts) == 3 and re.fullmatch("[a-fA-F0-9:]{17}", parts[1]):
            result["Bluetooth"].append((parts[1], parts[2]))
    for key, kind in [("Output", "sink"), ("Input", "source")]:
        default = panel.read("pactl", "get-default-" + kind)
        for line in panel.read("pactl", "list", "short", kind + "s").splitlines():
            parts = line.split()
            if len(parts) > 1 and parts[0].isdigit():
                result[key].append(
                    (parts[0], ("●  " if parts[1] == default else "") + parts[1])
                )
    current = panel.read("powerprofilesctl", "get")
    for line in panel.read("powerprofilesctl", "list").splitlines():
        key = line.strip(" *:")
        if key in ("balanced", "performance", "power-saver"):
            result["Power"].append((key, ("●  " if key == current else "") + key))
    return result


def run(core, s, action):
    if action == "search":
        return command(core, s)
    if action == "snap":
        return snap(core, s)
    if action == "history":
        text = sp.check_output(["makoctl", "history"], text=True, timeout=5)
        return core.menu("History", text.splitlines() or ["No notifications"])
    app = QApplication(["tide-" + action])
    app.setDesktopFileName("tide-" + action)
    app.setStyleSheet(stylesheet("#" + s["themes"][s["theme"]]["accent"]))
    win = (Overview if action == "overview" else Devices)(core, s)
    QShortcut(QKeySequence("Escape"), win, activated=win.close)
    if action == "overview":
        win.showFullScreen()
    else:
        win.show()
    app.exec()
