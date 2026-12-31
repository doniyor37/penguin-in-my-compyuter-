"""Windows oynalari haqida ma'lumot: joyi, tartibi, taskbar, to'liq ekran holati.

Faqat o'lcham va holat o'qiladi. Oyna nomi yoki ichidagi narsa o'qilmaydi.
"""
import ctypes
import ctypes.wintypes as wt
import os
import time
from collections import namedtuple

_user = ctypes.WinDLL("user32", use_last_error=True)
_dwm = ctypes.WinDLL("dwmapi")
_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_ENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

for _name, _args, _res in (
        ("EnumWindows", [_ENUM, wt.LPARAM], wt.BOOL),
        ("IsWindowVisible", [wt.HWND], wt.BOOL),
        ("IsIconic", [wt.HWND], wt.BOOL),
        ("IsZoomed", [wt.HWND], wt.BOOL),
        ("GetWindowThreadProcessId", [wt.HWND, ctypes.POINTER(wt.DWORD)], wt.DWORD),
        ("GetClassNameW", [wt.HWND, wt.LPWSTR, ctypes.c_int], ctypes.c_int),
        ("GetWindowLongW", [wt.HWND, ctypes.c_int], wt.LONG),
        ("GetWindowTextLengthW", [wt.HWND], ctypes.c_int),
        ("GetWindowRect", [wt.HWND, ctypes.POINTER(wt.RECT)], wt.BOOL),
        ("FindWindowW", [wt.LPCWSTR, wt.LPCWSTR], wt.HWND),
        ("GetForegroundWindow", [], wt.HWND),
        ("AllowSetForegroundWindow", [wt.DWORD], wt.BOOL),
        ("GetAsyncKeyState", [ctypes.c_int], ctypes.c_short),
        ("GetCursorPos", [ctypes.POINTER(wt.POINT)], wt.BOOL),
        ("MonitorFromPoint", [wt.POINT, wt.DWORD], wt.HANDLE),
        ("GetMonitorInfoW", [wt.HANDLE, ctypes.c_void_p], wt.BOOL),
        ("GetSystemMetrics", [ctypes.c_int], ctypes.c_int)):
    _f = getattr(_user, _name)
    _f.argtypes, _f.restype = _args, _res
_dwm.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]
_dwm.DwmGetWindowAttribute.restype = ctypes.c_long

_FRAME, _CLOAKED = 9, 14
_TRANSPARENT, _TOOL = 0x20, 0x80
_FRAMED = 0x00C00000 | 0x00040000                     # sarlavha yoki o'lcham ramkasi
_SHELL = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
          "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland",
          "XamlExplorerHostIslandWindow"}
_PID = os.getpid()

# host: tepasida qor yig'iladigan oddiy oyna
Window = namedtuple("Window", "hwnd rect maximized host")


def frame(hwnd):
    """Oynaning ko'rinadigan chegarasi (haqiqiy piksellarda) yoki None."""
    if not _user.IsWindowVisible(hwnd) or _user.IsIconic(hwnd):
        return None
    r = wt.RECT()
    if _dwm.DwmGetWindowAttribute(hwnd, _FRAME, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        if not _user.GetWindowRect(hwnd, ctypes.byref(r)):
            return None
    return r.left, r.top, r.right, r.bottom


def _class(hwnd):
    buf = ctypes.create_unicode_buffer(64)
    _user.GetClassNameW(hwnd, buf, 64)
    return buf.value


def ahead():
    """Hozir foydalanilayotgan oyna."""
    return _user.GetForegroundWindow()


_last = 0.0, []


def windows():
    """Ko'rinib turgan oynalar, eng ustkisidan boshlab. Bir necha ekranga bitta ro'yxat yetadi."""
    global _last
    now, out = time.monotonic(), []
    if now - _last[0] < 0.03:
        return _last[1]

    def visit(hwnd, _):
        if not _user.IsWindowVisible(hwnd) or _user.IsIconic(hwnd):
            return True
        cloaked = ctypes.c_int(0)
        _dwm.DwmGetWindowAttribute(hwnd, _CLOAKED, ctypes.byref(cloaked), 4)
        if cloaked.value:
            return True
        style = _user.GetWindowLongW(hwnd, -20)
        if style & _TRANSPARENT:                      # boshqa shaffof qatlamlar to'smaydi
            return True
        pid = wt.DWORD()
        _user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == _PID:
            return True
        if _class(hwnd) in _SHELL:
            return True
        r = frame(hwnd)
        if r is None or r[2] - r[0] < 40 or r[3] - r[1] < 24:
            return True
        big = r[2] - r[0] >= 180 and r[3] - r[1] >= 90
        host = big and not style & _TOOL and _user.GetWindowTextLengthW(hwnd) > 0
        out.append(Window(hwnd, r, bool(_user.IsZoomed(hwnd)), host))
        return True

    _user.EnumWindows(_ENUM(visit), 0)
    _last = now, out
    return out


def visible_parts(x0, x1, y, above):
    """[x0, x1] kesmaning y balandlikda boshqa oynalar yopmagan bo'laklari."""
    parts = [(x0, x1)]
    for left, top, right, bottom in above:
        if not top <= y <= bottom:
            continue
        rest = []
        for a, b in parts:
            if right <= a or left >= b:
                rest.append((a, b))
                continue
            if a < left:
                rest.append((a, left))
            if right < b:
                rest.append((right, b))
        parts = rest
        if not parts:
            break
    return [(a, b) for a, b in parts if b - a > 10]


def taskbar_top():
    """Pastdagi taskbarning tepa chegarasi (haqiqiy piksel) yoki None."""
    hwnd = _user.FindWindowW("Shell_TrayWnd", None)
    r = wt.RECT()
    if not hwnd or not _user.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    if r.right - r.left < (r.bottom - r.top) * 3:     # yon tomondagi taskbar
        return None
    return r.top


def fullscreen_over(left, top, right, bottom):
    """Shu ekranda video, o'yin yoki taqdimot to'liq ekranda ochiqmi."""
    hwnd = _user.GetForegroundWindow()
    if not hwnd or _class(hwnd) in _SHELL:
        return False
    # Yoyilgan oddiy oyna ham butun ekranni egallaydi, lekin uning ramkasi bo'ladi.
    # Ba'zi brauzerlar esa yoyilgan holicha ramkasini olib, to'liq ekranga o'tadi.
    if _user.IsZoomed(hwnd) and _user.GetWindowLongW(hwnd, -16) & _FRAMED:
        return False
    pid = wt.DWORD()
    _user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    r = frame(hwnd)
    return (pid.value != _PID and r is not None and r[0] <= left and r[1] <= top
            and r[2] >= right and r[3] >= bottom)


def cursor():
    """Sichqoncha joyi, haqiqiy piksellarda."""
    p = wt.POINT(-32000, -32000)                      # qulflangan ekranda joyi ma'lum bo'lmaydi
    _user.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


class _Monitor(ctypes.Structure):
    _fields_ = [("size", wt.DWORD), ("all", wt.RECT), ("work", wt.RECT), ("flags", wt.DWORD)]


def monitor(x, y):
    """Shu nuqta turgan ekranning chegarasi, haqiqiy piksellarda."""
    info = _Monitor(ctypes.sizeof(_Monitor))
    _user.GetMonitorInfoW(_user.MonitorFromPoint(wt.POINT(x, y), 2), ctypes.byref(info))
    r = info.all
    return r.left, r.top, r.right, r.bottom


def remote():
    """Kompyuterga masofadan ulanilganmi: har bir kadr tarmoqdan o'tadi."""
    return bool(_user.GetSystemMetrics(0x1000))


_kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
_kernel.CreateMutexW.restype = wt.HANDLE
_kernel.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
_kernel.CreateEventW.restype = wt.HANDLE
_kernel.SetEvent.argtypes = [wt.HANDLE]
_kernel.OpenEventW.argtypes = _kernel.OpenMutexW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
_kernel.OpenEventW.restype = _kernel.OpenMutexW.restype = wt.HANDLE
_kernel.CloseHandle.argtypes = [wt.HANDLE]
_kernel.GetCurrentProcess.restype = wt.HANDLE
_kernel.SetProcessInformation.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
_kernel.SetPriorityClass.argtypes = [wt.HANDLE, wt.DWORD]
_LOCK, _LEAVE = "Local\\SnowPenguinOverlay", "Local\\SnowPenguinLeave"
_lock = _bell = _exit = None


def only_copy():
    """Dasturning ikkinchi nusxasi ochilsa False qaytaradi."""
    global _lock
    _lock = _kernel.CreateMutexW(None, False, _LOCK)
    return ctypes.get_last_error() != 183


def doorbell():
    """Dastur yana bir bor ochilganda "chalinadigan" signal."""
    global _bell
    _bell = _bell or _kernel.CreateEventW(None, False, False, "Local\\SnowPenguinCall")
    return _bell


def call_first_copy():
    """Ishlab turgan nusxaga xabar: foydalanuvchi dasturni yana ochdi, menyuni ko'rsat."""
    _user.AllowSetForegroundWindow(0xFFFFFFFF)
    _kernel.SetEvent(doorbell())


def exitbell():
    """O'rnatgich dasturni yangilash yoki o'chirishdan oldin "chaladigan" signal."""
    global _exit
    _exit = _exit or _kernel.CreateEventW(None, False, False, _LEAVE)
    return _exit


def send_away(seconds=8):
    """Ishlab turgan nusxaga yopilishni aytadi va yopilguncha kutadi: fayllari bo'shashi kerak."""
    bell = _kernel.OpenEventW(0x2, False, _LEAVE)
    if not bell:
        return
    _kernel.SetEvent(bell)
    _kernel.CloseHandle(bell)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        time.sleep(0.1)
        lock = _kernel.OpenMutexW(0x100000, False, _LOCK)
        if not lock:
            return
        _kernel.CloseHandle(lock)


def gentle(on):
    """on: Windows bu dasturni tejamkor yadroda, past chastotada yurgizadi va boshqa dasturlarga yo'l beradi."""
    me = _kernel.GetCurrentProcess()
    _kernel.SetProcessInformation(me, 4, (wt.DWORD * 3)(1, 1, 1 if on else 0), 12)
    _kernel.SetPriorityClass(me, 0x4000 if on else 0x20)


def clicked():
    """Oxirgi tekshiruvdan beri sichqonchaning chap yoki o'ng tugmasi bosildimi."""
    return any([_user.GetAsyncKeyState(button) & 0x8001 for button in (1, 2)])


def pressed():
    """Sichqoncha tugmasi hozir bosib turilibdimi."""
    return any([_user.GetAsyncKeyState(button) & 0x8000 for button in (1, 2)])


def packaged():
    """Dastur Store paketi sifatida o'rnatilganmi."""
    return _kernel.GetCurrentPackageFullName(ctypes.byref(ctypes.c_uint32(0)), None) != 15700
