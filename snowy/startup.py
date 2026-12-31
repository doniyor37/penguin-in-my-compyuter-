"""Windows yonganda dasturning o'zi ochilishi. Faqat Store'dan tashqari nusxa uchun.

Store'dagi nusxani Windows sozlamalari boshqaradi. Bu yerda esa shu foydalanuvchining "Run" ro'yxatida
bitta qator turadi: administrator huquqi kerak emas, boshqa foydalanuvchilarga ta'sir qilmaydi.
"""
import sys
import winreg

import desk

_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_MARKS = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"   # Vazifalar menejeri belgilari
_NAME = "SnowPenguin"


def _read(path):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            return winreg.QueryValueEx(key, _NAME)[0]
    except OSError:
        return None


def _write(value):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _RUN, access=winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, _NAME, 0, winreg.REG_SZ, value)


def _remove(path):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, access=winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, _NAME)
    except OSError:
        pass


def _command():
    return f'"{sys.executable}"'


def available():
    """Tayyor exe bo'lib, Store'dan tashqarida ishlayotgan nusxagina o'zini ro'yxatga qo'sha oladi."""
    return bool(getattr(sys, "frozen", False)) and not desk.packaged()


def enabled():
    """Qator bor va uni Vazifalar menejerida o'chirib qo'yishmagan (o'chirilganda belgi toq son bo'ladi)."""
    mark = _read(_MARKS)
    return _read(_RUN) is not None and not (isinstance(mark, bytes) and mark and mark[0] & 1)


def enable(on):
    _remove(_MARKS)
    if on:
        _write(_command())
    else:
        _remove(_RUN)


def refresh():
    """Dastur papkasi boshqa joyga ko'chirilgan bo'lsa, qator yangi joyni ko'rsatadi."""
    if available() and _read(_RUN) not in (None, _command()):
        _write(_command())
