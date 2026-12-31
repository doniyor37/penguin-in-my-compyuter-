"""Sahna: pingvincha archa tagida qor bola yasaydi.

Hech narsa otilmaydi: qor sekin yig'iladi, qanotlarda olib boriladi va ohista qo'yiladi.
Yuqoriga yetish uchun pingvincha sovg'a qutilariga chiqadi, bezaklar esa kichik qutida turadi.

Harakatlar generator ko'rinishida yozilgan: har `yield` - bitta kadr. Navbatdagi ish har safar
holatga qarab tanlanadi (_work), shuning uchun foydalanuvchi sichqoncha bilan aralashsa ham
(play.py), hikoya kelgan joyidan davom etadi.

`u` - archadan ekran markaziga qarab masofa, X(u) uni ekrandagi x ga aylantiradi.
Balandliklar yer chizig'idan yuqoriga manfiy.
"""
import math
import random

from PySide6.QtGui import QColor

import art_actors as art
import art_gifts as gifts
from moves import (FAR_U, MAN_U, REST, ROOF, SLOT_R, Ball, Thing, arc, clamp, glide, lerp, mix,
                   out_back, sign, smooth)
from parts import part
from piles import COL
from play import Play

STAIR_U = -14               # zina boshi, bezaklar qutisi ham shu yerda
BASKET_U = 25               # to'nkarilgan qalpoq qo'yiladigan joy (qutilar ustida)
MARKS = 0.6                 # sharlardagi notekisliklar kuchi
LIFE = 7 * 60               # qor bola shuncha turadi (sekund), keyin yangisi yasaladi


class Scene(Play):
    def __init__(self, tree_x, inward, ground, delay=2.6, seed=None, tree=True, collect_snow=True):
        self.rnd = random.Random(seed)
        self.tree_x, self.d, self.ground, self.tree = tree_x, inward, ground, tree
        self.collect_snow = collect_snow
        self.shelf = 3.0 - ground.height(tree_x)  # sovg'alar turgan sath
        self.t = 0.0
        self.pose = art.Pose()
        self.cx, self.level, self.up, self.vx = self.X(8), 0, 0.0, 0.0
        self._air, self._landing = None, None     # qutidan qutiga sakrayotgandagi balandligi
        self.visible, self.behind = False, tree
        self.ball = None                          # yerda yumalayotgan shar
        self.held, self.extra = None, None        # qanotidagi va qo'ltig'idagi narsa
        self.grip, self.point = None, None        # ushlab turish joyi; qanot tekkan nuqta
        self._off, self._off_v = [0.0, 0.0], [0.0, 0.0]
        self._low, self._extra_off = 0.0, [0.0, 0.0]
        self.basket = None                        # qutilar ustida turgan qalpoq
        self.lid = self.lid_goal = 0.0
        self.outfit = 0
        self.man = art.SnowmanLook()
        self.man.strip()
        self.man.outfit, self.man.side = art.OUTFITS[0], inward
        self.home = self.man_x = self.X(MAN_U)    # yasaladigan joyi va hozirgi joyi
        self.width = (len(ground.cols) - 2) * COL
        self.proud = self.undressing = False      # tayyor bo'lgani nishonlandimi; bezaklari yechilyaptimi
        self.until = None                         # tayyor qor bola qachongacha turadi
        self.melting = None
        self.bits = []                            # qor changi va bo'laklari, yulduzcha, "z"
        self.cheer = 0.0                          # archa chiroqlari ham quvonadi
        self.cursor = None
        self.busy = True                          # yasayaptimi (kadr tezligi uchun)
        self.want = {"look": 0.0, "look_y": 0.0, "lean": 0.0, "squash": 1.0, "stride": 0.0,
                     "dangle": 0.0, "open": 0.0, "wide": 0.0, "hands": list(REST), "front": [0.0, 0.0]}
        self._flop_v = 0.0
        self._next_blink, self._blink_t = 2.0, None
        self._man_blink, self._man_blink_t = 4.0, None
        self._wave = None
        self._play_init()
        self._story = self._run(delay)
        next(self._story)

    # ---------------------------------------------------------------- o'lchovlar
    def X(self, u):
        return self.tree_x + self.d * u

    @property
    def u(self):
        return (self.cx - self.tree_x) * self.d

    def _surface(self, level, x):
        """Oyoq tegadigan sath: 0 - qor, 1 va 2 - sovg'a qutilari, ROOF - dastur oynasi."""
        if level == ROOF:
            return self._roof_y(self.perch, x)
        return self.shelf - level * gifts.STEP + 0.4 if level else 1.5 - self.ground.height(x)

    @property
    def cy(self):
        return self._air if self._air is not None else self._surface(self.level, self.cx) - self.up

    def _man_y(self):
        return 2.0 - self.ground.height(self.man_x) - self.man_up

    def _fit(self, x):
        """Ekrandan chiqib ketmaydigan joy."""
        return clamp(x, 28.0, self.width - 28.0)

    def _beside(self, far):
        """Qor boladan `far` narida, ekran markazi tomonda (joy bo'lmasa, narigi tomonda)."""
        x = self.man_x + self.d * far
        return x if 28 <= x <= self.width - 28 else self.man_x - self.d * far

    def _on_man(self, spot):
        return self.man_x + spot[0], self._man_y() + spot[1]

    def _local(self, x, y):
        """Sahnadagi nuqtani pingvinchaning (egilgan, cho'kkan) o'lchoviga o'giradi."""
        s = self.pose
        tilt, bob = art.stance(s)
        a = -math.radians(tilt)
        dx, dy = (x - self.cx) / (1 + (1 - s.squash) * 0.7), (y - self.cy) / s.squash
        return dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a) + bob

    # ---------------------------------------------------------------- yordamchi
    def _wait(self, seconds):
        t = 0.0
        while t < seconds:
            t += yield

    def _over(self, seconds, fn):
        t = 0.0
        while t < seconds:
            t = min(seconds, t + (yield))
            fn(t / seconds)

    def _face(self, direction, lean=0.0):
        self.want["look"], self.want["lean"] = direction, lean
        if self.grip and direction:                # qo'lidagi narsa ham birga aylanadi
            self.grip = math.copysign(self.grip[0], direction), self.grip[1]

    def _reach(self, side, far, near):
        """Ikkala qanot bir tomonga: uzoqdagisi gavda ortidan, yaqini oldindan."""
        far, near = (side * far[0], far[1]), (side * near[0], near[1])
        self.want["hands"] = [far, near] if side > 0 else [near, far]
        self.want["front"] = [0.0, 1.0] if side > 0 else [1.0, 0.0]

    def _relax(self):
        self.want.update(lean=0.0, squash=1.0, stride=0.0, look_y=0.0, dangle=0.0, open=0.0, wide=0.0)
        self.pose.happy = self.brisk = False
        self._free()

    def _free(self):
        """Qanotlari bo'sh."""
        self.point = None
        if self.held is None:
            self.want.update(hands=list(REST), front=[0.0, 0.0])

    def puff(self, x, y, n=8, power=1.0, pull=0.0):
        for _ in range(n):
            a = self.rnd.uniform(math.pi, math.tau)
            v = self.rnd.uniform(10, 38) * power
            self.bits.append(["puff", x + self.rnd.uniform(-5, 5), y, math.cos(a) * v + pull,
                              math.sin(a) * v * 0.8, self.rnd.uniform(1.6, 3.4) * power ** 0.4,
                              0.0, self.rnd.uniform(0.4, 0.8), None])

    def splash(self, x, y, n, power=1.0):
        """Qorga yiqilganda ikki yonga qor bo'laklari sachraydi va yana qorga qo'shiladi."""
        for i in range(n):
            side = 1 if i % 2 else -1
            a, v = self.rnd.uniform(0.75, 1.4), self.rnd.uniform(75, 185) * power
            self.bits.append(["clod", x + side * self.rnd.uniform(8, 19), y, side * math.cos(a) * v, -math.sin(a) * v,
                              self.rnd.uniform(1.1, 2.5), 0.0, 2.0, None])

    def sparkle(self, x, y, n=7, spread=1.0):
        colors = ("#FFD27A", "#F2A65A", "#FFF1CF", "#BFE0FF")
        for i in range(n):
            a = math.tau * i / n + self.rnd.uniform(-0.3, 0.3)
            v = self.rnd.uniform(22, 48) * spread
            self.bits.append(["spark", x, y, math.cos(a) * v, math.sin(a) * v - 12,
                              self.rnd.uniform(2.4, 4.4), 0.0, self.rnd.uniform(0.55, 0.95),
                              QColor(self.rnd.choice(colors))])

    # ---------------------------------------------------------------- yurish
    def _walk(self, x, speed=None):
        far = abs(x - self.cx) > 340                          # uzoqdan tezroq qaytadi
        if far and self.held is None and self.level == 0:
            yield from self._slide_to(x - math.copysign(70, x - self.cx))
            far = False
        if speed is None:
            speed = 43 if self.held is None else 30 if self.held.kind == "ball" else 36
            speed *= 1.9 if far else 1
        side = 1 if x > self.cx else -1
        heavy = self.held is not None and self.held.kind == "ball"
        self._face(side, side * (-2.0 if heavy else 3.0))      # og'ir narsa bilan sal orqaga egiladi
        self.want["stride"] = 1.0
        while abs(x - self.cx) > 0.5:
            dt = yield
            left = abs(x - self.cx)
            move = side * min(speed * min(1.0, left / 16 + 0.22) * dt, left)
            self.cx += move
            self.vx = move / max(dt, 1e-4)
            self.pose.step += abs(move) * (0.24 if far else 0.36)
            if self.held is None:
                s = math.sin(self.pose.step) * 2.6
                self.want["hands"] = [(REST[0][0] + s, REST[0][1] + abs(s) * 0.4),
                                      (REST[1][0] + s, REST[1][1] + abs(s) * 0.4)]
        self.cx, self.vx = x, 0.0
        self.want["stride"], self.want["lean"] = 0.0, 0.0
        if self.held is None:
            self.want["hands"] = list(REST)

    def _step_to(self, u, level, height=8.0, seconds=0.46):
        """Qutidan qutiga (yoki yerga) ehtiyotkor sakrash."""
        x0, y0, x1 = self.cx, self.cy, self.X(u)
        if abs(x1 - x0) > 4:
            self._face(1 if x1 > x0 else -1)
        self.want["squash"] = 0.87
        yield from self._wait(0.2)
        self.want["squash"] = 1.06
        self._air, self._landing = y0, (x1, level)
        y1 = self._surface(level, x1)
        top = min(y0, y1) - height

        def fly(k):
            self.cx, self._air = lerp(x0, x1, smooth(k) * 0.4 + k * 0.6), arc(y0, y1, top, k)
        yield from self._over(seconds, fly)
        yield from self._land()

    def _land(self):
        self.cx, self.level = self._landing
        self._air, self._landing, self.up = None, None, 0.0
        self.want["squash"] = 0.88
        self.puff(self.cx, self.cy - 1, 3, 0.45)
        yield from self._wait(0.13)
        self.want["squash"] = 1.0

    def _down(self):
        """Qutilar ustidan to'g'ri oldiga, yerga tushadi."""
        if self.level in (1, 2):
            yield from self._step_to(self.u, 0, 6, 0.5)

    def _climb(self):
        """Zinadan qutilar ustiga."""
        if self.level == 0:
            yield from self._walk(self.X(STAIR_U))
            self._face(self.d)
            yield from self._wait(0.5)
            yield from self._step_to(2, 1)
            yield from self._wait(0.16)
        if self.level == 1:
            yield from self._step_to(29, 2)
            yield from self._wait(0.12)

    def _go_down(self):
        """Zinadan pastga, bezaklar qutisi yoniga."""
        if self.level == 2:
            yield from self._walk(self.X(28))
            yield from self._step_to(2, 1, 5, 0.42)
            yield from self._wait(0.14)
        if self.level == 1:
            yield from self._step_to(STAIR_U, 0, 5, 0.42)
        elif abs(self.u - STAIR_U) > 1:
            yield from self._walk(self.X(STAIR_U))

    def _hop(self, n=1, height=12.0):
        for _ in range(n):
            self.want["squash"] = 0.86
            yield from self._wait(0.12)
            self.want["squash"] = 1.08
            if self.pose.snow > 0.3:                 # qalpog'idagi qor to'kiladi
                self.puff(self.cx, self.cy - 56, 6, 0.6)
                self.pose.snow = 0.0

            def fly(k):
                self.up = 4 * k * (1 - k) * height
            yield from self._over(0.38, fly)
            self.up = 0.0
            self.want["squash"] = 0.9
            self.puff(self.cx, self.cy, 3, 0.5)
            yield from self._wait(0.1)
        self.want["squash"] = 1.0

    # ---------------------------------------------------------------- qor yig'ish
    def _gather(self, side):
        """Atrofdagi qorni qanotlari bilan sidirib, kichkina shar yasaydi."""
        self._face(side, side * 7)
        self.want["squash"] = 0.88
        yield from self._wait(0.3)
        b = self.ball = Ball(self.cx + side * 27, 0.6)
        for n in range(3):
            self._reach(side, (29, -11), (33, -9))
            yield from self._wait(0.24)

            def sweep(k, start=0.6 + n):
                e = smooth(k)
                self._reach(side, (lerp(32, 23, e), -4), (lerp(35, 25, e), -2 - 2 * math.sin(k * math.pi)))
                b.r = start + e
            self.puff(b.x + side * 11, -self.ground.height(b.x) - 1, 3, 0.5, -side * 16)
            yield from self._over(0.44, sweep)
            self.ground.scoop(b.x + side * 8, 19, 0.84)
        last = -1

        def pat(k):
            nonlocal last
            b.r = 3.6 + 2.2 * smooth(k)
            beat = k * 4
            tap = abs(math.sin(beat * math.pi)) * 4
            self._reach(side, (18.5 + b.r * 0.5, -5 - tap), (24 + b.r * 0.4, -13 + tap))
            if int(beat) != last:
                last = int(beat)
                self.puff(b.x, -self.ground.height(b.x) - 5, 2, 0.45)
        yield from self._over(1.3, pat)
        self.want["squash"] = 1.0

    def _roll(self, x_end, r_end, rest_at=None):
        """Sharni sekin yumalatadi: yerdagi qor kamayadi, shar kattalashadi."""
        b = self.ball
        side = 1 if x_end > b.x else -1
        x0, r0 = b.x, b.r
        total = abs(x_end - x0)
        self.want["stride"] = 1.0
        pace = 1.0 + clamp((total - 320) / 400, 0.0, 0.9)
        paused, dust = rest_at is None, 0.0
        while abs(x_end - b.x) > 0.4:
            dt = yield
            left = abs(x_end - b.x)
            move = side * min((38 - b.r * 0.55) * pace * min(1.0, left / 18 + 0.25) * dt, left)
            b.x += move
            k = 1 - abs(x_end - b.x) / total
            b.r = r0 + (r_end - r0) * k ** 0.82
            b.spin += math.degrees(move / b.r)
            before = self.cx
            goal = clamp(b.x - side * (19.0 + b.r * 0.93), 10.0, self.width - 10.0)
            self.cx += (goal - self.cx) * min(1.0, dt * 9)
            self.vx = (self.cx - before) / max(dt, 1e-4)
            self.pose.step += abs(move) * 0.40
            near = min(1.0, abs(b.x - self.home) / 34)        # qor bolaning o'zi turadigan joy tekis qolsin
            self.ground.scoop(b.x, 5 + b.r * 0.62, 1 - min(0.75, dt * 5.5) * near)
            self._push(side, b.r)
            dust += abs(move)
            if dust > 12:
                dust = 0.0
                self.puff(b.x - side * b.r * 0.3, -self.ground.height(b.x), 2, 0.5)
            if not paused and k > rest_at:            # bir zum nafas rostlaydi
                paused = True
                self.want.update(stride=0.0, lean=0.0, squash=0.94)
                self.want["look"] = -side * 0.2
                self.vx = 0.0
                for i in range(3):
                    self.bits.append(["mist", self.cx + side * 17, self.cy - 28, side * (9 + 4 * i), -7,
                                      2.4 + i, 0.0, 1.1, None])
                yield from self._wait(0.55)
                self.want["squash"] = 1.02
                yield from self._wait(0.5)
                self.want.update(stride=1.0, squash=1.0, look=side)
        self.vx = 0.0
        self.want["stride"], self.want["lean"] = 0.0, 0.0

    def _push(self, side, r):
        self.want["lean"] = side * (4.0 + r * 0.24)
        reach = 21.0 + min(4.0, r * 0.12)
        y = -max(8.0, min(23.0, r * 0.95 + 3))
        self.want["look"], self.want["look_y"] = side, 0.4
        wob = math.sin(self.pose.step) * 0.7
        self._reach(side, (reach, y + wob), (reach + 1.5, y + 4.5 - wob))

    def _pat(self, side, x, y, n=3):
        """Qor bolani ohista shapatilab tekislaydi."""
        self._face(side, side * 6)
        for i in range(n):
            self.point = (x - side * 5, y - 7)
            yield from self._wait(0.2)
            self.point = (x, y + (i % 2) * 5)
            yield from self._wait(0.17)
            self.puff(x, y, 2, 0.4)
        self._relax()

    # ---------------------------------------------------------------- qanotidagi narsa
    def _hold(self, gx, gy):
        """Narsani oldida ushlab turadi, u pingvincha bilan birga yuradi."""
        self.grip = (gx, gy)
        self._off, self._off_v = [self.held.x - self.cx, self.held.y - self.cy], [0.0, 0.0]
        self._low = self.cy

    def _release(self):
        self.held, self.grip = None, None
        self._free()

    def _bring(self, x, y, seconds, bow=0.0, turn=None):
        """Qanotidagi narsani silliq olib borib, aynan (x, y) ga yetkazadi."""
        h = self.held
        self.grip = None
        x0, y0, a0 = h.x, h.y, getattr(h, "angle", 0.0)

        def go(k):
            e = smooth(k)
            h.x, h.y = lerp(x0, x, e), lerp(y0, y, e) - bow * 4 * e * (1 - e)
            if turn is not None:
                h.angle = lerp(a0, turn, e)
        yield from self._over(seconds, go)

    def _pick_up(self):
        """Sharni yerdan ehtiyotlab ko'taradi."""
        b = self.ball
        side = 1 if b.x > self.cx else -1
        b.y = self._rest_y(b)
        self._face(side, side * 8)
        self.want["squash"] = 0.85
        self.ball, self.held, self.grip = None, b, None
        yield from self._wait(0.4)
        self.puff(b.x, b.y + b.r, 4, 0.5)
        self.want["lean"] = -side * 2
        self.want["squash"] = 1.03
        yield from self._bring(self.cx + side * (15.5 + 0.95 * b.r), self.cy - 24, 0.85)
        self.want["squash"] = 1.0
        self._hold(side * (15.5 + 0.95 * b.r), -24)

    def _set_ball(self, slot, u):
        """Qutilar ustidan sharni qor bolaga ohista qo'yadi."""
        d, man, r0 = self.d, self.man, self.held.r
        yield from self._climb()
        yield from self._walk(self.X(u))
        self._face(d, d * 3)
        yield from self._wait(0.35)
        x, y = self._on_man((0, art.Y_MID if slot == 1 else art.Y_HEAD))
        self.want["squash"] = 1.0 if slot == 1 else 1.05
        yield from self._bring(x, y - 9, 0.9)
        self.want["squash"] = 0.9 if slot == 1 else 1.0
        self.want["lean"] = d * 6
        b = self.held
        y = self._man_y() + (art.Y_MID if slot == 1 else art.Y_HEAD)

        def lower(k):
            b.y, b.r = y - 9 * (1 - smooth(k)), lerp(r0, SLOT_R[slot], smooth(k))
            man.press[slot - 1] = smooth(k * 1.2 - 0.2)
        yield from self._over(0.8, lower)
        self._add_ball(b, slot)
        self.held = None
        self.point = (x - d * b.r * 0.55, y - b.r * 0.35)
        self.puff(x, y + b.r * 0.9, 4, 0.45)
        yield from self._settle(slot)
        self._relax()

    def _settle(self, slot):
        def go(k):
            wave = math.exp(-4.5 * k) * math.sin(k * 12)
            self.man.squash[slot] = 1 - 0.07 * wave
            for lower in range(slot):
                self.man.squash[lower] = 1 - 0.025 * wave
        yield from self._over(0.6, go)
        self.man.squash = [1.0, 1.0, 1.0]

    # -- bezaklar qutisi
    def _rim(self):
        return self.shelf - gifts.CHEST_H

    def _open_chest(self):
        self._face(-self.d, -self.d * 5)
        self.point = (self.X(gifts.CHEST_U + 11), self._rim() + 1)
        yield from self._wait(0.4)
        self.lid_goal = 1.0
        yield from self._wait(0.3)
        self.point = (self.X(gifts.CHEST_U + 12), self._rim() - 12)
        yield from self._wait(0.4)
        self.sparkle(self.X(gifts.CHEST_U), self._rim() - 6, 7, 0.7)
        self._free()

    def _from_chest(self, thing, high):
        """Narsa quti ichidan asta ko'tariladi."""
        self._face(-self.d, -self.d * 5)
        thing.x, thing.y, thing.rim = self.X(gifts.CHEST_U), self._rim() + 12, self._rim()
        self.point, self.held, self.grip = None, thing, None
        yield from self._bring(thing.x, self._rim() - high, 0.95)
        thing.rim = None
        self.want["lean"] = 0.0

    def _into_chest(self):
        self._face(-self.d, -self.d * 5)
        h = self.held
        yield from self._bring(self.X(gifts.CHEST_U), self._rim() - 24, 0.7)
        h.rim = self._rim()
        yield from self._bring(h.x, self._rim() + 14, 0.8)
        self._release()

    def _close_chest(self):
        self.point = (self.X(gifts.CHEST_U + 12), self._rim() - 12)
        yield from self._wait(0.25)
        self.lid_goal = 0.0
        self.point = (self.X(gifts.CHEST_U + 11), self._rim() + 1)
        yield from self._wait(0.5)
        self._relax()

    # -- savatcha (to'nkarilgan qalpoq)
    def _basket_spot(self):
        deep = art.HAT_DEEP[self.man.outfit["hat"]]
        return self.X(BASKET_U), self.shelf - 2 * gifts.STEP - deep + 0.8

    def _set_basket(self):
        self._face(-self.d, -self.d * 5)
        self.want["squash"] = 0.92
        upright = math.cos(math.radians(self.held.angle)) > 0
        yield from self._bring(*self._basket_spot(), 0.8, bow=3, turn=180.0 if upright else None)
        self.basket, self.held = self.held, None
        self._relax()

    def _from_basket(self, kind):
        d, k = self.d, self.basket
        self._face(-d, -d * 7)
        self.point = (k.x + d * 3, k.y - 1)
        yield from self._wait(0.45)
        k.inside.discard(kind)
        self.point, self.held, self.grip = None, Thing(kind, k.x + d * 2, k.y - 1, d), None
        yield from self._bring(k.x + d * 5, k.y - 13, 0.4)
        self._hold(-d * 24, -27)
        self._face(d)
        yield from self._wait(0.55)

    def _into_basket(self):
        k, h = self.basket, self.held
        self._face(-self.d, -self.d * 7)
        yield from self._wait(0.5)
        yield from self._bring(k.x, k.y - 12, 0.4)
        yield from self._bring(k.x, k.y - 1, 0.35)
        k.inside.add(h.kind)
        self._release()

    # ---------------------------------------------------------------- hikoya
    def _run(self, delay):
        d = self.d
        yield from self._wait(delay)
        self.visible = True
        if self.tree:                                    # sovg'alar ortidan mo'ralaydi
            yield from self._walk(self.X(49), 28)

            def peek(k):
                self.up = 19 * smooth(k)
            yield from self._over(0.55, peek)
            self.want.update(lean=d * 5, look=d)
            yield from self._wait(1.0)
            self.want["look"] = -d * 0.5
            yield from self._wait(0.7)
            self.want["look"] = d
            yield from self._wait(0.6)
            yield from self._over(0.4, lambda k: peek(1 - k))
            self.up = 0.0
        else:                                            # archa yo'q bo'lsa, ekran chetidan keladi
            self.cx = self.X(-124)
        yield from self._walk(self.X(104), 42)
        self.behind = False
        yield from self._wave_hand(1.2)
        yield from self._work()

    # -- to'xtatish va davom ettirish
    def _start(self, story):
        self._story.close()
        self._story = story
        next(story)

    def _stop(self):
        """Ishini to'xtatadi: qo'lidagi narsa qo'lida, yerdagi shar yerda qoladi."""
        man, h = self.man, self.held
        if self.ball:
            self._lay(self.ball)
            self.ball = None
        if h and (h.rim is not None or h.kind == "coal"):       # qutidan chiqib ulgurmagan
            self.held = None
        man.squash, man.press = [1.0, 1.0, 1.0], [float(man.balls > 1), float(man.balls > 2)]
        man.happy = False
        self.point, self.vx, self.lid_goal, self.turn_goal = None, 0.0, 0.0, 0.0
        self.pose.blink, self.pose.spin = 1.0, 0.0
        self._relax()
        if self.held:
            self._hold(*self._grip_for(self.held))

    def _replan(self, first=None):
        """Sahnada nimadir o'zgardi: pingvincha ishini qaytadan rejalaydi. first - avval qiladigan harakati."""
        if self.aloft or self.behind or not self.visible:
            return
        self._stop()
        self._start(self._resume(first))

    def _resume(self, first=None):
        yield from self._recover()
        if first:
            yield from first
            self._relax()
        yield from self._work()

    def _recover(self):
        """Har qanday holatdan keyin oyoqqa turadi: havoda to'xtab qolmasin."""
        if self._landing:
            x0, y0, (x1, level) = self.cx, self._air, self._landing
            y1 = self._surface(level, x1)

            def finish(k):
                self.cx, self._air = lerp(x0, x1, k), lerp(y0, y1, k)
            yield from self._over(0.18, finish)
            yield from self._land()
        elif abs(self.up) > 0.2:
            high = self.up

            def lower(k):
                self.up = high * (1 - k)
            yield from self._over(0.14, lower)
        self.up = 0.0

    def again(self):
        """Menyudan: hozirgi qor bola o'rniga darrov yangisi yasaladi."""
        self.let_go()
        gone = [t for t in (*self.loose, self.ball, self.held, self.extra, self.basket) if t]
        for t in gone:
            self.puff(t.x, t.y, 6, 0.6)
        self.loose, self.acts = [], []
        self.held = self.extra = self.ball = self.basket = self.grip = self.point = None
        self.proud = self.undressing = self.man_air = False
        self.until, self._wave, self.quiet, self.man_up = None, None, 0.0, 0.0
        self.man.tilt = self.man.tip = 0.0
        if self.man.balls and self.melting is None:
            self.melting = 0.0
        self.visible = self.busy = True
        if not self.aloft:                               # ko'tarib turilgan bo'lsa, tushgach o'zi boshlaydi
            self._stop()
            self._start(self._afresh())

    def _afresh(self):
        yield from self._recover()
        yield from self._wait(0.3)
        yield from self._down()
        if self.behind:
            yield from self._walk(self.X(104))
            self.behind = False
        yield from self._work()

    # -- navbatdagi ish
    def _work(self):
        """Holatga qarab navbatdagi ishni tanlaydi: nima yetishmasa, o'shani qiladi."""
        man = self.man
        while True:
            yield
            self.busy = True
            if self.level == ROOF:
                yield from self._off_the_roof()
            elif self._user_busy():
                yield from self._watch()
            elif self.undressing:
                yield from self._undress()
            elif man.balls < 3 or self.melting is not None:
                yield from self._next_ball()
            elif self._bare_top():
                yield from self._dress()
            elif not all(man.arms + man.buttons):
                yield from self._dress_low()
            elif not self.proud:
                yield from self._joy()
            else:
                self.busy = False
                yield from self._live()

    def _where(self, kind):
        """Bezak hozir qayerda: narsaning o'zi (yerda yotgan bo'lsa) yoki joyining nomi."""
        if kind == "coal":
            return "basket" if self.basket else "chest" if self._where("hat") == "chest" else "pocket"
        if kind != "twig" and getattr(self.man, kind):
            return "man"
        if self.basket and (kind == "hat" or kind in self.basket.inside):
            return "basket"
        for t in self.loose:
            if t.kind == kind:
                return "away" if t.busy else t
        if kind == "twig":
            return "chest" if self._twigs_left() > 0 else "away"
        for t in (self.held, self.ball, self.carried, *self.loose):      # qo'lda yoki yechib olingan boshda
            if t and (t.kind == kind or t.kind == "hat" and kind in t.inside
                      or t.kind == "ball" and t.look and getattr(t.look, kind)):
                return "away"
        return "chest"

    def _twigs_left(self):
        """Qutida nechta shox qolgan."""
        out = [t for t in (self.held, self.extra, self.ball, self.carried, *self.loose) if t]
        return (2 - sum(self.man.arms) - sum(t.kind == "twig" for t in out)
                - sum(sum(t.look.arms) for t in out if t.kind == "ball" and t.look))

    def _fetch(self, kind):
        """Kerakli bezakni qayerda bo'lsa, o'sha yerdan oladi. Qaytaradi: oldimi."""
        d, place = self.d, self._where(kind)
        if isinstance(place, Thing):
            return (yield from self._pick_thing(place))
        if place == "chest" and kind != "twig" and self._where("hat") == "chest":
            yield from self._bring_basket()              # qalpoq savatcha bo'lib turadi
            place = "basket"
        if place == "basket":
            if kind != "hat":
                yield from self._near_basket()
                yield from self._from_basket(kind)
            return True
        if place == "pocket":
            yield from self._near_man()
            self.held = Thing("coal", self.cx + d * 16, self.cy - 20)
            self._hold(d * 22, -26)
            yield from self._wait(0.25)
            return True
        if place == "chest":
            yield from self._go_down()
            if self.lid_goal < 1:
                yield from self._open_chest()
            yield from self._from_chest(Thing(kind, side=d), 14)
            self._hold(*self._grip_for(self.held))
            yield from self._wait(0.3)
            self.lid_goal = 0.0
            yield from self._wait(0.3)
            return True
        yield from self._wait(0.5)                       # hozir foydalanuvchining qo'lida
        return False

    def _pick_thing(self, t):
        """Yerda yotgan bezakni ko'tarib oladi."""
        yield from self._empty_wings()
        yield from self._down()
        while not t.rest:
            yield
        yield from self._walk(self._fit(t.x - sign(t.x - self.cx) * 22))
        side = sign(t.x - self.cx)
        self._face(side, side * 9)
        self.want["squash"], self.point = 0.86, (t.x, t.y)
        yield from self._wait(0.45)
        if t not in self.loose:
            self._relax()
            return False
        self.loose.remove(t)
        self.point, self.held, self.grip = None, t, None
        self.want["squash"] = 1.0
        yield from self._bring(self.cx + side * 23, self.cy - 28, 0.5)
        self.want["lean"] = 0.0
        self._hold(*self._grip_for(t))
        yield from self._wait(0.25)
        return True

    def _grip_for(self, t):
        """Narsani qanday ushlab yurishi."""
        side = sign(self.want["look"])
        if t.kind == "ball":
            return side * (15.5 + 0.95 * t.r), -24
        if t.kind == "hat":                              # to'nkarilgani oldida, to'g'risi boshi uzra
            return (side * 23, -26) if math.cos(math.radians(t.angle)) < 0 else (self.d * 6, -54)
        return (side * 15, -19) if t.kind == "twig" else (side * 24, -28)

    def _empty_wings(self):
        """Hozir kerak bo'lmagan narsani yerga qo'yadi."""
        if self.extra:
            self._lay(self.extra, True)
            self.extra = None
        h = self.held
        if h:
            side = sign(self.want["look"])
            self._face(side, side * 6)
            if not self.level:
                yield from self._bring(self.cx + side * (24 + getattr(h, "r", 0)), self._rest_y(h) - 2, 0.55)
            self._lay(h, True)
            self._release()
            yield from self._wait(0.15)

    def _near_basket(self):
        yield from self._climb()
        if not 45 <= self.u <= 60:
            yield from self._walk(self.X(50))

    def _near_man(self):
        yield from self._climb()
        yield from self._walk(self.X(57))

    def _bring_home(self):
        """Foydalanuvchi boshqa joyga qo'ygan qor bolani archa tagiga surib keladi."""
        far = abs(self.home - self.man_x)
        if far < 0.5:
            return
        yield from self._empty_wings()
        yield from self._down()
        side, gap = sign(self.home - self.man_x), 19 + 0.93 * art.R_BASE
        yield from self._walk(self._fit(self.man_x - side * gap))
        self.want["stride"], dust = 1.0, 0.0
        while abs(self.home - self.man_x) > 0.4:
            dt = yield
            left = abs(self.home - self.man_x)
            move = min((66 if far > 340 else 32) * min(1.0, left / 16 + 0.25) * dt, left)
            self.man_x += side * move
            self.cx += (self.man_x - side * gap - self.cx) * min(1.0, dt * 9)
            self.vx = side * move / max(dt, 1e-4)
            self.pose.step += move * 0.4
            self.man_lean = side * (1.6 + math.sin(self.pose.step) * 0.7)
            self._push(side, 20)
            dust += move
            if dust > 11:
                dust = 0.0
                self.puff(self.man_x + side * 17, self._man_y(), 2, 0.55, side * 10)
                self.ground.scoop(self.man_x - side * 20, 16, 0.94)
        self.man_x, self.vx = self.home, 0.0
        self._relax()
        yield from self._wait(0.3)

    # -- sharlar
    def _spare_ball(self, slot):
        """Yerda tayyor turgan shar: avval shu o'rindan olingani, keyin eng yaqini."""
        balls = [b for b in self.loose if b.kind == "ball" and b.rest and not b.busy and b.r > 5
                 and (b.look is None or b.slot == slot)]
        return min(balls, key=lambda b: (b.look is None, abs(b.x - self.home)), default=None)

    def _next_ball(self):
        """Navbatdagi shar: yerda tayyori bo'lsa o'shani oladi, bo'lmasa yangisini yumalatadi."""
        d, X, man = self.d, self.X, self.man
        slot = 0 if self.melting is not None else man.balls
        size, h = SLOT_R[slot], self.held
        if slot:
            yield from self._bring_home()
        if h and (h.kind != "ball" or slot == 0 or h.look and h.slot != slot):
            yield from self._empty_wings()
        if self.held is None:
            yield from self._down()
            b = self._spare_ball(slot)
            if b is None:                                # uzoqdan qor yig'ib keladi
                yield from self._empty_wings()
                yield from self._walk(X((FAR_U, 264, 240)[slot]))
                yield from self._gather(-d)
                b = self.ball
                goal = (self.home, X(172), X(166))[slot]
            else:
                goal = self.home if slot == 0 else None
                if slot and b.r < size - 0.5:            # hali kichkina: yana yumalatadi
                    goal = X((0, 172, 166)[slot])
                    goal = goal if abs(goal - b.x) > 45 else X((b.x - self.tree_x) * d + 70)
                side = sign((goal if goal is not None else b.x) - (self.cx if goal is None else b.x))
                b.age = 0.0                              # yetib borguncha erib ketmasin
                yield from self._walk(self._fit(b.x - side * (19 + 0.93 * b.r)))
                if b not in self.loose:
                    return
                self.loose.remove(b)
                self.ball, b.sink = b, 0.0
            while slot == 0 and man.balls:               # avvalgisi erib bo'lsin
                yield
            if goal is not None and abs(goal - b.x) > 0.5:
                fresh = b.r < 8
                yield from self._roll(goal, max(b.r, size), rest_at=0.6 if slot == 0 and fresh else None)
        if slot == 0:
            yield from self._sit_base()
            return
        if self.held is None:
            yield from self._pick_up()
        yield from self._set_ball(slot, 54 if slot == 1 else 58)
        if slot == 1:
            yield from self._pat(d, X(MAN_U - 13), self._man_y() + art.Y_MID - 8, 2)

    def _sit_base(self):
        """Pastki shar qorga sal botib o'tiradi."""
        b, side = self.ball, sign(self.cx - self.home)

        def sit(k):
            b.sink = 2.5 * smooth(k)
        yield from self._over(0.35, sit)
        self._add_ball(b, 0)
        self.ball = None
        self._relax()
        yield from self._pat(-side, self.home + side * 20, self._man_y() - 32)

    def _add_ball(self, b, slot):
        """Shar qor bolaning bir qismiga aylanadi."""
        man = self.man
        if slot == 0:
            self.man_x, self.man_up, self.man_lean = self.home, 0.0, 0.0
        if slot == 0 or slot == 2 and not b.look:        # yangi qor bola: tayyor bo'lgach yana quvonadi
            self.proud, self.until = False, None
        man.spin[slot], man.balls = b.spin, slot + 1
        if slot:
            man.press[slot - 1] = 1.0
        if b.look:
            man.join(slot, b.look)
        for t in self.loose:                             # shu o'rinning eski shari endi oddiy shar
            if t.kind == "ball" and t.look and t.slot == slot:
                self.puff(t.x, t.y, 6, 0.7)
                t.look = t.slot = None

    # -- bezaklar
    def _bare_top(self):
        """Boshida nima yetishmaydi (kiydirish tartibida)."""
        man = self.man
        parts = (("scarf", man.scarf), ("eyes", all(man.eyes)), ("nose", man.nose),
                 ("smile", all(man.smile)), ("hat", man.hat))
        return [name for name, done in parts if not done]

    def _bring_basket(self):
        """Sovg'a qutisidan bezaklarni oladi: qalpoq savatcha bo'lib turadi."""
        d = self.d
        inside = [k for k in ("scarf", "nose") if self._where(k) == "chest"]
        yield from self._go_down()
        yield from self._open_chest()
        yield from self._from_chest(Thing("hat", angle=180, inside=inside), 23)
        self._hold(-d * 23, -26)
        yield from self._wait(0.25)
        yield from self._basket_up()

    def _basket_up(self):
        yield from self._climb()
        yield from self._walk(self.X(49))
        yield from self._set_basket()

    def _dress(self):
        """Boshini bezaydi: har safar bittadan."""
        yield from self._bring_home()
        need, h = self._bare_top(), self.held
        if h and h.kind == "hat" and need != ["hat"]:    # avval savatcha qilib qo'yadi
            yield from self._basket_up()
            return
        part = h.kind if h and h.kind in need else need[0]
        kind = "coal" if part in ("eyes", "smile") else part
        if h and h.kind != kind:
            yield from self._empty_wings()
        if self.held is None and not (yield from self._fetch(kind)):
            return
        yield from {"scarf": self._scarf, "eyes": self._eyes, "nose": self._nose,
                    "smile": self._smile_line, "hat": self._hat}[part]()

    def _scarf(self):
        d, man = self.d, self.man
        yield from self._near_man()
        self._face(d, d * 5)
        x, y = self._on_man((0, art.NECK))
        yield from self._bring(x, y - 4, 0.7)

        def tie(k):                                      # bo'yniga o'rab, tortib qo'yadi
            self.held.x = x + math.sin(k * math.tau * 1.5) * 2.2 * (1 - k)
            self.held.y = y - 4 * (1 - smooth(k * 1.6))
            self.want["lean"] = d * (5 + 3 * math.sin(k * math.tau * 1.5))
        yield from self._over(1.0, tie)
        man.scarf = True
        self._release()
        yield from self._settle(2)

    def _eyes(self):
        d, man = self.d, self.man
        yield from self._climb()
        near = sorted((i for i in range(2) if not man.eyes[i]), key=lambda i: -art.EYES[i][0] * d)
        for n, i in enumerate(near):                     # avval uzoqdagi ko'zi
            if n:
                self.held = Thing("coal", self.cx + d * 16, self.cy - 20)
                self._hold(d * 22, -26)
                yield from self._wait(0.25)
            self.want["lean"] = d * 7
            x, y = self._on_man(art.EYES[i])
            yield from self._bring(x, y, 0.55)
            man.eyes[i] = True
            self._release()
            yield from self._wait(0.2)

    def _nose(self):
        d, man = self.d, self.man
        yield from self._near_man()
        self._face(d, d * 6)
        x, y = self._on_man(art.NOSE)
        yield from self._bring(x - d * 3, y - 4, 0.55)
        yield from self._bring(x, y, 0.35)
        man.nose = True
        self._release()
        yield from self._settle(2)

    def _smile_line(self):
        d, man = self.d, self.man
        yield from self._climb()
        order = [i for i in (range(5) if d < 0 else range(4, -1, -1)) if not man.smile[i]]
        self.want["lean"] = d * 6
        for i in order:                                  # tabassum: birin-ketin
            x, y = self._on_man(art.SMILE[i])
            if self.held is None:
                self.held = Thing("coal", x - d * 5, y + 4)
            yield from self._bring(x, y, 0.55 if i == order[0] else 0.2)
            man.smile[i] = True
            self.held = None
            self.point = (x - d * 3, y + 2)
            yield from self._wait(0.06)
        self._relax()
        yield from self._wait(0.25)

    def _hat(self):
        """Bo'shagan qalpoqni ag'darib, boshiga kiydiradi."""
        d, man = self.d, self.man
        yield from self._climb()
        if self.basket:
            yield from self._walk(self.X(47))
            self._face(-d, -d * 6)
            self.held, self.basket = self.basket, None
            self.held.inside.clear()
            yield from self._wait(0.35)
            yield from self._bring(self.cx - d * 21, self.cy - 31, 0.5)
            self._face(d)
            self.want["squash"] = 1.04
            yield from self._bring(self.cx + d * 6, self.cy - 54, 1.0, turn=354 if d > 0 else -6)
            self.held.angle = -6.0
        self._hold(d * 6, -54)
        yield from self._walk(self.X(58), 26)
        self._face(d, d * 4)
        self.want["squash"] = 1.06
        x, y = self._on_man((0, art.HAT_Y))
        yield from self._bring(x, y - 9, 0.7, turn=-6.0)
        yield from self._bring(x, self._on_man((0, art.HAT_Y))[1], 0.6)
        man.hat = True
        self._release()
        self.point = (x - d * 12, y - 2)
        self.sparkle(x, y - 10, 6, 0.8)
        yield from self._settle(2)
        self._relax()
        yield from self._wait(0.3)

    def _dress_low(self):
        """Shox qo'llar va tugmalar: yerda turib qo'yiladi."""
        d, man = self.d, self.man
        yield from self._bring_home()
        near, far = (0, 1) if d > 0 else (1, 0)          # archa tomondagi va narigi qo'li
        if self.held and self.held.kind != "twig":
            yield from self._empty_wings()
        armed = self.held or self.extra
        if not all(man.arms) and not armed:
            if isinstance(self._where("twig"), Thing) or self._twigs_left() < 1:
                yield from self._fetch("twig")
            else:
                yield from self._go_down()
                if self.lid_goal < 1:
                    yield from self._open_chest()
                yield from self._twigs(min(2 - sum(man.arms), self._twigs_left()))
        elif not man.arms[near] and armed:
            yield from self._arm(-d, 44)
        elif not all(man.buttons) and self.held is None:
            yield from self._buttons()
        elif not man.arms[far] and armed:
            yield from self._arm(d, 136)
        else:                                            # ortiqcha shox
            yield from self._empty_wings()

    def _twigs(self, n):
        d = self.d
        yield from self._from_chest(Thing("twig", side=-d), 9)
        if n > 1:
            self.extra = Thing("twig", self.held.x, self.held.y, -d)
            self._extra_off = [self.held.x - self.cx, self.held.y - self.cy]
        self._hold(-d * 15, -19)
        yield from self._wait(0.35)
        self.lid_goal = 0.0
        yield from self._wait(0.45)

    def _arm(self, way, u):
        """Shoxni pastdan ko'tarib, o'rta sharga o'rnatadi."""
        toward = 1 if way == -self.d else -1             # qor bola qaysi tomonda
        yield from self._down()
        yield from self._walk(self.X(u))
        self._face(self.d * toward)
        if self.held is None:                            # qo'ltig'idagi ikkinchi shox
            yield from self._wait(0.25)
            self.held, self.extra = Thing("twig", self.cx, self.cy - 15, way), None
        self.held.side = way
        self._hold(self.d * toward * 15, -19)
        yield from self._wait(0.5)
        a = math.radians(-18)
        x, y = self._on_man((way * (art.ARM_X + art.GRIP * math.cos(a)), art.ARM_Y - art.GRIP * math.sin(a)))
        self.want["squash"], self.want["look_y"] = 1.06, -0.8
        yield from self._bring(x + way * 6, y + 3, 0.8, turn=-18)
        yield from self._bring(x, y, 0.35)
        man, which = self.man, 0 if way < 0 else 1
        man.arms[which], man.lift[which] = True, self._arm_rest(which)
        self._release()
        yield from self._settle(1)
        self._relax()

    def _arm_rest(self, which):
        """Shox qo'lning turishi: tayyor bo'lgach yuqoriga ko'tariladi."""
        return (30.0, 24.0)[which] if self.proud else -18.0

    def _buttons(self):
        d, man = self.d, self.man
        yield from self._down()
        yield from self._walk(self.X(MAN_U + 24))
        self._face(-d, -d * 4)
        yield from self._wait(0.35)
        for i, spot in enumerate(art.BUTTONS):
            if man.buttons[i]:
                continue
            self.held = Thing("coal", self.cx - d * 17, self.cy - 20)
            self._hold(-d * 20, -24)
            yield from self._wait(0.22)
            self.want["squash"] = 1.05 if i == 0 else 1.0
            yield from self._bring(*self._on_man(spot[:2]), 0.45)
            man.buttons[i] = True
            self._release()
            yield from self._wait(0.12)
        self._relax()

    def _joy(self):
        man = self.man
        yield from self._empty_wings()
        yield from self._down()
        yield from self._walk(self._beside(64), 38)
        side = sign(self.man_x - self.cx)
        self._face(side)
        self.want["look_y"] = -0.5
        yield from self._wait(0.9)
        self.cheer = 1.0

        low, red = list(man.lift), man.blush

        def wake(k):                                     # qor bola jonlanadi
            man.blush = lerp(red, 1.0, smooth(k))
            e = out_back(k, 1.4)
            man.lift = [lerp(low[0], 30, e), lerp(low[1], 24, e)]
        self.sparkle(self.man_x, self._man_y() + art.Y_HEAD - 22, 12, 1.4)
        yield from self._over(0.9, wake)
        man.blush, self.proud = 1.0, True
        self.until = self.t + LIFE
        man.happy, self._wave = True, 0.0
        self.pose.happy = True
        self.want["look"] = side * 0.45
        self.want["hands"] = [(-23, -33), (23, -33)]
        yield from self._hop(2, 12)
        self.bits.append(["heart", self.cx, self.cy - 65, 0, -12, 5.2, 0.0, 1.8, QColor("#E5735A")])
        yield from self._wait(1.7)
        man.happy = False
        self._relax()
        self._face(side * 0.3)

    def _undress(self):
        """Bezaklarni avaylab qutiga qaytaradi, keyingi qor bolaga kerak bo'ladi. Har safar bittadan."""
        d, man, h = self.d, self.man, self.held
        yield from self._bring_home()
        self._relax()
        lying = [t for t in self.loose if t.kind in ("hat", "scarf", "nose") and not t.busy]
        if h and h.kind in ("nose", "scarf") and self.basket:
            yield from self._near_basket()
            yield from self._into_basket()
        elif h and h.kind in ("nose", "scarf", "hat"):
            yield from self._go_down()
            self._face(-d)
            self.lid_goal = 1.0
            yield from self._wait(0.7)
            yield from self._into_chest()
            yield from self._close_chest()
        elif h:
            yield from self._empty_wings()
        elif man.hat:
            yield from self._hat_off()
        elif man.nose or man.scarf:
            kind, spot = ("nose", art.NOSE) if man.nose else ("scarf", (0, art.NECK))
            yield from self._climb()
            yield from self._walk(self.X(57), 30)
            self._face(d, d * 5)
            x, y = self._on_man(spot)
            self.point = (x - d * 2, y)
            yield from self._wait(0.45)
            self.point, self.held = None, Thing(kind, x, y, d)
            setattr(man, kind, False)
            yield from self._bring(x - d * 6, y - 5, 0.35)
            self._hold(d * 24, -28)
        elif self.basket:
            yield from self._near_basket()
            self._face(-d, -d * 6)
            self.held, self.basket = self.basket, None
            yield from self._wait(0.3)
            yield from self._bring(self.cx - d * 23, self.cy - 26, 0.5)
            self._hold(-d * 23, -26)
        elif lying:
            yield from self._pick_thing(lying[0])
        else:
            self.undressing = self.proud = False
            self.until, self.melting = None, 0.0

    def _hat_off(self):
        """Qalpog'ini yechib, qutilar ustiga savatcha qilib qo'yadi."""
        d, man = self.d, self.man
        yield from self._climb()
        yield from self._walk(self.X(58))
        self._face(d, d * 4)
        self.want["squash"] = 1.05
        self.point = self._on_man((-d * 12, art.HAT_Y + 1))
        yield from self._wait(0.45)
        x, y = self._on_man((0, art.HAT_Y))
        self.point, self.held, man.hat = None, Thing("hat", x, y, angle=-6), False
        yield from self._bring(x, y - 10, 0.5)
        yield from self._bring(self.cx + d * 6, self.cy - 54, 0.6)
        self._hold(d * 6, -54)
        yield from self._walk(self.X(50), 26)
        yield from self._bring(self.cx - d * 20, self.cy - 30, 0.95, turn=-180 if d > 0 else 180)
        self.held.angle = 180.0
        yield from self._set_basket()

    def _wave_hand(self, seconds):
        self._face(0.0)
        t = 0.0
        while t < seconds:
            t += yield
            s = math.sin(t * 12) * 5
            hand = (23.5 + s * 0.6, -37 + abs(s) * 0.2)
            self.want["hands"] = [REST[0], hand] if self.d < 0 else [(-hand[0], hand[1]), REST[1]]
        self._relax()

    # -- qor bola tayyor: tinch, chalg'itmaydigan hayot
    def _live(self):
        start, last = self.t, None
        calm = [self._stand, self._stand, self._stand, self._stroll, self._say_hi,
                self._watch_tree, self._catch, self._care, self._nap]
        yield from self._empty_wings()
        yield from self._stand()
        while self.t < self.until:
            pick = self.rnd.choice([c for c in calm if (c != last or c == self._stand)
                                    and (c != self._nap or self.t > start + 45)])
            last = pick
            self._relax()
            yield from pick()
        self.undressing = True

    def _visit(self, u, level=0):
        if level > self.level:
            yield from self._climb()
        elif level < self.level:
            yield from self._down()
        yield from self._walk(self.X(u), 32)

    def _stand(self):
        self._relax()
        t, span = 0.0, self.rnd.uniform(9, 18)
        glance, turn = 0.0, self.rnd.uniform(2, 4)
        while t < span:
            t += yield
            if t > turn:
                turn = t + self.rnd.uniform(2.2, 5.0)
                glance = self.rnd.choice((0.0, 0.0, -0.7, 0.7))
            near = self._cursor_look()
            self.want["look"], self.want["look_y"] = near if near else (glance, 0.0)

    def _cursor_look(self):
        """Kursor yaqin bo'lsa, ko'zi bilan kuzatadi."""
        if not self.cursor:
            return None
        dx, dy = self.cursor[0] - self.cx, self.cursor[1] + 31 - self.cy
        if math.hypot(dx, dy) > 460:
            return None
        return max(-1.0, min(1.0, dx / 130)), max(-1.0, min(1.0, dy / 130))

    def _stroll(self):
        spots = [(146, 0), (184, 0), (222, 0), (46, 2)]
        u, level = self.rnd.choice([s for s in spots if s[1] != self.level or abs(s[0] - self.u) > 20])
        yield from self._visit(u, level)
        self._face(0.0)
        yield from self._wait(1.2)

    def _say_hi(self):
        yield from self._wave_hand(1.7)
        self._wave = 0.0
        yield from self._wait(2.4)

    def _watch_tree(self):
        yield from self._visit(self.rnd.choice((142, 160)))
        self._face(-self.d)
        self.want["look_y"] = -1.0
        yield from self._wait(1.4)
        self.pose.happy, self.cheer = True, max(self.cheer, 0.6)
        self.want["hands"] = [(-22, -30), (22, -30)]
        yield from self._hop(1, 9)
        yield from self._wait(1.6)
        self._relax()
        self._face(0.0)

    def _care(self):
        """Qor bolaga qarab qo'yadi."""
        yield from self._down()
        yield from self._walk(self._beside(41), 32)
        side = sign(self.man_x - self.cx)
        yield from self._pat(side, self.man_x - side * 20, self._man_y() - 32, 3)
        self.pose.happy = True
        self.bits.append(["heart", self.cx, self.cy - 65, 0, -12, 4.4, 0.0, 1.8, QColor("#E5735A")])
        yield from self._wait(1.4)
        self._relax()
        yield from self._visit(self.rnd.choice((146, 184)))
        self._face(0.0)

    def _catch(self):
        self._face(0.0)
        self.want["look_y"] = -1.0
        yield from self._wait(1.1)
        self.want["hands"] = [(-19, -40), (19, -40)]
        yield from self._hop(2, 10)
        self.pose.happy = True
        yield from self._wait(0.9)
        self._relax()

    def _nap(self):
        self._face(0.0)
        self.want["squash"] = 0.93
        self.want["hands"] = [(-16.5, -7), (16.5, -7)]
        t, zed, span = 0.0, 1.5, self.rnd.uniform(14, 24)
        while t < span:
            t += yield
            self.pose.blink = max(0.1, 1 - t * 1.6)
            self._blink_t = None
            self._next_blink = 1.0
            self.want["squash"] = 0.925 + 0.018 * math.sin(t * 1.9)
            if t > zed:
                zed = t + 2.1
                self.bits.append(["zed", self.cx + 15, self.cy - 50, 6, -11, 3.1, 0.0, 2.6, None])
        self.pose.blink = 1.0
        self.want["squash"] = 1.06
        self.want["hands"] = [(-24, -30), (24, -30)]          # kerishadi
        yield from self._wait(0.7)

    # ---------------------------------------------------------------- kadr
    def update(self, dt, wind=0.0):
        self.t += dt
        self._hand_step(dt)
        self._run_acts(dt)
        self._ride()
        self._story.send(dt)
        self._props(dt)
        self._follow(dt)
        self._smooth_pose(dt)
        self._blinks(dt)
        self.cheer = max(0.0, self.cheer - dt / 4.5)
        self.pose.dizzy = self.dizzy > 0
        if not self.hand:
            self.dizzy = max(0.0, self.dizzy - dt)
        lid = max(self.lid_goal, 1.0 if self.t < self.lid_until else 0.22 if self.peep else 0.0)
        if self.lid != lid:
            step = dt / 0.55
            self.lid = max(self.lid - step, min(self.lid + step, lid))
        man = self.man
        man.sway = 3.5 * math.sin(self.t * 1.25) + wind * 0.16
        if self.melting is not None:
            self._melt(dt)
        if self._wave is not None:                        # qor bola qo'l silkitadi
            self._wave += dt
            k = smooth(self._wave / 0.4) * smooth((3.0 - self._wave) / 0.5)
            which = 1 if self.d > 0 else 0
            rest = self._arm_rest(which)
            man.lift[which] = rest + k * (34 + 13 * math.sin(self._wave * 9))
            man.tilt = self.d * 4.5 * k
            if self._wave > 3.0:
                self._wave, man.lift[which], man.tilt = None, rest, 0.0
        if self.visible and not self.busy:
            self.pose.snow = min(1.0, self.pose.snow + dt / 75)
        alive = []
        for b in self.bits:
            b[6] += dt
            if b[6] >= b[7]:
                continue
            b[1] += b[3] * dt
            b[2] += b[4] * dt
            if b[0] in ("puff", "spark"):
                b[3] *= 1 - 2.2 * dt
                b[4] += (60 if b[0] == "puff" else 34) * dt
            elif b[0] in ("zed", "note"):
                b[1] += math.sin(b[6] * 3) * 0.18
            elif b[0] == "clod":
                b[4] += 520 * dt
                if b[4] > 0 and b[2] > self._surface(0, b[1]):
                    self.ground.add(b[1], b[5] * 0.12, 1)
                    continue
            alive.append(b)
        self.bits = alive

    def _melt(self, dt):
        """Qor bola asta erib, yerdagi qorga qo'shiladi."""
        man = self.man
        self.melting += dt / 5.0
        man.melt = smooth(self.melting)
        if self.rnd.random() < dt * 7:
            self.ground.add(self.man_x + self.rnd.uniform(-34, 34), 0.4, 7)
            self.puff(self.man_x + self.rnd.uniform(-26, 26), self._man_y(), 1, 0.6)
        if self.melting >= 1:
            self.melting = None
            man.strip()
            self.man_x, self.man_up, self.man_lean = self.home, 0.0, 0.0
            self.outfit += 1
            man.outfit = art.OUTFITS[self.outfit % len(art.OUTFITS)]

    def _follow(self, dt):
        """Qanotidagi narsa pingvincha bilan birga yuradi, qanotlari esa uni quchoqlaydi."""
        h, s = self.held, self.pose
        if h is not None and self.grip:
            for i in (0, 1):
                self._off[i], self._off_v[i] = glide(self._off[i], self.grip[i], self._off_v[i], 0.2, dt)
            self._low += (self.cy - self._low) * (1 - math.exp(-26 * dt))      # og'irligi seziladi
            self._low = clamp(self._low, self.cy - 9, self.cy + 9)
            turn = 1 - min(1.0, abs(self._off[0]) / max(8.0, abs(self.grip[0])))
            wob = math.sin(s.step) * s.stride
            h.x = self.cx + self._off[0] + wob * 1.1
            h.y = self._low + self._off[1] + turn * (9 if h.kind == "ball" else 3) - abs(wob) * 1.2
        if self.extra is not None:                       # ikkinchi shox qo'ltig'ida
            k = 1 - math.exp(-6 * dt)
            back = -1 if s.look > 0 else 1
            self._extra_off[0] += (back * 9.0 - self._extra_off[0]) * k
            self._extra_off[1] += (-24.0 - self._extra_off[1]) * k
            self.extra.x, self.extra.y = self.cx + self._extra_off[0], self.cy + self._extra_off[1]
            self.extra.side = back
            self.extra.angle += (52 - self.extra.angle) * k
        if h is not None:
            self._grasp(h.kind, *self._local(h.x, h.y), getattr(h, "r", 0.0))
        elif self.point is not None:
            self._grasp("point", *self._local(*self.point), 0.0)

    def _grasp(self, kind, x, y, r):
        """Qanotlar joyi. Narsa yon tomonda: yaqin qanot oldindan, uzoqdagisi gavda ortidan;
        o'rtada (burilayotganda): ikkalasi oldidan; boshi uzra: ikki yonidan tepaga."""
        s = 1 if x >= 0 else -1
        rest = REST[0] if s > 0 else REST[1]
        if kind == "ball":
            left, right = (x - r * 0.62 - 2, y + r * 0.5), (x + r * 0.62 + 2, y + r * 0.5)
            near, far = (x - s * r * 0.22, y + r * 0.62), (x + s * r * 0.1, y - r * 0.5)
        elif kind == "hat":
            left, right = (x - 11, y + 5), (x + 11, y + 5)
            upright = math.cos(math.radians(self.held.angle)) > 0
            near = (x - s * 12.5, y + 1.5) if upright else (x - s * 7.5, y + 7)
            far = rest if upright else (x + s * 4, y + 3)
        elif kind == "scarf":
            left, right = (x - 9, y + 4), (x + 9, y + 4)
            near, far = (x - s * 5, y + 5), (x + s * 5, y + 2)
        elif kind == "twig":
            left, right = (x - 6, y + 0.5), (x + 6, y + 0.5)
            near, far = (x, y + 0.8), rest
        else:                                            # ko'mir, sabzi yoki shunchaki tegish
            left, right = (x - 1.5, y + 1.2), (x + 1.5, y + 1.2)
            near, far = (x - s * (0.8 if kind != "nose" else -4.0), y + 1.0), rest
        k = smooth((abs(x) - 4) / 14)
        if s > 0:
            left, right = mix(left, far, k), mix(right, near, k)
        else:
            left, right = mix(left, near, k), mix(right, far, k)
        middle = 1.0 if abs(x) < 6 else 0.0
        front = [middle, 1.0] if s > 0 else [1.0, middle]
        if kind == "hat":
            high = smooth((-y - 38) / 10) * (1 - smooth((abs(x) - 14) / 10))
            left, right = mix(left, (x * 0.4 - 17.5, -49.5), high), mix(right, (x * 0.4 + 17.5, -49.5), high)
            if high > 0.4:
                front = [0.0, 0.0]
        self.want["hands"], self.want["front"] = [left, right], front

    def _smooth_pose(self, dt):
        s, w = self.pose, self.want

        def ease(cur, goal, rate):
            return cur + (goal - cur) * (1 - math.exp(-rate * dt))
        s.look = ease(s.look, w["look"], 8)
        s.look_y = ease(s.look_y, w["look_y"], 8)
        s.lean = ease(s.lean, w["lean"], 8)
        s.squash = ease(s.squash, w["squash"], 18)
        s.stride = ease(s.stride, w["stride"], 11)
        for name, rate in (("dangle", 10), ("open", 15), ("wide", 12)):
            setattr(s, name, ease(getattr(s, name), w[name], rate))
        if not self.aloft:                                # gavdasi to'g'rilanadi yoki yotadi
            self._turn_v += ((self.turn_goal - self.turn) * 170 - self._turn_v * 23) * dt
            self.turn += self._turn_v * dt
            if not self.turn_goal and abs(self.turn) < 0.1 and abs(self._turn_v) < 1:
                self.turn = self._turn_v = 0.0
        rate = 70 if self.brisk else 17 if self.held is None else 26
        s.hands = [(ease(h[0], g[0], rate), ease(h[1], g[1], rate))
                   for h, g in zip(s.hands, w["hands"])]
        s.front = [ease(f, g, 14) for f, g in zip(s.front, w["front"])]
        # popuk prujinadek orqada qoladi
        goal = max(-3.2, min(3.2, -self.vx * 0.055))
        for _ in range(2):
            h = dt / 2
            self._flop_v += ((goal - s.flop) * 120 - self._flop_v * 9) * h
            s.flop += self._flop_v * h

    def _blinks(self, dt):
        self._next_blink -= dt
        if self._next_blink <= 0 and self._blink_t is None:
            self._blink_t = 0.0
        if self._blink_t is not None:
            self._blink_t += dt
            k = self._blink_t / 0.17
            self.pose.blink = 1 - math.sin(min(1.0, k) * math.pi)
            if k >= 1:
                self.pose.blink, self._blink_t = 1.0, None
                self._next_blink = self.rnd.uniform(2.2, 5.5)
        if self.busy:                                     # hali jonlanmagan
            return
        self._man_blink -= dt
        if self._man_blink <= 0 and self._man_blink_t is None:
            self._man_blink_t = 0.0
        if self._man_blink_t is not None:
            self._man_blink_t += dt
            k = self._man_blink_t / 0.2
            self.man.blink = 1 - math.sin(min(1.0, k) * math.pi)
            if k >= 1:
                self.man.blink, self._man_blink_t = 1.0, None
                self._man_blink = self.rnd.uniform(4, 9)

    # ---------------------------------------------------------------- chizish
    # Har biri o'z rasmida chiziladi. Eni va bo'yi 4 ga karralidan 1 kam: rasm hajmi siljiganda o'zgarmaydi.
    @property
    def carried(self):
        """Sichqonchadagi narsa."""
        return self.hand.thing if self.hand else None

    @property
    def high(self):
        """Pingvincha havoda yoki oyna ustida: u yerdagi qorning orqasida emas."""
        return self.aloft or self.level == ROOF

    def lifted(self, t):
        return t is not self.ball and t is not self.basket and self._rest_y(t) - t.y > 4

    @property
    def digging(self):
        """Yerdagi qor hozir tez o'zgaryaptimi."""
        return bool(self.ball or self.turn_goal or self.hand and self.hand.lifted or self.up < 0 and not self.level)

    def props(self):
        """Pingvincha va qor boladan boshqa ko'rinadigan narsalar, orqadagisidan boshlab."""
        return [t for t in (self.basket, *self.loose, self.ball, self.carried) if t]

    def paint(self, p):
        """Butun sahna bittada (sinovlar uchun; dasturda qatlamlarga bo'linadi)."""
        if self.visible and self.behind:
            self.paint_penguin(p)
        if self.man.balls:
            self.paint_man(p)
        for t in self.props():
            if t is not self.carried:
                self.paint_prop(p, t)
        if self.visible and not self.behind:
            self.paint_penguin(p)
        if self.carried:
            self.paint_prop(p, self.carried)
        self.paint_bits(p, self.bits)

    def paint_man(self, p):
        man, y = self.man, self._man_y()
        if self.man_up < 30:
            k = 1 - self.man_up / 30
            art.ground_shadow(p, self.man_x + 3, y + self.man_up - 1.5, 33 * (1 + 0.25 * man.melt), (1 - man.melt) * k)
        p.save()
        p.translate(self.man_x, y)
        p.rotate(self.man_lean)
        art.snowman(p, man)
        p.restore()

    def paint_prop(self, p, t):
        """Qor shari yoki bezak."""
        if t.kind != "ball":
            self._paint_thing(p, t)
            return
        y = self._rest_y(t) if t is self.ball else t.y
        if t is not self.held:
            low = self._rest_y(t) - y                     # yerdan qancha balandda
            if low < 30:
                art.ground_shadow(p, t.x + 1, y + low + t.r - 1, t.r * 1.25, 0.9 * (1 - low / 30))
        if t.look:
            p.save()
            p.translate(t.x, y)
            t.look.sway = self.man.sway
            art.piece(p, t.slot, t.look)
            p.restore()
        else:
            art.snowball(p, t.x, y, t.r, t.spin, t.squash, MARKS)

    def paint_penguin(self, p):
        x, y = self.cx, self.cy
        if self._air is None and self.level != ROOF:
            up = max(0.0, self.up)
            k = 1 / (1 + up * 0.05) * (0.7 if self.level else 1.0)
            art.ground_shadow(p, x, y + self.up - 1, 25 * k, k)
        p.save()
        if self.turn:
            p.translate(x, y + self.turn_at)
            p.rotate(self.turn)
            p.translate(-x, -y - self.turn_at)
        if self.extra:
            self._paint_thing(p, self.extra)
        if self.pose.dizzy:
            self._paint_stars(p, x, y, False)
        p.save()
        p.translate(x, y)
        art.penguin(p, self.pose)
        p.restore()
        if self.held:
            self.paint_prop(p, self.held)
        p.save()
        p.translate(x, y)
        art.penguin_wings(p, self.pose)
        p.restore()
        if self.pose.dizzy:
            self._paint_stars(p, x, y, True)
        p.restore()

    def _paint_stars(self, p, x, y, front):
        """Boshi aylanganda atrofida yulduzchalar aylanadi."""
        for i in range(4):
            a = self.t * 4.2 + i * math.tau / 4
            if (math.sin(a) > 0) == front:
                art.bit(p, "spark", x + math.cos(a) * 21, y - 50 + math.sin(a) * 5.5, 4.3 + math.sin(a) * 0.9,
                        color=QColor("#FFD25E"), turn=self.t * 90 + i * 30)

    def _paint_thing(self, p, t):
        if t.rim is None:
            self._thing(p, t)
        else:                                             # quti ichidagi qismi ko'rinmaydi
            part(p, None, t.x - 60, t.rim - 120, 120, 120, lambda q: self._thing(q, t))

    def _thing(self, p, t):
        p.save()
        p.translate(t.x, t.y)
        art.item(p, t.kind, t.outfit or self.man.outfit, t.side, t.angle, self.man.sway, t.inside)
        p.restore()

    @staticmethod
    def paint_bits(p, bits):
        """Qor changi, yulduzcha, yurakcha: ulg'ayadi va so'nadi."""
        for kind, x, y, _, _, size, age, life, color in bits:
            k = min(1.0, age / life)
            if kind == "puff":
                art.bit(p, kind, x, y, size * (0.7 + 0.9 * k), (1 - k) ** 1.2)
            elif kind == "clod":
                art.bit(p, kind, x, y, size)
            elif kind == "mist":
                art.bit(p, kind, x, y, size * (1 + 1.6 * k), math.sin(k * math.pi))
            elif kind == "spark":
                art.bit(p, kind, x, y, size * (1 - 0.6 * k), 1 - k ** 2, color, age * 120)
            elif kind == "heart":
                art.bit(p, kind, x + math.sin(age * 4) * 2, y, size * min(1.0, out_back(age / 0.3)),
                        (1 - k) * 2.2, color)
            elif kind == "note":
                art.bit(p, kind, x, y, size, min(1.0, (1 - k) * 2.4, age / 0.15), color)
            elif kind == "zed":
                art.zed(p, x, y, size * (0.7 + 0.7 * k), math.sin(k * math.pi))
