"""Kompyuter holati: ekran o'chgan yoki qulflanganmi, batareyada ishlayaptimi.

Windows'ning o'zi xabar beradi, dastur hech narsani qayta-qayta so'rab turmaydi. Ekran o'chsa yoki
qulflansa, hamma ish to'xtaydi. Kompyuterning uxlashiga dastur hech qachon to'sqinlik qilmaydi.
"""
import ctypes
import ctypes.wintypes as wt

import desk
import glass

_user, _wts = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("wtsapi32")
_user.RegisterPowerSettingNotification.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD]
_user.RegisterPowerSettingNotification.restype = wt.HANDLE
_user.UnregisterPowerSettingNotification.argtypes = [wt.HANDLE]
_wts.WTSRegisterSessionNotification.argtypes = [wt.HWND, wt.DWORD]
_wts.WTSUnRegisterSessionNotification.argtypes = [wt.HWND]

_DISPLAY = glass.guid("2B84C20E-AD23-4ddf-93DB-05FFBD7EFCA5")
_SAVER = glass.guid("E00958C0-C213-4ACE-AC77-FECCED2EEEA5")
_SOURCE = glass.guid("5D3E9A59-E9D5-4B00-A6BD-FF34FF516548")


class Watch:
    """changed() - holat o'zgardi, leave() - Windows dasturni yopmoqchi, reset() - ekran tizimi qayta ishga tushdi."""

    def __init__(self, changed, leave, reset):
        self.changed, self.leave, self.reset = changed, leave, reset
        self.dark = self.locked = self.away = self.saver = self.battery = False
        self.remote = desk.remote()
        self.hwnd = glass.make_window("", (0, 0, 0, 0), self._hear)           # hech qachon ko'rinmaydi
        self._asked = [_user.RegisterPowerSettingNotification(self.hwnd, ctypes.byref(what), 0)
                       for what in (_DISPLAY, _SAVER, _SOURCE)]
        _wts.WTSRegisterSessionNotification(self.hwnd, 0)

    @property
    def active(self):
        """Ekranga kimdir qarashi mumkin."""
        return not (self.dark or self.locked or self.away)

    @property
    def saving(self):
        """Har kadr qimmat: batareyada ishlayapti, batareya tejalyapti yoki ekran tarmoqdan ko'rilyapti."""
        return self.battery or self.saver or self.remote

    def _hear(self, message, w, l):
        if message == 0x218 and w == 0x8013:              # WM_POWERBROADCAST: ekran yoki batareya holati
            what = glass.Guid.from_address(l)
            value = wt.DWORD.from_address(l + 20).value
            if bytes(what) == bytes(_DISPLAY):
                self._set(dark=value == 0)
            elif bytes(what) == bytes(_SAVER):
                self._set(saver=value != 0)
            elif bytes(what) == bytes(_SOURCE):
                self._set(battery=value != 0)
            return 1
        if message == 0x2B1:                              # WM_WTSSESSION_CHANGE
            if w in (7, 8):                               # qulflandi, ochildi
                self._set(locked=w == 7)
            elif w in (1, 2, 3, 4):                       # foydalanuvchi almashdi yoki masofadan ulandi
                self._set(away=w in (2, 4), remote=desk.remote())
        elif message == 0x10 or message == 0x16 and w:    # WM_CLOSE, WM_ENDSESSION: kompyuter o'chmoqda
            self.leave()
            return 0
        elif message == 0x31E:                            # WM_DWMCOMPOSITIONCHANGED
            self.reset()

    def _set(self, **now):
        old = {name: getattr(self, name) for name in now}
        if old != now:
            vars(self).update(now)
            self.changed()

    def close(self):
        for handle in self._asked:
            _user.UnregisterPowerSettingNotification(handle)
        _wts.WTSUnRegisterSessionNotification(self.hwnd)
        glass.drop_window(self.hwnd)
