"""Menyu va xabarlar matni: o'zbek, rus va ingliz tillarida."""
import ctypes

from PySide6.QtCore import QLocale

LANGUAGES = {"uz": "O'zbekcha", "ru": "Русский", "en": "English"}

_TEXT = {
    # kalit: (o'zbekcha, ruscha, inglizcha)
    "amount": ("Qor miqdori", "Количество снега", "Amount of snow"),
    "tiny": ("Juda kam", "Совсем чуть-чуть", "Very light"),
    "light": ("Kam", "Немного", "Light"),
    "medium": ("O'rtacha", "Средне", "Medium"),
    "heavy": ("Ko'p", "Много", "Heavy"),
    "place": ("Archa joyi", "Место ёлки", "Tree position"),
    "right": ("O'ngda", "Справа", "Right"),
    "left": ("Chapda", "Слева", "Left"),
    "tree": ("Archa", "Ёлка", "Tree"),
    "penguin": ("Pingvincha qor bola yasasin", "Пингвинёнок лепит снеговика", "Penguin builds a snowman"),
    "windows": ("Oynalarda qor yig'ilsin", "Снег ложится на окна", "Snow settles on windows"),
    "touch": ("Sichqoncha bilan o'ynash", "Играть мышкой", "Play with the mouse"),
    "collect_snow": ("Qorni dumaloq qilib yig'ish", "Собирать снег в снежок", "Roll fallen snow into a snowball"),
    "again": ("Qor bolani qaytadan yasash", "Слепить снеговика заново", "Build the snowman again"),
    "clear": ("Yig'ilgan qorni tozalash", "Убрать накопившийся снег", "Clear the settled snow"),
    "language": ("Til", "Язык", "Language"),
    "auto": ("Avtomatik", "Автоматически", "Automatic"),
    "startup": ("Windows bilan birga ochilsin...", "Запускать вместе с Windows...", "Start with Windows..."),
    "about": ("Dastur haqida", "О программе", "About"),
    "pause": ("Pauza", "Пауза", "Pause"),
    "quit": ("Chiqish", "Выход", "Exit"),
    "hello": ("Qor yog'a boshladi! Pingvinchani sichqoncha bilan ko'tarib ko'ring. "
              "Sozlash yoki yopish uchun shu ikonkani bosing.",
              "Пошёл снег! Попробуйте поднять пингвинёнка мышкой. "
              "Чтобы настроить или закрыть программу, нажмите на этот значок.",
              "It's snowing! Try picking up the penguin with your mouse. "
              "Click this icon to change the settings or to exit."),
    "version": ("Versiya", "Версия", "Version"),
    "what": ("Ish stoliga yengil qor yog'diradi. Internetga ulanmaydi va hech qanday ma'lumot yig'maydi.",
             "Лёгкий снегопад на рабочем столе. Программа не выходит в интернет и не собирает данные.",
             "Gentle snowfall on your desktop. The app never goes online and collects no data."),
    "licences": ("Litsenziyalar", "Лицензии", "Licences"),
    "close": ("Yopish", "Закрыть", "Close"),
    "graphics": ("Qorni ko'rsatib bo'lmadi: Windows ekran tizimi javob bermadi. "
                 "Kompyuterni qayta ishga tushirib ko'ring.",
                 "Не удалось показать снег: система отображения Windows не ответила. "
                 "Попробуйте перезагрузить компьютер.",
                 "The snow can't be shown: the Windows display system did not respond. "
                 "Try restarting your computer."),
    "failed": ("Dastur ishga tushmadi. Uni qaytadan o'rnatib ko'ring.",
               "Программа не запустилась. Попробуйте переустановить её.",
               "The app could not start. Please try reinstalling it."),
}
_now = 2


def windows_language():
    """Windows tili. Inglizcha Windows'da hudud O'zbekiston bo'lsa, o'zbekcha tanlanadi."""
    for tag in QLocale.system().uiLanguages():
        code = tag[:2].lower()
        if code in LANGUAGES:
            region = ctypes.create_unicode_buffer(16)
            ctypes.windll.kernel32.GetUserDefaultGeoName(region, 16)
            return "uz" if code == "en" and region.value == "UZ" else code
    return "en"


def use(code):
    global _now
    _now = list(LANGUAGES).index(code if code in LANGUAGES else windows_language())


def tr(key):
    return _TEXT[key][_now]
