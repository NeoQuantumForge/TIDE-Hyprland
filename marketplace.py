"""Curated data catalog. The only extension runtime is a confined card renderer."""

import json
import re
import subprocess as sp
import sys
import time
from pathlib import Path
from urllib.request import build_opener, HTTPRedirectHandler, Request
import design

URL = "https://raw.githubusercontent.com/NeoQuantumForge/TIDE-Hyprland/main/marketplace.json"
HERE = Path(__file__).resolve().parent
METRICS = ("clock", "uptime", "cpu", "memory", "battery")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Catalog redirect refused")


def fetch():
    with build_opener(NoRedirect()).open(
        Request(URL, headers={"Accept": "application/json"}), timeout=10
    ) as r:
        return parse(r.read(262145))


def slug(key):
    if type(key) != str or not re.fullmatch("[a-z][a-z0-9-]{1,39}", key):
        raise ValueError("Bad package ID")
    return key


def plain(s, limit):
    return (
        type(s) == str
        and 0 < len(s) <= limit
        and s.isprintable()
        and not set("<>&") & set(s)
    )


def validate(item):
    fields = {"id", "title", "author", "version", "summary", "kind", "data"}
    if type(item) != dict or set(item) != fields:
        raise ValueError("Unknown package fields")
    slug(item["id"])
    if not all(
        plain(item[k], n) for k, n in (("title", 42), ("author", 48), ("summary", 200))
    ):
        raise ValueError("Invalid text")
    if type(item["version"]) != int or not 1 <= item["version"] < 10**6:
        raise ValueError("Invalid package version")
    data = item["data"]
    if item["kind"] == "theme":
        if (
            type(data) != dict
            or set(data) != {"accent", "base", "text", "wall"}
            or data["wall"] not in design.WALLS
        ):
            raise ValueError("Requires bundled artwork")
        if not all(
            type(data[k]) == str and re.fullmatch("[a-f0-9]{6}", data[k])
            for k in ("accent", "base", "text")
        ):
            raise ValueError("Invalid colors")
    elif item["kind"] == "card":
        if type(data) != list or not 1 <= len(data) <= 8:
            raise ValueError("Invalid card")
        for row in data:
            if (
                type(row) != list
                or len(row) != 2
                or not plain(row[0], 28)
                or row[1] not in METRICS
            ):
                raise ValueError("Unknown card capability")
    else:
        raise ValueError("Unknown package type")
    return item


def parse(raw):
    if len(raw) > 262144:
        raise ValueError("Catalog too large")
    items = json.loads(raw)
    if type(items) != list or len(items) > 128:
        raise ValueError("Expected a catalog of at most 128 items")
    out = {}
    for i in items:
        validate(i)
        if i["id"] in out:
            raise ValueError("Duplicate ID")
        out[i["id"]] = i
    return out


def installed(core):
    folder = core.ROOT / "marketplace"
    result = {}
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink() or path.stat().st_size > 16384:
            raise ValueError("Invalid installed file")
        item = validate(json.loads(path.read_bytes()))
        if path.stem != item["id"]:
            raise ValueError("Mismatched package")
        result[item["id"]] = item
    return result


def install(core, item):
    validate(item)
    key = item["id"]
    old = installed(core).get(key)
    if (
        old
        and old != item
        and (old["version"] >= item["version"] or old["kind"] != item["kind"])
    ):
        raise ValueError("Requires a newer compatible version")
    core.atomic(core.ROOT / "marketplace" / (key + ".json"), json.dumps(item))


def remove(core, key):
    (core.ROOT / "marketplace" / (slug(key) + ".json")).unlink()


def render(item):
    import psutil

    if validate(item)["kind"] != "card":
        raise ValueError("Select a card")

    def battery():
        try:
            b = psutil.sensors_battery()
        except (OSError, psutil.Error):
            b = None
        return f"{b.percent:.0f}%" if b else "Unavailable"

    sources = {
        "clock": lambda: time.strftime("%H:%M"),
        "memory": lambda: f"{psutil.virtual_memory().percent:.0f}%",
        "cpu": lambda: f"{psutil.cpu_percent(0.08):.0f}%",
        "battery": battery,
        "uptime": lambda: f"{(time.time() - psutil.boot_time()) / 3600:.1f} h",
    }
    inputs = {key: sources[key]() for key in {k for _, k in item["data"]}}
    proc = sp.run(
        [sys.executable, "-I", "-S", "-B", str(HERE / "extension_worker.py")],
        input=json.dumps(dict(rows=item["data"], inputs=inputs)).encode(),
        cwd="/",
        env={},
        capture_output=True,
        timeout=3,
        close_fds=True,
    )
    if proc.returncode or len(proc.stdout) > 4096:
        raise ValueError("Sandbox unavailable. Check libseccomp and kernel policy.")
    rows = json.loads(proc.stdout)
    if rows != [[title, inputs[key]] for title, key in item["data"]]:
        raise ValueError("Invalid worker response")
    return rows


def page(win, v):
    from PySide6.QtWidgets import QLineEdit, QComboBox, QListWidget, QFileDialog
    from PySide6.QtCore import Qt, QProcess, QTimer
    from PySide6.QtGui import QPixmap
    from studio import row, label, Picture

    core = win.core
    catalog = parse((HERE / "marketplace.json").read_bytes())
    query = QLineEdit()
    query.setPlaceholderText("Find a theme, card or creator")
    group = QComboBox()
    group.addItems(["All", "Themes", "Cards", "Installed"])
    items = QListWidget()
    items.setMinimumHeight(165)
    preview = Picture()
    preview.title = ""
    preview.setFixedHeight(160)
    detail = label("", "note")
    detail.setWordWrap(True)
    output = label("", "metric")
    v.addLayout(row(query, group))
    v.addWidget(items)
    v.addWidget(preview)
    v.addWidget(detail)
    v.addWidget(output)
    index = {}
    timer = QTimer(items)
    timer.setInterval(5000)

    def selected():
        entry = items.currentItem()
        if not entry:
            raise ValueError("Select a package")
        return index[entry.data(Qt.UserRole)]

    def describe(*args):
        timer.stop()
        output.clear()
        preview.hide()
        detail.clear()
        if not items.currentItem():
            return
        item = selected()
        info = item["summary"] + "\n"
        if item["kind"] == "theme":
            data = item["data"]
            preview.image = QPixmap(str(core.wall(data["wall"])))
            preview.title = data["wall"] + "    /    #" + data["accent"]
            preview.show()
            preview.update()
            info += (
                "Apply replaces the active palette slot. A checkpoint is saved first."
            )
        else:
            info += "Reads only on Run   ·   " + ", ".join(
                sorted({k for _, k in item["data"]})
            )
        detail.setText(info)

    def refresh(*args):
        key = items.currentItem().data(Qt.UserRole) if items.currentItem() else None
        local = installed(core)
        index.clear()
        index.update(local if group.currentIndex() == 3 else {**local, **catalog})
        items.clear()
        for name, item in index.items():
            if group.currentIndex() in (1, 2) and item["kind"] != (
                "theme" if group.currentIndex() == 1 else "card"
            ):
                continue
            if (
                query.text().casefold()
                not in " ".join(
                    item[k] for k in ("title", "summary", "author", "id")
                ).casefold()
            ):
                continue
            tag = (
                "Update"
                if name in local and item["version"] > local[name]["version"]
                else "Installed"
                if name in local
                else item["kind"].title()
            )
            items.addItem(
                f"{item['title']}     /     {item['author']}     ·     v{item['version']}     ·     {tag}"
            )
            x = items.item(items.count() - 1)
            x.setData(Qt.UserRole, name)
            if name == key:
                items.setCurrentItem(x)
        if items.count() and not items.currentItem():
            items.setCurrentRow(0)

    def add():
        install(core, selected())
        refresh()

    def drop():
        remove(core, selected()["id"])
        refresh()

    def play():
        item = selected()
        if installed(core).get(item["id"]) != item:
            raise ValueError("Install this version first")
        if item["kind"] == "card":
            output.setText("       ".join(f"{a}   {b}" for a, b in render(item)))
            timer.start()
        elif win.confirm(
            "Replace the active palette and close Horizon? Unsaved edits will be discarded."
        ):
            import horizon

            win.check()
            s = core.state()
            s["themes"][s["theme"]] = item["data"].copy()
            design.validate(s)
            horizon.backup(core)
            core.apply(s, win.version)
            win.close()

    def poll():
        timer.stop()
        if items.isVisible():
            win.guard(play)

    timer.timeout.connect(poll)

    def load(raw):
        entries = parse(raw)
        catalog.clear()
        catalog.update(entries)
        group.setCurrentIndex(0)
        refresh()
        win.status.setText(f"Loaded {len(entries)} packages. Install each separately.")

    def local():
        path = QFileDialog.getOpenFileName(win, "Open catalog", "", "JSON (*.json)")[0]
        if path:
            with open(path, "rb") as stream:
                load(stream.read(262145))

    proc = QProcess(items)

    def sync():
        if proc.state() != QProcess.NotRunning:
            return
        win.status.setText("Refreshing from NeoQuantumForge/TIDE-Hyprland…")
        proc.start(sys.executable, ["-Es", str(HERE / "marketplace.py"), "--fetch"])

    def finish(code, *_):
        if code:
            win.status.setText("Catalog unavailable. Kept the current collection.")
        else:
            win.guard(lambda: load(bytes(proc.readAllStandardOutput())))

    proc.finished.connect(finish)
    proc.errorOccurred.connect(lambda *_: win.status.setText(proc.errorString()))
    items.currentItemChanged.connect(describe)
    query.textChanged.connect(refresh)
    group.currentIndexChanged.connect(refresh)
    v.addLayout(
        row(
            win.btn("Install / update", add),
            win.btn("Apply / run", play, True),
            win.btn("Stop", lambda: (timer.stop(), output.clear())),
            win.btn("Remove", drop),
        )
    )
    v.addLayout(
        row(
            win.btn("Refresh from GitHub", sync),
            win.btn("Local catalog", local),
            win.btn("Bundled", lambda: load((HERE / "marketplace.json").read_bytes())),
        )
    )
    refresh()


if __name__ == "__main__" and sys.argv[1:] == ["--fetch"]:
    print(json.dumps(list(fetch().values()), ensure_ascii=False))
