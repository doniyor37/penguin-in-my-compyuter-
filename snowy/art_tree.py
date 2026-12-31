"""Archa: ignabarglari bittalab chizilgan qorli archa, o'yinchoqlar, chiroqlar, yulduz.

Archa bir marta katta o'lchamda chiziladi va kichraytiriladi, shuning uchun
ekranda silliq ko'rinadi va har kadrda qayta hisoblanmaydi.
Koordinatalar: (0, 0) - tanasi yerga tekkan joy, y yuqoriga qarab manfiy.
"""
import math
import random
import zlib
from pathlib import Path

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPolygonF, QRadialGradient)

TREE_H = 150           # uchigacha balandlik
BOX_W, BOX_H = 152, 188      # 4 ga karrali: har qanday masshtabda piksellarga aniq tushadi
ORIGIN_X, ORIGIN_Y = BOX_W / 2, BOX_H - 8
WHORLS = 16
REACH = 57             # eng pastki shoxlar uzunligi
SEED = 34
DEPTH = 0.19           # old va orqa shoxlar orasidagi farq (yuqoridan qarash)
HALO = 2.7             # yulduz nuri yulduzning o'zidan necha barobar katta
SNOW = (0.0, 0.3, 0.6, 0.9)      # tayyor turadigan rasmlar: qor qancha


def _mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


_RAMP = [(0.00, (6, 24, 21)), (0.32, (14, 52, 41)), (0.62, (33, 91, 66)),
         (0.86, (78, 138, 102)), (1.00, (132, 180, 146))]


def _green(v):
    v = max(0.0, min(1.0, v))
    for (p0, c0), (p1, c1) in zip(_RAMP, _RAMP[1:]):
        if v <= p1:
            return _mix(c0, c1, (v - p0) / (p1 - p0))
    return _RAMP[-1][1]


def whorl_y(f):
    return -31 - (TREE_H - 39) * f ** 0.94


def whorl_len(f):
    return REACH * (1 - f) ** 0.86 + 4.5


def whorl_droop(f):
    return 0.33 - 0.84 * f ** 1.5


def _whorl(i):
    """i-halqaning (balandlik ulushi, y, shox uzunligi, egilishi)."""
    f = i / (WHORLS - 1)
    y = whorl_y(f)
    length = whorl_len(f)
    droop = whorl_droop(f)
    return f, y, length, droop


def _point(y, length, droop, az, t):
    r = length * t
    fall = droop * length * t ** 1.5 - 0.13 * length * t ** 4
    return QPointF(r * math.cos(az), y + fall + math.sin(az) * r * DEPTH)


def render_tree(scale, snow, supersample=3):
    """Archani chizadi. snow: 0 (yalang'och) .. 1 (qalin qor)."""
    k = scale * supersample
    img = QImage(round(BOX_W * k), round(BOX_H * k), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(k, k)
    p.translate(ORIGIN_X, ORIGIN_Y)
    rnd = random.Random(SEED)
    srnd = random.Random(SEED + 1)      # qor alohida: archa shakli qor bilan o'zgarmaydi

    # tanasi
    trunk = QPainterPath()
    trunk.moveTo(-4.6, 4)
    trunk.cubicTo(-3.9, -8, -3.2, -30, -1.4, -TREE_H + 14)
    trunk.lineTo(1.4, -TREE_H + 14)
    trunk.cubicTo(3.2, -30, 3.9, -8, 4.8, 4)
    trunk.closeSubpath()
    g = QLinearGradient(-5, 0, 5, 0)
    g.setColorAt(0, QColor(126, 88, 60))
    g.setColorAt(0.45, QColor(92, 61, 41))
    g.setColorAt(1, QColor(48, 31, 23))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawPath(trunk)

    # ichki qorong'ilik: shoxlar orasidan orqa ko'rinib qolmasin
    core = QPainterPath()
    core.moveTo(0, -TREE_H + 10)
    core.cubicTo(-12, -TREE_H * 0.62, -26, -TREE_H * 0.36, -34, -25)
    core.quadTo(0, -13, 34, -25)
    core.cubicTo(26, -TREE_H * 0.36, 12, -TREE_H * 0.62, 0, -TREE_H + 10)
    p.setBrush(QColor(8, 28, 22))
    p.drawPath(core)

    for i in range(WHORLS):
        f, y, length, droop = _whorl(i)
        n = max(6, round(17 - 9 * f))
        shift = rnd.uniform(0, math.tau)
        azs = [shift + math.tau * j / n + rnd.uniform(-0.12, 0.12) for j in range(n)]
        azs.sort(key=math.sin)                       # orqadagilar birinchi
        snowy = []
        for az in azs:
            ln = length * rnd.uniform(0.9, 1.06)
            depth = math.sin(az)
            snowy.append(_branch(p, rnd, srnd, f, y + rnd.uniform(-1.5, 1.5), ln,
                                 droop, az, depth, snow))
        if i + 1 < WHORLS:                           # yuqori yarus pastkisiga soya soladi
            _shade(p, *_whorl(i + 1)[1:])
        for item in snowy:                           # qor soyadan keyin: oppoq qoladi
            if item:
                _paint_pads(p, *item)

    # uchi
    lines = []
    for j in range(46):
        t = j / 45
        yy = -TREE_H + 12 - 13 * t
        for s in (-1, 1):
            a = math.radians(-90 + s * rnd.uniform(22, 46))
            nl = 4.2 * (1 - 0.55 * t)
            lines.append(QLineF(0, yy, math.cos(a) * nl, yy + math.sin(a) * nl))
    p.setPen(QPen(QColor(*map(int, _green(0.62))), 0.55, Qt.SolidLine, Qt.RoundCap))
    p.drawLines(lines)

    for x, yb, r, color in ornaments():
        _bauble(p, x, yb, r, QColor(color))
    p.end()
    return img.scaled(round(BOX_W * scale), round(BOX_H * scale),
                      Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def _shade(p, y, length, droop):
    sh = QRadialGradient(0, 0, 1)
    sh.setColorAt(0, QColor(3, 16, 15, 185))
    sh.setColorAt(0.7, QColor(3, 16, 15, 125))
    sh.setColorAt(1, QColor(3, 16, 15, 0))
    p.save()
    p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
    p.translate(0, y + droop * length * 0.75 + length * 0.12)
    p.scale(length * 0.96, length * 0.27 + 3)
    p.setPen(Qt.NoPen)
    p.setBrush(sh)
    p.drawEllipse(QPointF(0, 0), 1, 1)
    p.restore()


def _branch(p, rnd, srnd, f, y, ln, droop, az, depth, snow):
    buckets = {}
    base = 0.17 + 0.15 * depth - 0.12 * math.cos(az) + 0.07 * f

    def needles(a, b, t0, t1, size):
        dx, dy = b.x() - a.x(), b.y() - a.y()
        dist = math.hypot(dx, dy)
        if dist < 0.5:
            return
        ang = math.atan2(dy, dx)
        steps = max(2, int(dist / 0.95))
        for s in range(steps):
            u = s / steps
            t = t0 + (t1 - t0) * u
            px, py = a.x() + dx * u, a.y() + dy * u
            for side in (-1, 1):
                na = ang + side * math.radians(rnd.uniform(24, 58))
                nl = size * rnd.uniform(0.7, 1.12) * (1 - 0.25 * t)
                v = base + 0.5 * t ** 1.4 + rnd.uniform(-0.1, 0.12)
                if math.sin(na) < 0:                  # tepaga qaragan ignalar yorug'roq
                    v += 0.07
                key = max(0, min(13, int(v * 14)))
                buckets.setdefault(key, []).append(
                    QLineF(px, py, px + math.cos(na) * nl, py + math.sin(na) * nl))

    size = 3.3 + 2.0 * min(1.0, ln / 45)
    pts = [_point(y, ln, droop, az, t / 7) for t in range(8)]
    twigs = []
    count = max(2, int(ln / 7.5))
    for q in range(count):
        t = 0.2 + 0.72 * q / max(1, count - 1)
        root = _point(y, ln, droop, az, t)
        for side in (-1, 1):
            a2 = az + side * math.radians(rnd.uniform(38, 56))
            tl = ln * (1 - 0.72 * t) * rnd.uniform(0.34, 0.46)
            tip = QPointF(root.x() + math.cos(a2) * tl,
                          root.y() + math.sin(a2) * tl * DEPTH + droop * tl * 0.75)
            twigs.append((root, tip, t))
    twigs.sort(key=lambda w: w[1].y())
    for root, tip, t in twigs:
        needles(root, tip, t, min(1.0, t + 0.3), size * 0.86)
    for q in range(7):
        needles(pts[q], pts[q + 1], q / 7, (q + 1) / 7, size)
    for key in sorted(buckets):
        c = _green((key + 0.5) / 14)
        p.setPen(QPen(QColor(int(c[0]), int(c[1]), int(c[2])), 0.6,
                      Qt.SolidLine, Qt.RoundCap))
        p.drawLines(buckets[key])

    # qor: shoxning tashqi yarmida yaxlit do'mboq bo'lib yotadi
    own = random.Random(srnd.random())
    cover = snow * 1.2 - 0.55 * own.random()
    if cover <= 0.06 or depth < -0.7:
        return None
    cover = min(1.0, cover)
    ph1, ph2 = own.uniform(0, 6.28), own.uniform(0, 6.28)
    grow = 0.62 + 0.38 * min(1.0, ln / 34)
    pads = []

    def pad(at, t0, m):
        """at(t) -> nuqta; t0 dan uchigacha bir-biriga ulangan do'mboqlar."""
        a, b = at(t0), at(1.0)
        n = max(2, int(math.hypot(b.x() - a.x(), b.y() - a.y()) / 1.5))
        for q in range(n + 1):
            u = q / n
            pt = at(t0 + (1 - t0) * u)
            bump = 0.72 + 0.2 * math.sin(u * 7 + ph1) + 0.14 * math.sin(u * 15 + ph2)
            taper = min(1.0, 0.45 + u * 2.2) * min(1.0, 0.5 + (1 - u) * 3)
            w = 3.5 * m * grow * bump * taper * (0.62 + 0.45 * cover)
            pads.append((pt.x(), pt.y() - 0.5 - w * 0.22, w, w * (0.5 + 0.12 * cover)))

    pad(lambda t: _point(y, ln, droop, az, t), 1 - 0.55 * cover, 1.0)
    if cover > 0.42 and ln > 14:
        for root, tip, t in twigs[::2]:
            if t > 0.35 and own.random() < cover * 0.62:
                pad(lambda u, r=root, e=tip: QPointF(r.x() + (e.x() - r.x()) * u,
                                                     r.y() + (e.y() - r.y()) * u), 0.45, 0.72)
    return pads, max(0.0, min(1.0, 0.66 + 0.34 * depth - 0.12 * math.cos(az)))


def _paint_pads(p, pads, lit):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(8, 34, 38, 90))
    for x, yy, w, h in pads:
        p.drawEllipse(QPointF(x + 0.3, yy + h * 0.95), w * 0.96, h * 0.9)
    c = _mix((112, 140, 180), (158, 184, 218), lit)
    p.setBrush(QColor(int(c[0]), int(c[1]), int(c[2])))
    for x, yy, w, h in pads:
        p.drawEllipse(QPointF(x + 0.2, yy + h * 0.42), w, h * 0.9)
    c = _mix((205, 219, 239), (255, 255, 255), lit)
    p.setBrush(QColor(int(c[0]), int(c[1]), int(c[2])))
    for x, yy, w, h in pads:
        p.drawEllipse(QPointF(x, yy), w, h)


_ornaments = None


def ornaments():
    """O'yinchoqlar joyi: old tomonda, bir-biridan uzoqroq."""
    global _ornaments
    if _ornaments is None:
        rnd = random.Random(5)
        colors = ["#4F8FCB", "#E8B04A", "#C5343C", "#F3E7D6", "#D65A78", "#C5343C", "#E8B04A"]
        out = []
        for _ in range(900):
            f, y, ln, droop = _whorl(rnd.randint(0, WHORLS - 4))
            az = rnd.uniform(0.12, math.pi - 0.12)
            pt = _point(y, ln, droop, az, rnd.uniform(0.62, 0.9))
            if all(math.hypot(pt.x() - o[0], (pt.y() + 3) - o[1]) > 21 for o in out):
                out.append((pt.x(), pt.y() + 3, 3.7 - 0.9 * f, colors[len(out) % len(colors)]))
        _ornaments = out
    return _ornaments


def _bauble(p, x, y, r, color):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(4, 16, 12, 110))
    p.drawEllipse(QPointF(x + 0.7, y + 1.1), r * 1.08, r * 1.08)
    g = QRadialGradient(x - r * 0.35, y - r * 0.4, r * 1.55)
    g.setColorAt(0, color.lighter(150))
    g.setColorAt(0.4, color)
    g.setColorAt(1, color.darker(210))
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(QColor(232, 206, 140))
    p.drawRect(QRectF(x - 0.8, y - r - 0.9, 1.6, 1.4))
    p.setBrush(QColor(255, 255, 255, 215))
    p.drawEllipse(QPointF(x - r * 0.36, y - r * 0.42), r * 0.24, r * 0.17)


_lights = None


def lights():
    """Chiroqlar joyi: archani spiral bo'ylab o'raydi. (x, y, faza, tezlik, rang)."""
    global _lights
    if _lights is None:
        rnd = random.Random(9)
        out = []
        turns, count = 6.2, 74
        for i in range(count):
            f = 0.02 + 0.9 * i / (count - 1)
            th = math.tau * turns * (f ** 0.9)
            if math.sin(th) < -0.12:
                continue
            y = whorl_y(f)
            r = whorl_len(f) * 0.82
            droop = whorl_droop(f)
            color = "#FFB48C" if len(out) % 4 == 3 else "#FFE0A3"
            out.append((r * math.cos(th), y + droop * r * 0.7 + math.sin(th) * r * DEPTH,
                        rnd.uniform(0, math.tau), rnd.uniform(0.7, 1.7), color))
        _lights = out
    return _lights


def glow_image(scale, color, r=9):
    """Chiroq atrofidagi yumshoq nur."""
    n = round(r * 2 * scale)
    img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    c = QColor(color)
    g = QRadialGradient(n / 2, n / 2, n / 2)
    for pos, alpha in ((0.0, 235), (0.12, 190), (0.26, 92), (0.5, 30), (0.75, 8), (1.0, 0)):
        g.setColorAt(pos, QColor(c.red(), c.green(), c.blue(), alpha))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(0, 0, n, n)
    p.setBrush(QColor(255, 252, 240))
    p.drawEllipse(QPointF(n / 2, n / 2), 1.15 * scale, 1.15 * scale)
    p.end()
    return img


def paint_halo(p, x, y, r):
    """Yulduz atrofidagi nur."""
    p.setPen(Qt.NoPen)
    g = QRadialGradient(x, y, r * HALO)
    g.setColorAt(0, QColor(255, 221, 140, 155))
    g.setColorAt(0.45, QColor(255, 208, 120, 52))
    g.setColorAt(1, QColor(255, 208, 120, 0))
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), r * HALO, r * HALO)


def paint_star(p, x, y, r):
    """Uchidagi qirrali yulduz."""
    p.setPen(Qt.NoPen)
    pts = []
    for i in range(10):
        a = math.radians(-90 + i * 36)
        rr = r if i % 2 == 0 else r * 0.45
        pts.append(QPointF(x + math.cos(a) * rr, y + math.sin(a) * rr))
    p.setBrush(QColor(236, 172, 58))
    p.drawPolygon(QPolygonF(pts))
    for i in range(10):
        a, b = pts[i], pts[(i + 1) % 10]
        mid = math.atan2((a.y() + b.y()) / 2 - y, (a.x() + b.x()) / 2 - x)
        lit = 0.5 - 0.5 * math.cos(mid - math.radians(45))
        # har bir uchning ikki yog'i: biri yorug', biri soyada
        v = 0.25 + 0.55 * lit + (0.2 if i % 2 else 0.0)
        c = _mix((214, 138, 32), (255, 240, 186), v)
        p.setBrush(QColor(int(c[0]), int(c[1]), int(c[2])))
        p.drawPolygon(QPolygonF([QPointF(x, y), a, b]))


def images(scale, cache):
    """Archaning qorli holatlari: paketda tayyor turadi, bo'lmasa bir marta chizilib `cache` papkasida saqlanadi."""
    here = Path(__file__).resolve().parent
    ready = sorted({int(p.name.split("_")[0]) for p in (here / "trees").glob("*_*.png")})
    if ready:                                       # g'alati masshtabda sal kattarog'i olinadi, chizib o'tirilmaydi
        size = next((n for n in ready if n >= round(scale * 100)), ready[-1])
        return [QImage(str(here / "trees" / f"{size}_{round(level * 100)}.png")) for level in SNOW]
    source = Path(__file__)
    key = f"{zlib.crc32(source.read_bytes()):08x}" if source.exists() else "0"
    for old in cache.glob("tree_*.png"):
        if key not in old.name:
            old.unlink(missing_ok=True)
    out = []
    for level in SNOW:
        file = str(cache / f"tree_{key}_{round(scale * 100)}_{round(level * 100)}.png")
        image = QImage(file)
        if image.isNull():
            image = render_tree(scale, level)
            image.save(file)
        out.append(image)
    return out
