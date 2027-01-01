"""Control center, opt-in personalities and portable desktop settings."""

from copy import deepcopy
import json
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget,
    QLineEdit,
    QListWidget,
    QTabWidget,
    QAbstractItemView,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox,
    QFileDialog,
    QComboBox,
    QGridLayout,
)
from PySide6.QtCore import Qt
from studio import button, label, row
import design as d, harbor as h

PRESETS = {
    "Aurelian": (
        "Lagoon",
        "Personal",
        "Coast and five fixed desktops. Use Restore for your saved configuration.",
    ),
    "Minimal": ("Graphite", "Balanced", "Small panel with no media, taskbar or tray."),
    "Developer": (
        "Glacier",
        "Personal",
        "Master layout, resources and development workspaces.",
    ),
    "Studio": (
        "Sunbeam",
        "Personal",
        "Floating windows, warm colors and room for references.",
    ),
    "Gaming": ("Ember", "Performance", "Tight gaps, still wallpaper and no panel."),
    "Glass": (
        "Iris",
        "Personal",
        "Translucent panel and terminal, softer window corners.",
    ),
    "Tokyo": (
        "Afterrain",
        "Personal",
        "Lavender accents and a twilight train platform.",
    ),
    "Focus": (
        "Cedar",
        "Balanced",
        "Single-purpose desktop without a panel or animations.",
    ),
    "Laptop": (
        "Moss",
        "Battery saver",
        "Brightness, battery, still backgrounds and slower sampling.",
    ),
    "Classic": ("Midnight", "Balanced", "Bottom taskbar and freely movable windows."),
}


def preset(s, name):
    out = deepcopy(s)
    base = d.defaults()
    theme, mode, _ = PRESETS[name]
    out["theme"] = theme
    out["themes"][theme] = base["themes"][theme]
    out["plus"].update(mode=mode, strips=base["plus"]["strips"], labels={})
    out["flags"].update(
        {
            k: v
            for k, v in base["flags"].items()
            if k
            not in (
                "Natural scrolling",
                "System info at login",
                "Mouse controls",
                "Swipe desktops",
                "Resize edges",
            )
        }
    )
    out["sliders"].update(
        {k: v for k, v in base["sliders"].items() if k != "Lock after (min)"}
    )
    out["choices"].update(Layout="dwindle", Panel="Top")
    f = out["flags"]
    p = out["plus"]
    a = out["sliders"]
    if name == "Developer":
        f["Show resources"] = True
        out["choices"]["Layout"] = "master"
        p["labels"] = {"1": "Code", "2": "Shell", "3": "Docs"}
    if name == "Minimal":
        f.update(
            dict.fromkeys(["Running apps", "Show tray", "Media title", "Date"], False)
        )
    if name in ("Studio", "Classic"):
        f["Float new apps"] = True
    if name == "Classic":
        out["choices"]["Panel"] = "Bottom"
    if name in ("Focus", "Gaming"):
        f.update({"Show panel": False, "Animations": False})
    if name == "Gaming":
        a.update({"Inside gap": 0, "Outside gap": 0, "Corner radius": 0})
    if name == "Glass":
        a.update({"Terminal opacity %": 57, "Panel opacity %": 53, "Corner radius": 22})
    if name == "Laptop":
        f.update({"Brightness": True, "Media title": False})
    d.validate(out)
    return out


def exchange(s):
    # Never include user commands, file paths, device identities or permission decisions.
    pack = h.scene(s)
    pack.update(outputs={}, labels={})
    if pack["palette"]["wall"] not in d.WALLS:
        raise ValueError("Choose bundled artwork to export a portable profile.")
    return dict(
        version=5,
        harbor_strips=s["plus"]["harbor_strips"],
        scene=pack,
        strips=s["plus"]["strips"],
        keys=s["plus"]["keys"],
    )


def unpack(s, data):
    fields = {"version", "scene", "strips", "keys"}
    if data.get("version") == 5:
        fields.add("harbor_strips")
    if set(data) != fields or data["version"] not in (3, 5):
        raise ValueError("Invalid profile")
    keys = data["keys"]
    if not isinstance(keys, dict):
        raise ValueError("Invalid profile shortcuts")
    if set(keys) == set(h.TOOLS) - {"recent", "cinema", "gaming", "locksmith"}:
        keys = {**s["plus"]["keys"], **keys}
    out = h.compose(s, data["scene"], True)
    out["plus"].update(
        strips=data["strips"],
        harbor_strips=data.get("harbor_strips", s["plus"]["harbor_strips"]),
        keys=keys,
        labels=s["plus"]["labels"],
        outputs=s["plus"]["outputs"],
    )
    d.validate(out)
    return out


NAMES = [
    "TIDE",
    "Workspaces",
    "Apps",
    "Clock + date",
    "Music",
    "CPU",
    "RAM",
    "Tray",
    "Network",
    "Bluetooth",
    "Audio",
    "Brightness",
    "Battery",
    "Settings",
    "Power",
]


def order_editor(win, key):
    modules = h.MODULES if key == "strips" else h.HARBOR_MODULES
    names = [*NAMES, "Harbor drawer"]
    boxes = []
    hbox = QHBoxLayout()

    class Strip(QListWidget):
        def keyPressEvent(self, event):
            offsets = {
                Qt.Key_Left: (-1, 0),
                Qt.Key_Right: (1, 0),
                Qt.Key_Up: (0, -1),
                Qt.Key_Down: (0, 1),
            }
            pos = self.currentRow()
            if (
                event.modifiers() != Qt.ControlModifier
                or event.key() not in offsets
                or pos < 0
            ):
                return super().keyPressEvent(event)
            dx, dy = offsets[event.key()]
            i = boxes.index(self) + dx
            if not 0 <= i < len(boxes):
                return
            target = boxes[i]
            row = min(pos, target.count()) if dx else pos + dy
            if not dx and not 0 <= row < self.count():
                return
            target.insertItem(row, self.takeItem(pos))
            target.setFocus()
            target.setCurrentRow(row)
            collect()

        def dropEvent(self, e):
            if e.source() not in boxes:
                return
            super().dropEvent(e)
            from PySide6.QtCore import QTimer

            QTimer.singleShot(0, collect)

    def collect():
        cols = [
            [modules[names.index(box.item(j).text())] for j in range(box.count())]
            for box in boxes
        ]
        if sorted(sum(cols, [])) == sorted(modules):
            win.s["plus"][key] = cols

    for name, values in zip(["Left", "Center", "Right"], win.s["plus"][key]):
        col = QVBoxLayout()
        box = Strip()
        boxes.append(box)
        box.addItems([names[modules.index(k)] for k in values])
        box.setDragDropMode(QAbstractItemView.DragDrop)
        box.setDefaultDropAction(Qt.MoveAction)
        box.setDragDropOverwriteMode(False)
        box.setMinimumHeight(182)
        col.addWidget(label(name, "note"))
        col.addWidget(box)
        hbox.addLayout(col)
    return hbox


def build(win, v):
    core = win.core
    v.addLayout(
        row(
            button(
                "Listening Room", lambda: core.open_app([core.BIN, "music"]), "main"
            ),
            button("Desktop widgets", lambda: core.open_app([core.BIN, "widgets"])),
            button("Preview", lambda: preview(win.s)),
        )
    )
    v.addLayout(
        row(
            *[
                button(title, lambda a=a: core.open_app([core.BIN, a]))
                for title, a in [("Task View", "tasks"), ("Recent activity", "recent")]
            ],
            button("Lock screen", lambda: win.go(8)),
            button("Play modes", lambda: win.go(9)),
        )
    )
    find = QLineEdit()
    find.setPlaceholderText("Search all settings, shortcuts and tools…")
    v.addWidget(find)
    results = QComboBox()
    results.hide()
    v.addWidget(results)

    def search(query):
        results.clear()
        results.setMaxVisibleItems(12)
        for i, tab in enumerate(win.titles):
            items = [tab]
            if i != 7:
                for obj in win.stack.widget(i).findChildren(QWidget):
                    if obj.metaObject().className() in (
                        "QLabel",
                        "QCheckBox",
                        "QPushButton",
                    ):
                        items.append(obj.text())
                    if isinstance(obj, QComboBox):
                        items.extend(obj.itemText(j) for j in range(obj.count()))
            else:
                items += [
                    "Music",
                    "Desktop widgets",
                    "Panel order",
                    "Keyboard",
                    *PRESETS,
                ]
            for item in dict.fromkeys(items):
                if query.casefold() in item.casefold():
                    results.addItem(tab + "    /    " + item[:65], (i, item))
        results.setVisible(bool(query))
        results.setPlaceholderText("No results")

    def open_result(i):
        if i >= 0 and results.itemData(i) is not None:
            tab, item = results.itemData(i)
            win.go(tab)
            if tab == 6 and win.category.findText(item) >= 0:
                win.category.setCurrentText(item)

    results.activated.connect(open_result)
    find.textChanged.connect(search)
    find.returnPressed.connect(lambda: open_result(results.currentIndex()))

    def preview(s):
        import panel

        win.desktop = panel.Desktop(core, s)
        win.desktop.showFullScreen()

    def apply(fn):
        try:
            if (
                QMessageBox.question(
                    win,
                    "Apply and reopen",
                    "Replace the current desktop settings and reopen Studio? Save any unsaved work first.",
                )
                != QMessageBox.Yes
            ):
                return
            core.apply(fn(), win.version)
            core.open_app([core.BIN, "settings"])
            win.close()
        except Exception as e:
            QMessageBox.warning(win, "Profile", str(e))

    v.addWidget(label("PERSONALITIES", "section"))
    picker = QComboBox()
    picker.addItems(PRESETS)
    note = label(PRESETS["Aurelian"][2], "note")
    note.setWordWrap(True)
    picker.currentTextChanged.connect(lambda x: note.setText(PRESETS[x][2]))
    current = lambda: preset(win.s, picker.currentText())
    v.addLayout(
        row(
            picker,
            button("Preview look", lambda: preview(current())),
            button("Apply look", lambda: apply(current)),
        )
    )
    v.addWidget(note)

    def export():
        p = QFileDialog.getSaveFileName(
            win, "Save portable profile", "TIDE.json", "Profiles (*.json)"
        )[0]
        if p:
            try:
                core.atomic(Path(p), json.dumps(exchange(win.s), indent=2))
            except Exception as e:
                QMessageBox.warning(win, "Export", str(e))

    def load():
        p = QFileDialog.getOpenFileName(
            win, "Import trusted profile", "", "Profiles (*.json)"
        )[0]
        if p:
            apply(lambda: unpack(win.s, h.read(Path(p))))

    v.addLayout(
        row(
            button(
                "Restore my setup",
                lambda: apply(lambda: core.state(core.ROOT / "personal")),
            ),
            button("Export profile", export),
            button("Import profile", load),
        )
    )
    v.addWidget(label("PANEL ORDER    /    DRAG OR USE CTRL + ARROWS", "section"))
    editors = QTabWidget()
    for name, key in (("Waybar", "strips"), ("Harbor", "harbor_strips")):
        page = QWidget()
        page.setLayout(order_editor(win, key))
        editors.addTab(page, name)
    editors.setCurrentIndex(int(win.s["plus"]["enabled"]["harbor"]))
    v.addWidget(editors)
    v.addWidget(
        label(
            "Enable custom Harbor order in Extensions. Apply changes to save both layouts.",
            "note",
        )
    )
    v.addWidget(label("KEYBOARD    /    SELECT A KEY", "section"))
    grid = QGridLayout()
    v.addLayout(grid)
    mods = QComboBox()
    mods.addItems(["SUPER", "SUPER+ALT", "SUPER+CTRL", "SUPER+SHIFT"])
    v.addWidget(mods)
    out = label("Select a key to inspect it.", "note")
    v.addWidget(out)

    def explain(key):
        full = mods.currentText() + "+" + key
        used = {
            **d.KEYS,
            **{k: title for k, (title, _) in {**d.EXTRAS, **h.bindings(win.s)}.items()},
            **{c["key"]: c["name"] for c in win.s["combos"]},
        }
        out.setText(
            full
            + "    /    "
            + used.get(full, "Reserved" if full in d.RESERVED else "Available")
        )
        if full in h.bindings(win.s):
            win.go(6)
            win.category.setCurrentIndex(0)
        elif full not in used and full not in d.RESERVED:
            win.go(2)
            win.edit(True, full)

    for i, keys in enumerate(
        [
            [f"F{x}" for x in range(1, 13)],
            *map(list, ["1234567890", "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"]),
        ]
    ):
        for j, key in enumerate(keys):
            b = button(key, lambda k=key: explain(k))
            b.setStyleSheet("padding:5px")
            grid.addWidget(b, i, j)
    v.addStretch()
