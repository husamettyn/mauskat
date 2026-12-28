"""Touchpad scrolling: two fingers recognised from made-up event streams (Linux evdev, Windows precision touchpads).
No touchpad needed; nothing is read from /dev/input."""
import ctypes as C
import os
import stat
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mauskat.platforms.touch import (ABS_MT_POSITION_X, ABS_MT_POSITION_Y, ABS_MT_SLOT, ABS_MT_TRACKING_ID, ABS_X,
                                     ABS_Y, EV_ABS, EV_KEY, EV_SYN, SCROLL_MM, SYN_DROPPED, SYN_REPORT, EvdevPad,
                                     HidFrames, TwoFinger, hid_per_mm, per_mm)

MM = 30                                   # device units per millimetre in these streams
DOUBLE, TRIPLE, FINGER = 0x14d, 0x14e, 0x145


class Pad:
    """Writes a multitouch protocol B stream the way the kernel does: slot, id, positions, then SYN_REPORT."""

    def __init__(self):
        self.events, self.slot, self.ids = [], 0, 0

    def put(self, kind, code, value):
        self.events.append((kind, code, value))

    def frame(self, fingers, lifted=(), tool=None):
        """fingers: {slot: (x, y) in mm}; lifted: slots whose finger leaves the pad in this frame."""
        for s in lifted:
            self.put(EV_ABS, ABS_MT_SLOT, s)
            self.put(EV_ABS, ABS_MT_TRACKING_ID, -1)
        for s, (x, y) in sorted(fingers.items()):
            self.put(EV_ABS, ABS_MT_SLOT, s)
            self.put(EV_ABS, ABS_MT_POSITION_X, int(x * MM))
            self.put(EV_ABS, ABS_MT_POSITION_Y, int(y * MM))
        if tool:
            self.put(EV_KEY, tool[0], tool[1])
        self.put(EV_SYN, SYN_REPORT, 0)

    def down(self, s):
        self.put(EV_ABS, ABS_MT_SLOT, s)
        self.ids += 1
        self.put(EV_ABS, ABS_MT_TRACKING_ID, self.ids)


def windows():
    """platforms/windows.py, imported on any system (it refuses to unless asked to pretend)."""
    was = os.environ.get("MAUSKAT_PLATFORM")
    os.environ["MAUSKAT_PLATFORM"] = "windows"
    try:
        from mauskat.platforms import windows as w
    finally:
        if was is None:
            del os.environ["MAUSKAT_PLATFORM"]
        else:
            os.environ["MAUSKAT_PLATFORM"] = was
    return w


def feed(events, pad=None):
    pad = pad or EvdevPad(TwoFinger(MM, MM))
    return sum(1 for e in events if pad.event(*e)), pad


def two_finger_swipe(dx, dy, steps=20, spread=(0, 15)):
    p = Pad()
    p.down(0)
    p.down(1)
    for i in range(steps + 1):
        x, y = 40 + dx * i / steps, 30 + dy * i / steps
        p.frame({0: (x, y), 1: (x + spread[0], y + spread[1])}, tool=(DOUBLE, 1) if i == 0 else None)
    p.frame({}, lifted=(0, 1), tool=(DOUBLE, 0))
    return p.events


class TwoFingers(unittest.TestCase):
    def test_vertical_and_sideways_swipes_scroll(self):
        for dx, dy in ((0, 12), (0, -12), (12, 0), (-9, 9)):
            n, _ = feed(two_finger_swipe(dx, dy))
            self.assertGreaterEqual(n, 2, (dx, dy))      # more than once: base.wheel() and the engine keep it to one roll

    def test_small_moves_do_not(self):
        n, _ = feed(two_finger_swipe(0, SCROLL_MM * .8))
        self.assertEqual(n, 0)                            # two resting fingers, a two-finger tap or click

    def test_one_finger_moves_the_pointer_only(self):
        p = Pad()
        p.down(0)
        for i in range(30):
            p.frame({0: (20 + i, 30 + i)}, tool=(FINGER, 1) if i == 0 else None)
        self.assertEqual(feed(p.events)[0], 0)

    def test_three_fingers_are_a_desktop_gesture(self):
        p = Pad()
        for s in range(3):
            p.down(s)
        for i in range(30):
            p.frame({s: (20 + 12 * s, 30 + i) for s in range(3)}, tool=(TRIPLE, 1) if i == 0 else None)
        self.assertEqual(feed(p.events)[0], 0)

    def test_more_fingers_than_slots(self):
        """A pad with two slots and a third finger only known from BTN_TOOL_TRIPLETAP."""
        p = Pad()
        p.down(0)
        p.down(1)
        for i in range(30):
            p.frame({0: (20, 30 + i), 1: (35, 30 + i)}, tool=(TRIPLE, 1) if i == 0 else None)
        self.assertEqual(feed(p.events)[0], 0)

    def test_pinch_is_not_a_scroll(self):
        p = Pad()
        p.down(0)
        p.down(1)
        for i in range(30):
            p.frame({0: (50 - i, 40 - i * .4), 1: (60 + i, 40 + i * .4)})
        self.assertEqual(feed(p.events)[0], 0)

    def test_lifting_forgets_where_the_fingers_were(self):
        """Two fingers put down again somewhere else is not a scroll."""
        p = Pad()
        p.down(0)
        p.down(1)
        p.frame({0: (10, 10), 1: (25, 10)})
        p.frame({}, lifted=(0, 1))
        p.down(0)
        p.down(1)
        p.frame({0: (60, 50), 1: (75, 50)})
        p.frame({0: (60, 50.5), 1: (75, 50.5)})
        self.assertEqual(feed(p.events)[0], 0)

    def test_dropped_events_start_over(self):
        events = two_finger_swipe(0, 2)[:-1] + [(EV_SYN, SYN_DROPPED, 0)]
        n, pad = feed(events)
        self.assertEqual((n, pad.ids, pad.gesture.anchor), (0, {}, None))
        n, _ = feed(two_finger_swipe(0, 12), pad)
        self.assertGreaterEqual(n, 2)

    def test_old_pad_without_slots(self):
        """Only ABS_X/ABS_Y and BTN_TOOL_DOUBLETAP: the place of the two fingers together is all it knows."""
        ev = [(EV_KEY, DOUBLE, 1)]
        for i in range(20):
            ev += [(EV_ABS, ABS_X, 900), (EV_ABS, ABS_Y, 900 + i * MM), (EV_SYN, SYN_REPORT, 0)]
        ev.append((EV_KEY, DOUBLE, 0))
        self.assertGreaterEqual(feed(ev)[0], 2)

    def test_scale(self):
        self.assertEqual(per_mm(0, 3000, 30, 100), 30)
        self.assertEqual(per_mm(0, 3000, 0, 100), 30)    # no resolution: a pad of the usual size
        self.assertAlmostEqual(hid_per_mm(0, 1200, 0, 1200, 0x11, 0xE, 100), 10)    # 1200 x 0.01 cm = 120 mm
        self.assertAlmostEqual(hid_per_mm(0, 4000, 0, 400, 0x13, 0xE, 100), 4000 / 101.6)   # 4 inch
        self.assertAlmostEqual(hid_per_mm(0, 1000, 0, 0, 0, 0, 100), 10)          # no physical size given


class Windows(unittest.TestCase):
    def frames(self, per_report):
        """Two fingers sliding down, as a precision touchpad sends them with `per_report` contacts in each report."""
        f = HidFrames(TwoFinger(MM, MM))
        hits = 0
        for i in range(20):
            contacts = [(7, True, 900, 900 + i * MM), (8, True, 1350, 900 + i * MM)]
            reports = [contacts[j:j + per_report] for j in range(0, 2, per_report)]
            for k, r in enumerate(reports):
                hits += f.report(2 if k == 0 else 0, r + [(0, False, 0, 0)] * (per_report - len(r)))
        return hits, f

    def test_frames(self):
        for per_report in (1, 2, 5):                      # hybrid mode, and room for all
            self.assertGreaterEqual(self.frames(per_report)[0], 2, per_report)

    def test_lifted_fingers_end_the_gesture(self):
        hits, f = self.frames(5)
        f.report(2, [(7, False, 0, 0), (8, False, 0, 0)])
        self.assertIsNone(f.gesture.anchor)
        f.report(0, [(0, False, 0, 0)])                   # a report with nobody on the pad
        self.assertIsNone(f.gesture.anchor)

    def test_follow_up_without_start(self):
        f = HidFrames(TwoFinger(MM, MM))
        self.assertFalse(f.report(0, [(7, True, 1, 1)]))

    def test_structures(self):
        self.assertEqual((C.sizeof(windows().HidCaps), C.sizeof(windows().ValueCaps)), (64, 72))

    def test_precision_pad_with_a_fake_hid(self):
        """PrecisionPad reads contacts through HidP_*; here a fake hid.dll answers from a dict."""
        windows_ = windows()

        class User32:
            def GetRawInputDeviceInfoW(self, device, what, buf, size):
                size._obj.value = 16
                return 16

        state = {"count": 2, 1: (True, 5, 900, 900), 2: (True, 6, 1350, 900)}

        class Hid:
            def HidP_GetCaps(self, pre, caps):
                caps._obj.in_values = 7
                return windows_.HID_OK

            def HidP_GetValueCaps(self, kind, values, n, pre):
                spec = [(windows_.DIGITIZER, 0, windows_.CONTACT_COUNT)]
                for link in (1, 2):
                    spec += [(windows_.DESKTOP, link, windows_.X), (windows_.DESKTOP, link, windows_.Y),
                             (windows_.DIGITIZER, link, windows_.CONTACT_ID)]
                for v, (page, link, usage) in zip(values, spec):
                    v.page, v.link, v.usage, v.lmin, v.lmax, v.pmin, v.pmax, v.units, v.exponent = \
                        page, link, usage, 0, 3000, 0, 1000, 0x11, 0xE
                n._obj.value = len(spec)
                return windows_.HID_OK

            def HidP_GetUsageValue(self, kind, page, link, usage, out, pre, report, size):
                if usage == windows_.CONTACT_COUNT:
                    out._obj.value = state["count"]
                else:
                    on, cid, x, y = state[link]
                    out._obj.value = {windows_.X: x, windows_.Y: y, windows_.CONTACT_ID: cid}[usage]
                return windows_.HID_OK

            def HidP_GetUsages(self, kind, page, link, usages, length, pre, report, size):
                usages[0] = windows_.TIP if state[link][0] else 0x47
                length._obj.value = 1
                return windows_.HID_OK

        pad = windows_.PrecisionPad(User32(), Hid(), 1234)
        self.assertEqual((pad.links, pad.count_link), ([1, 2], 0))
        report, hits = C.create_string_buffer(16), 0
        for i in range(20):                               # 3000 units over 100 mm: 30 per mm, 1 mm a frame
            state[1], state[2] = (True, 5, 900, 900 + 30 * i), (True, 6, 1350, 900 + 30 * i)
            hits += pad.report(report, 16)
        self.assertGreaterEqual(hits, 4)
        state[2] = (False, 6, 1350, 900)                  # one finger lifted: pointer only from here
        for i in range(20):
            state[1] = (True, 5, 900, 900 + 30 * i)
            hits -= pad.report(report, 16)
        self.assertGreaterEqual(hits, 4)


@unittest.skipUnless(sys.platform.startswith("linux"), "evdev is Linux only")
class Evdev(unittest.TestCase):
    """The /dev/input reader on KDE Wayland: never crashes on devices it cannot use, gone or not allowed."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtCore import QCoreApplication
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_events_from_a_touchpad_and_a_mouse(self):
        from mauskat.platforms import evdev
        hits = []
        w = evdev.Wheels(lambda: hits.append(1))
        pack = lambda ev: b"".join(evdev.EVENT.pack(0, 0, k, c, v) for k, c, v in ev)
        w.take(pack(two_finger_swipe(0, 12)), EvdevPad(TwoFinger(MM, MM)))
        self.assertEqual(len(hits), 1)                    # one batch, one signal: base.wheel() limits the rate anyway
        w.take(pack([(evdev.EV_REL, 8, 1), (EV_SYN, SYN_REPORT, 0)]))
        self.assertEqual(len(hits), 2)
        w.take(pack([(evdev.EV_REL, 0, 5), (EV_SYN, SYN_REPORT, 0)]) + b"\0\0\0")   # moving, and a torn event
        self.assertEqual(len(hits), 2)

    def test_unusable_devices_are_skipped(self):
        from mauskat.platforms import evdev
        with tempfile.TemporaryDirectory() as d:
            plain, locked = os.path.join(d, "event0"), os.path.join(d, "event1")
            for f in (plain, locked):
                with open(f, "wb") as out:
                    out.write(b"\0" * 64)
            os.chmod(locked, 0)
            was = evdev.PATTERN
            evdev.PATTERN = os.path.join(d, "event*")
            try:
                w = evdev.Wheels(lambda: None)
                w.scan()                                  # a plain file answers no ioctl; the other cannot be opened
                self.assertEqual(w.open, {})
                self.assertIn(plain, w.skip)
            finally:
                evdev.PATTERN = was
                os.chmod(locked, stat.S_IRUSR | stat.S_IWUSR)

    def test_device_unplugged(self):
        from PySide6.QtCore import QSocketNotifier
        from mauskat.platforms import evdev
        hits = []
        w = evdev.Wheels(lambda: hits.append(1))
        r, wr = os.pipe()
        os.set_blocking(r, False)
        w.open["pad"] = (r, QSocketNotifier(r, QSocketNotifier.Type.Read, w), EvdevPad(TwoFinger(MM, MM)))
        events = two_finger_swipe(0, 12)
        os.write(wr, b"".join(evdev.EVENT.pack(0, 0, k, c, v) for k, c, v in events[:40]))
        w.read("pad")
        w.read("pad")                                     # nothing new: would block, and does not
        os.close(wr)
        w.read("pad")                                     # end of file: the device is gone
        self.assertNotIn("pad", w.open)
        w.read("pad")                                     # a late notification for it does not crash
        w.stop()


if __name__ == "__main__":
    unittest.main()
