"""Dasturning o'zi haqida: nomi, versiyasi, papkasi va xatolar daftari."""
import json
import os
import shutil
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRODUCT = json.loads((HERE / "product.json").read_text(encoding="utf-8"))
NAME, VERSION = PRODUCT["name"], PRODUCT["version"]


def data_dir():
    """Sozlamalar joyi. Store'dan o'rnatilgan dastur o'z papkasiga yoza olmaydi."""
    folder = Path(os.environ.get("LOCALAPPDATA", HERE)) / "SnowPenguin"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def forget():
    """Dastur o'chirilganda o'zi saqlagan narsalarni ham olib ketadi. Papkada boshqa fayl bo'lsa, unga tegmaydi."""
    folder = data_dir()
    for pattern in ("settings.json", "settings.new", "snowy.log", "tree_*.png"):
        for file in folder.glob(pattern):
            try:
                file.unlink()
            except OSError:
                pass
    for made_by_qt in folder.glob("cache/qtpipelinecache-*"):
        shutil.rmtree(made_by_qt, ignore_errors=True)
    for empty in (folder / "cache", folder):
        try:
            empty.rmdir()
        except OSError:
            pass


def log_errors(kind, value, trace):
    """Oynasiz dastur: xatolar faylga yoziladi (bir ishga tushishda 20 tagacha)."""
    log_errors.count = getattr(log_errors, "count", 0) + 1
    if log_errors.count > 20:
        return
    file = data_dir() / "snowy.log"
    fresh = not file.exists() or file.stat().st_size > 200_000
    with open(file, "w" if fresh else "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "".join(traceback.format_exception(kind, value, trace)))
