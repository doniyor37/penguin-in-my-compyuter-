"""Harakat uchun umumiy hisoblar va sahnadagi narsalar (qor shari, bezaklar)."""
import random

import art_actors as art

MAN_U = 90                  # qor bola: archa tagida, sovg'alar yonida
FAR_U = 300                 # pingvincha eng uzoq boradigan joy
SLOT_R = (art.R_BASE, art.R_MID, art.R_HEAD)      # qor bolaning uchta shari: radiusi
SLOT_Y = (art.Y_BASE, art.Y_MID, art.Y_HEAD)      # va markazining balandligi
REST = [(-20.5, -11.0), (20.5, -11.0)]            # pingvincha qanotlarining bo'sh turishi
ROOF = 3                    # Scene.level: pingvincha dastur oynasining tepasida turibdi


def clamp(v, low, high):
    return max(low, min(high, v))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def out_back(t, s=1.7):
    t = max(0.0, min(1.0, t)) - 1
    return 1 + (s + 1) * t ** 3 + s * t ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def mix(a, b, t):
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def sign(v):
    return 1 if v >= 0 else -1


def arc(y0, y1, top, k):
    """Cho'qqisi `top` dan o'tadigan sakrash yoyi."""
    return (1 - k) ** 2 * y0 + 2 * k * (1 - k) * (2 * top - (y0 + y1) / 2) + k * k * y1


def glide(now, goal, speed, time, dt):
    """Prujinasiz, silliq yaqinlashish: asta tezlashadi, asta to'xtaydi. -> (joy, tezlik)"""
    w = 2 / time
    x = w * dt
    k = 1 / (1 + x + 0.48 * x * x + 0.235 * x ** 3)
    gap = now - goal
    pull = (speed + w * gap) * dt
    return goal + (gap + pull) * k, (speed - w * pull) * k


def inside(x, y, rx, ry):
    """Nuqta ellips ichidami (markaz - (0, 0))."""
    return (x / rx) ** 2 + (y / ry) ** 2 <= 1


class Prop:
    """Sahnadagi narsa: qor shari yoki bezak."""

    vx = vy = 0.0
    rest = True                 # yerda yotibdi: balandligini yer belgilaydi
    busy = False                # joyiga ketyapti: ushlab bo'lmaydi
    rim = None                  # quti ichida: shu chiziqdan pasti ko'rinmaydi
    age = 0.0                   # yerda qancha yotgani (sekund)
    squash = 1.0


class Ball(Prop):
    kind = "ball"
    look = slot = None          # qor boladan olingan bo'lsa: bezaklari va o'rni

    def __init__(self, x, r):
        self.x, self.y, self.r = x, 0.0, r
        self.spin = random.uniform(0, 360)
        self.sink = 0.0         # joyiga o'tirganda qorga botishi


class Thing(Prop):
    """Bezak: hat, scarf, nose, coal yoki twig."""

    def __init__(self, kind, x=0.0, y=0.0, side=1, angle=0.0, inside=(), outfit=None):
        self.kind, self.x, self.y = kind, x, y
        self.side, self.angle, self.inside = side, angle, set(inside)
        self.outfit = outfit
