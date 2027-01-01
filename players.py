"""Small vector transports, drawn directly into a TIDE widget."""

import math
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPen, QLinearGradient, QFont, QFontMetrics

FACES = (
    "Vinyl",
    "Cassette",
    "Open reel",
    "Compact disc",
    "Turntable",
    "Tape counter",
    "Sleeve",
)
ANIMATED = set(FACES) - {"Sleeve"} | {"Record player"}


def mechanism(q, face, w, h, deck, accent, ink, picture, elapsed):
    q.save()
    scale = min(w / 400, h / 272)
    q.translate((w - scale * 400) / 2, (h - scale * 272) / 2)
    q.scale(scale, scale)
    title, artist, _ = deck.info()
    progress = min(1, max(0, deck.position / max(1, deck.length))) if deck.length else 0
    dark = "#10191e"
    paper = "#f3e6cc"
    orange = "#ed6a43"
    silver = "#b7c7cb"
    spin = (elapsed * 114) % 360

    def box(x, y, a, b, t, r=0):
        q.setPen(Qt.NoPen)
        q.setBrush(t if isinstance(t, QLinearGradient) else QColor(t))
        q.drawRoundedRect(QRectF(x, y, a, b), r, r)

    def circle(x, y, r, c):
        q.setPen(Qt.NoPen)
        q.setBrush(c if isinstance(c, QLinearGradient) else QColor(c))
        q.drawEllipse(QPointF(x, y), r, r)

    def line(x, y, u, v, c, size=1):
        q.setPen(QPen(QColor(c), size, Qt.SolidLine, Qt.RoundCap))
        q.drawLine(QPointF(x, y), QPointF(u, v))

    def caption(s, x, y, width, size, col, bold=True):
        f = QFont("DejaVu Sans")
        f.setBold(bold)
        f.setPixelSize(size)
        q.setFont(f)
        q.setPen(QColor(col))
        q.drawText(
            QPointF(x, y), QFontMetrics(f).elidedText(s, Qt.ElideRight, int(width))
        )

    def material(*colors):
        g = QLinearGradient(50, 0, 330, 269)
        for i, c in enumerate(colors):
            g.setColorAt(i / (len(colors) - 1), QColor(c))
        return g

    def hub(x, y, r, angle):
        circle(x, y, r, silver)
        circle(x, y, r * 0.82, dark)
        q.save()
        q.translate(x, y)
        q.rotate(angle)
        for _ in range(6):
            line(0, r * 0.62, 0, r * 0.93, paper, r * 0.2)
            q.rotate(60)
        q.restore()

    if face == "Cassette":
        box(9, 14, 382, 244, material("#688581", "#273a3e", "#142327"), 18)
        box(14, 19, 372, 234, "#242f32", 14)
        box(28, 33, 344, 164, paper, 10)
        box(40, 44, 30, 29, dark, 4)
        caption("A", 48, 65, 24, 19, paper)
        caption(title or "Side A", 83, 62, 267, 17, dark)
        line(84, 70, 355, 70, dark, 1)
        for j, c in enumerate([orange, "#f9ae59", "#29827e", dark]):
            box(28, 85 + j * 21, 344, 21, c)
        box(74, 90, 252, 74, dark, 36)
        box(139, 102, 122, 50, "#62777b", 4)
        for j, (x, f) in enumerate(((112, 1 - progress), (288, progress))):
            circle(x, 127, 33, "#10161b")
            q.save()
            q.setClipRect(QRectF(139, 102, 122, 50), Qt.IntersectClip)
            circle(x, 127, 31 + 39 * math.sqrt(f), "#241e1a")
            q.restore()
            hub(x, 127, 21, spin)
        for i in range(11):
            line(166 + 6.8 * i, 112, 166 + 6.8 * i, 116 + 4 * (i % 5 == 0), paper)
        caption("T I D E    /    S T E R E O", 44, 188, 203, 10, dark)
        caption("C  90", 308, 188, 55, 13, dark)
        box(80, 209, 240, 44, dark, 10)
        for x in (109, 145, 255, 291):
            circle(x, 232, 8, "#495255")
            circle(x, 232, 5, "#05090b")
        for x in (22, 378):
            for y in (27, 245):
                circle(x, y, 4, silver)
                line(x - 2, y, x + 2, y, dark)
    if face == "Open reel":
        box(6, 6, 388, 260, material("#51606b", "#1e2a30", "#16242c"), 18)
        for x, u in [(102, 164), (298, 236)]:
            line(x, 153, u, 210, "#0b1015", 4)
            circle(u, 210, 10, silver)
            circle(u, 210, 6, dark)
        line(164, 213, 236, 213, dark, 6)
        for x, tape in [(102, 1 - progress), (298, progress)]:
            circle(x, 105, 89, dark)
            circle(x, 105, 85, "#acb4b8")
            circle(x, 105, 81, "#313e47")
            circle(x, 105, 31 + 48 * math.sqrt(tape), "#241b18")
            q.save()
            q.translate(x, 105)
            q.rotate(spin * 0.5)
            for i in range(3):
                box(-12, -82, 24, 82, silver, 8)
                q.rotate(120)
            circle(0, 0, 32, silver)
            circle(0, 0, 20, dark)
            line(0, 0, 0, 12, accent, 5)
            q.restore()
        box(176, 190, 48, 34, "#050c0f", 6)
        caption("TIDE", 184, 211, 40, 12, accent)
        caption(title, 29, 247, 282, 15, ink)
        circle(333, 241, 4, accent if deck.playing else silver)
        caption("IPS", 345, 246, 40, 11, silver)
    if face in ("Compact disc", "Turntable"):
        is_cd = face == "Compact disc"
        box(
            9,
            8,
            382,
            256,
            material("#556579", "#203240", "#111923")
            if is_cd
            else material("#8d5d41", "#523524", "#35231e"),
            16,
        )
        cx = 143
        circle(cx, 136, 120, dark)
        q.save()
        q.translate(cx, 136)
        q.rotate(spin * 0.55)
        circle(
            0, 0, 114, material("#cefaec", "#e4cef6", "#abc9ed") if is_cd else "#0d1317"
        )
        if is_cd:
            for i in range(240):
                line(0, 55, 0, 112, QColor.fromHsv((i * 3) % 360, 74, 238), 3)
                q.rotate(1.5)
        else:
            q.setBrush(Qt.NoBrush)
            q.setPen(QPen(QColor("#303840"), 1))
            for i in range(54, 113, 3):
                q.drawEllipse(QPointF(), i, i)
        circle(0, 0, 52, orange)
        picture(deck.artwork(), -51, -51, 102, 102, 51)
        circle(0, 0, 16 if is_cd else 6, dark)
        circle(0, 0, 5, silver)
        line(0, 61, 0, 109, "#88ffffff", 3)
        q.restore()
        if is_cd:
            box(275, 31, 100, 64, dark, 9)
            caption("DISC  01", 287, 54, 84, 12, accent)
            caption(
                "%02d:%02d" % (deck.position // 60000, deck.position // 1000 % 60),
                287,
                81,
                84,
                22,
                ink,
            )
            picture(deck.artwork(), 276, 113, 96, 96, 7)
        else:
            circle(338, 58, 27, dark)
            circle(338, 58, 18, silver)
            q.save()
            q.translate(338, 58)
            q.rotate(26 + progress * 15 if deck.playing or deck.position else 0)
            line(0, 0, 0, 133, silver, 7)
            line(0, 133, -13, 150, silver, 7)
            box(-23, 144, 20, 26, dark, 3)
            box(-22, 160, 18, 9, orange)
            q.restore()
        box(274, 232, 99, 5, dark, 2)
        box(274, 232, 99 * progress, 5, accent, 2)
    if face == "Tape counter":
        box(8, 19, 384, 234, material("#2b343d", "#0c141c"), 18)
        caption("T I D E    /    DIGITAL", 28, 50, 240, 12, silver)
        caption("PLAY" if deck.playing else "HOLD", 314, 50, 62, 14, accent)
        elapsed_s = max(0, int(deck.position / 1000))
        for i, ch in enumerate("%02d%02d" % (elapsed_s // 60 % 100, elapsed_s % 60)):
            x = 35 + 79 * i + int(i > 1) * 20
            box(x, 68, 73, 96, "#38434b", 7)
            caption(ch, x + 11, 141, 66, 69, paper)
            line(x, 116, x + 73, 116, dark, 2)
        for y in [105, 128]:
            circle(200, y, 4, accent)
        for i in range(35):
            box(29 + i * 10, 183, 7, 10, accent if i < progress * 35 else "#42555c", 1)
        caption(title, 29, 227, 273, 17, ink)
        hub(346, 220, 18, spin)
    if face == "Sleeve":
        box(6, 8, 388, 256, dark, 16)
        picture(deck.artwork(), 21, 23, 226, 226, 9)
        caption("NOW PLAYING" if deck.playing else "ON DECK", 263, 61, 123, 11, accent)
        caption(title, 263, 101, 118, 17, ink)
        caption(artist, 263, 124, 118, 12, silver)
        box(263, 199, 109, 4, "#3e505c", 2)
        box(263, 199, 109 * progress, 4, accent, 2)
    q.restore()
