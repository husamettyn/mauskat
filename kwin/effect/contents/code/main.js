effects.mouseChanged.connect(function (pos, old, buttons, oldButtons) {
    if (buttons === oldButtons) return;
    var l = effects.stackingOrder;
    for (var i = 0; i < l.length; i++) {
        if (l[i].caption === "pounceling-helper") {
            effects.moveWindow(l[i], {x: buttons & 31, y: 0}, false, 1.0);
            return;
        }
    }
});
