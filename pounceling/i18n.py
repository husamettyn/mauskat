"""Interface language: Turkish on a Turkish system, English everywhere else. POUNCELING_LANG overrides it."""
import os

from PySide6.QtCore import QLocale

TR = {
    "Send the cat home": "Kediyi eve yolla", "Call the cat back": "Kediyi geri çağır",
    "Pounceling lives here now": "Pounceling artık burada",
    "Open settings, send the cat home or quit from this icon.": "Ayarlar, kediyi eve yollama ve çıkış bu simgede.",
    "Pause": "Duraklat", "Resume": "Devam ettir", "Settings": "Ayarlar", "Quit": "Çıkış",
    "Swat": "Pati at", "Roll": "Yuvarlan", "Flip": "Takla", "Pounce": "Sıçra", "Meow": "Miyavla", "Stretch": "Gerin",
    "Nap": "Uyu", "Get dizzy": "Sersemle",
    "Size": "Boy", "Distance": "Uzaklık", "Falls asleep after": "Uykuya dalma", "Volume": "Ses düzeyi", " s": " sn",
    "Sounds": "Sesler", "Hide the system cursor": "Sistem imlecini gizle", "Start at login": "Oturum açılınca başlat",
    "Light theme": "Açık tema", "Dark theme": "Koyu tema",
    "This desktop does not allow hiding the cursor": "Bu masaüstü imleci gizlemeye izin vermiyor",
    "While hidden, a dot marks where you click.": "Gizliyken tıklanan yeri bir nokta gösterir.",
    "This Wayland desktop does not share the cursor position. Use KDE, GNOME or an X11 session.":
        "Bu Wayland masaüstü imleç konumunu paylaşmıyor. KDE, GNOME ya da bir X11 oturumu kullan.",
    "Log out and back in once so the cat can see your clicks.": "Tıklama tepkileri için oturumu bir kez kapatıp aç.",
    "GNOME extension installed. Log out and back in once so the cat can follow the cursor.":
        "GNOME eklentisi kuruldu. Kedinin imleci izlemesi için oturumu bir kez kapatıp aç.",
    "Desktop compositing is off. Turn it on (or run picom) and restart Pounceling.":
        "Pencere birleştirici kapalı. Masaüstü efektlerini (ya da picom'u) açıp Pounceling'i yeniden başlat.",
}
_turkish = None


def tr(text):
    global _turkish
    if _turkish is None:
        want = os.environ.get("POUNCELING_LANG") or (QLocale.system().uiLanguages() or ["en"])[0]
        _turkish = want.lower().startswith("tr")
    return TR.get(text, text) if _turkish else text
