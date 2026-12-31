"""Snow Penguin'ni Python'siz ishlaydigan papkaga aylantiradi. release/build.py va Store paketi shundan foydalanadi.

Nom, versiya va muallif snowy/product.json faylidan olinadi. Kerakli vosita: PyInstaller.
"""
import concurrent.futures as cf
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SRC = Path(__file__).resolve().parent.parent / "snowy"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
WORK = Path(tempfile.gettempdir()) / "snowy-build"               # yo'l qisqa bo'lsin: ba'zi vositalar 260 belgidan oshirmaydi
PRODUCT = json.loads((SRC / "product.json").read_text(encoding="utf-8"))
NAME, VERSION = PRODUCT["name"], PRODUCT["version"] + ".0"      # Windows fayllarida versiya to'rt raqamli
EXE = "SnowPenguin"
SCALES = (1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 3, 3.5)             # Windows taklif qiladigan masshtablar: archa rasmlari tayyor turadi

SPEC = r'''
# Faqat kerakli Qt qismlari qoladi: to'liq to'plam bir necha barobar katta. Tarmoq qismi umuman yo'q.
DLLS = {"Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll"}
MODULES = {"QtCore.pyd", "QtGui.pyd", "QtWidgets.pyd"}
PLUGINS = {"plugins/platforms/qwindows.dll", "plugins/styles/qmodernwindowsstyle.dll"}
UNUSED = ("libcrypto", "libssl", "ucrtbase", "api-ms-win", "unicodedata")       # Windows'da bor yoki kerak emas

def needed(entry):
    name = entry[0].replace("\\", "/")
    if not name.startswith("PySide6/"):
        return not name.startswith(UNUSED)
    name = name[8:]
    if name.startswith(("translations/", "qml/")) or name == "opengl32sw.dll":
        return False
    if name.startswith("plugins/"):
        return name in PLUGINS
    if name.endswith(".pyd"):
        return name in MODULES
    return name in DLLS if name.startswith("Qt6") else True

a = Analysis([r"@SRC@\snowy.pyw"], pathex=[r"@SRC@"],
             excludes=["numpy", "PIL", "tkinter", "unittest", "pydoc", "ssl", "_ssl", "_hashlib",
                       "bz2", "lzma", "_bz2", "_lzma", "_decimal", "multiprocessing", "asyncio", "socket", "select"])
a.binaries = [b for b in a.binaries if needed(b)]
a.datas = [d for d in a.datas if needed(d)]
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="@EXE@", console=False, upx=False,
          icon=r"@WORK@\snowy.ico", version=r"@WORK@\version.txt", manifest=r"@WORK@\exe.manifest")
COLLECT(exe, a.binaries, a.datas, upx=False, name="@EXE@")
'''

EXE_MANIFEST = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges>
    <requestedExecutionLevel level="asInvoker" uiAccess="false"/>
  </requestedPrivileges></security></trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application>
    <supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/>
  </application></compatibility>
  <application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings>
    <dpiAware xmlns="http://schemas.microsoft.com/SMI/2005/WindowsSettings">true/pm</dpiAware>
    <dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">PerMonitorV2, PerMonitor</dpiAwareness>
    <longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware>
  </windowsSettings></application>
  <dependency><dependentAssembly>
    <assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0"
                      processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*"/>
  </dependentAssembly></dependency>
</assembly>
'''

EXE_VERSION = '''VSVersionInfo(
  ffi=FixedFileInfo(filevers=@NUM@, prodvers=@NUM@, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable("040904B0", [
      StringStruct("CompanyName", @AUTHOR@), StringStruct("FileDescription", @NAME@),
      StringStruct("FileVersion", "@VERSION@"), StringStruct("InternalName", "@EXE@"),
      StringStruct("LegalCopyright", @COPYRIGHT@), StringStruct("OriginalFilename", "@EXE@.exe"),
      StringStruct("ProductName", @NAME@), StringStruct("ProductVersion", "@VERSION@")])]),
    VarFileInfo([VarStruct("Translation", [1033, 1200])])])
'''

def fill(text, **values):
    for key, value in values.items():
        text = text.replace(f"@{key}@", str(value))
    return text


def run(*command, cwd=None):
    done = subprocess.run([str(c) for c in command], cwd=cwd, capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise SystemExit(f"XATO: {Path(str(command[0])).name}\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")
    return done.stdout


def digest(files):
    """Fayllar mazmunidan bitta belgi."""
    whole = hashlib.md5()
    for path in files:
        whole.update(path.name.encode() + path.read_bytes())
    return whole.hexdigest()


def load_app():
    """snowy.pyw ni oddiy modul kabi ochadi."""
    loader = SourceFileLoader("snowy_app", str(SRC / "snowy.pyw"))
    module = module_from_spec(spec_from_loader("snowy_app", loader))
    loader.exec_module(module)
    return module


def ico(path, face):
    """Dastur faylining ikonkasi: har o'lcham alohida chizilgan."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    sizes, parts = (16, 20, 24, 32, 40, 48, 64, 128, 256), []
    for n in sizes:
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.WriteOnly)
        face(n).save(buf, "PNG")
        parts.append(bytes(data))
    out, at = struct.pack("<HHH", 0, 1, len(sizes)), 6 + 16 * len(sizes)
    for n, part in zip(sizes, parts):
        out += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(part), at)
        at += len(part)
    path.write_bytes(out + b"".join(parts))


def draw_tree(scale, level, path):
    """Alohida jarayonda: archaning bitta holati."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(SRC))
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])     # noqa: F841
    import art_tree
    art_tree.render_tree(scale, level).save(str(path))


def freeze():
    """Dasturni Python'siz ishlaydigan papkaga aylantiradi."""
    author = PRODUCT["author"] or NAME
    values = dict(SRC=SRC, WORK=WORK, EXE=EXE, VERSION=VERSION, NAME=repr(NAME), AUTHOR=repr(author),
                  COPYRIGHT=repr(f"© 2026 {author}"), NUM=tuple(int(n) for n in VERSION.split(".")))
    (WORK / "snowy.spec").write_text(fill(SPEC, **values), encoding="utf-8")
    (WORK / "version.txt").write_text(fill(EXE_VERSION, **values), encoding="utf-8")
    (WORK / "exe.manifest").write_text(EXE_MANIFEST, encoding="utf-8")
    seal = WORK / "dist.txt"                                    # hech narsa o'zgarmagan bo'lsa, tayyori olinadi
    now = digest([Path(__file__), WORK / "snowy.spec", WORK / "version.txt", WORK / "snowy.ico", *SRC.glob("*.py*")])
    if seal.exists() and seal.read_text() == now and (WORK / "dist" / EXE / f"{EXE}.exe").exists():
        return
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN", "--distpath", WORK / "dist",
        "--workpath", WORK / "pyinstaller", WORK / "snowy.spec", cwd=WORK)
    seal.write_text(now)


def make(folder, meanwhile=lambda: None):
    """Tayyor dastur papkasi. meanwhile: og'ir ishlar yurayotganda shu jarayonda bajariladigan qo'shimcha ish.

    Chaqirishdan oldin QApplication ochilgan bo'lishi kerak: ikonka dasturning o'z chizmasidan olinadi.
    """
    WORK.mkdir(exist_ok=True)
    app = load_app()
    import art_tree
    ico(WORK / "snowy.ico", app.face)
    key = hashlib.md5((SRC / "art_tree.py").read_bytes()).hexdigest()[:8]
    trees = WORK / f"trees_{key}"
    trees.mkdir(exist_ok=True)
    jobs = [(s, v, trees / f"{round(s * 100)}_{round(v * 100)}.png") for s in SCALES for v in art_tree.SNOW]
    with cf.ThreadPoolExecutor(1) as one, cf.ProcessPoolExecutor(5) as many:
        frozen = one.submit(freeze)
        drawn = [many.submit(draw_tree, *job) for job in jobs if not job[2].exists()]
        meanwhile()
        for job in drawn:
            job.result()
        frozen.result()
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(WORK / "dist" / EXE, folder)
    inside = folder / "_internal"
    shutil.copytree(trees, inside / "trees")
    shutil.copytree(SRC / "licences", inside / "licences")
    (inside / "product.json").write_text(json.dumps({k: PRODUCT[k] for k in ("name", "version", "author")},
                                                    ensure_ascii=False), encoding="utf-8")
