"""Listening tools. Local sidecars, user-selected tracks and session-only staging."""

from pathlib import Path
import re
import subprocess as sp
from bisect import bisect_right
from PySide6.QtCore import Qt, QTimer, QProcess
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QCheckBox,
    QComboBox,
    QSpinBox,
    QListWidget,
    QLineEdit,
    QApplication,
    QFileDialog,
    QSlider,
)
from studio import row, button, label


def timed(text):
    points = []
    delay = re.search(r"\[offset:([+-]?\d+)\]", text, re.I)
    offset = int(delay[1]) if delay else 0
    for line in text.splitlines():
        stamps = re.findall(r"\[(\d{1,3}):([0-5]\d)(?:[.:](\d{1,3}))?\]", line)
        for m, s, ms in stamps:
            points.append(
                (
                    (int(m) * 60 + int(s)) * 1000 + int(ms.ljust(3, "0")) - offset,
                    line.rsplit("]", 1)[-1].strip()[:320],
                )
            )
    return sorted(points)


def lyric(deck):
    path = deck.track if deck.local else ""
    if getattr(deck, "lyric_source", None) != path:
        deck.lyric_source = path
        deck.lines = []
        if path:
            try:
                file = Path(path).with_suffix(".lrc")
                if file.is_file() and file.stat().st_size <= 1024 * 1024:
                    deck.lines = timed(file.read_text(encoding="utf-8-sig"))
            except (ValueError, OSError):
                pass
    if not deck.lines:
        return "Add a matching local .lrc file"
    i = bisect_right(deck.lines, deck.position, key=lambda p: p[0])
    return deck.lines[i - 1][1] if i else "♪"


def mix_args(paths, duration, dest):
    import soundstage

    if not 2 <= len(paths) <= 32 or type(duration) != int or not 0 <= duration <= 12:
        raise ValueError("Choose 2–32 local tracks and 0–12 seconds")
    args = ["-nostdin", "-n", "-loglevel", "error"]
    for path in paths:
        p = Path(path)
        if (
            not p.is_absolute()
            or not p.is_file()
            or p.suffix.lower() not in soundstage.AUDIO
        ):
            raise ValueError("Choose local audio files")
        args += ["-protocol_whitelist", "file", "-i", str(p)]
    lines = [
        f"[{i}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]"
        for i in range(len(paths))
    ]
    a = "a0"
    for i in range(1, len(paths)):
        action = (
            f"acrossfade=d={duration}:c1=tri:c2=tri"
            if duration
            else "concat=n=2:v=0:a=1"
        )
        lines.append(f"[{a}][a{i}]{action}[out{i}]")
        a = f"out{i}"
    return args + [
        "-filter_complex",
        ";".join(lines),
        "-map",
        f"[{a}]",
        "-c:a",
        "flac",
        "-f",
        "flac",
        str(dest),
    ]


def toggle(host):
    from instruments import defaults

    if getattr(host, "staged", None):
        for w in host.staged:
            if w in host.tiles and not w.c["keep"]:
                host.remove(w)
        host.staged = []
        if getattr(host, "stage_quiet", False):
            sp.run(["makoctl", "mode", "-r", "quiet"], check=False)
            host.stage_quiet = False
        return
    host.staged = []
    screen = host.screen() or QApplication.primaryScreen()
    r = screen.availableGeometry()
    w, h = r.width(), r.height()
    size = min(425, int(w * 0.33), int(h * 0.48))
    for kind, x, y, width, height in [
        (host.deck.data["face"], 32, round(h * 0.2), size, int(size * 0.72)),
        ("Lyrics", round(w * 0.4), round(h * 0.46), int(w * 0.54), max(70, h // 7)),
        ("Spectrum", 0, int(h * 0.82), w, h // 6),
    ]:
        c = defaults(kind)
        c.update(
            x=r.x() + x,
            y=r.y() + y,
            w=width,
            h=height,
            monitor=screen.name(),
            keep=False,
            border=0,
            bg=0 if kind == "Spectrum" else 78,
        )
        host.staged.append(host.create(c))
    if host.deck.data.get("quiet_stage"):
        import panel

        if "quiet" not in panel.read("makoctl", "mode").split():
            try:
                host.stage_quiet = (
                    sp.run(["makoctl", "mode", "-a", "quiet"]).returncode == 0
                )
            except OSError:
                pass


class Studio(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.deck = d = host.deck
        self.proc = QProcess(self)
        self.proc.finished.connect(self.done)
        self.proc.errorOccurred.connect(
            lambda *_: self.status.setText(self.proc.errorString())
        )
        v = QVBoxLayout(self)
        v.setSpacing(12)
        v.addLayout(
            row(
                label("Resonance", "title"),
                None,
                button("Toggle listening mode", lambda: toggle(host), "main"),
                button("Pin lyrics", lambda: host.add("Lyrics")),
            )
        )
        v.addWidget(
            label("LOCAL LYRICS    /    MATCH THE TRACK FILENAME WITH .LRC", "section")
        )
        self.line = label("", "title")
        self.line.setWordWrap(True)
        self.line.setMinimumHeight(70)
        v.addWidget(self.line)
        self.seek = QSlider(Qt.Horizontal)
        self.seek.setRange(0, 1000)
        self.seek.sliderReleased.connect(
            lambda: d.command("position", round(self.seek.value() * d.length / 1000))
        )
        v.addWidget(self.seek)
        self.quiet = QCheckBox("Silence noncritical notifications in Listening mode")
        self.quiet.setChecked(d.data.get("quiet_stage", False))
        self.quiet.toggled.connect(lambda on: self.option("quiet_stage", on))
        self.track = QCheckBox("Remember local play counts")
        self.track.setChecked(d.data.get("counts", False))
        self.track.toggled.connect(lambda on: self.option("counts", on))
        v.addLayout(
            row(
                self.quiet,
                self.track,
                None,
                button("Clear counts", lambda: self.option("plays", {})),
            )
        )
        v.addWidget(label("LIBRARY    /    DOUBLE-CLICK TO PLAY", "section"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find a song, playlist or artist folder")
        self.sort = QComboBox()
        self.sort.addItems(["All songs", "Liked", "Most played", "Unplayed"])
        v.addLayout(row(self.search, self.sort, button("Refresh", self.refresh)))
        self.list = QListWidget()
        self.list.setMinimumHeight(150)
        v.addWidget(self.list, 1)
        self.list.itemDoubleClicked.connect(self.play)
        self.search.textChanged.connect(self.refresh)
        self.sort.currentIndexChanged.connect(self.refresh)
        v.addWidget(
            label("LOCAL MIX    /    JOIN THE ACTIVE PLAYLIST INTO ONE FLAC", "section")
        )
        self.fade = QSpinBox()
        self.fade.setRange(0, 12)
        self.fade.setSuffix(" s crossfade")
        self.fade.setSpecialValueText("Gapless join")
        v.addLayout(
            row(
                self.fade,
                button("Export mix", self.mix),
                button("Stop export", self.proc.kill),
                None,
                button("EasyEffects", lambda: self.launch(["easyeffects"])),
                button("Play via mpv · ReplayGain", self.gain),
            )
        )
        self.status = label(
            "Select a local queue. Mix export never replaces an existing file.", "note"
        )
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self.update_line)

    def showEvent(self, e):
        self.refresh()
        self.tick.start(250)

    def hideEvent(self, e):
        self.tick.stop()

    def option(self, key, value):
        self.deck.data[key] = value
        self.deck.save()
        self.refresh()

    def update_line(self):
        self.line.setText(lyric(self.deck))
        if not self.seek.isSliderDown():
            self.seek.setValue(
                round(1000 * self.deck.position / max(1, self.deck.length))
            )

    def refresh(self, *_):
        self.list.clear()
        d = self.deck.data
        rows = []
        for name, paths in d["lists"].items():
            for p in paths:
                n = d.get("plays", {}).get(p, 0)
                if self.sort.currentIndex() == 1 and p not in d["likes"]:
                    continue
                if self.sort.currentIndex() == 3 and n:
                    continue
                if self.search.text().casefold() in (name + " " + p).casefold():
                    rows.append((n, name, p))
        if self.sort.currentIndex() == 2:
            rows.sort(reverse=True)
        for n, name, p in rows:
            self.list.addItem(
                f"{Path(p).stem}     /     {Path(p).parent.name}     ·     {name}"
                + (f"     ·     {n} plays" if n else "")
            )
            self.list.item(self.list.count() - 1).setData(Qt.UserRole, [name, p])

    def play(self, item):
        name, path = item.data(Qt.UserRole)
        self.host.music.source.setCurrentText("Local")
        self.host.music.choose(name)
        self.deck.select(path)

    def launch(self, args):
        try:
            self.host.core.open_app(args)
        except OSError as ex:
            self.status.setText(str(ex))

    def gain(self):
        files = [str(Path(p).resolve()) for p in self.deck.tracks if Path(p).is_file()]
        if files:
            self.deck.command("pause")
            self.launch(
                [
                    "mpv",
                    "--no-config",
                    "--no-video",
                    "--gapless-audio=yes",
                    "--replaygain=track",
                    "--",
                    *files,
                ]
            )

    def mix(self):
        if self.proc.state() != QProcess.NotRunning:
            return
        dest = QFileDialog.getSaveFileName(self, "New FLAC", "", "FLAC (*.flac)")[0]
        if not dest:
            return
        try:
            self.proc.start(
                "ffmpeg", mix_args(self.deck.tracks, self.fade.value(), dest)
            )
            self.status.setText("Rendering local mix…")
        except ValueError as ex:
            self.status.setText(str(ex))

    def done(self, rc, *_):
        self.status.setText(
            "Export complete"
            if not rc
            else bytes(self.proc.readAllStandardError()).decode(errors="replace")[-300:]
            or "Export stopped"
        )
