"""Interactive-only tools. Text inputs are never interpreted as commands."""

from pathlib import Path
import json
import re
import shutil
import subprocess as sp
from PySide6.QtCore import Qt, QProcess
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLineEdit,
    QComboBox,
    QListWidget,
    QDialog,
    QPlainTextEdit,
    QCheckBox,
    QSpinBox,
    QFileDialog,
    QSlider,
    QGridLayout,
)
from studio import label, row
import horizon as h
import panel


def run_checked(args):
    result = sp.run(args, capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise ValueError(result.stderr[:240] or "Action failed")
    return result.stdout.strip()


class Palette(QDialog):
    def __init__(self, core):
        super().__init__()
        self.core = core
        self.setObjectName("surface")
        self.setWindowTitle("TIDE • Command palette")
        self.resize(720, 520)
        v = QVBoxLayout(self)
        self.query = QLineEdit()
        self.query.setPlaceholderText(
            "Search or type  vol 40,  32 GB to MB,  timer 25m,  25*84…"
        )
        self.results = QListWidget()
        self.out = label("Enter to run    ·    Esc to close", "note")
        self.out.setWordWrap(True)
        v.addWidget(label("≋    COMMAND PALETTE", "section"))
        v.addWidget(self.query)
        v.addWidget(self.results)
        v.addWidget(self.out)
        self.actions = {
            "wifi": ["control"],
            "music": ["music"],
            "mixer": ["sound"],
            "wall": ["gallery"],
            "windows": ["windows"],
            "settings": ["horizon"],
            "apps": ["apps"],
            "notifications": ["alerts5"],
            "monitor": ["monitor"],
            "lock": ["lock"],
            "layout": ["zones"],
            "notes": ["horizon", "Notes"],
            "color": ["horizon", "Utilities"],
        }
        import design, harbor

        self.scenes = harbor.saved(core)
        self.commands = (
            list(self.actions)
            + ["theme " + k for k in design.THEMES]
            + ["workspace " + str(n) for n in range(1, 11)]
            + ["scene " + x for x in self.scenes]
            + ["space " + x for x in h.get_spaces(core)]
        )
        self.commands += [
            "emoji " + k
            for k in ("moon", "star", "heart", "fire", "headphones", "wave", "sparkles")
        ]
        self.commands += ["vol 40", "timer 25m", "32 GB to MB", "25*84"]
        self.query.textChanged.connect(self.filter)
        self.query.returnPressed.connect(self.execute)
        self.results.itemActivated.connect(lambda item: self.execute(item.text()))
        self.filter("")

    def filter(self, q):
        self.results.clear()
        self.results.addItems([k for k in self.commands if q.lower() in k.lower()])

    def execute(self, choice=None):
        import desk, harbor, design

        q = (choice or self.query.text()).strip()
        key, _, value = q.partition(" ")
        try:
            if q in self.actions:
                self.core.open_app([self.core.BIN, *self.actions[q]])
            elif key == "theme" and value in design.THEMES:
                self.core.open_app([self.core.BIN, "theme", value])
            elif key == "workspace" and value in map(str, range(1, 11)):
                desk.dispatch(self.core, f"focus({{workspace={value}}})")
            elif key == "scene" and value in self.scenes:
                harbor.activate(self.core, value)
            elif key == "space" and value in h.get_spaces(self.core):
                h.restore_space(self.core, value)
            elif key == "vol" and re.fullmatch(r"\d{1,3}", value) and int(value) <= 100:
                run_checked(
                    ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", value + "%"]
                )
            elif key == "timer" and re.fullmatch(r"[1-9]\d{0,2}[smh]", value):
                run_checked(
                    [
                        "systemd-run",
                        "--user",
                        "--collect",
                        "--on-active=" + value,
                        "notify-send",
                        "TIDE",
                        value + " timer finished",
                    ]
                )
            elif key == "emoji":
                symbol = {
                    "moon": "🌙",
                    "heart": "♥",
                    "wave": "🌊",
                    "star": "★",
                    "headphones": "🎧",
                    "fire": "🔥",
                    "sparkles": "✨",
                }[value]
                run_checked(["wl-copy", symbol])
                return self.out.setText("Copied")
            elif " to " in q:
                return self.out.setText(h.conversion(q))
            elif q and re.fullmatch(r"[\d.\s()+*/%\-]+", q):
                return self.out.setText(h.calc(q))
            elif self.results.count() == 1 and q != self.results.item(0).text():
                return self.execute(self.results.item(0).text())
            else:
                raise ValueError("Select a result or enter a supported command")
            self.accept()
        except Exception as e:
            self.out.setText(str(e))


def stream_rows():
    raw = panel.read("pactl", "--format=json", "list", "sink-inputs")
    rows = []
    for item in json.loads(raw or "[]"):
        volume = next(iter(item.get("volume", {}).values()), {}).get(
            "value_percent", "0%"
        )
        rows.append(
            (
                str(item["index"]),
                item.get("properties", {}).get("application.name", "Audio stream"),
                int(volume.strip("%")),
            )
        )
    return rows


def power():
    def read(p):
        try:
            return int(p.read_text())
        except (OSError, ValueError):
            return 0

    report = []
    for src in Path("/sys/class/power_supply").glob("BAT*"):
        full = read(src / "energy_full") or read(src / "charge_full")
        design = read(src / "energy_full_design") or read(src / "charge_full_design")
        health = f"{100 * full / design:.0f}%" if design and full else "unavailable"
        report.append(
            f"{src.name}   ·   health {health}    ·   cycles {read(src / 'cycle_count') or '—'}"
        )
    for src in Path("/sys/class/drm").glob("card*/device"):
        gpu = read(src / "gpu_busy_percent")
        vram = read(src / "mem_info_vram_used") // 1048576
        if (src / "gpu_busy_percent").exists():
            report.append(
                f"{src.parent.name}    ·    GPU {gpu}%    ·    VRAM {vram} MiB"
            )
    if shutil.which("nvidia-smi"):
        report.append(
            panel.read(
                "nvidia-smi",
                "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,power.draw",
                "--format=csv",
            )
        )
    return "\n".join(report) or "No supported battery or GPU counters reported"


def connections(win, v):
    grid = QGridLayout()
    v.addLayout(grid)
    for i, (title, args) in enumerate(
        [
            ("Wi-Fi on", ["nmcli", "radio", "wifi", "on"]),
            ("Wi-Fi off", ["nmcli", "radio", "wifi", "off"]),
            (
                "Microphone mute",
                ["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"],
            ),
            ("Audio routes", ["pavucontrol"]),
            ("Pair device", ["blueman-manager"]),
            ("VPN profiles", ["nm-connection-editor"]),
            ("Brightness +", ["brightnessctl", "set", "+5%"]),
            ("Brightness −", ["brightnessctl", "set", "5%-"]),
            ("Power profiles", ["kitty", "--hold", "powerprofilesctl", "list"]),
        ]
    ):
        grid.addWidget(
            win.btn(title, lambda a=args: win.core.open_app(a)), i // 3, i % 3
        )
    wifi = QComboBox()
    details = label("Refresh to query nearby networks and hardware.", "note")
    details.setWordWrap(True)
    v.addLayout(
        row(
            wifi,
            win.btn(
                "Connect",
                lambda: run_checked(
                    ["nmcli", "device", "wifi", "connect", wifi.currentData()]
                ),
            ),
            win.btn(
                "Join with prompt",
                lambda: win.core.open_app(["kitty", "nmtui", "connect"]),
            ),
        )
    )
    v.addWidget(details)
    v.addWidget(label("PLAYBACK STREAMS", "section"))
    mixer = QVBoxLayout()
    v.addLayout(mixer)

    def refresh():
        wifi.clear()
        for line in panel.read(
            "nmcli", "-t", "-f", "SIGNAL,SSID", "device", "wifi", "list"
        ).splitlines():
            strength, sep, name = line.partition(":")
            if sep and name:
                wifi.addItem(f"{name}    ·    {strength}%", name.replace("\\:", ":"))
        details.setText(
            power()
            + "\n"
            + panel.read("nmcli", "-g", "IP4.ADDRESS,IP4.DNS", "device", "show")[:180]
            + "\n"
            + panel.read("bluetoothctl", "devices", "Connected")[:180]
        )
        while mixer.count():
            w = mixer.takeAt(0).widget()
            if w:
                w.deleteLater()
        for index, title, vol in stream_rows():
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 120)
            slider.setValue(vol)
            slider.sliderReleased.connect(
                lambda s=slider, k=index: win.guard(
                    lambda: run_checked(
                        ["pactl", "set-sink-input-volume", k, str(s.value()) + "%"]
                    )
                )
            )
            box = QWidget()
            box.setLayout(
                row(
                    label(title),
                    slider,
                    win.btn(
                        "Mute",
                        lambda k=index: run_checked(
                            ["pactl", "set-sink-input-mute", k, "toggle"]
                        ),
                    ),
                )
            )
            mixer.addWidget(box)

    v.addLayout(
        row(
            win.btn("Refresh", refresh, True),
            win.btn("Resource graphs", lambda: win.launch("monitor")),
            win.btn("Device center", lambda: win.launch("devices")),
        )
    )


def alerts(win, v):
    v.addWidget(label("MAKO    /    LOCAL SESSION", "section"))
    q = QLineEdit()
    q.setPlaceholderText("Filter notifications")
    messages = QListWidget()
    messages.setMinimumHeight(238)

    def refresh():
        messages.clear()
        if win.core.state()["plus"]["enabled"]["private"]:
            messages.addItem("Private mode is on")
            return
        text = panel.read("makoctl", "history")
        for line in text.splitlines():
            messages.addItem(line.strip())
        if not messages.count():
            messages.addItem("No retained alerts")

    def search(term):
        for i in range(messages.count()):
            messages.item(i).setHidden(
                term.casefold() not in messages.item(i).text().casefold()
            )

    q.textChanged.connect(search)
    v.addWidget(q)
    v.addWidget(messages)
    v.addLayout(
        row(
            win.btn("Refresh history", refresh),
            win.btn(
                "Dismiss visible", lambda: run_checked(["makoctl", "dismiss", "--all"])
            ),
            win.btn("Restore latest", lambda: run_checked(["makoctl", "restore"])),
            win.btn("Toggle quiet", lambda: win.launch("quiet")),
        )
    )
    mins = QSpinBox()
    mins.setRange(1, 240)
    mins.setValue(25)
    mins.setSuffix(" minutes")

    def snooze():
        mode = "tide-focus"
        run_checked(
            [
                "systemd-run",
                "--user",
                "--collect",
                "--on-active=" + str(mins.value()) + "m",
                "makoctl",
                "mode",
                "-r",
                mode,
            ]
        )
        run_checked(["makoctl", "mode", "-a", mode])

    v.addLayout(row(mins, win.btn("Quiet until timer ends", snooze)))
    if win.action == "alerts5":
        refresh()


def ai(win, v):
    v.addWidget(label("LOCAL ASSISTANT   /   OLLAMA", "section"))
    info = label(
        "Choose a trusted Ollama model. Your server controls routing. Cloud models send text to a provider. Responses cannot run commands.",
        "note",
    )
    info.setWordWrap(True)
    v.addWidget(info)
    models = QComboBox()
    cloud = QCheckBox("Allow Ollama cloud models for this session")
    cloud.toggled.connect(lambda *_: models.clear())
    v.addWidget(cloud)

    def discover():
        models.clear()
        models.addItems(
            [
                x.split()[0]
                for x in run_checked(
                    ["env", "OLLAMA_HOST=127.0.0.1:11434", "ollama", "list"]
                ).splitlines()[1:]
                if x.split()
                and not x.startswith("-")
                and (cloud.isChecked() or "cloud" not in x.lower())
            ]
        )

    prompt = QPlainTextEdit()
    prompt.setPlaceholderText("Ask about a setting or paste text to translate…")
    result = QPlainTextEdit()
    result.setReadOnly(True)
    result.setMinimumHeight(180)
    v.addLayout(row(models, win.btn("List installed models", discover)))
    v.addWidget(prompt)
    proc = QProcess(win)
    from PySide6.QtCore import QProcessEnvironment

    env = QProcessEnvironment.systemEnvironment()
    env.insert("OLLAMA_HOST", "127.0.0.1:11434")
    proc.setProcessEnvironment(env)

    def read():
        result.insertPlainText(
            bytes(proc.readAllStandardOutput()).decode(errors="replace")
        )

    proc.errorOccurred.connect(lambda *_: result.appendPlainText(proc.errorString()))
    proc.readyReadStandardOutput.connect(read)
    proc.readyReadStandardError.connect(
        lambda: result.insertPlainText(
            bytes(proc.readAllStandardError()).decode(errors="replace")[-200:]
        )
    )

    def ask():
        if (
            proc.state() != QProcess.NotRunning
            or not models.currentText()
            or not prompt.toPlainText().strip()
        ):
            raise ValueError("Choose an installed model and enter text")
        if cloud.isChecked() and not win.confirm(
            "This may share all text in the prompt with a cloud service. Send?"
        ):
            return
        result.clear()
        proc.start("ollama", ["run", models.currentText(), "--nowordwrap"])
        proc.write(prompt.toPlainText()[:16000].encode())
        proc.closeWriteChannel()

    def ocr():
        import capture

        if not win.s["plus"]["enabled"]["ocr"]:
            raise ValueError("Enable OCR under Studio → Extensions")
        box = capture.region()
        if box:
            prompt.setPlainText(
                sp.check_output(
                    ["tesseract", "stdin", "stdout"],
                    input=capture.grab(box),
                    timeout=40,
                ).decode(errors="replace")
            )

    v.addLayout(
        row(
            win.btn("Select text on screen", ocr),
            None,
            win.btn("Stop", proc.kill),
            win.btn("Send text", ask, True),
        )
    )
    v.addWidget(result)


def entertainment(win, v):
    v.addWidget(label("GAMES    /    OPTIONAL LAUNCHERS", "section"))
    overlay = QCheckBox("MangoHud")
    scope = QCheckBox("Gamescope")
    mode = QCheckBox("GameMode")
    v.addLayout(row(overlay, scope, mode))

    def game(cmd):
        args = (
            (["gamemoderun"] if mode.isChecked() else [])
            + (["gamescope", "-f", "--"] if scope.isChecked() else [])
            + (["mangohud"] if overlay.isChecked() else [])
            + [cmd]
        )
        for exe in ("gamescope", "gamemoderun", "mangohud", cmd):
            if exe in args and not shutil.which(exe):
                raise ValueError("Install " + exe + " first")
        win.core.open_app(args)

    v.addLayout(
        row(
            *(
                win.btn(x.title(), lambda k=x: game(k))
                for x in ("steam", "lutris", "heroic")
            ),
            win.btn("Gaming settings", lambda: win.launch("gaming")),
        )
    )
    v.addWidget(label("CINEMA   /   LOCAL VIDEO", "section"))
    player = QComboBox()
    player.addItems(["mpv", "vlc"])
    aspect = QComboBox()
    aspect.addItems(["Original", "16:9", "4:3", "2.35:1"])
    subs = QSpinBox()
    subs.setRange(12, 96)
    subs.setValue(42)
    subs.setPrefix("Subtitles   ")
    resume = QCheckBox("Remember position in mpv")
    v.addLayout(row(player, aspect, subs, resume))

    def movie():
        f = QFileDialog.getOpenFileName(
            win, "Choose a movie", "", "Movies (*.mkv *.mp4 *.mov *.avi *.webm *.m4v)"
        )[0]
        if not f:
            return
        args = [player.currentText(), "--fullscreen"]
        if player.currentIndex() == 0:
            args += [
                "--sub-font-size=" + str(subs.value()),
                "--save-position-on-quit=" + ("yes" if resume.isChecked() else "no"),
                "--resume-playback=" + ("yes" if resume.isChecked() else "no"),
            ]
            if aspect.currentIndex():
                args += ["--video-aspect-override=" + aspect.currentText()]
        elif aspect.currentIndex():
            args += ["--aspect-ratio=" + aspect.currentText()]
        win.core.open_app(args + [f])

    v.addLayout(
        row(
            win.btn("Open movie", movie, True),
            win.btn("Cinema settings", lambda: win.launch("cinema")),
            win.btn("Choose audio output", lambda: win.launch("sound")),
        )
    )
    v.addWidget(label("CAPTURE   /   LOCAL RECORDINGS", "section"))
    v.addLayout(
        row(
            win.btn("Capture Studio", lambda: win.launch("capture-tools")),
            win.btn(
                "Recordings",
                lambda: win.core.open_app(
                    ["xdg-open", str(__import__("capture").directory("VIDEOS"))]
                ),
            ),
            win.btn("Trim or make GIF", lambda: clip(win)),
        )
    )


def clip(win):
    src = QFileDialog.getOpenFileName(
        win, "Recording", "", "Video (*.mp4 *.mkv *.webm)"
    )[0]
    if not src:
        return
    from PySide6.QtWidgets import QInputDialog

    start, ok = QInputDialog.getInt(win, "Trim", "Start second", 0, 0, 36000)
    if not ok:
        return
    length, ok = QInputDialog.getInt(win, "Trim", "Length in seconds", 10, 1, 36000)
    if not ok:
        return
    dest = QFileDialog.getSaveFileName(
        win, "New clip", "", "GIF (*.gif);;Video (*.mkv)"
    )[0]
    if not dest or Path(dest).suffix.lower() not in (".mkv", ".gif"):
        return
    args = ["ffmpeg", "-nostdin", "-n", "-ss", str(start), "-i", src, "-t", str(length)]
    if dest.lower().endswith(".gif"):
        args += ["-vf", "fps=12,scale=840:-1:flags=lanczos"]
    win.core.open_app(["kitty", "--hold", *args, dest])
