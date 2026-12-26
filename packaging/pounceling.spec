# PyInstaller tarifi. Her sistem kendi paketini üretir: pyinstaller packaging/pounceling.spec
import os
import sys

root = os.path.dirname(SPECPATH)
icon = os.path.join(root, "pounceling", "icons", "apricot.png")          # Pillow ile .ico/.icns'e çevrilir
data = [(os.path.join(root, "pounceling", f), "pounceling") for f in
        ("CatView.qml", "Preview.qml", "overlay.qml", "cat.frag.qsb", "cat.vert.qsb", "check.svg")]
data += [(os.path.join(root, "pounceling", "icons"), "pounceling/icons"), (os.path.join(root, "characters"), "pounceling/characters")]
host = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "x11")

a = Analysis([os.path.join(root, "pounceling_main.py")], pathex=[root], datas=data,
             hiddenimports=[f"pounceling.platforms.{host}", "pounceling.sounds", "PySide6.QtMultimedia"],
             excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtPdf"])
# Kullanılmayan büyük Qt parçaları pakete girmesin
UNUSED = ("webengine", "qt6pdf", "qt63d", "qt6charts", "qt6datavis", "qt6graphs", "qt6quick3d", "qt6designer",
            "qtwebengine", "qt6location", "qt6virtualkeyboard", "translations")
keep = lambda t: not any(g in t[0].lower().replace("\\", "/") for g in UNUSED)
a.binaries = [t for t in a.binaries if keep(t)]
a.datas = [t for t in a.datas if keep(t)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Pounceling", console=False, icon=icon, upx=False)
out = COLLECT(exe, a.binaries, a.datas, name="Pounceling", upx=False)
if sys.platform == "darwin":
    app = BUNDLE(out, name="Pounceling.app", icon=icon, bundle_identifier="io.github.husamettyn.Pounceling", version="1.0.0",
                 info_plist={"LSUIElement": True, "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "12.0"})
