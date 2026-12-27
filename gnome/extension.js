// Follows the cursor while Mauskat runs; does nothing while it is closed.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const NAME = 'io.github.husamettyn.Mauskat';

export default class MauskatExtension extends Extension {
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
        Gio.DBus.session.call(NAME, '/Mauskat', NAME, 'Event', new GLib.Variant('(s)', [text]),
            null, Gio.DBusCallFlags.NO_AUTO_START, -1, null, null);
    }

    _start() {
        this._stop();
        let pos = '', buttons = -1, stage = '', areas = '', n = 0;
        this._key = global.display.grab_accelerator('<Control><Alt>h', Meta.KeyBindingFlags.NONE);
        if (this._key !== Meta.KeyBindingAction.NONE) {
            Main.wm.allowKeybinding(Meta.external_binding_name_for_action(this._key), Shell.ActionMode.ALL);
            this._pressed = global.display.connect('accelerator-activated', (_d, action) => {
                if (action === this._key)
                    this._send('h');
            });
        }
        // Scrolling, any direction: only that it happened, at most ten times a second. Always passed on.
        let wheel = 0;
        this._scroll = global.stage.connect('captured-event', (_actor, event) => {
            if (event.type() === Clutter.EventType.SCROLL) {
                const now = GLib.get_monotonic_time();
                if (now - wheel >= 100000) {
                    wheel = now;
                    this._send('w');
                }
            }
            return Clutter.EVENT_PROPAGATE;
        });
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 8, () => {
            const size = `s,${global.stage.width},${global.stage.height}`;
            if (size !== stage)
                this._send(stage = size);
            if (n++ % 125 === 0) {           // once a second: where the usable part of every screen ends
                const a = 'a,' + Main.layoutManager.monitors.map((_m, i) => {
                    const r = Main.layoutManager.getWorkAreaForMonitor(i);
                    return [r.x, r.y, r.width, r.height].join(',');
                }).join(',');
                if (a !== areas)
                    this._send(areas = a);
            }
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
        if (this._scroll)
            global.stage.disconnect(this._scroll);
        this._scroll = 0;
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = 0;
        if (this._pressed)
            global.display.disconnect(this._pressed);
        if (this._key)
            global.display.ungrab_accelerator(this._key);
        this._pressed = this._key = 0;
    }
}
