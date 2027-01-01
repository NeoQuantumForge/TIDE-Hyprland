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
    "Pocket tape",
    "Hi-fi",
    "Boombox",
    "MiniDisc",
    "CRT",
    "Glass",
    "Record bin",
    "Radio",
    "OLED",
    "Studio deck",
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
    # Audio meters use real decoded bands and settle to zero on pause.
    levels = (
        getattr(getattr(deck, "spectrum", None), "bands", []) if deck.playing else []
    )

    def level(i):
        return min(1, max(0, levels[i % len(levels)] / 255)) if levels else 0

    def ticks(left, y, n, dx, color):
        for i in range(n):
            line(
                left + i * dx, y, left + i * dx, y + (12 if i % 5 == 0 else 5), color, 1
            )

    if face == "Pocket tape":
        box(24, 9, 352, 252, material("#ffad45", "#e25b25"), 19)
        box(37, 22, 245, 226, "#172638", 12)
        box(53, 46, 213, 140, "#08121c", 9)
        for x in (109, 208):
            circle(x, 113, 45, "#293848")
            circle(x, 113, 32, "#101824")
            hub(x, 113, 20, spin)
        line(97, 159, 224, 159, paper, 2)
        caption("S T E R E O    /   90", 57, 219, 184, 13, paper)
        for i in range(9):
            line(307, 39 + 6 * i, 353, 39 + 6 * i, dark, 2)
        for i in range(3):
            box(304, 108 + i * 46, 52, 38, paper if i != 1 else dark, 6)
        caption("▶", 323, 179, 28, 18, paper)
    if face == "Hi-fi":
        box(5, 11, 390, 250, material("#945537", "#472618"), 12)
        box(17, 26, 366, 218, material("#292c32", "#10181e"), 6)
        for j in range(2):
            cx = 112 + 176 * j
            box(cx - 80, 45, 160, 100, material("#f8e1a9", "#e8954f"), 6)
            for k in range(31):
                a = (k - 15) * 0.047
                n = 70 + (10 if k % 5 == 0 else 4)
                line(
                    cx + 70 * math.sin(a),
                    139 - 70 * math.cos(a),
                    cx + n * math.sin(a),
                    139 - n * math.cos(a),
                    dark if k < 24 else "#c73a25",
                    1.4,
                )
            a = level(j) * 1.4 - 0.7
            line(cx, 137, cx + 79 * math.sin(a), 137 - 79 * math.cos(a), "#a82d11", 2)
            circle(cx, 137, 6, dark)
            caption("VU", cx - 11, 110, 34, 12, dark)
        caption(title, 36, 191, 228, 17, paper)
        caption("H O R I Z O N    /    STEREO", 36, 221, 245, 10, silver)
        for i in (284, 345):
            circle(i, 198, 26, material(silver, "#6d7e83"))
            line(i, 198, i + 12, 180, dark, 2)
    if face == "Boombox":
        box(81, 17, 238, 42, dark, 9)
        box(95, 28, 210, 31, "#3f505a", 6)
        box(4, 48, 392, 205, material(silver, "#535c69"), 8)
        box(17, 61, 366, 39, dark, 3)
        ticks(32, 68, 57, 6, paper)
        line(33 + progress * 335, 64, 33 + progress * 335, 93, orange, 3)
        for j, x in enumerate((82, 318)):
            for r, c in [
                (67, dark),
                (59, silver),
                (54, "#15191f"),
                (44, "#303944"),
                (28, dark),
                (17 + level(j) * 8, "#79899b"),
            ]:
                circle(x, 177, r, c)
        box(156, 134, 88, 67, dark, 6)
        for x in [179, 221]:
            hub(x, 166, 13, spin)
        for i in range(5):
            box(157 + 18 * i, 212, 14, 15, orange if i == 0 else dark, 2)
    if face == "MiniDisc":
        box(35, 9, 330, 254, material("#218ba5", "#172d63", "#051531"), 19)
        for r, c in [
            (112, "#142333"),
            (102, material("#d6c3ff", "#7fe9e0", "#aa84e8")),
            (48, "#263753"),
            (21, silver),
        ]:
            circle(161, 135, r, c)
        hub(161, 135, 16, spin)
        for i in range(6):
            a = math.radians(spin + 3 * i)
            line(
                161 + 50 * math.cos(a),
                135 + 50 * math.sin(a),
                161 + 97 * math.cos(a),
                135 + 97 * math.sin(a),
                paper,
            )
        box(260, 27, 89, 216, dark, 9)
        caption("MD", 273, 72, 68, 31, silver)
        for i in range(18):
            box(277, 221 - i * 7, 53, 4, accent if i < progress * 18 else "#364557")
    if face in ("CRT", "OLED"):
        crt = face == "CRT"
        color = "#a7ff83" if crt else "#f5f8ff"
        box(6, 7, 388, 258, "#253329" if crt else "#000000", 18)
        box(17, 18, 366, 236, "#10241a" if crt else "#000000", 15)
        caption(
            "T I D E   /   " + ("PHOSPHOR" if crt else "LOSSLESS DISPLAY"),
            35,
            50,
            330,
            11,
            color,
        )
        caption(title, 35, 91, 336, 22, color)
        caption(artist, 35, 115, 326, 13, color, False)
        for i in range(48):
            d = 2 + level(i) * 66
            box(35 + i * 7, 205 - d, 4, d, color, 2)
        box(35, 226, 330, 2, "#304340")
        box(35, 226, 330 * progress, 2, color)
        if crt:
            for i in range(55):
                line(23, 26 + 4 * i, 377, 26 + 4 * i, "#48112814")
            line(
                26,
                25 + int(elapsed * 38) % 219,
                373,
                25 + int(elapsed * 38) % 219,
                "#5577fda0",
                2,
            )
    if face in ("Glass", "Record bin"):
        glass = face == "Glass"
        box(
            4,
            12,
            392,
            248,
            material("#b53b6471", "#d5243446") if glass else "#492e29",
            20,
        )
        if not glass:
            for i, col in enumerate([orange, paper, "#3e5362"]):
                box(19 + 8 * i, 33 + 7 * i, 184, 177, col, 4)
            circle(183, 146, 83, dark)
            for i in range(10):
                circle(183, 146, 80 - i * 4, "#282e31" if i % 2 else dark)
            hub(183, 146, 26, spin)
        picture(
            deck.artwork(),
            23 if glass else 44,
            44 if glass else 56,
            182 if glass else 164,
            182 if glass else 164,
            14 if glass else 3,
        )
        left = 224 if glass else 277
        caption("A L B U M", left, 75, 370 - left, 11, paper)
        caption(title, left, 117, 376 - left, 17, ink)
        caption(artist, left, 139, 370 - left, 12, silver)
        box(left, 201, 373 - left, 4, dark, 2)
        box(left, 201, (373 - left) * progress, 4, accent, 2)
    if face == "Radio":
        box(8, 22, 384, 228, material("#743d24", "#b67d48", "#633b24"), 25)
        box(24, 40, 352, 113, "#311f1b", 16)
        for i in range(35):
            line(38 + i * 9.5, 52, 38 + i * 9.5, 140, "#b88751", 4)
        box(89, 169, 222, 58, "#f0cb82", 6)
        ticks(101, 177, 40, 5, dark)
        caption("88    93    98   103   108", 105, 215, 200, 13, dark)
        line(102 + 195 * progress, 173, 102 + 195 * progress, 221, "#bd391d", 3)
        for x in (52, 348):
            circle(x, 198, 27, paper)
            circle(x, 198, 19, dark)
    if face == "Studio deck":
        box(7, 15, 386, 242, "#1e2730", 13)
        for j, c in enumerate((accent, orange)):
            x = 99 + 202 * j
            for r, col in (
                (78, silver),
                (72, dark),
                (58, "#293842"),
                (39, dark),
                (28, c),
            ):
                circle(x, 122, r, col)
            hub(x, 122, 18, spin * (1 if j else -1))
            for k in range(19):
                box(
                    x - 72 + k * 8, 218, 6, 10, c if k < level(j) * 19 else "#425158", 1
                )
        for i in range(14):
            box(193, 177 - 9 * i, 14, 5, accent if i < 14 * progress else "#405158", 1)
    if face == "Sleeve":
        box(6, 8, 388, 256, dark, 16)
        picture(deck.artwork(), 21, 23, 226, 226, 9)
        caption("NOW PLAYING" if deck.playing else "ON DECK", 263, 61, 123, 11, accent)
        caption(title, 263, 101, 118, 17, ink)
        caption(artist, 263, 124, 118, 12, silver)
        box(263, 199, 109, 4, "#3e505c", 2)
        box(263, 199, 109 * progress, 4, accent, 2)
    q.restore()
