"""Bitta ekrandagi qish: yog'ayotgan va yig'ilgan qor, archa, pingvincha, qor bola.

Hisob-kitob ekran birliklarida (masshtabsiz), `glass` ga esa haqiqiy piksellarda beriladi.
Rasm faqat o'zgarganda qayta chiziladi, boshqa paytda faqat uning yangi joyi aytiladi: pingvincha ham
qo'g'irchoqdek tayyor bo'laklardan yig'iladi, yurganda hech narsa qayta chizilmaydi.
"""
import math
import random
from operator import sub

from PySide6.QtCore import QRectF

import art_flakes
import art_gifts
import art_tree
import desk
import glass
import piles
import story
from home import NAME, data_dir
from parts import Plan

LEVELS = {"tiny": 25, "light": 45, "medium": 90, "heavy": 170}      # parchalar soni
DRIFTS = 16              # parchalar shuncha guruhda tushadi: har kadrda parcha emas, guruh suriladi
LIVELY, CALM, SAVING = 60, 30, 20      # sekundiga kadr: tez harakatda, odatda, batareyani tejashda
GROUND_LIMIT = 24        # yerdagi qor eng ko'pi (px)
LEDGE_LIMIT = 13         # oyna tepasidagi qor eng ko'pi (px)
BAND, ROOF = 28, 16      # yerdagi va oyna tepasidagi qor uchun joy balandligi
TREE_FROM_EDGE = 92      # archa ekran chetidan qancha ichkarida
SPOT = 13                # kursor atrofida bosish ushlanadigan joyning yarim eni (px)


def approach(now, goal, rate, dt):
    return now + (goal - now) * (1 - math.exp(-rate * dt))


# ---------------------------------------------------------------------- rasmlar
class Canvas:
    """QPainter bilan chiziladigan bo'lak. Chegarasi piksellarga aniq tushadi, aks holda rasm sal xiralashadi."""

    def __init__(self, scale, parent, box, draw):
        x, y = box.x() * scale, box.y() * scale
        at = math.floor(x + 0.01), math.floor(y + 0.01)
        self.scale, self.draw, self.shift = scale, draw, (x - at[0], y - at[1])
        self.picture = glass.Picture(math.ceil(box.width() * scale) + 1, math.ceil(box.height() * scale) + 1)
        self.repaint()
        glass.Node(parent, self.picture).move(*at)

    def repaint(self):
        self.picture.paint(self._paint)

    def _paint(self, p):
        p.translate(*self.shift)
        p.scale(self.scale, self.scale)
        self.draw(p)


class Cast:
    """Qahramonlar bo'laklarining tayyor rasmlari. Har biri bir marta, ikki barobar aniqlikda chiziladi."""

    LIMIT = 220              # xotira o'smasin: ortig'i eskisidan boshlab o'chiriladi

    def __init__(self, scale):
        self.scale, self.detail = scale, scale * 2
        self.pictures, self.shelves = {}, []

    def shelf(self, parent):
        self.shelves.append(Shelf(self, parent))
        return self.shelves[-1]

    def draw(self, box, paint, picture=None):
        x, y, w, h = box
        k = self.detail
        if picture is None:
            picture = glass.Picture(math.ceil(w * k) + 1, math.ceil(h * k) + 1)

        def whole(p):
            p.scale(k, k)
            p.translate(-x, -y)
            paint(p)
        picture.paint(whole)
        return picture

    def picture(self, key, box, paint):
        known = self.pictures
        picture = known.pop(key, None)
        if picture is None:
            if len(known) >= self.LIMIT:
                used = {slot.key for shelf in self.shelves for slot in shelf.slots}
                for old in [k for k in known if k not in used][:self.LIMIT // 4]:
                    del known[old]
            picture = self.draw(box, paint)
        known[key] = picture                               # oxirgi ishlatilgani oxirida turadi
        return picture


class Slot:
    """Ekrandagi bitta bo'lak o'rni."""

    __slots__ = ("node", "key", "matrix", "alpha", "live")

    def __init__(self, parent):
        self.node, self.key, self.matrix, self.alpha, self.live = glass.Node(parent), "", None, 1.0, None


class Shelf:
    """Qahramonlar turadigan qatlam: chizuvchi funksiyalar aytgan bo'laklarni joy-joyiga qo'yadi."""

    def __init__(self, cast, parent):
        self.cast, self.node, self.slots = cast, glass.Node(parent), []
        self.shown = 0                                     # hozir nechta bo'lak ko'rinib turibdi

    def show(self, *draws):
        """draws - (funksiya, *argumentlari); birinchi argument sifatida QPainter o'rniga Plan beriladi.

        Qaytaradi: oldingi safardan beri biror bo'lak eng ko'pi necha piksel siljidi."""
        plan, slots, s = Plan(), self.slots, self.cast.scale
        moved = 0.0
        for draw, *args in draws:
            draw(plan, *args)
        for i, (key, (a, b, c, d, e, f), alpha, box, paint) in enumerate(plan.parts):
            if i == len(slots):
                slots.append(Slot(self.node))
            slot = slots[i]
            node = slot.node
            if key is None:                                # chegarasi kesiladigan bo'lak: har safar yangidan
                slot.live, slot.key = self.cast.draw(box, paint, slot.key is None and slot.live or None), None
                node.show(slot.live)
                moved = 9.0
            elif key != slot.key:
                slot.key, slot.live = key, None
                node.show(self.cast.picture(key, box, paint))
                moved = max(moved, 1.0)
            x, y = box[0], box[1]
            matrix = a / 2, b / 2, c / 2, d / 2, (a * x + c * y + e) * s, (b * x + d * y + f) * s
            old = slot.matrix
            if matrix != old:
                slot.matrix = matrix
                node.turn(*matrix)
                if old:
                    moved = max(moved, abs(matrix[4] - old[4]), abs(matrix[5] - old[5]), 60 * abs(matrix[1] - old[1]))
            if alpha != slot.alpha:
                slot.alpha = alpha
                node.solid() if alpha == 1.0 else node.glow(alpha)
        now = len(plan.parts)
        for slot in slots[now:self.shown]:
            slot.key, slot.live = "", None
            slot.node.show(None)
        moved = moved if now == self.shown else 9.0
        self.shown = now
        return moved


def far(a, b):
    """Ikki qor shaklining eng katta farqi (px)."""
    return max(map(abs, map(sub, a, b)), default=0.0)


class Strip:
    """Uzun qor qatlami. Bo'laklarga bo'lingan: faqat o'zgargan bo'lagi qayta chiziladi, u ham navbat bilan.

    paint(p, first, last, clip): y = 0 - qatlam yotgan chiziq, first..last - kerakli ustunlar.
    """

    COLUMNS = 48             # bitta bo'lakda taxminan shuncha ustun
    NOTICE = 0.45            # bundan kichik o'zgarish ko'zga ko'rinmaydi (px)
    SEAM = 0.08              # qo'shni bo'laklar chegarasida esa bunchasi ham pog'ona bo'lib bilinadi (px)
    START, END = slice(0, 4), slice(-4, None)              # ikki qo'shniga umumiy ustunlar

    class Tile:
        __slots__ = ("node", "picture", "left", "width", "a", "b", "first", "last", "cols", "look", "sides")

    def __init__(self, o, parent, width, above, below, paint):
        self.o, self.paint, self.node = o, paint, glass.Node(parent)
        s = o.scale
        self.up = math.ceil(above * s)
        self.height = self.up + math.ceil(below * s)
        count = max(1, round(width / (self.COLUMNS * piles.COL)))
        edges = [round(i * width * s / count) for i in range(count + 1)]
        self.tiles = []
        for left, right in zip(edges, edges[1:]):
            t = self.Tile()
            t.node, t.picture, t.cols, t.look = glass.Node(self.node), None, (), None
            t.node.move(left, 0)
            t.left, t.width, t.a, t.b = left, max(1, right - left), left / s, right / s
            t.first, t.last = max(0, int(t.a / piles.COL) - 1), int(t.b / piles.COL) + 3
            self.tiles.append(t)
        for before, t, after in zip([None, *self.tiles], self.tiles, [*self.tiles[1:], None]):
            t.sides = [side for side in ((before, self.END, self.START), (after, self.START, self.END)) if side[0]]
        self.cols, self.clip, self.snowy = (), None, False
        self.turn, self.left = 0, 0                        # left - tekshirilmagan bo'laklar soni

    def place(self, x, y):
        s = self.o.scale
        self.node.move(round(x * s), round(y * s) - self.up)

    def refresh(self, cols, clip=None):
        """Qor o'zgardi: navbatga turadi. clip - ko'rinadigan joylar [(a, b)], None - hammasi."""
        self.cols, self.clip, self.left = cols, clip, len(self.tiles)
        self.snowy = max(cols, default=0.0) >= 0.5
        self.o.snows[self] = None

    def work(self, limit):
        """O'zgargan bo'laklarni chizadi, ko'pi bilan `limit` tasini. Nechtasi chizilganini qaytaradi."""
        drawn = 0
        while self.left and drawn < limit:
            t = self.tiles[self.turn]
            self.turn = (self.turn + 1) % len(self.tiles)
            self.left -= 1
            if self._renew(t):
                drawn, self.left = drawn + 1, len(self.tiles)              # qo'shnilariga ham qaraladi
        return drawn

    def _torn(self, t, now):
        """Qo'shnisi yangilanib, bu bo'lak eskiligicha qolgan: chegarada pog'ona bor."""
        return any(side.picture and far(side.cols[theirs], t.cols[ours]) > self.SEAM
                   and far(now[ours], t.cols[ours]) > self.SEAM / 2 for side, theirs, ours in t.sides)

    def _renew(self, t):
        now, clip = self.cols[t.first:t.last], self.clip
        parts = None if clip is None else [(max(a, t.a), min(b, t.b)) for a, b in clip if a < t.b and b > t.a]
        look = parts, self.snowy
        if look == t.look and len(now) == len(t.cols) and far(now, t.cols) < self.NOTICE and not self._torn(t, now):
            return 0
        t.cols, t.look = now, look
        if not self.snowy or parts == []:
            if t.picture:
                t.picture = None
                t.node.show(None)
            return 0
        if t.picture is None:
            t.picture = glass.Picture(t.width, self.height)
            t.node.show(t.picture)
        t.picture.paint(lambda p: self._paint(p, t, parts))
        return 1

    def _paint(self, p, t, parts):
        p.translate(-t.left, self.up)
        p.scale(self.o.scale, self.o.scale)
        self.paint(p, t.first, t.last, parts)

    def close(self):
        self.node.remove()
        for t in self.tiles:
            t.sides = ()                                   # qo'shnilar bir-birini xotirada ushlab qolmasin
        self.tiles, self.left = [], 0
        self.o.snows.pop(self, None)


# ---------------------------------------------------------------------- parcha va oyna tepasidagi qor
class Drift:
    """Birga tushayotgan parchalar: bir xil uzoqlikda, bir xil tezlikda, lekin ekranning har joyida."""

    def __init__(self, o, z):
        r = o.rnd
        self.z, self.flakes = z, []
        self.node = glass.Node(o.near if z > 0.3 else o.far)
        self.x = self.y = 0.0                              # guruh qancha surilgan
        self.vy = 24 + 50 * z + r.uniform(-4, 6)
        self.amp, self.freq = 5 + 17 * z, r.uniform(0.25, 0.8)
        self.phase = r.uniform(0, math.tau)

    def sway(self, t):
        return self.x + math.sin(t * self.freq + self.phase) * self.amp


class Flake:
    """x, y - guruh ichidagi joyi. seen, due - oxirgi va navbatdagi tekshiruv vaqti."""

    __slots__ = ("node", "half", "x", "y", "rot", "vrot", "seen", "due")


class Ledge:
    """Bitta oynaning tepasidagi qor. Oyna bilan birga yuradi."""

    def __init__(self, o, hwnd, rect, parts):
        self.o, self.hwnd, self.rect, self.parts = o, hwnd, rect, parts
        self.pile = piles.Pile(rect[2] - rect[0], LEDGE_LIMIT, seed=hwnd & 0xFFFF)
        self.strip = None
        self.changed, self._wait = False, 0.0
        self._fit()

    @property
    def width(self):
        return self.rect[2] - self.rect[0]

    def _fit(self):
        """Qor qatlami oynaning hozirgi eniga moslanadi."""
        old, self.fits = self.strip, self.width
        self.strip = Strip(self.o, self.o.front, self.width, ROOF, 4, self._paint)
        self.strip.place(*self.rect[:2])
        self.strip.refresh(self.pile.cols, self.parts)
        if old:                                            # almashganda qor bir lahza ham yo'qolib qolmasin
            self.strip.work(len(self.strip.tiles))
            old.close()

    def _paint(self, p, first, last, clip):
        piles.paint_snow(p, self.pile.cols, 0.6, LEDGE_LIMIT, clip=clip, first=first, last=last)

    def gap(self, x, y):
        """Nuqtadan qor sirtigacha qolgan masofa."""
        return self.rect[1] - self.pile.height(x - self.rect[0]) - y

    def open_at(self, x):
        """Shu joyi boshqa oyna tagida qolmaganmi."""
        x -= self.rect[0]
        return any(a <= x <= b for a, b in self.parts)

    def follow(self, rect):
        """Oyna surildi: qor ham boradi, lekin silkinishdan to'kiladi."""
        old, self.rect = self.rect, rect
        moved = math.hypot(rect[0] - old[0], rect[1] - old[1])
        if moved > 0.4:
            self.strip.place(*rect[:2])
            self.spill(min(1.0, moved / 260))
        if abs(self.width - (old[2] - old[0])) > 0.4:
            self.pile.resize(self.width)
            self.parts = [(a, min(b, self.width)) for a, b in self.parts if a < self.width]
            s = self.o.scale                               # ortiqchasi kesib turiladi, keyinroq moslanadi
            self.strip.node.clip(0, 0, round(self.width * s), self.strip.height)

    def spill(self, part):
        for x, height, amount in self.pile.shed(part):
            if self.o.rnd.random() < amount * 0.34:
                self.o.crumble(self.rect[0] + x, self.rect[1] - height * 0.6)
        self.changed = True

    def grow(self, dt):
        """Mayda qor kukuni: parchalar kam bo'lsa ham asta to'planadi."""
        want = self.width / 105 * dt / 0.2                 # yangi oynada qor tez orada ko'rinadi
        rnd = self.o.rnd
        while rnd.random() < want:
            self.pile.add(rnd.uniform(0, self.width), 0.55)
            want -= 1
        self.pile.settle(dt)
        self.pile.round_ends()
        if abs(self.width - self.fits) > 0.4:
            self._fit()
        self.changed = True

    def show(self, dt):
        """O'zgargan joylarini chizadi, lekin sekundiga 15 martadan ko'p emas."""
        self._wait -= dt
        if self.changed and self._wait <= 0:
            self.changed, self._wait = False, 0.066
            self.strip.refresh(self.pile.cols, self.parts)

    def close(self):
        self.strip.close()


# ---------------------------------------------------------------------- archa va pingvincha
class Stage:
    """Archa, sovg'alar, pingvincha va qor bola."""

    def __init__(self, overlay, settings, tree_x, inward):
        self.o = o = overlay
        self.tree_x, self.inward = tree_x, inward
        self.t, self.snow, self._snow_drawn = 0.0, 0.34, None
        # orqadagisidan boshlab: yerda turganlar va havoga ko'tarilganlar uchun alohida qatlamlar
        self.cast = cast = Cast(o.scale)
        self.low, self.high = {"behind": cast.shelf(o.stage)}, {}
        self.garden = glass.Node(o.stage)                  # archa va sovg'alar
        for name in ("man", "things", "bird", "held"):
            self.low[name] = cast.shelf(o.stage)
        for name in ("man", "things", "bird", "held", "dust"):
            self.high[name] = cast.shelf(o.top)
        self._plant()
        self.gifts = glass.Node()
        near, far = art_gifts.OUTER, art_gifts.INNER
        self._gifts_left = near if inward > 0 else -far
        self._lid = self._light_wait = 0.0
        self.boxes = Canvas(o.scale, self.gifts, QRectF(self._gifts_left, -art_gifts.HEIGHT, far - near,
                                                        art_gifts.HEIGHT + 4), self._paint_gifts)
        self._hold = self._held = 0                        # qahramonlar necha kadrda bir yangilanadi
        self.scene = None
        self.growing = True
        self._settle((0.0, 0.0))
        self.set_penguin(settings["penguin"])

    def _plant(self):
        """Archa: qorli rasmi, chiroqlari va yulduzi. (0, 0) - tanasi yerga tekkan joy."""
        s = self.o.scale
        self.images = art_tree.images(s, data_dir())
        self.tree = glass.Node()
        size = round(art_tree.BOX_W * s), round(art_tree.BOX_H * s)
        self.fir = glass.Picture(*size)
        glass.Node(self.tree, self.fir).move(-round(art_tree.ORIGIN_X * s), -round(art_tree.ORIGIN_Y * s))
        glow = {color: glass.picture_of(art_tree.glow_image(s, color)) for color in {x[4] for x in art_tree.lights()}}
        self.lamps = []
        for x, y, phase, speed, color in art_tree.lights():
            lamp = glass.Node(self.tree, glow[color])
            lamp.move(x * s - glow[color].width / 2, y * s - glow[color].height / 2)
            lamp.glow(0.0)
            self.lamps.append([lamp, phase, speed, 0.0])
        r, tip = 9 * s, (art_tree.TREE_H + 5) * s
        self.star, self.halo = glass.Node(self.tree), glass.Node()
        self.star.turn(0, 0, 0, 0, 0, -tip)
        self.star.add(self.halo)
        for node, half, paint in ((self.halo, math.ceil(r * art_tree.HALO) + 1, art_tree.paint_halo),
                                  (glass.Node(self.star), math.ceil(r) + 1, art_tree.paint_star)):
            node.show(glass.Picture(2 * half, 2 * half, lambda p, h=half, draw=paint: draw(p, h, h, r)))
            node.move(-half, -half)

    def _settle(self, grow):
        """Archa va sovg'alar joyi va kattaligi: boshida qor bilan birga ko'tariladi va kattalashib chiqadi."""
        s, ground = self.o.scale, self.o.ground.height(self.tree_x)
        self.shelf = 3.0 - ground
        x = round(self.tree_x * s)
        for node, y, k in ((self.tree, 7 - ground, grow[0]), (self.gifts, self.shelf, grow[1])):
            y = round(y * s)
            if k == 1.0:
                node.straight()
                node.move(x, y)
            else:
                node.move(0, 0)
                node.turn(k, 0, 0, k, x, y)

    def set_penguin(self, on):
        delay = max(0.3, 2.9 - self.t)
        self.scene = story.Scene(self.tree_x, self.inward, self.o.ground, delay,
                                 tree=self.o.settings["tree"],
                                 collect_snow=self.o.settings["collect_snow"]) if on else None
        self._hold = 0
        self._draw_actors()
        self.show_parts()

    def show_parts(self):
        """Sovg'alar archaga bezak, pingvinchaga esa zina: ikkalasidan biri bo'lsa, kerak."""
        tree = self.o.settings["tree"]
        for node, on in ((self.tree, tree), (self.gifts, tree or self.scene is not None)):
            node.remove()
            if on:
                self.garden.add(node)

    def step(self, dt, cursor):
        self.t += dt
        if self.growing:
            grow = [max(0.0, (self.t - start) / span) for start, span in ((0.5, 1.3), (1.7, 0.7))]
            self._settle([max(0.0, story.out_back(k, 1.25)) if k < 1.6 else 1.0 for k in grow])
            self.growing = self.o.rise < 1 or min(grow) < 1.6
        self.snow = min(0.88, self.snow + dt / 420)
        if self._snow_drawn is None or abs(self.snow - self._snow_drawn) > 0.015:
            self._snow_drawn = self.snow
            self.fir.paint(self._paint_tree)
        cheer = self.scene.cheer if self.scene else 0.0
        self._light_wait -= dt
        if self._light_wait <= 0:
            self._light_wait = 0.033 if cheer or self.t < 5 else 0.1
            self._shine(cheer)
        lid = self.scene.lid if self.scene else 0.0
        if lid != self._lid:
            self._lid = lid
            self.boxes.repaint()
        if self.scene:
            self.scene.cursor, self.scene.shelf = cursor, self.shelf
            self.scene.roofs, self.scene.base_y = list(self.o.ledges.values()), self.o.base_y
            self.scene.update(dt, self.o.wind)
            self._draw_actors()

    def _shine(self, cheer):
        """Chiroqlar va yulduz: rasm qayta chizilmaydi, faqat yorqinligi o'zgaradi."""
        t, sin = self.t, math.sin
        for i, item in enumerate(self.lamps):
            lamp, phase, speed, now = item
            on = story.smooth((t - 1.9 - 1.5 * i / len(self.lamps)) / 0.35)      # birin-ketin yonadi
            pulse = 0.66 + 0.34 * sin(t * speed + phase)
            if cheer:
                pulse = max(pulse, cheer * (0.72 + 0.28 * sin(t * 9 + i * 1.9)))
            if abs(on * pulse - now) > 0.03:               # bundan kichik farq ko'zga ko'rinmaydi
                item[3] = on * pulse
                lamp.glow(on * pulse)
        if t > 3.3:
            pop = story.out_back((t - 3.3) / 0.5, 2.2) if t < 4.2 else 1.0
            self.star.turn(pop, 0, 0, pop, 0, -(art_tree.TREE_H + 5) * self.o.scale)
            self.halo.glow(0.45 + 0.55 * min(1.0, 0.45 + 0.35 * sin(t * 1.1) + 0.5 * cheer))

    def _draw_actors(self):
        """Kim qaysi qatlamda turishini hal qiladi. Harakat sekin bo'lsa, har kadrda yangilash shart emas."""
        sc = self.scene
        self._held += 1
        if self._held < self._hold and not (sc and sc.hand):
            return
        moved, low, high = 0.0, self.low, self.high
        draws = {shelf: [] for shelf in self.cast.shelves}
        if sc:
            if sc.visible:
                shelf = high["bird"] if sc.high else low["behind" if sc.behind else "bird"]
                draws[shelf].append((sc.paint_penguin,))
            if sc.man.balls:
                draws[(high if sc.man_up > 2 else low)["man"]].append((sc.paint_man,))
            for t in sc.props():
                shelf = (high if sc.lifted(t) else low)["held" if sc.carried is t else "things"]
                draws[shelf].append((sc.paint_prop, t))
            if sc.bits:
                draws[high["dust"]].append((sc.paint_bits, sc.bits))
        for shelf, todo in draws.items():
            if todo or shelf.shown:
                moved = max(moved, shelf.show(*todo))
        self._hold = max(1, min(3, int(0.5 * self._held / (moved + 0.01))))
        self._held = 0

    def _paint_tree(self, p):
        levels = art_tree.SNOW
        k = next(i for i in range(len(levels) - 1) if self.snow <= levels[i + 1])
        box = QRectF(0, 0, self.fir.width, self.fir.height)
        p.drawImage(box, self.images[k])
        p.setOpacity((self.snow - levels[k]) / (levels[k + 1] - levels[k]))
        p.drawImage(box, self.images[k + 1])

    def _paint_gifts(self, p):
        p.translate(-self._gifts_left, art_gifts.HEIGHT)
        art_gifts.paint_gifts(p, self.inward, self._lid)


# ---------------------------------------------------------------------- ekran ustidagi qatlam
class Overlay:
    """Bitta ekran. step() har kadrda, scan() sekundiga bir necha marta chaqiriladi."""

    def __init__(self, screen, settings, main, on_menu, on_close):
        self.settings, self.main, self.on_menu = settings, main, on_menu
        self.scale = s = screen.devicePixelRatio()
        corner = screen.geometry().topLeft()
        self.box = left, top, right, bottom = desk.monitor(corner.x(), corner.y())
        self.w, self.h = (right - left) / s, (bottom - top) / s
        self.rnd = random.Random()
        self.snows = {}                                    # qayta chizilishi kerak bo'lgan qor qatlamlari
        self.saving = False                                # batareyada ishlayapti: kadrlar kamroq

        self.win = glass.Window(NAME, (left, top, right - left, bottom - top), self._mouse, on_close)
        self.hands = glass.hands()
        self.spot = None                                   # ekranning bosish ushlanadigan kichkina joyi
        self._pos, self._ignore, self._lost, self._stroke = None, 0.0, 0, False
        self.far, self.stage, self.near, self.front, self.floor, self.top = [glass.Node(self.win.root)
                                                                            for _ in range(6)]
        self.stage.clip(-1e5, -1e5, 1e5, 0)                # yer chizig'idan pasti ko'rinmaydi
        # yerdagi qor
        self.ground = piles.Pile(self.w, GROUND_LIMIT, seed=6)
        self.ground.caps = [GROUND_LIMIT] * len(self.ground.cols)
        self.ground.base = piles.dunes(self.w, 4)
        self.lift, self.rise, self.t, self.base_y = 0.0, 0.0, 0.0, self.h
        self.wind = self.wind_goal = 0.0
        tree_x, inward = (TREE_FROM_EDGE, 1) if settings["side"] == "left" else (self.w - TREE_FROM_EDGE, -1)
        if main:
            piles.clearing(self.ground.base, tree_x, inward)
        behind = [v + 3.4 + 2.4 * math.sin(j * 0.085 + 1) for j, v in enumerate(self.ground.base)]
        self.back_snow = Strip(self, self.stage, self.w, BAND, 0, lambda p, first, last, _: piles.paint_snow(
            p, behind, 0, 24, back=True, first=first, last=last))
        self.front_snow = Strip(self, self.floor, self.w, BAND, 0, lambda p, first, last, _: piles.paint_snow(
            p, self._front, 0, 22, first=first, last=last))
        self._front = self.ground.base
        for strip, cols in ((self.back_snow, behind), (self.front_snow, self._front)):
            strip.refresh(cols)
            strip.work(len(strip.tiles))
        self._floor_wait = self._settle_wait = self._bar_wait = self._lift_goal = 0.0

        # oynalar tepasi
        self.ledges = {}
        self.cornice, self.edge, self._pieces = [], [], []     # to'liq ochilgan oynaning tepa chetidagi qor
        self.covered, self.grown = False, 0.0
        self._moved = self._scan_wait = 0.0
        self._ahead, self._looks = None, 0

        # parchalar
        self.pictures = {name: glass.Picture(image.width(), image.height(), lambda p, i=image, o=opacity: (
            p.setOpacity(o), p.drawPixmap(0, 0, i))) for name, (image, opacity) in art_flakes.images(s).items()}
        self.crumbs, self.spare = [], []
        self.drifts = [Drift(self, ((i + self.rnd.random()) / DRIFTS) ** 1.35) for i in range(DRIFTS)]
        self.set_level(settings["snow"])

        self.scene_part = Stage(self, settings, tree_x, inward) if main else None
        self.paused = self.fullscreen = False
        self.shown = 0.0
        self._rise(0.0)
        self._place_layers()
        self._flush()

    def set_level(self, name):
        count = round(LEVELS.get(name, LEVELS["light"]) * self.w / 1536)
        size = lambda d: len(d.flakes)
        while sum(map(size, self.drifts)) < count:
            f, drift = Flake(), min(self.drifts, key=size)
            f.node = glass.Node(drift.node)
            drift.flakes.append(f)
            self._respawn(drift, f, anywhere=True)
        while sum(map(size, self.drifts)) > count:
            max(self.drifts, key=size).flakes.pop().node.remove()

    def _respawn(self, drift, f, anywhere=False):
        """Parcha yana tepadan tusha boshlaydi."""
        r = self.rnd
        name = art_flakes.pick(drift.z, r)
        picture = self.pictures[name]
        f.half = picture.width / 2
        f.node.show(picture)
        f.rot, f.vrot = (0.0, 0.0) if name[0] == "d" else (r.uniform(0, math.tau), r.uniform(-0.6, 0.6))
        f.x = r.uniform(-40, self.w + 40) - drift.sway(self.t)
        f.y = (r.uniform(-60, self.h * 0.92) if anywhere else r.uniform(-50, -10)) - drift.y
        f.seen, f.due = self.t, self.t + r.uniform(0, 0.25)
        self._put(f)

    def _put(self, f):
        a, b, half, s = math.cos(f.rot), math.sin(f.rot), f.half, self.scale
        f.node.turn(a, b, -b, a, f.x * s - half * (a - b), f.y * s - half * (a + b))

    def crumble(self, x, y, vy=0.0):
        """Oynadan to'kilgan qor bo'lagi."""
        if len(self.crumbs) > 240:
            return
        node = self.spare.pop() if self.spare else glass.Node()
        picture = self.pictures[f"b{self.rnd.randrange(1, 5)}"]
        half, s = picture.width / 2, self.scale
        node.show(picture)
        node.slide(x * s - half, y * s - half)
        self.near.add(node)
        self.crumbs.append([node, half, x, y, self.rnd.uniform(-22, 22), vy + self.rnd.uniform(-25, 20)])

    # -- har kadrda
    def step(self, dt):
        """Bitta kadr. Keyingisi uchun sekundiga nechta kadr kerakligini qaytaradi."""
        self.t += dt
        goal = 0.0 if self.paused or self.fullscreen else 1.0
        if self.shown != goal:
            self.shown = goal if abs(self.shown - goal) < 0.02 else approach(self.shown, goal, 7, dt)
            if self.shown == 0.0:
                self._catch(None)
                self.win.show(False)
                return CALM
            if self.shown == 1.0:
                self.win.root.solid()
            else:
                self.win.root.glow(self.shown)
        if self.rnd.random() < dt * 0.1:
            self.wind_goal = self.rnd.uniform(-24, 24)
        self.wind = approach(self.wind, self.wind_goal, 0.4, dt)
        self._lift(dt)

        pos = self._where()
        inside = 0 <= pos[0] < self.w and 0 <= pos[1] < self.h
        cursor = (pos[0], pos[1] - self.base_y) if inside else None
        self._floor(dt)
        self._fall(dt)
        self._crumbs(dt)
        self._follow_windows(dt)
        self._drip(dt)
        if self.scene_part:
            self._touch(pos, cursor)
            self.scene_part.step(dt, cursor)
        self._flush()
        return self._pace(goal)

    def _pace(self, goal):
        """Tez harakat bo'lsa, silliq ko'rinishi uchun kadrlar ko'payadi, boshqa paytda tejaladi."""
        part, scene = self.scene_part, self.scene_part and self.scene_part.scene
        lively = (self.crumbs or self._moved > 0 or self.lift != self._lift_goal or self.shown != goal or self._stroke
                  or part and part.t < 4.2 or scene and (scene.hand or scene.aloft))
        return LIVELY if lively else SAVING if self.saving else CALM

    def _flush(self):
        """O'zgargan qor qayta chiziladi, lekin navbat bilan: og'ir kadr bo'lib, harakat tutilib qolmasin."""
        limit = 2
        for strip in list(self.snows):
            limit -= strip.work(limit)
            if strip.left:
                break
            del self.snows[strip]

    def _lift(self, dt):
        """Taskbar chiqsa, hamma narsa uning ustiga ko'tariladi."""
        self._bar_wait -= dt
        if self._bar_wait <= 0 or self.lift != self._lift_goal:
            self._bar_wait, goal = 0.1, 0.0
            top = desk.taskbar_top() if self.main else None
            if top is not None:
                goal = (self.box[3] - top) / self.scale
            self._lift_goal = goal if 4 < goal < 160 else 0.0
        goal = self._lift_goal
        if self.lift != goal:
            self.lift = approach(self.lift, goal, 18, dt)
            if abs(self.lift - goal) < 0.3:
                self.lift = goal
            self._place_layers()

    def _place_layers(self):
        self.base_y = self.h - self.lift
        for layer in (self.stage, self.floor, self.top):
            layer.move(0, self.base_y * self.scale)

    # -- sichqoncha
    def _where(self):
        """Kursor shu ekranning qayerida."""
        x, y = desk.cursor()
        return (x - self.box[0]) / self.scale, (y - self.box[1]) / self.scale

    def _touch(self, pos, cursor):
        """Bosishlar ostidagi oynaga o'tib ketadi, faqat kursor o'ynasa bo'ladigan narsa ustida bo'lsa, ushlanadi."""
        scene, moved, self._pos, self._stroke = self.scene_part.scene, pos != self._pos, pos, False
        if not scene:
            self._catch(None)
            return
        if not moved and not self.spot and not scene.hand:             # sichqonchaga tegilmayapti
            scene.hover = None
            return
        scene.mouse = min(max(pos[0], 0), self.w), min(max(pos[1], 0), self.h) - self.base_y
        if scene.hand:
            self._lost = 0 if desk.pressed() else self._lost + 1
            if self._lost > 3 or self.paused or self.fullscreen:       # tugma boshqa joyda qo'yib yuborilgan
                scene.let_go()
            return
        target = None
        if cursor and self.settings["touch"] and self.shown == 1.0 and self.t > self._ignore:
            target = scene.at(*cursor)
            if target and not self.spot and (not moved or desk.pressed()):
                target = None                             # kursor tinch turibdi yoki boshqa narsa sudralyapti
        if not self._catch(pos if target else None):
            target = None
        scene.hover, self._stroke = target, bool(target and moved)

    def _catch(self, pos):
        """pos - bosish kursor ostidagi kichkina joydagina ushlanadi. None - hech qayerda.

        Ustida boshqa dasturning menyusi yoki oynasi bo'lsa, ushlanmaydi va None qaytadi."""
        old, s, half = self.spot, self.scale, round(SPOT * self.scale)
        spot = pos and (round(pos[0] * s) + self.box[0] - half, round(pos[1] * s) + self.box[1] - half,
                        half * 2, half * 2)
        if spot != old:
            self.spot = spot if self.win.catch(spot) else None
            if bool(old) != bool(self.spot):
                self.win.point(self.hands[0] if self.spot else None)
        return self.spot

    def _mouse(self, kind):
        """Ushlangan bosish: "press", "release", "menu" yoki "wheel"."""
        scene = self.scene_part and self.scene_part.scene
        if not scene:
            return
        if kind == "wheel":                               # sahifani aylantirish ostidagi oynaga tegishli
            self._ignore = self.t + 0.8
        elif kind == "menu":
            if not scene.hand:
                self.on_menu()
        elif kind == "release":
            scene.release()
            self.win.point(self.hands[0])
        else:
            x, y = self._where()
            y -= self.base_y
            target = scene.at(x, y) or scene.hover
            if target:
                self._lost = 0
                scene.press(target, x, y)
                self.win.point(self.hands[1])

    # -- qor
    def _rise(self, k):
        """Boshida qor asta ko'tariladi: rasm qayta chizilmaydi, bo'yiga cho'ziladi."""
        self.ground.cols = [v * k for v in self.ground.base]
        for strip in (self.back_snow, self.front_snow):
            if k < 1:
                strip.node.turn(1, 0, 0, k, 0, -strip.up * k)
            else:
                strip.node.straight()
                strip.place(0, 0)

    def _floor(self, dt):
        g = self.ground
        if self.rise < 1.0:
            self.rise = min(1.0, self.rise + dt / 3.2)
            self._rise(story.smooth(self.rise))
            return
        self._settle_wait += dt
        if self._settle_wait > 0.7:
            g.settle(self._settle_wait)
            if self.settings["windows"]:
                for ledge in self.ledges.values():
                    ledge.grow(self._settle_wait)
            self._settle_wait, g.dirty = 0.0, True
        self._floor_wait -= dt
        if g.dirty and self._floor_wait <= 0:
            digging = self.scene_part and self.scene_part.scene and self.scene_part.scene.digging
            self._floor_wait = 0.05 if digging else 0.5
            g.dirty, self._front = False, g.cols
            self.front_snow.refresh(g.cols)

    def _fall(self, dt):
        t, wind, s, sin = self.t, self.wind * dt, self.scale, math.sin
        for d in self.drifts:
            d.y = y = d.y + d.vy * dt
            d.x += wind * (0.3 + d.z)
            x = d.x + sin(t * d.freq + d.phase) * d.amp
            d.node.slide(x * s, y * s)
            for f in d.flakes:
                if f.due <= t:
                    self._check(d, f, x + f.x, y + f.y, dt)
            if y > 4000:                                   # son kattalashsa, aniqligi yo'qoladi
                d.x, d.y = 0.0, 0.0
                for f in d.flakes:
                    f.x, f.y = f.x + x - d.sway(t), f.y + y
                    self._put(f)
                d.node.slide(d.sway(t) * s, 0)

    def _check(self, drift, f, x, y, dt):
        """Parcha biror joyga qo'ndimi? Yo'q bo'lsa, unga yana qachon qarash kerakligi hisoblanadi."""
        speed = drift.vy
        left = self.base_y - self.ground.height(x) + f.half / self.scale - y       # yergacha qolgan yo'l
        if left <= 0:
            self.ground.add(x, 0.25 + 0.5 * drift.z)
        for ledge in self.ledges.values() if left > 0 else ():
            if ledge.rect[0] <= x <= ledge.rect[2]:
                gap = ledge.gap(x, y)
                if gap > 0:
                    left = min(left, gap)
                elif gap > -2 * speed * dt and ledge.open_at(x):
                    ledge.pile.add(x - ledge.rect[0], 0.7 + 1.1 * drift.z)
                    left = 0
                    break
        if left <= 0 or not -90 < x < self.w + 90:
            self._respawn(drift, f)
            return
        wait = min(left / speed, 0.25)
        if f.vrot:                                         # aylanishi: siljishi sezilmaydigan qadamlar bilan
            f.rot += f.vrot * (self.t - f.seen)
            wait = min(wait, max(0.066, 0.4 / (f.half * abs(f.vrot))))
            self._put(f)
        f.seen, f.due = self.t, self.t + wait

    def _crumbs(self, dt):
        alive, s = [], self.scale
        for c in self.crumbs:
            node, half, x, y, vx, vy = c
            c[5] = vy = min(520.0, vy + 620 * dt)
            c[4] *= 1 - 0.8 * dt
            c[2] = x = x + vx * dt
            c[3] = y = y + vy * dt
            if y > self.base_y - self.ground.height(x) + 2:
                self.ground.add(x, 0.3)
                node.remove()
                if len(self.spare) < 60:
                    self.spare.append(node)
            else:
                node.slide(x * s - half, y * s - half)
                alive.append(c)
        self.crumbs = alive

    # -- oynalar
    def _local(self, r):
        left, top, s = self.box[0], self.box[1], self.scale
        return (r[0] - left) / s, (r[1] - top) / s, (r[2] - left) / s, (r[3] - top) / s

    def _follow_windows(self, dt):
        moved = False
        for hwnd, ledge in list(self.ledges.items()):
            r = desk.frame(hwnd)
            if r is None:
                self._drop(hwnd)
                continue
            rect = self._local(r)
            if rect != ledge.rect:
                ledge.follow(rect)
                moved = True
            ledge.show(dt)
        self._moved = 0.3 if moved else max(0.0, self._moved - dt)
        self._scan_wait -= dt
        if moved and self._scan_wait <= 0:                # surilayotganda tartib ham tez o'zgaradi
            self._scan_wait = 0.07
            self._look()

    def _drop(self, hwnd):
        ledge = self.ledges.pop(hwnd)
        ledge.spill(1.0)
        ledge.close()

    def scan(self, all=False):
        """To'liq ekranli dastur ochiqmi, qaysi oynalar bor. Kerak bo'lsa, qatlam qayta ko'rinadi.

        Oynalar ro'yxati boshqa oynaga o'tilganda darrov, tinch paytda esa kamroq tekshiriladi."""
        self.fullscreen = desk.fullscreen_over(*self.box)
        if self.paused or self.fullscreen:
            return
        if not self.win.visible:
            self.win.show(True)
            all = True
        self.win.guard()
        ahead, self._looks = desk.ahead(), self._looks - 1
        if all or self._looks <= 0 or ahead != self._ahead:
            self._ahead, self._looks = ahead, 4
            self._look()

    def _look(self):
        """Qaysi oynalar ochiq va qaysi biri ustda."""
        found, above, edge = {}, [], []
        for w in desk.windows() if self.settings["windows"] else ():
            left, top, right, bottom = rect = self._local(w.rect)
            if top <= 2 and bottom > 40 and (w.host or w.maximized):
                edge += desk.visible_parts(max(left, 0), min(right, self.w), 2, above)
            if w.host and not w.maximized and 12 < top < self.h - 90 and right > 30 and left < self.w - 30:
                parts = desk.visible_parts(max(left, 0), min(right, self.w), top - 1, above)
                found[w.hwnd] = (rect, [(a - left, b - left) for a, b in parts])
            above.append(rect)
        edge.sort()
        self.covered = sum(b - a for a, b in edge) > self.w * 0.6
        if self.covered and edge != self.edge:
            self.edge = edge
            self._line()
        for hwnd in [h for h in self.ledges if h not in found]:
            self._drop(hwnd)
        for hwnd, (rect, parts) in found.items():
            ledge = self.ledges.get(hwnd)
            if ledge is None:
                self.ledges[hwnd] = Ledge(self, hwnd, rect, parts)
            elif parts != ledge.parts:
                ledge.parts, ledge.changed = parts, True

    def _line(self):
        """Tepadagi qor chizig'i: rasmi bitta, u faqat oyna ko'rinib turgan joylarda ko'rsatiladi."""
        s = self.scale
        if not self.cornice:
            shape = piles.Cornice(self.w)
            size = math.ceil(self.w * s), math.ceil(shape.HEIGHT * s)
            for paint in (shape.paint_ice, shape.paint_snow):
                self.cornice.append((glass.Node(self.front), glass.Picture(*size, lambda p: (p.scale(s, s), paint(p)))))
            self._hang()
        for node in self._pieces:
            node.remove()
        self._pieces = [glass.Node(row, picture) for row, picture in self.cornice for _ in self.edge]
        for node, (a, b) in zip(self._pieces, self.edge * 2):
            node.clip(a * s, 0, b * s, self.cornice[0][1].height)

    def _hang(self):
        """O'sishi - rasmni bo'yiga cho'zish: qayta chizilmaydi."""
        for (row, _), tall in zip(self.cornice, (max(0.0, self.grown * 2 - 1), self.grown)):
            row.turn(1, 0, 0, tall, 0, 0)

    def _drip(self, dt):
        """To'liq ochilgan oyna tepasidagi qor asta o'sadi, oyna ketsa, pastga to'kiladi."""
        old = self.grown
        if self.covered:
            self.grown = min(1.0, old + (1.04 - old) * dt / 14)
        elif old > 0:
            if old > 0.12:
                for _ in range(int(90 * old)):
                    x = self.rnd.uniform(0, self.w)
                    self.crumble(x, self.rnd.uniform(0, 7) * old, self.rnd.uniform(-20, 90))
            self.grown = 0.0
        if self.grown != old:
            self._hang()

    # -- boshqaruv
    def clear(self):
        """Yig'ilgan qor kamayadi. Archa, sovg'alar va qor bola tagi tekis qoladi: havoda osilmasin."""
        part, cols = self.scene_part, []
        for j, v in enumerate(self.ground.base):
            keep = 0.0
            if part:
                u = (j * piles.COL - part.tree_x) * part.inward
                keep = 1 - story.smooth(min(1.0, max(-74 - u, u - 124, 0) / 130))
            cols.append(v * 0.35 + (v * 0.65 - 2) * keep)
        self.ground.cols = cols
        self.ground.dirty = True
        for ledge in self.ledges.values():
            ledge.spill(1.0)
        if self.scene_part:
            self.scene_part.snow = 0.05

    def close(self):
        self.win.close()
        vars(self).clear()                                 # hamma rasm darrov xotiradan ketadi
