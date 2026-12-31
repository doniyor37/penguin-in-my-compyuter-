"""Archa tagidagi sovg'a qutilari. Pingvincha ulardan zina sifatida foydalanadi.

Koordinatalar: x - archadan ekran markaziga qarab masofa (inward bilan ko'zgulanadi),
y - qutilar turgan qor sathidan yuqoriga manfiy.
"""
import random

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainterPath, QPen, QRadialGradient

STEP = 20                      # bitta zina balandligi
LOW_U, HIGH_U = 0, 27          # birinchi zina va ustki quti boshlanadigan joy
# (masofa, pastki balandligi, eni, bo'yi, rangi, lentasi, bant joyi, lenta joyi, naqshi)
BOXES = [
    (-38.0, 0, 24, 16, "#8159A8", "#F2C765", "top", 0.5, None),
    (39.5, 0, 53, STEP, "#C03640", "#F2C765", "front", 0.70, "stripes"),
    (LOW_U, 0, 23, STEP, "#E7A535", "#BF2F3A", "front", 0.5, None),
    (40.5, STEP, 51, STEP, "#3B80BA", "#F7F1E6", "front", 0.33, "dots"),
]
CHEST_U, CHEST_H = -38, 16      # bezaklar turadigan kichik quti
OUTER, INNER, HEIGHT = -70, 72, 2 * STEP + 10      # hammasi sig'adigan joy


def _pen(color, w):
    return QPen(color, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def _bow(p, x, y, r, color):
    """Bant: ikki halqa, uchlari va tuguni."""
    dark, lit = color.darker(140), color.lighter(116)
    p.setPen(_pen(dark, r * 0.42))
    for s in (-1, 1):
        tail = QPainterPath(QPointF(x, y))
        tail.quadTo(x + s * r * 0.5, y + r * 0.5, x + s * r * 0.95, y + r * 1.25)
        p.setBrush(Qt.NoBrush)
        p.drawPath(tail)
    p.setPen(Qt.NoPen)
    for s in (-1, 1):
        loop = QPainterPath(QPointF(x, y))
        loop.cubicTo(x + s * r * 0.5, y - r * 1.15, x + s * r * 1.75, y - r * 0.95, x + s * r * 1.45, y + r * 0.05)
        loop.cubicTo(x + s * r * 1.2, y + r * 0.65, x + s * r * 0.5, y + r * 0.45, x, y)
        g = QLinearGradient(x, y - r, x, y + r * 0.6)
        g.setColorAt(0, lit)
        g.setColorAt(0.55, color)
        g.setColorAt(1, dark)
        p.setBrush(g)
        p.drawPath(loop)
        p.setBrush(QColor(dark.red(), dark.green(), dark.blue(), 150))
        p.drawEllipse(QPointF(x + s * r * 0.82, y - r * 0.2), r * 0.32, r * 0.2)
    p.setBrush(color.lighter(108))
    p.drawEllipse(QPointF(x, y), r * 0.36, r * 0.42)


def _box(p, x, y, w, h, color, ribbon, bow, at, pattern, seed, lid=0.0, hinge=-1):
    """Bitta quti. lid: 0 - yopiq, 1 - ochiq; hinge: qopqog'i qaysi chetida ochiladi."""
    color, ribbon = QColor(color), QColor(ribbon)
    left = x - w / 2
    front = QRectF(left, y - h, w, h)
    p.setPen(Qt.NoPen)
    if lid > 0.02:                                        # ichi ko'rinib turadi
        p.setBrush(color.darker(230))
        p.drawEllipse(QPointF(x, y - h + 0.6), w / 2 - 0.4, 2.3)
    g = QLinearGradient(left, 0, left + w, 0)
    g.setColorAt(0, color.lighter(114))
    g.setColorAt(0.45, color)
    g.setColorAt(1, color.darker(134))
    p.setBrush(g)
    p.drawRoundedRect(front, 1.5, 1.5)

    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(front, 1.5, 1.5)
    p.setClipPath(clip, Qt.IntersectClip)
    if pattern == "stripes":
        p.setPen(QPen(QColor(255, 226, 190, 40), 2.0))
        for i in range(-2, int(w / 6) + 4):
            p.drawLine(QLineF(left + i * 6, y, left + i * 6 + h * 0.8, y - h))
    elif pattern == "dots":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 88))
        for r in range(4):
            for i in range(int(w / 6.5) + 2):
                p.drawEllipse(QPointF(left + i * 6.5 + (3.25 if r % 2 else 0), y - h + 7.2 + r * 4.2), 0.95, 0.95)
    p.setPen(Qt.NoPen)
    g = QLinearGradient(0, y - h * 0.5, 0, y)            # pastiga qarab to'qroq
    g.setColorAt(0, QColor(24, 22, 46, 0))
    g.setColorAt(1, QColor(24, 22, 46, 95))
    p.setBrush(g)
    p.drawRect(front)
    p.restore()

    band = left + w * at                                  # lenta
    g = QLinearGradient(band - 2.3, 0, band + 2.3, 0)
    g.setColorAt(0, ribbon.lighter(112))
    g.setColorAt(0.5, ribbon)
    g.setColorAt(1, ribbon.darker(128))
    p.setBrush(g)
    p.drawRect(QRectF(band - 2.3, y - h, 4.6, h - 0.4))

    p.save()
    if lid > 0.02:
        hx = left - 1.1 if hinge < 0 else left + w + 1.1
        p.translate(hx, y - h + 2.5)
        p.rotate(hinge * 108 * lid)
        p.translate(-hx, -(y - h + 2.5))
    _lid(p, left, y - h, w, color, ribbon, band, seed, bow, lid < 0.02)
    p.restore()


def _lid(p, left, top, w, color, ribbon, band, seed, bow, cast):
    """Qopqoq, ustidagi yupqa qor va bant."""
    lid = QRectF(left - 1.1, top, w + 2.2, 5.0)
    p.setPen(Qt.NoPen)
    if cast:
        p.setBrush(QColor(20, 18, 40, 70))
        p.drawRoundedRect(lid.translated(0, 1.5), 1.4, 1.4)
    g = QLinearGradient(lid.left(), 0, lid.right(), 0)
    g.setColorAt(0, color.lighter(134))
    g.setColorAt(0.45, color.lighter(112))
    g.setColorAt(1, color.darker(116))
    p.setBrush(g)
    p.drawRoundedRect(lid, 1.4, 1.4)
    p.setBrush(ribbon.lighter(104))
    p.drawRect(QRectF(band - 2.6, lid.top(), 5.2, lid.height()))

    rnd = random.Random(seed)
    snow = QPainterPath(QPointF(left - 1.6, top + 1.2))
    snow.cubicTo(left - 2.2, top - 1.2, left + 1.5, top - 2.3, left + 5, top - 2.2)
    snow.lineTo(left + w - 5, top - 2.2)
    snow.cubicTo(left + w - 1.5, top - 2.3, left + w + 2.2, top - 1.2, left + w + 1.6, top + 1.2)
    cx = left + w + 1.6
    while cx > left - 1.6:
        nx = max(left - 1.6, cx - rnd.uniform(3.2, 7.5))
        drop = rnd.uniform(0.9, 3.0)
        snow.cubicTo(cx - 0.2, top + 1.2 + drop, nx + 0.2, top + 1.2 + drop, nx, top + 1.0)
        cx = nx
    snow.closeSubpath()
    p.setBrush(QColor(38, 56, 98, 70))
    p.drawPath(snow.translated(0, 0.9))
    g = QLinearGradient(0, top - 2.2, 0, top + 3.4)
    g.setColorAt(0, QColor("#FFFFFF"))
    g.setColorAt(0.5, QColor("#F4F8FF"))
    g.setColorAt(1, QColor("#C9D8F0"))
    p.setBrush(g)
    p.drawPath(snow)

    if bow == "top":
        _bow(p, band, top - 2.6, 4.2, ribbon)
    else:
        _bow(p, band, top + 6.4, 3.5, ribbon)


def paint_gifts(p, inward, lid=0.0):
    """Hamma qutilar. inward: +1 bo'lsa markaz o'ngda, -1 bo'lsa chapda.
    lid: chetdagi kichik qutining qopqog'i qancha ochilgan (bezaklar o'sha yerda)."""
    shade = QRadialGradient(0, 0, 1)                      # archa tagidagi umumiy soya
    shade.setColorAt(0, QColor(18, 30, 56, 120))
    shade.setColorAt(1, QColor(18, 30, 56, 0))
    p.save()
    p.translate(inward * 14, -4)
    p.scale(66, 11)
    p.setPen(Qt.NoPen)
    p.setBrush(shade)
    p.drawEllipse(QPointF(0, 0), 1, 1)
    p.restore()
    for i, (u, low, w, h, color, ribbon, bow, at, pattern) in enumerate(BOXES):
        _box(p, inward * u, -low, w, h, color, ribbon, bow, at if inward > 0 else 1 - at, pattern, 11 + i,
             lid if i == 0 else 0.0, -inward)
