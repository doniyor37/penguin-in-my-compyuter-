"""Qor parchalari: har o'lcham uchun alohida tiniq rasm (kichraytirishda xiralashmaydi)."""
import math
import random

from PySide6.QtCore import QLineF, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QRadialGradient

DOTS = [1.1, 1.5, 1.9, 2.4, 2.9]                 # radiuslar (px)
CRYSTALS = [3.8, 4.6, 5.4, 6.3, 7.2]
SHAPES = 6
NEAR = 0.42                                      # shundan yaqini nuqta emas, naqshli parcha


def _dot(r, scale):
    n = max(3, math.ceil(r * 2.5 * scale))
    img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    c = n / 2
    g = QRadialGradient(c, c, c)
    g.setColorAt(0, QColor(255, 255, 255, 255))
    g.setColorAt(0.42, QColor(255, 255, 255, 225))
    g.setColorAt(0.72, QColor(206, 220, 244, 96))
    g.setColorAt(1, QColor(150, 176, 220, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(0, 0, n, n)
    p.end()
    return QPixmap.fromImage(img)


def _crystal(shape, r, scale):
    rnd = random.Random(40 + shape)
    size = 288
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    c, arm = size / 2, size * 0.41
    twigs = [(rnd.uniform(0.34, 0.5), rnd.uniform(0.2, 0.3)),
             (rnd.uniform(0.62, 0.78), rnd.uniform(0.17, 0.26))]
    if shape % 3 == 2:
        twigs = twigs[1:]
    angle = math.radians(rnd.uniform(46, 58))
    plate = rnd.uniform(0.12, 0.2) if shape % 2 else 0
    fine = 1.25 - 0.045 * r                       # mayda parchada chiziq nisbatan yo'g'on

    lines = []
    for i in range(6):
        a = math.radians(60 * i - 90)
        ux, uy = math.cos(a), math.sin(a)
        lines.append(QLineF(c, c, c + ux * arm, c + uy * arm))
        for pos, ln in twigs:
            bx, by = c + ux * arm * pos, c + uy * arm * pos
            for s in (-1, 1):
                b = a + s * angle
                lines.append(QLineF(bx, by, bx + math.cos(b) * arm * ln, by + math.sin(b) * arm * ln))
    for color, w in ((QColor(98, 130, 184, 74), 0.118), (QColor(255, 255, 255, 250), 0.058)):
        p.setPen(QPen(color, size * w * fine, Qt.SolidLine, Qt.RoundCap))
        p.drawLines(lines)
        if plate:
            p.setPen(QPen(color, size * w * 0.8 * fine, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            pts = [QPointF(c + math.cos(math.radians(60 * i - 60)) * arm * plate * 1.5,
                           c + math.sin(math.radians(60 * i - 60)) * arm * plate * 1.5) for i in range(7)]
            p.drawPolyline(pts)
    p.end()
    n = max(5, round(r * 2 * scale / 0.88))
    return QPixmap.fromImage(img.scaled(n, n, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))


def images(scale):
    """Hamma parchalar: nomi -> (rasm, yorqinligi). Uzoqdagisi sal xiraroq.

    d0..d4 - uzoqdagi nuqtalar, c0_0..c4_5 - yaqindagi naqshli parchalar, b1..b4 - to'kiladigan qor bo'laklari.
    """
    out = {}
    for i, r in enumerate(DOTS):
        image = _dot(r, scale)
        out[f"d{i}"] = image, _bright((i + 0.5) / len(DOTS) * NEAR)
        out[f"b{i}"] = image, 1.0
    for i, r in enumerate(CRYSTALS):
        for shape in range(SHAPES):
            out[f"c{i}_{shape}"] = _crystal(shape, r, scale), _bright(NEAR + (i + 0.5) / len(CRYSTALS) * (1 - NEAR))
    return out


def _bright(z):
    return 0.5 + 0.48 * z


def pick(z, rnd):
    """Uzoqlikka (0 uzoq .. 1 yaqin) mos rasm nomi."""
    if z < NEAR:
        return f"d{min(len(DOTS) - 1, int(z / NEAR * len(DOTS)))}"
    k = (z - NEAR) / (1 - NEAR)
    return f"c{min(len(CRYSTALS) - 1, int(k * len(CRYSTALS)))}_{rnd.randrange(SHAPES)}"
