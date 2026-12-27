"""Moves the skeleton into viewer space and turns it into the numbers the shader expects. No Qt."""
import math

from .engine import GRIP_X, GRIP_Y, TAIL, clamp, ease, lerp

PITCH = .33                       # camera looking down from above
CP, SP = math.cos(PITCH), math.sin(PITCH)
SEG = 7.9                         # tail segment
KNOTS = 12                        # tail points sent to the shader; it fills the gaps with a curve


def _norm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1
    return [c / n for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


PLAIN = dict(head=1, body=1, ear_length=1, ear_width=1, ear_round=0, tail_length=1, tail_width=1, tail_fluff=0)


def feet(cat):
    """Height of the feet within the drawing square. In a high jump they move down so that the tail still fits on top."""
    return .64 + .19 * ease(clamp(cat.lift / 34))


def build(cat, b=PLAIN):
    """Returns (24 volumes, head frame, body frame, collar, shadow). All in viewer space, y up."""
    p = dict(cat.p)
    fat, hs, ts, thick = b["body"], b["head"], b["tail_length"], b["tail_width"]
    if fat != 1:                               # a chubbier body rises a little so it does not sink into the ground
        for r, y, w in (("rr", "ry", .6), ("mr", "my", 1), ("cr", "cy", .5)):
            grow = p[r] * (fat - 1) * w
            p[r] += grow
            p[y] += grow * .7
    yr, yc, yh = cat.yaw_r.x + cat.spin_r, cat.yaw_c.x + cat.spin_c, cat.head_yaw + cat.spin_h + p["hw"]
    ym = (yr + yc) / 2
    cb, sb, cf, sf = math.cos(cat.barrel), math.sin(cat.barrel), math.cos(cat.flip), math.sin(cat.flip)
    py, lift, sqy = cat.pivot, cat.lift, 1 + cat.sq
    sqx = 1 / math.sqrt(sqy)
    hung = abs(cat.swing) > 1e-4 or abs(cat.bend) > 1e-4
    hx0 = GRIP_X * math.cos(yc)
    stay = cat.hold.x * GRIP_Y * (1 - sqy)     # keep the paws on the cursor while stretching

    def lean(Y):
        return cat.swing + cat.bend * (GRIP_Y - Y) / 55

    def view(X, Y, Z):
        if hung:                               # body curving down from the hanging point
            down, a = GRIP_Y - Y, lean(Y)
            m, dx = (cat.swing + a) / 2, X - hx0
            X, Y = hx0 + down * math.sin(m) + dx * math.cos(a), GRIP_Y - down * math.cos(m) + dx * math.sin(a)
        return [X, Y * CP - Z * SP, Y * SP + Z * CP]

    def tumble(x, y, z):
        y, z = y * cb - z * sb, y * sb + z * cb
        return x * cf - y * sf, x * sf + y * cf, z

    def place(x, y, z):
        x, y, z = tumble(x, y - py, z)
        y += py
        a = lerp(yr, yc, ease((x + 15) / 30))
        b = (ym + a) / 2
        return view((x * math.cos(b) - z * math.sin(a)) * sqx, y * sqy + stay + lift, (x * math.sin(b) + z * math.cos(a)) * sqx)

    def turn(x, y, z, yaw, at=30.0):
        x, y, z = tumble(x, y, z)
        X, Z = x * math.cos(yaw) - z * math.sin(yaw), x * math.sin(yaw) + z * math.cos(yaw)
        if hung:
            a = lean(at)
            X, y = X * math.cos(a) - y * math.sin(a), X * math.sin(a) + y * math.cos(a)
        return [X, y * CP - Z * SP, y * SP + Z * CP]

    prims = []
    rump, chest = place(p["rx"], p["ry"], 0), place(p["cx"], p["cy"], 0)
    head = place(p["hx"], p["hy"], p["hz"])
    prims.append((rump, p["rr"], chest, p["cr"]))
    mid = place((p["rx"] + p["cx"]) / 2, p["my"], 0)
    prims.append((mid, p["mr"], mid, p["mr"]))
    prims.append((chest, p["cr"] * .86, head, 8.5 * hs))

    thighs, shins, paws = [], [], []
    for k, front in (("f1", 1), ("f2", 1), ("b1", 0), ("b2", 0)):
        sg = 1 if k[1] == "1" else -1
        if front:
            hip = (p["cx"] + 1, p["cy"] - 4, sg * 5.2)
            r0, length = 5.6, 21
        else:
            hip = (p["rx"] + 1, p["ry"] - 3, sg * 6)
            r0, length = 7.4, 22
        fx, fy, fz = p[k + "x"], p[k + "y"] + 3.7, p[k + "z"]
        dist = math.sqrt((hip[0] - fx) ** 2 + (hip[1] - fy) ** 2 + (hip[2] - fz) ** 2)
        slack = length - dist                  # a leg never quite locks, so the knee has no sudden corner in its path
        slack = (slack + math.sqrt(slack * slack + 30)) * .25
        knee = ((hip[0] + fx) / 2 + (-.35 if front else .6) * slack, (hip[1] + fy) / 2 + slack * .1,
                (hip[2] + fz) / 2 + sg * slack * .35)
        if front and cat.grip[k] > .001:       # while hanging, the arms wrap around the outside of the cheeks
            w = cat.grip[k]
            knee = (lerp(knee[0], p["hx"] + 2.5, w), lerp(knee[1], p["hy"] + 3, w), lerp(knee[2], sg * 17.5, w))
        H, K, F = place(*hip), place(*knee), place(fx, fy, fz)
        T = place(fx + 2.8, fy - .5, fz)
        thighs.append((H, r0, K, r0 * .8))
        shins.append((K, r0 * .8, F, 3.7))
        paws.append((F, 3.9, T, 4.0))
    prims += thighs + shins + paws

    # the tail lives in world directions; during a roll it turns with the hips
    root = place(p["rx"] - p["rr"] * .72, p["ry"] + 1.5, 0)
    floor = 3.7 * thick
    pt = root
    bones = [root]
    for i in range(TAIL):
        X, Y, Z = cat.tail[i]
        if cat.barrel or cat.flip:
            c, s = math.cos(yr), math.sin(yr)
            fx, fy, fz = tumble(X * c + Z * s, Y, -X * s + Z * c)
            X, Z = fx * c - fz * s, fx * s + fz * c
            d = [X, fy * CP - Z * SP, fy * SP + Z * CP]
        else:
            d = [X, Y * CP - Z * SP, Y * SP + Z * CP]
        nx = [pt[j] + d[j] * SEG * ts for j in range(3)]
        height = nx[1] * CP + nx[2] * SP          # height above the ground
        if height < floor:                        # lies on the ground; hanging, there is no ground
            nx[1] += (floor - height) * CP * (1 - cat.hold.x)
            nx[2] += (floor - height) * SP * (1 - cat.hold.x)
        pt = nx
        bones.append(nx)
    # one smooth curve through the segments (cubic B-spline), extended at the ends by reflection
    first = [2 * bones[0][j] - bones[1][j] for j in range(3)]
    last = [2 * bones[TAIL][j] - bones[TAIL - 1][j] for j in range(3)]
    ctrl = [first] + bones + [last]
    knots = []
    for i in range(KNOTS):
        t = i / (KNOTS - 1)
        n = min(math.floor(t * TAIL), TAIL - 1)
        u = t * TAIL - n
        w0, w1 = (1 - u) ** 3 / 6, (3 * u ** 3 - 6 * u * u + 4) / 6
        w2, w3 = (-3 * u ** 3 + 3 * u * u + 3 * u + 1) / 6, u ** 3 / 6
        at = [w0 * ctrl[n][j] + w1 * ctrl[n + 1][j] + w2 * ctrl[n + 2][j] + w3 * ctrl[n + 3][j] for j in range(3)]
        r = lerp(4.9, 3.5, ease(t / .45)) + .55 * ease((t - .6) / .4)
        knots.append((at, r * thick * (1 + b["tail_fluff"] * .95 * math.sin(math.pi * clamp(t * 1.05 - .05)))))
    for i in range(TAIL):
        prims.append((knots[2 * i][0], knots[2 * i][1], knots[2 * i + 1][0], knots[2 * i + 1][1]))

    cp, sp, cr, sr = math.cos(p["hp"]), math.sin(p["hp"]), math.cos(p["hr"]), math.sin(p["hr"])
    f = turn(cp, sp, 0, yh, p["hy"])
    u = turn(-sp * cr, cp * cr, sr, yh, p["hy"])
    s = turn(sp * sr, -cp * sr, cr, yh, p["hy"])

    def on_head(x, y, z):
        return [head[j] + (f[j] * x + u[j] * y + s[j] * z) * hs for j in range(3)]

    e, el, ew, rnd = p["ear"], b["ear_length"], b["ear_width"], b["ear_round"]
    for sg in (1, -1):
        fl = 1.2 * math.sin(cat.t * 1.9 + sg) * .15
        tip = on_head(-.5 + 5 * min(e, 0) * el + fl, 7 + (11.6 + min(e, 0) * 5.5) * el - 2.4 * rnd, sg * (11.4 - e * 2.2 * el))
        prims.append((on_head(-1, 7, sg * 8.2), 6.6 * ew * hs, tip, (1.5 + 3.6 * rnd) * ew * hs))
    k = .4
    bx, by = lerp(p["cx"], p["hx"], k), lerp(p["cy"], p["hy"], k)
    # the bell sits in front of and below the neck axis
    ax, ay = p["hx"] - p["cx"], p["hy"] - p["cy"]
    ln = math.hypot(ax, ay) or 1
    bell = place(bx + ay / ln * 11.2 - ax / ln * 2.5, by - ax / ln * 11.2 - ay / ln * 2.5, 0)
    prims.append((bell, 2.9 * clamp(p["bell"]), bell, 2.9 * clamp(p["bell"])))

    neck = [lerp(chest[j], head[j], k) for j in range(3)]
    axis = _norm([head[j] - chest[j] for j in range(3)])
    dx, dy = p["cx"] - p["rx"], p["cy"] - p["ry"]
    dl = math.hypot(dx, dy) or 1
    bf = _norm([chest[j] - rump[j] for j in range(3)])
    bs = turn(0, 0, 1, ym)
    bu = turn(-dy / dl, dx / dl, 0, ym)
    # keep it numerically orthogonal
    dot = sum(bf[j] * bu[j] for j in range(3))
    bu = _norm([bu[j] - bf[j] * dot for j in range(3)])
    bs = _norm(bs)
    air = (1 - cat.hold.x) * (1 - clamp(lift / 70))
    # shadow: the body's footprint on the ground
    span = abs(chest[0] - rump[0]) * .5 + 15
    shadow = ((chest[0] + rump[0]) / 2, -((chest[2] + rump[2]) / 2 - 20 * SP) * SP * .3, span * lerp(.6, 1, air), air)
    return dict(prims=prims, head=(f, u, s, head), body=(bf, bu, bs, mid), neck=neck, axis=axis, shadow=shadow)
