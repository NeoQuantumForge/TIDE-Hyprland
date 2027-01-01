"""Display and window tools for Horizon. All coordinates use logical pixels."""

from copy import deepcopy
import json
import subprocess as sp
from PySide6.QtWidgets import (
    QWidget,
    QComboBox,
    QVBoxLayout,
    QGridLayout,
    QSpinBox,
    QDialog,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsRectItem,
    QMessageBox,
    QLineEdit,
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPen, QBrush
import horizon as h
import desk
from studio import button, row, label


def monitors(core):
    try:
        return json.loads(core.control("-j", "monitors") or "[]")
    except (ValueError, OSError, RuntimeError, sp.SubprocessError):
        return []


def trial(core, settings, outputs, confirm):
    """Hyprland trial rules are ephemeral. Only a confirmed layout is persisted."""
    original = core.LIVE.resolve()
    next_state = deepcopy(settings)
    next_state["plus"]["horizon"]["monitors"] = outputs
    core.d.validate(next_state)
    if not outputs:
        raise ValueError("No active display")
    rules = "".join(h.monitor_rule(x) for x in outputs)
    # A separate process reloads the last saved config even if the UI is killed.
    import sys

    watcher = sp.Popen(
        [
            sys.executable,
            "-I",
            "-c",
            'import time,subprocess;time.sleep(20);subprocess.run(["hyprctl","reload"])',
        ],
        start_new_session=True,
    )
    committed = False
    try:
        response = core.control("eval", rules)
        if response and response.lower() not in ("ok", "nil"):
            raise ValueError(response[:400])
        if confirm() and watcher.poll() is None:
            core.apply(next_state, original)
            committed = True
    finally:
        if not committed:
            core.control("reload")
        watcher.terminate()
        watcher.wait(timeout=3)
    return committed


def keep(win):
    msg = QMessageBox(win)
    msg.setWindowTitle("TIDE • Display trial")
    msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
    msg.setDefaultButton(QMessageBox.No)
    remaining = 15

    def tick():
        nonlocal remaining
        msg.setText(f"Keep this display layout? Reverting in {remaining} seconds.")
        if remaining <= 0:
            msg.reject()
        remaining -= 1

    timer = QTimer(msg)
    timer.timeout.connect(tick)
    tick()
    timer.start(1000)
    return msg.exec() == QMessageBox.Yes


class Displays(QWidget):
    def __init__(self, hub):
        super().__init__()
        self.hub = hub
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene)
        self.view.setMinimumHeight(216)
        self.view.setStyleSheet(
            "background:#0a1319;border:1px solid #253740;border-radius:12px"
        )
        v = QVBoxLayout(self)
        v.addWidget(
            label(
                "Drag screens into position. Double-click a screen to edit its mode.",
                "note",
            )
        )
        v.addWidget(self.view)
        self.names = QComboBox()
        self.modes = QComboBox()
        self.scale = QSpinBox()
        self.scale.setRange(50, 400)
        self.scale.setSuffix(" %")
        self.rotation = QComboBox()
        self.rotation.addItems(["0°", "90°", "180°", "270°"])
        self.mirror = QComboBox()
        self.vrr = QComboBox()
        self.vrr.addItems(["Off", "On", "Fullscreen"])
        self.space = QSpinBox()
        self.space.setRange(0, 10)
        self.space.setSpecialValueText("Automatic")
        grid = QGridLayout()
        for i, (title, w) in enumerate(
            zip(
                [
                    "Display",
                    "Resolution and Hz",
                    "Scale",
                    "Rotation",
                    "Mirror",
                    "VRR",
                    "Workspace",
                ],
                [
                    self.names,
                    self.modes,
                    self.scale,
                    self.rotation,
                    self.mirror,
                    self.vrr,
                    self.space,
                ],
            )
        ):
            grid.addWidget(label(title, "note"), 2 * (i // 4), i % 4)
            grid.addWidget(w, 2 * (i // 4) + 1, i % 4)
        v.addLayout(grid)
        self.profiles = QComboBox()
        self.name = QLineEdit()
        self.name.setPlaceholderText("Dock profile name")
        v.addLayout(
            row(
                self.name,
                hub.btn("Save layout", self.save),
                self.profiles,
                hub.btn("Load", self.load),
            )
        )
        v.addLayout(
            row(
                hub.btn("Detect", self.detect),
                hub.btn("Reset rules", self.reset),
                None,
                hub.btn("Test for 15 seconds", self.apply, True),
            )
        )
        self.names.currentIndexChanged.connect(self.select)
        self.rows = []
        self.index = -1
        self.file = hub.core.ROOT / "display-layouts.json"
        self.library = json.loads(self.file.read_text()) if self.file.is_file() else {}
        self.profiles.addItems(sorted(self.library))
        self.detect()

    def detect(self):
        self.live = monitors(self.hub.core)
        self.rows = [h.display(m) for m in self.live]
        for m in self.rows:
            old = next(
                (x for x in self.hub.h["monitors"] if x["name"] == m["name"]), {}
            )
            for key in ("workspace", "mirror", "vrr"):
                if key in old:
                    m[key] = old[key]
        self.draw()

    def draw(self):
        self.index = -1
        self.names.blockSignals(True)
        self.names.clear()
        self.names.addItems([m["name"] for m in self.rows])
        self.names.blockSignals(False)
        self.scene.clear()
        self.screens = []
        if not self.rows:
            self.scene.addText(
                "Connect to Hyprland to detect displays"
            ).setDefaultTextColor(QColor("#91abb5"))
        for i, m in enumerate(self.rows):
            live = next(a for a in self.live if a["name"] == m["name"])
            w, r = live["width"], live["height"]
            if m["rotation"] % 2:
                w, r = r, w
            w, r = w * 12 / m["scale"], r * 12 / m["scale"]
            tile = QGraphicsRectItem(0, 0, w - 2, r - 2)
            tile.setFlags(
                QGraphicsRectItem.ItemIsMovable | QGraphicsRectItem.ItemIsSelectable
            )
            tile.setPen(QPen(QColor("#83efd0"), 2))
            tile.setBrush(QBrush(QColor("#163a3d")))
            self.scene.addItem(tile)
            tile.setPos(m["x"] * 0.12, m["y"] * 0.12)
            title = self.scene.addText(m["name"] + "\n" + m["mode"])
            title.setDefaultTextColor(QColor("#cbfff1"))
            title.setParentItem(tile)
            title.setAcceptedMouseButtons(Qt.NoButton)
            title.setPos(8, 8)
            tile.mouseDoubleClickEvent = lambda e, j=i: self.names.setCurrentIndex(j)
            self.screens.append(tile)
        self.select(0 if self.rows else -1)
        QTimer.singleShot(0, self.fit)

    def fit(self):
        self.view.fitInView(
            self.scene.itemsBoundingRect().adjusted(-20, -18, 20, 18),
            Qt.KeepAspectRatio,
        )

    def resizeEvent(self, e):
        self.fit()

    def commit(self):
        if self.index < 0:
            return
        self.rows[self.index].update(
            mode=self.modes.currentText(),
            scale=self.scale.value(),
            rotation=self.rotation.currentIndex(),
            mirror=self.mirror.currentData() or "",
            vrr=self.vrr.currentIndex(),
            workspace=self.space.value(),
        )
        for m, t in zip(self.rows, self.screens):
            m.update(x=round(t.pos().x() / 0.12), y=round(t.pos().y() / 0.12))

    def select(self, i):
        self.commit()
        self.index = i
        if i < 0:
            return
        m = self.rows[i]
        active = next(a for a in self.live if a["name"] == m["name"])
        self.modes.clear()
        self.modes.addItems(
            list(
                dict.fromkeys(
                    [
                        m["mode"],
                        "preferred",
                        *[
                            a.removesuffix("Hz")
                            for a in active.get("availableModes", [])
                        ],
                    ]
                )
            )
        )
        self.scale.setValue(m["scale"])
        self.rotation.setCurrentIndex(m["rotation"])
        self.mirror.clear()
        self.mirror.addItem("Extend", "")
        for x in self.rows:
            if x != m:
                self.mirror.addItem(x["name"], x["name"])
        self.mirror.setCurrentIndex(max(0, self.mirror.findData(m["mirror"])))
        self.space.setValue(m["workspace"])
        self.vrr.setCurrentIndex(m["vrr"])

    def save(self):
        import harbor

        self.commit()
        name = self.name.text().strip()
        if not self.rows or not harbor.name_ok(name):
            raise ValueError("Choose a name and connect a display")
        self.library[name] = deepcopy(self.rows)
        self.hub.core.atomic(self.file, json.dumps(self.library))
        if self.profiles.findText(name) < 0:
            self.profiles.addItem(name)
        self.profiles.setCurrentText(name)

    def load(self):
        rows = self.library.get(self.profiles.currentText())
        if not rows or {x["name"] for x in rows} != {x["name"] for x in self.live}:
            raise ValueError("Connect the displays saved in the layout first")
        for m in rows:
            h.monitor_rule(m)
        self.rows = deepcopy(rows)
        self.draw()

    def reset(self):
        self.hub.h["monitors"] = []
        self.hub.save()

    def apply(self):
        self.hub.check()
        self.commit()
        if trial(self.hub.core, self.hub.s, self.rows, lambda: keep(self)):
            self.hub.h["monitors"] = deepcopy(self.rows)
            self.hub.saved()
        else:
            self.detect()


class Zones(QDialog):
    def __init__(self, core, window=None):
        super().__init__()
        self.core = core
        self.setObjectName("surface")
        self.setWindowTitle("TIDE • Snap grid")
        self.resize(740, 485)
        self.names = QComboBox()
        self.screens = monitors(core)
        self.display = QComboBox()
        self.display.addItems([m["name"] for m in self.screens])
        self.pattern = QComboBox()
        self.pattern.addItems(
            [
                "50/50",
                "60/40",
                "70/30",
                "75/25",
                "Thirds",
                "Quarters",
                "Stack",
                "Ultrawide",
                "Draw a zone",
            ]
        )
        self.grid = QGridLayout()
        v = QVBoxLayout(self)
        v.addLayout(
            row(label("≋  SNAP GRID", "brand"), None, self.display, self.pattern)
        )
        v.addWidget(self.names)
        v.addLayout(self.grid, 1)
        self.pattern.currentIndexChanged.connect(self.draw)
        self.display.currentIndexChanged.connect(self.draw)
        try:
            for c in desk.clients(core):
                self.names.addItem(
                    c["class"] + "   /   " + str(c["workspace"]["id"]), c["address"]
                )
                if window == c["address"]:
                    self.names.setCurrentIndex(self.names.count() - 1)
                    self.display.setCurrentIndex(
                        next(
                            (
                                i
                                for i, m in enumerate(self.screens)
                                if m["id"] == c["monitor"]
                            ),
                            0,
                        )
                    )
        except (ValueError, OSError, RuntimeError, sp.SubprocessError):
            pass
        v.addLayout(
            row(
                button("Return to tiling", self.tile),
                button("Pin / unpin", self.pin),
                None,
                button("Cancel", self.close),
            )
        )
        self.draw()

    def tile(self):
        self.action('float({action="unset",window=%s})')

    def pin(self):
        self.action("pin({window=%s})")

    def action(self, command):
        try:
            if not self.names.currentData():
                raise ValueError("Select a window")
            desk.dispatch(
                self.core, "window." + command % desk.address(self.names.currentData())
            )
            self.accept()
        except Exception as e:
            QMessageBox.warning(self, "Snap grid", str(e))

    def draw(self, *_):
        while self.grid.count():
            self.grid.takeAt(0).widget().deleteLater()
        if not self.screens:
            self.grid.addWidget(label("No connected display"), 0, 0)
            return
        m = self.screens[self.display.currentIndex()]
        area = desk.geometry(m, "Maximize work area", 0)
        pattern = self.pattern.currentText()
        if pattern == "Draw a zone":
            self.grid.addWidget(button("Draw a rectangle on screen", self.custom), 0, 0)
            return
        for i, rect in enumerate(h.rectangles(area, pattern)):
            x, y, w, height = rect
            b = button(
                f"{i + 1:02d}    /    {w} × {height}", lambda r=rect: self.place(r)
            )
            b.setMinimumHeight(90)
            b.setStyleSheet(
                "background:#143537;border:1px solid #4c9f95;color:#a8f8dd;font-size:16px"
            )
            from PySide6.QtWidgets import QSizePolicy

            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            if pattern == "Stack":
                self.grid.addWidget(b, max(0, i - 1), min(1, i), 2 if i == 0 else 1, 1)
            else:
                self.grid.addWidget(
                    b,
                    i // 2 if pattern == "Quarters" else 0,
                    i % 2 if pattern == "Quarters" else i,
                )

    def custom(self):
        import capture

        self.hide()
        try:
            box = capture.region()
            if box:
                self.place(tuple(map(int, __import__("re").findall(r"-?\d+", box))))
            else:
                self.show()
        except Exception as ex:
            self.show()
            QMessageBox.warning(self, "Draw", str(ex))

    def place(self, rect):
        try:
            if not self.names.currentData():
                raise ValueError("Select a window")
            desk.position(self.core, self.names.currentData(), rect)
            self.accept()
        except Exception as e:
            self.show()
            QMessageBox.warning(self, "Snap grid", str(e))
