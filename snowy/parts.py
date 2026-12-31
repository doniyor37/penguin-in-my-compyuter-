"""Chizmani bo'laklarga ajratish.

Har bir bo'lak (qanot, qalpoq, ko'z...) bir marta chiziladi, keyin faqat joyi, burilishi va yorqinligi
o'zgaradi. Chizuvchi funksiyalar QPainter bilan ham, Plan bilan ham ishlaydi: QPainter darrov chizadi,
Plan esa qaysi bo'lak qayerda turishini yozib oladi.
"""
import math

from PySide6.QtCore import QRectF, Qt


def part(p, key, x, y, w, h, draw):
    """(x, y, w, h) chegaradagi bo'lak. Kaliti bir xil bo'lsa, ko'rinishi ham bir xil.

    Kaliti None bo'lsa, har safar qayta chiziladi va chegarasidan tashqarisi ko'rinmaydi.
    """
    if type(p) is Plan:
        p.parts.append((key, (p.a, p.b, p.c, p.d, p.x, p.y), p.alpha, (x, y, w, h), draw))
        return
    p.save()
    if key is None:
        p.setClipRect(QRectF(x, y, w, h), Qt.IntersectClip)
    draw(p)
    p.restore()


class Plan:
    """QPainter o'rnida: chizmaydi, bo'laklarning joyini yozib oladi."""

    __slots__ = ("parts", "a", "b", "c", "d", "x", "y", "alpha", "_kept")

    def __init__(self):
        self.parts, self._kept = [], []
        self.a = self.d = self.alpha = 1.0
        self.b = self.c = self.x = self.y = 0.0

    def save(self):
        self._kept.append((self.a, self.b, self.c, self.d, self.x, self.y, self.alpha))

    def restore(self):
        self.a, self.b, self.c, self.d, self.x, self.y, self.alpha = self._kept.pop()

    def translate(self, x, y):
        self.x += self.a * x + self.c * y
        self.y += self.b * x + self.d * y

    def scale(self, x, y):
        self.a *= x
        self.b *= x
        self.c *= y
        self.d *= y

    def rotate(self, angle):
        if angle:
            r = math.radians(angle)
            k, s, a, b, c, d = math.cos(r), math.sin(r), self.a, self.b, self.c, self.d
            self.a, self.b, self.c, self.d = a * k + c * s, b * k + d * s, c * k - a * s, d * k - b * s

    def shear(self, h, v):
        a, b, c, d = self.a, self.b, self.c, self.d
        self.a, self.b, self.c, self.d = a + v * c, b + v * d, c + h * a, d + h * b

    def opacity(self):
        return self.alpha

    def setOpacity(self, alpha):
        self.alpha = 0.0 if alpha < 0 else 1.0 if alpha > 1 else alpha            # QPainter kabi
