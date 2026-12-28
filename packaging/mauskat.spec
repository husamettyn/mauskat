# PyInstaller recipe. Each system builds its own package: pyinstaller packaging/mauskat.spec
import os
import re
import sys

root = os.path.dirname(SPECPATH)
with open(os.path.join(root, "mauskat", "__init__.py"), encoding="utf-8") as f:
    version = re.search(r'"(.+)"', f.read()).group(1)
icon = os.path.join(root, "packaging", "mauskat-mac.png" if sys.platform == "darwin" else "mauskat.ico")
data = [(os.path.join(root, "mauskat", f), "mauskat") for f in
        ("CatView.qml", "Preview.qml", "overlay.qml", "cat.frag.qsb", "cat.vert.qsb", "pixel.frag.qsb")]
data += [(os.path.join(root, "mauskat", "icons"), "mauskat/icons"), (os.path.join(root, "mauskat", "audio"), "mauskat/audio"),
         (os.path.join(root, "characters"), "mauskat/characters")]
host = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "x11")

details = None
if sys.platform == "win32":      # shown in the file properties; SignPath only signs files that carry the right name and version
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo,
                                                     VarStruct, VSVersionInfo)
    four = tuple(int(n) for n in version.split(".")) + (0,)
    text = dict(CompanyName="Mauskat", FileDescription="Mauskat", FileVersion=version, InternalName="Mauskat",
                LegalCopyright="MIT License", OriginalFilename="Mauskat.exe", ProductName="Mauskat", ProductVersion=version)
    details = VSVersionInfo(ffi=FixedFileInfo(filevers=four, prodvers=four), kids=[
        StringFileInfo([StringTable("040904B0", [StringStruct(k, v) for k, v in text.items()])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])])])

a = Analysis([os.path.join(root, "mauskat_main.py")], pathex=[root], datas=data,
             hiddenimports=[f"mauskat.platforms.{host}", "mauskat.sounds", "PySide6.QtMultimedia", "PySide6.QtSvg"],
             excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtPdf"])
# Keep large unused Qt parts out of the package
UNUSED = ("webengine", "qt6pdf", "qt63d", "qt6charts", "qt6datavis", "qt6graphs", "qt6quick3d", "qt6designer",
          "qtwebengine", "qt6location", "qt6virtualkeyboard", "translations")
keep = lambda t: not any(g in t[0].lower().replace("\\", "/") for g in UNUSED)
a.binaries = [t for t in a.binaries if keep(t)]
a.datas = [t for t in a.datas if keep(t)]
pyz = PYZ(a.pure)
identity = os.environ.get("MAC_SIGN_IDENTITY") or None          # "Developer ID Application: ..."; without it the app is signed ad hoc
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Mauskat", console=False, icon=icon, upx=False, version=details,
          codesign_identity=identity, entitlements_file=os.path.join(root, "packaging", "macos.entitlements") if identity else None)
out = COLLECT(exe, a.binaries, a.datas, name="Mauskat", upx=False)
if sys.platform == "darwin":
    app = BUNDLE(out, name="Mauskat.app", icon=icon, bundle_identifier="io.github.husamettyn.Mauskat", version=version,
                 info_plist={"LSUIElement": True, "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "12.0"})
