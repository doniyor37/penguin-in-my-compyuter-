"""Yig'ilgan qor: yerdagi, oynalar tepasidagi va ekran tepasidagi qor."""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen

COL = 4                 # bitta ustun eni (px)


class Pile:
    """Gorizontal sirt ustidagi qor. Har ustunda bitta balandlik."""

    def __init__(self, width, limit, seed=0):
        self.limit = limit
        self.seed = seed
        self.cols = [0.0] * (int(width // COL) + 2)
        self.caps = self._caps()
        self.base = None            # bo'lsa, qor asta shu shaklga qaytadi
        self.dirty = True

    def _caps(self):
        """Har joyning o'z chegarasi bor: to'lganda ham tekis bo'lib qolmaydi."""
        lumps = dunes(len(self.cols) * COL, self.seed)
        return [self.limit * (0.62 + 0.38 * max(0.0, min(1.0, (v - 6) / 9))) for v in lumps]

    def height(self, x):
        u = x / COL
        i = int(u)
        if u < 0 or i >= len(self.cols) - 1:
            return self.cols[0] if u < 0 else self.cols[-1]
        f = u - i
        return self.cols[i] * (1 - f) + self.cols[i + 1] * f

    def add(self, x, amount, spread=5):
        """Qor qo'nadi. Chegaraga yaqinlashgan sari sekinroq o'sadi."""
        mid = x / COL
        for j in range(max(0, int(mid) - spread), min(len(self.cols), int(mid) + spread + 2)):
            k = (j - mid) / (spread * 0.55)
            room = max(0.0, 1 - self.cols[j] / self.caps[j])
            self.cols[j] += amount * room * math.exp(-k * k)
        self.dirty = True

    def scoop(self, x, half, keep):
        """Shar yumalagan joydan qor olinadi."""
        for j in range(max(0, int((x - half) / COL)), min(len(self.cols), int((x + half) / COL) + 1)):
            k = abs(j * COL - x) / half
            target = self.cols[j] * keep + 1.2
            if target < self.cols[j]:
                self.cols[j] += (target - self.cols[j]) * max(0.0, 1 - k * k)
        self.dirty = True

    def shed(self, part):
        """Qorning bir qismi to'kiladi. Qaytaradi: [(x, balandlik, miqdor)]."""
        out = []
        for j, h in enumerate(self.cols):
            if h > 0.6:
                out.append((j * COL, h, h * part))
                self.cols[j] = h * (1 - part)
        self.dirty = True
        return out

    def resize(self, width):
        n = int(width // COL) + 2
        self.cols = (self.cols + [0.0] * n)[:n]
        self.caps = self._caps()
        self.dirty = True

    def settle(self, dt, melt=0.0):
        """Silliqlanish va sekin erish. Sekundiga bir necha marta chaqiriladi."""
        c, n = self.cols, len(self.cols)
        k = min(0.9, dt * 2.2)
        prev = c[0]
        for j in range(1, n - 1):
            cur = c[j]
            c[j] = max(0.0, cur + ((prev + 2 * cur + c[j + 1]) * 0.25 - cur) * k - melt * dt)
            prev = cur
        c[0], c[-1] = c[1], c[-2]
        if self.base:
            back = min(1.0, dt * 0.035)
            for j in range(n):
                gap = self.base[j] - c[j]
                c[j] += gap * back * (1.0 if gap > 0 else 0.35)

    def round_ends(self):
        """Oyna chetlarida qor yumaloqlanib tugaydi."""
        n = len(self.cols)
        for e in range(min(5, n // 2)):
            lim = self.limit * (e / 5) ** 0.62
            self.cols[e] = min(self.cols[e], lim)
            self.cols[n - 2 - e] = min(self.cols[n - 2 - e], lim)
        self.cols[-1] = 0.0


def dunes(width, seed):
    """Yerdagi qorning tabiiy to'lqinsimon shakli."""
    rnd = random.Random(seed)
    waves = [(rnd.uniform(0.7, 1.3) / span, amp, rnd.uniform(0, math.tau))
             for span, amp in ((95, 2.7), (44, 1.7), (19, 0.8))]
    return [10.5 + sum(a * math.sin(j * COL * f + ph) for f, a, ph in waves)
            for j in range(int(width // COL) + 2)]


def clearing(cols, x, inward):
    """Archa, sovg'alar va qor bola turadigan joy: qor bir tekis va sal balandroq."""
    for j in range(len(cols)):
        u = (j * COL - x) * inward
        k = min(1.0, max(0.0, (u + 150) / 60)) * min(1.0, max(0.0, (178 - u) / 60))
        cols[j] += (13.0 + (cols[j] - 10.5) * 0.18 - cols[j]) * k * k * (3 - 2 * k)


def _curve(points):
    """Nuqtalar orqali silliq chiziq."""
    path = QPainterPath(QPointF(*points[0]))
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        path.quadTo(QPointF(x0, y0), QPointF((x0 + x1) / 2, (y0 + y1) / 2))
    path.lineTo(QPointF(*points[-1]))
    return path


def _closed(line, x0, x1, y):
    body = QPainterPath(line)
    body.lineTo(x1, y)
    body.lineTo(x0, y)
    body.closeSubpath()
    return body


def paint_snow(p, cols, floor, tall, back=False, clip=None, first=0, last=None):
    """Qor qatlami. floor - pastki chiziq, clip - ko'rinadigan bo'laklar [(a, b)],
    first, last - faqat shu ustunlar oralig'i kerak (chizig'i butun qatlamniki bilan bir xil chiqadi)."""
    last = len(cols) if last is None else min(last, len(cols))
    step = 2
    begin, end = max(0, first // step * step - 2 * step), min(len(cols), last + 2 * step)
    pts = [(j * COL, floor - cols[j]) for j in range(begin, end, step)]
    if end == len(cols) and pts[-1][0] < (end - 1) * COL:
        pts.append(((end - 1) * COL, floor - cols[-1]))
    line = _curve(pts)
    body = _closed(line, pts[0][0], pts[-1][0], floor)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    if clip is not None:
        area = QPainterPath()
        for a, b in clip:
            area.addRect(QRectF(a, floor - tall - 6, b - a, tall + 10))
        p.setClipPath(area)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(72, 98, 144, 46), 3.0))        # oq fonda ham ajralib tursin
    p.drawPath(line)
    p.setPen(Qt.NoPen)
    g = QLinearGradient(0, floor - tall, 0, floor)
    if back:
        g.setColorAt(0, QColor("#E3EBF8"))
        g.setColorAt(1, QColor("#C0D0E9"))
    else:
        g.setColorAt(0, QColor("#FFFFFF"))
        g.setColorAt(0.45, QColor("#F5F8FE"))
        g.setColorAt(1, QColor("#CFDDF1"))
    p.setBrush(g)
    p.drawPath(body)
    if not back:
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 235), 1.3))
        p.drawPath(line.translated(0, 0.9))
    p.restore()


class Cornice:
    """To'liq ekranga ochilgan oynaning tepa chetidan osilib turgan qor va sumalaklar."""

    HEIGHT = 26

    def __init__(self, width, seed=3):
        rnd = random.Random(seed)
        n = int(width // COL) + 2
        self.shape = [2.6 + 0.7 * math.sin(j * 0.11) for j in range(n)]
        x = -20.0                                       # pastga osilgan do'mboqlar
        while x < width + 20:
            half, deep = rnd.uniform(20, 62), rnd.uniform(1.6, 5.0)
            for j in range(max(0, int((x - half) / COL)), min(n, int((x + half) / COL) + 1)):
                k = (j * COL - x) / half
                if abs(k) < 1:
                    self.shape[j] = max(self.shape[j], 2.6 + deep * math.sqrt(1 - k * k))
            x += half * rnd.uniform(1.15, 1.9)
        for e in range(9):                              # ekran burchaklarida qalinroq
            self.shape[e] += (9 - e) * 0.6
            self.shape[n - 1 - e] += (9 - e) * 0.6
        self.ice = []                                   # sumalaklar
        x = rnd.uniform(30, 90)
        while x < width - 20:
            for _ in range(rnd.choice((1, 2, 2, 3))):
                self.ice.append((x, rnd.uniform(5.5, 13.0), rnd.uniform(1.5, 2.3)))
                x += rnd.uniform(6, 12)
            x += rnd.uniform(120, 300)

    def paint_ice(self, p):
        """Sumalaklar: qorning ortidan osilib turadi."""
        p.setPen(Qt.NoPen)
        for x, ln, w in self.ice:
            y = self.shape[min(len(self.shape) - 1, round(x / COL))] - 1.4
            tip = QPainterPath(QPointF(x - w, y))
            tip.quadTo(x - w * 0.4, y + ln * 0.55, x, y + ln)
            tip.quadTo(x + w * 0.4, y + ln * 0.55, x + w, y)
            tip.closeSubpath()
            g = QLinearGradient(x - w, 0, x + w, 0)
            g.setColorAt(0, QColor(243, 249, 255, 240))
            g.setColorAt(0.45, QColor(186, 212, 243, 215))
            g.setColorAt(1, QColor(122, 158, 208, 225))
            p.setBrush(g)
            p.drawPath(tip)

    def paint_snow(self, p):
        p.setPen(Qt.NoPen)
        pts = [(j * COL, y) for j, y in enumerate(self.shape)]
        line = _curve(pts)
        body = _closed(line, 0, pts[-1][0], -2)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(40, 60, 100, 52), 3.2))
        p.drawPath(line)
        p.setPen(Qt.NoPen)
        g = QLinearGradient(0, 0, 0, 12.0)
        g.setColorAt(0, QColor("#FFFFFF"))
        g.setColorAt(0.45, QColor("#F6F9FF"))
        g.setColorAt(1, QColor("#C3D4EE"))
        p.setBrush(g)
        p.drawPath(body)
