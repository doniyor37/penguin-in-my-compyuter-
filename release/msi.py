"""Tayyor papkani Windows o'rnatgichiga (.msi) aylantiradi.

Qo'shimcha vosita kerak emas: Python 3.12 dagi msilib va Windows'dagi makecab yetadi. O'rnatgich
dasturni faqat shu foydalanuvchi uchun qo'yadi (%LOCALAPPDATA%\\Programs), shuning uchun administrator
huquqini so'ramaydi. O'chirish: Windows sozlamalaridagi ilovalar ro'yxatidan.
"""
import ctypes
import subprocess
import uuid
import warnings
from pathlib import Path

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)       # msilib Python 3.13 da yo'q, 3.12 da ishlaydi
    import msilib
    from msilib import schema

from freeze import digest

EXE_IN_FOLDER, IGNORE_RESULT, DO_NOT_WAIT = 34, 64, 192       # Windows Installer dagi harakat turlari
KEY_IS_REGISTRY, IS_64BIT = 4, 256
HKCU, HKLM = 1, 2

SEQUENCE = (("AppSearch", None, 50), ("LaunchConditions", None, 100), ("FindRelatedProducts", None, 25),
            ("ValidateProductID", None, 700), ("CostInitialize", None, 800), ("FileCost", None, 900),
            ("CostFinalize", None, 1000))
INSTALL = (("InstallValidate", 1400), ("RemoveExistingProducts", 1450), ("InstallInitialize", 1500),
           ("ProcessComponents", 1600), ("UnpublishFeatures", 1800), ("RemoveRegistryValues", 2600),
           ("RemoveShortcuts", 3200), ("RemoveFiles", 3500), ("RemoveFolders", 3600), ("CreateFolders", 3700),
           ("InstallFiles", 4000), ("CreateShortcuts", 4500), ("WriteRegistryValues", 5000),
           ("RegisterUser", 6000), ("RegisterProduct", 6100), ("PublishFeatures", 6300),
           ("PublishProduct", 6400), ("InstallFinalize", 6600))
OFFER = (("CostInitialize", 800), ("CostFinalize", 1000), ("InstallValidate", 1400), ("InstallInitialize", 1500),
         ("CreateShortcuts", 4500), ("PublishFeatures", 6300), ("PublishProduct", 6400), ("InstallFinalize", 6600))
UNPACK = (("CostInitialize", 800), ("FileCost", 900), ("CostFinalize", 1000), ("InstallValidate", 1400),
          ("InstallInitialize", 1500), ("InstallAdminPackage", 3900), ("InstallFiles", 4000), ("InstallFinalize", 6600))
WINDOWS = ("Dialog", "Control", "ControlCondition", "ControlEvent", "EventMapping", "TextStyle", "UIText", "BBControl",
           "Billboard", "CheckBox", "ComboBox", "ListBox", "ListView", "RadioButton")


def file_version(path):
    """exe va dll ichidagi versiya va til yoki (None, None)."""
    api, size = ctypes.windll.version, 0
    size = api.GetFileVersionInfoSizeW(str(path), None)
    if not size:
        return None, None
    data, found, length = ctypes.create_string_buffer(size), ctypes.c_void_p(), ctypes.c_uint()
    api.GetFileVersionInfoW(str(path), 0, size, data)
    if not api.VerQueryValueW(data, "\\", ctypes.byref(found), ctypes.byref(length)) or not length.value:
        return None, None
    fixed = (ctypes.c_uint32 * 13).from_address(found.value)
    language = "0"
    if api.VerQueryValueW(data, "\\VarFileInfo\\Translation", ctypes.byref(found), ctypes.byref(length)) and length.value:
        language = str(ctypes.c_uint16.from_address(found.value).value)
    return ".".join(str(n) for n in (fixed[2] >> 16, fixed[2] & 0xFFFF, fixed[3] >> 16, fixed[3] & 0xFFFF)), language


def cabinet(files, work):
    """Hamma fayl bitta siqilgan arxivda, File jadvalidagi tartibda."""
    work.mkdir(parents=True, exist_ok=True)
    plan = work / "files.ddf"
    plan.write_text("\n".join([
        ".OPTION EXPLICIT", ".Set CabinetNameTemplate=product.cab", f'.Set DiskDirectoryTemplate="{work}"',
        ".Set Cabinet=on", ".Set Compress=on", ".Set CompressionType=LZX", ".Set CompressionMemory=21",
        ".Set MaxDiskSize=0", ".Set UniqueFiles=on", ".Set MaxErrors=1",
        f'.Set RptFileName="{work / "cab.rpt"}"', f'.Set InfFileName="{work / "cab.inf"}"',
        *(f'"{path}" {key}' for key, path in files)]) + "\n", encoding="mbcs")
    ready, seal = work / "product.cab", work / "product.txt"
    now = digest([plan, *(path for _, path in files)])
    if ready.exists() and seal.exists() and seal.read_text() == now:
        return ready
    done = subprocess.run(["makecab", "/F", str(plan)], cwd=work, capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise SystemExit(f"XATO: makecab\n{done.stdout[-2000:]}")
    seal.write_text(now)
    return ready


def write(folder, target, work, *, name, exe, version, author, about, icon, site, family):
    """folder ichidagi hamma narsadan target (.msi) yasaydi. family: hamma versiyalarda o'zgarmaydigan belgi."""
    folder, work, family = Path(folder), Path(work), uuid.UUID(family)
    where = {folder: "INSTALLDIR"}
    inside = sorted(p for p in folder.rglob("*") if p.is_dir())
    where.update({path: f"dir{i:02}" for i, path in enumerate(inside, 1)})
    files = [(f"f{i:04}", path) for i, path in enumerate(sorted(
        (p for p in folder.rglob("*") if p.is_file()), key=lambda p: (p.parent != folder, p)), 1)]
    program = next(key for key, path in files if path == folder / f"{exe}.exe")

    db = msilib.init_database(str(target), schema, name, msilib.gen_uuid(), version, author)

    def add(table, *rows):
        msilib.add_data(db, table, list(rows))

    def braces(what):
        return "{" + str(uuid.uuid5(family, what)).upper() + "}"

    short = name.replace(" ", "")[:8].upper()
    add("Directory", ("TARGETDIR", None, "SourceDir"), ("LocalAppDataFolder", "TARGETDIR", "."),
        ("Programs", "LocalAppDataFolder", "Programs"), ("INSTALLDIR", "Programs", f"{short}|{name}"),
        ("ProgramMenuFolder", "TARGETDIR", "."),
        *((where[path], where[path.parent], f"D{i:07}|{path.name}") for i, path in enumerate(inside, 1)))

    # Har papkaga bitta qism. Foydalanuvchi papkasiga qo'yilgani uchun belgisi reestrda turadi.
    full = {path.parent for _, path in files}
    parts = [(key, path) for path, key in where.items() if path in full]
    add("Component", *((f"part_{key}", braces(str(path.relative_to(folder))), key, KEY_IS_REGISTRY | IS_64BIT, None,
                        f"mark_{key}") for key, path in parts))
    add("Registry", *((f"mark_{key}", HKCU, f"Software\\{name}\\Installed", key, "#1", f"part_{key}") for key, _ in parts))
    add("RemoveFile", ("away_Programs", "part_INSTALLDIR", None, "Programs", 2),
        *((f"away_{key}", f"part_{key if path in full else 'INSTALLDIR'}", None, key, 2) for path, key in where.items()))
    add("Feature", ("Main", None, name, None, 1, 1, "INSTALLDIR", 8 | 16))
    add("FeatureComponents", *(("Main", f"part_{key}") for key, _ in parts))
    rows = []
    for i, (key, path) in enumerate(files, 1):
        number, language = file_version(path)
        rows.append((key, f"part_{where[path.parent]}", f"{key.upper()}{path.suffix[:4].upper()}|{path.name}",
                     path.stat().st_size, number, language, 512, i))
    add("File", *rows)
    add("Media", (1, len(files), None, "#product.cab", None, None))
    msilib.add_stream(db, "product.cab", str(cabinet(files, work)))

    add("Icon", ("app.ico", msilib.Binary(str(icon))))
    add("Shortcut", ("start", "ProgramMenuFolder", f"{short}|{name}", "part_INSTALLDIR", f"[#{program}]", None, about,
                     None, None, None, None, "INSTALLDIR"))

    # Eski versiya avval butunlay olinadi. Undan yangisi o'rnatilgan bo'lsa, o'rnatgich to'xtaydi.
    code = "{" + str(family).upper() + "}"
    add("Upgrade", (code, None, version, None, 512, None, "OLDFOUND"), (code, version, None, None, 2, None, "NEWERFOUND"))
    add("AppSearch", ("OSBUILD", "WindowsBuild"))
    add("RegLocator", ("WindowsBuild", HKLM, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber", 2 | 16))
    add("LaunchCondition", ("Installed OR NOT NEWERFOUND", f"A newer version of {name} is already installed."),
        ("Installed OR OSBUILD >= 17763", f"{name} needs Windows 11, or Windows 10 version 1809 or newer."))

    # Yangilash va o'chirishdan oldin ishlab turgan nusxa yopiladi, o'rnatilgach dastur ochiladi.
    run = f'"[INSTALLDIR]{exe}.exe"'
    add("CustomAction", ("CloseApp", EXE_IN_FOLDER | IGNORE_RESULT, "INSTALLDIR", f"{run} --quit"),
        ("ForgetApp", EXE_IN_FOLDER | IGNORE_RESULT, "INSTALLDIR", f"{run} --forget"),
        ("OpenApp", EXE_IN_FOLDER | DO_NOT_WAIT, "INSTALLDIR", f'"[WindowsFolder]explorer.exe" {run}'))
    add("InstallUISequence", *SEQUENCE, ("ExecuteAction", None, 1300))
    add("InstallExecuteSequence", *SEQUENCE, *((action, None, at) for action, at in INSTALL),
        ("CloseApp", "OLDFOUND", 1340), ("ForgetApp", 'REMOVE="ALL" AND NOT UPGRADINGPRODUCTCODE', 1350),
        ("OpenApp", "NOT REMOVE AND UILevel > 2", 6700))
    add("AdminUISequence", *((action, None, at) for action, at in UNPACK[:3]), ("ExecuteAction", None, 1300))
    add("AdminExecuteSequence", *((action, None, at) for action, at in UNPACK))
    add("AdvtExecuteSequence", *((action, None, at) for action, at in OFFER))

    add("Property", ("UpgradeCode", code), ("SecureCustomProperties", "NEWERFOUND;OLDFOUND;OSBUILD"),
        ("REBOOT", "ReallySuppress"), ("ARPPRODUCTICON", "app.ico"), ("ARPNOMODIFY", "1"), ("ARPCOMMENTS", about),
        ("ARPURLINFOABOUT", site), ("ARPHELPLINK", f"{site}/issues"), ("ARPURLUPDATEINFO", f"{site}/releases/latest"))
    for table in WINDOWS:                                     # o'rnatgichning o'z oynalari yo'q, Windows'niki yetadi
        change = db.OpenView(f"DROP TABLE `{table}`")
        change.Execute(None)
        change.Close()
    info = db.GetSummaryInformation(8)
    for number, value in ((msilib.PID_TITLE, "Installation Database"), (msilib.PID_COMMENTS, about),
                          (msilib.PID_KEYWORDS, "Installer"), (msilib.PID_APPNAME, name),
                          (msilib.PID_PAGECOUNT, 500), (msilib.PID_WORDCOUNT, 2 | 8), (msilib.PID_SECURITY, 2)):
        info.SetProperty(number, value)                       # 8: administrator huquqi kerak emas
    info.Persist()
    db.Commit()
    db.Close()
