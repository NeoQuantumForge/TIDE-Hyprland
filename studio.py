"""TIDE Studio • local Qt settings and clock."""

import hashlib
import os
from pathlib import Path
from uuid import uuid4
from datetime import datetime
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPixmap, QImageReader, QPainter, QColor, QPainterPath
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QFrame,
    QHBoxLayout,
    QVBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QLineEdit,
    QSpinBox,
    QComboBox,
    QCheckBox,
    QPlainTextEdit,
    QFileDialog,
    QMessageBox,
    QColorDialog,
    QDialog,
    QListWidget,
    QScrollArea,
)
import design as d


def label(text, kind=""):
    w = QLabel(text)
    w.setObjectName(kind)
    w.setTextFormat(Qt.PlainText)
    return w


def button(text, fn, kind=""):
    w = QPushButton(text)
    w.setCursor(Qt.PointingHandCursor)
    w.setObjectName(kind)
    w.clicked.connect(lambda checked=False: fn())
    return w


def row(*items):
    h = QHBoxLayout()
    for item in items:
        if item is None:
            h.addStretch()
        else:
            h.addWidget(item)
    return h


def stylesheet(color):
    return """
QWidget {color:#edf5f7;font-family:"Inter","DejaVu Sans",sans-serif;font-size:14px;}
QWidget#surface,QDialog,QScrollArea,QScrollArea>QWidget>QWidget {background:#11191e;}
QFrame#rail {background:#0b1216;border-right:1px solid #233138;}
QLabel#title {font-size:27px;font-weight:bold;letter-spacing:-1px;}
QLabel#brand {font-size:21px;letter-spacing:4px;font-weight:bold;color:ACC;}
QLabel#section {font-size:11px;font-weight:bold;letter-spacing:2px;color:ACC;}
QLabel#note {color:#a7bbc3;font-size:13px;}
QPushButton,QLineEdit,QSpinBox,QComboBox,QPlainTextEdit,QListWidget {background:#1a272e;border:1px solid #304047;border-radius:8px;padding:9px 13px;}
QPushButton:hover {background:#253842;border-color:ACC;}
QPushButton#main {background:ACC;color:#0c181a;font-weight:bold;padding:10px 22px;}
QPushButton#nav {text-align:left;padding:8px 12px;border:0;background:transparent;color:#adbec4;}
QPushButton#nav:checked,QPushButton#nav:hover {background:#1c3035;color:ACC;}
QPushButton:focus,QLineEdit:focus,QPlainTextEdit:focus {border:1px solid ACC;}
QListWidget::item {padding:12px;border-radius:6px;}
QListWidget::item:selected {color:ACC;background:#25373b;}
QCheckBox {spacing:8px;padding:4px;}
QCheckBox::indicator {border:1px solid #53636c;border-radius:5px;width:17px;height:17px;}
QCheckBox::indicator:checked {background:ACC;border:2px solid #24393f;}
QScrollArea {border:0;}
QTabWidget::pane {background:#16232a;border:1px solid #304047;border-radius:9px;}
QTabWidget QStackedWidget>QWidget {background:#16232a;}
QTabBar::tab {background:#1a272e;color:#adbec4;padding:10px 22px;margin-right:3px;border-top-left-radius:7px;border-top-right-radius:7px;}
QTabBar::tab:selected {background:ACC;color:#0c181a;font-weight:bold;}
QToolTip,QMenu,QAbstractItemView {background:#1b2930;color:#edf5f7;}
""".replace("ACC", color)


class Picture(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(158)
        self.image = QPixmap()

    def paintEvent(self, event):
        paint = QPainter(self)
        paint.setRenderHint(QPainter.Antialiasing)
        paint.setRenderHint(QPainter.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 14, 14)
        paint.setClipPath(clip)
        if self.image.isNull():
            return
        scaled = self.image.scaled(
            self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
        )
        paint.drawPixmap(
            (self.width() - scaled.width()) // 2,
            (self.height() - scaled.height()) // 2,
            scaled,
        )
        paint.setPen(Qt.NoPen)
        paint.setBrush(QColor("#dd0b171b"))
        paint.drawRoundedRect(16, self.height() - 49, 155, 32, 16, 16)
        paint.setPen(QColor("white"))
        paint.drawText(31, self.height() - 28, "WALL   /   " + self.title)


def imported(path, root):
    if not path.is_file() or path.stat().st_size > 64 * 1024**2:
        raise ValueError("Choose a local image up to 64 MiB.")
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if (
        bytes(reader.format()) not in (b"png", b"jpeg", b"webp")
        or not size.isValid()
        or size.width() * size.height() > 40000000
    ):
        raise ValueError("Choose a PNG, JPEG or WebP under 40 megapixels.")
    img = reader.read()
    if img.isNull():
        raise ValueError("Image could not be decoded.")
    folder = root / "images"
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / (uuid4().hex + ".png")
    if not img.save(str(tmp), "PNG"):
        raise ValueError("Failed to save wallpaper.")
    name = hashlib.sha256(tmp.read_bytes()).hexdigest()
    tmp.replace(folder / (name + ".png"))
    return name


def suggest(combos):
    taken = d.RESERVED | {c["key"] for c in combos}
    for prefix in ("SUPER+", "SUPER+ALT+", "SUPER+CTRL+", "SUPER+SHIFT+"):
        for char in "DRMCGUHZYXJABCDEFGHIJKLNOPQSTVWF":
            if prefix + char not in taken:
                return prefix + char
    raise ValueError("Choose an unused combination manually.")


class Recorder(QPushButton):
    def __init__(self, field):
        super().__init__("Record keys")
        self.field = field
        self.setCheckable(True)
        self.clicked.connect(self.listen)

    def listen(self, active):
        self.setChecked(active)
        self.setText("Press keys…" if active else "Record keys")
        if active:
            self.setFocus()

    def focusOutEvent(self, event):
        self.listen(False)
        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        if not self.isChecked():
            return super().keyPressEvent(event)
        if event.key() == Qt.Key_Escape:
            self.listen(False)
            return
        from PySide6.QtGui import QKeySequence

        if event.key() in (
            Qt.Key_Shift,
            Qt.Key_Control,
            Qt.Key_Alt,
            Qt.Key_Meta,
            Qt.Key_Super_L,
            Qt.Key_Super_R,
        ):
            return
        mods = [
            name
            for flag, name in [
                (Qt.MetaModifier, "SUPER"),
                (Qt.ControlModifier, "CTRL"),
                (Qt.AltModifier, "ALT"),
                (Qt.ShiftModifier, "SHIFT"),
            ]
            if event.modifiers() & flag
        ]
        name = QKeySequence(event.key()).toString(QKeySequence.PortableText).upper()
        if name == "DEL":
            name = "DELETE"
        if name == "INS":
            name = "INSERT"
        try:
            self.field.setText(d.key("+".join([*mods, name])))
        except ValueError:
            self.setText("Try Super + letter")
            return
        self.listen(False)


def installed_apps():
    import configparser, shlex

    dirs = [
        Path(os.getenv("XDG_DATA_HOME", str(Path.home() / ".local/share"))),
        *map(
            Path, os.getenv("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
        ),
    ]
    found = {}
    for folder in dirs:
        for path in (folder / "applications").glob("*.desktop"):
            try:
                p = configparser.ConfigParser(interpolation=None, strict=False)
                p.read(path, encoding="utf-8")
                entry = p["Desktop Entry"]
                if entry.get("Type") != "Application" or any(
                    entry.getboolean(k, False) for k in ("Hidden", "NoDisplay")
                ):
                    continue
                if not entry.get("Exec"):
                    continue
                found.setdefault(entry["Name"], "gio launch " + shlex.quote(str(path)))
            except (OSError, ValueError, KeyError, configparser.Error):
                continue
    return found


class Edit(QDialog):
    def __init__(self, parent, c):
        super().__init__(parent)
        self.setWindowTitle("TIDE   /   Shortcut")
        self.resize(545, 510)
        self.c = c
        self.data = parent.s
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 24)
        v.setSpacing(12)
        v.addWidget(label("Shortcut & app group", "title"))
        self.name = QLineEdit(c.get("name", ""))
        self.name.setPlaceholderText("Name, e.g. Research")
        self.hotkey = QLineEdit(c["key"] if c else suggest(self.data["combos"]))
        self.hotkey.setPlaceholderText("Super+Alt+R")
        self.record = Recorder(self.hotkey)
        v.addLayout(row(self.name, self.hotkey))
        v.addLayout(
            row(
                self.record,
                button(
                    "Suggest free key",
                    lambda: self.hotkey.setText(suggest(self.data["combos"])),
                ),
                None,
            )
        )
        v.addWidget(
            label(
                "Already used keys may be caught by Hyprland. Press Esc to stop recording.",
                "note",
            )
        )
        v.addWidget(label("COMMANDS    /    ONE PER LINE", "section"))
        v.addWidget(
            label(
                "Prefix an app with a workspace number, or omit it to open here.",
                "note",
            )
        )
        self.lines = QPlainTextEdit(c.get("lines", ""))
        self.lines.setPlaceholderText("1: firefox --new-window\n2: kitty\n3: thunar")
        v.addWidget(self.lines)
        self.app = QComboBox()
        self.app.setEditable(True)
        self.launchers = {
            "Terminal · Kitty": "kitty",
            "Files · Thunar": "thunar",
            "Browser · Firefox": "firefox",
            **installed_apps(),
        }
        self.app.addItems(sorted(self.launchers, key=str.casefold))
        self.app.setCurrentText("Terminal · Kitty")
        self.app.setMinimumWidth(210)
        self.app.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.app.completer().setFilterMode(Qt.MatchContains)
        self.ws = QSpinBox()
        self.ws.setRange(0, 10)
        self.ws.setSpecialValueText("Here")
        v.addLayout(row(self.app, self.ws, button("+ Add", self.append)))
        self.temp = QCheckBox("This session only")
        self.login = QCheckBox("Also run at login")
        self.temp.toggled.connect(lambda flag: self.login.setEnabled(not flag))
        self.temp.setChecked(c.get("temporary", False))
        self.login.setChecked(c.get("login", False))
        v.addLayout(row(self.temp, self.login, None))
        v.addWidget(
            label(
                "Use trusted commands only. Pipes and shell expansion are disabled.",
                "note",
            )
        )
        v.addLayout(
            row(
                None,
                button("Cancel", self.reject),
                button("Keep shortcut", self.save, "main"),
            )
        )

    def append(self):
        import shlex

        title = self.app.currentText().strip()
        if not title:
            return
        if not self.name.text().strip():
            self.name.setText(title.split(" · ")[0])
        self.lines.appendPlainText(
            (str(self.ws.value()) + ": " if self.ws.value() else "")
            + self.launchers.get(title, shlex.quote(title))
        )

    def save(self):
        try:
            self.result_data = dict(
                id=self.c.get("id", uuid4().hex[:12]),
                name=self.name.text().strip(),
                key=d.key(self.hotkey.text()),
                lines=self.lines.toPlainText(),
                temporary=self.temp.isChecked(),
                login=self.login.isChecked() and not self.temp.isChecked(),
            )
            d.validate(
                {
                    **self.data,
                    "combos": [c for c in self.data["combos"] if c != self.c]
                    + [self.result_data],
                }
            )
        except ValueError as e:
            QMessageBox.warning(self, "Check shortcut", str(e))
            return
        if (
            not self.c
            or self.c.get("lines") != self.result_data["lines"]
            or not self.c.get("login")
        ):
            if (
                self.result_data["login"]
                and QMessageBox.question(
                    self,
                    "Start these apps automatically?",
                    "These commands will run on every TIDE login. Continue?",
                )
                != QMessageBox.Yes
            ):
                return
        self.accept()


class Studio(QWidget):
    def __init__(self, core, page=0):
        super().__init__()
        self.core = core
        self.version = core.LIVE.resolve()
        self.s = core.state()
        self.setWindowTitle("TIDE  /  Desktop studio")
        self.setObjectName("surface")
        self.resize(990, min(786, self.screen().availableSize().height() - 55))
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(209)
        nav = QVBoxLayout(rail)
        nav.setContentsMargins(18, 27, 18, 22)
        nav.setSpacing(7)
        nav.addWidget(label(" ≋ TIDE", "brand"))
        nav.addSpacing(6)
        nav.addWidget(label("   DESKTOP", "section"))
        nav.addSpacing(7)
        main = QVBoxLayout()
        main.setContentsMargins(29, 24, 29, 21)
        main.setSpacing(17)
        self.stack = QStackedWidget()
        self.tabs = []
        self.heading = label("", "title")
        self.tag = label("", "section")
        main.addLayout(row(self.heading, None, self.tag))
        main.addWidget(self.stack, 1)
        self.status = label("Changes take effect when you apply.", "note")
        main.addLayout(
            row(self.status, None, button("Apply changes", self.save, "main"))
        )
        h.addWidget(rail)
        h.addLayout(main, 1)
        self.titles = [
            "Appearance",
            "Window layout",
            "Shortcuts",
            "Session",
            "Key guide",
            "Panel & windows",
            "Extensions",
            "Control center",
            "Lock screen",
            "Play modes",
        ]
        for i, (title, method) in enumerate(
            zip(
                self.titles,
                [
                    self.look,
                    self.layout_page,
                    self.shortcuts,
                    self.session,
                    self.help_page,
                    self.panel_page,
                    self.extensions,
                    self.center,
                    self.lock_page,
                    self.modes_page,
                ],
            )
        ):
            tab = button(
                f"{i + 1:02d}    {title.replace(chr(38), chr(38) * 2)}",
                lambda n=i: self.go(n),
                "nav",
            )
            tab.setCheckable(True)
            self.tabs.append(tab)
            nav.addWidget(tab)
            page_widget = QWidget()
            v = QVBoxLayout(page_widget)
            v.setSpacing(13)
            v.setContentsMargins(1, 2, 7, 2)
            method(v)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page_widget)
            self.stack.addWidget(scroll)
        nav.addStretch()
        nav.addWidget(label("  HYPRLAND    /    LUA", "section"))
        nav.addWidget(
            button(
                "Horizon   /   5.0",
                lambda: self.core.open_app([self.core.BIN, "horizon"]),
                "main",
            )
        )
        nav.addWidget(label("  Desktop studio   5.0", "note"))
        self.go(page)
        self.preview()

    def go(self, i):
        if i == 4:
            layout = self.help_layout
            while layout.count():
                item = layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
                if item.layout():
                    grid = item.layout()
                    while grid.count():
                        grid.takeAt(0).widget().deleteLater()
                    grid.deleteLater()
            self.help_page(layout)
        self.stack.setCurrentIndex(i)
        self.heading.setText(self.titles[i])
        for j, t in enumerate(self.tabs):
            t.setChecked(i == j)

    def look(self, v):
        self.pic = Picture()
        v.addWidget(self.pic, 1)
        v.addLayout(
            row(
                label("COLOR PROFILE", "section"),
                None,
                button("Accent", self.color),
                button("Reset profile", self.reset),
            )
        )
        grid = QGridLayout()
        self.swatches = {}
        for i, n in enumerate(d.THEMES):
            b = button("●   " + n, lambda name=n: self.choose(name))
            self.swatches[n] = b
            grid.addWidget(b, i // 4, i % 4)
        v.addLayout(grid)
        v.addSpacing(3)
        v.addWidget(label("WALLPAPER    /    SAVED PER PROFILE", "section"))
        self.walls = QComboBox()
        self.walls.activated.connect(
            lambda index: self.set_wall(self.walls.itemData(index))
        )
        self.walls.setMinimumContentsLength(18)
        self.walls.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.walls.setMaxVisibleItems(12)
        v.addLayout(
            row(
                self.walls,
                button("Browse", self.browse),
                button("+  Import wallpaper", self.pick),
            )
        )

    def browse(self):
        from gallery import Carousel

        view = Carousel(self.core, self.s, studio=True)
        view.showFullScreen()
        if view.exec():
            self.set_wall(view.selected)

    def preview(self):
        n = self.s["theme"]
        p = self.s["themes"][n]
        self.tag.setText(n.upper() + "    /    #" + p["accent"].upper())
        self.setStyleSheet(stylesheet("#" + p["accent"]))
        import atlas, gallery

        self.pic.title = atlas.title(p["wall"])
        from gallery import preview

        self.pic.image = QPixmap.fromImage(preview(self.core, p["wall"], 960))
        self.pic.update()
        for k, b in self.swatches.items():
            pal = self.s["themes"][k]
            edge = pal["accent"] if n == k else "33424c"
            b.setStyleSheet(
                f"background:#{pal['base']};color:#{pal['accent']};border:2px solid #{edge};padding:9px;"
            )
        self.walls.clear()
        for w, group in gallery.inventory(self.core).items():
            self.walls.addItem(group + "  ·  " + atlas.title(w), w)
        self.walls.setCurrentIndex(self.walls.findData(p["wall"]))

    def choose(self, name):
        self.s["theme"] = name
        self.preview()

    def set_wall(self, name):
        self.s["themes"][self.s["theme"]]["wall"] = name
        self.preview()

    def pick(self):
        path = QFileDialog.getOpenFileName(
            self,
            "Import wallpaper",
            str(Path.home()),
            "Images (*.png *.jpeg *.jpg *.webp *.PNG *.JPG)",
        )[0]
        if path:
            try:
                self.set_wall(imported(Path(path), self.core.ROOT))
            except Exception as e:
                QMessageBox.warning(self, "Wallpaper", str(e))

    def reset(self):
        n = self.s["theme"]
        self.s["themes"][n] = d.THEMES[n].copy()
        self.preview()

    def color(self):
        p = self.s["themes"][self.s["theme"]]
        c = QColorDialog.getColor(QColor("#" + p["accent"]), self)
        if c.isValid():
            if c.lightness() < 120:
                QMessageBox.warning(
                    self, "Accent", "Choose a lighter accent for dark panels."
                )
                return
            p["accent"] = c.name()[1:]
            self.preview()

    def controls(self, v, sliders, choices, toggles):
        grid = QGridLayout()
        grid.setVerticalSpacing(12)
        for i, k in enumerate(sliders + choices):
            if k in sliders:
                w = QSpinBox()
                w.setRange(*d.LIMITS[k])
                w.setValue(self.s["sliders"][k])
                w.valueChanged.connect(
                    lambda x, key=k: self.s["sliders"].update({key: x})
                )
            else:
                w = QComboBox()
                w.addItems(d.OPTIONS[k])
                w.setCurrentText(self.s["choices"][k])
                w.currentTextChanged.connect(
                    lambda x, key=k: self.s["choices"].update({key: x})
                )
            grid.addWidget(label(k), i, 0)
            grid.addWidget(w, i, 1)
        for i, k in enumerate(toggles):
            w = QCheckBox(k)
            w.setChecked(self.s["flags"][k])
            w.toggled.connect(lambda x, key=k: self.s["flags"].update({key: x}))
            grid.addWidget(w, len(sliders) + len(choices) + i // 2, i % 2)
        v.addLayout(grid)

    def center(self, v):
        import center

        center.build(self, v)

    def panel_page(self, v):
        from panel import editor

        editor(self, v)

    def lock_page(self, v):
        import afterhours

        afterhours.lock_page(self, v)

    def modes_page(self, v):
        import afterhours

        afterhours.modes_page(self, v)

    def layout_page(self, v):
        import afterhours

        afterhours.navigation(self, v)
        self.controls(
            v, list(d.LIMITS)[:7], ["Layout", "Panel", "Wallpaper fit"], d.TOGGLES[:3]
        )
        v.addStretch()

    def session(self, v):
        self.controls(
            v,
            ["Lock after (min)"],
            ["Startup widget", "Clock"],
            ["System info at login"],
        )
        w = QLineEdit(self.s["keyboard"])
        w.textChanged.connect(lambda x: self.s.update(keyboard=x))
        v.addLayout(row(label("Keyboard layouts"), w))
        for t in [
            "Use XKB layout codes such as us or us,pk. Alt+Shift switches layouts.",
            "Login widgets and app groups start on your next Hyprland login.",
            "Open a new terminal for terminal font and opacity changes.",
        ]:
            v.addWidget(label(t, "note"))
        v.addStretch()

    def shortcuts(self, v):
        v.addWidget(
            label(
                "One key can open several apps. Double-click a shortcut to edit it.",
                "note",
            )
        )
        self.list = QListWidget()
        v.addWidget(self.list)
        self.refresh()
        self.list.itemDoubleClicked.connect(lambda item: self.edit(False))
        v.addLayout(
            row(
                button("+ New shortcut", lambda: self.edit(True), "main"),
                button("Edit", lambda: self.edit(False)),
                button("Remove", self.remove),
                None,
                button("Apply & launch", self.launch),
            )
        )

    def refresh(self):
        self.list.clear()
        for c in self.s["combos"]:
            scope = (
                "Session only"
                if c["temporary"]
                else "Saved + login"
                if c["login"]
                else "Saved"
            )
            self.list.addItem(
                c["name"]
                + "     ·     "
                + c["key"]
                + "     ·     "
                + scope
                + "\n"
                + c["lines"].replace("\n", "    /    ")
            )
        if self.list.count():
            self.list.setCurrentRow(0)

    def edit(self, new, key=None):
        i = self.list.currentRow()
        cs = self.s["combos"]
        if not new and i < 0:
            return
        dlg = Edit(self, {} if new else cs[i])
        if key:
            dlg.hotkey.setText(key)
        if dlg.exec():
            if new:
                cs.append(dlg.result_data)
            else:
                cs[i] = dlg.result_data
            self.refresh()
            self.list.setCurrentRow(len(cs) - 1 if new else i)

    def remove(self):
        i = self.list.currentRow()
        if i >= 0:
            self.s["combos"].pop(i)
            self.refresh()

    def launch(self):
        i = self.list.currentRow()
        if i >= 0 and self.save():
            try:
                self.core.launch(self.s["combos"][i]["id"])
            except Exception as e:
                QMessageBox.warning(self, "Launch", str(e))

    def extensions(self, v):
        import extensions

        extensions.editor(self, v)

    def help_page(self, v):
        self.help_layout = v
        v.addWidget(label("SUPER IS THE WINDOWS KEY", "section"))
        v.addWidget(
            label(
                "Pin a picture with Super+O. Drag to move, scroll to resize, W for exact width.",
                "note",
            )
        )
        import harbor

        grid = QGridLayout()
        for i, (key, desc) in enumerate(
            [
                *d.KEYS.items(),
                *(
                    (key, desc)
                    for key, (desc, _) in {
                        **d.EXTRAS,
                        **harbor.bindings(self.s),
                    }.items()
                    if key not in {c["key"] for c in self.s["combos"]}
                ),
                ("SUPER+1…0", "Workspace 1–10"),
                ("SUPER+SHIFT+1…0", "Move window"),
                (
                    "SUPER+ARROWS",
                    "Left / right desktops · up / down focus"
                    if self.s["plus"]["enabled"]["arrows"]
                    else "Focus",
                ),
                ("SUPER+DRAG", "Left move  /  right resize"),
            ]
        ):
            if key in self.s["plus"]["disabled"]:
                continue
            grid.addWidget(label(key, "note"), i, 0)
            grid.addWidget(label(desc), i, 1)
        v.addLayout(grid)
        v.addStretch()

    def save(self):
        try:
            self.version = self.core.apply(self.s, self.version)
            self.status.setText("Saved  ·  " + datetime.now().strftime("%H:%M:%S"))
            return True
        except Exception as e:
            QMessageBox.warning(self, "Could not apply", str(e))
            return False


class Clock(QLabel):
    def __init__(self, core):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.resize(330, 160)
        self.setAlignment(Qt.AlignCenter)
        self.core = core
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(5000)
        self.tick()

    def tick(self):
        s = self.core.state()
        p = s["themes"][s["theme"]]
        time = datetime.now()
        fmt = "%H:%M" if s["choices"]["Clock"] == "24h" else "%I:%M %p"
        self.setStyleSheet(
            "background:#"
            + p["base"]
            + ";color:#"
            + p["accent"]
            + ";font-family:monospace"
        )
        self.setText(
            '<span style="font-size:48px;font-weight:bold">'
            + time.strftime(fmt)
            + "</span><br>"
            + time.strftime("%a   %d %b   %Y")
        )


def run(action, core):
    app = QApplication(["tide"])
    app.setDesktopFileName("tide-clock" if action == "clock" else "tide-studio")
    win = (
        Clock(core) if action == "clock" else Studio(core, 4 if action == "help" else 0)
    )
    if action == "extensions":
        win.go(6)
    if action == "locksmith":
        win.go(8)
    if action in ("cinema", "gaming"):
        win.go(9)
        win.modes.setCurrentIndex(int(action == "gaming"))
    if action == "panel":
        win.go(5)
    win.show()
    if action == "new":
        win.go(2)
        QTimer.singleShot(80, lambda: win.edit(True))
    if action == "wall":
        QTimer.singleShot(100, win.pick)
    app.exec()
