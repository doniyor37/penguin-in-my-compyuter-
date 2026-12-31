"""Pingvincha va u yasaydigan qor bola.

Koordinatalar: (0, 0) - yerga tekkan nuqta, y yuqoriga qarab manfiy, o'lchamlar ekran piksellarida
(masshtabsiz). Har bir narsa `part` bo'laklaridan yig'iladi: bo'lakning o'zi _ bilan boshlanadigan
funksiyada chiziladi va o'zgarmaydi, harakat esa faqat uning joyi va burilishi.
"""
import math
import random

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPolygonF, QRadialGradient)

from parts import part

CREAM, INK = QColor("#F6EFE4"), QColor("#1F2430")

# qor bola sharlari: (radius, markazining balandligi)
R_BASE, R_MID, R_HEAD = 23.5, 17.5, 14.5
Y_BASE = -21.0
Y_MID = Y_BASE - (R_BASE + R_MID) * 0.76
Y_HEAD = Y_MID - (R_MID + R_HEAD) * 0.79
# bezaklar joyi (qor bola markazidan)
ARM_X, ARM_Y = 13.5, Y_MID - 2.5
NECK = Y_HEAD + R_HEAD * 0.84
HAT_Y = Y_HEAD - R_HEAD * 0.52
EYES = [(-4.3, Y_HEAD - 2.0), (5.5, Y_HEAD - 2.0)]
NOSE = (0.6, Y_HEAD + 2.9)
SMILE = [(0.6 + u * 2.6, Y_HEAD + 9.3 - 0.625 * u * u) for u in (-2, -1, 0, 1, 2)]
BUTTONS = [(0.9, Y_MID + 2.6, 1.75), (1.0, Y_MID + 9.4, 1.75), (0.6, Y_BASE - 9.5, 1.85)]


def _stroke(color, width):
    return QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def _alpha(color, a):
    c = QColor(color)
    c.setAlpha(int(a))
    return c


def ground_shadow(p, x, y, rx, strength=1.0):
    """Qor ustidagi yumshoq ko'kimtir soya."""
    p.save()
    p.translate(x, y)
    p.scale(rx / 30, rx / 30)
    p.setOpacity(p.opacity() * strength)
    part(p, "shadow", -30, -6, 60, 12, _shadow)
    p.restore()


def _shadow(p):
    g = QRadialGradient(0, 0, 1)
    g.setColorAt(0, QColor(58, 84, 128, 105))
    g.setColorAt(0.55, QColor(58, 84, 128, 52))
    g.setColorAt(1, QColor(58, 84, 128, 0))
    p.scale(30, 6)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), 1, 1)


# ------------------------------------------------------------------ qor shari
_BALL_R = 96
_BALL_SIZES = (8, 11, 14.5, 17.5, 23.5, 30)            # tayyor rasmlar: juda kichraytirilsa, donador bo'lib qoladi
_ball_cache = {}


def _lumpy(r, seed):
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, math.tau) for _ in range(3)]
    path = QPainterPath()
    for i in range(73):
        a = math.tau * i / 72
        rr = r * (1 + 0.012 * math.sin(3 * a + ph[0]) + 0.010 * math.sin(5 * a + ph[1])
                  + 0.005 * math.sin(11 * a + ph[2]))
        pt = QPointF(math.cos(a) * rr, math.sin(a) * rr)
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    return path


def _ball_sprites():
    """(soyalangan shar, aylanadigan notekisliklar) - bir marta chiziladi."""
    if _ball_cache:
        return _ball_cache["body"], _ball_cache["marks"]
    r, n = _BALL_R, _BALL_R * 2 + 16
    shape = _lumpy(r, 3)

    def canvas():
        img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        q = QPainter(img)
        q.setRenderHint(QPainter.Antialiasing)
        q.translate(n / 2, n / 2)
        q.setPen(Qt.NoPen)
        return img, q

    body, p = canvas()
    g = QRadialGradient(-r * 0.36, -r * 0.44, r * 1.62)
    for pos, c in ((0, "#FFFFFF"), (0.34, "#FCFDFF"), (0.58, "#E8EFFA"),
                   (0.80, "#C6D5EC"), (1.0, "#9DB4D8")):
        g.setColorAt(pos, QColor(c))
    p.setBrush(g)
    p.drawPath(shape)
    p.setClipPath(shape)
    rnd = random.Random(8)
    for _ in range(150):                               # mayin donadorlik
        a, d = rnd.uniform(0, math.tau), r * math.sqrt(rnd.random())
        s = rnd.uniform(2, 7)
        col = QColor(255, 255, 255, 34) if rnd.random() < 0.55 else QColor(138, 164, 206, 20)
        p.setBrush(col)
        p.drawEllipse(QPointF(math.cos(a) * d, math.sin(a) * d), s, s * 0.7)
    g = QRadialGradient(r * 0.1, r * 1.12, r * 0.75)   # yerdan qaytgan yorug'lik
    g.setColorAt(0, QColor(255, 255, 255, 135))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    p.setBrush(g)
    p.drawRect(QRectF(-r * 1.1, -r * 1.1, r * 2.2, r * 2.2))
    p.setClipping(False)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(126, 152, 194, 120), r * 0.022))
    p.drawPath(shape)
    p.end()

    marks, p = canvas()
    clip = QPainterPath()
    clip.addEllipse(QPointF(0, 0), r * 0.97, r * 0.97)
    p.setClipPath(clip)
    def dent(cx, cy, rx, ry, rot, color):
        soft = QRadialGradient(0, 0, 1)
        soft.setColorAt(0, color)
        soft.setColorAt(0.45, _alpha(color, color.alpha() * 0.62))
        soft.setColorAt(1, _alpha(color, 0))
        p.save()
        p.translate(cx, cy)
        p.rotate(rot)
        p.scale(rx, ry)
        p.setBrush(soft)
        p.drawEllipse(QPointF(0, 0), 1, 1)
        p.restore()

    for i in range(11):
        a, d = i * 2.4 + rnd.uniform(-0.3, 0.3), r * math.sqrt((i + 0.6) / 11) * 0.84
        cx, cy, s = math.cos(a) * d, math.sin(a) * d, r * rnd.uniform(0.15, 0.25)
        dent(cx, cy, s * 1.25, s * 0.85, math.degrees(a) + 90, QColor(120, 150, 200, 125))
        dent(cx - s * 0.3, cy - s * 0.42, s * 0.95, s * 0.5, math.degrees(a) + 90,
             QColor(255, 255, 255, 190))
    p.end()
    _ball_cache["body"], _ball_cache["marks"] = body, marks
    return body, marks


def snowball(p, x, y, r, spin=0.0, squash=1.0, marks_k=1.0):
    """Bitta qor shari. squash < 1: qo'nganda sal yassilanadi."""
    size = next((n for n in _BALL_SIZES if n >= r), _BALL_SIZES[-1])
    half, k = size * (1 + 8 / _BALL_R), r / size
    p.save()
    p.translate(x, y + r * (1 - squash))
    p.scale((2 - squash) * k, squash * k)
    part(p, ("ball", size), -half, -half, half * 2, half * 2, lambda q: _ball(q, 0, half))
    p.rotate(spin)
    p.setOpacity(p.opacity() * marks_k)
    part(p, ("marks", size), -half, -half, half * 2, half * 2, lambda q: _ball(q, 1, half))
    p.restore()


def _ball(p, which, half):
    """Katta rasmdan kichraytirib: qirrasi silliq chiqishi uchun ikki bosqichda."""
    image = _ball_sprites()[which]
    wide = half * 2 * math.hypot(p.transform().m11(), p.transform().m12())
    while image.width() > wide * 2:
        image = image.scaled(image.width() // 2, image.height() // 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(QRectF(-half, -half, half * 2, half * 2), image)


def _contact(p, cy, r, at, width, k=1.0):
    """Yuqoridagi shar pastkisiga tushirgan soya."""
    p.save()
    p.setOpacity(p.opacity() * k)
    part(p, ("contact", r), 1.4 - width, at - width * 0.42, width * 2, width * 0.84,
         lambda q: _contact_shade(q, cy, r, at, width))
    p.restore()


def _contact_shade(p, cy, r, at, width):
    clip = QPainterPath()
    clip.addEllipse(QPointF(0, cy), r * 0.985, r * 0.985)
    g = QRadialGradient(0, 0, 1)
    g.setColorAt(0, QColor(84, 112, 160, 175))
    g.setColorAt(0.6, QColor(84, 112, 160, 95))
    g.setColorAt(1, QColor(84, 112, 160, 0))
    p.setClipPath(clip, Qt.IntersectClip)
    p.translate(1.4, at)
    p.scale(width, width * 0.42)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), 1, 1)


# ------------------------------------------------------------------ kiyimlar
OUTFITS = [
    {"hat": "top", "main": QColor("#CC3A43"), "trim": CREAM},
    {"hat": "beanie", "main": QColor("#3C6FA8"), "trim": CREAM},
    {"hat": "top", "main": QColor("#2F7358"), "trim": CREAM},
    {"hat": "beanie", "main": QColor("#B8344A"), "trim": CREAM},
]


def beanie(p, w, h, main, trim, flop=0.0):
    """To'qilgan qalpoq. (0, 0) - pastki chetining o'rtasi, w - yarim eni, flop - uchi qancha og'gan."""
    p.save()
    p.shear(-flop * 0.8 / h, 0)
    part(p, ("beanie", w, h, main.rgb(), trim.rgb()), -w * 1.3, -h - w * 0.62, w * 2.6, h * 1.5 + w * 0.62,
         lambda q: _beanie(q, w, h, main, trim))
    p.restore()


def _beanie(p, w, h, main, trim):
    p.setPen(Qt.NoPen)
    pom_y, pom_r = -h - w * 0.20, w * 0.31
    dome = QPainterPath()
    dome.moveTo(-w * 0.95, -1)
    dome.cubicTo(-w * 1.02, -h * 0.72, -w * 0.52, -h * 1.06, 0, -h)
    dome.cubicTo(w * 0.56, -h * 1.02, w * 1.02, -h * 0.70, w * 0.95, -1)
    dome.closeSubpath()
    g = QLinearGradient(-w, -h, w, 0)
    g.setColorAt(0, main.lighter(128))
    g.setColorAt(0.45, main)
    g.setColorAt(1, main.darker(142))
    p.setBrush(g)
    p.drawPath(dome)
    p.save()                                            # to'qima chiziqlari
    p.setClipPath(dome, Qt.IntersectClip)
    for i in range(-3, 4):
        rib = QPainterPath(QPointF(i * w * 0.30, 0))
        rib.quadTo(i * w * 0.30, -h * 0.62, i * w * 0.05, -h * 1.02)
        p.setBrush(Qt.NoBrush)
        p.setPen(_stroke(_alpha(main.darker(170), 95), w * 0.05))
        p.drawPath(rib)
        p.setPen(_stroke(_alpha(main.lighter(160), 70), w * 0.035))
        p.drawPath(rib.translated(-w * 0.06, 0))
    p.restore()
    p.setPen(Qt.NoPen)
    cuff_h = h * 0.40                                   # qaytarma
    cuff = QPainterPath()
    cuff.moveTo(-w * 1.05, -cuff_h * 0.62)
    cuff.quadTo(0, -cuff_h * 0.30, w * 1.05, -cuff_h * 0.62)
    cuff.quadTo(w * 1.13, cuff_h * 0.1, w * 1.02, cuff_h * 0.48)
    cuff.quadTo(0, cuff_h * 0.86, -w * 1.02, cuff_h * 0.48)
    cuff.quadTo(-w * 1.13, cuff_h * 0.1, -w * 1.05, -cuff_h * 0.62)
    p.setBrush(_alpha(QColor("#3A1F16"), 48))
    p.drawPath(cuff.translated(0, cuff_h * 0.22))
    g = QLinearGradient(-w, 0, w, 0)
    g.setColorAt(0, trim.lighter(106))
    g.setColorAt(0.5, trim)
    g.setColorAt(1, trim.darker(124))
    p.setBrush(g)
    p.drawPath(cuff)
    p.save()
    p.setClipPath(cuff, Qt.IntersectClip)
    p.setPen(_stroke(_alpha(trim.darker(165), 105), w * 0.045))
    for i in range(-6, 7):
        p.drawLine(QLineF(i * w * 0.17, -cuff_h, i * w * 0.172, cuff_h))
    p.restore()
    p.setPen(Qt.NoPen)                                  # popuk
    rnd = random.Random(4)
    p.setBrush(trim.darker(122))
    for i in range(13):
        a = math.tau * i / 13
        p.drawEllipse(QPointF(math.cos(a) * pom_r * 0.74,
                              pom_y + math.sin(a) * pom_r * 0.74 + pom_r * 0.08),
                      pom_r * 0.40, pom_r * 0.40)
    for i in range(22):
        a, d = rnd.uniform(0, math.tau), pom_r * 0.72 * math.sqrt(rnd.random())
        px, py = math.cos(a) * d, math.sin(a) * d
        lit = 0.5 - (px + py) / (pom_r * 2.6)
        p.setBrush(trim.lighter(int(94 + 16 * lit)))
        p.drawEllipse(QPointF(px - pom_r * 0.08, pom_y + py - pom_r * 0.08),
                      pom_r * 0.34, pom_r * 0.34)


def top_hat(p, w, h, band):
    """Silindr shlyapa. (0, 0) - soyabonining o'rtasi, w - tojining yarim eni."""
    part(p, ("top", w, h, band.rgb()), -w * 1.75, -h - w * 0.4, w * 3.5, h + w * 1.2,
            lambda q: _top_hat(q, w, h, band))


def _top_hat(p, w, h, band):
    p.setPen(Qt.NoPen)
    brim_w, brim_h = w * 1.62, w * 0.34
    p.setBrush(QColor(20, 24, 34, 60))
    p.drawEllipse(QPointF(0, brim_h * 0.55), brim_w * 0.94, brim_h)
    g = QLinearGradient(-brim_w, 0, brim_w, 0)
    g.setColorAt(0, QColor("#5A5C68"))
    g.setColorAt(0.35, QColor("#34353E"))
    g.setColorAt(1, QColor("#17181D"))
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), brim_w, brim_h)
    p.setBrush(QColor(255, 255, 255, 34))
    p.drawEllipse(QPointF(0, -brim_h * 0.12), brim_w * 0.96, brim_h * 0.80)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, brim_h * 0.10), brim_w * 0.96, brim_h * 0.82)
    crown = QPainterPath()
    crown.moveTo(-w, 0)
    crown.quadTo(-w * 0.90, -h * 0.5, -w * 1.04, -h)
    crown.lineTo(w * 1.04, -h)
    crown.quadTo(w * 0.90, -h * 0.5, w, 0)
    crown.quadTo(0, w * 0.42, -w, 0)
    g = QLinearGradient(-w, 0, w, 0)
    g.setColorAt(0, QColor("#4B4D58"))
    g.setColorAt(0.22, QColor("#666977"))
    g.setColorAt(0.5, QColor("#34353E"))
    g.setColorAt(1, QColor("#17181D"))
    p.setBrush(g)
    p.drawPath(crown)
    p.save()
    p.setClipPath(crown, Qt.IntersectClip)
    ribbon = QPainterPath()
    ribbon.moveTo(-w * 1.1, -h * 0.30)
    ribbon.quadTo(0, -h * 0.30 + w * 0.42, w * 1.1, -h * 0.30)
    ribbon.lineTo(w * 1.1, h * 0.02)
    ribbon.quadTo(0, h * 0.02 + w * 0.42, -w * 1.1, h * 0.02)
    ribbon.closeSubpath()
    g = QLinearGradient(-w, 0, w, 0)
    g.setColorAt(0, band)
    g.setColorAt(0.22, band.lighter(135))
    g.setColorAt(0.55, band)
    g.setColorAt(1, band.darker(165))
    p.setBrush(g)
    p.drawPath(ribbon)
    p.restore()
    g = QLinearGradient(-w, 0, w, 0)
    g.setColorAt(0, QColor("#6A6D7B"))
    g.setColorAt(1, QColor("#2B2C34"))
    p.setBrush(g)
    p.drawEllipse(QPointF(0, -h), w * 1.04, w * 0.24)


def scarf_wrap(p, y, w, main, trim, cast=True):
    """Bo'yinni o'ragan qismi. y - bo'yin balandligi, w - yarim eni."""
    p.save()
    p.translate(0, y)
    part(p, ("wrap", w, main.rgb(), trim.rgb(), cast), -w - 3, -6, w * 2 + 6, 22,
            lambda q: _scarf_wrap(q, 0, w, main, trim, cast))
    p.restore()


def _scarf_wrap(p, y, w, main, trim, cast):
    band = QPainterPath()
    band.moveTo(-w, y - 3.4)
    band.quadTo(0, y + 5.0, w, y - 3.4)
    band.quadTo(w + 1.8, y + 0.2, w - 0.4, y + 3.4)
    band.quadTo(0, y + 12.0, -w + 0.4, y + 3.4)
    band.quadTo(-w - 1.8, y + 0.2, -w, y - 3.4)
    p.setPen(Qt.NoPen)
    if cast:
        p.setBrush(QColor(70, 96, 142, 85))
        p.drawPath(band.translated(0.4, 1.9))
    g = QLinearGradient(-w, y - 4, w * 0.8, y + 10)
    g.setColorAt(0, main.lighter(122))
    g.setColorAt(0.5, main)
    g.setColorAt(1, main.darker(138))
    p.setBrush(g)
    p.drawPath(band)
    p.save()
    p.setClipPath(band, Qt.IntersectClip)
    for i in range(-6, 7):                              # to'qima va yo'l-yo'l bezak
        u = i / 6.2
        x = w * u
        sag = 8.4 * (1 - u * u) - 3.4
        if i in (-4, -1, 2, 5):
            p.setPen(_stroke(trim, 1.7))
            p.drawLine(QLineF(x - 0.3, y + sag - 5, x + u * 1.2, y + sag + 6))
        p.setPen(_stroke(_alpha(main.darker(175), 85), 0.45))
        p.drawLine(QLineF(x + 1.0, y + sag - 5, x + 1.0 + u * 1.2, y + sag + 6))
    p.restore()


def scarf_tail(p, x, y, length, angle, main, trim, shade=1.0, cast=True):
    """Osilib turgan uchi: popukli, shamolda sal tebranadi."""
    p.save()
    p.translate(x, y)
    p.rotate(angle)
    part(p, ("tail", length, main.rgb(), trim.rgb(), shade, cast), -7, -4, 14, length + 10,
            lambda q: _scarf_tail(q, length, main, trim, shade, cast))
    p.restore()


def _scarf_tail(p, length, main, trim, shade, cast):
    w = 3.7
    body = QPainterPath()
    body.moveTo(-w * 0.8, -2)
    body.cubicTo(-w * 1.05, length * 0.3, -w * 0.95, length * 0.7, -w * 1.1, length)
    body.lineTo(w * 1.1, length)
    body.cubicTo(w * 0.95, length * 0.7, w * 1.05, length * 0.3, w * 0.8, -2)
    body.closeSubpath()
    m = main if shade == 1.0 else main.darker(int(100 + 32 * shade))
    p.setPen(_stroke(m.darker(112), 0.95))
    for i in range(5):
        fx = -w * 0.92 + i * w * 0.46
        p.drawLine(QLineF(fx, length - 0.5, fx * 1.12, length + 3.1))
    p.setPen(Qt.NoPen)
    if cast:
        p.setBrush(QColor(70, 96, 142, 70))
        p.drawPath(body.translated(0.9, 0.9))
    g = QLinearGradient(-w, 0, w, 0)
    g.setColorAt(0, m.lighter(118))
    g.setColorAt(0.45, m)
    g.setColorAt(1, m.darker(132))
    p.setBrush(g)
    p.drawPath(body)
    p.save()
    p.setClipPath(body, Qt.IntersectClip)
    p.setPen(QPen(trim, 1.7, Qt.SolidLine, Qt.FlatCap))
    for u in (0.62, 0.84):
        p.drawLine(QLineF(-w * 1.4, length * u, w * 1.4, length * u))
    p.setPen(QPen(_alpha(m.darker(175), 70), 0.4))
    for i in range(1, 4):
        fx = -w + i * w * 0.5
        p.drawLine(QLineF(fx, 0, fx, length))
    p.restore()


def carrot(p, x, y, length=11.0, angle=9.0, cast=True):
    p.save()
    p.translate(x, y)
    p.rotate(angle)
    part(p, ("carrot", length, cast), -3, -5, length + 6, 11, lambda q: _carrot(q, length, cast))
    p.restore()


def _carrot(p, length, cast):
    p.setPen(Qt.NoPen)
    if cast:
        p.setBrush(QColor(84, 108, 150, 85))
        p.drawEllipse(QPointF(1.4, 1.9), 3.4, 2.6)
    body = QPainterPath()
    body.moveTo(-0.6, -2.7)
    body.cubicTo(length * 0.35, -2.7, length * 0.75, -1.2, length, -0.1)
    body.quadTo(length + 0.7, 0.3, length, 0.6)
    body.cubicTo(length * 0.72, 1.7, length * 0.35, 2.8, -0.6, 2.7)
    body.cubicTo(-2.0, 1.6, -2.0, -1.6, -0.6, -2.7)
    g = QLinearGradient(0, -2.8, 0, 2.8)
    g.setColorAt(0, QColor("#FFB468"))
    g.setColorAt(0.45, QColor("#F58A2C"))
    g.setColorAt(1, QColor("#C45C14"))
    p.setBrush(g)
    p.drawPath(body)
    p.setPen(_stroke(QColor(150, 66, 12, 130), 0.5))
    for t, a, b in ((0.18, -1.9, 0.1), (0.42, -0.3, 1.5), (0.62, -1.0, 0.2)):
        p.drawLine(QLineF(length * t, a, length * t + 0.5, b))


def coal(p, x, y, r):
    part(p, ("coal", x, y, r), x - r - 1, y - r - 1, r * 2 + 2, r * 2 + 2, lambda q: _coal(q, x, y, r))


def _coal(p, x, y, r):
    p.setPen(Qt.NoPen)
    g = QRadialGradient(x - r * 0.35, y - r * 0.4, r * 1.5)
    g.setColorAt(0, QColor("#6E6A72"))
    g.setColorAt(0.45, QColor("#35313A"))
    g.setColorAt(1, QColor("#17151B"))
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), r, r * 0.95)


def _eye(p, x, y, r, openness=1.0):
    """Yumaloq, yaltiroq ko'z."""
    if openness < 0.22:
        p.setBrush(Qt.NoBrush)
        p.setPen(_stroke(INK, max(0.9, r * 0.5)))
        lid = QPainterPath(QPointF(x - r, y))
        lid.quadTo(x, y + r * 0.8, x + r, y)
        p.drawPath(lid)
        return
    p.save()
    p.translate(x, y)
    p.scale(1, openness)
    p.setPen(Qt.NoPen)
    p.setBrush(INK)
    p.drawEllipse(QPointF(0, 0), r, r * 1.08)
    p.setBrush(QColor(255, 255, 255, 240))
    p.drawEllipse(QPointF(-r * 0.3, -r * 0.38), r * 0.34, r * 0.34)
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawEllipse(QPointF(r * 0.34, r * 0.42), r * 0.18, r * 0.18)
    p.restore()


def _happy_eye(p, x, y, w):
    path = QPainterPath(QPointF(x - w, y + w * 0.5))
    path.quadTo(x, y - w * 1.15, x + w, y + w * 0.5)
    p.setBrush(Qt.NoBrush)
    p.setPen(_stroke(INK, w * 0.62))
    p.drawPath(path)


def _spiral(p):
    """Boshi aylanganda ko'zi shunday bo'ladi."""
    path = QPainterPath(QPointF(0, 0))
    for i in range(1, 24):
        a, d = i * 0.52, 3.0 * i / 23
        path.lineTo(math.cos(a) * d, math.sin(a) * d)
    p.setBrush(Qt.NoBrush)
    p.setPen(_stroke(INK, 0.9))
    p.drawPath(path)


def twig_arm(p, sx, sy, side, lift):
    """Shox qo'l. lift: gradus, yuqoriga ko'tarilishi."""
    p.save()
    p.translate(sx, sy)
    p.scale(side, 1)
    p.rotate(-lift)
    part(p, "twig", -3, -9, 31, 16, _twig)
    p.restore()


def _twig(p):
    dark, lit = QColor("#4E3222"), QColor("#8D6344")
    for color, dx, dy, k in ((dark, 0, 0, 1.0), (lit, -0.1, -0.5, 0.42)):
        main = QPainterPath(QPointF(dx, dy))
        main.cubicTo(5 + dx, -0.6 + dy, 11 + dx, 1.0 + dy, 18.5 + dx, -1.4 + dy)
        p.setBrush(Qt.NoBrush)
        p.setPen(_stroke(color, 2.5 * k))
        p.drawPath(main)
        p.setPen(_stroke(color, 1.5 * k))
        for x0, y0, x1, y1 in ((17.4, -1.1, 22.6, -5.6), (18.2, -1.4, 24.6, -1.0),
                               (17.2, -1.0, 21.8, 3.2), (9.6, 0.2, 12.6, -5.0)):
            p.drawLine(QLineF(x0 + dx, y0 + dy, x1 + dx, y1 + dy))


# ------------------------------------------------------------------ qor bola
class SnowmanLook:
    """Chizish uchun qor bolaning holati. Har bir bezak alohida qo'yiladi."""

    def __init__(self):
        self.balls = 3                # nechta shar turibdi
        self.squash = [1.0, 1.0, 1.0]
        self.spin = [20.0, 130.0, 250.0]
        self.press = [1.0, 1.0]       # yuqoridagi shar pastkisiga tushirgan soya
        self.marks = 0.6              # sharlardagi notekisliklar kuchi
        self.arms = [True, True]      # chap va o'ng shox qo'l
        self.lift = [30.0, 24.0]
        self.eyes = [True, True]
        self.smile = [True] * 5
        self.buttons = [True] * 3
        self.nose = self.scarf = self.hat = True
        self.outfit = OUTFITS[0]
        self.side = 1                 # burni qaysi tomonga qaragan
        self.blush = 1.0              # yonoq qizilligi: tayyor bo'lganda paydo bo'ladi
        self.tilt = 0.0               # bosh egilishi
        self.blink = 1.0
        self.happy = False
        self.sway = 0.0
        self.melt = 0.0
        self.tip = 0.0                # qalpog'ini ko'tarib salomlashishi

    def strip(self):
        """Hali boshlanmagan qor bola."""
        self.balls, self.melt, self.blush, self.happy, self.tilt = 0, 0.0, 0.0, False, 0.0
        self.tip = 0.0
        self.squash, self.press = [1.0, 1.0, 1.0], [0.0, 0.0]
        self.arms, self.lift, self.eyes = [False, False], [-18.0, -18.0], [False, False]
        self.smile, self.buttons = [False] * 5, [False] * 3
        self.nose = self.scarf = self.hat = False

    def whole(self):
        """Hamma bo'lagi joyidami."""
        return (self.balls == 3 and self.nose and self.scarf and self.hat
                and all(self.arms + self.eyes + self.smile + self.buttons))

    def split(self):
        """Eng ustki sharni bezaklari bilan ajratib oladi. -> uning holati (bezaksiz bo'lsa None)"""
        slot, top = self.balls - 1, SnowmanLook()
        top.strip()
        top.outfit, top.side, top.marks, top.balls = self.outfit, self.side, self.marks, 3
        _move(self, top, slot)
        self.balls = slot
        if slot:
            self.press[slot - 1] = 0.0
        self.happy, self.tilt, self.tip = False, 0.0, 0.0
        bare = not (top.nose or top.scarf or top.hat or any(top.arms + top.eyes + top.smile + top.buttons))
        return None if bare else top

    def join(self, slot, look):
        """Ajratilgan sharning bezaklarini qaytaradi."""
        _move(look, self, slot)


def _move(a, b, slot):
    """`slot` shariga tegishli bezaklar a dan b ga o'tadi."""
    if slot == 2:
        for name, empty in (("eyes", [False] * 2), ("smile", [False] * 5), ("nose", False), ("hat", False),
                            ("blush", 0.0)):
            setattr(b, name, getattr(a, name))
            setattr(a, name, empty)
    elif slot == 1:
        for name, empty in (("arms", [False] * 2), ("lift", [-18.0] * 2), ("scarf", False)):
            setattr(b, name, getattr(a, name))
            setattr(a, name, empty)
    mine = (2,) if slot == 0 else (0, 1) if slot == 1 else ()
    for i in mine:
        b.buttons[i], a.buttons[i] = a.buttons[i], False


def piece(p, slot, s):
    """Qor boladan ajratilgan shar, bezaklari bilan. (0, 0) - shar markazi."""
    p.translate(0, -(Y_BASE, Y_MID, Y_HEAD)[slot])
    if slot == 2:
        _head(p, s)
        return
    if slot == 1:
        for i, side in enumerate((-1, 1)):
            if s.arms[i]:
                twig_arm(p, side * ARM_X, ARM_Y, side, s.lift[i])
    snowball(p, 0, (Y_BASE, Y_MID)[slot], (R_BASE, R_MID)[slot], s.spin[slot], s.squash[slot], s.marks)
    _buttons(p, s.buttons)
    if s.scarf:
        _scarf_back(p, 0, NECK, s.outfit, s.sway)
        _scarf_front(p, 0, NECK, s.outfit, s.sway)


def snowman(p, s):
    out = s.outfit
    p.save()
    if s.melt:                                          # cho'kib, qorga singib ketadi
        p.translate(0, 58 * s.melt ** 2)
        p.scale(1 + 0.2 * s.melt, 1 - 0.55 * s.melt)
    if s.balls >= 2:                                    # qo'llar o'rta shar orqasidan
        for i, side in enumerate((-1, 1)):
            if s.arms[i]:
                twig_arm(p, side * ARM_X, ARM_Y, side, s.lift[i])
    if s.balls >= 1:
        snowball(p, 0, Y_BASE, R_BASE, s.spin[0], s.squash[0], s.marks)
    if s.balls >= 1 and s.press[0] > 0.02:              # yaqinlashgan sharning soyasi
        _contact(p, Y_BASE, R_BASE, Y_MID + R_MID * 0.86, R_MID * 0.95, s.press[0])
    if s.balls >= 2:
        snowball(p, 0, Y_MID, R_MID, s.spin[1], s.squash[1], s.marks)
        if s.press[1] > 0.02:
            _contact(p, Y_MID, R_MID, Y_HEAD + R_HEAD * 0.86, R_HEAD * 0.98, s.press[1])
    _buttons(p, s.buttons)
    if s.balls == 2 and s.scarf:                        # boshi olingan, sharfi qolgan
        _scarf_back(p, 0, NECK, out, s.sway)
        _scarf_front(p, 0, NECK, out, s.sway)
    if s.balls >= 3:
        if s.scarf:
            _scarf_back(p, 0, NECK, out, s.sway)
        p.save()
        p.translate(0, NECK)
        p.rotate(s.tilt)
        p.translate(0, -NECK)
        _head(p, s)
        p.restore()
        if s.scarf:
            _scarf_front(p, 0, NECK, out, s.sway)
    p.restore()


def _head(p, s):
    snowball(p, 0, Y_HEAD, R_HEAD, s.spin[2], s.squash[2], s.marks * 0.6)
    _face(p, s)
    if s.hat:
        p.save()
        p.translate(3.0 * s.tip, HAT_Y - 9.0 * s.tip)
        p.rotate(-6 + 20 * s.tip)
        _hat(p, s.outfit)
        p.restore()


def _buttons(p, on):
    if any(on):
        part(p, ("buttons", *on), -3, Y_MID - 1, 8, Y_BASE - Y_MID - 5, lambda q: _paint_buttons(q, on))


def _paint_buttons(p, on):
    p.setPen(Qt.NoPen)
    for shown, (x, y, r) in zip(on, BUTTONS):
        if shown:
            p.setBrush(QColor(92, 116, 158, 90))
            p.drawEllipse(QPointF(x + 0.3, y + 0.8), r * 1.1, r)
            _coal(p, x, y, r)


def _scarf_back(p, x, y, out, sway):
    scarf_tail(p, x + 4.6, y + 4.2, 12.5, -16 + sway * 0.7, out["main"], out["trim"], 1.4)


def _scarf_front(p, x, y, out, sway, cast=True):
    scarf_wrap(p, y, 11.6, out["main"], out["trim"], cast)
    scarf_tail(p, x + 6.8, y + 3.6, 17.5, -5 + sway, out["main"], out["trim"], cast=cast)


def _hat(p, out):
    """Bosh kiyim. (0, 0) - soyaboni yoki qaytarmasining o'rtasi."""
    if out["hat"] == "beanie":
        p.translate(0, -R_HEAD * 0.27)
        beanie(p, 12.6, 14.5, out["main"], out["trim"], 1.2)
    else:
        p.translate(0, -2.2)
        top_hat(p, 9.4, 15.5, out["main"])


def _face(p, s):
    if s.blush > 0:
        p.save()
        p.setOpacity(p.opacity() * s.blush)
        part(p, "blush", -12, Y_HEAD, 26, 9, _blush)
        p.restore()
    if s.nose or any(s.eyes) or any(s.smile):
        blink = round(s.blink * 8) / 8
        eyes, smile, nose, side, happy = tuple(s.eyes), tuple(s.smile), s.nose, s.side, s.happy
        part(p, ("face", eyes, smile, nose, side, happy, blink), -14, Y_HEAD - 6, 28, 20,
             lambda q: _paint_face(q, eyes, smile, nose, side, happy, blink))


def _blush(p):
    p.setPen(Qt.NoPen)
    for side in (-1, 1):
        x, y = 0.6 + side * 8.2, Y_HEAD + 4.2
        g = QRadialGradient(x, y, 3.6)
        g.setColorAt(0, QColor(242, 122, 124, 120))
        g.setColorAt(1, QColor(242, 122, 124, 0))
        p.setBrush(g)
        p.drawEllipse(QPointF(x, y), 3.6, 2.6)


def _paint_face(p, eyes, smile, nose, side, happy, blink):
    for on, (x, y) in zip(eyes, EYES):
        if on and happy:
            _happy_eye(p, x, y + 0.1, 2.1)
        elif on:
            _eye(p, x, y, 2.15, blink)
    for on, (x, y) in zip(smile, SMILE):
        if on:
            _coal(p, x, y, 0.9)
    if nose:
        p.translate(*NOSE)
        p.scale(side, 1)
        p.rotate(9)
        _carrot(p, 11.0, True)


# ------------------------------------------------------------------ pingvincha
NAVY = QColor("#3F5279")
HAT, SCARF = QColor("#EDAF38"), QColor("#D8444C")
TOP = 50.0                            # bo'yi: ko'targan shari shu balandlikda turadi


class Pose:
    """Chizish uchun pingvinchaning holati."""

    def __init__(self):
        self.look = 0.0               # -1 chapga .. 1 o'ngga
        self.look_y = 0.0
        self.lean = 0.0               # gradus
        self.squash = 1.0             # < 1 cho'kkan, > 1 cho'zilgan
        self.step = 0.0               # qadam fazasi
        self.stride = 0.0             # 0 turibdi, 1 yuryapti
        self.hands = [(-20.5, -11.0), (20.5, -11.0)]      # qanotchalarining uchi
        self.front = [0.0, 0.0]       # qanot gavda oldida (1) yoki ortida (0)
        self.blink = 1.0
        self.happy = False
        self.flop = 0.0               # popuk tebranishi
        self.snow = 0.0               # qalpog'iga qo'ngan qor
        self.dangle = 0.0             # 1: havoda, oyoqlari osilib turibdi
        self.kick = 0.0               # osilgan oyoqlarning tebranishi (faza)
        self.open = 0.0               # tumshug'i ochiq
        self.wide = 0.0               # hayratdan kattalashgan ko'zlar
        self.dizzy = False            # boshi aylangan
        self.spin = 0.0               # o'z o'qi atrofida aylanishi (radian)


def _egg():
    path = QPainterPath(QPointF(0, -2))
    path.cubicTo(11.6, -2, 17.8, -7.5, 17.8, -15.5)
    path.cubicTo(17.8, -23.5, 14.7, -26, 14.1, -31.5)
    path.cubicTo(13.3, -39.6, 7.4, -43, 0, -43)
    path.cubicTo(-7.4, -43, -13.3, -39.6, -14.1, -31.5)
    path.cubicTo(-14.7, -26, -17.8, -23.5, -17.8, -15.5)
    path.cubicTo(-17.8, -7.5, -11.6, -2, 0, -2)
    path.closeSubpath()
    return path


def stance(s):
    """Gavdaning (egilishi, ko'tarilishi): pingvinlardek chayqalib yuradi."""
    walk = math.sin(s.step) * s.stride
    return s.lean + walk * 4.2, abs(walk) * 1.3


def penguin_wings(p, s):
    """Gavda oldidagi qanotlar: ushlab turgan narsasining ustidan chiziladi."""
    tilt, bob = stance(s)
    p.save()
    p.scale(1 + (1 - s.squash) * 0.7, s.squash)
    p.rotate(tilt)
    p.translate(0, -bob)
    for i in (0, 1):
        if s.front[i] > 0.02:
            p.save()
            p.setOpacity(p.opacity() * s.front[i])
            _flipper(p, i, s.hands[i], False)
            p.restore()
    p.restore()


def penguin(p, s):
    """Pingvincha (oldidagi qanotlarisiz: ular `penguin_wings` bilan chiziladi)."""
    tilt, bob = stance(s)
    turn, look_y = max(-1.0, min(1.0, s.look)), round(s.look_y * 3) / 3
    spin = round(s.spin * 8) / 8                                 # aylanganda yuzi chetga siljib, orqasi ko'rinadi
    front, shift = math.cos(spin), 15 * math.sin(spin)
    p.save()
    p.scale(1 + (1 - s.squash) * 0.7, s.squash)
    p.save()
    p.rotate(tilt)
    p.translate(0, -bob)

    back = max(-1.0, min(1.0, turn + shift / 15))
    if abs(back) > 0.02:
        p.save()
        p.scale(back, 1)
        part(p, "rump", -21, -12, 13, 10, _rump)
        p.restore()
    for i in (0, 1):
        _flipper(p, i, s.hands[i], True)
    facing = round(turn * 12) / 12
    part(p, ("body", facing, look_y, front, shift), -19, -44, 38, 43,
         lambda q: _body(q, facing, look_y, front, shift))
    if front > 0.08:
        p.save()
        p.translate(shift, 0)
        p.scale(front, 1)
        p.translate(turn * 4.6, -30.4 + s.look_y * 1.3)
        _penguin_face(p, s, turn)
        p.restore()

    p.save()                                             # sharf
    p.translate(turn * 0.6, -20.8)
    p.scale(1, 0.72)
    scarf_wrap(p, 0, 15.0, SCARF, CREAM)
    p.restore()
    if front > -0.1:
        scarf_tail(p, (6.8 - 7.0 * max(0.0, turn)) * front + shift, -16.6, 10.5,
                   s.flop * 5 - s.lean * 0.8, SCARF, CREAM)

    p.save()                                             # qalpoq
    p.translate(-turn * 0.7, -37.0)
    p.rotate(-4 + turn * 3)
    beanie(p, 13.0, 12.0, HAT, CREAM, s.flop * 0.85)
    if s.snow > 0.05:
        p.translate(s.flop * 0.85 - 0.3, -17.6)
        p.scale(s.snow, s.snow)
        part(p, "snowcap", -5, -3, 10, 6, _snowcap)
    p.restore()

    p.restore()

    for side in (-1, 1):                                 # panjalari
        phase = s.step + (0 if side < 0 else math.pi)
        lift = max(0.0, math.sin(phase)) * 3.0 * s.stride
        swing = math.cos(phase) * 2.8 * s.stride * (1 if turn >= 0 else -1)
        x, y = side * 6.9 + turn * 1.8 + swing, -lift
        p.save()
        if s.dangle > 0.02:                              # havoda: oyoqlari osilib, qimirlab turadi
            kick = math.sin(s.kick + (0 if side < 0 else math.pi))
            x -= side * 0.9 * s.dangle
            y += (4.6 + 1.9 * kick) * s.dangle
            _leg(p, side * 6.0 + turn * 1.8, min(-2.6, y - 3), x, y - 2.4)
            p.translate(x, y - 2)
            p.rotate((side * 13 + kick * 15) * s.dangle)
            p.translate(0, 2)
        else:
            p.translate(x, y)
        toes = round(turn * 6) / 6
        part(p, ("foot", toes), -7, -6, 14, 8, lambda q: _foot(q, toes))
        p.restore()
    p.restore()


def _rump(p):
    """Dumchasi."""
    tail = QPainterPath(QPointF(-11, -10.5))
    tail.quadTo(-17.5, -9, -19.6, -5.4)
    tail.quadTo(-16, -3.4, -10, -3.4)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2B395A"))
    p.drawPath(tail)


def _snowcap(p):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 240))
    p.drawEllipse(QPointF(0, 0), 3.8, 1.8)


def _body(p, turn, look_y, front, shift):
    """Gavdasi: qaragan tomoniga qarab oq qismi suriladi."""
    body = _egg()
    g = QRadialGradient(-7, -35, 46)
    for pos, c in ((0, "#7F96C2"), (0.3, "#4E638F"), (0.68, "#33436A"), (1, "#202B47")):
        g.setColorAt(pos, QColor(c))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawPath(body)

    fx, fy, belly = turn * 4.6, look_y * 1.3, turn * 3.0
    p.setClipPath(body, Qt.IntersectClip)
    white = QPainterPath()
    white.setFillRule(Qt.WindingFill)
    for side in (-1, 1):
        white.addEllipse(QPointF(fx + side * 5.4, -30.4 + fy), 6.9, 7.2)
    white.addEllipse(QPointF(fx * 0.9, -25.4 + fy * 0.6), 10.6, 6.6)
    white.addEllipse(QPointF(belly, -12.6), 12.9, 12.4)
    g = QLinearGradient(-6, -38, 7, 0)
    for pos, c in ((0, "#FFFFFF"), (0.55, "#F7FAFF"), (0.8, "#DFE9F8"), (1, "#B9CBE6")):
        g.setColorAt(pos, QColor(c))
    p.setBrush(g)
    if front > 0.03:
        p.save()
        p.translate(shift, 0)
        p.scale(front, 1)
        p.drawPath(white)
        p.restore()
    g = QLinearGradient(0, -40, 0, -29)                  # qalpoq soyasi
    g.setColorAt(0, QColor(30, 42, 76, 130))
    g.setColorAt(1, QColor(30, 42, 76, 0))
    p.setBrush(g)
    p.drawRect(QRectF(-20, -44, 40, 15))
    p.setBrush(Qt.NoBrush)                               # yorug' qirra: qora fonda ham ajraladi
    p.setPen(_stroke(QColor(196, 214, 246, 150), 1.1))
    p.drawPath(body.translated(0.75, 0.6))
    p.setPen(_stroke(QColor(168, 192, 232, 70), 1.0))
    p.drawPath(body.translated(-0.7, -0.5))


def _penguin_face(p, s, turn):
    """Yonoqlar, ko'zlar va tumshuq. (0, 0) - ikki ko'zining o'rtasi."""
    part(p, "cheeks", -13, 2, 26, 8, _cheeks)
    if s.dizzy:
        for side in (-1, 1):
            p.save()
            p.translate(side * 5.3, 0)
            p.rotate(math.degrees(s.kick * side))
            part(p, "spiral", -4, -4, 8, 8, _spiral)
            p.restore()
    else:
        happy, blink, wide = s.happy, round(s.blink * 8) / 8, round(s.wide * 6) / 6
        key = ("eyes", "happy") if happy else ("eyes", blink, wide)
        part(p, key, -10, -5, 20, 10, lambda q: _eyes(q, happy, blink, wide))
    side, gape = round(turn * 8) / 8, round(s.open * 6) / 6
    p.save()
    p.translate((turn - side) * 2.6, 0)
    part(p, ("beak", side, gape), -9, 1, 18, 12, lambda q: _beak(q, side, gape))
    p.restore()


def _cheeks(p):
    p.setPen(Qt.NoPen)
    for side in (-1, 1):
        g = QRadialGradient(side * 8.9, 5.6, 3.1)
        g.setColorAt(0, QColor(255, 122, 130, 150))
        g.setColorAt(1, QColor(255, 122, 130, 0))
        p.setBrush(g)
        p.drawEllipse(QPointF(side * 8.9, 5.6), 3.1, 2.3)


def _eyes(p, happy, blink, wide):
    for side in (-1, 1):
        if happy:
            _happy_eye(p, side * 5.3, 0.2, 2.4)
        else:
            _eye(p, side * 5.3, 0, 2.5 * (1 + 0.24 * wide), blink)


def _beak(p, turn, gape):
    left = turn * 1.8 - 3.7 + min(0.0, turn) * 2.4
    right = turn * 1.8 + 3.7 + max(0.0, turn) * 2.4
    mid, by = (left + right) / 2 + turn * 0.8, 4.1
    gap = 3.4 * gape
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(96, 112, 150, 70))
    shade = QPainterPath(QPointF(left, by))
    shade.quadTo(mid, by - 3.6, right, by)
    shade.quadTo(mid, by + 4.6 + gap * 2, left, by)
    p.drawPath(shade.translated(0.3, 1.0))
    g = QLinearGradient(0, by - 2, 0, by + 2.6 + gap)
    g.setColorAt(0, QColor("#FFC65C"))
    g.setColorAt(0.5, QColor("#F99B2F"))
    g.setColorAt(1, QColor("#DD6F16"))
    if gap > 0.15:                                       # pastki tumshug'i va og'zining ichi
        low = QPainterPath(QPointF(left + 0.5, by))
        low.quadTo(mid, by + 4.4 + gap * 2, right - 0.5, by)
        low.closeSubpath()
        p.setBrush(QColor("#DB6D15"))
        p.drawPath(low)
        mouth = QPainterPath(QPointF(left + 0.9, by))
        mouth.quadTo(mid, by + 1.6 + gap * 2, right - 0.9, by)
        mouth.closeSubpath()
        p.setBrush(QColor("#8C2B33"))
        p.drawPath(mouth)
    beak = QPainterPath(QPointF(left, by))
    beak.quadTo(mid, by - 3.6, right, by)
    beak.quadTo(mid, by + 4.6 - 3.2 * min(1.0, gape * 2), left, by)
    p.setBrush(g)
    p.drawPath(beak)
    if gap < 0.6:
        p.setBrush(Qt.NoBrush)
        p.setPen(_stroke(QColor(140, 62, 10, 150), 0.55))
        smile = QPainterPath(QPointF(left + 0.6, by + 0.1))
        smile.quadTo(mid, by + 1.7, right - 0.6, by + 0.1)
        p.drawPath(smile)


def _leg(p, x0, y0, x1, y1):
    """Havoda osilib turgan oyog'i."""
    long = round(math.hypot(x1 - x0, y1 - y0) * 2) / 2
    p.save()
    p.translate(x0, y0)
    p.rotate(math.degrees(math.atan2(y1 - y0, x1 - x0)))
    part(p, ("leg", long), -2, -2, long + 4, 4, lambda q: _paint_leg(q, long))
    p.restore()


def _paint_leg(p, long):
    p.setPen(_stroke(QColor("#E5841F"), 3.0))
    p.drawLine(QLineF(0, 0, long, 0))


def _foot(p, turn):
    web = QPainterPath(QPointF(-3.4, -3.9))
    web.cubicTo(-5.6, -3.0, -6.2, -0.4, -5.2 + turn * 0.8, 0.1)
    web.quadTo(-3.6, 1.0, -2.2 + turn * 0.6, 0.0)
    web.quadTo(0 + turn * 0.6, 1.4, 2.2 + turn * 0.6, 0.0)
    web.quadTo(3.6, 1.0, 5.2 + turn * 0.8, 0.1)
    web.cubicTo(6.2, -0.4, 5.6, -3.0, 3.4, -3.9)
    web.quadTo(0, -4.9, -3.4, -3.9)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(70, 92, 140, 70))
    p.drawPath(web.translated(0.2, 0.7))
    g = QLinearGradient(0, -4.6, 0, 0.8)
    g.setColorAt(0, QColor("#FFC157"))
    g.setColorAt(0.6, QColor("#F6952B"))
    g.setColorAt(1, QColor("#D96C14"))
    p.setBrush(g)
    p.drawPath(web)


def _flipper(p, which, hand, behind):
    """Qanotcha: yelkadan `hand` tomonga cho'ziladi."""
    side = -1 if which == 0 else 1
    t = max(0.0, min(1.0, 0.5 - side * hand[0] / 16))
    cross = t * t * (3 - 2 * t)                          # gavdaning narigi tomoniga uzatilgan
    sx, sy = side * (13.4 - 21.4 * cross), -22.6
    dx, dy = hand[0] - sx, hand[1] - sy
    ln = max(9.0, min(28.0, math.hypot(dx, dy)))
    ang = math.atan2(dy, dx)
    p.save()
    p.translate(sx, sy)
    p.rotate(math.degrees(ang))
    up = 1 if math.cos(ang) >= 0 else -1                 # yorug' tomoni doim tepada
    size = round(ln / 3) * 3
    p.scale(ln / size, up)
    part(p, ("wing", behind, size), -5, -6, size + 7, 12, lambda q: _wing(q, size, behind))
    p.restore()


def _wing(p, ln, behind):
    wing = QPainterPath(QPointF(-2.6, -3.1))
    wing.cubicTo(ln * 0.32, -4.7, ln * 0.86, -4.0, ln + 1.0, 0.4)
    wing.cubicTo(ln * 0.84, 3.3, ln * 0.36, 3.7, -2.6, 3.1)
    wing.cubicTo(-4.7, 1.6, -4.7, -1.6, -2.6, -3.1)
    p.setPen(Qt.NoPen)
    if not behind:
        p.setBrush(QColor(16, 24, 46, 60))
        p.drawPath(wing.translated(0.3, 1.2))
    g = QLinearGradient(0, -4.4, 0, 3.8)
    shade = 108 if behind else 100
    g.setColorAt(0, QColor("#8AA1CC").darker(shade))
    g.setColorAt(0.32, QColor("#51668F").darker(shade))
    g.setColorAt(1, QColor("#26334F").darker(shade))
    p.setBrush(g)
    p.drawPath(wing)
    p.setBrush(Qt.NoBrush)
    p.setPen(_stroke(QColor(190, 209, 243, 90 if behind else 110), 0.7))
    p.drawPath(wing)


# ------------------------------------------------------------------ havodagi buyumlar
GRIP = 13.0                                              # shoxni ildizidan shuncha narida ushlaydi
HAT_DEEP = {"top": 19.8, "beanie": 21.0}                 # to'nkarilgan qalpoq balandligi


def item(p, kind, outfit, side=1, angle=0.0, sway=0.0, inside=()):
    """Pingvincha qanotidagi buyum. O'lchami va joyi qor boladagi bilan bir xil,
    shuning uchun qo'yilgan paytda sakrab ketmaydi."""
    if kind == "coal":
        coal(p, 0, 0, 1.9)
    elif kind == "nose":
        p.scale(side, 1)
        p.rotate(angle)
        carrot(p, 0, 0, cast=False)
    elif kind == "scarf":
        _scarf_back(p, 0, 0, outfit, sway)
        _scarf_front(p, 0, 0, outfit, sway, False)
    elif kind == "twig":                                 # (0, 0) - qanot ushlagan joyi
        a = math.radians(angle)
        twig_arm(p, -side * GRIP * math.cos(a), GRIP * math.sin(a), side, angle)
    elif kind == "hat":                                  # to'nkarilgani - bezaklar savatchasi
        if "scarf" in inside:
            part(p, ("folded", outfit["main"].rgb()), -8, -7, 13, 9, lambda q: _folded(q, outfit))
        if "nose" in inside:
            p.save()
            p.translate(4.6, 0.6)
            p.rotate(-72)
            carrot(p, 0, 0, 9.5, 0, cast=False)
            p.restore()
        p.rotate(angle)
        _hat(p, outfit)


def _folded(p, outfit):
    """Qalpoq ichida yig'ilib turgan sharf."""
    p.setPen(Qt.NoPen)
    for x, y, r, c in ((-3.6, -1.6, 3.6, outfit["main"].darker(118)),
                       (0.2, -2.6, 3.9, outfit["main"]), (-1.6, -4.0, 1.5, outfit["trim"])):
        p.setBrush(c)
        p.drawEllipse(QPointF(x, y), r, r * 0.9)


# ------------------------------------------------------------------ mayda zarralar
def bit(p, name, x, y, size, alpha=1.0, color=None, turn=0.0):
    """Bitta zarra: "puff", "clod", "mist", "heart", "note", "spark"."""
    p.save()
    p.translate(x, y)
    p.rotate(turn)
    p.scale(size / 10, size / 10)
    p.setOpacity(p.opacity() * max(0.0, min(1.0, alpha)))
    part(p, (name, color and QColor(color).rgb()), -17, -17, 34, 34, lambda q: _BITS[name](q, color))
    p.restore()


def zed(p, x, y, r, alpha):
    """Uxlayotganda chiqadigan "z" harfi."""
    r = round(r * 2) / 2
    p.save()
    p.translate(x, y)
    p.setOpacity(p.opacity() * alpha)
    part(p, ("zed", r), -r - 2, -r - 2, r * 2 + 4, r * 2 + 4, lambda q: _zed(q, r))
    p.restore()


def _zed(p, r):
    for color, w in ((QColor(40, 58, 92, 120), 2.6), (QColor(236, 243, 255, 240), 1.35)):
        p.setPen(_stroke(color, w))
        p.drawPolyline([QPointF(-r, -r), QPointF(r, -r), QPointF(-r, r), QPointF(r, r)])


def _soft(p, *stops):
    g = QRadialGradient(0, 0, 10)
    for at, color in stops:
        g.setColorAt(at, color)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), 10, 10)


def _puff(p, _):
    _soft(p, (0, QColor(255, 255, 255, 235)), (0.6, QColor(240, 246, 255, 164)), (1, QColor(214, 226, 245, 0)))


def _mist(p, _):
    _soft(p, (0, QColor(255, 255, 255, 120)), (1, QColor(255, 255, 255, 0)))


def _clod(p, _):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#C3D3EC"))
    p.drawEllipse(QPointF(0, 0), 10, 10)
    p.setBrush(QColor("#FFFFFF"))
    p.drawEllipse(QPointF(-1.2, -2.0), 8.4, 7.8)


def _heart(p, color):
    path = QPainterPath(QPointF(0, 9.5))
    path.cubicTo(-15, -1.5, -7.5, -11.5, 0, -3.5)
    path.cubicTo(7.5, -11.5, 15, -1.5, 0, 9.5)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPath(path)


def _note(p, color):
    """Musiqa notasi: raqsga tushganda."""
    p.setPen(_stroke(color, 3.0))
    p.setBrush(Qt.NoBrush)
    stem = QPainterPath(QPointF(4.2, 6.2))
    stem.lineTo(4.2, -10)
    stem.quadTo(6.2, -4.5, 11.5, -3.5)
    p.drawPath(stem)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.translate(0, 6.8)
    p.rotate(-20)
    p.drawEllipse(QPointF(0, 0), 5.2, 3.8)


def _spark(p, color):
    """To'rt qirrali yaltiroq yulduzcha."""
    pts = []
    for i in range(8):
        a, r = math.radians(i * 45), 10 if i % 2 == 0 else 2.6
        pts.append(QPointF(math.cos(a) * r, math.sin(a) * r))
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPolygon(QPolygonF(pts))


_BITS = {"puff": _puff, "mist": _mist, "clod": _clod, "heart": _heart, "note": _note, "spark": _spark}
