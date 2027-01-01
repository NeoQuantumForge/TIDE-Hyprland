"""Task View and an explicit, local, per-user history. No window titles on disk."""

import json
import time
import re
import subprocess as sp
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor


def preferences(core):
    path = core.ROOT / "activity-settings.json"
    if not path.is_file():
        return False, False, 7
    p = json.loads(path.read_text())
    if type(p.get("days")) != int or not 1 <= p["days"] <= 30:
        raise ValueError("Invalid retention")
    return p.get("apps") is True, p.get("vlc") is True, p["days"]


def read(core, days, now):
    f = core.ROOT / "activity.json"
    if not f.is_file():
        return []
    rows = json.loads(f.read_text())
    return [r for r in rows if now - days * 86400 <= r[0] <= now][:200]


def configure(core, apps, vlc, days):
    if type(days) != int or not 1 <= days <= 30:
        raise ValueError("Choose 1 to 30 days")
    with core.exclusive():
        core.atomic(
            core.ROOT / "activity-settings.json",
            json.dumps(dict(apps=apps, vlc=vlc, days=days)),
        )
        save(
            core,
            [
                r
                for r in read(core, days, time.time())
                if (apps if r[1] == "App" else vlc)
            ],
        )


def save(core, rows):
    f = core.ROOT / "activity.json"
    if rows:
        core.atomic(f, json.dumps(rows[:200]))
    else:
        f.unlink(missing_ok=True)


def clean(msg):
    return " ".join(str(msg).split())[:120]


def video():
    # Read only a currently playing VLC title through its public media interface.
    try:
        value = sp.check_output(
            [
                "playerctl",
                "--player=vlc",
                "metadata",
                "--format",
                "{{status}}\x1f{{title}}",
            ],
            text=True,
            stderr=sp.DEVNULL,
            timeout=1.5,
        )
    except (OSError, sp.SubprocessError, UnicodeError):
        return ""
    state, _, title = value.partition("\x1f")
    if state != "Playing" or "://" in title or "/" in title or "\\" in title:
        return ""
    return clean(title)


def windows(core):
    return [
        c
        for c in json.loads(core.control("-j", "clients"))
        if c.get("mapped", True)
        and c.get("class") not in ("tide-tasks", "tide-recent", "tide-overview")
        and not c.get("title", "").startswith("TIDE-widget-")
        and re.fullmatch("0x[0-9a-fA-F]{1,16}", c.get("address", ""))
    ]


class Tracker:
    def __init__(self, core):
        self.core = core
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.seen = set()
        self.last = ""
        self.purge = 0
        self.retry = 0

    def poll(self, s):
        if (self.job and not self.job.done()) or time.monotonic() < self.retry:
            return
        try:
            prefs = preferences(self.core)
            if not any(prefs[:2]):
                return
            self.job = self.pool.submit(
                self.sample, prefs, s["plus"]["enabled"]["private"]
            )
        except (ValueError, OSError, TypeError, AttributeError):
            self.retry = time.monotonic() + 30

    def sample(self, prefs, private):
        c = self.core
        apps, vlc, days = prefs
        now = int(time.time())
        new = []
        if apps and not private:
            try:
                opened = {
                    (w["address"], clean(w.get("class", "")))
                    for w in windows(c)
                    if w.get("class")
                    and not w.get("hidden")
                    and w.get("workspace", {}).get("id", 0) > 0
                }
                for _, name in sorted(opened - self.seen):
                    if name and "/" not in name and "\\" not in name:
                        new.append([now, "App", name])
                self.seen = opened
            except (OSError, RuntimeError, ValueError, sp.SubprocessError):
                pass
        else:
            self.seen = set()
        title = video() if vlc and not private else ""
        if title and title != self.last:
            new.append([now, "VLC", title])
        self.last = title
        if new or now >= self.purge:
            with c.exclusive():
                if (
                    prefs != preferences(c)
                    or c.state()["plus"]["enabled"]["private"] != private
                ):
                    return
                rows = read(c, days, now)
                for item in new:
                    rows = [item] + [r for r in rows if r[1:] != item[1:]]
                save(c, rows)
                self.purge = now + 600

    def stop(self):
        self.pool.shutdown(wait=True)


def window_cards(core, p):
    items = []
    for c in sorted(
        windows(core),
        key=lambda w: (
            w.get("focusHistoryID", 999) if w.get("focusHistoryID", -1) >= 0 else 999
        ),
    ):
        app = clean(c["class"]) or "Window"
        num = c["workspace"]["id"]
        name = p["labels"].get(str(num), str(num)) if num > 0 else "Special"
        title = "" if p["enabled"]["private"] else clean(c.get("title", ""))
        items.append((app, title, name, c["address"]))
    return items


def build(core, s, action):
    from PySide6.QtWidgets import (
        QWidget,
        QVBoxLayout,
        QListWidget,
        QListWidgetItem,
        QLineEdit,
        QListView,
        QCheckBox,
        QSpinBox,
        QMessageBox,
    )
    from PySide6.QtGui import (
        QShortcut,
        QKeySequence,
        QIcon,
        QPixmap,
        QPainter,
        QFont,
        QColor,
    )
    from PySide6.QtCore import Qt, QSize, QTimer
    from studio import label, row, button
    import desk

    win = QWidget()
    win.setObjectName("surface")
    win.setWindowTitle(
        "TIDE  /  Task View" if action == "tasks" else "TIDE  /  Recent activity"
    )
    win.resize(990, 620)
    v = QVBoxLayout(win)
    v.setContentsMargins(28, 28, 28, 22)
    search = QLineEdit()
    search.setPlaceholderText("Filter apps or titles…")
    v.addLayout(
        row(
            label("Task View" if action == "tasks" else "Recent activity", "title"),
            None,
            search,
            button("Close", win.close),
        )
    )
    note = label("", "note")
    note.setWordWrap(True)
    v.addWidget(note)
    win.items = items = QListWidget()
    v.addWidget(items)
    win.generation = core.LIVE.resolve()
    win.plus = s["plus"]

    def current():
        version = core.LIVE.resolve()
        if version != win.generation:
            try:
                win.plus = core.state()["plus"]
                win.generation = version
                if win.plus["enabled"]["private"]:
                    search.clear()
            except (ValueError, OSError, TypeError, KeyError):
                return {**win.plus, "enabled": {**win.plus["enabled"], "private": True}}
        return win.plus

    if action == "tasks":
        items.setViewMode(QListView.IconMode)
        items.setMovement(QListView.Static)
        items.setResizeMode(QListView.Adjust)
        items.setGridSize(QSize(222, 156))
        items.setIconSize(QSize(58, 58))
        items.setWordWrap(True)
        items.setStyleSheet(
            "QListWidget::item{background:#192c32;border:1px solid #2e444b;margin:5px;border-radius:14px;padding:8px} QListWidget::item:selected{background:#265054;border-color:#80efd0}"
        )
        win.last = None

        def refresh():
            try:
                data = window_cards(core, current())
            except (OSError, RuntimeError, ValueError, sp.SubprocessError):
                items.clear()
                win.last = None
                note.setText("Hyprland window list unavailable.")
                return
            if data == win.last:
                return
            if not data:
                note.setText("No open apps.")
            elif not win.last:
                note.setText(
                    "All workspaces   /   Select with arrows and Enter, or double-click. Esc closes."
                )
            win.last = data
            selected = items.currentItem()
            selected = selected.data(Qt.UserRole) if selected else ""
            items.clear()
            for app, title, name, addr in data:
                icon = (
                    QIcon.fromTheme(app.lower())
                    if re.fullmatch(r"[a-zA-Z0-9._-]+", app)
                    else QIcon()
                )
                if icon.isNull():
                    pix = QPixmap(58, 58)
                    pix.fill(Qt.transparent)
                    q = QPainter(pix)
                    q.setRenderHint(QPainter.Antialiasing)
                    q.setBrush(QColor("#80efd0"))
                    q.setPen(Qt.NoPen)
                    q.drawRoundedRect(1, 1, 56, 56, 15, 15)
                    q.setPen(QColor("#142529"))
                    q.setFont(QFont("DejaVu Sans", 17, QFont.Bold))
                    q.drawText(pix.rect(), Qt.AlignCenter, app[:2].upper())
                    q.end()
                    icon = QIcon(pix)
                text = (
                    app[:19]
                    + "   ·   "
                    + name[:9]
                    + ("\n" + title[:22] if title else "")
                )
                item = QListWidgetItem(icon, text, items)
                item.setSizeHint(QSize(212, 146))
                item.setData(Qt.UserRole, addr)
                item.setData(Qt.UserRole + 1, app + " " + title + " " + name)
                if selected == addr:
                    items.setCurrentItem(item)
            filtering()

        def activate(item):
            if item and not item.isHidden():
                try:
                    desk.focus(core, item.data(Qt.UserRole))
                    win.close()
                except (RuntimeError, OSError, ValueError, sp.SubprocessError) as exc:
                    note.setText(str(exc))

        items.itemActivated.connect(activate)
        search.returnPressed.connect(lambda: activate(items.currentItem()))
        win.timer = QTimer(win)
        win.timer.timeout.connect(refresh)
        win.timer.start(1200)
    else:
        enabled, media, retention = preferences(core)
        apps = QCheckBox("Remember opened apps")
        apps.setChecked(enabled)
        movies = QCheckBox("Remember VLC titles")
        movies.setChecked(media)
        days = QSpinBox()
        days.setRange(1, 30)
        days.setValue(retention)
        days.setSuffix(" days")
        v.addLayout(row(apps, movies, days, None))
        desc = label(
            "Local only, up to 200 entries. VLC titles include playback in the background. No past sessions are imported. Turning off a category deletes its history when saved. Privacy mode pauses recording and hides this list.",
            "note",
        )
        desc.setWordWrap(True)
        v.addWidget(desc)

        def refresh():
            private = current()["enabled"]["private"]
            items.clear()
            a, m, d = preferences(core)
            note.setText(
                "Paused by privacy mode"
                if private
                else "Recording   /   "
                + (", ".join(x for x, y in [("Apps", a), ("VLC", m)] if y) or "Off")
            )
            if not private:
                for stamp, kind, name in read(core, d, time.time()):
                    item = QListWidgetItem(
                        datetime.fromtimestamp(stamp).strftime("%d %b   %H:%M")
                        + "     ·     "
                        + kind
                        + "      "
                        + name,
                        items,
                    )
                    item.setData(Qt.UserRole, (stamp, kind, name))
            filtering()

        win.timer = QTimer(win)
        win.timer.timeout.connect(
            lambda: refresh() if core.LIVE.resolve() != win.generation else None
        )
        win.timer.start(750)

        def update():
            configure(core, apps.isChecked(), movies.isChecked(), days.value())
            refresh()

        def clear(all_rows):
            sel = items.currentItem()
            if (
                all_rows
                and QMessageBox.question(
                    win, "Clear history", "Delete all TIDE activity entries?"
                )
                != QMessageBox.Yes
            ):
                return
            if not all_rows and (not sel or sel.isHidden()):
                return
            with core.exclusive():
                save(
                    core,
                    []
                    if all_rows
                    else [
                        r
                        for r in read(core, preferences(core)[2], time.time())
                        if tuple(r) != tuple(sel.data(Qt.UserRole))
                    ],
                )
            refresh()

        v.addLayout(
            row(
                button("Save privacy settings", update, "main"),
                button("Refresh", refresh),
                None,
                button("Forget selected", lambda: clear(False)),
                button("Clear all", lambda: clear(True)),
            )
        )

    def filtering(*_):
        query = search.text().casefold()
        first = None
        for i in range(items.count()):
            item = items.item(i)
            item.setHidden(
                query not in (item.data(Qt.UserRole + 1) or item.text()).casefold()
            )
            if not item.isHidden() and first is None:
                first = item
        if first and (not items.currentItem() or items.currentItem().isHidden()):
            items.setCurrentItem(first)

    search.textChanged.connect(filtering)
    QShortcut(QKeySequence("Escape"), win, activated=win.close)
    refresh()
    items.setFocus()
    return win


def run(core, action):
    from PySide6.QtWidgets import QApplication
    from studio import stylesheet

    app = QApplication(["tide-" + action])
    app.setDesktopFileName("tide-" + action)
    s = core.state()
    app.setStyleSheet(stylesheet("#" + s["themes"][s["theme"]]["accent"]))
    win = build(core, s, action)
    if action == "tasks":
        win.showFullScreen()
    else:
        win.show()
    app.exec()
