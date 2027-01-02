"""Sichqoncha bilan o'ynash.

- Pingvinchani ko'tarish, silash, bosish, oyna ustiga o'tqazish
- Yerdagi qordan shar yumalatib, qor bolani o'zi yasash, bezash va ko'chirish

Scene shu sinfdan meros oladi. Tashqaridan uchta narsa chaqiriladi: at() - kursor tagida nima bor,
press() - tugma bosildi, release() - qo'yib yuborildi. Kursor joyi har kadrda `mouse` ga yoziladi.
"""
import math

import singing

from PySide6.QtGui import QColor

import art_actors as art
import art_gifts as gifts
from moves import (FAR_U, REST, ROOF, SLOT_R, SLOT_Y, Ball, Thing, clamp, inside, lerp, sign, smooth)

HEART = QColor("#E5735A")
QUIET = 8.0                 # foydalanuvchi qor bolaga qo'l urgach, pingvincha shuncha kutadi (sekund)
FALL = 680.0                # pingvinchaning eng katta tushish tezligi (piksel/sekund)
PLOP = 320.0                # shundan tez tushsa, qorga botib o'tirib qoladi
SKID = 120.0                # yon tomonga shundan tez uchib tushsa, qornida sirpanadi


class Hold:
    """Sichqoncha ushlagan narsa."""

    def __init__(self, target, x, y):
        self.kind, self.what = target                    # at() qaytargan juftlik
        self.x = self.x0 = x
        self.y = self.y0 = y
        self.vx = self.vy = self.t = 0.0                 # kursor tezligi (silliqlangan) va vaqt
        self.dx = self.dy = self.dust = 0.0              # narsa kursordan qancha chetda
        self.thing, self.lifted = None, False


class Play:
    def _play_init(self):
        self.hand = self.hover = None                    # ushlangan narsa; kursor tagidagi narsa
        self.mouse = (0.0, 0.0)
        self.loose, self.acts = [], []                   # yerda yotgan narsalar; o'zi bajariladigan harakatlar
        self.quiet, self.applause = 0.0, False
        self.aloft = self.brisk = False                  # havodami; qanotlari tez harakatdami
        self.turn, self._turn_v, self.turn_goal, self.turn_at = 0.0, 0.0, 0.0, -50.0
        self._toss = (0.0, 0.0)
        self.man_up, self.man_lean, self.man_air = 0.0, 0.0, False
        self.roofs, self.base_y = [], 800.0              # qorli oynalar; yer chizig'i ekranda qayerda
        self.perch, self._ride_x = None, 0.0             # pingvincha turgan oyna
        self.dizzy = 0.0
        self.peep, self.lid_until = False, 0.0
        self._pokes, self._deck, self._teased = [], [], 0
        self._last_penguin_click = -10.0
        self._rub_x, self._rub_way, self._rub_path, self._rub_turns, self._fond = None, 0, 0.0, [], 0.0

    # ---------------------------------------------------------------- nimani ushlasa bo'ladi
    def at(self, x, y):
        """Shu nuqtada ushlasa bo'ladigan narsa: (turi, qaysi) yoki None."""
        for t in reversed(self.loose):
            if not t.busy and self._over_prop(t, x, y):
                return "prop", t
        for t in (self.held, self.ball):
            if t and t.kind in ("ball", "hat") and t.rim is None and self._over_prop(t, x, y):
                return "prop", t
        if self.visible and not self.behind and not self.aloft:
            lying = abs(self.turn) > 30
            if inside(x - self.cx, y - self.cy + (20 if lying else 27), 30 if lying else 20, 23 if lying else 32):
                return "penguin", None
        if self.melting is None:
            part = self._over_man(x, y)
            if part is not None:
                return ("man", None) if part == "man" else ("part", part)
            if self.basket and self._over_prop(self.basket, x, y):
                return "prop", self.basket
            if self.t > 3 and abs(x - self.X(gifts.CHEST_U)) < 14 and self._rim() - 9 < y < self.shelf + 1:
                return "chest", None
        if -self.ground.height(x) - 2 < y < -4 and (
                self.collect_snow or 72 < (x - self.tree_x) * self.d < FAR_U + 40):
            return "snow", None
        return None

    def _over_prop(self, t, x, y):
        dx, dy = x - t.x, y - (self._rest_y(t) if t is self.ball else t.y)
        if t.kind == "ball":
            if t.look and t.look.hat and inside(dx, dy + 19, 13, 13):
                return True
            return t.r > 5.5 and math.hypot(dx, dy) <= t.r + 3
        if t.kind == "hat":
            return inside(dx, dy + 8 * math.cos(math.radians(t.angle)), 16, 13)
        cx, cy, rx, ry = {"scarf": (0, 4, 14, 12), "nose": (4 * t.side, 0, 11, 8), "twig": (0, 0, 16, 9),
                          "coal": (0, 0, 7, 7)}[t.kind]
        return inside(dx - cx, dy - cy, rx, ry)

    def _over_man(self, x, y):
        """Qor bolaning qaysi qismi: hat, nose, scarf, 0 yoki 1 (qo'llari), top (ustki shar) yoki man."""
        man = self.man
        if not man.balls or self.man_air:
            return None
        x, y = x - self.man_x, y - self._man_y()
        if man.balls == 3:
            if man.hat and inside(x, y - art.HAT_Y + 9, 14, 11.5):
                return "hat"
            if man.nose and inside(x - art.NOSE[0] - man.side * 6, y - art.NOSE[1], 8, 4.6):
                return "nose"
        for i, side in enumerate((-1, 1)):
            if man.arms[i]:
                a = math.radians(man.lift[i])            # shox bo'ylab va ko'ndalang masofa
                ax, ay = (x * side - art.ARM_X), y - art.ARM_Y
                along, across = ax * math.cos(a) - ay * math.sin(a), ax * math.sin(a) + ay * math.cos(a)
                if 3 < along < 26 and abs(across) < 5.5:
                    return i
        if man.scarf and inside(x, y - art.NECK - 3, 13.5, 7):
            return "scarf"
        for slot in range(man.balls - 1, -1, -1):
            if math.hypot(x, y - SLOT_Y[slot]) < SLOT_R[slot] + 1:
                return "top" if slot == man.balls - 1 else "man"
        return None

    # ---------------------------------------------------------------- bosish, sudrash, qo'yib yuborish
    def press(self, target, x, y):
        self.let_go()
        self.mouse, self.hand = (x, y), Hold(target, x, y)

    def release(self):
        h = self.hand
        if h and not h.lifted:
            self.hand = None
            self._click(h)
        else:
            self.let_go()

    def let_go(self):
        """Ushlab turgan narsasini qo'yib yuboradi."""
        h, self.hand = self.hand, None
        if not h or not h.lifted:
            return
        if h.kind == "penguin":
            self._toss = h.vx, h.vy                      # _carried buni ko'rib, tushishni boshlaydi
        elif h.kind == "man":
            self._act(self._man_down())
        elif h.thing:
            self._drop(h.thing, h)

    def _click(self, h):
        if h.kind == "penguin":
            if self.t - self._last_penguin_click <= 0.48:
                self._last_penguin_click = -10.0
                singing.play()
                self._replan(self._dance())
            else:
                self._last_penguin_click = self.t
                self._poke()
        elif h.kind in ("man", "part"):
            self._tease()
        elif h.kind == "chest":
            self.lid_until, self.cheer = self.t + 1.4, max(self.cheer, 0.7)
            self.sparkle(self.X(gifts.CHEST_U), self._rim() - 8, 9, 0.9)
        elif h.kind == "snow":
            self.puff(h.x0, -self.ground.height(h.x0), 7, 0.7)
        elif h.what in self.loose and h.what.kind == "ball":
            self._act(self._wobble(h.what, 0.6))

    def _hand_step(self, dt):
        """Har kadrda: ushlangan narsa kursor ortidan boradi."""
        self._feel(dt)
        self.peep = bool(self.hover and self.hover[0] == "chest")
        h = self.hand
        if h is None:
            return
        x, y = self.mouse
        k = 1 - math.exp(-16 * dt)
        h.vx += ((x - h.x) / max(dt, 1e-3) - h.vx) * k
        h.vy += ((y - h.y) / max(dt, 1e-3) - h.vy) * k
        h.x, h.y = x, y
        h.t += dt
        if not h.lifted:
            if math.hypot(x - h.x0, y - h.y0) < 4 and not (h.kind == "penguin" and h.t > 0.3):
                return
            h.lifted = True
            self._begin(h)
        if self.hand is h and h.kind == "man":
            self._carry_man(h, dt)
        elif self.hand is h and h.thing:
            self._carry(h, dt)

    def _begin(self, h):
        """Bosib turib surdi: narsa joyidan olinadi."""
        if h.kind == "penguin":
            self._stop()
            if self.held and self.held.kind == "ball":   # og'ir sharni tashlab yuboradi
                self._lay(self.held, True)
                self._release()
            self._start(self._lifted(h))
            return
        if h.kind == "man":
            h.dx, h.dy = self.man_x - h.x0, self._man_y() - h.y0
            self.man_air, self._wave, self.man.tilt = True, None, 0.0
        else:
            t = h.thing = self._take(h)
            if t is None:
                self.hand = None
                return
            t.rest, h.dx, h.dy = False, t.x - h.x, t.y - h.y
        self._touched()

    def _touched(self):
        """Foydalanuvchi qor bola bilan ovora: pingvincha bir oz kutib turadi."""
        self.quiet, self.undressing = self.t + QUIET, False
        if self.until is not None:
            self.until = max(self.until, self.t + 150)
        self._replan()

    def _user_busy(self):
        if self.hand and self.hand.lifted and self.hand.kind != "penguin":
            return True
        return self.t < self.quiet and not self.man.whole()

    def _take(self, h):
        """Ushlangan narsani joyidan oladi."""
        man, t = self.man, h.what
        if h.kind == "snow":
            t = Ball(h.x0, 2.5)
            t.y = self._rest_y(t)
            return t
        if h.kind == "chest":
            kind = self._gift()
            if not kind:
                return None
            self.lid_until = self.t + 1.2
            return Thing(kind, self.X(gifts.CHEST_U), self._rim() - 8, self.d)
        if h.kind == "prop":
            if t in self.loose:
                self.loose.remove(t)
            elif t is self.ball:
                t.y, self.ball = self._rest_y(t), None
            elif t is self.held:
                self.held = self.grip = None
            elif t is self.basket:
                self.basket = None
            else:                                        # shu orada boshqa joyga o'tib ketdi
                return None
            if t.kind == "hat":
                self._spill(t)
                t.angle = (t.angle + 180) % 360 - 180
            return t
        if t == "top":
            slot = man.balls - 1
            b = Ball(self.man_x, SLOT_R[slot])
            b.y, b.spin = self._man_y() + SLOT_Y[slot], man.spin[slot]
            b.look = man.split()
            b.slot = slot if b.look else None
            return b
        if t in (0, 1):
            side, a = (-1, 1)[t], math.radians(man.lift[t])
            man.arms[t] = False
            return Thing("twig", *self._arm_spot(side, a), side, man.lift[t])
        setattr(man, t, False)
        man.tip = 0.0
        spot = {"hat": (0, art.HAT_Y), "nose": art.NOSE, "scarf": (0, art.NECK)}[t]
        return Thing(t, *self._on_man(spot), man.side, -6.0 if t == "hat" else 0.0)

    def _gift(self):
        """Qutidan navbati bilan nima chiqadi: avval hozir taqsa bo'ladigani."""
        man, twigs = self.man, self._twigs_left() > 0
        face, body = man.balls == 3, man.balls >= 2
        here = [k for k in ("scarf", "nose", "hat") if self._where(k) == "chest"]
        for kind, ready in (("scarf", face), ("coal", face and not all(man.eyes)), ("nose", face),
                            ("coal", face and not all(man.smile)), ("hat", face), ("twig", body and twigs),
                            ("coal", body and not all(man.buttons))):
            if ready and (kind in here or kind in ("coal", "twig")):
                return kind
        return here[-1] if here else "twig" if twigs else None

    # ---------------------------------------------------------------- narsani olib yurish
    def _carry(self, h, dt):
        t = h.thing
        k = math.exp(-9 * dt)
        h.dx, h.dy = h.dx * k, h.dy * k                  # asta kursorning o'ziga keladi
        x, y = h.x + h.dx, h.y + h.dy
        spot = self._spot(t)
        if spot:                                         # joyiga yaqinlashsa, o'zi tortiladi
            gap, reach = math.hypot(spot[0] - x, spot[1] - y), self._reach_of(t)
            pull = 0.8 * smooth(1.25 - 1.25 * gap / reach)
            x, y = lerp(x, spot[0], pull), lerp(y, spot[1], pull)
            if t.kind == "twig" and pull:
                t.side = (-1, 1)[spot[2]]
        x = self._within(t, x)
        floor = self._rest_y(t)
        if t.kind == "ball" and y > floor - 4:
            self._drag_ball(t, x, h, dt)
            return
        k = 1 - math.exp(-26 * dt)
        t.x += (x - t.x) * k
        t.y = min(t.y + (y - t.y) * k, floor)
        if t.kind != "ball":                             # havoda sal tebranadi
            rest = -6.0 if t.kind == "hat" else self._arm_rest(0) if t.kind == "twig" else 0.0
            lean = clamp(h.vx * 0.045, -28, 28) * (t.side if t.kind == "nose" else 1)
            t.angle += (rest + lean - t.angle) * (1 - math.exp(-10 * dt))

    def _drag_ball(self, b, x, h, dt):
        """Shar yerda yumalaydi va kattalashadi, ortida iz qoladi."""
        step = clamp((x - b.x) * (1 - math.exp(-15 * dt)), -640 * dt, 640 * dt)
        b.x += step
        if b.look is None:                               # bezakli bosh yumalamaydi, sirpanadi
            slot = self.man.balls if self.melting is None else 0
            size = SLOT_R[slot] if slot < 3 else SLOT_R[0]
            if b.r < size:
                b.r = min(size, math.sqrt(b.r ** 2 + abs(step) * 2.7))
            b.spin += math.degrees(step / max(3.0, b.r))
            near = min(1.0, abs(b.x - self.home) / 34)
            self.ground.scoop(b.x, 5 + b.r * 0.62, 1 - min(0.6, abs(step) * 0.07) * near)
        b.y = self._rest_y(b)
        h.dust += abs(step)
        if h.dust > 15:
            h.dust = 0.0
            self.puff(b.x - sign(step) * b.r * 0.4, -self.ground.height(b.x), 2, 0.5)

    def _within(self, t, x):
        """Narsa ekran chetida qolib ketmasin: sharning ortida pingvinchaga ham joy kerak."""
        edge = 46.0 if t.kind == "ball" else 16.0
        return clamp(x, edge, self.width - edge)

    def _reach_of(self, t):
        return 44.0 if t.kind == "ball" else 36.0

    def _arm_spot(self, side, a):
        """Shoxning ushlanadigan joyi, u o'rta sharga suqilgan paytda."""
        return self._on_man((side * (art.ARM_X + art.GRIP * math.cos(a)), art.ARM_Y - art.GRIP * math.sin(a)))

    def _spot(self, t):
        """Narsaning qor boladagi eng yaqin bo'sh joyi: (x, y, nomi) yoki None."""
        man = self.man
        if self.melting is not None or self.man_air:
            return None
        if t.kind == "ball":
            slot = man.balls
            if slot > 2 or t.look and t.slot != slot:
                return None
            if slot == 0:
                return self.home, 2.0 - self.ground.height(self.home) + art.Y_BASE, 0
            return (*self._on_man((0, SLOT_Y[slot])), slot)
        spots = []
        if t.kind == "twig" and man.balls >= 2:
            spots = [(*self._arm_spot(side, math.radians(self._arm_rest(i))), i)
                     for i, side in enumerate((-1, 1)) if not man.arms[i]]
        elif t.kind == "coal":
            for name, places, on in (("eyes", art.EYES, man.balls == 3), ("smile", art.SMILE, man.balls == 3),
                                     ("buttons", art.BUTTONS, man.balls >= 2)):
                spots += [(*self._on_man(p[:2]), name) for p, done in zip(places, getattr(man, name))
                          if on and not done]
        elif t.kind != "twig" and man.balls == 3 and not getattr(man, t.kind):
            place = {"hat": (0, art.HAT_Y), "nose": art.NOSE, "scarf": (0, art.NECK)}[t.kind]
            spots = [(*self._on_man(place), t.kind)]
        return min(spots, key=lambda s: math.hypot(s[0] - t.x, s[1] - t.y), default=None)

    def _drop(self, t, h):
        """Qo'yib yuborildi: joyiga o'tiradi, qutiga qaytadi yoki yerga tushadi."""
        spot = self._spot(t)
        if spot and math.hypot(spot[0] - t.x, spot[1] - t.y) < self._reach_of(t) and getattr(t, "r", 9) > 5.5:
            self._act(self._fix(t, spot[2]))
        elif (t.kind != "ball" and abs(t.x - self.X(gifts.CHEST_U)) < 26
              and self._rim() - 46 < t.y < self.shelf + 8):
            self._act(self._stash(t))
        else:
            self._lay(t, True)
            t.vx, t.vy = clamp(h.vx * 0.45, -260, 260), clamp(h.vy * 0.35, -220, 200)
        self._touched()

    def _spill(self, hat):
        """Savatcha bo'lib turgan qalpoqning ichidagilari to'kiladi."""
        for n, kind in enumerate(sorted(hat.inside)):
            self._lay(Thing(kind, hat.x + 7 - 14 * n, hat.y, self.d), True)
        hat.inside.clear()

    def _lay(self, t, fall=False):
        """Narsa yerda qoladi. fall: hozir turgan joyidan tushadi."""
        t.rest, t.busy, t.rim, t.vx, t.vy, t.age = not fall, False, None, 0.0, 0.0, 0.0
        if t.kind == "ball":
            t.sink = 0.0
            if t.look and self.man.balls > t.slot:       # o'rni band bo'lib bo'lgan: endi oddiy shar
                t.look = t.slot = None
        elif t.kind == "hat":
            self._spill(t)
        if not fall:
            t.y = self._rest_y(t)
        self.loose.append(t)

    def _rest_y(self, t):
        """Yerda yotgan narsaning balandligi."""
        floor = 2.0 - self.ground.height(t.x)
        if t.kind == "ball":
            return floor - t.r + t.sink
        return floor - {"hat": 3.0, "scarf": 10.0, "nose": 6.0, "twig": 5.0, "coal": 3.0}[t.kind]

    def _props(self, dt):
        """Qo'yib yuborilgan narsalar yerga tushadi, ortiqcha sharlar asta eriydi."""
        keep, full = [], self.man.balls == 3 and self.melting is None
        for t in self.loose:
            if t.busy:
                keep.append(t)
                continue
            t.age += dt
            if not t.rest:
                t.vy = min(780.0, t.vy + 1500 * dt)
                t.vx *= math.exp(-1.4 * dt)
                t.x = self._within(t, t.x + t.vx * dt)
                t.y += t.vy * dt
                if t.kind != "ball":
                    t.angle += ((-6.0 if t.kind == "hat" else 0.0) - t.angle) * (1 - math.exp(-9 * dt))
                if t.y >= self._rest_y(t):
                    hard = min(1.0, t.vy / 520)
                    t.y, t.rest, t.vx, t.vy, t.age = self._rest_y(t), True, 0.0, 0.0, 0.0
                    self.puff(t.x, -self.ground.height(t.x), round(3 + 7 * hard), 0.5 + 0.5 * hard)
                    if t.kind == "coal" or t.kind == "ball" and t.r < 6.5:       # qorga singib ketadi
                        self.ground.add(t.x, 0.8, 3)
                        continue
                    if t.kind == "ball":
                        self._act(self._wobble(t, hard))
            else:
                t.y = self._rest_y(t)
                if t.kind == "ball" and t.look is None and t.age > 22 and (full or len(self.loose) > 5):
                    t.r -= dt * 0.7
                    if t.r < 5:
                        self.puff(t.x, t.y, 5, 0.6)
                        self.ground.add(t.x, 1.0, 5)
                        continue
            keep.append(t)
        self.loose = keep

    # -- o'zi bajariladigan harakatlar
    def _act(self, move):
        next(move)
        self.acts.append(move)

    def _run_acts(self, dt):
        for move in list(self.acts):
            try:
                move.send(dt)
            except StopIteration:
                if move in self.acts:
                    self.acts.remove(move)

    def _wobble(self, b, power):
        def go(k):
            b.squash = 1 - 0.13 * power * math.exp(-4 * k) * math.sin(k * 13)
        yield from self._over(0.6, go)
        b.squash = 1.0

    def _fix(self, t, name):
        """Joyiga yaqin qo'yib yuborilgan narsa silliq o'tiradi."""
        t.busy, t.rest, k = True, False, 0.0
        self.loose.append(t)
        x0, y0, a0, r0 = t.x, t.y, getattr(t, "angle", 0.0), getattr(t, "r", 0.0)
        a1 = self._arm_rest(name) if t.kind == "twig" else -6.0 if t.kind == "hat" else 0.0
        while k < 1:
            k = min(1.0, k + (yield) / 0.2)
            spot = self._spot(t)
            if spot is None or spot[2] != name:          # shu orada joyi band bo'ldi yoki ko'chdi: yerga tushadi
                t.busy = False
                return
            e = smooth(k)
            t.x, t.y = lerp(x0, spot[0], e), lerp(y0, spot[1], e)
            if t.kind == "ball":
                t.r = lerp(r0, SLOT_R[name], e)
            else:
                t.angle = lerp(a0, a1, e)
        self.loose.remove(t)
        man, slot = self.man, 2
        if t.kind == "ball":
            slot = name
            self._add_ball(t, slot)
            self.puff(t.x, t.y + t.r * 0.9, 7, 0.7)
        elif t.kind == "twig":
            man.arms[name], man.lift[name], slot = True, self._arm_rest(name), 1
        elif t.kind != "coal":
            setattr(man, name, True)
        if t.kind != "ball":
            self.sparkle(t.x, t.y - 2, 5, 0.6)
        self.applause = True
        self._touched()
        if t.kind == "coal":                             # shu qismdagi hamma ko'mirlar birin-ketin
            marks = getattr(man, name)
            for i in range(len(marks)):
                if not marks[i]:
                    marks[i] = True
                    yield from self._wait(0.09)
        yield from self._settle(slot)

    def _stash(self, t):
        """Bezak sovg'a qutisiga qaytadi."""
        t.busy, t.rest = True, False
        self.loose.append(t)
        self.lid_until = self.t + 1.0
        x0, y0, x, rim = t.x, t.y, self.X(gifts.CHEST_U), self._rim()

        def fly(k):
            t.x, t.y = lerp(x0, x, smooth(k)), lerp(y0, rim - 15, smooth(k))
        yield from self._over(0.28, fly)
        t.rim = rim

        def sink(k):
            t.y = lerp(rim - 15, rim + 18, smooth(k))
        yield from self._over(0.4, sink)
        if t in self.loose:
            self.loose.remove(t)

    # ---------------------------------------------------------------- qor bolani ko'chirish
    def _carry_man(self, h, dt):
        x = clamp(h.x + h.dx, 34.0, self.width - 34.0)
        k = 1 - math.exp(-20 * dt)
        step = (x - self.man_x) * k
        self.man_x += step
        up = max(0.0, 2.0 - self.ground.height(self.man_x) - (h.y + h.dy))
        self.man_up += ((up if up > 3 else 0.0) - self.man_up) * k
        self._man_tilt(clamp(h.vx * 0.022, -15, 15), dt)
        if self.man_up < 2:                              # yerda sirpanadi
            h.dust += abs(step)
            if h.dust > 14:
                h.dust = 0.0
                self.puff(self.man_x + sign(step) * 16, self._man_y(), 2, 0.6)
                self.ground.scoop(self.man_x, 20, 0.93)

    def _man_tilt(self, goal, dt):
        self.man_lean += (goal - self.man_lean) * (1 - math.exp(-9 * dt))

    def _man_down(self):
        """Qor bola qo'yib yuborildi: yerga tushib, joyiga o'tiradi."""
        self.man_air, vy = True, 0.0
        while self.man_up > 0:
            dt = yield
            if self.hand and self.hand.kind == "man" or not self.man_air:
                return
            vy = min(700.0, vy + 1500 * dt)
            self.man_up = max(0.0, self.man_up - vy * dt)
            self._man_tilt(0.0, dt)
        hard = min(1.0, vy / 520)
        self.puff(self.man_x - 14, self._man_y(), round(3 + 6 * hard), 0.6 + 0.5 * hard)
        self.puff(self.man_x + 14, self._man_y(), round(3 + 6 * hard), 0.6 + 0.5 * hard)
        x0, close = self.man_x, abs(self.man_x - self.home) < 40
        self.man_air = False
        self._touched()

        def settle(k):
            if self.hand and self.hand.kind == "man" or not self.man.balls:
                return
            wave = hard * math.exp(-4 * k) * math.sin(k * 13)
            self.man.squash = [1 - 0.08 * wave, 1 - 0.06 * wave, 1 - 0.05 * wave]
            self.man_lean *= 1 - k
            if close:                                    # o'z joyiga yaqin bo'lsa, aynan o'shanga
                self.man_x = lerp(x0, self.home, smooth(k * 1.6))
        yield from self._over(0.6, settle)
        self.man.squash = [1.0, 1.0, 1.0]

    def _tease(self):
        """Qor bola bosildi: qo'l silkitadi, qalpog'ini ko'taradi yoki kuladi."""
        man = self.man
        if self.melting is not None or not man.balls:
            return
        if not man.whole():
            self._act(self._settle(man.balls - 1))
            return
        self._teased += 1
        if self._teased % 3 == 1:
            self._act(self._tip_hat())
        elif self._teased % 3 == 2:
            self._wave = 0.0
            self._act(self._chuckle(2.4, 0.0))
        else:
            self._act(self._chuckle(1.5, 1.0))

    def _tip_hat(self):
        man = self.man

        def tip(k):
            man.tip = smooth(k * 4) * smooth((1 - k) * 4)
            man.tilt = -self.d * 5 * man.tip
        yield from self._over(1.5, tip)
        man.tip = man.tilt = 0.0

    def _chuckle(self, seconds, shake):
        man = self.man

        def laugh(k):
            man.happy = 0.06 < k < 0.94
            if shake and man.balls == 3:
                wave = math.sin(k * seconds * 24) * math.sin(k * math.pi)
                man.squash = [1 + 0.012 * wave, 1 + 0.02 * wave, 1 - 0.025 * wave]
        yield from self._over(seconds, laugh)
        man.happy = False
        if shake:
            man.squash = [1.0, 1.0, 1.0]

    # ---------------------------------------------------------------- pingvincha havoda
    def _lifted(self, h):
        """Sichqoncha ko'tardi: osilib turadi, qo'yib yuborilsa qorga yiqiladi."""
        yield from self._carried(h)
        yield from self._fall(*self._toss)
        yield from self._after_fall()
        yield from self._work()

    def _pivot(self, at):
        """Aylanish nuqtasini almashtiradi, gavda esa turgan joyida qoladi."""
        v, a = at - self.turn_at, math.radians(self.turn)
        self.cx -= v * math.sin(a)
        if self._air is not None:
            self._air -= v * (1 - math.cos(a))
        self.turn_at = at

    def _swing(self, goal, dt, drag=4.4):
        """Osilgan gavda mayatnikdek tebranadi."""
        self._turn_v += ((goal - self.turn) * 62 - self._turn_v * drag) * dt
        self.turn += self._turn_v * dt

    def _wriggle(self, phase, power, lag):
        """Osilganda qo'llari navbatma-navbat qimirlaydi, tez tortilsa, orqada qoladi."""
        y, a = -13 - 12 * power + lag, (1 + 5 * power) * math.sin(phase)
        self.want["hands"], self.want["front"] = [(-23, y + a), (23, y - a)], [0.0, 0.0]

    def _take_off(self):
        self._air, self._landing = self.cy, None
        self.level, self.perch, self.up, self.aloft, self.brisk = 0, None, 0.0, True, True

    def _carried(self, h):
        s, w = self.pose, self.want
        self._take_off()
        self._pivot(-50.0)
        gx, gy = self.cx - h.x, self._air - h.y
        scare, wave, way, flips = 1.0, 0.0, 0, []
        while self.hand is h:
            dt = yield
            k = 1 - math.exp(-10 * dt)
            gx, gy = gx - gx * k, gy + (50.0 - gy) * k   # asta qalpog'idan osiladi
            self.cx = clamp(h.x + gx, 22.0, self.width - 22.0)
            floor = 1.5 - self.ground.height(self.cx)
            self._air, self.vx = min(h.y + gy, floor), h.vx
            standing = self._air > floor - 1
            scare = max(scare * math.exp(-dt / 1.4), min(1.0, math.hypot(h.vx, h.vy) / 750), 0.08)
            self._swing(clamp(h.vx * 0.05, -44, 44) * (0.3 if standing else 1.0), dt)
            wave += dt * (3 + 11 * scare)
            self._wriggle(wave, scare, clamp(-h.vy * 0.012, -9, 7))
            s.kick += dt * (3.2 + 10 * scare)
            w.update(dangle=0.0 if standing else 1.0, open=smooth((scare - 0.35) / 0.4), wide=scare,
                     look=clamp(h.vx / 300, -1, 1), look_y=-0.7, lean=0.0,
                     squash=1 + clamp(-h.vy * 0.0001, -0.06, 0.09))
            if abs(h.vx) > 380 and sign(h.vx) != way:    # silkitilsa, boshi aylanadi
                way = sign(h.vx)
                flips.append(self.t)
            flips = [f for f in flips if self.t - f < 1.2]
            if len(flips) >= 5:
                self.dizzy = 3.4

    def _fall(self, vx=0.0, vy=0.0, skip=None):
        """Pingvin ucholmaydi, yiqiladi. Yo'lida oyna yoki sovg'a qutisi uchrasa, o'shanga tushadi."""
        s, w = self.pose, self.want
        self._take_off()
        self._pivot(-24.0)
        vx, vy = clamp(vx, -480, 480), clamp(vy, -480, 300)
        while True:
            dt = yield
            vy += 1500 * (1 - max(0.0, vy / FALL) ** 2) * dt
            vx *= math.exp(-0.6 * dt)
            self.cx += vx * dt
            if not 24 < self.cx < self.width - 24:
                self.cx, vx = clamp(self.cx, 24.0, self.width - 24.0), -vx * 0.3
            y0, y1 = self._air, max(self._air + vy * dt, 75 - self.base_y)
            place = self._landing_place(self.cx, y0, y1, skip)
            if place:
                break
            self._air, self.vx = y1, vx
            fast, dive = min(1.0, abs(vy) / FALL), smooth((abs(vx) - SKID) / 140)
            self._swing(clamp(vx * 0.05, -9, 9) + sign(vx) * 48 * dive, dt, 9.0)
            s.kick += dt * 9
            gust = smooth((vy + 80) / 240)               # tushganda shamol qo'llarini ko'taradi
            x, y = lerp(22, 19, dive), lerp(lerp(-13, -39, gust), -5, dive)
            shake = math.sin(self.t * 27) * 1.3 * gust
            w.update(dangle=1.0, open=0.8, wide=1.0, look=clamp(vx / 200, -1, 1), look_y=0.7 * fast, lean=0.0,
                     squash=1.02 + 0.05 * fast, hands=[(-x, y + shake), (x, y - shake)], front=[0.0, 0.0])
        self.level, self.perch = place
        self._air, self.aloft, self.vx = None, False, 0.0
        self._relax()
        if self.perch:
            self._ride_x = self.perch.rect[0]
            self.perch.pile.scoop(self.cx - self._ride_x, 16, 0.55)
        hit = clamp(vy / FALL, 0.0, 1.0)
        if self.level or max(abs(vx) - SKID, vy - PLOP) < 0:
            yield from self._touch(hit)
        elif abs(vx) > SKID:
            yield from self._skid(vx)
        else:
            yield from self._plop(hit)

    def _touch(self, hit):
        """Oyog'i bilan tushdi: cho'kkalab, qo'llari bilan muvozanatni ushlaydi."""
        self.puff(self.cx, self.cy - 1, round(3 + 9 * hit), 0.5 + 0.6 * hit)
        if not self.level:
            self.ground.scoop(self.cx, 16, 0.86)
        for squash, y, time in ((0.9 - 0.2 * hit, -30, 0.15), (1.05, -21, 0.13), (1.0, -16, 0.14)):
            self.want.update(squash=squash, hands=[(-25, y), (25, y)])
            yield from self._wait(time)
        self._free()

    def _plop(self, hit):
        """Qorga botib o'tirib qoladi: hayron bo'lib qaraydi, keyin chayqalib chiqib oladi."""
        x, ground = self.cx, self.ground
        deep = clamp(ground.height(x) - 3.5, 2.0, 11.0) * (0.5 + 0.5 * hit)
        for side in (-1, 1):
            self.puff(x + side * 10, self.cy - 1, round(4 + 6 * hit), 0.8 + 0.6 * hit, side * 16)
        self.splash(x, self.cy - 1, round(6 + 14 * hit), 0.6 + 0.4 * hit)
        self.want.update(squash=0.76, open=0.5, wide=0.8, look_y=0.2, hands=[(-26, -33), (26, -33)])

        def sink(k):
            self.up = -deep * k * (2 - k)
        yield from self._over(0.09, sink)
        for side in (-1, 1):                             # qor ikki yonga suriladi, biri boshiga tushadi
            ground.add(x + side * 25, 2.2, 3)
        self.pose.snow = 1.0
        self.want.update(squash=0.94, hands=[(-25, -deep - 4), (25, -deep - 4)])
        for _ in range(2):
            self._next_blink = 0.0
            yield from self._wait(0.3)
        near = self._cursor_look()
        self.want["look"], self.want["look_y"] = near if near else (0.0, -0.5)
        self.want.update(open=0.0, wide=0.0)
        yield from self._wait(0.5)
        t = 0.0
        while t < 0.5:
            t += yield
            k = smooth(t / 0.5)
            self.up, self.want["lean"] = -deep * (1 - k), math.sin(t * 25) * 7 * (1 - k)
        self.up = 0.0
        ground.scoop(x, 17, 0.7)
        self.puff(x, self.cy - 1, 4, 0.6)
        self._relax()

    def _skid(self, vx):
        """Qiyalab tushsa, qornida sirpanib ketadi: pingvinlar shunday yuradi."""
        side = sign(vx)
        self._pivot(-19.0)
        self.turn_goal = side * 80.0
        self.want.update(look=side * 0.5, look_y=-1.0, hands=[(-19, -4), (19, -4)])
        self.ground.scoop(self.cx, 16, 0.8)
        self.splash(self.cx, self.cy - 1, 10, 0.75)
        yield from self._glide(self._fit(self.cx + vx * 0.55), side, abs(vx))

    def _landing_place(self, x, y0, y1, skip=None):
        """Shu kadrda qaysi sathga tegdi: (level, oyna) yoki None."""
        hits = []
        for r in self.roofs:
            left = x - r.rect[0]
            if r is not skip and any(a + 6 < left < b - 6 for a, b in r.parts):
                hits.append((self._roof_y(r, x), ROOF, r))
        for level, a, b in ((2, 17, 64), (1, -10, 10)):
            if a < (x - self.tree_x) * self.d < b:
                hits.append((self._surface(level, x), level, None))
        hits = [hit for hit in hits if y0 <= hit[0] <= y1]
        if hits:
            return min(hits, key=lambda hit: hit[0])[1:]
        return (0, None) if y1 >= self._surface(0, x) else None

    def _after_fall(self):
        if self.dizzy > 0:
            yield from self._stagger()
        elif self.level != ROOF:
            if self.pose.snow > 0.6:                     # boshi qor bo'lib qoldi
                yield from self._shake_off()
            yield from self.rnd.choice((self._more, self._more, self._smile))()
        self._relax()

    # -- oyna ustida
    def _roof_y(self, r, x):
        return r.rect[1] - self.base_y + 1.5 - r.pile.height(x - r.rect[0])

    def _ride(self):
        """Oyna surilsa, ustidagi pingvincha ham birga yuradi; yopilsa yoki to'silsa, tushib ketadi."""
        r = self.perch
        if r is None or self.aloft:
            return
        dx, self._ride_x = r.rect[0] - self._ride_x, r.rect[0]
        self.cx += dx
        self.pose.lean = clamp(self.pose.lean - dx * 0.5, -16, 16)
        left = self.cx - self._ride_x
        if (abs(dx) > 60 or r not in self.roofs or not 20 < self.cx < self.width - 20
                or not any(a - 6 < left < b + 6 for a, b in r.parts)):
            self.cx = clamp(self.cx, 24.0, self.width - 24.0)
            self._stop()
            self._start(self._slip(clamp(dx * 25, -320, 320), r))

    def _slip(self, vx, roof):
        yield from self._fall(vx, 0.0, roof)
        yield from self._after_fall()
        yield from self._work()

    def _off_the_roof(self):
        """Oyna chetida oyoqlarini osiltirib o'tiradi, keyin sakrab tushadi."""
        self._relax()
        self._face(0.0)
        yield from self._wait(0.4)

        def sit(k):
            self.up = -5.5 * smooth(k)
        self.want["dangle"] = 1.0
        yield from self._over(0.4, sit)
        t, waved = 0.0, False
        span = self.rnd.uniform(11, 18) if self.proud else self.rnd.uniform(6, 9)
        glance, turn = 0.0, 1.5
        while t < span:
            dt = yield
            t += dt
            self.pose.kick += dt * 2.8
            if t > turn:
                turn, glance = t + self.rnd.uniform(1.6, 3.6), self.rnd.choice((0.0, -0.8, 0.8))
            near = self._cursor_look()
            self.want["look"], self.want["look_y"] = near if near else (glance, 0.3)
            if t > 2.6 and not waved:
                waved = True
                yield from self._wave_hand(1.3)
                self.want["dangle"] = 1.0
        self.want["dangle"] = 0.0
        yield from self._over(0.3, lambda k: sit(1 - k))
        self.up = 0.0
        side = sign(self.home - self.cx)
        self._face(side, side * 6)
        self.want["look_y"] = 0.8
        yield from self._wait(0.6)
        self.want["squash"] = 0.84
        yield from self._wait(0.2)
        yield from self._fall(side * 130, -260, self.perch)

    # ---------------------------------------------------------------- foydalanuvchi yasayotganda
    def _watch(self):
        """Foydalanuvchi o'zi yasayapti: pingvincha qarab turadi, har bo'lakka quvonadi."""
        self._relax()
        if self.level == 0 and abs(self.cx - self.home) < 46:
            yield from self._walk(self._fit(self.home + self.d * 62), 46)
        hop = self.t + 2.0
        while self._user_busy():
            yield
            h = self.hand
            x, y = (h.x, h.y) if h else self.cursor or (self.home, -40)
            self.want["look"] = clamp((x - self.cx) / 110, -1, 1)
            self.want["look_y"] = clamp((y + 31 - self.cy) / 110, -1, 1)
            free = self.held is None and self.extra is None
            if self.applause:                            # yana bitta bo'lagi joyida
                self.applause, self.pose.happy = False, True
                if free:
                    self.want["hands"] = [(-23, -34), (23, -34)]
                    yield from self._hop(1, 10)
                self._love()
                yield from self._wait(0.5)
                self._relax()
            elif h and h.lifted and free and self.t > hop:
                hop = self.t + self.rnd.uniform(3.0, 5.5)
                self.want["hands"] = [(-23, -32), (23, -32)]
                yield from self._hop(1, 7)
                self._relax()
        self.applause = False
        self._relax()

    # ---------------------------------------------------------------- bosilganda va silanganda
    def _love(self, x=0.0, size=4.6):
        self.bits.append(["heart", self.cx + x, self.cy - 65, 0, -13, size, 0.0, 1.7, HEART])

    def _feel(self, dt):
        """Kursorni bosmasdan ustida u yoq-bu yoqqa yurgizish - silash."""
        if self.hand or not self.cursor or not self.hover or self.hover[0] != "penguin":
            self._rub_x = None
            return
        x = self.cursor[0] - self.cx
        if self._rub_x is not None:
            step = x - self._rub_x
            self._rub_path = self._rub_path * math.exp(-dt) + abs(step)
            if abs(step) > 0.7 and sign(step) != self._rub_way:
                self._rub_way = sign(step)
                self._rub_turns.append(self.t)
        self._rub_x = x
        self._rub_turns = [t for t in self._rub_turns if self.t - t < 1.4]
        if len(self._rub_turns) >= 3 and self._rub_path > 40:
            fresh, self._fond = self.t > self._fond, self.t + 0.8
            if fresh:
                self._replan(self._petted())

    def _petted(self):
        """Silanganda ko'zini yumib, erkalanadi."""
        beat = 0.0
        self.pose.happy = True
        while self.t < self._fond:
            beat -= yield
            x = self.cursor[0] - self.cx if self.cursor else 0.0
            self.want.update(look=0.0, look_y=-0.3, lean=clamp(x * 0.45, -8, 8),
                             squash=0.96 + 0.02 * math.sin(self.t * 7))
            if beat <= 0:
                beat = 0.55
                self._love(self.rnd.uniform(-12, 12), self.rnd.uniform(3.4, 5.0))
        self.want["lean"] = 0.0
        yield from self._wait(0.8)

    def _poke(self):
        """Pingvincha bosildi: har safar boshqacha javob qaytaradi."""
        self._pokes = [t for t in self._pokes if self.t - t < 2.4] + [self.t]
        if self.held or self.extra:                      # qo'li band: shunchaki jilmayadi
            move = self._smile
        elif len(self._pokes) >= 4:
            self._pokes, move = [], self._tumble
        else:
            if not self._deck:
                self._deck = [self._greet, self._twirl, self._giggle, self._dance, self._leap, self._belly]
                self.rnd.shuffle(self._deck)
            move = self._deck.pop()
        if self.level == ROOF and move in (self._tumble, self._belly):
            move = self._giggle
        self._replan(move())

    def _smile(self):
        self.pose.happy = True
        self._love()
        yield from self._wait(1.2)

    def _greet(self):
        yield from self._wave_hand(1.6)
        yield from self._smile()

    def _more(self):
        """Yoqdi: qo'llarini ko'tarib, yana ko'tarishni so'raydi."""
        near = self._cursor_look()
        self.want["look"], self.want["look_y"] = near if near else (0.0, -0.6)
        self.want["hands"] = [(-21, -38), (21, -38)]
        yield from self._hop(2, 9)
        self.pose.happy = True
        self._love()
        yield from self._wait(0.8)

    def _twirl(self):
        """O'z o'qi atrofida aylanadi."""
        self._face(0.0)
        self.want["squash"] = 0.88
        yield from self._wait(0.14)
        self.want["squash"], self.want["hands"] = 1.04, [(-27, -23), (27, -23)]

        def turn(k):
            self.pose.spin, self.up = math.tau * 2 * smooth(k), 7 * math.sin(k * math.pi)
        yield from self._over(1.25, turn)
        self.pose.spin = self.up = 0.0
        self.pose.happy = True
        self.sparkle(self.cx, self.cy - 40, 9, 1.2)
        yield from self._wait(0.7)

    def _giggle(self):
        """Qitig'i kelib kuladi."""
        self.pose.happy = self.brisk = True
        t = 0.0
        while t < 1.5:
            t += yield
            shake = math.sin(t * 31) * (1 - t / 1.5)
            self.pose.lean = self.want["lean"] = shake * 5
            self.want.update(look=0.0, open=0.55, squash=0.95 + 0.03 * math.sin(t * 24),
                             hands=[(-10, -13 + shake), (10, -13 - shake)], front=[1.0, 1.0])
        self._relax()
        self._love()
        yield from self._wait(0.5)

    def _shake_off(self):
        """Ustidagi qorni silkitib tushiradi."""
        t, drop = 0.0, 0.0
        while t < 0.9:
            dt = yield
            t += dt
            self.pose.lean = self.want["lean"] = math.sin(t * 29) * 9 * (1 - t / 0.9)
            drop -= dt
            if drop <= 0:
                drop = 0.12
                self.puff(self.cx + self.rnd.uniform(-14, 14), self.cy - self.rnd.uniform(16, 52), 2, 0.55)
        self.pose.snow = 0.0
        yield from self._wait(0.2)

    def _dance(self):
        """Raqsga tushadi, archa chiroqlari ham qo'shiladi."""
        self.pose.happy, self.cheer = True, 1.0
        for n in range(9):
            side = 1 if n % 2 else -1
            self.want.update(lean=side * 11, look=side * 0.45,
                             hands=[(-24, -36 if side > 0 else -12), (24, -12 if side > 0 else -36)])
            if n % 2 == 0:
                self.bits.append(["note", self.cx + side * 20, self.cy - 58, side * 7, -15, 4.6, 0.0, 1.5,
                                  QColor(self.rnd.choice(("#FFD27A", "#F2787B", "#8FC7FF")))])

            def step(k):
                self.up = 6 * math.sin(k * math.pi)
            yield from self._over(0.3, step)
        self.up = 0.0

    def _leap(self):
        """Quvonib sakraydi va qorga o'tirib qoladi."""
        self.want.update(squash=0.8, look=0.0, look_y=-0.8)
        yield from self._wait(0.24)
        self.want.update(squash=1.08, dangle=1.0, hands=[(-22, -38), (22, -38)])

        def rise(k):
            self.up, self.pose.kick = 4 * k * (1 - k) * 27, k * 9
        yield from self._over(0.5, rise)
        self.up = 0.0
        self._relax()
        yield from self._touch(0.4) if self.level else self._plop(0.7)
        yield from self._giggle()

    def _belly(self):
        """Qornida sirpanib ko'rsatadi."""
        yield from self._down()
        way = self.d if self.u < 190 else -self.d
        yield from self._slide_to(self._fit(self.cx + way * 170))
        self.want["hands"] = [(-23, -33), (23, -33)]
        yield from self._smile()

    def _tumble(self):
        """Ketma-ket bosaverilsa, ag'anab kuladi."""
        way = self.rnd.choice((-1, 1))
        self.want.update(squash=0.86, look=0.0)
        yield from self._wait(0.12)
        self.turn_at, self.pose.happy, self.brisk, t = -19.0, True, True, 0.0
        while t < 2.2:
            dt = yield
            t += dt
            self.pose.kick += dt * 21
            self.turn_goal = way * (86 + 5 * math.sin(t * 13))
            wave = math.sin(t * 21) * 2
            self.want.update(squash=1.0, dangle=1.0, open=0.7, hands=[(-11, -14 + wave), (11, -14 - wave)],
                             front=[1.0, 1.0])
        self.turn_goal = 0.0
        self._relax()
        yield from self._wait(0.4)
        yield from self._shake_off()

    def _stagger(self):
        """Boshi aylangan: gandiraklaydi, keyin o'ziga keladi."""
        while self.dizzy > 0:
            yield
            self.pose.kick += 0.12
            self.want.update(lean=math.sin(self.t * 3.1) * 9, look=math.sin(self.t * 2.3) * 0.5, open=0.25,
                             squash=0.97, hands=[(-23, -15 + math.sin(self.t * 4) * 4), (23, -15 - math.sin(self.t * 4) * 4)])
        self._relax()
        yield from self._shake_off()

    # ---------------------------------------------------------------- sirpanish
    def _go(self, dx, dt):
        self.cx = self._fit(self.cx + dx)
        self.vx = dx / max(dt, 1e-4)
        self.pose.step += abs(dx) * 0.27

    def _slide_to(self, x):
        """Yugurib kelib, qornida sirpanadi: uzoq yo'lni pingvinlar shunday bosib o'tadi."""
        x = self._fit(x)
        side, v, t = 1 if x > self.cx else -1, 34.0, 0.0
        self._relax()
        self._face(side, side * 9)
        self.want["stride"] = 1.0
        while v < 135:                                   # yugurib oladi
            dt = yield
            v += 240 * dt
            self._go(side * v * dt, dt)
            swing = math.sin(self.pose.step) * 5
            self.want["hands"] = [(REST[0][0] - 2, REST[0][1] - 5 + swing), (REST[1][0] + 2, REST[1][1] - 5 - swing)]
        self.want.update(stride=0.0, lean=0.0, look=side * 0.5, look_y=-1.0,
                         hands=[(-19, -4), (19, -4)])
        self.turn_at, self.turn_goal = -19.0, side * 80.0
        while t < 0.32:                                  # sakrab, qorniga yotadi
            dt = yield
            t += dt
            v = min(255.0, v + 380 * dt)
            self.up = 11 * math.sin(min(1.0, t / 0.32) * math.pi)
            self._go(side * v * dt, dt)
        self.up = 0.0
        yield from self._glide(x, side, v)

    def _glide(self, x, side, v):
        """Qornida x gacha sirpanadi, asta sekinlashib turib oladi."""
        t = dust = 0.0
        self.puff(self.cx + side * 12, self.cy, 7, 0.8, side * 20)
        self.pose.happy = True
        while (x - self.cx) * side > 1:
            dt = yield
            t += dt
            left = (x - self.cx) * side
            v = max(34.0, min(v, 36 + left * 1.7))
            move = min(v * dt, left)
            self._go(side * move, dt)
            self.turn_goal = side * (80 + 3 * math.sin(t * 10))
            dust += move
            if dust > 17:
                dust = 0.0
                self.puff(self.cx - side * 14, self.cy, 2, 0.6, -side * 14)
                if abs(self.cx - self.home) > 44:
                    self.ground.scoop(self.cx, 13, 0.93)
        self.turn_goal, self.vx = 0.0, 0.0
        self._relax()
        self.want["squash"] = 0.92
        yield from self._wait(0.3)
        self.want["squash"] = 1.0
        yield from self._wait(0.15)
