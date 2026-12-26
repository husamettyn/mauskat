// Follows the cursor while Pounceling runs; does nothing while it is closed.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const NAME = 'io.github.husamettyn.Pounceling';

export default class PouncelingExtension extends Extension {
    enable() {
        this._watch = Gio.bus_watch_name(Gio.BusType.SESSION, NAME, Gio.BusNameWatcherFlags.NONE,
            () => this._start(), () => this._stop());
    }

    disable() {
        this._stop();
        Gio.bus_unwatch_name(this._watch);
        this._watch = 0;
    }

    _send(text) {
        Gio.DBus.session.call(NAME, '/Pounceling', NAME, 'Event', new GLib.Variant('(s)', [text]),
            null, Gio.DBusCallFlags.NO_AUTO_START, -1, null, null);
    }

    _start() {
        this._stop();
        let pos = '', buttons = -1, stage = '';
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 8, () => {
            const size = `s,${global.stage.width},${global.stage.height}`;
            if (size !== stage)
                this._send(stage = size);
            const [x, y, mods] = global.get_pointer();
            const p = `p,${Math.round(x)},${Math.round(y)}`;
            if (p !== pos)
                this._send(pos = p);
            // Clutter: 1<<8 left, 1<<9 middle, 1<<10 right
            const b = (mods & 256 ? 1 : 0) | (mods & 1024 ? 2 : 0) | (mods & 512 ? 4 : 0);
            if (b !== buttons)
                this._send(`b,${buttons = b}`);
            return GLib.SOURCE_CONTINUE;
        });
    }

    _stop() {
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = 0;
    }
}
