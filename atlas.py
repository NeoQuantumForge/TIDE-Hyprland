"""TIDE Atlas. Original vector wallpapers, rasterized on demand using Qt."""

from math import pi, sin, cos, exp
from random import Random

# Each print uses its own seed for geometry, lighting and small details.
COLLECTIONS = {
    "Alpine": "Blue Hour|Alpenglow|First Snow|White Valley|Red Summit|Cloud Sea",
    "Cosmos": "Saturn Rise|Eclipse|Ice Giant|Helios|Twin Suns|Far Orbit",
    "City": "High Line|Glass District|After Hours|Signal Hill|Neon Rain|Night Ferry",
    "Dunes": "Saffron|Moon Sand|Mirage|Clay Sea|Dune Walker|Ivory Wind",
    "Synthwave": "Cassette|Laser Lake|Sunset Drive|Outrun|Arcade|Violet Grid",
    "Botanical": "Eucalyptus|Indigo Fern|Wild Mint|Autumn Press|Midnight Garden|Olive Branch",
    "Ocean": "Lightkeeper|High Tide|Flying Foam|Solitude|Breakwater|Last Sail",
    "Minimal": "Axis|Paper Cut|Zenith|Gates|Balance|Bauhaus",
    "Flow": "Silk Road|Harmonics|Ribbon Lake|Sonar|Hypnosis|Silica",
    "Forest": "Cold Creek|Night Pines|Fog Bank|Fireflies|Black Spruce|First Light",
    "Architecture": "Roman Sun|Portico|Atrium|The Steps|Courtyard|Blue Door",
    "Circuit": "Datapath|Crossbar|Photon|Zero Day|Strata|Backplane",
    "Aurora": "Solar Storm|North Star|Lime Sky|Polar Night|Magnetic|Winter Lights",
    "Topography": "Mesa|Marble|Obsidian|Lava Bed|Undertow|Copper Veins",
    "Glass": "Opal|Daydream|Bubblegum|Abyss|Mercury|Fresh Air",
    "Monochrome": "Silver Lake|Ink Peak|Lunar Dust|Driftwood|Ghost Town|Obscura",
}
INDEX = {
    name: (group, i)
    for group, names in COLLECTIONS.items()
    for i, name in enumerate(names.split("|"))
}
EXTRA = {
    "Ronin": "Anime",
    "Midnight Wash": "Anime",
    "Sardinia": "Photography",
    "Koi": "Illustration",
}
BASE = {"Coast": "Anime", "Orbit": "Illustration", "Rain": "Anime", "Shrine": "Anime"}

# shadow, middle, sky, highlight, accent
PALETTES = [
    "08192d 28547a 8eb7d1 f3f6ff f1b785",
    "211738 905577 fc9c82 fff1cd f76c56",
    "0a2027 316268 93cfc5 f0f8eb ffdba0",
    "222232 67577f cfb2d9 fff2ef fdacc6",
    "210e1e 932944 eb5748 f5d6a6 ffb455",
    "222d4b 667aa1 c4bbc6 fdf5dd dae2ff",
    "080d19 203c67 417db8 c5fbff 77baff",
    "0e091b 481b5c 9a4966 fff9c4 f9784b",
    "10232b 076381 39b7ad f2f8c6 f7b86e",
    "1f1422 843529 d27837 fff9be ffc244",
    "130d2b 4d3686 dc85d6 fce5ea ffaf80",
    "040609 202937 909fae f7eddf d5eafb",
    "071427 145a69 369a9f d4edd4 ffc098",
    "281523 824750 f68b70 fff3c9 ffa037",
    "0a0b24 432580 747adf b6fbff e3569b",
    "102447 336494 6ba0c7 fcf4d1 f68952",
    "080b1f 2c2156 843476 ffe3b6 ff3978",
    "121e23 384851 6e888b fff2dd f18e67",
    "271621 9d4a28 f29a48 fffee2 ffca6e",
    "111b31 504569 c08b98 faeddf f3cdac",
    "043e48 1c8281 f0af7b fff6df fc6052",
    "421620 99443b e08866 fbe5be d7a878",
    "1d1420 663838 bf703f efe2ba f6b052",
    "2b2528 968677 d4bda2 fff2d8 b77e5c",
    "0b071b 301663 ad398f ffe5ad fa606d",
    "020917 0c335e 0ec7db ffdefa f673eb",
    "120827 56246b c1456d fffba2 ff903c",
    "140a2d 482274 fd447a ffec74 82f1ff",
    "071326 293684 5090ed c4f5f4 f94082",
    "0d0921 482c81 9363ec f4deff dd6adb",
    "0e2524 347069 9cbcb3 e9e0c7 f4c27e",
    "101c37 264670 597ea6 f3ead7 f4c583",
    "092819 3e8550 a0d482 f5f7d5 fbd676",
    "381b25 9f4143 e69855 f8e1ba e56034",
    "080b14 17363b 418980 dbe9da ff99aa",
    "232820 616437 b8b774 faf1df ca6238",
]


def paint(name, width=3840):
    from PySide6.QtGui import (
        QImage,
        QColor,
        QPainter,
        QLinearGradient,
        QRadialGradient,
        QPainterPath,
        QPen,
        QBrush,
        QPolygonF,
    )
    from PySide6.QtCore import Qt, QPointF, QRectF

    group, i = INDEX[name]
    g = list(COLLECTIONS).index(group)
    r = Random(name)
    u = r.uniform
    img = QImage(width, round(width * 9 / 16), QImage.Format_RGB32)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(width / 1600, width / 1600)

    def col(c, a=1):
        val = QColor(c)
        val.setAlphaF(max(0, min(1, a * val.alphaF())))
        return val

    def mix(a, b, t):
        a, b = col(a), col(b)
        return QColor.fromRgbF(
            *[
                max(0, min(1, x * (1 - t) + y * t))
                for x, y in zip(a.getRgbF()[:3], b.getRgbF()[:3])
            ]
        )

    def grad(a, b, y0=0, y1=900, x0=0, x1=0):
        f = QLinearGradient(x0, y0, x1, y1)
        f.setColorAt(0, col(a))
        f.setColorAt(1, col(b))
        return f

    def radial(x, y, radius, a, b):
        f = QRadialGradient(x, y, radius)
        f.setColorAt(0, col(a))
        f.setColorAt(1, col(b))
        return f

    def brush(c):
        return QBrush(c if not isinstance(c, str) else col(c))

    def rect(x, y, w, h, c):
        p.fillRect(QRectF(x, y, w, h), brush(c))

    def ellipse(x, y, w, h, c):
        p.setPen(Qt.NoPen)
        p.setBrush(brush(c))
        p.drawEllipse(QPointF(x, y), w, h)

    def dot(x, y, s, c):
        ellipse(x, y, s, s, c)

    def poly(points, c):
        p.setPen(Qt.NoPen)
        p.setBrush(brush(c))
        p.drawPolygon(QPolygonF([QPointF(*pt) for pt in points]))

    def stroke(points, c, s=1):
        p.setPen(QPen(col(c), s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPolyline(QPolygonF([QPointF(*pt) for pt in points]))

    def stars(n=360):
        for _ in range(n):
            x, y = u(0, 1600), u(0, 770)
            s = u(0.35, 1.45)
            dot(x, y, s, col(light, u(0.18, 0.92)))
            if r.random() < 0.035:
                dot(x, y, 11, radial(x, y, 11, col(light, 0.4), col(light, 0)))
                stroke([(x, y - 4), (x, y + 4)], light, 0.7)

    def birds(x, y):
        for j in range(7):
            a, b = x + u(-84, 84), y + u(-42, 42)
            s = u(3, 11)
            stroke(
                [
                    (a - s, b - s * 0.32),
                    (a - s * 0.4, b - s * 0.28),
                    (a, b),
                    (a + s * 0.32, b - s * 0.4),
                    (a + s, b - s * 0.6),
                ],
                dark,
                s * 0.15,
            )

    def pine(x, y, h, c):
        rect(x - h * 0.012, y - h, h * 0.024, h, c)
        for j in range(9):
            a = y - h + j * 0.09 * h
            w = h * (0.034 + j * 0.015)
            poly(
                [
                    (x - w, a + h * 0.19),
                    (x, a),
                    (x + w, a + h * 0.19),
                    (x, a + h * 0.15),
                ],
                c,
            )

    def ridge(base, amp, rough=1):
        pts = [(-40, base + u(-amp, amp)), (1640, base + u(-amp, amp))]
        for k in range(9):
            new = [pts[0]]
            for (x, y), (xx, yy) in zip(pts, pts[1:]):
                new.extend([((x + xx) / 2, (y + yy) / 2 + u(-amp, amp)), (xx, yy)])
            pts = new
            amp *= 0.59 * rough
        return pts

    def glow(x, y, sz, c):
        dot(x, y, sz, radial(x, y, sz, c, col(c, 0)))

    def sun(x, y, sz):
        glow(x, y, sz * 3, col(light, 0.28))
        dot(x, y, sz, grad(light, accent, y - sz, y + sz))

    def mountains(base, amp, n, trees=False):
        for j in range(n):
            c = mix(sky, dark, (j + 1) / n)
            pts = ridge(base + j * (880 - base) / n, amp, 0.84 if trees else 1)
            poly(
                pts + [(1640, 1100), (-40, 1100)],
                grad(c, mix(c, sky, 0.26 if j < n - 1 else 0), base + j * 60, 900),
            )
            if trees:
                for x, y in pts[::3]:
                    pine(x, y + 4, u(0.35, 1) * (8 + 6 * j * j), c)

    def reflections(x, y):
        for _ in range(460):
            dy = u(0, 900 - y)
            a = r.gauss(x, 25 + dy * 0.24)
            rect(a, y + dy, u(2, 30), u(0.6, 2.1), col(light, u(0.04, 0.53)))

    codes = (
        PALETTES[(g % 6) * 6 + (i + g // 6 * 2) % 6]
        if g != 15
        else "060709 303337 868b8e f5f4ef d9d5ce"
    )
    dark, mid, sky, light, accent = ["#" + a for a in codes.split()]
    x = [1130, 480, 1000, 790, 360, 1220][i]
    y = [310, 440, 280, 340, 360, 420][i]
    rect(0, 0, 1600, 900, grad(mid, light, 0, 720))
    try:
        if g == 15:
            g = [6, 0, 1, 5, 2, 8][i]
        if g == 0:
            sun(x, y, 70 + 16 * i)
            mountains(520, 128, 5)
            birds(1550 - x, 275)
            if i % 2:
                mountains(905, 100, 2, True)
            else:
                pts = ridge(800, 115, 0.76)
                for a, b in pts[::8]:
                    pine(a, b + 130, u(88, 296), dark)
        elif g == 1:
            rect(0, 0, 1600, 900, dark)
            glow(x, y, 860, col(mid, 0.8))
            stars(940)
            rad = [210, 260, 306, 172, 206, 327][i]
            if i in (4, 5, 0):
                sun(1550 - x, 295, 53)
            glow(x, y, rad * 1.6, col(accent, 0.46))
            p.save()
            p.translate(x, y)
            p.rotate(-18 - i * 3)

            def rings(front):
                for j in range(90):
                    rr = u(rad * 1.12, rad * 1.94)
                    if 1.56 * rad < rr < 1.64 * rad:
                        continue
                    stroke(
                        [
                            (
                                rr * cos(t * pi / 140),
                                rr * (0.21 if front else -0.21) * sin(t * pi / 140),
                            )
                            for t in range(141)
                        ],
                        col(light, u(0.06, 0.46)),
                        u(0.3, 1.8),
                    )

            if i % 2 == 0:
                rings(False)
            dot(0, 0, rad + 2, light)
            dot(
                0,
                0,
                rad,
                radial(
                    -rad * 0.53,
                    -rad * 0.7,
                    rad * 1.64,
                    light if i != 1 else dark,
                    mid if i == 3 else dark,
                ),
            )
            if i != 1:
                clip = QPainterPath()
                clip.addEllipse(QPointF(0, 0), rad, rad)
                p.save()
                p.setClipPath(clip)
                for _ in range(80):
                    b = u(-rad, rad)
                    stroke(
                        [
                            (a, b + 0.00026 * a * a + 5 * sin(a / 64 + b / 12))
                            for a in range(-380, 381, 7)
                        ],
                        col(accent, u(0.018, 0.15)),
                        u(1, 10),
                    )
                p.restore()
            if i % 2 == 0:
                rings(True)
            p.restore()
            if i != 5:
                mountains(825, 77, 3)
        elif g == 2:
            rect(0, 0, 1600, 900, grad(dark, sky, 0, 670))
            stars(130)
            sun(x, y, 102)
            for j in range(4):
                a = -60
                while a < 1600:
                    w = u(30, 102) + j * 9
                    top = 615 - u(72, 353) * (1.32 - j * 0.19)
                    c = mix(mid, dark, 0.22 + j * 0.26)
                    if r.random() < 0.31:
                        rect(a + w * 0.24, top - 19, w * 0.52, 19, c)
                        rect(a + w * 0.55, top - 76, 2, 76, c)
                        dot(a + w * 0.55, top - 76, 2, accent)
                    rect(a, top, w, 710 - top, c)
                    rect(a, top, w * 0.19, 710 - top, col(sky, 0.11))
                    for yy in range(int(top) + 9, 690, 15):
                        for xx in range(int(a) + 7, int(a + w) - 6, 12):
                            if r.random() < 0.25:
                                rect(
                                    xx,
                                    yy,
                                    6,
                                    4,
                                    col(r.choice([accent, light, sky]), u(0.23, 0.96)),
                                )
                    a += w + u(1, 15)
            rect(0, 680, 1600, 230, grad(mid, dark, 680, 885))
            for _ in range(1200):
                a, b = u(0, 1600), u(680, 900)
                rect(
                    a,
                    b,
                    u(4, 60),
                    u(0.7, 3),
                    col(r.choice([dark, sky, accent]), u(0.03, 0.38)),
                )
            reflections(x, 680)
            if i % 2 == 0:
                for a in [184, 1410]:
                    rect(a, 80, 14, 830, dark)
                    rect(a - 53, 150, 120, 8, dark)
                for j in range(4):
                    stroke(
                        [
                            (
                                a,
                                119
                                + j * 26
                                + (0.0003 + j * 0.000075) * (a - 184) * (1410 - a),
                            )
                            for a in range(-10, 1611, 10)
                        ],
                        dark,
                        2,
                    )
            else:
                rect(0, 750, 1600, 12, dark)
                for a in range(0, 1600, 148):
                    rect(a, 750, 6, 155, dark)
        elif g == 3:
            sun(x, y, 113 + i * 12)
            birds(1590 - x, 322)
            for j in range(7):
                base = 526 + j * 65
                peak = u(120, 1500)
                c = mix(sky, dark, j / 6)
                pts = [
                    (
                        a,
                        base
                        - 140 * exp(-(((a - peak) / (254 if a < peak else 560)) ** 2))
                        + 30 * sin(a / 191 + j),
                    )
                    for a in range(-20, 1622, 6)
                ]
                poly(
                    pts + [(1620, 1000), (-20, 1000)],
                    grad(c, mix(c, dark, 0.65), base - 105, base + 67),
                )
                poly(
                    [pt for pt in pts if pt[0] >= peak]
                    + [(1650, 1000), (peak + 236, base + 180)],
                    col(dark, 0.19),
                )
                stroke(pts, col(light, 0.36), 1.4)
        elif g == 4:
            rect(0, 0, 1600, 900, grad(dark, mid, 0, 600))
            stars()
            x = 800 if i % 2 else x
            glow(x, 394, 550, col(sky, 0.6))
            sun(x, 394, 219)
            for j in range(11):
                rect(x - 224, 359 + 24 * j, 448, 2 + j * 1.5, mid)
            for j in range(3):
                pts = ridge(551 + j * 30, 56)
                poly(pts + [(1700, 900), (-100, 900)], mix(mid, dark, (j + 1) / 3))
                stroke(pts, col(sky, 0.7), 1.4)
            rect(0, 615, 1600, 285, grad(mid, dark, 615, 768))
            for j in range(-30, 31):
                stroke([(x, 615), (x + j * 136, 910)], col(sky, 0.75), 1.1)
            for j in range(19):
                rect(0, 615 + (0.054 * j) ** 3 * 275, 1600, 1.4, sky)
            glow(x, 615, 135, col(accent, 0.59))
        elif g == 5:
            bg = light if i % 2 else dark
            rect(0, 0, 1600, 900, bg)
            dot(x, y + 55, 282, col(accent, 0.83))
            for j in range(8):
                p.save()
                p.translate(u(-60, 1650), 1090)
                p.rotate(u(-43, 43))
                h = u(565, 1170)
                c = mix(mid, sky, u(0, 1))
                stroke([(0, 0), (0, -h)], c, 4)
                for k in range(14):
                    side = (-1) ** k
                    yy = -h * (0.23 + k * 0.053)
                    length = (1.26 - k * 0.058) * u(188, 284)
                    path = QPainterPath(QPointF(0, yy))
                    path.cubicTo(
                        side * length * 0.31,
                        yy - 99,
                        side * length * 0.68,
                        yy - 24,
                        side * length,
                        yy - length * 0.45,
                    )
                    path.cubicTo(
                        side * length * 0.74,
                        yy + 35,
                        side * length * 0.3,
                        yy + 30,
                        0,
                        yy,
                    )
                    p.fillPath(path, brush(mix(c, dark, k * 0.028)))
                    stroke(
                        [(0, yy), (side * length * 0.69, yy - length * 0.18)],
                        col(light, 0.39),
                        1,
                    )
                p.restore()
        elif g == 6:
            sun(x, y, 105)
            birds(1600 - x, 240)
            mountains(554, 90, 3)
            rect(0, 561, 1600, 340, grad(sky, dark, 561, 900))
            for _ in range(900):
                a, b = u(-40, 1600), u(561, 900)
                rect(
                    a,
                    b,
                    u(4, 110),
                    u(0.5, 2.5),
                    col(r.choice([dark, light]), u(0.03, 0.16)),
                )
            reflections(x, 561)
            if i % 2:
                a = 1600 - x
                poly([(a - 90, 655), (a + 94, 655), (a + 55, 677), (a - 56, 677)], dark)
                stroke([(a, 653), (a, 404)], dark, 3)
                poly([(a - 4, 416), (a - 81, 637), (a - 4, 646)], light)
                poly([(a + 6, 454), (a + 71, 642), (a + 6, 640)], accent)
            else:
                p.save()
                if x < 800:
                    p.translate(1600, 0)
                    p.scale(-1, 1)
                poly([(0, 584), (346, 558), (518, 615), (704, 761), (0, 909)], dark)
                poly([(295, 565), (320, 376), (354, 376), (382, 565)], light)
                poly([(344, 376), (354, 376), (382, 565), (342, 565)], mid)
                rect(304, 370, 66, 9, dark)
                rect(316, 335, 41, 36, dark)
                rect(321, 341, 30, 24, accent)
                poly([(306, 334), (337, 304), (368, 334)], dark)
                glow(338, 350, 52, accent)
                p.restore()
        elif g == 7:
            rect(0, 0, 1600, 900, light if i % 2 else dark)
            p.translate(800, 450)
            p.rotate([45, -20, 0, 0, -32, 90][i])
            if i in (0, 1):
                for j in range(10):
                    a = -410 + j * 86
                    rect(a, -650, 64, 1300, grad(col(mid, 0), sky, -540, 450))
                    dot(a + 32, 220 * sin(j * 0.74), 32, accent if j == 6 else mid)
            elif i == 2:
                dot(0, 0, 300, grad(sky, dark, -306, 300))
                dot(0, -52, 168, dark)
                dot(0, -89, 92, light)
                for j in range(42):
                    rect(-421, 18 + j * 7, 842, 3, dark)
            elif i == 3:
                for j in range(16):
                    rad = 400 - j * 23
                    c = [dark, accent, sky, mid][j % 4]
                    dot(0, 44, rad, c)
                    rect(-rad, 44, 2 * rad, 450, c)
            elif i == 4:
                for j in range(7):
                    ellipse(
                        88 * sin(j * 2),
                        325 - j * 107,
                        211 - 18 * j,
                        52,
                        grad(light, sky, 276 - j * 107, 375 - j * 107),
                    )
            else:
                for a in range(-2, 2):
                    for b in range(-4, 4):
                        p.save()
                        p.translate(a * 210 + 105, b * 210 + 105)
                        p.rotate(r.randrange(4) * 90)
                        rect(-105, -105, 210, 210, r.choice([mid, sky, light]))
                        if r.random() < 0.55:
                            dot(0, 0, 91, r.choice([dark, accent]))
                        else:
                            poly([(-105, -105), (105, -105), (105, 105)], dark)
                        p.restore()
        elif g == 8:
            rect(0, 0, 1600, 900, dark)
            glow(x, y, 770, col(mid, 0.64))
            for j in range(156):
                z = j / 155
                freq = 0.002 + i * 0.0005
                pts = [
                    (
                        a,
                        450
                        + sin(a * freq + z * 4) * 147
                        + sin(a * 0.003 + z * 8 + i) * 82
                        + cos(z * 8 + a * 0.002) * 128
                        + z * 127
                        - 70,
                    )
                    for a in range(-5, 1611, 4)
                ]
                stroke(pts, col(mix(accent, sky, z), 0.27 + 0.51 * z), 0.92)
        elif g == 9:
            rect(0, 0, 1600, 900, grad(mid, light, 120, 710))
            sun(x, y - 80, 71)
            mountains(468, 97, 6, True)
            for _ in range(70):
                a, b = u(0, 1600), u(470, 905)
                glow(a, b, u(2, 11), col(accent, 0.7))
                dot(a, b, u(0.6, 1.9), light)
        elif g == 10:
            rect(0, 0, 1600, 900, grad(sky, light))
            sun(x, y - 62, 89)
            rect(0, 625, 1600, 275, grad(mid, dark, 625, 885))
            for j in range(3):
                w = 176 + j * 62
                a = 800 + sin(i) * 125 + sin(i + j) * 25
                c = mix(sky, dark, (j + 1) / 4)
                base = 446 - j * 35
                path = QPainterPath()
                path.setFillRule(Qt.OddEvenFill)
                path.addRect(QRectF(-10, 172 - j * 92, 1620, 511 + j * 123))
                arch = QPainterPath()
                arch.moveTo(a - w, 910)
                arch.lineTo(a - w, base)
                arch.arcTo(QRectF(a - w, base - w, 2 * w, 2 * w), 180, -180)
                arch.lineTo(a + w, 910)
                arch.closeSubpath()
                p.fillPath(
                    path.subtracted(arch),
                    brush(grad(c, mix(c, dark, 0.77), 0, 860, 0, 900)),
                )
            for j in range(10):
                w = 144 + j * 27
                b = 680 + j * 24
                rect(800 + sin(i) * 125 - w, b, 2 * w, 24, mid)
                rect(800 + sin(i) * 125 - w, b, 2 * w, 6, sky)
        elif g == 11:
            rect(0, 0, 1600, 900, dark)
            glow(x, y, 598, col(mid, 0.48))
            p.translate(800, 450)
            p.rotate([0, 45, 90, 20, 60, 0][i])
            for n in range(4):
                p.rotate(90)
                for j in range(-16, 17):
                    xx = j * 9
                    a = 230 + abs(j) * 6
                    off = j * (4 + i * 3)
                    pts = [
                        (xx, 167),
                        (xx, a),
                        (xx + off, a + abs(off)),
                        (xx + off, u(521, 1050)),
                    ]
                    c = r.choice([mid, mid, sky, accent])
                    stroke(pts, col(c, 0.78), 1.35)
                    dot(xx, 167, 2.6, c)
                    b, d = r.choice(pts[1:])
                    dot(b, d, 3.5, c)
                    glow(b, d, 13, col(c, 0.57))
            for j in range(16):
                for k in range(16):
                    a, b = (j - 8) * 15, (k - 8) * 15
                    rect(a, b, 12, 12, col(r.choice([sky, accent, mid]), u(0.08, 0.88)))
        elif g == 12:
            rect(0, 0, 1600, 900, grad(dark, mid))
            stars(690)
            for j in range(3):
                for a in range(-130, 1610, 4):
                    h = (
                        202
                        + 98 * j
                        + sin(a * 0.004 + i + j) * 106
                        + sin(a * 0.012 + i * 0.55) * 33
                    )
                    c = mix(sky, accent, 0.5 + sin(a * 0.005 + j) * 0.5)
                    height = u(255, 330)
                    poly(
                        [
                            (a, h),
                            (a + 5, h),
                            (a + 115, h - height),
                            (a + 110, h - height),
                        ],
                        grad(col(c, 0.48), col(c, 0), h, h - height),
                    )
            mountains(727, 110, 4)
        elif g == 13:
            rect(0, 0, 1600, 900, dark)
            for j in range(140):
                b = j * 11 - 315
                pts = [
                    (
                        a,
                        b
                        + 138 * sin(a * 0.004 + i + b * 0.002)
                        + 86 * cos(a * 0.007 - b * 0.005)
                        + 31 * sin(0.012 * a + 0.009 * b)
                        + 16 * cos(0.016 * a + b * 0.013),
                    )
                    for a in range(-10, 1621, 5)
                ]
                c = mix(accent, sky, 0.5 + 0.5 * cos(j * 0.044))
                stroke(pts, col(c, 0.74 if j % 9 else 1), 1 if j % 9 else 3)
        elif g == 14:
            rect(
                0,
                0,
                1600,
                900,
                grad(light if i % 2 == 0 else dark, mid, 0, 900, 0, 1150),
            )
            for j in range(14):
                a, b = u(-100, 1700), u(0, 900)
                sz = u(31, 238)
                dot(a, b, sz + 2, col(light, 0.49))
                dot(
                    a,
                    b,
                    sz,
                    radial(
                        a - sz * 0.34,
                        b - sz * 0.4,
                        sz * 1.52,
                        col(light, 0.71),
                        col(dark, 0.95),
                    ),
                )
                glow(a + sz * 0.34, b + sz * 0.49, sz * 0.48, col(accent, 0.52))
                glow(a - sz * 0.38, b - sz * 0.47, sz * 0.27, col(light, 0.84))
                ellipse(
                    a - sz * 0.39,
                    b - sz * 0.47,
                    sz * 0.083,
                    sz * 0.042,
                    col(light, 0.79),
                )
    finally:
        p.end()
    return img
