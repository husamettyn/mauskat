"""Moves the skeleton into viewer space and turns it into the numbers the shader expects. No Qt."""
import math

from .engine import GRIP_X, GRIP_Y, RUN_OFF, TAIL, TROT_OFF, WALK_OFF, clamp, ease, lerp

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

# The other animals. They live by the cat's engine; only the build and the gait differ.
# snout: muzzle length, leg: leg length, droop: hanging ears, wag: wags its tail, hop: moves in hops,
# fin: a seal, lying on its belly with flippers, upright: stands on two feet with wings, beak,
# tail/ear: scale of the character's own tail and ears,
# whisk: whiskers.
KIND = dict(snout=0, leg=1, droop=0, wag=0, hop=0, fin=0, upright=0, beak=0, tail=1, ear=1, whisk=1)
SPECIES = dict(
    cat={},
    dog=dict(snout=1.0, leg=1.16, droop=1, wag=1, whisk=0),
    fox=dict(snout=1.15, leg=1.06, ear=1.12, whisk=.8),
    rabbit=dict(snout=.12, leg=.92, hop=1, tail=.32, whisk=1),
    seal=dict(snout=.3, fin=1, tail=.05, ear=0, whisk=1.5),
    penguin=dict(upright=1, beak=1, tail=.34, ear=0, whisk=0),
)
LEGS = dict(f1x=12, f2x=12, b1x=-12, b2x=-12)     # where the feet stand in the cat's own stance


def kind_of(species):
    k = dict(KIND)
    k.update(SPECIES.get(species, {}))
    return k


def _step(cat, i):
    """The cat's own step of leg i (f1 f2 b1 b2) as engine.py adds it, so an animal with another gait can take it out."""
    rn, wk, depth = cat.run.x, cat.walk.x, cat.depth.x
    duty = lerp(.62, .42, rn)
    u = (cat.phase + lerp(WALK_OFF[i], lerp(RUN_OFF[i], TROT_OFF[i], depth), rn)) % 1
    fx, fy = 1 - 2 * u / duty, 0.0
    if u >= duty:
        h = (u - duty) / (1 - duty)
        fx, fy = -1 + 2 * ease(h), math.sin(math.pi * h) ** 1.3
    return fx * lerp(7.5, 16, rn) * wk, fy * lerp(5.5, 10, rn) * lerp(1, 1.55 if i < 2 else 1.2, depth) * wk


def _pace(v, a, b, far):
    """A foot that is down from a to b of each hop and swings forward the rest of it: (offset along the body, height)."""
    u, s = (v - a) % 1, b - a
    if u < s:
        return far * (s / 2 - u), 0.0
    h = (u - s) / (1 - s)
    return far * s * (ease(h) - .5), math.sin(math.pi * h)


def _body(cat, p, k):
    """Turns the cat's pose into another animal's, in place. Returns (extra lift, extra roll to the side).
    Everything follows the cat's springs, so no animal ever jumps from one shape to the next."""
    wk, rn, s = cat.walk.x, cat.run.x, math.sin(math.tau * cat.phase)
    up, roll = 0.0, 0.0
    ball = 1 - cat.curl                       # roll: rolled up into a ball, every animal takes the cat's round shape
    if k["leg"] != 1:                         # longer legs: the body rises, the feet stay on the ground
        rise = (k["leg"] - 1) * 19 * ball
        for n in ("ry", "cy", "my", "hy"):
            p[n] += rise
    if cat.curl > 0:                          # roll: a long muzzle or a beak tucks in under the chin, inside the ball
        p["hp"] -= (.85 * k["snout"] + .45 * k["beak"]) * cat.curl
        p["hx"] -= 1.2 * k["snout"] * cat.curl
    if k["hop"]:                              # both front feet together, both hind feet together, and off it goes
        for i, leg in enumerate(("f1", "f2", "b1", "b2")):     # the cat's own steps out, the hop's steps in
            dx, dy = _step(cat, i)
            p[leg + "x"] -= dx
            p[leg + "y"] = max(0.0, p[leg + "y"] - dy)
        for a, b in (("f1", "f2"), ("b1", "b2")):
            w = clamp((p[a + "y"] - p[b + "y"]) / 6 + .5) if a == "f1" else .5      # a raised front paw takes the other along
            for c in ("x", "y"):
                m = lerp(p[b + c], p[a + c], w)
                p[a + c] = m
                p[b + c] = m
        v = cat.phase * .6 % 1                # fewer, longer hops than the cat has strides, over the same ground
        far = 2 * lerp(7.5, 16, rn) / lerp(.62, .42, rn) / .6
        push = lerp(.6, .5, rn)               # front paws down first, the hind feet land beside them and push off
        for a, b, legs, ahead, high in ((0.0, lerp(.42, .3, rn), ("f1", "f2"), 0.0, lerp(4, 7, rn)),
                                        (lerp(.2, .25, rn), push, ("b1", "b2"), lerp(2, 9, rn), lerp(3, 6, rn))):
            x, y = _pace(v, a, b, far)
            for leg in legs:
                p[leg + "x"] += (x + ahead) * wk
                p[leg + "y"] += high * y * wk
        air = clamp((v - push) / (1 - push))
        fly = math.sin(math.pi * air)
        tilt = math.sin(math.tau * air) * wk  # nose up as it leaves the ground, nose down to land
        crouch = math.sin(math.pi * clamp(v / push)) * wk
        up = wk * lerp(5, 15, rn) * fly
        p["cy"] += 2.5 * tilt - 1.5 * crouch
        p["hy"] += 3 * tilt - 2 * crouch
        p["ry"] -= 2 * tilt + 2.5 * crouch
        p["rx"] += 5 * rn * crouch            # gathers its hind end under it
        p["cx"] += 3 * rn * wk * fly          # and stretches out in the air
    if k["fin"]:                              # a seal: lies on its belly and humps along like a caterpillar
        free = (1 - cat.hold.x) * ball
        hump = max(0.0, s) * wk                   # the hips come up and forward, then the chest takes the weight
        chest = max(0.0, -s) * wk
        rear = clamp(-math.sin(cat.yaw_c.x))      # seen from behind the head stays low, or the long back reads as upright
        lie = dict(rx=-17, ry=12 + 7 * hump, rr=12.8, cx=9, cy=13.5 + 4 * chest - 2 * rear, cr=12.6, my=13 + 4 * hump, mr=14.2,
                   hx=19 + 4 * rear, hy=25 + 2 * chest - 11 * rear)
        motion = dict(rx=0, ry=0, rr=0, cx=0, cy=0, cr=0, my=0, mr=0, hx=(p["hx"] - 20) * .5, hy=(p["hy"] - 37) * .55)
        for n in lie:
            p[n] = lerp(p[n], lie[n] + motion[n], free)
        p["rx"] += 3 * hump * free
        jolt = .75 if cat.action == "startle" else .6 if cat.action == "pounce" else 0.0
        up = -cat.lift * jolt * free              # a seal only jerks up a little and lunges low, it does not fly
    if k["upright"]:                          # stands on its feet; while hanging it is upright anyway
        free = (1 - cat.hold.x) * ball
        lean = 2.5 * rn * wk                  # a penguin runs nearly upright
        reach = clamp(((p["f1x"] + p["f2x"]) / 2 - 20) / 10) * (1 - wk) * free     # paws far ahead (stretch, yawn, leap)
        bow = clamp((32 - p["hy"]) / 6) * clamp((19 - p["ry"]) / 4) * clamp(p["bell"]) * free * (1 - wk) * (1 - reach)   # crouched, head low (eating): bends at the hips
        stand = dict(rx=-1.5 - 2 * bow, ry=15.5, rr=13.4, cx=1.5 + lean + 6 * bow, cy=31.5 - 4.5 * bow, cr=11.4,
                     my=22.5 - 1.5 * bow, mr=14.4, hx=4 + lean * 1.3 + 10 * bow - 2 * reach, hy=47 - 15 * bow + 2 * reach)
        p["hp"] += .7 * reach - .3 * bow      # a penguin stretches tall, beak to the sky
        motion = dict(rx=0, ry=p["ry"] - 20.5, rr=0, cx=0, cy=p["cy"] - 21.5, cr=0, my=p["my"] - 19, mr=0,
                      hx=p["hx"] - 20, hy=p["hy"] - 37)
        for n in stand:
            p[n] = lerp(p[n], stand[n] + motion[n] * .3 * (1 - reach), free)
        p["hz"] *= .4
        roll = .14 * math.sin(math.tau * cat.phase) * wk * free         # the waddle
        up = 0.0
    return up, roll


def feet(cat):
    """Height of the feet within the drawing square. In a high jump they move down so that the tail still fits on top."""
    return .64 + .19 * ease(clamp(cat.lift / 34))


def build(cat, b=PLAIN, species="cat"):
    """Returns (24 volumes, head frame, body frame, collar, shadow). All in viewer space, y up."""
    p = dict(cat.p)
    k = kind_of(species)
    fat, hs, ts, thick = b["body"], b["head"], b["tail_length"] * k["tail"], b["tail_width"]
    if fat != 1:                               # a chubbier body rises a little so it does not sink into the ground
        for r, y, w in (("rr", "ry", .6), ("mr", "my", 1), ("cr", "cy", .5)):
            grow = p[r] * (fat - 1) * w
            p[r] += grow
            p[y] += grow * .7
    hop, waddle = _body(cat, p, k)
    yr, yc, yh = cat.yaw_r.x + cat.spin_r, cat.yaw_c.x + cat.spin_c, cat.head_yaw + cat.spin_h + p["hw"]
    ym = (yr + yc) / 2
    cb, sb, cf, sf = math.cos(cat.barrel + waddle), math.sin(cat.barrel + waddle), math.cos(cat.flip), math.sin(cat.flip)
    py, lift, sqy = cat.pivot, cat.lift + hop, 1 + cat.sq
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
    free = 1 - cat.hold.x
    own = free * (1 - cat.curl)               # roll: flippers, wings and webbed feet tuck in like a cat's paws
    for leg, front in (("f1", 1), ("f2", 1), ("b1", 0), ("b2", 0)):
        sg = 1 if leg[1] == "1" else -1
        if front:
            hip = (p["cx"] + 1, p["cy"] - 4, sg * 5.2)
            r0, length = 5.6, 21 * k["leg"]
        else:
            hip = (p["rx"] + 1, p["ry"] - 3, sg * 6)
            r0, length = 7.4, 22 * k["leg"]
        fx, fy, fz = p[leg + "x"], p[leg + "y"] + 3.7, p[leg + "z"]
        if k["upright"]:
            if front:                          # wings at the sides: they hang, flap as it walks, rise to swat
                raise_ = clamp(p[leg + "y"] / 26)
                spread = clamp((p[leg + "x"] - 20) / 10) * (1 - cat.walk.x) * (1 - raise_)     # reaching paws (stretch, leap): wings out and back
                a = .22 + (.3 * abs(math.sin(math.tau * cat.phase)) + .45 * cat.run.x) * cat.walk.x + 2.1 * raise_ + .9 * spread   # out to balance when it hurries
                hip = (p["cx"] - .5, p["cy"] + 3, sg * 9.5)
                tip = (hip[0] - 1 + 5 * raise_ - 7 * spread, hip[1] - 17 * math.cos(a), sg * (9.5 + 17 * math.sin(a)))
                fx, fy, fz = lerp(fx, tip[0], own), lerp(fy, tip[1], own), lerp(fz, tip[2], own)
                r0, length = 4.8, 17
            else:                              # short legs under the belly
                hip = (p["rx"] + 2, p["ry"] - 8, sg * 5)
                dx = _step(cat, 2 if leg == "b1" else 3)[0]          # the steps at full length, so the feet do not slide
                fx = lerp(fx, p["rx"] + 3 + (p[leg + "x"] - dx - LEGS[leg + "x"]) * .35 + dx * lerp(1, .5, cat.run.x), own)
                fz = lerp(fz, sg * 5.5, own)
                fy = lerp(fy, p[leg + "y"] * .6 + 2.2, own)
                r0, length = 3.6, 9
        elif k["fin"]:
            if front:                          # short flippers at the sides of the chest; they rise to swat
                raise_ = clamp(p[leg + "y"] / 26)
                hip = (p["cx"] + 2, p["cy"] - 5, sg * 7)
                fx = lerp(fx, p["cx"] + 5 + 9 * raise_ + (p[leg + "x"] - LEGS[leg + "x"]) * .25, own)
                fy = lerp(fy, 2 + 20 * raise_, own)
                fz = lerp(fz, sg * (14.5 - 3 * raise_), own)
                r0, length = 4.6, 10
            else:                              # the hind flippers lie together behind the hips, like a tail
                hip = (p["rx"] - p["rr"] * .55, p["ry"] - 4, sg * 3.2)
                fx = lerp(fx, p["rx"] - p["rr"] - 7, own)
                fy = lerp(fy, 5 + 2.5 * math.sin(math.tau * cat.phase + 1) * cat.walk.x, own)      # held a little off the ground
                fz = lerp(fz, sg * 2.6, own)
                r0, length = 5.4, 9
        dist = math.sqrt((hip[0] - fx) ** 2 + (hip[1] - fy) ** 2 + (hip[2] - fz) ** 2)
        slack = length - dist                  # a leg never quite locks, so the knee has no sudden corner in its path
        slack = (slack + math.sqrt(slack * slack + 30)) * .25
        knee = ((hip[0] + fx) / 2 + (-.35 if front else .6) * slack, (hip[1] + fy) / 2 + slack * .1,
                (hip[2] + fz) / 2 + sg * slack * .35)
        if front and cat.grip[leg] > .001 and not k["upright"]:      # while hanging, the arms wrap around the cheeks
            w = cat.grip[leg]
            knee = (lerp(knee[0], p["hx"] + 2.5, w), lerp(knee[1], p["hy"] + 3, w), lerp(knee[2], sg * 17.5, w))
        H, K, F = place(*hip), place(*knee), place(fx, fy, fz)
        if k["upright"] and front:             # a wing: flat to its tip, no paw (a speck inside the tip)
            T = place(fx - .5, fy + 1, fz)
            thighs.append((H, r0, K, r0 * .82))
            shins.append((K, r0 * .82, F, 2.2))
            paws.append((T, .5, T, .5))
        elif k["upright"]:                     # webbed feet pointing ahead
            T = place(fx + 5.5, fy - 1.6, fz + sg * 1.2)
            thighs.append((H, r0, K, r0 * .85))
            shins.append((K, r0 * .85, F, 2.6))
            paws.append((F, 2.6, T, 2.1))
        elif k["fin"]:                         # flippers: flat and tapering; the hind pair fans out at the end
            T = place(fx + 4, fy - 1, fz + sg * 4) if front else place(fx - 7, fy + 2, fz + sg * 3)
            thighs.append((H, r0, K, r0 * .85))
            shins.append((K, r0 * .85, F, 3.6 if front else 4.2))
            paws.append((F, 3.4 if front else 4.0, T, 1.9 if front else 2.8))
        else:
            T = place(fx + 2.8 + 3.5 * k["hop"] * (1 - front), fy - .5, fz)      # a rabbit's hind feet are long
            thighs.append((H, r0, K, r0 * .8))
            shins.append((K, r0 * .8, F, 3.7))
            paws.append((F, 3.9, T, 4.0))
    prims += thighs + shins + paws

    # the tail lives in world directions; during a roll it turns with the hips
    root = place(p["rx"] - p["rr"] * .72, p["ry"] + 1.5, 0)
    floor = 3.7 * thick
    pt = root
    bones = [root]
    wag = 0.0
    if k["wag"] and cat.mode != "nap":         # a dog's tail never stops for long
        wag = (.3 + .35 * p["happy"]) * math.sin(cat.t * 13) * own      # (own: not while rolled up)
    # roll: rolled up, the tail lies wrapped around the ball, over its back and down the side that faces the viewer
    curl = cat.curl
    phi = math.atan2(p["ry"] + 1.5 - py, p["rx"] - p["rr"] * .72)       # where the root sits on the ball
    pw = root
    for i in range(TAIL):
        X, Y, Z = cat.tail[i]
        if wag:
            w = wag * (i + 1) / TAIL
            X, Z = X * math.cos(w) - Z * math.sin(w), X * math.sin(w) + Z * math.cos(w)
        if k["upright"]:                       # a penguin's stiff little tail points down behind it, never out like a cat's
            X, Y, Z = _norm([X * .6, lerp(Y, -.9, .75 * own), Z * .6])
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
        if curl > 0:                              # roll: the same segment wrapped round a ball of radius 14.5;
            arc = phi - (i + .5) * SEG * ts * .95 / 14.5      # the tail shown moves between the two, bone by bone
            wx, wy, wz = _norm([math.sin(arc), -math.cos(arc), cat.tail_side.x * max(0.0, .6 - .25 * i)])
            fx, fy, fz = tumble(wx, wy, wz)
            c, s = math.cos(yr), math.sin(yr)
            X, Z = fx * c - fz * s, fx * s + fz * c
            dw = [X, fy * CP - Z * SP, fy * SP + Z * CP]
            pw = [pw[j] + dw[j] * SEG * ts for j in range(3)]
            nx = [lerp(nx[j], pw[j], curl) for j in range(3)]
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

    e, el, ew, rnd = p["ear"], b["ear_length"] * k["ear"], b["ear_width"], b["ear_round"]
    for sg in (1, -1):
        fl = 1.2 * math.sin(cat.t * 1.9 + sg) * .15
        tip = on_head(-.5 + 5 * min(e, 0) * el + fl, 7 + (11.6 + min(e, 0) * 5.5) * el - 2.4 * rnd, sg * (11.4 - e * 2.2 * el))
        base, r0, r1 = on_head(-1, 7, sg * 8.2), 6.6 * ew * hs * min(1, .4 + k["ear"]), (1.5 + 3.6 * rnd) * ew * hs
        if k["droop"]:                         # hanging by the cheeks; they fly back when it runs
            base = on_head(-2, 8.5, sg * 10.5)
            tip = on_head(-3 - 5 * cat.run.x + fl * 4, -4 + 3 * max(e, 0) + 6 * cat.run.x, sg * (16.5 + cat.run.x * 2))
            r0, r1 = 5.0 * ew * hs, 4.6 * ew * hs
        elif curl > 0 and el > 1:              # roll: long ears lie flat along the cheeks instead of sticking out
            fold = on_head(-3, -4 - 3 * el, sg * (12 + el))
            tip = [lerp(tip[j], fold[j], curl * clamp(el - 1)) for j in range(3)]
        if k["hop"] and p["bell"] < 1:         # asleep or flopped, a rabbit lays its long ears flat along its back
            lay = on_head(-4 - 9 * el, 5.5, sg * 9.5)
            tip = [lerp(tip[j], lay[j], 1 - clamp(p["bell"])) for j in range(3)]
        if not k["ear"]:                       # none at all: hidden inside the head
            base = tip = on_head(0, 2, 0)
            r0 = r1 = 1.0
        prims.append((base, r0, tip, r1))
    kn = .4
    bx, by = lerp(p["cx"], p["hx"], kn), lerp(p["cy"], p["hy"], kn)
    # the bell sits in front of and below the neck axis
    ax, ay = p["hx"] - p["cx"], p["hy"] - p["cy"]
    ln = math.hypot(ax, ay) or 1
    bell = place(bx + ay / ln * 11.2 - ax / ln * 2.5, by - ax / ln * 11.2 - ay / ln * 2.5, 0)
    if k["beak"]:                              # the bell's volume becomes a beak; the shader paints it
        prims.append((on_head(9.5, -2.2, 0), 3.4 * hs, on_head(18.5, -3.6 + 2.5 * p["mouth"], 0), .9 * hs))
    else:
        ring = 2.9 * clamp(p["bell"]) * (1 - curl)      # roll: the bell disappears into the ball
        prims.append((bell, ring, bell, ring))

    neck = [lerp(chest[j], head[j], kn) for j in range(3)]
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
