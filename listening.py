"""One per-login host for optional local music and desktop widgets."""

import json, os, time, fcntl
from uuid import uuid4
from datetime import date
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QListWidget,
    QSpinBox,
    QCheckBox,
    QComboBox,
    QLineEdit,
    QFileDialog,
    QFontComboBox,
    QColorDialog,
    QMessageBox,
    QFormLayout,
    QStackedWidget,
    QScrollArea,
)
import players
import psutil, canvas, monitor, desk, atlas
from soundstage import Deck, Listening, image
from instruments import (
    Tile,
    Signals,
    Spectrum,
    KINDS,
    MUSIC,
    defaults,
    validate,
    endpoint,
)
from studio import label, row, button, stylesheet


def store(core, tiles):
    records = []
    for t in tiles:
        if not t.c["keep"]:
            continue
        if t.c["kind"] == "Picture" and not t.c["path"] and not t.pic.isNull():
            dest = core.ROOT / "covers" / (uuid4().hex + ".png")
            dest.parent.mkdir(mode=0o700, exist_ok=True)
            if not t.pic.save(str(dest)):
                raise OSError("Cannot store embedded artwork")
            t.c["path"] = str(dest)
        records.append(validate(t.c))
    core.atomic(core.ROOT / "widgets.json", json.dumps(records))


def geometry(c, screens):
    screen = next((s for s in screens if s.name() == c["monitor"]), screens[0])
    r = screen.geometry()
    width = min(c["w"], r.width())
    height = min(c["h"], r.height())
    return (
        max(r.x(), min(c["x"], r.right() + 1 - width)),
        max(r.y(), min(c["y"], r.bottom() + 1 - height)),
        width,
        height,
    )


class Editor(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.active = None
        main = QHBoxLayout(self)
        left = QVBoxLayout()
        main.addLayout(left, 2)
        self.kinds = QComboBox()
        self.kinds.addItems(KINDS)
        left.addWidget(label("ADD TO DESKTOP", "section"))
        left.addLayout(row(self.kinds, button("Add", self.add, "main")))
        self.list = QListWidget()
        left.addWidget(self.list)
        self.list.currentRowChanged.connect(self.select)
        left.addLayout(
            row(button("Duplicate", self.duplicate), button("Remove", self.remove))
        )
        right = QVBoxLayout()
        main.addLayout(right, 3)
        self.heading = label("Choose a widget", "title")
        right.addWidget(self.heading)
        note = label(
            "Move with a drag. Scroll to scale or drag the bottom-right corner. Right-click for options.",
            "note",
        )
        note.setWordWrap(True)
        right.addWidget(note)
        form = QFormLayout()
        right.addLayout(form)
        self.fields = {}
        self.screen = QComboBox()
        for s in QApplication.screens():
            self.screen.addItem(s.name() or "Default display", s.name())
        form.addRow("Display", self.screen)
        for name, pairs in [
            ("Position", ("x", "y")),
            ("Size", ("w", "h")),
            ("Opacity / fill", ("opacity", "bg")),
            ("Border / corners", ("border", "radius")),
        ]:
            items = []
            for k in pairs:
                w = QSpinBox()
                w.setRange(
                    *{
                        "x": (-65535, 65535),
                        "y": (-65535, 65535),
                        "opacity": (5, 100),
                        "bg": (0, 100),
                        "border": (0, 48),
                        "radius": (0, 8192),
                    }.get(k, (24, 16384))
                )
                w.setSuffix(" %" if k in ("opacity", "bg") else " px")
                items.append(w)
                self.fields[k] = w
            form.addRow(name, row(*items))
        font = QFontComboBox()
        font.setMinimumWidth(98)
        font.setMaximumWidth(220)
        size = QSpinBox()
        size.setRange(30, 300)
        size.setSuffix(" %")
        self.fields.update(font=font, size=size)
        form.addRow("Font / scale", row(font, size))
        self.colors = {}
        form.addRow(
            "Colors",
            row(
                *[
                    button(name, lambda k=k: self.tint(k))
                    for k, name in [
                        ("accent", "Accent"),
                        ("base", "Fill"),
                        ("ink", "Text"),
                    ]
                ]
            ),
        )
        for key, title, opts in [
            ("fit", "Picture", ["Crop", "Fit", "Stretch"]),
            ("style", "Spectrum", ["Bars", "Wave", "Mirror"]),
        ]:
            cb = QComboBox()
            cb.addItems(opts)
            self.fields[key] = cb
            form.addRow(title, cb)
        self.fields["text"] = QLineEdit()
        form.addRow("Content", self.fields["text"])
        self.caption = label("", "note")
        self.caption.setWordWrap(True)
        right.addWidget(self.caption)
        for key, name in [
            ("keep", "Restore at each login"),
            ("locked", "Lock drag and resize"),
            ("rotate", "Animate during playback"),
            ("hide", "Hide until playback starts"),
        ]:
            cb = QCheckBox(name)
            self.fields[key] = cb
            right.addWidget(cb)
        right.addLayout(
            row(
                button("Change picture", self.change_picture),
                button("Apply widget", self.apply, "main"),
            )
        )
        right.addStretch()

    def add(self):
        k = self.kinds.currentText()
        if k == "Picture":
            path = self.file()
            if path:
                self.host.add(k, path)
        else:
            self.host.add(k)

    def file(self):
        p = QFileDialog.getOpenFileName(
            self, "Artwork", "", "Images (*.png *.jpg *.jpeg *.webp)"
        )[0]
        if p and image(p).isNull():
            QMessageBox.warning(self, "Artwork", "Choose a readable local picture.")
            return ""
        return p

    def change_picture(self):
        if self.active and self.active.c["kind"] == "Picture":
            p = self.file()
            if p:
                self.host.change(self.active, "path", p)
                self.active.pic = image(p)
                self.active.update()

    def tint(self, key):
        if self.active:
            c = QColorDialog.getColor(QColor(self.colors[key]), self)
            if c.isValid():
                self.colors[key] = c.name()

    def duplicate(self):
        if self.active:
            c = self.active.c.copy()
            c.update(x=c["x"] + 32, y=c["y"] + 32, keep=False)
            self.host.create(c, True)

    def remove(self):
        if self.active:
            self.host.remove(self.active)

    def reload(self, t=None):
        self.list.blockSignals(True)
        self.list.clear()
        for i, w in enumerate(self.host.tiles):
            self.list.addItem(
                f"{i + 1:02}    {w.c['kind']}     ·     "
                + ("Login" if w.c["keep"] else "Session")
            )
        index = (
            self.host.tiles.index(t) if t in self.host.tiles else self.list.count() - 1
        )
        self.list.setCurrentRow(index)
        self.list.blockSignals(False)
        self.select(index)

    def select(self, i):
        self.active = self.host.tiles[i] if 0 <= i < len(self.host.tiles) else None
        if not self.active:
            self.heading.setText("Choose a widget")
            return
        c = self.active.c
        k = c["kind"]
        self.heading.setText(k)
        self.screen.setCurrentIndex(max(0, self.screen.findData(c["monitor"])))
        self.colors = {x: c[x] for x in ("accent", "ink", "base")}
        for name, w in self.fields.items():
            if name == "font":
                w.setCurrentFont(QFont(c[name]))
            elif isinstance(w, QCheckBox):
                w.setChecked(c[name])
            elif isinstance(w, QSpinBox):
                w.setValue(c[name])
            elif isinstance(w, QComboBox):
                w.setCurrentText(c[name])
            else:
                w.setText(c[name])
        hint = {
            "GitHub": "GitHub username. Apply sends it to github.com.",
            "Weather": "Latitude,longitude. Apply sends these coordinates to Open-Meteo (°C).",
            "Countdown": "Target date in YYYY-MM-DD format",
            "Timer": "Minutes, 1–1440. Right-click to start.",
            "Notes": "Type a short note.",
            "Spectrum": "CAVA captures monitor levels. Set fill and border to zero for a transparent strip.",
        }
        self.caption.setText(
            hint.get(
                k,
                "Leave Restore off for this session only. Set border to zero for edge-to-edge art.",
            )
        )
        self.fields["text"].setEnabled(
            k in ("Weather", "GitHub", "Notes", "Countdown", "Timer")
        )
        self.fields["hide"].setEnabled(k in MUSIC)
        self.fields["rotate"].setEnabled(k in players.ANIMATED)
        self.fields["style"].setEnabled(k == "Spectrum")

    def apply(self):
        t = self.active
        if not t:
            return
        c = t.c.copy()
        c.update(self.colors)
        for name, w in self.fields.items():
            if name == "font":
                c[name] = w.currentFont().family()
            elif isinstance(w, QCheckBox):
                c[name] = w.isChecked()
            elif isinstance(w, QSpinBox):
                c[name] = w.value()
            elif isinstance(w, QComboBox):
                c[name] = w.currentText()
            else:
                c[name] = w.text().strip()
        c["monitor"] = self.screen.currentData()
        try:
            if c["kind"] in ("Weather", "GitHub") and c["text"]:
                endpoint(c["kind"], c["text"])
            if c["kind"] == "Countdown":
                date.fromisoformat(c["text"])
            if c["kind"] == "Timer" and not 1 <= int(c["text"]) <= 1440:
                raise ValueError("Enter minutes, 1–1440")
            validate(c)
        except ValueError as e:
            QMessageBox.warning(self, "Widget settings", str(e))
            return
        t.c = c
        t.data()
        self.host.place(t)
        t.update()
        self.host.save()
        self.reload(t)


class Host(QWidget):
    def __init__(self, core):
        super().__init__()
        self.setObjectName("surface")
        self.setWindowTitle("TIDE  /  Listening room")
        self.resize(1080, 790)
        self.core = core
        self.tiles = []
        self.signals = Signals(self)
        self.deck = Deck(core)
        self.spectrum = Spectrum(self)
        self.deck.spectrum = self.spectrum
        self.staged = []
        self.disk = None
        self.setStyleSheet(
            stylesheet("#83efd0")
            + """
        QSlider::groove:horizontal{background:#34434b;height:5px;border-radius:2px}
        QSlider::sub-page:horizontal{background:#83efd0;border-radius:2px}
        QSlider::handle:horizontal{background:#e4fff7;width:13px;margin:-4px 0;border-radius:6px}
        QListWidget::item{padding:9px;border-bottom:1px solid #263840}
        QListWidget::item:selected{background:#204640;color:#aeffe4}
        """
        )
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 19, 22, 17)
        self.stack = QStackedWidget()
        v.addLayout(
            row(
                label("≋  TIDE", "brand"),
                label("LISTENING ROOM", "section"),
                None,
                button("Resonance", lambda: self.page(2)),
                button("Music", lambda: self.page(0)),
                button("Desktop widgets", lambda: self.page(1)),
                button("Hide", self.close),
                button("Quit", self.quit),
            )
        )
        self.editor = Editor(self)
        self.music = Listening(self.deck, self)
        import resonance

        self.resonance = resonance.Studio(self)
        self.music.face.currentTextChanged.connect(lambda *_: self.refresh_activity())
        for page in [self.music, self.editor, self.resonance]:
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(page)
            self.stack.addWidget(area)
        v.addWidget(self.stack)
        v.addWidget(
            label(
                "Right-click a widget for controls. Hide leaves playback running. Quit ends session widgets.",
                "note",
            )
        )
        self.deck.changed.connect(self.changed)
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.sampler = monitor.Sampler()
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.sample_data)
        self.poll.start(2000)
        self.frames = QTimer(self)
        self.frames.timeout.connect(self.animate)
        self.network = QTimer(self)
        self.network.timeout.connect(lambda: [w.data() for w in self.tiles])
        self.network.start(30 * 60 * 1000)
        self.saving = QTimer(self)
        self.saving.setSingleShot(True)
        self.saving.timeout.connect(self.sync)
        self.clean = False
        self.prefs = core.state()
        self.read()
        QApplication.instance().screenAdded.connect(self.reflow)
        QApplication.instance().screenRemoved.connect(self.reflow)
        QApplication.instance().aboutToQuit.connect(self.cleanup)

    def sample(self, kind, w, h):
        t = Tile(self, defaults(kind), True)
        t.setMinimumSize(w, h)
        return t

    def page(self, n):
        self.stack.setCurrentIndex(n)
        if n:
            self.editor.reload(self.editor.active)
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def edit(self, t):
        self.page(1)
        self.editor.reload(t)

    def add(self, kind, path=""):
        c = defaults(kind)
        c["path"] = path
        s = QApplication.primaryScreen()
        r = s.availableGeometry()
        c.update(
            x=r.x() + 36 + (len(self.tiles) % 10) * 30,
            y=r.y() + 62 + (len(self.tiles) % 10) * 36,
            monitor=s.name(),
        )
        return self.create(c, True)

    def create(self, c, edit=False):
        t = Tile(self, c)
        t.setWindowTitle("TIDE-widget-" + uuid4().hex)
        t.pause_until = 0
        t.mapped = False
        self.tiles.append(t)
        self.place(t)
        t.data()
        self.refresh_activity()
        if edit:
            self.edit(t)
        return t

    def reflow(self, *args):
        name = self.editor.screen.currentData()
        self.editor.screen.clear()
        for screen in QApplication.screens():
            self.editor.screen.addItem(
                screen.name() or "Default display", screen.name()
            )
        self.editor.screen.setCurrentIndex(max(0, self.editor.screen.findData(name)))
        QTimer.singleShot(180, lambda: [self.place(t) for t in self.tiles])

    def place(self, t):
        x, y, w, h = geometry(t.c, QApplication.screens())
        t.pause_until = time.monotonic() + 1.2
        t.setGeometry(x, y, w, h)
        t.setVisible(not t.c["hide"] or self.deck.playing)
        if t.isVisible() and self.core.runtime():
            QTimer.singleShot(200, lambda: self.dispatch(t, x, y, w, h, 3))

    def dispatch(self, t, x, y, w, h, tries):
        if t not in self.tiles or not t.isVisible():
            return
        try:
            cl = next(
                z
                for z in desk.clients(self.core)
                if z.get("pid") == os.getpid() and z.get("title") == t.windowTitle()
            )
            selector = desk.address(cl["address"])
            for op, a, b in [("resize", w, h), ("move", x, y)]:
                desk.dispatch(
                    self.core,
                    f"window.{op}({{window={selector},x={a},y={b},relative=false}})",
                )
            t.mapped = True
        except (StopIteration, ValueError, KeyError, RuntimeError, OSError) as e:
            if tries:
                QTimer.singleShot(250, lambda: self.dispatch(t, x, y, w, h, tries - 1))
            else:
                self.deck.error(
                    "Could not restore position. Check the Hyprland session. " + str(e)
                )

    def change(self, t, key, value):
        t.c[key] = value
        t.update()
        self.refresh_activity()
        self.save()
        self.editor.reload(t)

    def remove(self, t):
        self.tiles.remove(t)
        t.hide()
        t.deleteLater()
        self.save()
        self.editor.reload()
        self.refresh_activity()

    def save(self):
        store(self.core, self.tiles)

    def sync_later(self):
        self.saving.start(600)

    def sync(self, clients=None):
        positions = {}
        if self.core.runtime():
            try:
                entries = desk.clients(self.core) if clients is None else clients
                positions = {
                    c["title"]: (*c["at"], *c["size"])
                    for c in entries
                    if c.get("pid") == os.getpid()
                }
            except Exception:
                return
        dirty = False
        for t in self.tiles:
            if time.monotonic() < t.pause_until or not t.isVisible():
                continue
            if self.core.runtime() and (
                not t.mapped or t.windowTitle() not in positions
            ):
                continue
            x, y, w, h = positions.get(t.windowTitle(), t.geometry().getRect())
            if min(w, h) < 24 or max(w, h) > 16384:
                continue
            if (x, y, w, h) != tuple(t.c[k] for k in ("x", "y", "w", "h")):
                t.c.update(x=x, y=y, w=w, h=h, monitor=t.screen().name())
                dirty = True
                if t == self.editor.active:
                    for k in ("x", "y", "w", "h"):
                        self.editor.fields[k].setValue(t.c[k])
                    self.editor.screen.setCurrentIndex(
                        max(0, self.editor.screen.findData(t.c["monitor"]))
                    )
        if dirty:
            self.save()

    def read(self):
        p = self.core.ROOT / "widgets.json"
        if p.is_file():
            records = json.loads(p.read_text())
            for c in records:
                if validate(c)["keep"]:
                    self.create(c)
        self.editor.reload()

    def refresh_activity(self):
        kinds = {t.c["kind"] for t in self.tiles}
        if hasattr(self, "music"):
            kinds.add(self.music.face.currentText())
        self.spectrum.enable(
            bool(kinds & {"Spectrum", "Boombox", "Studio deck", "OLED", "CRT", "Hi-fi"})
        )
        self.frame_rate()

    def frame_rate(self):
        ms = 0
        if any(t.c["kind"] == "Spectrum" for t in self.tiles):
            ms = 42
        elif self.deck.playing and any(
            t.c["rotate"] and t.c["kind"] in players.ANIMATED for t in self.tiles
        ):
            ms = 65
        if not ms:
            self.frames.stop()
        elif not self.frames.isActive() or self.frames.interval() != ms:
            self.frames.start(ms)

    def changed(self):
        self.frame_rate()
        for t in self.tiles:
            if t.c["hide"]:
                if self.deck.playing and not t.isVisible():
                    self.place(t)
                elif not self.deck.playing:
                    t.hide()
            if t.c["kind"] in MUSIC | {
                "Timer",
                "Analog",
                "Stopwatch",
                "Clock",
                "Tokyo clock",
                "UTC",
                "Countdown",
                "Calendar",
                "Date",
            }:
                t.update()

    def animate(self):
        for t in self.tiles:
            if t.c["kind"] == "Spectrum" or (
                self.deck.playing and t.c["rotate"] and t.c["kind"] in players.ANIMATED
            ):
                t.update()

    def gather(self, kinds):
        vals = {}
        if kinds - (canvas.CLOCKS | canvas.SYSTEM):
            vals = canvas.metrics(self.sampler.sample(True))
        vals.update(canvas.desktop(kinds & (canvas.SYSTEM - {"Media"})))
        entries = desk.clients(self.core) if self.core.runtime() else []
        return vals, entries

    def sample_data(self):
        if not self.tiles:
            return
        if any(t.c["kind"] in ("Theme", "Shortcuts") for t in self.tiles):
            self.prefs = self.core.state()
        if self.job and self.job.done():
            if not self.job.exception():
                vals, entries = self.job.result()
                self.sync(entries)
                self.disk = psutil.disk_usage("/").percent
                vals.update(
                    Theme=self.prefs["theme"],
                    Shortcuts="\n".join(
                        c["key"] + "  " + c["name"] for c in self.prefs["combos"]
                    ),
                )
                try:
                    vals["Favorites"] = "\n".join(
                        atlas.title(k)
                        for k in json.loads(
                            (self.core.ROOT / "favorites.json").read_text()
                        )[:8]
                    )
                except (OSError, ValueError, KeyError):
                    pass
                for t in self.tiles:
                    t.measure(vals)
                    t.update()
            self.job = None
        if not self.job:
            self.job = self.worker.submit(
                self.gather, {t.c["kind"] for t in self.tiles} & set(harbor_widgets)
            )

    def quit(self):
        self.cleanup()
        QApplication.quit()

    def cleanup(self):
        if self.clean:
            return
        self.clean = True
        if self.staged:
            import resonance

            resonance.toggle(self)
        if self.resonance.proc.state() != self.resonance.proc.ProcessState.NotRunning:
            self.resonance.proc.kill()
            self.resonance.proc.waitForFinished(2000)
        self.sync()
        for timer in [self.poll, self.frames, self.saving, self.network]:
            timer.stop()
        self.deck.close()
        self.spectrum.enable(False)
        self.worker.shutdown(wait=False, cancel_futures=True)
        for t in self.tiles:
            t.hide()

    def closeEvent(self, event):
        if not self.tiles and not self.deck.playing:
            self.quit()
        else:
            self.hide()


from harbor import WIDGETS as harbor_widgets


def run(core, action):
    app = QApplication(["tide-listening"])
    app.setDesktopFileName("tide-listening")
    app.setQuitOnLastWindowClosed(False)
    root = core.runtime() or core.ROOT
    root.mkdir(exist_ok=True, parents=True, mode=0o700)
    # Per-session advisory lock and atomic page requests. No network listener.
    cmd = root / "listening.request"
    guard = (root / "sound.lock").open("a")
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        if action in ("music", "widgets", "listen5"):
            core.atomic(cmd, action)
        return
    host = Host(core)

    def show(a):
        if a == "listen5":
            import resonance

            resonance.toggle(host)
            if (
                not host.staged
                and not host.tiles
                and not host.deck.playing
                and not host.isVisible()
            ):
                host.page(0)
        if a in ("music", "widgets"):
            host.page(int(a == "widgets"))

    import bridge

    ticker = QTimer(host)
    ticker.timeout.connect(lambda: bridge.publish(core, host.deck))
    ticker.start(1000)

    def incoming():
        if cmd.is_file():
            try:
                request = cmd.read_text()
                cmd.unlink()
                if request in ("play-pause", "previous", "next"):
                    host.deck.command(request)
                else:
                    show(request)
            except OSError:
                pass

    timer = QTimer(host)
    timer.timeout.connect(incoming)
    timer.start(320)
    show(action)
    if action == "restore-widgets" and not host.tiles:
        host.cleanup()
        return
    try:
        app.exec()
    finally:
        (root / "playing.json").unlink(missing_ok=True)
        host.cleanup()
