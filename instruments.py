"""Paintable widgets. Persistent layouts contain preferences, never audio or network responses."""

from datetime import datetime, date, timedelta
from collections import deque
from pathlib import Path
import calendar, json, math, time, re
from html.parser import HTMLParser
from PySide6.QtCore import Qt, QRectF, QPointF, QProcess, QUrl
from PySide6.QtGui import (
    QPainter,
    QPainterPath,
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPen,
)
from PySide6.QtWidgets import QWidget, QMenu
from PySide6.QtNetwork import QNetworkRequest, QNetworkAccessManager
from soundstage import image, stamp
import harbor, players

KINDS = [
    "Lyrics",
    "Now playing",
    "Cover",
    *players.FACES,
    "Record player",
    "Spectrum",
    "Picture",
    "Analog",
    "Tokyo clock",
    "Weather",
    "GitHub",
    "Countdown",
    *harbor.WIDGETS,
]
MUSIC = {"Lyrics", "Now playing", "Vinyl", "Cover", "Record player", "Media"} | set(
    players.FACES
)


def defaults(kind):
    w, h = {
        **{name: (400, 272) for name in players.FACES[1:]},
        "Now playing": (410, 155),
        "Media": (410, 155),
        "Lyrics": (620, 108),
        "Spectrum": (850, 120),
        "Record player": (320, 420),
        "Weather": (320, 170),
        "GitHub": (350, 165),
        "Picture": (330, 300),
        "Calendar": (325, 255),
    }.get(kind, (256, 256) if kind in ("Analog", "Vinyl", "Cover") else (300, 150))
    return dict(
        kind=kind,
        x=48,
        y=85,
        w=w,
        h=h,
        opacity=100,
        bg=0 if kind in ("Picture", "Vinyl", "Cover", "Spectrum") else 89,
        border=0,
        radius=0 if kind in ("Picture", "Cover") else 23,
        accent="#83efd0",
        ink="#f0fff9",
        base="#0c1b22",
        font="DejaVu Sans",
        size=100,
        fit="Crop",
        path="",
        text="",
        keep=False,
        locked=False,
        monitor="",
        style="Bars",
        rotate=True,
        hide=False,
    )


def validate(c):
    if (
        not isinstance(c, dict)
        or c.get("kind") not in KINDS
        or set(c) != set(defaults(c["kind"]))
    ):
        raise ValueError("Unknown widget")
    for k, v in defaults(c["kind"]).items():
        if type(c[k]) != type(v):
            raise ValueError("Invalid widget setting")
    for key in ("ink", "accent", "base"):
        if not re.fullmatch("#[a-fA-F0-9]{6}", c[key]):
            raise ValueError("Invalid color")
    for key, a, b in [
        ("w", 24, 16384),
        ("h", 24, 16384),
        ("x", -65535, 65535),
        ("y", -65535, 65535),
        ("bg", 0, 100),
        ("opacity", 5, 100),
        ("radius", 0, 8192),
        ("border", 0, 48),
        ("size", 30, 300),
    ]:
        if not a <= c[key] <= b:
            raise ValueError("Out of range " + key)
    if c["kind"] == "Timer" and c["text"] and not 1 <= int(c["text"]) <= 1440:
        raise ValueError("Timer minutes")
    if c["path"] and not Path(c["path"]).is_absolute():
        raise ValueError("Choose a local file")
    return c


class CalendarData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if (
            tag == "td"
            and a.get("data-level") in ("0", "1", "2", "3", "4")
            and a.get("data-date")
        ):
            self.days[a["data-date"]] = int(a["data-level"])


def endpoint(kind, text):
    if kind == "Weather":
        lat, lon = map(float, text.split(","))
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,apparent_temperature,wind_speed_10m&hourly=temperature_2m&forecast_hours=8"
    elif kind == "GitHub" and re.fullmatch(r"[A-Za-z0-9-]{1,39}", text):
        return "https://github.com/users/" + text + "/contributions"
    raise ValueError("Enter latitude,longitude or a GitHub username")


class Signals:
    def __init__(self, owner):
        self.net = QNetworkAccessManager(owner)
        self.results = {}
        self.pending = set()

    def request(self, kind, text):
        url = endpoint(kind, text)
        if url in self.pending:
            return
        self.pending.add(url)
        req = QNetworkRequest(QUrl(url))
        req.setTransferTimeout(12000)
        req.setAttribute(
            QNetworkRequest.RedirectPolicyAttribute,
            QNetworkRequest.SameOriginRedirectPolicy,
        )
        reply = self.net.get(req)

        def finish():
            self.pending.discard(url)
            try:
                raw = bytes(reply.read(2000000)).decode()
                if kind == "Weather":
                    j = json.loads(raw)
                    now = j["current"]
                    data = [
                        float(now[k])
                        for k in (
                            "temperature_2m",
                            "apparent_temperature",
                            "wind_speed_10m",
                        )
                    ] + [float(x) for x in j["hourly"]["temperature_2m"]]
                    if not all(map(math.isfinite, data)):
                        raise ValueError()
                else:
                    tree = CalendarData()
                    tree.feed(raw)
                    data = tree.days
                self.results[url] = data
            except (ValueError, TypeError, KeyError):
                self.results.pop(url, None)
            reply.deleteLater()

        reply.finished.connect(finish)


def bands(samples):
    """Hann-windowed 512 point radix-2 FFT. Return 64 compressed magnitude bars."""
    n = 512
    if len(samples) < n:
        return []
    z = [
        x * (0.5 - 0.5 * math.cos(2 * math.pi * i / (n - 1))) / 32768
        for i, x in enumerate(samples[:n])
    ]
    j = 0
    for i in range(1, n):
        b = n >> 1
        while j & b:
            j ^= b
            b >>= 1
        j ^= b
        if i < j:
            z[i], z[j] = z[j], z[i]
    block = 2
    while block <= n:
        half = block // 2
        step = complex(math.cos(-math.tau / block), math.sin(-math.tau / block))
        for start in range(0, n, block):
            phase = 1
            for i in range(start, start + half):
                t = z[i + half] * phase
                z[i], z[i + half] = z[i] + t, z[i] - t
                phase *= step
        block *= 2
    return [
        min(255, round(56 * math.log1p(8 * max(abs(x) for x in z[i : i + 4]))))
        for i in range(1, 256, 4)
    ]


class Spectrum:
    def __init__(self, host):
        from PySide6.QtMultimedia import QAudioFormat, QAudioBufferOutput

        f = QAudioFormat()
        f.setSampleFormat(QAudioFormat.Int16)
        f.setSampleRate(44100)
        f.setChannelCount(1)
        self.tap = QAudioBufferOutput(f, host)
        self.tap.audioBufferReceived.connect(self.audio)
        self.host = host
        self.bands = []
        self.buf = b""
        self.proc = QProcess(host)
        self.proc.readyReadStandardOutput.connect(self.read)
        self.proc.readyReadStandardError.connect(self.proc.readAllStandardError)
        self.last = 0
        self.last_audio = 0
        self.pcm = b""

    def audio(self, buf):
        if not buf.isValid():
            return
        from array import array

        self.pcm = (self.pcm + bytes(buf.constData()))[-1024:]
        now = time.monotonic()
        if len(self.pcm) == 1024 and now - self.last_audio > 0.035:
            self.bands = bands(array("h", self.pcm))
            self.last = self.last_audio = now

    def read(self):
        self.buf += bytes(self.proc.readAllStandardOutput())
        lines = self.buf.split(b"\n")
        self.buf = lines.pop()[-2048:]
        if time.monotonic() - self.last_audio < 0.35:
            return
        for raw in lines[::-1]:
            row = raw.rstrip(b";").split(b";")
            if len(row) == 64 and all(
                x.isdigit() and len(x) <= 3 and int(x) <= 255 for x in row
            ):
                self.bands = list(map(int, row))
                self.last = time.monotonic()
                break

    def enable(self, on):
        self.host.deck.player.setAudioBufferOutput(self.tap if on else None)
        if on and self.proc.state() == QProcess.NotRunning:
            path = (self.host.core.runtime() or self.host.core.ROOT) / "spectrum.conf"
            self.host.core.atomic(
                path,
                "[general]\nbars=64\nframerate=24\n[input]\nmethod=pulse\nsource=auto\n[output]\nmethod=raw\nraw_target=/dev/stdout\ndata_format=ascii\nascii_max_range=255\nbar_delimiter=59\nframe_delimiter=10\n",
            )
            self.proc.start("cava", ["-p", str(path)])
        if not on and self.proc.state() != QProcess.NotRunning:
            self.proc.terminate()
            if not self.proc.waitForFinished(500):
                self.proc.kill()
                self.proc.waitForFinished(500)
            self.bands = []
            self.buf = b""


def pathline(data, x, y, w, h, fixed=False):
    path = QPainterPath()
    if not data:
        return path
    low, hi = (0, 100) if fixed else (min(data), max(data))
    for i, n in enumerate(data):
        pt = QPointF(
            x + i * w / max(1, len(data) - 1), y + h - (n - low) * h / max(1, hi - low)
        )
        if i:
            path.lineTo(pt)
        else:
            path.moveTo(pt)
    return path


class Tile(QWidget):
    def __init__(self, host, c, sample=False):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
            if not sample
            else Qt.Widget,
        )
        self.host = host
        self.c = validate(c)
        self.sample = sample
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumSize(24, 24)
        self.setMouseTracking(True)
        self.resize(c["w"], c["h"])
        self.pic = image(c["path"])
        self.history = deque(maxlen=65)
        self.value = "—"
        self.began = None
        self.setToolTip(
            "Drag to move · drag bottom right to resize · right-click for options"
        )
        self.last_tick = 0
        self.elapsed = 0.0
        self.rolling = None

    def phase(self, now):
        if self.host.deck.playing and self.c["rotate"]:
            if self.rolling is not None:
                self.elapsed += max(0, now - self.rolling)
            self.rolling = now
        else:
            self.rolling = None
        return self.elapsed

    def data(self):
        c = self.c
        k = c["kind"]
        if k in ("Weather", "GitHub") and c["text"]:
            try:
                self.host.signals.request(k, c["text"])
            except ValueError:
                pass

    def measure(self, values):
        self.value = str(values.get(self.c["kind"], "—"))
        m = re.match(r"([0-9.]+)\s*([KMGT]i?B)?", self.value)
        if m:
            unit = (m[2] or "B")[0]
            self.history.append(float(m[1]) * 1024 ** ("BKMGT".index(unit)))

    def mousePressEvent(self, e):
        if self.sample:
            return
        if e.button() == Qt.RightButton:
            self.menu(e.globalPosition().toPoint())
            return
        k = self.c["kind"]
        x = e.position().x() / self.width()
        y = e.position().y() / self.height()
        if (
            k in ("Now playing", "Media", "Record player")
            and y > 0.60
            and x < 0.94
            and (k == "Record player" or x > 0.37)
        ):
            a = (x - 0.38) / 0.56 if k != "Record player" else (x - 0.08) / 0.84
            if (
                0.62 < y < 0.75
                and k != "Record player"
                or k == "Record player"
                and 0.75 < y < 0.84
            ):
                self.host.deck.command(
                    "position", int(max(0, min(1, a)) * self.host.deck.length)
                )
            elif y > 0.76:
                self.host.deck.command(
                    ["previous", "play-pause", "next"][min(2, max(0, int(a * 3)))]
                )
            return
        if self.c["locked"]:
            return
        if (
            self.width() - e.position().x() < 18
            and self.height() - e.position().y() < 18
        ):
            self.windowHandle().startSystemResize(Qt.BottomEdge | Qt.RightEdge)
        else:
            self.windowHandle().startSystemMove()

    def mouseReleaseEvent(self, e):
        if not self.sample:
            self.host.sync_later()

    def wheelEvent(self, e):
        if not self.sample and not self.c["locked"]:
            f = 1.08 if e.angleDelta().y() > 0 else 1 / 1.08
            self.resize(
                max(24, min(self.screen().geometry().width(), int(self.width() * f))),
                max(24, min(self.screen().geometry().height(), int(self.height() * f))),
            )
            self.host.sync_later()

    def menu(self, pt):
        m = QMenu(self)
        m.addAction("Edit widget", lambda: self.host.edit(self))
        m.addAction("Listening Room", lambda: self.host.page(0))
        for key, txt in [("keep", "Restore at login"), ("locked", "Lock position")]:
            a = m.addAction(txt)
            a.setCheckable(True)
            a.setChecked(self.c[key])
            a.triggered.connect(lambda on, k=key: self.host.change(self, k, on))
        if self.c["kind"] in players.FACES:
            sub = m.addMenu("Change player theme")
            for name in players.FACES:
                sub.addAction(
                    name,
                    lambda checked=False, n=name: self.host.change(self, "kind", n),
                )
        if self.c["kind"] in MUSIC:
            for txt, cmd in [
                ("Previous", "previous"),
                ("Play / Pause", "play-pause"),
                ("Next", "next"),
            ]:
                m.addAction(
                    txt, lambda checked=False, cmd=cmd: self.host.deck.command(cmd)
                )
        if self.c["kind"] in ("Timer", "Stopwatch"):
            m.addAction(
                "Start / Reset", lambda: setattr(self, "began", time.monotonic())
            )
        m.addAction("Remove", lambda: self.host.remove(self))
        m.exec(pt)

    def paintEvent(self, event):
        p = QPainter(self)
        try:
            self.paint(p)
        finally:
            p.end()

    def paint(self, p):
        w, h = self.width(), self.height()
        c = self.c
        k = c["kind"]
        deck = self.host.deck
        accent, ink, base = [QColor(c[n]) for n in ("accent", "ink", "base")]
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.setOpacity(c["opacity"] / 100)
        pad = min(c["border"] / 2, w / 4, h / 4)
        box = QRectF(pad, pad, w - 2 * pad, h - 2 * pad)
        mask = QPainterPath()
        mask.addRoundedRect(box, c["radius"], c["radius"])
        p.setClipPath(mask)
        base.setAlphaF(c["bg"] / 100)
        p.fillPath(mask, base)

        def text(msg, x, y, b, d, size=15, col=ink, bold=False, align=Qt.AlignLeft):
            font = QFont(c["font"])
            font.setPixelSize(max(5, int(size * c["size"] / 100)))
            font.setBold(bold)
            p.setPen(col)
            p.setFont(font)
            p.drawText(
                QRectF(x, y, b, d),
                align | Qt.AlignVCenter,
                QFontMetrics(font).elidedText(str(msg), Qt.ElideRight, int(max(0, b))),
            )

        def drawpic(pic, x, y, b, d, r=0):
            if pic.isNull():
                text(
                    "♪" if k != "Picture" else "Select artwork",
                    x,
                    y,
                    b,
                    d,
                    min(b, d) * 0.19,
                    accent,
                    True,
                    Qt.AlignCenter,
                )
                return
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(x, y, b, d), r, r)
            p.setClipPath(clip, Qt.IntersectClip)
            sx, sy = b / pic.width(), d / pic.height()
            if c["fit"] != "Stretch":
                sx = sy = (min if c["fit"] == "Fit" else max)(sx, sy)
            a, bb = pic.width() * sx, pic.height() * sy
            p.drawPixmap(
                QRectF(x + (b - a) / 2, y + (d - bb) / 2, a, bb),
                pic,
                QRectF(pic.rect()),
            )
            p.restore()

        def line(vals, x, y, b, d, fixed=False):
            if len(vals) < 2:
                return
            a = pathline(vals, x, y, b, d, fixed)
            p.setPen(QPen(accent, 2))
            p.setBrush(Qt.NoBrush)
            p.drawPath(a)
            a.lineTo(x + b, y + d)
            a.lineTo(x, y + d)
            a.closeSubpath()
            grad = QLinearGradient(0, y, 0, y + d)
            color = QColor(accent)
            color.setAlpha(95)
            grad.setColorAt(0, color)
            color.setAlpha(3)
            grad.setColorAt(1, color)
            p.fillPath(a, grad)

        def vinyl(x, y, size):
            p.save()
            p.translate(x + size / 2, y + size / 2)
            p.rotate(self.phase(time.monotonic()) * 36 % 360)
            p.setBrush(QColor("#0b0f17"))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(), size * 0.5, size * 0.5)
            for i in range(22, 49):
                p.setPen(QColor("#33353f") if i % 4 else QColor("#555568"))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(), size * i / 100, size * i / 100)
            drawpic(
                deck.artwork(),
                -size * 0.32,
                -size * 0.32,
                size * 0.64,
                size * 0.64,
                size * 0.32,
            )
            p.setPen(QPen(accent, 2))
            p.setBrush(QColor("#11171b"))
            p.drawEllipse(QPointF(), size * 0.042, size * 0.042)
            p.restore()

        def centered(msg, y, d, size, col=ink):
            text(msg, 0.04 * w, y, 0.92 * w, d, size, col, True, Qt.AlignCenter)

        now = datetime.now()
        if k in ("Cover", "Picture"):
            drawpic(self.pic if k == "Picture" else deck.artwork(), 0, 0, w, h)
        elif k == "Lyrics":
            import resonance

            centered(resonance.lyric(deck), 0, h, min(28, h * 0.32, w * 0.034), accent)
        elif k == "Vinyl":
            vinyl((w - min(w, h)) / 2, (h - min(w, h)) / 2, min(w, h))
        elif k in players.FACES:
            players.mechanism(
                p, k, w, h, deck, accent, ink, drawpic, self.phase(time.monotonic())
            )
        elif k in ("Now playing", "Media", "Record player"):
            tall = k == "Record player"
            title, artist, album = deck.info()
            if tall:
                side = min(0.84 * w, 0.54 * h)
                vinyl((w - side) / 2, 0.04 * h, side)
                centered(title, 0.58 * h, 0.09 * h, min(w * 0.07, h * 0.055))
                centered(artist, 0.665 * h, 0.07 * h, min(16, h * 0.04), accent)
                x = 0.08 * w
                b = 0.84 * w
                y = 0.79 * h
            else:
                drawpic(deck.artwork(), 0.035 * w, 0.1 * h, 0.30 * w, 0.8 * h, 0.09 * h)
                x = 0.38 * w
                b = 0.56 * w
                y = 0.675 * h
                text(
                    "PLAYING" if deck.playing else "TIDE   /   MUSIC",
                    x,
                    0.07 * h,
                    b,
                    0.15 * h,
                    min(12, h * 0.091),
                    accent,
                    True,
                )
                text(
                    title,
                    x,
                    0.225 * h,
                    b,
                    0.22 * h,
                    min(h * 0.15, w * 0.055),
                    ink,
                    True,
                )
                text(artist, x, 0.43 * h, b, 0.16 * h, min(h * 0.11, w * 0.042))
            p.fillRect(QRectF(x, y, b, 3), QColor("#72838b"))
            p.fillRect(
                QRectF(x, y, b * min(1, deck.position / max(1, deck.length)), 3), accent
            )
            for i, sym in enumerate(["◀◀", "Ⅱ" if deck.playing else "▶", "▶▶"]):
                text(
                    sym,
                    x + i * b / 3,
                    h * (0.84 if tall else 0.735),
                    b / 3,
                    h * (0.12 if tall else 0.21),
                    min(19, h * 0.115),
                    accent if i == 1 else ink,
                    True,
                    Qt.AlignCenter,
                )
        elif k == "Spectrum":
            vals = (
                self.host.spectrum.bands
                if time.monotonic() - self.host.spectrum.last < 2
                else []
            )
            if not vals:
                centered("Waiting for audio", 0, h, min(14, h * 0.32), accent)
            elif c["style"] == "Wave":
                line([v * 100 / 255 for v in vals], 0, 0, w, h, True)
            else:
                a = w / len(vals)
                for i, n in enumerate(vals):
                    height = max(1, n * h / 255)
                    color = QColor.fromRgbF(
                        *[
                            v + (q - v) * i / 64
                            for v, q in zip(accent.getRgbF()[:3], ink.getRgbF()[:3])
                        ]
                    )
                    p.fillRect(
                        QRectF(
                            i * a,
                            (h - height) / 2 if c["style"] == "Mirror" else h - height,
                            a * 0.79,
                            height,
                        ),
                        color,
                    )
        elif k == "Analog":
            a = min(w, h) * 0.45
            p.translate(w / 2, h / 2)
            for i in range(60):
                p.setPen(QPen(accent if i % 5 == 0 else ink, 2 if i % 5 else 3))
                p.drawLine(
                    QPointF(0, -a), QPointF(0, -a * (0.89 if not i % 5 else 0.96))
                )
                p.rotate(6)
            for degrees, length, width, col in [
                ((now.hour + now.minute / 60) * 30, 0.52, 0.069, ink),
                (now.minute * 6, 0.76, 0.043, ink),
                (now.second * 6, 0.79, 0.015, accent),
            ]:
                p.save()
                p.rotate(degrees)
                p.setPen(QPen(col, max(1, a * width), Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(), QPointF(0, -a * length))
                p.restore()
            p.resetTransform()
        elif k in ("Clock", "Tokyo clock", "UTC"):
            dt = now
            if k != "Clock":
                from zoneinfo import ZoneInfo

                dt = now.astimezone(
                    ZoneInfo("Asia/Tokyo" if k == "Tokyo clock" else "UTC")
                )
            centered(
                dt.strftime("%H:%M"), 0.085 * h, 0.60 * h, min(h * 0.49, w * 0.248)
            )
            centered(
                ("TOKYO   " if k == "Tokyo clock" else "UTC   " if k == "UTC" else "")
                + dt.strftime("%a   %d %b").upper(),
                0.65 * h,
                0.23 * h,
                min(17, h * 0.115),
                accent,
            )
        elif k == "Calendar":
            centered(now.strftime("%B   %Y"), 0, 0.17 * h, min(h * 0.09, 19), accent)
            for i, week in enumerate(
                [["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]]
                + calendar.monthcalendar(now.year, now.month)
            ):
                for j, num in enumerate(week):
                    text(
                        num or "",
                        (0.05 + j * 0.13) * w,
                        (0.18 + i * 0.11) * h,
                        0.13 * w,
                        0.10 * h,
                        min(w * 0.046, h * 0.066),
                        accent if num == now.day or not i else ink,
                        num == now.day,
                        Qt.AlignCenter,
                    )
        elif k in ("Weather", "GitHub"):
            try:
                data = self.host.signals.results.get(endpoint(k, c["text"]))
            except ValueError:
                data = None
            text(
                k.upper() + "   /   " + c["text"],
                0.07 * w,
                0.065 * h,
                0.86 * w,
                0.18 * h,
                min(13, h * 0.09),
                accent,
                True,
            )
            if not data:
                centered("Unavailable", 0.25 * h, 0.6 * h, 17)
            elif k == "Weather":
                text(
                    f"{data[0]:g}°",
                    0.07 * w,
                    0.23 * h,
                    0.36 * w,
                    0.38 * h,
                    min(w * 0.12, h * 0.25),
                    ink,
                    True,
                )
                text(
                    f"Feels like {data[1]:g}°C",
                    0.45 * w,
                    0.25 * h,
                    0.5 * w,
                    0.18 * h,
                    min(14, h * 0.1),
                )
                text(
                    f"{data[2]:g} km/h",
                    0.45 * w,
                    0.43 * h,
                    0.5 * w,
                    0.16 * h,
                    min(13, h * 0.09),
                )
                line(data[3:], 0.07 * w, 0.68 * h, 0.86 * w, 0.2 * h)
            else:
                for i in range(140):
                    day = date.today() - timedelta(days=139 - i)
                    col = QColor(accent)
                    col.setAlpha(22 + data.get(day.isoformat(), 0) * 55)
                    p.fillRect(
                        QRectF(
                            0.06 * w + (i // 7) * 0.044 * w,
                            0.28 * h + (i % 7) * 0.093 * h,
                            0.037 * w,
                            0.079 * h,
                        ),
                        col,
                    )
        else:
            v = self.value
            if k == "Date":
                v = now.strftime("%a  %d %b %Y")
            if k == "Notes":
                v = c["text"] or "Edit a note"
            if k in ("Timer", "Stopwatch"):
                elapsed = time.monotonic() - self.began if self.began else 0
                v = stamp(
                    (
                        elapsed
                        if k == "Stopwatch"
                        else int(c["text"] or 25) * 60 - elapsed
                    )
                    * 1000
                )
            if k == "Countdown":
                try:
                    v = (
                        str(max(0, (date.fromisoformat(c["text"]) - date.today()).days))
                        + " days"
                    )
                except ValueError:
                    v = "YYYY-MM-DD"
            text(
                k.upper(),
                w * 0.075,
                h * 0.065,
                w * 0.85,
                h * 0.19,
                min(15, h * 0.11),
                accent,
                True,
            )
            if k in ("Notes", "CPU cores", "Processes", "Shortcuts", "Favorites"):
                rows = v.splitlines()
                for i, s in enumerate(rows[:8]):
                    text(
                        s,
                        w * 0.075,
                        h * 0.28 + i * min(h * 0.16, 22),
                        w * 0.85,
                        min(h * 0.16, 22),
                        min(15, h * 0.115),
                    )
            else:
                text(
                    v,
                    w * 0.075,
                    h * 0.22,
                    w * 0.88,
                    h * 0.45,
                    min(44, h * 0.26, w * 0.134),
                    ink,
                    True,
                )
                line(
                    list(self.history),
                    w * 0.075,
                    h * 0.68,
                    w * 0.85,
                    h * 0.24,
                    "%" in v,
                )
                if k in ("Disk space", "Battery", "Memory", "CPU") and self.history:
                    p.setBrush(Qt.NoBrush)
                    p.setPen(QPen(accent, max(2, h * 0.04), Qt.SolidLine, Qt.RoundCap))
                    val = self.host.disk if k == "Disk space" else self.history[-1]
                    if val is not None:
                        p.drawArc(
                            QRectF(w - 0.60 * h, 0.10 * h, 0.47 * h, 0.47 * h),
                            90 * 16,
                            -round(val * 57.6),
                        )
        p.setClipping(False)
        if c["border"]:
            p.setPen(QPen(accent, c["border"]))
            p.setBrush(Qt.NoBrush)
            p.drawPath(mask)
