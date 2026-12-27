"""The cat's furniture, as plain vector data shared by the desktop app and the website.

Every shape is (fill, outline width, path). Units and ink are the cat's own; (0, 0) is the middle of the foot line, y grows
downward. Paths use absolute M, L, C and Z only. Colours are names from the character: "collar+" is lighter, "collar-" darker.
"""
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



def grow(path, k):
    return re.sub(r"-?\d*\.?\d+", lambda m: f"{float(m[0]) * k:.2f}".rstrip("0").rstrip("."), path)


HOUSE_BOX = (90, 140, 8)
WALL = grow("M-47 -56 L47 -56 C49 -36 50 -16 50 -4 C50 0 48 1 44 1 L-44 1 C-48 1 -50 0 -50 -4 C-50 -16 -49 -36 -47 -56 Z", 1.35)
DOOR = grow("M-35 1 L-35 -21 C-35 -39 -20 -48 0 -48 C20 -48 35 -39 35 -21 L35 1 Z", 1.35)
FRAME = grow("M-35 1 L-35 -21 C-35 -39 -20 -48 0 -48 C20 -48 35 -39 35 -21 L35 1 "
             "L33.2 1 L33.2 -20.7 C33.2 -37.4 19 -46.1 0 -46.1 C-19 -46.1 -33.2 -37.4 -33.2 -20.7 L-33.2 1 Z", 1.35)
ROOF = grow("M-61 -50 C-58 -60 -50 -70 -43 -77 C-44 -85 -43 -93 -39 -99 C-37 -101 -35 -101 -33 -99 C-28 -95 -24 -91 -20 -87 "
            "C-8 -89.5 8 -89.5 20 -87 C24 -91 28 -95 33 -99 C35 -101 37 -101 39 -99 C43 -93 44 -85 43 -77 C50 -70 58 -60 61 -50 "
            "C63 -45 59 -42 54 -43 C36 -47 20 -48.5 0 -48.5 C-20 -48.5 -36 -47 -54 -43 C-59 -42 -63 -45 -61 -50 Z", 1.35)
EARS = grow("M-38 -93 C-39.5 -88 -39.5 -83 -38.5 -79 C-35 -82 -31 -84.5 -26.5 -86 C-30 -89 -34 -92 -38 -93 Z "
            "M38 -93 C39.5 -88 39.5 -83 38.5 -79 C35 -82 31 -84.5 26.5 -86 C30 -89 34 -92 38 -93 Z", 1.35)
SHINE = grow("M-52 -57 C-47 -65 -42 -71 -36 -76 C-34 -77.5 -31.5 -75 -33 -73 C-39 -67 -44 -61 -48 -54.5 C-49.5 -52.5 -53 -54.5 -52 -57 Z", 1.35)
HOUSE = dict(
    back=[("shadow", 0, oval(3, 0, 78, 6), 0), ("room", 0, WALL, 0), ("room+", 0, "M-49 1 L-42 -20 L42 -20 L49 1 Z", 0),     # floor of the room
          *inked("mark", oval(0, -11, 37, 7), 1.1, .5), ("mark+", 0, oval(0, -12, 30, 4.4), 0)],                          # cushion
    front=[("ink", 3.4, WALL, .9, DOOR), ("belly", 0, WALL, 0, DOOR), ("ink", 0, FRAME, 0), *inked("collar", ROOF), ("collar-", 0, EARS, 0),
           ("collar+", 0, SHINE, 0), *[(*q, 0) for q in paw(0, -89, 3.3)]])
