# PyInstaller tarifi. Her sistem kendi paketini üretir: pyinstaller paket/patimlec.spec
import os
import sys

root = os.path.dirname(SPECPATH)
icon = os.path.join(root, "patimlec", "ikon", "zerdali.png")          # Pillow ile .ico/.icns'e çevrilir
data = [(os.path.join(root, "patimlec", f), "patimlec") for f in
        ("CatView.qml", "Preview.qml", "overlay.qml", "cat.frag.qsb", "cat.vert.qsb", "tik.svg")]
data += [(os.path.join(root, "patimlec", "ikon"), "patimlec/ikon"), (os.path.join(root, "karakterler"), "patimlec/karakterler")]
host = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "x11")

a = Analysis([os.path.join(root, "patimlec_main.py")], pathex=[root], datas=data,
             hiddenimports=[f"patimlec.platforms.{host}", "patimlec.sounds", "PySide6.QtMultimedia"],
             excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtPdf"])
# Kullanılmayan büyük Qt parçaları pakete girmesin
GEREKSIZ = ("webengine", "qt6pdf", "qt63d", "qt6charts", "qt6datavis", "qt6graphs", "qt6quick3d", "qt6designer",
            "qtwebengine", "qt6location", "qt6virtualkeyboard", "translations")
keep = lambda t: not any(g in t[0].lower().replace("\\", "/") for g in GEREKSIZ)
a.binaries = [t for t in a.binaries if keep(t)]
a.datas = [t for t in a.datas if keep(t)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Patimlec", console=False, icon=icon, upx=False)
out = COLLECT(exe, a.binaries, a.datas, name="Patimlec", upx=False)
if sys.platform == "darwin":
    app = BUNDLE(out, name="Patimlec.app", icon=icon, bundle_identifier="tr.patimlec.Patimlec", version="1.0.0",
                 info_plist={"LSUIElement": True, "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "12.0"})
