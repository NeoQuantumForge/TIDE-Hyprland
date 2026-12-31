"""Local Linux resource readings for TIDE. No remote probes or history files."""

from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, time, strftime
import math
import os
import socket

import psutil as ps
from PySide6.QtCore import Qt, QTimer, QObject, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QFont
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QComboBox,
    QTreeWidget,
    QTreeWidgetItem,
    QHeaderView,
    QFrame,
    QSizePolicy,
)
from studio import label, button, row, stylesheet

TOPICS = {"cpu": "CPU", "ram": "RAM", "disk": "Storage", "net": "Network"}
NA = "—"


def safe(fn, default=None):
    try:
        return fn()
    except (
        OSError,
        ps.Error,
        ValueError,
        OverflowError,
        NotImplementedError,
        RuntimeError,
    ):
        return default


def size(n):
    if n is None:
        return NA
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if abs(n) < 1024 or unit == "PiB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.2f} {unit}"
        n /= 1024


def speed(n):
    return size(n) + "/s" if n is not None else NA


def percent(n):
    return f"{n:.1f}%" if n is not None else NA


def ratio(n, total):
    return 100 * n / total if total else None


def rate(new, old, dt):
    if new is None or old is None or dt <= 0 or dt > 6 or new < old:
        return None
    return (new - old) / dt


def cpu_usage(new, old):
    if not new or not old:
        return None
    values = new._asdict()
    delta = {
        k: max(0, value - getattr(old, k))
        for k, value in values.items()
        if k not in ("guest", "guest_nice")
    }
    total = sum(delta.values())
    return ratio(max(0, total - delta["idle"] - delta.get("iowait", 0)), total)


def routes():
    result = {}
    for line in safe(lambda: Path("/proc/net/route").read_text(), "").splitlines()[1:]:
        f = line.split()
        if len(f) < 8 or f[1] != "00000000" or f[7] != "00000000":
            continue
        try:
            if not int(f[3], 16) & 1:
                continue
            via = socket.inet_ntoa(bytes.fromhex(f[2])[::-1])
            metric = int(f[6])
            if f[0] not in result or metric < result[f[0]][0]:
                result[f[0]] = (metric, via)
        except (OSError, ValueError):
            continue
    return result


def interface_order(names, stats, route):
    def rank(n):
        active = getattr(stats.get(n), "isup", False)
        return (
            n == "lo",
            not active,
            n not in route,
            route.get(n, (math.inf, None))[0],
            n,
        )

    return sorted(names, key=rank)


def hardware_temp():
    sensors = safe(ps.sensors_temperatures, {})
    values = [
        v.current
        for name, entries in sensors.items()
        if name.lower()
        in (
            "coretemp",
            "k10temp",
            "zenpower",
            "cpu_thermal",
            "x86_pkg_temp",
            "cpu-thermal",
        )
        for v in entries
        if v.current is not None and math.isfinite(v.current)
    ]
    return max(values, default=None)


def storage_paths():
    # Use directory mounts only. Avoid querying network shares or file bind mounts.
    mounts = {"/": "System"}
    for part in safe(ps.disk_partitions, []):
        if part.fstype in (
            "nfs",
            "nfs4",
            "cifs",
            "smb3",
            "9p",
            "ceph",
            "autofs",
        ) or part.fstype.startswith("fuse.sshfs"):
            continue
        if part.mountpoint != "/" and not part.mountpoint.startswith(
            (
                "/home",
                "/mnt/",
                "/media/",
                "/run/media/",
                "/var",
                "/boot",
                "/srv",
                "/opt",
                "/data",
            )
        ):
            continue
        if os.path.isdir(part.mountpoint):
            mounts[part.mountpoint] = part.fstype
    return mounts


def disk_data(path):
    fs = os.statvfs(path)
    total = fs.f_frsize * fs.f_blocks
    used = total - fs.f_frsize * fs.f_bfree
    avail = fs.f_frsize * fs.f_bavail
    device = os.stat(path).st_dev
    name = safe(
        lambda: (
            Path(f"/sys/dev/block/{os.major(device)}:{os.minor(device)}")
            .resolve(strict=True)
            .name
        )
    )
    stats = (
        safe(lambda: ps.disk_io_counters(perdisk=True, nowrap=False).get(name))
        if name
        else None
    )
    return dict(
        total=total,
        used=used,
        avail=avail,
        reserved=total - used - avail,
        pct=ratio(used, used + avail),
        inodes=fs.f_favail if fs.f_files else None,
        device=name,
        io=stats,
    )


def own_processes():
    found = {}
    for proc in ps.process_iter():
        try:
            with proc.oneshot():
                if proc.uids().effective != os.geteuid():
                    continue
                key = (proc.pid, proc.create_time())
                cpu = proc.cpu_times()
                found[key] = (
                    proc.name(),
                    cpu.user + cpu.system,
                    proc.memory_info().rss,
                )
        except (ps.Error, OSError):
            continue
    return found


class Sampler:
    """A single worker owns the previous counters. Rates use elapsed monotonic time."""

    def __init__(self):
        self.last = None
        self.prev = {}
        self.cores = []
        self.cpu = None
        self.processes = {}
        self.proc_time = None
        self.disk = {}
        self.paths = {}
        self.path_time = None

    def sample(self, detailed=False):
        now = monotonic()
        dt = now - self.last if self.last is not None else 0
        cpu = safe(ps.cpu_times)
        ram = safe(ps.virtual_memory)
        net = safe(lambda: ps.net_io_counters(pernic=True, nowrap=False), {}) or {}
        stats = safe(ps.net_if_stats, {})
        rt = routes()
        addresses = safe(ps.net_if_addrs, {}) if detailed else {}
        if not self.paths or now - self.path_time >= 5:
            self.paths = storage_paths() if detailed else {"/": "System"}
            self.path_time = now
        disks = {}
        for mount, fstype in self.paths.items():
            disk = safe(lambda: disk_data(mount))
            if disk is None:
                continue
            io = disk["io"]
            previous = self.disk.get(mount, {})
            old = (
                previous.get("io") if previous.get("device") == disk["device"] else None
            )
            disk.update(
                fs=fstype,
                read=rate(
                    getattr(io, "read_bytes", None),
                    getattr(old, "read_bytes", None),
                    dt,
                ),
                write=rate(
                    getattr(io, "write_bytes", None),
                    getattr(old, "write_bytes", None),
                    dt,
                ),
            )
            disks[mount] = disk
        links = {}
        for name in interface_order(net, stats, rt):
            counters = net[name]
            old = self.prev.get(name)
            down = rate(counters.bytes_recv, getattr(old, "bytes_recv", None), dt)
            up = rate(counters.bytes_sent, getattr(old, "bytes_sent", None), dt)
            links[name] = dict(
                rx=down,
                tx=up,
                counters=counters,
                stats=stats.get(name),
                route=rt.get(name, (0, None))[1],
                ips=[
                    a.address
                    for a in addresses.get(name, [])
                    if a.family in (socket.AF_INET, socket.AF_INET6)
                ],
            )
        result = dict(
            at=now,
            wall=strftime("%H:%M:%S"),
            cpu=cpu_usage(cpu, self.cpu) if 0 < dt <= 6 else None,
            memory=ram,
            ram=ratio(ram.total - ram.available, ram.total) if ram else None,
            disks=disks,
            links=links,
        )
        self.prev = net
        self.last = now
        self.cpu = cpu
        self.disk = disks
        if detailed:
            cores = safe(lambda: ps.cpu_times(percpu=True), [])
            processes = safe(own_processes, {})
            elapsed = now - self.proc_time if self.proc_time is not None else 0
            tasks = []
            for key, (name, ticks, rss) in processes.items():
                value = rate(ticks, self.processes.get(key, (None, None))[1], elapsed)
                tasks.append(
                    (name, key[0], None if value is None else 100 * value, rss)
                )
            result.update(
                cores=[cpu_usage(c, prev) for c, prev in zip(cores, self.cores)]
                if len(cores) == len(self.cores) and dt <= 6
                else [None] * len(cores),
                freq=getattr(safe(ps.cpu_freq), "current", None),
                temp=hardware_temp(),
                tasks=tasks,
                swap=safe(ps.swap_memory),
                load=safe(os.getloadavg),
                uptime=safe(lambda: max(0, int(time() - ps.boot_time()))),
            )
            self.cores = cores
            self.processes = processes
            self.proc_time = now
        return result


class Feed(QObject):
    """One in-flight sample at a time, with GUI updates on the main thread."""

    def __init__(self, parent, callback, detailed=False):
        super().__init__(parent)
        self.worker = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="tide-sample"
        )
        self.sampler = Sampler()
        self.detailed = detailed
        self.callback = callback
        self.job = None
        self.paused = False
        self.interval = 1
        self.next = 0
        self.closed = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(90)
        self.tick()

    def tick(self):
        if self.paused or self.closed:
            return
        if self.job is not None and self.job.done():
            done = self.job
            self.job = None
            self.callback(None if done.exception() else done.result())
        if self.job is None and monotonic() >= self.next:
            self.next = monotonic() + self.interval
            self.job = self.worker.submit(self.sampler.sample, self.detailed)

    def resume(self):
        self.paused = False
        self.job = None
        self.sampler = Sampler()
        self.next = 0

    def close(self):
        self.closed = True
        self.timer.stop()
        self.worker.shutdown(wait=False, cancel_futures=True)


def default_link(links):
    return next(
        (n for n in links if n != "lo" and getattr(links[n]["stats"], "isup", True)),
        None,
    )


def summary(data, iface=None, mount="/"):
    ram = data.get("memory")
    disk = data.get("disks", {}).get(mount)
    links = data.get("links", {})
    name = iface or default_link(links)
    link = links.get(name)
    return {
        "cpu": (percent(data.get("cpu")), "Overall CPU utilization"),
        "ram": (
            percent(data.get("ram")),
            f"{size(ram.total - ram.available)} used · {size(ram.available)} available · {size(ram.total)} total"
            if ram
            else "Memory unavailable",
        ),
        "disk": (
            percent(disk["pct"]) if disk else NA,
            f"{size(disk['used'])} used · {size(disk['avail'])} available · {size(disk['total'])} total"
            if disk
            else "Storage unavailable",
        ),
        "net": (
            speed(link["rx"]) if link else "Offline",
            f"{name}   ↓ {speed(link['rx'])}   ↑ {speed(link['tx'])}"
            if link
            else "No external interface",
        ),
    }


class MeterButton(QPushButton):
    def __init__(self, name, accent):
        super().__init__(name + "\n" + NA)
        self.setCursor(Qt.PointingHandCursor)
        self.accent = QColor(accent)
        self.trail = deque(maxlen=24)
        self.net = False

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.trail:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        x = 11
        w = self.width() - 2 * x
        y = self.height() - 8
        p.setPen(QPen(QColor("#344850"), 2))
        p.drawLine(QPointF(x, y), QPointF(x + w, y))
        p.setPen(QPen(self.accent, 2))
        if self.net:
            peak = max([1] + [v for v in self.trail if v is not None])
            for i, v in enumerate(reversed(self.trail)):
                if v is not None and v > 0:
                    xx = x + w - i * w / 23
                    p.drawLine(QPointF(xx, y), QPointF(xx, y - 7 * v / peak))
        elif self.trail[-1] is not None and self.trail[-1] > 0:
            p.drawLine(QPointF(x, y), QPointF(x + w * min(self.trail[-1] / 100, 1), y))


def create_quick(parent, layout):
    strip = QHBoxLayout()
    strip.setSpacing(5)
    parent.resources = {}
    for key, name in TOPICS.items():
        b = MeterButton(name, "#" + parent.s["themes"][parent.s["theme"]]["accent"])
        b.net = key == "net"
        b.clicked.connect(
            lambda checked=False, k=key: parent.launch(parent.core.BIN, "monitor", k)
        )
        b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        b.setFixedHeight(62)
        b.setStyleSheet(
            "QWidget#controls QPushButton {padding:2px 0 14px;font-size:12px;}"
        )
        strip.addWidget(b)
        parent.resources[key] = b
    layout.addLayout(strip)

    def refresh(data):
        for k, (value, hint) in summary(data or {}).items():
            if not data:
                value = NA
            title = TOPICS[k] if k != "net" else "Net ↓"
            if k == "net" and len(value) > 10:
                value = value.replace(" ", "")
            iface = default_link((data or {}).get("links", {}))
            parent.resources[k].trail.append(
                series(data, k, iface, "/")[0] if data else None
            )
            parent.resources[k].update()
            parent.resources[k].setText(title + "\n" + value)
            parent.resources[k].setToolTip(hint)
            parent.resources[k].setAccessibleName(TOPICS[k] + "   " + hint)

    if not parent.demo:
        parent.meters = Feed(parent, refresh)
    else:
        for b in parent.resources.values():
            b.setEnabled(False)


def series(snapshot, topic, iface, mount):
    if topic in ("cpu", "ram"):
        return snapshot[topic], None
    if topic == "disk":
        return snapshot["disks"].get(mount, {}).get("pct"), None
    link = snapshot["links"].get(iface, {})
    return link.get("rx"), link.get("tx")


class Plot(QWidget):
    def __init__(self, accent):
        super().__init__()
        self.setMinimumHeight(120)
        self.setMaximumHeight(200)
        self.colors = (QColor(accent), QColor("#FFBD83"))
        self.points = []
        self.network = False
        self.setAccessibleName("Recent usage over the last minute")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width() - 100
        h = self.height() - 39
        cap = (
            max([1] + [v for _, a, b in self.points for v in (a, b) if v is not None])
            if self.network
            else 100
        )
        font = QFont("DejaVu Sans")
        font.setPixelSize(11)
        p.setFont(font)
        for j in range(5):
            y = 9 + h * j / 4
            p.setPen(QColor("#29393f"))
            p.drawLine(QPointF(8, y), QPointF(8 + w, y))
            if j % 2 == 0:
                p.setPen(QColor("#a3b8c0"))
                p.drawText(
                    QRectF(w + 17, y - 9, 83, 18),
                    Qt.AlignVCenter,
                    speed(cap * (1 - j / 4)) if self.network else f"{100 - 25 * j}%",
                )
        for j, t in enumerate(("-60 s", "-45 s", "-30 s", "-15 s", "Now")):
            x = 8 + w * j / 4
            p.drawText(QRectF(max(0, x - 14), h + 16, 44, 19), Qt.AlignVCenter, t)
        if not self.points:
            return
        for index, color in enumerate(self.colors, 1):
            path = QPainterPath()
            last = None
            end = None
            for sample in self.points:
                t = sample[0]
                value = sample[index]
                if value is None:
                    last = None
                    end = None
                    continue
                x = 8 + w * (1 + (t - self.points[-1][0]) / 60)
                end = QPointF(x, 9 + h * (1 - min(value / cap, 1)))
                if last is None or t - last > 6:
                    path.moveTo(end)
                else:
                    path.lineTo(end)
                last = t
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(color, 2))
            p.drawPath(path)
            if end:
                p.setBrush(color)
                p.drawEllipse(end, 2.7, 2.7)


def details(topic, data, iface, mount):
    if topic == "cpu":
        temp = data["temp"]
        freq = data["freq"]
        load = "   ".join(f"{v:.2f}" for v in data["load"]) if data["load"] else NA
        return [
            ("In use", percent(data["cpu"])),
            ("Logical CPUs", str(len(data["cores"]) or NA)),
            ("Mean clock", f"{freq / 1000:.2f} GHz" if freq else NA),
            ("Peak sensor", f"{temp:.0f} °C" if temp is not None else NA),
            ("Load · 1/5/15 min", load),
        ]
    if topic == "ram":
        m = data["memory"]
        sw = data["swap"]
        return [
            ("Used", size(m.total - m.available) if m else NA),
            ("Available", size(m.available) if m else NA),
            ("Total RAM", size(m.total) if m else NA),
            ("Cache", size(getattr(m, "cached", None))),
            ("Swap used / total", f"{size(sw.used)} / {size(sw.total)}" if sw else NA),
        ]
    if topic == "disk":
        info = data["disks"].get(mount, {})
        return [
            (caption, size(info.get(field)))
            for caption, field in (
                ("Used", "used"),
                ("Available", "avail"),
                ("Total space", "total"),
                ("Reserved", "reserved"),
            )
        ] + [
            ("Read / write", f"{speed(info.get('read'))} / {speed(info.get('write'))}")
        ]
    net = data["links"].get(iface, {})
    stats = net.get("counters")
    return [
        ("↓ Download", speed(net.get("rx"))),
        ("↑ Upload", speed(net.get("tx"))),
        ("Received", size(getattr(stats, "bytes_recv", None))),
        ("Sent", size(getattr(stats, "bytes_sent", None))),
        (
            "Link speed",
            f"{net['stats'].speed} Mb/s"
            if net.get("stats") and net["stats"].speed > 0
            else NA,
        ),
    ]


def rows(topic, s, iface, mount):
    if topic in ("cpu", "ram"):
        rank = 2 if topic == "cpu" else 3
        tasks = sorted(s["tasks"], key=lambda x: x[rank] or 0, reverse=True)
        entries = [
            (name, str(pid), percent(cpu), size(rss))
            for name, pid, cpu, rss in tasks[:20]
        ]
        return ("My processes", "PID", "CPU · one core", "Resident RAM"), entries
    if topic == "disk":
        entries = []
        for path, info in s["disks"].items():
            entries.append(
                (
                    path,
                    info["device"] or info["fs"],
                    size(info["used"]),
                    size(info["avail"]),
                    size(info["total"]),
                    percent(info["pct"]),
                )
            )
        return ("Mount", "Device / FS", "Used", "Available", "Total", "Used %"), entries
    info = s["links"].get(iface)
    if not info:
        return ("Link", "Details"), [("Adapter", "No interfaces found")]
    st = info["stats"]
    c = info["counters"]
    return ("Interface", "Details"), [
        ("State", ("Up" if st.isup else "Down") if st else NA),
        ("Addresses", ", ".join(info["ips"]) or NA),
        ("Default IPv4 gateway", info["route"] or NA),
        ("MTU", str(st.mtu) if st else NA),
        ("Packets   RX / TX", f"{c.packets_recv:,} / {c.packets_sent:,}"),
        ("Errors   RX / TX", f"{c.errin:,} / {c.errout:,}"),
        ("Drops   RX / TX", f"{c.dropin:,} / {c.dropout:,}"),
    ]


class CoreGrid(QWidget):
    def __init__(self, color):
        super().__init__()
        self.color = QColor(color)
        self.values = []
        self.setFixedHeight(44)
        self.setToolTip("Each column is a logical CPU, from left to right.")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        width = self.width() / max(1, len(self.values))
        pad = min(3, width * 0.12)
        p.setPen(Qt.NoPen)
        for i, n in enumerate(self.values):
            left = i * width + pad
            p.setBrush(QColor("#203138"))
            p.drawRoundedRect(QRectF(left, 1, width - 2 * pad, 40), 6, 6)
            if n is not None:
                bar = 38 * n / 100
                p.setBrush(self.color)
                p.drawRoundedRect(QRectF(left, 41 - bar, width - 2 * pad, bar), 2, 2)
            if width >= 39:
                p.setPen(QColor("white" if (n or 0) < 55 else "#0b191c"))
                font = QFont("DejaVu Sans")
                font.setPixelSize(12)
                font.setBold(True)
                p.setFont(font)
                p.drawText(
                    QRectF(left, 0, width - 2 * pad, 40),
                    Qt.AlignCenter,
                    f"{n:.0f}%" if n is not None else NA,
                )
                p.setPen(Qt.NoPen)

    def mouseMoveEvent(self, event):
        i = int(event.position().x() / self.width() * len(self.values))
        if 0 <= i < len(self.values):
            self.setToolTip(f"CPU {i}   {percent(self.values[i])}")


class Monitor(QWidget):
    def __init__(self, settings, topic="cpu", start=True):
        super().__init__()
        self.setObjectName("surface")
        self.setWindowTitle("TIDE  /  Resource monitor")
        self.resize(1010, 708)
        p = settings["themes"][settings["theme"]]
        accent = "#" + p["accent"]
        self.setStyleSheet(
            stylesheet(accent)
            + """
        QFrame#plotCard {background:#101d23;border:1px solid #26383e;border-radius:12px;}
        QPushButton#tab {text-align:left;font-size:15px;padding:11px 14px;font-weight:600;}
        QPushButton#tab:checked {background:#203331;color:ACC;border:1px solid ACC;}
        QLabel#metric {font-size:17px;font-weight:600;}
        QTreeWidget {background:#11191e;border:0px;outline:0;}
        QTreeWidget::item {padding:4px 7px;border-bottom:1px solid #23343b;}
        QTreeWidget::item:selected {color:ACC;background:#203331;}
        QHeaderView::section {background:#19272d;color:#b8ccd2;border:0;padding:6px 9px;}
        QComboBox {padding:6px 14px;font-size:13px;}
        """.replace("ACC", accent)
        )
        self.history = deque(maxlen=70)
        self.topic = topic if topic in TOPICS else "cpu"
        self.choices = {"net": None, "disk": "/"}
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        page = QWidget()
        page.setObjectName("surface")
        page.setMinimumSize(910, 580)
        scroll.setWidget(page)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        v = QVBoxLayout(page)
        v.setSpacing(12)
        v.setContentsMargins(22, 18, 22, 16)
        self.status = label("Sampling…", "note")
        self.pause = button("Pause", self.freeze)
        self.interval = QComboBox()
        self.interval.addItems(["1 second", "2 seconds", "5 seconds"])
        self.interval.setAccessibleName("Refresh interval")
        v.addLayout(
            row(
                label("≋ TIDE", "brand"),
                label("   Resource monitor", "title"),
                None,
                self.status,
                self.interval,
                self.pause,
            )
        )
        self.tabs = {}
        tabs = QHBoxLayout()
        for k, name in TOPICS.items():
            b = button(name, lambda key=k: self.choose(key), "tab")
            b.setCheckable(True)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            tabs.addWidget(b, 1)
            self.tabs[k] = b
        v.addLayout(tabs)
        frame = QFrame()
        frame.setObjectName("plotCard")
        card = QVBoxLayout(frame)
        card.setContentsMargins(14, 11, 14, 10)
        self.title = label("", "section")
        self.legend = label("", "note")
        self.selector = QComboBox()
        self.selector.setMinimumWidth(165)
        self.selector.setMaximumWidth(280)
        self.selector.setAccessibleName("Mount or interface")
        self.selector.currentIndexChanged.connect(self.switch_source)
        card.addLayout(row(self.title, None, self.legend, self.selector))
        self.chart = Plot(accent)
        card.addWidget(self.chart, 1)
        self.chips = []
        metrics = QHBoxLayout()
        for i in range(5):
            box = QVBoxLayout()
            k = label("", "note")
            value = label(NA, "metric")
            for w in (k, value):
                w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                box.addWidget(w)
            self.chips.append((k, value))
            metrics.addLayout(box, 2 if i == 4 else 1)
        card.addLayout(metrics)
        v.addWidget(frame, 3)
        self.cores = CoreGrid(accent)
        self.cores.setMouseTracking(True)
        v.addWidget(self.cores)
        self.note = label("", "note")
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        self.table = QTreeWidget()
        self.table.setRootIsDecorated(False)
        self.table.setUniformRowHeights(True)
        self.table.setSelectionMode(QTreeWidget.NoSelection)
        self.table.header().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.itemActivated.connect(self.mount_activated)
        v.addWidget(self.table, 3)
        self.footer = label("Reading local counters…", "note")
        v.addWidget(self.footer)
        self.feed = Feed(self, self.accept, True) if start else None
        self.interval.currentIndexChanged.connect(self.set_interval)
        self.choose(self.topic)

    def set_interval(self, index):
        if self.feed:
            self.feed.interval = (1, 2, 5)[index]

    def freeze(self):
        if not self.feed:
            return
        if self.feed.paused:
            self.history.clear()
            self.feed.resume()
            self.pause.setText("Pause")
            self.status.setText("Resampling…")
        else:
            self.feed.paused = True
            self.status.setText("Paused")
            self.pause.setText("Resume")

    def choose(self, key):
        self.topic = key
        for k, b in self.tabs.items():
            b.setChecked(k == key)
        self.cores.setVisible(key == "cpu")
        self.selector.setVisible(key in self.choices)
        self.title.setText(
            {
                "cpu": "PROCESSOR   /   ALL CORES",
                "ram": "MEMORY   /   IN USE",
                "disk": "STORAGE   /   UTILIZATION",
                "net": "NETWORK   /   TRANSFER",
            }[key]
        )
        self.legend.setText(
            f'<span style="color:{self.chart.colors[0].name()}">↓ Receive</span> &nbsp; <span style="color:#FFBD83">↑ Send</span>'
            if key == "net"
            else "Last 60 seconds"
        )
        if self.history:
            self.render_data()

    def mount_activated(self, item, column):
        if self.topic == "disk":
            self.selector.setCurrentText(item.text(0))

    def switch_source(self, index):
        if index >= 0 and self.topic in self.choices:
            self.choices[self.topic] = self.selector.currentText()
            self.render_data()

    def accept(self, data):
        if data is None:
            self.status.setText("Read failed · last values")
            return
        if self.history:
            self.history[-1].pop("tasks", None)
        self.history.append(data)
        while self.history and data["at"] - self.history[0]["at"] > 60:
            self.history.popleft()
        self.status.setText("Live   " + data["wall"])
        self.render_data()

    def render_data(self):
        s = self.history[-1]
        topic = self.topic
        for key, sources in (("net", s["links"]), ("disk", s["disks"])):
            if self.choices[key] not in sources:
                self.choices[key] = next(iter(sources), None)
            if topic == key:
                self.selector.blockSignals(True)
                if list(sources) != [
                    self.selector.itemText(i) for i in range(self.selector.count())
                ]:
                    self.selector.clear()
                    self.selector.addItems(list(sources))
                if self.choices[key]:
                    self.selector.setCurrentText(self.choices[key])
                self.selector.blockSignals(False)
        iface = self.choices["net"]
        mount = self.choices["disk"]
        for k, (val, hint) in summary(s, iface, mount).items():
            name = TOPICS[k]
            b = self.tabs[k]
            b.setText(name + "     " + val)
            b.setToolTip(hint)
        self.chart.network = topic == "net"
        self.chart.points = [
            (it["at"], *series(it, topic, iface, mount)) for it in self.history
        ]
        self.chart.update()
        for (k, v), (text, value) in zip(self.chips, details(topic, s, iface, mount)):
            k.setText(text)
            v.setText(value)
            v.setToolTip(value)
        self.cores.values = s["cores"]
        self.cores.update()
        inodes = s["disks"].get(mount, {}).get("inodes")
        inode_hint = f"   Free inodes   {inodes:,}" if inodes is not None else ""
        self.note.setText(
            {
                "cpu": "Logical CPU load above. Top processes for your user below. A multithreaded app can exceed 100% of one core.",
                "ram": "Used = total − available. Available includes reclaimable memory. Per-process RSS can include shared pages.",
                "disk": "Usage excludes reserved space. Shared volumes can appear more than once."
                + inode_hint,
                "net": (
                    "Loopback only. These are local transfers."
                    if iface == "lo" and len(s["links"]) == 1
                    else "Rates and counters are for the selected interface. Totals reset when the interface resets."
                ),
            }[topic]
        )
        headings, entries = rows(topic, s, iface, mount)
        if self.table.property("columns") != headings[0]:
            self.table.clear()
            self.table.setColumnCount(len(headings))
            self.table.setHeaderLabels(headings)
            self.table.setProperty("columns", headings[0])
            header = self.table.header()
            header.setStretchLastSection(False)
            for i in range(len(headings)):
                header.setSectionResizeMode(
                    i,
                    QHeaderView.Stretch
                    if i == (1 if topic == "net" else 0)
                    else QHeaderView.ResizeToContents,
                )
        for i, values in enumerate(entries):
            item = self.table.topLevelItem(i) or QTreeWidgetItem(self.table)
            for j, value in enumerate(values):
                item.setText(j, value)
                item.setToolTip(j, value)
        while self.table.topLevelItemCount() > len(entries):
            self.table.takeTopLevelItem(len(entries))
        up = s["uptime"]
        uptime = (
            f"{up // 86400}d {up // 3600 % 24}h {up // 60 % 60}m"
            if up is not None
            else NA
        )
        self.footer.setText(
            f"Uptime   {uptime}       ·       {len(s['tasks'])} user processes       ·       {len(s['links'])} interfaces       ·       Esc to close"
        )

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, event):
        if self.feed:
            self.feed.close()
        super().closeEvent(event)


def run(settings, topic):
    app = QApplication(["tide-monitor"])
    app.setDesktopFileName("tide-monitor")
    win = Monitor(settings, topic)
    win.show()
    app.exec()
