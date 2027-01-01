"""Interactive Horizon settings, with lazy page construction and generation checks."""

import json
import marketplace, updates
from copy import deepcopy
from pathlib import Path

from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QStackedWidget,
    QScrollArea,
    QFrame,
    QListWidget,
    QLineEdit,
    QComboBox,
    QCheckBox,
    QSpinBox,
    QPlainTextEdit,
    QFileDialog,
    QMessageBox,
    QColorDialog,
)
import horizon as h
import horizon_tools as tools
import stations, prism, center, design, bridge, harbor
from studio import label, button, row, stylesheet, Picture


def note(text):
    x = label(text, "note")
    x.setWordWrap(True)
    return x


def switch(title, opts, key):
    x = QCheckBox(title)
    x.setChecked(opts[key])
    x.toggled.connect(lambda on: opts.update({key: on}))
    return x


def combo(values, initial, fn):
    box = QComboBox()
    box.addItems(values)
    box.setCurrentText(initial)
    box.currentTextChanged.connect(fn)
    return box


class Hub(QWidget):
    def __init__(self, core, action="horizon"):
        super().__init__()
        self.core = core
        self.action = action
        self.version = core.LIVE.resolve()
        self.s = core.state()
        self.p = self.s["plus"]
        self.h = self.p["horizon"]
        self.e = self.p["enabled"]
        self.setObjectName("surface")
        self.setWindowTitle("TIDE  /  Horizon")
        self.resize(1060, 804)
        self.setStyleSheet(
            stylesheet("#85e9ca")
            + """
        QListWidget#pages {padding:0px;background:transparent;border:none;outline:none;color:#b5c9cc}
        QListWidget#pages::item {padding:9px 12px;margin-bottom:2px}
        QListWidget#pages::item:selected {background:#183431;color:#85e9ca}
        QLabel#swatch {padding:12px;border-radius:9px;font-weight:bold}
        QLabel#metric {font-size:18px;font-weight:bold}
        QFrame#card {background:#19282e;border:1px solid #263941;border-radius:12px}
        """
        )
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        rail = QFrame()
        rail.setFixedWidth(207)
        rail.setObjectName("rail")
        nav = QVBoxLayout(rail)
        nav.setContentsMargins(17, 26, 17, 19)
        nav.addWidget(label(" ≋  TIDE", "brand"))
        nav.addWidget(label("   HORIZON    /    5.0", "note"))
        nav.addSpacing(16)
        self.pages = QListWidget()
        self.pages.setObjectName("pages")
        nav.addWidget(self.pages)
        nav.addWidget(self.btn("Open Studio", lambda: self.launch("settings")))
        outer.addWidget(rail)
        body = QVBoxLayout()
        body.setContentsMargins(24, 22, 30, 18)
        self.heading = label("", "title")
        body.addLayout(
            row(self.heading, None, self.btn("Apply changes", self.save, True))
        )
        body.addSpacing(10)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.status = note("Settings stay local. Apply saves all pages together.")
        body.addWidget(self.status)
        outer.addLayout(body, 1)
        self.builders = {
            "Home": self.home,
            "Harbor": self.harbor,
            "Panel order": self.order,
            "Prism": self.colors,
            "Displays": lambda v: v.addWidget(stations.Displays(self)),
            "Spaces": self.spaces,
            "Automation": self.automation,
            "Shortcuts": self.keys,
            "Sound & devices": lambda v: tools.connections(self, v),
            "Notifications": lambda v: tools.alerts(self, v),
            "Play & capture": lambda v: tools.entertainment(self, v),
            "Utilities": self.utilities,
            "Notes": self.notes,
            "Assistant": lambda v: tools.ai(self, v),
            "Marketplace": lambda v: marketplace.page(self, v),
            "Updates": lambda v: updates.page(self, v),
            "Profiles": self.profiles,
            "Recovery": self.recovery,
        }
        self.loaded = {}
        self.pages.addItems(list(self.builders))
        self.pages.currentTextChanged.connect(
            lambda page: self.guard(lambda: self.show_page(page))
        )
        self.go(
            "Notifications"
            if action == "alerts5"
            else action
            if action in self.builders
            else "Home"
        )

    def go(self, page):
        self.pages.setCurrentRow(list(self.builders).index(page))

    def show_page(self, page):
        if page not in self.loaded:
            area = QScrollArea()
            area.setWidgetResizable(True)
            content = QWidget()
            v = QVBoxLayout(content)
            v.setContentsMargins(0, 5, 8, 10)
            v.setSpacing(13)
            self.builders[page](v)
            v.addStretch(1)
            area.setWidget(content)
            self.stack.addWidget(area)
            self.loaded[page] = area
        self.stack.setCurrentWidget(self.loaded[page])
        self.heading.setText("Your desktop" if page == "Home" else page)

    def guard(self, fn):
        try:
            return fn()
        except Exception as err:
            self.status.setText(str(err)[:300] or type(err).__name__)

    def btn(self, title, fn, main=False):
        return button(title, lambda: self.guard(fn), "main" if main else "")

    def launch(self, cmd):
        if (
            cmd in ("devices", "capture-tools", "overview")
            and not self.core.state()["plus"]["enabled"][cmd]
        ):
            raise ValueError(
                "Turn on " + harbor.TOOLS[cmd][1] + " under Studio → Extensions first."
            )
        self.core.open_app([self.core.BIN, cmd])

    def check(self):
        if self.version != self.core.LIVE.resolve():
            raise ValueError("Settings changed elsewhere. Reopen Horizon to continue.")

    def saved(self):
        self.version = self.core.LIVE.resolve()
        self.status.setText("Saved. Use tide undo to return to the previous settings.")

    def save(self):
        self.check()
        keys = self.h["hotkeys"]
        canonical = {k: design.key(x) for k, x in keys.items()}
        taken = set(harbor.bindings(self.s)) | {g["key"] for g in self.s["combos"]}
        conflicts = taken.intersection(canonical.values())
        if conflicts:
            raise ValueError(
                "Shortcut already assigned · " + ", ".join(sorted(conflicts))
            )
        keys.update(canonical)
        self.core.apply(self.s, self.version)
        self.saved()

    def home(self, v):
        s = self.s
        theme = s["theme"]
        art = s["themes"][theme]["wall"]
        v.addLayout(
            row(
                label("ACTIVE THEME     /     " + theme.upper(), "section"),
                None,
                self.btn("Choose wallpaper", lambda: self.launch("gallery")),
            )
        )
        picture = Picture()
        picture.title = art if art in design.WALLS else "Custom"
        picture.setFixedHeight(222)
        picture.image = QPixmap(str(self.core.wall(art)))
        v.addWidget(picture)
        g = QGridLayout()
        for i, (title, value, target) in enumerate(
            [
                ("PANEL", "Harbor" if self.e["harbor"] else "Waybar", "Harbor"),
                ("COLOR", "Prism  ·  " + self.h["scheme"], "Prism"),
                ("WORKFLOW", self.p["play_mode"], "Spaces"),
            ]
        ):
            f = QFrame()
            f.setObjectName("card")
            col = QVBoxLayout(f)
            col.setContentsMargins(16, 16, 16, 15)
            col.addWidget(label(title, "section"))
            col.addWidget(label(value, "metric"))
            col.addSpacing(6)
            col.addWidget(self.btn("Open " + target, lambda name=target: self.go(name)))
            g.addWidget(f, 0, i)
        v.addLayout(g)
        v.addSpacing(6)
        v.addWidget(label("QUICK ACCESS", "section"))
        v.addLayout(
            row(
                *(
                    self.btn(name, lambda x=x: self.launch(x))
                    for name, x in [
                        ("Listening Room", "music"),
                        ("Widgets", "widgets"),
                        ("Task View", "tasks"),
                        ("Palette", "palette5"),
                        ("Snap grid", "zones"),
                    ]
                )
            )
        )
        v.addWidget(
            note(
                "Prefer the original setup? Leave Harbor off and Prism on Original. You can save a checkpoint in Recovery before experimenting."
            )
        )

    def harbor(self, v):
        g = QGridLayout()
        for i, key in enumerate(
            (
                "harbor",
                "multi_bar",
                "bar_tray",
                "repeat_tray",
                "local_apps",
                "bar_order",
            )
        ):
            g.addWidget(switch(bridge.OPTIONS[key], self.e, key), i // 2, i % 2)
        g.addWidget(switch("Show tray", self.s["flags"], "Show tray"), 3, 0)
        g.addWidget(switch("Listen for compositor events", self.h, "events"), 3, 1)
        v.addLayout(g)
        v.addWidget(label("OUTPUT OVERRIDES    /    *  ALL DISPLAYS", "section"))
        self.outputs = QComboBox()
        self.outputs.addItems(
            sorted(
                {
                    "*",
                    *self.h["panels"],
                    *(m["name"] for m in stations.monitors(self.core)),
                }
            )
        )
        self.outputs.setCurrentText("*")
        v.addLayout(
            row(
                self.outputs,
                self.btn("Reset output", self.reset_output),
                self.btn("Panel order", lambda: self.go("Panel order")),
            )
        )
        self.editor = QVBoxLayout()
        v.addLayout(self.editor)
        self.outputs.currentTextChanged.connect(self.edit_panel)
        self.edit_panel(self.outputs.currentText())

    def reset_output(self):
        name = self.outputs.currentText()
        self.h["panels"].pop(name, None)
        self.edit_panel(name)

    def edit_panel(self, name):
        if self.editor.count():
            self.editor.takeAt(0).widget().deleteLater()
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        self.editor.addWidget(w)
        panels = self.h["panels"]
        b = deepcopy(panels.get(name, panels.get("*", h.panel())))

        def setkey(key, value):
            b[key] = value
            panels[name] = b

        grid = QGridLayout()
        for i, (key, options) in enumerate(
            [
                ("edge", h.EDGES),
                ("style", h.STYLES),
                ("hide", ["Never", "Always", "Fullscreen"]),
                ("height", (42, 90)),
                ("margin", (0, 64)),
                ("spacing", (0, 30)),
                ("opacity", (10, 100)),
            ]
        ):
            if type(options) == list:
                ctl = combo(options, b[key], lambda val, k=key: setkey(k, val))
            else:
                ctl = QSpinBox()
                ctl.setRange(*options)
                ctl.setValue(b[key])
                ctl.valueChanged.connect(lambda val, k=key: setkey(k, val))
            grid.addWidget(label(key.title(), "note"), i // 2, 2 * (i % 2))
            grid.addWidget(ctl, i // 2, 2 * (i % 2) + 1)
        dock = QCheckBox("Opposite-edge app dock")
        dock.setChecked(b["dock"])
        dock.toggled.connect(lambda x: setkey("dock", x))
        grid.addWidget(dock, 3, 3)
        v.addLayout(grid)
        v.addWidget(label("STATUS BUTTON ACTIONS", "section"))
        grid = QGridLayout()
        for i, title in enumerate(
            ["Left", "Middle", "Right", "Scroll up", "Scroll down"]
        ):
            grid.addWidget(label(title, "note"), 0, i)
            grid.addWidget(
                combo(
                    h.ACTIONS,
                    b["actions"][i],
                    lambda val, i=i: setkey(
                        "actions", b["actions"][:i] + [val] + b["actions"][i + 1 :]
                    ),
                ),
                1,
                i,
            )
        v.addLayout(grid)
        for key in ("pinned", "hidden"):
            field = QLineEdit(b[key])
            field.setPlaceholderText("Tray IDs, separated by commas")
            field.textChanged.connect(lambda text, k=key: setkey(k, text))
            v.addLayout(row(label(key.title(), "note"), field))
        order = label("Output order" if b["order"] else "Shared order", "note")

        def copy(use):
            setkey("order", deepcopy(self.p["harbor_strips"]) if use else [])
            order.setText("Output order" if use else "Shared order")

        v.addLayout(
            row(
                order,
                None,
                self.btn("Copy current Harbor order", lambda: copy(True)),
                self.btn("Follow shared order", lambda: copy(False)),
            )
        )

    def order(self, v):
        v.addWidget(switch("Use custom Harbor order", self.e, "bar_order"))
        v.addWidget(
            note(
                "Drag modules across columns or select a module and press Ctrl + arrow keys. Disabled modules keep their place."
            )
        )
        v.addLayout(center.order_editor(self, "harbor_strips"))
        v.addWidget(
            note(
                "To pin this arrangement to one screen, open Harbor, choose the display and copy the current order."
            )
        )

    def colors(self, v):
        v.addWidget(switch("Extract accent from wallpaper", self.e, "accent"))
        original = deepcopy(self.s)
        original["plus"]["horizon"]["scheme"] = "Original"
        base = harbor.effective(original, self.core.LIVE / "wall.png")["themes"][
            self.s["theme"]
        ]
        g = QGridLayout()
        buttons = {}

        def select(style):
            self.h["scheme"] = style
            for k, b in buttons.items():
                p = prism.palette(base, k)
                b.setStyleSheet(
                    "QPushButton {background:#%s;color:#%s;border:2px solid #%s;font-weight:bold;font-size:16px}"
                    % (p["base"], p["accent"], p["accent"] if k == style else "34464f")
                )

        for i, key in enumerate(h.PALETTES):
            b = self.btn(key, lambda k=key: select(k))
            b.setFixedHeight(72)
            buttons[key] = b
            g.addWidget(b, i // 3, i % 3)
        select(self.h["scheme"])
        v.addLayout(g)
        v.addWidget(label("EXPORT COLOR FILES", "section"))
        v.addWidget(
            note(
                "Include or import the files in each app yourself. Disabling an export removes its generated file on the next desktop refresh."
            )
        )
        grid = QGridLayout()
        for i, key in enumerate(h.TARGETS):
            b = QCheckBox(key)
            targets = self.h["binds"]
            b.setChecked(key in targets)
            b.toggled.connect(
                lambda on, k=key: targets.append(k) if on else targets.remove(k)
            )
            grid.addWidget(b, i // 4, i % 4)
        v.addLayout(grid)

        def folder():
            self.check()
            path = prism.sync(
                self.core,
                harbor.effective(self.core.state(), self.core.LIVE / "wall.png"),
            )
            path.mkdir(exist_ok=True)
            self.core.open_app(["xdg-open", path])

        v.addLayout(row(None, self.btn("Open saved exports", folder)))

    def automation(self, v):
        v.addWidget(label("TASK VIEW", "section"))
        v.addLayout(
            row(
                label("Hot corner"),
                combo(
                    ["Off", "Top left", "Top right"],
                    self.h["corner"],
                    lambda key: self.h.update(corner=key),
                ),
            )
        )
        v.addWidget(
            note(
                "Hold the pointer in the corner for one second. Move it away to reset."
            )
        )
        v.addWidget(label("NIGHT LIGHT", "section"))
        night = QSpinBox()
        night.setRange(0, 24)
        night.setSpecialValueText("Off")
        night.setValue(self.h["night"])
        night.valueChanged.connect(lambda n: self.h.update(night=n))
        v.addLayout(row(label("Begin at hour 1–24, end at 07:00"), night))
        v.addWidget(
            note(
                "Uses hyprsunset at 4000 K. Use 24 for midnight. Do not run a second instance."
            )
        )
        v.addWidget(label("WALLPAPER BY WORKSPACE", "section"))
        v.addWidget(
            note(
                "Follow the focused desktop across all screens. Separate display wallpapers take priority."
            )
        )
        grid = QGridLayout()
        art = self.h["workspace_art"]
        for i in range(10):
            k = str(i + 1)
            grid.addWidget(label(k), i // 2, 2 * (i % 2))
            grid.addWidget(
                combo(
                    ["Follow theme", *design.WALLS],
                    art.get(k, "Follow theme"),
                    lambda a, k=k: (
                        art.pop(k, None) if a == "Follow theme" else art.update({k: a})
                    ),
                ),
                i // 2,
                2 * (i % 2) + 1,
            )
        v.addLayout(grid)

    def spaces(self, v):
        v.addWidget(label("SAVE A WORKSPACE ARRANGEMENT", "section"))
        v.addWidget(
            note(
                "Save your applied theme, panel order, play mode, workspaces and floating window positions. Matching uses application class. No documents or titles are saved."
            )
        )
        name = QLineEdit()
        name.setPlaceholderText("Name this space")
        group = QComboBox()
        group.addItem("No startup group", "")
        for g in self.s["combos"]:
            if not g["temporary"]:
                group.addItem(g["name"], g["id"])
        spaces = QListWidget()
        spaces.setMinimumHeight(205)
        spaces.addItems(h.get_spaces(self.core))

        def store():
            self.check()
            key = name.text().strip()
            if key in h.get_spaces(self.core) and not self.confirm(
                "Replace this space?"
            ):
                return
            n = h.save_space(self.core, key, group.currentData())
            spaces.clear()
            spaces.addItems(h.get_spaces(self.core))
            self.status.setText(f"Saved {n} windows.")

        def recall():
            self.check()
            if spaces.currentItem() and self.confirm(
                "Recall this space and discard any unsaved edits? Linked app groups may launch if enabled."
            ):
                h.restore_space(self.core, spaces.currentItem().text())
                self.close()

        v.addLayout(row(name, group, self.btn("Save space", store, True)))
        v.addWidget(spaces)
        v.addLayout(
            row(
                self.btn("Recall selected", recall),
                self.btn("Workspace overview", lambda: self.launch("overview")),
                self.btn("Task View", lambda: self.launch("tasks")),
            )
        )
        v.addWidget(
            note(
                "App group launches require the linked group switch in Studio → Extensions. Slow applications may need a second manual placement."
            )
        )

    def keys(self, v):
        v.addWidget(
            switch("Allow live window previews in Mission Control", self.h, "live")
        )
        v.addWidget(
            switch(
                "Swipe horizontally with four fingers to change workspace",
                self.h,
                "gestures",
            )
        )
        v.addWidget(
            note(
                "Mission Control needs Quickshell and screencopy access. Privacy mode blocks live previews. Shortcuts below are independent of your existing bindings."
            )
        )
        g = QGridLayout()
        entries = self.h["hotkeys"]
        for i, (name, (key, cmd)) in enumerate(h.KEYS.items()):
            field = QLineEdit(entries.get(name, key))
            on = QCheckBox(name)
            on.setChecked(name in entries)
            field.setEnabled(on.isChecked())
            on.toggled.connect(field.setEnabled)
            on.toggled.connect(
                lambda enabled, k=name, x=field: (
                    entries.update({k: x.text()}) if enabled else entries.pop(k, None)
                )
            )
            field.textEdited.connect(lambda text, k=name: entries.update({k: text}))
            g.addWidget(on, i, 0)
            g.addWidget(field, i, 1)
            g.addWidget(self.btn("Open", lambda x=cmd: self.launch(x)), i, 2)
        v.addLayout(g)

    def utilities(self, v):
        v.addWidget(label("PALETTE", "section"))
        v.addWidget(
            note(
                "Try a calculation, 32 GB to MB, timer 25m, vol 40, emoji moon, theme Lagoon, or workspace 3."
            )
        )
        v.addLayout(
            row(
                self.btn("Command palette", lambda: self.launch("palette5"), True),
                self.btn("Task View", lambda: self.launch("tasks")),
                self.btn("Lock styles", lambda: self.launch("locksmith")),
            )
        )
        value = QLineEdit()
        value.setPlaceholderText("Hex color")

        def pick():
            c = QColorDialog.getColor(parent=self)
            if c.isValid():
                value.setText(c.name())

        def screen():
            import re

            color = tools.run_checked(["hyprpicker", "-n"])
            if re.fullmatch("#[0-9a-fA-F]{6}", color):
                value.setText(color)

        def copy():
            tools.run_checked(["wl-copy", "--", value.text()])

        v.addWidget(label("COLOR", "section"))
        v.addLayout(
            row(
                value,
                self.btn("Choose", pick),
                self.btn("Pick from screen", screen),
                self.btn("Copy", copy),
            )
        )
        v.addWidget(label("PIN TO DESKTOP", "section"))
        v.addLayout(
            row(
                *(
                    self.btn(x, lambda k=k: self.launch(k))
                    for x, k in [
                        ("Image", "pin"),
                        ("Clipboard image", "clipboard"),
                        ("Screen region", "snip"),
                    ]
                )
            )
        )

    def notes(self, v):
        file = self.core.ROOT / "notes.txt"
        q = QPlainTextEdit()
        q.setMinimumHeight(330)
        if file.exists():
            q.setPlainText(file.read_text())
        v.addWidget(
            note(
                "A local scratchpad. Save explicitly to keep these notes across sessions."
            )
        )
        v.addWidget(q)

        def save():
            self.core.atomic(file, q.toPlainText())
            self.status.setText("Notes saved locally.")

        v.addLayout(row(None, self.btn("Save notes", save, True)))

    def confirm(self, text):
        return QMessageBox.question(self, "TIDE", text) == QMessageBox.Yes

    def profiles(self, v):
        v.addWidget(label("PORTABLE PROFILES", "section"))
        v.addWidget(
            note(
                "Share a bundled wallpaper, theme, both panel orders and extension shortcuts. Host display rules, app groups and history stay here."
            )
        )

        def write():
            data = center.exchange(self.core.state())
            path, _ = QFileDialog.getSaveFileName(
                self, "Export applied settings", "TIDE.json", "Profiles (*.json)"
            )
            if path:
                self.core.atomic(Path(path), json.dumps(data, indent=2))

        def read():
            self.check()
            path, _ = QFileDialog.getOpenFileName(
                self, "Review profile", "", "Profiles (*.json)"
            )
            if not path:
                return
            if Path(path).stat().st_size > 262144:
                raise ValueError("Profile too large")
            out = center.unpack(self.core.state(), json.loads(Path(path).read_text()))
            if self.confirm(
                f"Apply {out['theme']} with its panel layout and shortcut assignments? This closes Horizon."
            ):
                self.core.apply(out, self.version)
                self.close()

        v.addLayout(
            row(self.btn("Export current", write), self.btn("Review and import", read))
        )
        v.addWidget(label("BUILT-IN COLLECTION", "section"))
        grid = QGridLayout()
        for i, name in enumerate(design.THEMES):
            b = self.btn(name, lambda k=name: self.select_theme(k))
            p = self.s["themes"][name]
            b.setStyleSheet(
                "background:#" + p["base"] + ";color:#" + p["accent"] + ";padding:16px;"
            )
            grid.addWidget(b, i // 4, i % 4)
        v.addLayout(grid)

    def select_theme(self, key):
        self.s["theme"] = key
        self.status.setText(
            "Selected " + key + ". Apply and reopen to refresh previews."
        )

    def recovery(self, v):
        v.addWidget(
            note(
                "Checkpoints include applied preferences, permanent app groups, widget layouts and Listening Room settings. They do not copy media or wallpapers. Keep these private."
            )
        )
        boxes = QListWidget()
        boxes.setMinimumHeight(225)

        def refresh():
            boxes.clear()
            boxes.addItems(
                sorted(
                    [
                        x.parent.name
                        for x in (self.core.ROOT / "checkpoints").glob("*/complete")
                    ],
                    reverse=True,
                )
            )

        def save():
            h.backup(self.core)
            refresh()

        def restore():
            self.check()
            if boxes.currentItem() and self.confirm(
                "Quit Listening Room before restoring. Continue and discard unsaved edits?"
            ):
                h.restore(self.core, boxes.currentItem().text())
                self.close()

        refresh()
        v.addWidget(boxes)
        v.addLayout(
            row(
                self.btn("Create checkpoint", save, True),
                self.btn("Restore selected", restore),
            )
        )
        v.addWidget(
            note(
                "A restore creates a safety checkpoint first. Run tide personal for your original personal settings or tide undo for the previous configuration."
            )
        )


def run(core, action):
    app = QApplication(["tide-horizon"])
    app.setDesktopFileName("tide-horizon")
    app.setStyleSheet(stylesheet("#85e9ca"))
    if action == "zones":
        active = json.loads(core.control("-j", "activewindow") or "{}")
        win = stations.Zones(core, active.get("address"))
    elif action == "palette5":
        win = tools.Palette(core)
    else:
        win = Hub(core, action)
    win.show()
    app.exec()
