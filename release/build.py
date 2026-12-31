"""Snow Penguin'ni yuklab olinadigan fayllarga yig'adi: o'rnatgich va o'rnatmasdan ishlaydigan ZIP.

    python release/build.py

Natija release/out papkasida: SnowPenguin.msi, SnowPenguin-portable.zip va SHA256SUMS.txt.
Kerakli vositalar: Python 3.12, PySide6 6.7.2 va PyInstaller 6 (pip install -r release/requirements.txt).
"""
import concurrent.futures as cf
import hashlib
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import msi
from freeze import EXE, NAME, PRODUCT, WORK, make

OUT = HERE / "out"
SITE = "https://github.com/Shaxriyor16/snow-penguin"
FAMILY = "e51c1410-e4a9-4f46-96ac-4f9689330d0e"                  # hech qachon o'zgarmasin: yangi versiya eskisini shu belgidan taniydi
ABOUT = "Gentle snowfall on your desktop"
NOTE = f"""{NAME} {PRODUCT['version']}

English: unzip the whole folder first, then open {EXE}.exe. Keep the _internal folder next to it.
The app has no window: click the penguin icon next to the clock for the menu. To remove it, choose
Exit in the menu, then delete this folder and %LOCALAPPDATA%\\SnowPenguin (your settings).

O'zbekcha: avval butun papkani arxivdan chiqaring, keyin {EXE}.exe ni oching. _internal papkasi uning
yonida tursin. Dasturning oynasi yo'q: menyu soat yonidagi pingvincha belgisida. O'chirish uchun menyuda
"Chiqish" ni bosing, keyin shu papkani va %LOCALAPPDATA%\\SnowPenguin papkasini (sozlamalar) o'chiring.

Русский: сначала распакуйте всю папку, затем откройте {EXE}.exe. Папка _internal должна лежать рядом.
Окна у программы нет: меню открывается по значку пингвинёнка возле часов. Чтобы удалить программу,
выберите в меню «Выход», затем удалите эту папку и %LOCALAPPDATA%\\SnowPenguin (настройки).

{SITE}
"""


def portable(folder, target):
    """O'rnatmasdan ishlaydigan nusxa: bitta papka, ichida qisqa izoh."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as box:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                box.write(path, f"{NAME}/{path.relative_to(folder).as_posix()}")
        box.writestr(f"{NAME}/README.txt", "\ufeff" + NOTE.replace("\n", "\r\n"))


def main():
    start = time.time()
    from PySide6.QtWidgets import QApplication
    qt = QApplication([])                                       # noqa: F841 - ikonkani chizish uchun
    folder = WORK / "app"
    make(folder)
    OUT.mkdir(exist_ok=True)
    installer, archive = OUT / f"{EXE}.msi", OUT / f"{EXE}-portable.zip"
    with cf.ThreadPoolExecutor(1) as aside:
        zipped = aside.submit(portable, folder, archive)
        msi.write(folder, installer, WORK / "msi", name=NAME, exe=EXE, version=PRODUCT["version"],
                  author=PRODUCT["author"] or NAME, about=ABOUT, icon=WORK / "snowy.ico", site=SITE, family=FAMILY)
        zipped.result()
    sums = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (installer, archive)}
    (OUT / "SHA256SUMS.txt").write_text("".join(f"{s}  {n}\n" for n, s in sums.items()), encoding="ascii", newline="\n")
    for name, value in sums.items():
        print(f"{name}  {(OUT / name).stat().st_size / 2**20:.1f} MB  {value}")
    size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
    print(f"Versiya {PRODUCT['version']}, o'rnatilganda {size / 2**20:.0f} MB. {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
