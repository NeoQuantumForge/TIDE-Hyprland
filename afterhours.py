"""Studio settings for native hyprlock and reversible desktop modes."""

import atlas

# Default wallpaper, blur, font, date, solid, fade, clock x alignment, y offset
LOOKS = {
    "Classic": ("Follow desktop", 3, 54, False, False, False, "center", 110),
    "Summit": ("Summit", 0, 92, False, False, True, "center", 165),
    "Night train": ("Rain", 1, 76, True, False, False, "left", 130),
    "Observatory": ("Saturn Rise", 0, 70, True, False, True, "right", 140),
    "Ink": ("Follow desktop", 0, 82, True, True, False, "center", 125),
}
WALLS = ("Follow desktop", "Summit", *atlas.BUILTIN)
SWITCHES = {
    "quiet": "Silence noncritical notifications",
    "panel": "Hide the top or bottom panel",
    "motion": "Pause animated wallpapers",
    "simple": "Reduce effects and animations",
    "square": "Edge-to-edge windows without gaps or rounding",
}


def validate(p):
    if (
        p["lock_wall"] not in WALLS
        or p["lock_style"] not in LOOKS
        or p["play_mode"] not in ("Desktop", "Cinema", "Gaming")
    ):
        raise ValueError("Unknown lock screen or desktop mode")
    for mode in ("cinema", "gaming"):
        opts = p[mode]
        if (
            type(opts) != dict
            or set(opts) != set(SWITCHES)
            or any(type(v) != bool for v in opts.values())
        ):
            raise ValueError("Invalid play settings")


def set_look(p, name):
    wall, blur, size, date, solid, fade, *_ = LOOKS[name]
    p.update(lock_style=name, lock_wall=wall, blur=blur, time_size=size)
    p["enabled"].update(lock_date=date, solid=solid, fade=fade, hide_clock=False)


def background(core, s, source):
    wall = s["plus"]["lock_wall"]
    if wall == "Summit":
        return source / "Summit.png"
    if wall == "Follow desktop":
        wall = s["themes"][s["theme"]]["wall"]
    return core.wall(wall, source)


def lock(s):
    p = s["plus"]
    e = p["enabled"]
    palette = s["themes"][s["theme"]]
    align, y = LOOKS[p["lock_style"]][-2:]
    x = {"left": 64, "right": -64, "center": 0}[align]
    wall = "" if e["solid"] else "~/.config/tide/current/lock.png"
    text = f"""background {{
    monitor =
    path = {wall}
    color = rgb({palette["base"]})
    blur_passes = {p["blur"]}
}}
input-field {{
    monitor =
    size = 280, 54
    rounding = 26
    inner_color = rgba({palette["base"]}ee)
    outer_color = rgb({palette["accent"]})
    font_color = rgb({palette["text"]})
    placeholder_text = Unlock
    fade_on_empty = {str(e["fade"]).lower()}
    hide_input = {str(e["mask"]).lower()}
    position = 0, {0 if p["lock_style"] == "Classic" else -120}
}}
"""

    def line(content, pt, off):
        return f"""label {{
    monitor =
    text = {content}
    font_size = {pt}
    font_family = DejaVu Sans
    color = rgb({palette["text"]})
    halign = {align}
    valign = center
    position = {x}, {off}
    shadow_passes = 2
    shadow_size = 4
}}
"""

    if not e["hide_clock"]:
        text += line("$TIME12" if e["twelve"] else "$TIME", p["time_size"], y)
    if e["lock_date"]:
        pos = -85 if p["lock_style"] == "Classic" else y - (p["time_size"] + 30)
        text += line('cmd[update:60000] date "+%A, %d %B"', 18, pos)
    return text


def navigation(win, v):
    from PySide6.QtWidgets import QCheckBox
    from studio import label, button, row
    from harbor import OPTIONS

    v.addWidget(label("NAVIGATION", "section"))
    for k in ("arrows", "taskview"):
        cb = QCheckBox(OPTIONS[k])
        cb.setChecked(win.s["plus"]["enabled"][k])
        cb.toggled.connect(lambda on, key=k: win.s["plus"]["enabled"].update({key: on}))
        v.addWidget(cb)
    v.addLayout(
        row(
            button(
                "Open Task View", lambda: win.core.open_app([win.core.BIN, "tasks"])
            ),
            button(
                "History & privacy", lambda: win.core.open_app([win.core.BIN, "recent"])
            ),
            button("Layout shortcuts", lambda: win.go(6)),
        )
    )
    v.addWidget(
        label(
            "Use Window layouts in Extensions for unequal splits and paired windows.",
            "note",
        )
    )


def lock_page(win, v):
    from PySide6.QtWidgets import QComboBox, QCheckBox, QSpinBox, QGridLayout, QWidget
    from PySide6.QtGui import QPixmap, QPainter, QColor, QFont
    from PySide6.QtCore import Qt, QRectF
    from studio import label, row
    from harbor import OPTIONS
    from datetime import datetime

    p = win.s["plus"]

    class Preview(QWidget):
        def __init__(self):
            super().__init__()
            self.setMinimumHeight(258)
            self.last = None

        def paintEvent(self, event):
            q = QPainter(self)
            try:
                q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
                w, h = self.width(), self.height()
                pal = win.s["themes"][win.s["theme"]]
                e = p["enabled"]
                q.fillRect(self.rect(), QColor("#" + pal["base"]))
                if not e["solid"]:
                    try:
                        path = background(win.core, win.s, win.core.HERE)
                        if self.last != (path, w, h, p["blur"]):
                            divisor = 1 + p["blur"] * 2
                            self.pix = QPixmap(str(path)).scaled(
                                max(1, w // divisor),
                                max(1, h // divisor),
                                Qt.KeepAspectRatioByExpanding,
                                Qt.SmoothTransformation,
                            )
                            self.last = (path, w, h, p["blur"])
                        if not self.pix.isNull():
                            scale = max(w / self.pix.width(), h / self.pix.height())
                            a, b = self.pix.width() * scale, self.pix.height() * scale
                            q.drawPixmap(
                                QRectF((w - a) / 2, (h - b) / 2, a, b),
                                self.pix,
                                QRectF(self.pix.rect()),
                            )
                    except (ValueError, OSError):
                        pass
                align, y = LOOKS[p["lock_style"]][-2:]
                flags = {
                    "left": Qt.AlignLeft,
                    "right": Qt.AlignRight,
                    "center": Qt.AlignHCenter,
                }[align] | Qt.AlignVCenter
                now = datetime.now()

                def draw(txt, size, pos):
                    font = QFont("DejaVu Sans")
                    font.setPixelSize(max(8, round(size * h / 810)))
                    q.setFont(font)
                    box = QRectF(0.04 * w, h * (0.4 - pos / 1080), 0.92 * w, 0.2 * h)
                    q.setPen(QColor("#88101c26"))
                    q.drawText(box.translated(0, 1), flags, txt)
                    q.setPen(QColor("#" + pal["text"]))
                    q.drawText(box, flags, txt)

                if not e["hide_clock"]:
                    draw(
                        now.strftime("%I:%M %p" if e["twelve"] else "%H:%M"),
                        p["time_size"],
                        y,
                    )
                if e["lock_date"]:
                    draw(
                        now.strftime("%A, %d %B"),
                        18,
                        -85
                        if p["lock_style"] == "Classic"
                        else y - p["time_size"] - 30,
                    )
                if not e["fade"]:
                    cy = h * (0.5 if p["lock_style"] == "Classic" else 0.611)
                    q.setBrush(QColor("#" + pal["base"]))
                    q.setPen(QColor("#" + pal["accent"]))
                    box = QRectF(w / 2 - 0.13 * h, cy - 0.026 * h, 0.26 * h, 0.052 * h)
                    q.drawRoundedRect(box, 0.026 * h, 0.026 * h)
                    f = QFont("DejaVu Sans")
                    f.setPixelSize(max(8, round(h / 54)))
                    q.setFont(f)
                    q.setPen(QColor("#" + pal["text"]))
                    q.drawText(box, Qt.AlignCenter, "Unlock")
            finally:
                q.end()

    win.lock_preview = preview = Preview()
    styles = QComboBox()
    styles.addItems(LOOKS.keys())
    styles.setCurrentText(p["lock_style"])
    walls = QComboBox()
    walls.addItems(WALLS)
    walls.setCurrentText(p["lock_wall"])
    walls.setMaximumWidth(282)
    v.addLayout(row(label("Style"), styles, None, label("Wallpaper"), walls))
    v.addWidget(preview)
    v.addWidget(
        label(
            "Preview only   /   Apply changes, then Super + L to lock. Idle timing is in Session.",
            "note",
        )
    )

    def setval(obj, key, val):
        obj[key] = val
        preview.update()

    walls.currentTextChanged.connect(lambda val: setval(p, "lock_wall", val))
    grid = QGridLayout()
    boxes = {}
    for i, k in enumerate(
        ("lock_date", "twelve", "solid", "hide_clock", "mask", "fade")
    ):
        b = boxes[k] = QCheckBox(OPTIONS[k])
        b.setChecked(p["enabled"][k])
        b.toggled.connect(lambda on, key=k: setval(p["enabled"], key, on))
        grid.addWidget(b, i // 2, i % 2)
    v.addLayout(grid)
    nums = {}
    for k, low, high in [("blur", 0, 8), ("time_size", 20, 100)]:
        b = nums[k] = QSpinBox()
        b.setRange(low, high)
        b.setValue(p[k])
        b.valueChanged.connect(lambda val, key=k: setval(p, key, val))
    v.addLayout(
        row(
            label("Blur passes"),
            nums["blur"],
            None,
            label("Clock size"),
            nums["time_size"],
        )
    )

    def change(name):
        set_look(p, name)
        walls.setCurrentText(p["lock_wall"])
        for k, b in boxes.items():
            b.setChecked(p["enabled"][k])
        for k, b in nums.items():
            b.setValue(p[k])
        preview.update()

    styles.currentTextChanged.connect(change)
    v.addStretch()


def modes_page(win, v):
    from PySide6.QtWidgets import QWidget, QVBoxLayout, QTabWidget, QCheckBox
    from studio import button, label, row

    p = win.s["plus"]
    status = label("Selected   /   " + p["play_mode"], "title")
    v.addWidget(status)
    info = label(
        "Choose a setup below. Apply changes saves your draft and the selected mode. Desktop restores your underlying settings. Locking and sleep policy stay active.",
        "note",
    )
    info.setWordWrap(True)
    v.addWidget(info)

    def choose(mode):
        p["play_mode"] = mode
        status.setText("Selected   /   " + mode)

    win.modes = QTabWidget()
    v.addWidget(win.modes)
    for name, caption in [("Cinema", "MOVIE NIGHT"), ("Gaming", "GAME SESSION")]:
        page = QWidget()
        box = QVBoxLayout(page)
        box.setSpacing(10)
        box.addWidget(label(caption, "section"))
        opts = p[name.lower()]
        for key, title in SWITCHES.items():
            cb = QCheckBox(title)
            cb.setChecked(opts[key])
            cb.toggled.connect(lambda on, k=key, o=opts: o.update({k: on}))
            box.addWidget(cb)
        box.addLayout(
            row(
                button("Use " + name, lambda n=name: choose(n), "main"),
                button("Return to Desktop", lambda: choose("Desktop")),
                None,
            )
        )
        win.modes.addTab(page, name)
    win.modes.setCurrentIndex(int(p["play_mode"] == "Gaming"))
    v.addLayout(
        row(
            button("Sound mixer", lambda: win.core.open_app([win.core.BIN, "sound"])),
            button(
                "Listening Room", lambda: win.core.open_app([win.core.BIN, "music"])
            ),
            None,
        )
    )
    v.addStretch()
