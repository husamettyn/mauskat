// Passes the cursor position and button state to Pounceling. Records nothing.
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

// Button state is read from the x position of the 1-pixel helper window that the effect moves.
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

// Usable part of every screen, so the cat can sit on top of the taskbar in home mode.
var told = "";
function meets(a, b) { return a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height; }
function edge(r) {
    // A floating panel starts above the reserved area; it drops to the edge when a window touches it.
    var end = r.y + r.height, all = workspace.windowList();
    all.forEach(function (d) {
        var g = d.frameGeometry;
        if (!d.dock || g.y >= r.y + r.height || g.y < r.y + r.height - 40 || g.x > r.x + r.width || g.x + g.width < r.x) return;
        var touched = all.some(function (w) {
            return w.normalWindow && w.moveable && !w.minimized && (w.onAllDesktops || w.desktops.indexOf(workspace.currentDesktop) >= 0) && meets(w.frameGeometry, g);
        });
        if (!touched) end = Math.min(end, (g.y + r.y + r.height) / 2);
    });
    return end;
}
function areas() {
    var out = "a";
    workspace.screens.forEach(function (o) {
        var r = workspace.clientArea(KWin.MaximizeArea, o, workspace.currentDesktop);
        out += "," + [r.x, r.y, r.width, edge(r) - r.y].map(Math.round).join(",");
    });
    if (out !== told) send(told = out);
}
areas();
workspace.screensChanged.connect(areas);
workspace.virtualScreenGeometryChanged.connect(areas);
workspace.windowAdded.connect(function (w) { if (w.dock) { w.frameGeometryChanged.connect(areas); areas(); } });
workspace.windowRemoved.connect(function (w) { if (w.dock) areas(); });
workspace.windowList().forEach(function (w) { if (w.dock) w.frameGeometryChanged.connect(areas); });
var slow = new QTimer();
slow.interval = 2000;
slow.timeout.connect(areas);
slow.start();

registerShortcut("PouncelingHome", "Pounceling: send the cat home or call it back", "Ctrl+Alt+H", function () { send("h"); });
