"""Snow Penguin - ish stolidagi qish.

- Qor parchalari yog'adi, yerda va oynalar tepasida yig'iladi
- Archa yonida pingvincha yig'ilgan qordan qor bola yasaydi
- Oynani surganda ustidagi qor to'kiladi, taskbar chiqqanda sahna ko'tariladi
- Pingvincha va qor bolani sichqoncha bilan o'ynatsa bo'ladi, boshqa bosishlar ostidagi oynaga o'tadi

Ishga tushirish: faylni ikki marta bosing. Boshqarish: soat yonidagi ikonka.

Fayllar: overlay.py - ekrandagi qatlam, glass.py - uni Windows'ga chiqarish, story.py - hikoya,
play.py - sichqoncha bilan o'ynash, moves.py - harakat hisoblari, art_*.py - rasmlar,
piles.py - yig'ilgan qor, desk.py - Windows oynalari, watch.py - batareya va qulf,
startup.py - Windows bilan birga ochilish, lang.py - tarjimalar, home.py va product.json - nom va versiya.
"""
import gc
import json
import os
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QActionGroup, QCursor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QMenu, QMessageBox,
                               QPlainTextEdit, QPushButton, QSystemTrayIcon, QVBoxLayout, QWidget)

import art_actors
import desk
import glass
import lang
import startup
from home import HERE, NAME, PRODUCT, VERSION, data_dir, forget, log_errors
from lang import tr
from overlay import LEVELS, LIVELY, Overlay
from watch import Watch

DEFAULTS = {"snow": "light", "tree": True, "penguin": True, "windows": True, "touch": True,
            "collect_snow": True, "side": "right",
            "lang": "auto", "greeted": False}
SCAN = 0.25              # oynalar tartibi shuncha soniyada bir tekshiriladi


# ---------------------------------------------------------------------- dastur
class About(QDialog):
    """Versiya va litsenziyalar."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("about"))
        self.setWindowIcon(app_icon())
        face, words, close = QLabel(), QLabel(), QPushButton(tr("close"))
        face.setPixmap(app_icon().pixmap(64, 64))
        words.setText(f"<p style='font-size:17px'><b>{NAME}</b></p><p>{tr('version')} {VERSION}"
                      + (f"<br>© 2026 {PRODUCT['author']}" if PRODUCT["author"] else "")
                      + f"</p><p>{tr('what')}</p>")
        words.setWordWrap(True)
        text = QPlainTextEdit(licences())
        text.setReadOnly(True)
        close.clicked.connect(self.close)
        top, bottom, page = QHBoxLayout(), QHBoxLayout(), QVBoxLayout(self)
        top.addWidget(face, 0, Qt.AlignTop)
        top.addSpacing(10)
        top.addWidget(words, 1)
        bottom.addStretch()
        bottom.addWidget(close)
        page.setContentsMargins(20, 18, 20, 16)
        page.addLayout(top)
        page.addSpacing(6)
        page.addWidget(QLabel(tr("licences")))
        page.addWidget(text)
        page.addLayout(bottom)
        self.resize(520, 430)


def licences():
    """Dastur ichidagi Qt va Python litsenziyalari, bitta matn qilib."""
    folder = HERE / "licences"
    names = ("NOTICES.txt", "LGPL-3.0.txt", "GPL-3.0.txt", "PYTHON.txt")
    return ("\n\n" + "=" * 70 + "\n\n").join(
        (folder / n).read_text(encoding="utf-8").strip() for n in names if (folder / n).exists())


class App:
    def __init__(self, qt):
        self.qt, self.running = qt, True
        self.file = data_dir() / "settings.json"
        self.settings = dict(DEFAULTS)
        try:
            saved = json.loads(self.file.read_text(encoding="utf-8"))
            for key, usual in DEFAULTS.items():              # fayl buzilgan bo'lsa ham dastur ochilaveradi
                if type(saved.get(key)) is type(usual):
                    self.settings[key] = saved[key]
        except (OSError, ValueError, AttributeError):
            pass
        if self.settings["snow"] not in LEVELS:
            self.settings["snow"] = DEFAULTS["snow"]
        lang.use(self.settings["lang"])
        self.overlays, self.watched = [], []
        self.paused, self.card = False, None
        self.broken = self._scan_wait = 0
        self.busy = True                                     # tez harakat: yadro ham tez ishlasin
        self.rebuild = QTimer(interval=700, singleShot=True)
        self.rebuild.timeout.connect(self.build)
        self.sleeper = QTimer(interval=1000, timerType=Qt.VeryCoarseTimer)       # to'liq ekran tugashini kutadi
        self.sleeper.timeout.connect(self.wake)
        self.clock = glass.Clock(self._beat)
        self.watch = Watch(self.wake, self.leave, self.rebuild.start)
        self._start()
        for signal in (qt.screenAdded, qt.screenRemoved, qt.primaryScreenChanged):
            signal.connect(lambda *_: self.rebuild.start())
        self.anchor = QWidget(None, Qt.Tool | Qt.FramelessWindowHint)    # ko'rinmas: menyu shunga tayanadi
        self.anchor.setWindowOpacity(0)
        self.anchor.resize(1, 1)
        self.guard = QTimer(interval=40)
        self.guard.timeout.connect(self._outside)
        self.tray = QSystemTrayIcon(app_icon(), qt)
        self.tray.setToolTip(NAME)
        self.tray.activated.connect(self._clicked)
        self.tray.messageClicked.connect(self.open_menu)
        self._menu()
        self.tray.show()
        glass.listen(desk.doorbell(), self.open_menu)        # dastur yana ochilsa, menyusi chiqadi
        glass.listen(desk.exitbell(), self.leave)            # o'rnatgich yangilamoqchi yoki o'chirmoqchi
        if not self.settings["greeted"]:
            QTimer.singleShot(13000, self.greet)     # pingvincha chiqib, qo'l silkitib bo'lgach

    # -- ekran
    def _start(self):
        glass.start()
        self._screens()

    def _screens(self):
        """Har bir ekranga bittadan qatlam."""
        primary = self.qt.primaryScreen()
        for s in self.qt.screens():
            main = s is primary or s == primary
            self.overlays.append(Overlay(s, self.settings, main, self.open_menu, self.leave))
            self.overlays[-1].paused = self.paused
            if s not in self.watched:
                self.watched.append(s)
                s.geometryChanged.connect(lambda *_: self.rebuild.start())
        self.wake()

    def _clean(self):
        self.clock.stop()
        while self.overlays:
            self.overlays.pop().close()
        gc.collect()                                         # eski rasmlar xotiradan darrov ketsin

    def build(self):
        """Hammasi yangidan: ekranlar yoki archaning tomoni o'zgardi."""
        try:
            self._clean()
            self._start()
        except OSError:
            self._trouble()

    def _trouble(self):
        """Windows'ning ekran tizimi javob bermadi: birozdan keyin qaytadan uriniladi."""
        log_errors(*sys.exc_info())
        self.broken += 1
        self.clock.stop()
        if self.broken > 8:
            self.no_graphics()
        else:
            self.rebuild.start(min(60, 2 ** self.broken) * 1000)

    def wake(self):
        """Holat o'zgardi. Ko'rinadigan narsa bo'lsa, soat yuradi, bo'lmasa, protsessorga umuman ish yo'q."""
        self.sleeper.stop()
        if not self.watch.active or not self.overlays:
            self.clock.stop()
            return
        for o in self.overlays:
            o.saving = self.watch.saving
            o.scan(True)
        self._scan_wait = SCAN
        self._rest() or self.clock.start()

    def _rest(self):
        """Hamma qatlam yashirin bo'lsa, soatni to'xtatadi."""
        if any(o.win.visible for o in self.overlays):
            return False
        self.clock.stop()
        self._hurry(False)
        if not self.paused:
            self.sleeper.start()
        return True

    def _beat(self, dt):
        """Bitta kadr. Keyingisi uchun sekundiga nechta kadr kerakligini qaytaradi."""
        try:
            self._scan_wait -= dt
            if self._scan_wait <= 0:
                self._scan_wait = SCAN
                for o in self.overlays:
                    o.scan()
            rate = max([o.step(dt) for o in self.overlays if o.win.visible], default=0)
            glass.commit()
        except OSError:
            self._trouble()
            return 0
        self.broken = 0
        self._hurry(rate == LIVELY)
        self._rest()
        return rate

    def _hurry(self, on):
        if on != self.busy:
            self.busy = on
            desk.gentle(not on)

    def leave(self):
        self.running = False

    def close(self):
        """Chiqishda hamma narsa o'z joyiga qaytadi."""
        self.tray.hide()
        self.sleeper.stop()
        self.rebuild.stop()
        self._clean()
        self.clock.close()
        self.watch.close()

    def save(self, key, value):
        self.settings[key] = value
        fresh = self.file.with_suffix(".new")                # yozish yarmida uzilsa ham, eskisi butun qoladi
        try:
            fresh.write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(fresh, self.file)
        except OSError:
            pass

    @property
    def stages(self):
        return [o.scene_part for o in self.overlays if o.scene_part]

    # -- menyu
    def _menu(self):
        menu = QMenu()

        def choice(title, options, now, pick):
            sub, group = menu.addMenu(title), QActionGroup(menu)
            for key, name in options:
                act = sub.addAction(name)
                act.setCheckable(True)
                act.setChecked(key == now)
                group.addAction(act)
                act.triggered.connect(lambda _=False, k=key: pick(k))

        def switch(name, on, fn):
            act = menu.addAction(name)
            act.setCheckable(True)
            act.setChecked(on)
            act.toggled.connect(fn)
            return act

        choice(tr("amount"), [(k, tr(k)) for k in LEVELS], self.settings["snow"], self.set_snow)
        choice(tr("place"), [(k, tr(k)) for k in ("right", "left")], self.settings["side"], self.set_side)
        menu.addSeparator()
        switch(tr("tree"), self.settings["tree"], self.set_tree)
        switch(tr("penguin"), self.settings["penguin"], self.set_penguin)
        switch(tr("windows"), self.settings["windows"], self.set_windows)
        switch(tr("touch"), self.settings["touch"], lambda on: self.save("touch", on))
        switch(tr("collect_snow"), self.settings["collect_snow"], self.set_collect_snow)
        menu.addSeparator()
        menu.addAction(tr("again")).triggered.connect(self.again)
        menu.addAction(tr("clear")).triggered.connect(lambda: [o.clear() for o in self.overlays])
        menu.addSeparator()
        choice(tr("language"), [("auto", tr("auto")), *lang.LANGUAGES.items()], self.settings["lang"], self.set_lang)
        if desk.packaged():                                  # yoqish-o'chirish Windows sozlamalarida
            menu.addAction(tr("startup")).triggered.connect(lambda: os.startfile("ms-settings:startupapps"))
        elif startup.available():
            with_windows = switch(tr("startup").rstrip("."), startup.enabled(), self.set_startup)
            menu.aboutToShow.connect(lambda: with_windows.setChecked(startup.enabled()))
        menu.addAction(tr("about")).triggered.connect(self.about)
        menu.addSeparator()
        switch(tr("pause"), self.paused, self.pause)
        menu.addAction(tr("quit")).triggered.connect(self.leave)
        menu.aboutToHide.connect(self.anchor.hide)
        self.menu = menu

    def _clicked(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.Context):
            self.open_menu()

    def open_menu(self, *_):
        """Avval ko'rinmas oyna faollashadi, aks holda menyu o'zidan o'zi yopilib qoladi."""
        pos = QCursor.pos()
        self.anchor.move(pos)
        self.anchor.show()
        self.anchor.activateWindow()

        def show():
            desk.clicked()                                   # menyuni ochgan bosish hisobga olinmasin
            self.menu.popup(pos)
            self.guard.start()
        QTimer.singleShot(50, show)

    def _outside(self):
        """Tashqariga bosilganda menyu yopiladi, hatto Windows uni faollashtirmagan bo'lsa ham."""
        if not self.menu.isVisible():
            self.guard.stop()
        elif desk.clicked() and not self.qt.widgetAt(QCursor.pos()):
            self.menu.close()

    def greet(self):
        """Birinchi ochilishda: dastur qayerdan boshqarilishini aytadi."""
        self.tray.showMessage(NAME, tr("hello"), app_icon(), 9000)
        self.save("greeted", True)

    def about(self):
        if self.card:
            self.card.close()
        self.card = About()
        self.card.show()
        self.card.activateWindow()

    def no_graphics(self, *_):
        self.tray.hide()
        QMessageBox.warning(None, NAME, tr("graphics"))
        self.leave()

    # -- sozlamalar
    def set_lang(self, code):
        self.save("lang", code)
        lang.use(code)
        QTimer.singleShot(0, self._menu)                     # ochiq menyu yopilgandan keyin yangilanadi

    def set_snow(self, name):
        self.save("snow", name)
        for o in self.overlays:
            o.set_level(name)

    def set_side(self, side):
        if side != self.settings["side"]:
            self.save("side", side)
            self.build()

    def set_tree(self, on):
        self.save("tree", on)
        for s in self.stages:
            s.show_parts()

    def set_penguin(self, on):
        self.save("penguin", on)
        for s in self.stages:
            s.set_penguin(on)

    def set_windows(self, on):
        self.save("windows", on)
        self.wake()

    def set_collect_snow(self, on):
        self.save("collect_snow", on)
        for stage in self.stages:
            if stage.scene:
                stage.scene.collect_snow = on

    def set_startup(self, on):
        if on != startup.enabled():                          # menyu holatni yangilaganda qayta yozilmasin
            try:
                startup.enable(on)
            except OSError:                                  # tashkilot kompyuterida taqiqlangan bo'lishi mumkin
                log_errors(*sys.exc_info())

    def pause(self, on):
        self.paused = on
        for o in self.overlays:
            o.paused = on
        self.wake()

    def again(self):
        for s in self.stages:
            if s.scene:
                s.scene.again()


def face(n):
    """n x n pikselli pingvincha. Kichik ikonkada faqat boshi: shunda ham aniq ko'rinadi."""
    img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    size = 39.0 if n <= 36 else 58.0
    p.scale(n / size, n / size)
    p.translate(size / 2, 56.5)
    art_actors.penguin(p, art_actors.Pose())
    p.end()
    return img


def app_icon():
    icon = QIcon()
    for n in (16, 20, 24, 32, 40, 48, 64, 256):
        icon.addPixmap(QPixmap.fromImage(face(n)))
    return icon


def main():
    sys.excepthook = log_errors
    if {"--quit", "--forget"} & set(sys.argv):          # o'rnatgich chaqiradi, ekranda hech narsa ko'rinmaydi
        desk.send_away()
        if "--forget" in sys.argv:
            startup.enable(False)
            forget()
        return
    if not desk.only_copy():
        desk.call_first_copy()
        return
    startup.refresh()
    qt = QApplication(sys.argv)
    qt.setApplicationDisplayName(NAME)
    qt.setQuitOnLastWindowClosed(False)
    glass.one_painter()
    gc.collect()
    gc.freeze()                                         # dastur kodi xotira tozalashda qayta ko'rilmaydi
    try:
        app = App(qt)
    except Exception as e:                              # jim turib qolmasin: xabar beradi va yopiladi
        log_errors(*sys.exc_info())
        QMessageBox.critical(None, NAME, tr("graphics" if isinstance(e, OSError) else "failed"))
        os._exit(1)
    glass.run(qt, lambda: app.running)
    app.close()


if __name__ == "__main__":
    main()
