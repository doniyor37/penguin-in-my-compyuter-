"""Ekran ustidagi shaffof oyna va undagi kichik rasmlar.

Har bir narsa (parcha, archa, pingvincha...) alohida kichik rasm. Dastur faqat uning joyini aytadi,
ekranga esa Windows'ning o'zi chiqaradi (DirectComposition). Butun ekran qayta chizilmaydi va
videokarta drayveriga murojaat qilinmaydi, shuning uchun kompyuterga og'irligi tushmaydi.

Bu yerdagi hamma o'lchamlar haqiqiy piksellarda. Nimadir buzilsa, OSError chiqadi.
"""
import ctypes
import ctypes.wintypes as wt
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

_P, _F, _U = ctypes.c_void_p, ctypes.c_float, ctypes.c_uint
_user = ctypes.WinDLL("user32", use_last_error=True)
_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_dwm = ctypes.WinDLL("dwmapi")


# ---------------------------------------------------------------------- COM
class Guid(ctypes.Structure):
    _fields_ = [("a", wt.DWORD), ("b", wt.WORD), ("c", wt.WORD), ("d", ctypes.c_ubyte * 8)]


class _Point(ctypes.Structure):
    _fields_ = [("x", wt.LONG), ("y", wt.LONG)]


class _Box(ctypes.Structure):
    _fields_ = [(n, _U) for n in ("left", "top", "front", "right", "bottom", "back")]


class _Matrix(ctypes.Structure):
    _fields_ = [(n, _F) for n in ("a", "b", "c", "d", "x", "y")]


class _Rect(ctypes.Structure):
    _fields_ = [(n, _F) for n in ("left", "top", "right", "bottom")]


def guid(text):
    a, b, c, d, e = text.split("-")
    return Guid.from_buffer_copy(b"".join(bytes.fromhex(x)[::-1] for x in (a, b, c)) + bytes.fromhex(d + e))


def _method(index, *args, result=ctypes.HRESULT):
    """COM ob'ektining index-raqamli funksiyasi. Xato qaytarsa, OSError chiqadi."""
    return ctypes.WINFUNCTYPE(result, *args)(index, f"m{index}")


_out = ctypes.POINTER(_P)
_query = _method(0, ctypes.POINTER(Guid), _out)
_release = _method(2, result=ctypes.c_ulong)
# IDCompositionDevice
_commit = _method(3)
_new_target = _method(6, wt.HWND, wt.BOOL, _out)
_new_visual = _method(7, _out)
_new_surface = _method(8, _U, _U, _U, _U, _out)
_new_effect = _method(23, _out)
# IDCompositionVisual
_offset_x, _offset_y = _method(4, _F), _method(6, _F)
_transform, _no_transform = _method(8, ctypes.POINTER(_Matrix)), _method(7, _P)
_effect, _smooth, _border = _method(10, _P), _method(11, _U), _method(12, _U)
_clip = _method(14, ctypes.POINTER(_Rect))
_content, _add, _remove = _method(15, _P), _method(16, _P, wt.BOOL, _P), _method(17, _P)
_set_root = _method(3, _P)                             # IDCompositionTarget
_opacity = _method(4, _F)                              # IDCompositionEffectGroup
_begin = _method(3, _P, ctypes.POINTER(Guid), _out, ctypes.POINTER(_Point))      # IDCompositionSurface
_end = _method(4)
_upload = _method(48, _P, _U, ctypes.POINTER(_Box), _P, _U, _U, result=None)      # ID3D11DeviceContext

_DXGI = guid("54ec77fa-1377-44e6-8c32-88fd5f44c84c")
_DCOMP = guid("C37EA93A-E7AA-450D-B16F-9746CB0407F3")
_TEXTURE = guid("6f15aaf2-d208-4e89-9ab4-489535d34f9c")
_BGRA, _PREMULTIPLIED = 87, 1


class _Ref(_P):
    """COM ob'ektiga havola. Kerak bo'lmay qolganda o'zi bo'shatiladi."""

    def __del__(self, free=_release):
        if self.value:
            free(self)


def _make(method, *args):
    made = _Ref()
    method(*args, ctypes.byref(made))
    return made


# ---------------------------------------------------------------------- qurilma va rasmlar
class _Device:
    """Rasmlarni Windows'ga topshiradigan qurilma. Drayversiz (WARP): rasmlarni protsessor tayyorlaydi."""

    def __init__(self):
        self.d3d, self.context = _Ref(), _Ref()
        warp, flags = 5, 0x20 | 0x8                   # BGRA rasmlar, qo'shimcha oqimlarsiz
        create = ctypes.WinDLL("d3d11").D3D11CreateDevice
        create.argtypes = [_P, _U, _P, _U, _P, _U, _U, _out, _P, _out]
        create.restype = ctypes.HRESULT
        create(None, warp, None, flags, None, 0, 7, ctypes.byref(self.d3d), None, ctypes.byref(self.context))
        dxgi = _make(_query, self.d3d, ctypes.byref(_DXGI))
        create = ctypes.WinDLL("dcomp").DCompositionCreateDevice
        create.argtypes, create.restype = [_P, ctypes.POINTER(Guid), _out], ctypes.HRESULT
        self.dcomp = _make(create, dxgi, ctypes.byref(_DCOMP))
        self.sheet, self.address = None, 0

    def painter(self, width, height):
        """Umumiy varaqning toza burchagida chizish uchun."""
        sheet = self.sheet
        if sheet is None or sheet.width() < width or sheet.height() < height:
            if sheet is not None:
                width, height = max(width, sheet.width()), max(height, sheet.height())
            self.sheet = sheet = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
            self.address = ctypes.addressof(ctypes.c_char.from_buffer(sheet.bits()))
        p = QPainter(sheet)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(0, 0, width, height, Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        return p


_device = None


def start():
    """Qurilmani (qayta) ishga tushiradi. Eski rasm va oynalar bundan oldin yopilgan bo'lishi kerak."""
    global _device
    if _device:
        try:
            commit()                                   # aks holda Windows eski qurilmani xotirada ushlab turadi
        except OSError:
            pass                                       # qurilma allaqachon ishdan chiqqan
        _device = None
    _device = _Device()


def commit():
    """Oxirgi chaqiruvdan beri bo'lgan o'zgarishlarni bittada ekranga chiqaradi."""
    _commit(_device.dcomp)


class Picture:
    """Ekranda ko'rsatiladigan rasm."""

    __slots__ = ("com", "width", "height")

    def __init__(self, width, height, draw=None):
        self.width, self.height = width, height
        self.com = _make(_new_surface, _device.dcomp, width, height, _BGRA, _PREMULTIPLIED)
        if draw:
            self.paint(draw)

    def paint(self, draw):
        """draw(QPainter) - rasmni qaytadan chizadigan funksiya."""
        d, w, h = _device, self.width, self.height
        p = d.painter(w, h)
        try:
            draw(p)
        finally:
            p.end()
        texture, at = _Ref(), _Point()
        _begin(self.com, None, ctypes.byref(_TEXTURE), ctypes.byref(texture), ctypes.byref(at))
        try:
            box = _Box(at.x, at.y, 0, at.x + w, at.y + h, 1)
            _upload(d.context, texture, 0, ctypes.byref(box), d.address, d.sheet.bytesPerLine(), 0)
        finally:
            del texture
            _end(self.com)


def one_painter():
    """Qt katta rasmni bo'lib chizish uchun yadrolar soniga teng oqim ochadi. Bizga bittasi yetadi."""
    try:
        core = ctypes.WinDLL("Qt6Core.dll", handle=_kernel.GetModuleHandleW("Qt6Core.dll"))
        pool = core["?qtGuiInstance@QThreadPoolPrivate@@SAPEAVQThreadPool@@XZ"]
        limit = core["?setMaxThreadCount@QThreadPool@@QEAAXH@Z"]
    except (OSError, AttributeError):                  # Qt'ning boshqa versiyasi: cheklanmasa ham ishlayveradi
        return
    pool.restype, limit.argtypes, limit.restype = _P, (_P, ctypes.c_int), None
    limit(pool(), 1)


def picture_of(image):
    """QImage yoki QPixmap'dan rasm."""
    return Picture(image.width(), image.height(),
                   lambda p: (p.drawPixmap if hasattr(image, "toImage") else p.drawImage)(0, 0, image))


class Node:
    """Ekrandagi bitta joy: o'z rasmi va ichidagi boshqa joylar bilan."""

    __slots__ = ("com", "parent", "_matrix", "_glow")

    def __init__(self, parent=None, picture=None):
        self.com, self.parent = _make(_new_visual, _device.dcomp), None
        self._matrix = self._glow = None
        if picture:
            _content(self.com, picture.com)
        if parent:
            parent.add(self)

    def show(self, picture):
        _content(self.com, picture.com if picture else None)

    def move(self, x, y):
        _offset_x(self.com, x)
        _offset_y(self.com, y)

    def turn(self, a, b, c, d, x, y):
        """Ixtiyoriy burish va cho'zish: (px, py) -> (a*px + c*py + x, b*px + d*py + y)."""
        m = self._matrix
        if m is None:
            m = self._matrix = _Matrix()
        m.a, m.b, m.c, m.d, m.x, m.y = a, b, c, d, x, y
        _transform(self.com, m)

    def slide(self, x, y):
        """Burilishi o'zgarmaydi, faqat suriladi. Tez-tez suriladigan rasm uchun eng arzon yo'l."""
        m = self._matrix
        if m is None:
            m = self._matrix = _Matrix(1, 0, 0, 1)
        m.x, m.y = x, y
        _transform(self.com, m)

    def straight(self):
        """Burish bekor qilinadi: rasm piksellarga aniq tushadi."""
        _no_transform(self.com, None)

    def glow(self, opacity):
        """Butun rasmning yorqinligi, 0..1."""
        if self._glow is None:
            self._glow = _make(_new_effect, _device.dcomp)
            _effect(self.com, self._glow)
        _opacity(self._glow, opacity)

    def solid(self):
        """Yorqinlik bekor qilinadi: rasm to'liq ko'rinadi."""
        if self._glow is not None:
            _effect(self.com, None)
            self._glow = None

    def clip(self, left, top, right, bottom):
        """Faqat shu to'rtburchak ichi ko'rinadi."""
        _clip(self.com, _Rect(left, top, right, bottom))

    def add(self, child):
        """Yangi rasm hamma aka-ukalarining ustiga qo'yiladi."""
        child.remove()
        _add(self.com, child.com, False, None)
        child.parent = self

    def remove(self):
        if self.parent is not None:
            _remove(self.parent.com, self.com)
            self.parent = None


# ---------------------------------------------------------------------- oyna
_PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, _U, wt.WPARAM, wt.LPARAM)


class _Class(ctypes.Structure):
    _fields_ = [("size", _U), ("style", _U), ("proc", _PROC), ("extra", ctypes.c_int), ("more", ctypes.c_int),
                ("module", _P), ("icon", _P), ("cursor", _P), ("brush", _P), ("menu", wt.LPCWSTR),
                ("name", wt.LPCWSTR), ("small", _P)]


for _lib, _name, _args, _res in (
        (_user, "DefWindowProcW", [wt.HWND, _U, wt.WPARAM, wt.LPARAM], ctypes.c_ssize_t),
        (_user, "RegisterClassExW", [ctypes.POINTER(_Class)], wt.ATOM),
        (_user, "CreateWindowExW", [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD] + [ctypes.c_int] * 4 + [_P] * 4, wt.HWND),
        (_user, "DestroyWindow", [wt.HWND], wt.BOOL),
        (_user, "ShowWindow", [wt.HWND, ctypes.c_int], wt.BOOL),
        (_user, "SetWindowPos", [wt.HWND, _P] + [ctypes.c_int] * 4 + [_U], wt.BOOL),
        (_user, "SetLayeredWindowAttributes", [wt.HWND, wt.DWORD, ctypes.c_ubyte, wt.DWORD], wt.BOOL),
        (_user, "GetWindowLongW", [wt.HWND, ctypes.c_int], wt.LONG),
        (_user, "SetWindowLongW", [wt.HWND, ctypes.c_int, wt.LONG], wt.LONG),
        (_user, "SetPropW", [wt.HWND, wt.LPCWSTR, wt.HANDLE], wt.BOOL),
        (_user, "WindowFromPoint", [wt.POINT], wt.HWND),
        (_user, "SetCursor", [_P], _P),
        (_user, "SetCapture", [wt.HWND], wt.HWND),
        (_user, "ReleaseCapture", [], wt.BOOL),
        (_kernel, "GetModuleHandleW", [wt.LPCWSTR], _P)):
    _f = getattr(_lib, _name)
    _f.argtypes, _f.restype = _args, _res

_hearers = {}                                          # oyna -> xabarlarini tinglaydigan funksiya
_CLASS = "SnowPenguinWindow"


@_PROC
def _hear(hwnd, message, w, l):
    hearer = _hearers.get(hwnd)
    if hearer:
        try:
            answer = hearer(message, w, l)
            if answer is not None:
                return answer
        except Exception:
            sys.excepthook(*sys.exc_info())
    return _user.DefWindowProcW(hwnd, message, w, l)


def make_window(title, box, hearer, style=0):
    """Ramkasiz oyna. hearer(xabar, w, l) javob qaytarmasa, Windows'ning odatiy javobi ishlatiladi."""
    module = _kernel.GetModuleHandleW(None)
    info = _Class(ctypes.sizeof(_Class), 0, _hear, 0, 0, module, None, None, None, None, _CLASS, None)
    if not _user.RegisterClassExW(ctypes.byref(info)) and ctypes.get_last_error() != 1410:     # 1410: bor
        raise ctypes.WinError(ctypes.get_last_error())
    popup = 0x80000000
    hwnd = _user.CreateWindowExW(style, _CLASS, title, popup, *box, None, None, module, None)
    if not hwnd:
        raise ctypes.WinError(ctypes.get_last_error())
    _hearers[hwnd] = hearer
    return hwnd


def drop_window(hwnd):
    _hearers.pop(hwnd, None)
    _user.DestroyWindow(hwnd)


class Window:
    """Hamma oynalar ustidagi ko'rinmas oyna. Ichida faqat `root` dagi rasmlar ko'rinadi.

    U bosishlarni hech qachon ushlamaydi, hammasi ostidagi oynaga o'tib ketadi. Kerak bo'lganda
    `catch(joy)` kursor ostiga kichkina ikkinchi oyna qo'yadi va bosishni faqat o'sha oladi:
    dastur mabodo qotib qolsa ham, ekranning boshqa hamma joyi ishlayveradi.
    on_mouse(hodisa): "press", "release", "menu", "wheel".
    """

    LAYERED, THROUGH, TOP, TOOL, IDLE, BARE = 0x80000, 0x20, 0x8, 0x80, 0x08000000, 0x200000

    def __init__(self, title, box, on_mouse, on_close):
        self.on_mouse, self.on_close, self.cursor, self.visible = on_mouse, on_close, None, False
        style = self.LAYERED | self.TOP | self.TOOL | self.IDLE
        self.hwnd = make_window(title, box, self._heard, style | self.THROUGH | self.BARE)
        self.hand = make_window("", (0, 0, 0, 0), self._heard, style)
        _user.SetLayeredWindowAttributes(self.hwnd, 0, 255, 2)
        _user.SetLayeredWindowAttributes(self.hand, 0, 1, 2)       # 1/255: ko'rinmaydi, lekin bosishni sezadi
        # To'liq ekranli dastur deb hisoblanmasin: aks holda bildirishnomalar va taskbar bloklanib qoladi
        _user.SetPropW(self.hwnd, "NonRudeHWND", 1)
        self.target = _make(_new_target, _device.dcomp, self.hwnd, True)
        self.root = Node()
        _smooth(self.root.com, 1)                      # siljiyotgan rasm piksellar orasida ham silliq
        _border(self.root.com, 1)
        _set_root(self.target, self.root.com)

    def show(self, on):
        """Fokusni o'ziga olmasdan ko'rinadi yoki yashirinadi."""
        self.visible = on
        self.guard()
        _user.ShowWindow(self.hwnd, 8 if on else 0)
        if on:
            for hwnd in (self.hwnd, self.hand):        # bosish ushlagich doim qatlamning shundoq ustida turadi
                _user.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x200)

    def guard(self):
        """Boshqa dastur "bosishni o'tkazadi" belgisini olib tashlagan bo'lsa, tiklaydi."""
        style = _user.GetWindowLongW(self.hwnd, -20)
        if not style & self.THROUGH:
            _user.SetWindowLongW(self.hwnd, -20, style | self.THROUGH)

    def catch(self, spot):
        """spot - (chap, tepa, eni, bo'yi): shu joydagi bosishlarni o'zi oladi, fokusni esa olmaydi. None - yo'q.

        Qatlam ustiga menyu yoki boshqa oyna ochilgan bo'lsa, bosish o'shaniki: aralashmaydi va False qaytaradi.
        """
        if spot:
            left, top, width, height = spot
            _user.SetWindowPos(self.hand, None, *spot, 0x4 | 0x10 | 0x40 | 0x200)
            if _user.WindowFromPoint(wt.POINT(left + width // 2, top + height // 2)) == self.hand:
                return True
        _user.ShowWindow(self.hand, 0)
        return False

    def _heard(self, message, w, l):
        if message == 0x21:                            # WM_MOUSEACTIVATE: fokus o'zgarmasin
            return 3
        if message == 0x20 and self.cursor:            # WM_SETCURSOR
            _user.SetCursor(self.cursor)
            return 1
        if message == 0x10:                            # WM_CLOSE: Windows yoki vazifa menejeri yopmoqchi
            self.on_close()
            return 0
        kind = {0x201: "press", 0x202: "release", 0x205: "menu", 0x20A: "wheel", 0x20E: "wheel"}.get(message)
        if kind is None:
            return None
        if kind == "press":
            _user.SetCapture(self.hand)                # kursor uzoqqa ketsa ham qo'yib yuborishni eshitadi
        elif kind == "release":
            _user.ReleaseCapture()
        self.on_mouse(kind)
        return 0

    def point(self, cursor):
        """Ushlayotgan joyi ustidagi kursor ko'rinishi."""
        self.cursor = cursor
        if cursor:
            _user.SetCursor(cursor)

    def close(self):
        _set_root(self.target, None)
        self.target = self.root = None
        drop_window(self.hand)
        drop_window(self.hwnd)


# ---------------------------------------------------------------------- kursor
class _Icon(ctypes.Structure):
    _fields_ = [("icon", wt.BOOL), ("x", wt.DWORD), ("y", wt.DWORD), ("mask", _P), ("color", _P)]


_gdi = ctypes.WinDLL("gdi32")
for _lib, _name, _args, _res in (
        (_user, "GetSystemMetrics", [ctypes.c_int], ctypes.c_int),
        (_user, "GetQueueStatus", [_U], wt.DWORD),
        (_user, "LoadCursorW", [_P, _P], _P),
        (_user, "CreateIconIndirect", [ctypes.POINTER(_Icon)], _P),
        (_gdi, "CreateBitmap", [ctypes.c_int, ctypes.c_int, _U, _U, _P], _P),
        (_gdi, "DeleteObject", [_P], wt.BOOL)):
    _f = getattr(_lib, _name)
    _f.argtypes, _f.restype = _args, _res
_HOT = {32: (10, 12), 48: (15, 16), 64: (20, 24)}      # kursor rasmi ichidagi ko'rsatadigan nuqta
_hands = []


def hands():
    """Ochiq va yumilgan qo'l ko'rinishidagi kursorlar."""
    if not _hands:
        wide = _user.GetSystemMetrics(13)
        size = min(_HOT, key=lambda n: abs(n - wide))
        for name in ("open", "closed"):
            image = QImage(f":/qt-project.org/windows/cursors/images/{name}handcursor_{size}.png")
            _hands.append(_cursor(image, *_HOT[size]) or _user.LoadCursorW(None, 32649))
    return _hands


def _cursor(image, x, y):
    if image.isNull():
        return None
    image = image.convertToFormat(QImage.Format_ARGB32)
    w, h = image.width(), image.height()
    color = _gdi.CreateBitmap(w, h, 1, 32, bytes(image.constBits()))
    mask = _gdi.CreateBitmap(w, h, 1, 1, bytes((w + 15) // 16 * 2 * h))
    made = _user.CreateIconIndirect(ctypes.byref(_Icon(False, x, y, mask, color)))
    _gdi.DeleteObject(color)
    _gdi.DeleteObject(mask)
    return made


# ---------------------------------------------------------------------- asosiy sikl va soat
class _Ratio(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("up", _U), ("down", _U)]


class _Timing(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("size", _U), ("rate", _Ratio), ("period", ctypes.c_uint64), ("compose", _Ratio),
                ("blank", ctypes.c_uint64), ("rest", ctypes.c_ubyte * 256)]


for _name, _args, _res in (
        ("CreateWaitableTimerExW", [_P, wt.LPCWSTR, wt.DWORD, wt.DWORD], wt.HANDLE),
        ("SetWaitableTimer", [wt.HANDLE, ctypes.POINTER(ctypes.c_int64), wt.LONG, _P, _P, wt.BOOL], wt.BOOL),
        ("CancelWaitableTimer", [wt.HANDLE], wt.BOOL),
        ("CloseHandle", [wt.HANDLE], wt.BOOL),
        ("QueryPerformanceCounter", [ctypes.POINTER(ctypes.c_int64)], wt.BOOL),
        ("QueryPerformanceFrequency", [ctypes.POINTER(ctypes.c_int64)], wt.BOOL)):
    _f = getattr(_kernel, _name)
    _f.argtypes, _f.restype = _args, _res
_user.MsgWaitForMultipleObjectsEx.argtypes = [wt.DWORD, ctypes.POINTER(wt.HANDLE), wt.DWORD, wt.DWORD, wt.DWORD]
_user.MsgWaitForMultipleObjectsEx.restype = wt.DWORD
_dwm.DwmGetCompositionTimingInfo.argtypes = [wt.HWND, ctypes.POINTER(_Timing)]
_dwm.DwmGetCompositionTimingInfo.restype = ctypes.c_long
_ticks = ctypes.c_int64()
_kernel.QueryPerformanceFrequency(ctypes.byref(_ticks))
_FREQUENCY = _ticks.value


def _now():
    _kernel.QueryPerformanceCounter(ctypes.byref(_ticks))
    return _ticks.value / _FREQUENCY


def screen_beat():
    """Ekran (oxirgi yangilangan vaqti, bitta yangilanish davri), sekundda."""
    t = _Timing()
    t.size = ctypes.sizeof(t)
    if _dwm.DwmGetCompositionTimingInfo(None, ctypes.byref(t)) != 0 or not t.period:
        return 0.0, 1 / 60
    period = t.period / _FREQUENCY
    return t.blank / _FREQUENCY, period if 0.002 < period < 0.05 else 1 / 60


_signals = {}                                          # Windows signali -> yonganda chaqiriladigan funksiya


def listen(signal, hear):
    """Signal yonganda hear() chaqiriladi. hear=None: endi kerak emas."""
    if hear:
        _signals[signal] = hear
    else:
        _signals.pop(signal, None)


def run(qt, going):
    """Dasturning asosiy sikli, going() rost bo'lib turguncha ishlaydi.

    Signal yoki xabar kelguncha dastur uxlaydi. Qt ning o'z sikli ham shunday, lekin u har bir
    signal uchun qo'shimcha oqimni uyg'otadi, bu esa bir necha barobar qimmat.
    """
    anything, waiting, failed = 0x1CFF, 0x4, 0xFFFFFFFF
    while going():
        count = len(_signals)
        signals = (wt.HANDLE * count)(*_signals)
        which = _user.MsgWaitForMultipleObjectsEx(count, signals, 0xFFFFFFFF, anything, waiting)
        if which == failed:
            raise ctypes.WinError(ctypes.get_last_error())
        if which < count:
            try:
                _signals[signals[which]]()
            except Exception:
                sys.excepthook(*sys.exc_info())
            if not _user.GetQueueStatus(anything) >> 16:
                continue
        qt.processEvents()


class Clock:
    """Ekran yangilanishiga mos uradigan soat: harakat bir tekis, protsessor esa oralarda uxlaydi.

    beat(dt) har urganda chaqiriladi va keyingisi uchun sekundiga nechta kadr kerakligini qaytaradi.
    """

    LATE = 0.0015                                      # yangilanishdan shuncha keyin uradi

    def __init__(self, beat):
        self.beat, self.running = beat, False
        precise, everything = 2, 0x1F0003              # aniq taymer butun tizimni tezlashtirmaydi
        self._timer = (_kernel.CreateWaitableTimerExW(None, None, precise, everything)
                       or _kernel.CreateWaitableTimerExW(None, None, 0, everything))
        listen(self._timer, self._ring)
        self._due = self._checked = self._blank = 0.0
        self._period = 1 / 60

    def start(self):
        if not self.running:
            self.running = True
            self._due = _now()
            self._plan(60)

    def stop(self):
        self.running = False
        _kernel.CancelWaitableTimer(self._timer)

    def _plan(self, rate):
        now = _now()
        if not 0 <= now - self._checked < 1.0:
            self._checked = now
            self._blank, self._period = screen_beat()
        period = self._period
        due = self._due + max(1, round(1 / (rate * period))) * period
        if due < now:                                  # kechikib qoldi
            due = now
        due = self._blank + self.LATE + round((due - self._blank - self.LATE) / period) * period
        if due <= now:
            due += period
        self._dt, self._due = due - self._due, due
        wait = ctypes.c_int64(-max(1, int((due - now) * 1e7)))
        _kernel.SetWaitableTimer(self._timer, ctypes.byref(wait), 0, None, None, False)

    def _ring(self):
        if not self.running:
            return
        rate = 30
        try:
            rate = self.beat(min(0.05, self._dt)) or rate
        finally:
            if self.running:
                self._plan(rate)

    def close(self):
        self.stop()
        listen(self._timer, None)
        _kernel.CloseHandle(self._timer)
