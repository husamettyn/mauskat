"""The cat's furniture, as plain vector data shared by the desktop app and the website.

Every shape is (fill, outline width, path). Units and ink are the cat's own; (0, 0) is the middle of the foot line, y grows
downward. Paths use absolute M, L, C and Z only. Colours are names from the character: "collar+" is lighter, "collar-" darker.
"""
import itertools
import re


def oval(x, y, a, b):
    k = .5523
    return (f"M{x - a} {y} C{x - a} {y - b * k} {x - a * k} {y - b} {x} {y - b} C{x + a * k} {y - b} {x + a} {y - b * k} {x + a} {y} "
            f"C{x + a} {y + b * k} {x + a * k} {y + b} {x} {y + b} C{x - a * k} {y + b} {x - a} {y + b * k} {x - a} {y} Z")


def paw(x, y, s, fill="belly"):
    return [(fill, 0, " ".join(oval(round(x + a * s, 3), round(y + b * s, 3), round(p * s, 3), round(q * s, 3)) for a, b, p, q in
                               ((0, 1.4, 2.3, 1.7), (-3, -.5, .95, 1.25), (-1, -1.7, .95, 1.25), (1, -1.7, .95, 1.25), (3, -.5, .95, 1.25))))]


def inked(fill, path, pen=1.6, drop=.8):
    """A filled shape with the cat's line: thin above, heavier below."""
    return [("ink", 2 * pen, path, drop), (fill, 0, path, 0)]


BOWL_BOX = (26, 30, 4)           # half width, height above and depth below the foot line
SIDE = "M-15.5 -11.5 C-15.5 -5 -19 -2.5 -18.5 -0.8 C-18 2 18 2 18.5 -0.8 C19 -2.5 15.5 -5 15.5 -11.5 Z"
LIP = ("M-15.5 -11.5 C-15.5 -9.2 -8.6 -7.4 0 -7.4 C8.6 -7.4 15.5 -9.2 15.5 -11.5 L13 -11.5 C13 -10 7.2 -8.8 0 -8.8 C-7.2 -8.8 -13 -10 -13 -11.5 Z")
KIBBLE = ((-9, .9), (-3, .2), (4, .7), (10, .1), (-6, -1.2), (1, -1.6), (7, -1), (-1.5, -3), (4, -2.8))
BOWL = dict(
    under=[("shadow", 0, oval(1, 0, 21, 3.2), 0), *inked("collar", SIDE), *inked("collar+", oval(0, -11.5, 15.5, 4.1)),
           ("collar", 0, SIDE, 0), ("collar+", 0, oval(0, -11.5, 15.5, 4.1), 0), ("collar-", 0, oval(0, -11.6, 13, 2.8), 0)],
    food=[("kibble" if i % 2 else "kibble+", .8, oval(x, round(-11.4 + y, 2), 3.1, 2.3), 0) for i, (x, y) in enumerate(KIBBLE)],
    over=[("collar+", 0, LIP, 0)] + [(*p, 0) for p in paw(0, -3.9, 1)])

YARN_BOX = (15, 24, 5)
BALL = oval(0, 0, 10, 10)
YARN = dict(
    under=[("shadow", 0, oval(2, 0, 11, 2.8), 0), *inked("collar", oval(0, -10, 10, 10), 1.5, .7)],
    ball=[("collar", 0, BALL, 0),                                       # turns around its middle as it rolls
          ("collar+", 1.1, "M-8.2 -3.6 C-4 -7.6 3 -8.6 7.4 -5.4 C3 -6.6 -3.4 -5.4 -8.2 -3.6 Z", 0),
          ("collar-", 1.1, "M-9 .8 C-5 -4.6 2.6 -6.4 8.6 -3 C2.6 -4.4 -4.4 -2.8 -9 .8 Z", 0),
          ("collar+", 1.1, "M-7.8 4.6 C-5 -.8 1 -3.4 9 -.6 C1.6 -1.6 -3.8 .8 -7.8 4.6 Z", 0),
          ("collar-", 1.1, "M-3.6 8.2 C-3.4 3 1.4 -.4 8.8 2 C2.4 1.4 -1.6 4 -3.6 8.2 Z", 0),
          ("collar+", 1.1, "M.6 8.8 C.8 5 3.6 2.8 7.6 4.6 C4.2 4.2 2 6 .6 8.8 Z", 0)])


def fit(path, kx, ky, dy):
    """The same shape narrower, flatter and moved up or down."""
    turn = itertools.count()
    return re.sub(r"-?\d*\.?\d+", lambda m: f"{float(m[0]) * ky + dy:.2f}" if next(turn) % 2 else f"{float(m[0]) * kx:.2f}", path)


def roof(path):
    return fit(path, .84, .66, -20.1)


# Hardly taller than the cat: a low roof and thin walls around a doorway it only just fits through.
HOUSE_BOX = (58, 92, 8)
WALL = "M-39 -58 L39 -58 C41 -38 42 -18 42 -4 C42 0 40 1 37 1 L-37 1 C-40 1 -42 0 -42 -4 C-42 -18 -41 -38 -39 -58 Z"
DOOR = "M-32 1 L-32 -26 C-32 -43 -18 -53 0 -53 C18 -53 32 -43 32 -26 L32 1 Z"
FRAME = ("M-32 1 L-32 -26 C-32 -43 -18 -53 0 -53 C18 -53 32 -43 32 -26 L32 1 "
         "L30 1 L30 -25.7 C30 -41.4 17 -50.9 0 -50.9 C-17 -50.9 -30 -41.4 -30 -25.7 L-30 1 Z")
ROOF = roof("M-61 -50 C-58 -60 -50 -70 -43 -77 C-44 -85 -43 -93 -39 -99 C-37 -101 -35 -101 -33 -99 C-28 -95 -24 -91 -20 -87 "
            "C-8 -89.5 8 -89.5 20 -87 C24 -91 28 -95 33 -99 C35 -101 37 -101 39 -99 C43 -93 44 -85 43 -77 C50 -70 58 -60 61 -50 "
            "C63 -45 59 -42 54 -43 C36 -47 20 -48.5 0 -48.5 C-20 -48.5 -36 -47 -54 -43 C-59 -42 -63 -45 -61 -50 Z")
EARS = roof("M-38 -93 C-39.5 -88 -39.5 -83 -38.5 -79 C-35 -82 -31 -84.5 -26.5 -86 C-30 -89 -34 -92 -38 -93 Z "
            "M38 -93 C39.5 -88 39.5 -83 38.5 -79 C35 -82 31 -84.5 26.5 -86 C30 -89 34 -92 38 -93 Z")
SHINE = roof("M-52 -57 C-47 -65 -42 -71 -36 -76 C-34 -77.5 -31.5 -75 -33 -73 C-39 -67 -44 -61 -48 -54.5 C-49.5 -52.5 -53 -54.5 -52 -57 Z")
HOUSE = dict(
    back=[("shadow", 0, oval(2, 0, 49, 5), 0), ("room", 0, WALL, 0), ("room+", 0, "M-41 .7 L-35 -15 L35 -15 L41 .7 Z", 0),     # floor of the room
          *inked("mark", oval(0, -9, 26, 5.4), 1.1, .5), ("mark+", 0, oval(0, -9.8, 21, 3.4), 0)],                          # cushion
    front=[("ink", 3.4, WALL, .9, DOOR), ("belly", 0, WALL, 0, DOOR), ("ink", 0, FRAME, 0), *inked("collar", ROOF), ("collar-", 0, EARS, 0),
           ("collar+", 0, SHINE, 0), *[(*q, 0) for q in paw(0, -64, 2.1)]])
