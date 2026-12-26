// İmleç konumunu ve düğme durumunu Pounceling'e iletir. Hiçbir şey kaydetmez.
function send(s) { callDBus("io.github.husamettyn.Pounceling", "/Pounceling", "io.github.husamettyn.Pounceling", "Event", s); }

var timer = new QTimer();
timer.singleShot = true;
timer.interval = 7;
var dirty = false;
function pos() {
    dirty = false;
    send("p," + Math.round(workspace.cursorPos.x) + "," + Math.round(workspace.cursorPos.y));
    timer.start();
}
timer.timeout.connect(function () { if (dirty) pos(); });
workspace.cursorPosChanged.connect(function () { if (timer.active) dirty = true; else pos(); });

// Düğme durumu, efektin oynattığı 1 piksellik yardımcı pencerenin x konumundan okunur.
function hook(w) {
    if (w.caption !== "pounceling-helper") return;
    w.skipTaskbar = true;
    w.skipPager = true;
    w.skipSwitcher = true;
    w.onAllDesktops = true;
    w.frameGeometryChanged.connect(function () {
        var b = Math.round(w.frameGeometry.x);
        if (b >= 0 && b < 32) send("b," + b);
    });
}
workspace.windowList().forEach(hook);
workspace.windowAdded.connect(hook);
pos();
