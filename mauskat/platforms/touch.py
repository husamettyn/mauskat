"""Two-finger scrolling on a touchpad, recognised from the raw finger positions.

Some systems show a touchpad's scrolling to nobody but the window under the cursor: KDE Wayland (only /dev/input is
left, see evdev.py) and Windows precision touchpads (only their raw HID reports, see windows.py). There the fingers
themselves are watched: two fingers on the pad that move together far enough count as one scroll.
No Qt and no system calls in here, so it is tested with made-up event streams (tests/test_touch.py).
"""
import math

SCROLL_MM = 3.0                      # two fingers have to travel this far together before it counts as scrolling

# Linux input event codes (linux/input-event-codes.h)
EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
SYN_REPORT, SYN_DROPPED = 0, 3
ABS_X, ABS_Y = 0x00, 0x01
ABS_MT_SLOT, ABS_MT_POSITION_X, ABS_MT_POSITION_Y, ABS_MT_TRACKING_ID = 0x2f, 0x35, 0x36, 0x39
BTN_TOOL_PEN, BTN_TOOL_FINGER, BTN_TOUCH = 0x140, 0x145, 0x14a
TOOLS = {0x145: 1, 0x14d: 2, 0x14e: 3, 0x14f: 4, 0x148: 5}      # BTN_TOOL_FINGER, _DOUBLETAP, _TRIPLETAP, _QUADTAP, _QUINTTAP
INPUT_PROP_POINTER, INPUT_PROP_DIRECT = 0, 1


class TwoFinger:
    """Fed one frame of finger positions at a time; says when two fingers have scrolled.
    Three or more fingers are a desktop gesture and a pinch is a zoom: neither counts."""

    def __init__(self, per_mm_x=1.0, per_mm_y=1.0):
        self.kx, self.ky = 1.0 / max(per_mm_x, 1e-6), 1.0 / max(per_mm_y, 1e-6)   # device units -> millimetres
        self.anchor = None               # (x, y, spread) in mm where the fingers last counted

    def frame(self, points):
        """points: (x, y) of every finger on the pad now, in device units, always in the same order.
        True when two fingers have moved together at least SCROLL_MM since the last time it said so."""
        if len(points) != 2:
            self.anchor = None
            return False
        (ax, ay), (bx, by) = points
        x, y = (ax + bx) / 2 * self.kx, (ay + by) / 2 * self.ky
        spread = math.hypot((ax - bx) * self.kx, (ay - by) * self.ky)
        if self.anchor is None:
            self.anchor = (x, y, spread)
            return False
        moved = math.hypot(x - self.anchor[0], y - self.anchor[1])
        pinch = abs(spread - self.anchor[2])
        if moved >= SCROLL_MM and pinch < moved:          # both fingers went the same way
            self.anchor = (x, y, spread)
            return True
        if pinch > 2 * SCROLL_MM:                         # fingers spread or closed: a pinch, start counting again
            self.anchor = (x, y, spread)
        return False

    def reset(self):
        self.anchor = None


class EvdevPad:
    """A Linux touchpad's evdev events (multitouch protocol B, or only BTN_TOOL_DOUBLETAP and ABS_X/Y on old pads)
    turned into frames of finger positions for TwoFinger. event() is called for every input_event."""

    def __init__(self, gesture):
        self.gesture = gesture
        self.slot = 0
        self.ids, self.pos = {}, {}      # slot -> tracking id; slot -> [x, y]
        self.single = [None, None]       # ABS_X/ABS_Y: the one position every touchpad also reports
        self.tools = 0                   # fingers on the pad according to BTN_TOOL_*: also those without a slot

    def event(self, kind, code, value):
        """True when a finished frame showed a two-finger scroll."""
        if kind == EV_ABS:
            if code == ABS_MT_SLOT:
                self.slot = value
            elif code == ABS_MT_TRACKING_ID:
                if value < 0:
                    self.ids.pop(self.slot, None)
                    self.pos.pop(self.slot, None)
                else:
                    self.ids[self.slot] = value
            elif code == ABS_MT_POSITION_X or code == ABS_MT_POSITION_Y:
                at = self.pos.setdefault(self.slot, [None, None])
                at[0 if code == ABS_MT_POSITION_X else 1] = value
            elif code == ABS_X or code == ABS_Y:
                self.single[code] = value
        elif kind == EV_KEY and code in TOOLS:
            if value:
                self.tools = TOOLS[code]
            elif self.tools == TOOLS[code]:
                self.tools = 0
        elif kind == EV_SYN and code == SYN_DROPPED:      # events were lost: nothing known is still true
            self.ids, self.pos, self.tools = {}, {}, 0
            self.gesture.reset()
        elif kind == EV_SYN and code == SYN_REPORT:
            return self.gesture.frame(self.points())
        return False

    def points(self):
        fingers = [(p[0], p[1]) for s, p in sorted(self.pos.items())
                   if s in self.ids and p[0] is not None and p[1] is not None]
        if self.tools >= 3:                               # more fingers than slots: never a scroll
            return [(0, 0)] * self.tools
        if self.tools == 2 and len(fingers) < 2 and None not in self.single:
            return [tuple(self.single), tuple(self.single)]   # a pad that only knows where the fingers are together
        return fingers


def per_mm(lo, hi, resolution, size_mm):
    """Device units per millimetre along one axis: the reported resolution, or else the range over a typical size."""
    if resolution > 0:
        return float(resolution)
    return max(hi - lo, 1) / size_mm


def hid_per_mm(logical_min, logical_max, physical_min, physical_max, units, exponent, size_mm):
    """The same for a HID axis (Windows precision touchpads): logical units per mm from the physical range.
    units: HID unit code (0x11 centimetres, 0x13 inches); exponent: the 4-bit signed unit exponent."""
    span = logical_max - logical_min
    exp = exponent - 16 if exponent > 7 else exponent
    mm = {0x11: 10.0, 0x13: 25.4}.get(units & 0xFF, 0.0) * (physical_max - physical_min) * 10.0 ** exp
    if span > 0 and 10 < mm < 1000:
        return span / mm
    return max(span, 1) / size_mm


class HidFrames:
    """Windows precision touchpads report their contacts in HID reports; with more fingers than one report holds,
    a frame is spread over several (hybrid mode: only the first carries the contact count). This puts the frames
    back together for TwoFinger."""

    def __init__(self, gesture):
        self.gesture = gesture
        self.want, self.got = 0, []

    def report(self, count, contacts):
        """count: the contact count field of this report (0 in follow-up reports);
        contacts: (contact id, touching, x, y) of each contact in it. True when a frame showed a scroll."""
        if count > 0:
            self.want, self.got = count, []
        elif self.want == 0:                              # a follow-up without its start: wait for the next frame,
            if not any(c[1] for c in contacts):           # unless no finger is left on the pad at all
                self.gesture.frame([])
            return False
        self.got += [(i, x, y) for i, on, x, y in contacts if on]
        seen = len(self.got) + sum(1 for c in contacts if not c[1])
        if seen >= self.want or len(self.got) >= self.want:
            frame = [(x, y) for i, x, y in sorted(self.got)]
            self.want, self.got = 0, []
            return self.gesture.frame(frame)
        return False
