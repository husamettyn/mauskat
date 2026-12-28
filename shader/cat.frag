#version 440
// The cat is one soft surface melted together from round volumes. Rays only travel along z (orthographic).
// The ink line comes from the shortest distance a ray saw while passing a surface, so it appears by itself
// both on the outline and wherever a nearer limb overlaps the body behind it.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float unit;      // size of one pixel in cat units
    float extent;
    float ground;
    mat4 p0; mat4 p1; mat4 p2; mat4 p3; mat4 p4; mat4 p5;
    mat4 p6; mat4 p7; mat4 p8; mat4 p9; mat4 p10; mat4 p11;
    mat4 head; mat4 body;
    vec4 neck; vec4 axis; vec4 shadow;
    vec4 face;       // eye, mouth, happy, wide
    vec4 misc;       // time, dizzy, running, pen
    vec4 fur; vec4 shade; vec4 light; vec4 mark; vec4 collar; vec4 ink; vec4 eyec;
    vec4 shape;      // head, ear length, ear width, tail length
    vec4 pat;        // stripes, spots, mask, socks
    vec4 pat2;       // rings, tail tip (0 none, 1 mark, 2 belly), melt, samples
    vec4 pat3;       // patches, crown, points, pixel art (1: hard edges, flat tones, steady line)
    vec4 patch2; vec4 eye2;      // second patch colour, colour of the other eye
    vec4 kind;       // other animals: muzzle length, beak, whiskers, plain ears (hanging or tiny: no pink inside; 0 0 1 0 for a cat)
    vec4 horn;       // colour of a beak and webbed feet
};

vec4 A[24];
vec4 B[24];
vec4 T[12];            // points of the tail curve: position, radius
vec4 tailBall;         // sphere around the tail, so far points skip the curve
// Shared by the samples of one pixel: where their rays may start, and the pen width of the last line found.
float gStart = 58.0, gEdgeZ = 1e3, gPen = 0.0;
// Pixel art: every texel takes one colour, so edges are cut hard instead of blended over a pixel.
bool gPx = false;

float cone(vec3 p, int i) {
    vec3 pa = p - A[i].xyz, ba = B[i].xyz - A[i].xyz;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-4), 0.0, 1.0);
    return length(pa - ba * h) - mix(A[i].w, B[i].w, h);
}
float smin(float a, float b, float k) {
    k *= pat2.z;                       // at 0 every volume stands alone
    if (k < 0.01) return min(a, b);
    float h = max(k - abs(a - b), 0.0) / k;
    return min(a, b) - h * h * h * k * (1.0 / 6.0);
}
float ellipsoid(vec3 p, vec3 r) {
    float k0 = length(p / r), k1 = length(p / (r * r));
    return k0 < 0.02 ? -min(r.x, r.y) : k0 * (k0 - 1.0) / k1;
}
vec3 toHead(vec3 p) { vec3 d = p - head[3].xyz; return vec3(dot(d, head[0].xyz), dot(d, head[1].xyz), dot(d, head[2].xyz)) / shape.x; }

float dTrunk(vec3 p) { return smin(smin(cone(p, 0), cone(p, 1), 9.0), cone(p, 2), 7.0); }
float dSkull(vec3 p) {
    vec3 q = toHead(p);
    float d = ellipsoid(q, vec3(12.6, 12.0, 15.0));
    d = smin(d, ellipsoid(q - vec3(3.0, -4.0, 0.0), vec3(11.0, 8.0, 14.4)), 5.0);
    vec3 m = q - vec3(10.2, -4.2, 0.0);
    m.z = abs(m.z) - 2.6;
    d = smin(d, ellipsoid(m, vec3(4.0, 3.5, 4.0)), 3.0);
    if (kind.x > 0.01) {                       // a muzzle: dog, fox, sea lion
        float L = 10.0 * kind.x;
        d = smin(d, ellipsoid(q - vec3(9.0 + L * 0.5, -4.6, 0.0), vec3(4.5 + L * 0.5, 4.3, 5.0)), 4.0);
    }
    return d * shape.x;
}
// The ears taper strongly, where the cheap cone above leaves a visible kink at the tip. This one is smooth there.
float roundCone(vec3 p, vec4 a, vec4 b) {
    vec3 ba = b.xyz - a.xyz, pa = p - a.xyz;
    float l2 = max(dot(ba, ba), 1e-3), rr = a.w - b.w, a2 = max(l2 - rr * rr, 1e-3);
    float y = dot(pa, ba), z = y - l2;
    vec3 x = pa * l2 - ba * y;
    float x2 = dot(x, x), y2 = y * y * l2, z2 = z * z * l2, k = sign(rr) * rr * rr * x2;
    if (sign(z) * a2 * z2 > k) return sqrt(x2 + z2) / l2 - b.w;
    if (sign(y) * a2 * y2 < k) return sqrt(x2 + y2) / l2 - a.w;
    return (sqrt(x2 * a2 / l2) + y * rr) / l2 - a.w;
}

float dEars(vec3 p) { return min(roundCone(p, A[21], B[21]), roundCone(p, A[22], B[22])); }

// Tail: (distance, 0..1 from root to tip). Nearest place on the polyline first, then the smooth curve there.
vec2 tailAt(vec3 p) {
    float far = length(p - tailBall.xyz) - tailBall.w;
    if (far > 7.0) return vec2(far, 0.5);
    float best = 1e9, h = 0.0;
    vec4 a = T[0], b = T[0], c = T[1], d = T[2];
    float s = 0.0;
    for (int i = 0; i < 11; i++) {
        vec3 pa = p - T[i].xyz, ba = T[i + 1].xyz - T[i].xyz;
        float u = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-4), 0.0, 1.0);
        vec3 e = pa - ba * u;
        float q = dot(e, e);
        if (q < best) {
            best = q; h = u; s = float(i) + u;
            a = T[max(i - 1, 0)]; b = T[i]; c = T[i + 1]; d = T[min(i + 2, 11)];
        }
    }
    vec4 k = h < 0.5 ? b : c, m0 = h < 0.5 ? 0.5 * (a + b) : 0.5 * (b + c), m1 = h < 0.5 ? 0.5 * (b + c) : 0.5 * (c + d);
    float t = h < 0.5 ? h + 0.5 : h - 0.5;
    vec4 at = mix(mix(m0, k, t), mix(k, m1, t), t);
    return vec2(length(p - at.xyz) - at.w, s / 11.0);
}
// Distances to the separate parts, left behind by the last map() call; material() reads them.
float gTrunk, gSkull, gEars, gTail, gAlong, gLeg, gPaw;

// map() is called from a single place in the whole shader. The Windows compiler expands every call in full,
// so each extra call site costs seconds before the cat first appears.
float map(vec3 p) {
    gTrunk = dTrunk(p);
    vec2 tl = tailAt(p);
    gTail = tl.x; gAlong = tl.y;
    float d = smin(gTrunk, tl.x, mix(6.0, 0.7, smoothstep(0.02, 0.2, tl.y)));     // melts at the root only, then stands apart
    gLeg = 1e3; gPaw = 1e3;
    float fore = 1e3, hind = 1e3;
    for (int i = 0; i < 4; i++) {
        float a = cone(p, 3 + i), b = cone(p, 7 + i), c = cone(p, 11 + i);
        float l = smin(smin(a, b, 4.0), c, 2.5);
        gLeg = min(gLeg, min(a, b)); gPaw = min(gPaw, c);
        if (i < 2) fore = min(fore, l); else hind = min(hind, l);
    }
    d = smin(d, hind, 6.0);
    d = smin(d, fore, 4.5);
    gSkull = dSkull(p); gEars = dEars(p);
    d = smin(d, smin(gSkull, gEars, 2.6), 2.2);
    if (A[23].w > 0.1) d = min(d, cone(p, 23));
    return d;
}
float band(float d, float w) { return gPx ? step(d, w) : 1.0 - smoothstep(w - unit * 0.6, w + unit * 0.6, d); }
float seg(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a, ba = b - a;
    return length(pa - ba * clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0));
}

// Pen width: thin on the lit side, thick below and behind, slowly breathing over time.
float penWidth(vec2 n, vec3 p) {
    if (gPx) return misc.w;                  // a breathing line would make its pixels blink
    float dir = 0.5 - 0.5 * dot(n, normalize(vec2(-0.45, 0.9)));
    float a = atan(n.y, n.x);
    float live = 0.5 * sin(a * 2.0 + misc.x * 1.1) + 0.3 * sin(a * 3.0 - misc.x * 0.8) + 0.2 * sin(p.x * 0.16 + p.y * 0.12 + misc.x * 0.6);
    return misc.w * (0.6 + 1.0 * dir * dir + 0.3 * live) * (1.0 - 0.22 * misc.z);
}

// Big irregular patches of two colours, as on a calico. The field is the difference between the two nearest of a few centres.
vec3 patches(vec3 v, vec3 c, float amount) {
    vec3 w = v + 1.6 * vec3(sin(v.y * 0.42 + 1.0), sin(v.z * 0.38 + 2.0), sin(v.x * 0.45));
    float one = min(length((w - vec3(-9.0, 7.0, 7.0)) / vec3(1.0, 1.1, 1.0)) - 8.0, length(w - vec3(9.0, 5.0, -9.0)) - 7.0);
    float two = min(length(w - vec3(4.0, 9.0, 8.0)) - 6.0, length(w - vec3(-12.0, 6.0, -8.0)) - 7.4);
    c = mix(c, mark.rgb, band(one + 7.0 * (1.0 - amount), 0.0));
    return mix(c, patch2.rgb, band(two + 7.0 * (1.0 - amount), 0.0));
}

vec3 paintFace(vec3 q, vec3 c) {
    float front = smoothstep(1.5, 4.0, q.x);
    float L = 10.0 * kind.x, snout = step(0.01, kind.x);
    float tip = mix(front, smoothstep(9.5 + L, 12.0 + L, q.x), snout) * (1.0 - kind.y);      // nose and mouth sit on the tip
    float hl = head[2].x;                         // keep the glint on the same side of the screen
    // forehead stripes
    for (int i = -1; i <= 1; i++) {
        float z = float(i) * 4.0;
        float w = 1.15 * smoothstep(4.2, 9.0, q.y) * (1.0 - smoothstep(10.5, 13.0, q.y + abs(float(i)) * 1.2));
        c = mix(c, mark.rgb, band(abs(q.z - z * (0.75 + q.y * 0.03)), w) * step(0.05, w) * pat.x * smoothstep(-6.0, -3.0, q.x));
    }
    // patches over one eye each, or the two halves of a Van cat's cap
    if (pat3.x > 0.01) {
        float lump = 0.9 * sin(q.y * 0.7 + q.z * 0.5) + 0.7 * sin(q.x * 0.6 - q.z * 0.4);
        c = mix(c, mark.rgb, band(length((q - vec3(2.0, 8.5, 8.5)) / vec3(1.35, 1.0, 1.0)) - 9.2 * pat3.x + lump, 0.0));
        c = mix(c, patch2.rgb, band(length((q - vec3(-3.0, 9.5, -8.5)) / vec3(1.35, 1.0, 1.0)) - 8.4 * pat3.x + lump, 0.0));
    }
    if (pat3.y > 0.01) {
        float cap = 5.4 - q.y + 0.16 * q.x + 0.5 * sin(abs(q.z) * 0.9) + 9.0 * (1.0 - pat3.y);
        c = mix(c, mark.rgb, band(max(cap, 1.7 - abs(q.z)), 0.0));
    }
    // mask: a light face that narrows from the cheeks to the forehead
    if (pat.z > 0.01) {
        float cut = 2.2 + 3.0 * smoothstep(4.0, 12.0, abs(q.z)) - 9.0 * (1.0 - pat.z);
        float mk = max(q.y - cut, 4.0 - abs(q.z) - max(1.0 - q.y, 0.0) * 1.6);
        c = mix(c, light.rgb, band(mk, 0.0) * smoothstep(-1.0, 1.5, q.x));
    }
    // muzzle
    float mz = length((vec2(abs(q.z) - 2.4, q.y + 4.9)) / vec2(5.0, 4.3)) - 1.0;
    c = mix(c, light.rgb, band(mz * 4.2, 0.0) * front);
    // points: the dark face of a Siamese, softest at the edge
    if (pat3.z > 0.01) {
        float pt = length((q - vec3(12.0, -2.6, 0.0)) / vec3(1.5, 1.0, 1.0));
        c = mix(c, mark.rgb, (1.0 - smoothstep(5.0, 11.5, pt)) * 0.92 * pat3.z * smoothstep(-1.0, 3.0, q.x));
    }
    // cheeks: a blush, which nobody sees on dark fur
    float bl = length(vec2(abs(q.z) - 10.2, (q.y + 4.0) * 1.5));
    c = mix(c, vec3(0.94, 0.47, 0.41), (1.0 - smoothstep(1.4, 3.4, bl)) * 0.5 * front * smoothstep(0.2, 0.55, dot(c, vec3(0.3, 0.59, 0.11))));
    // eyes
    vec2 e = vec2(abs(q.z) - 6.6, q.y - 0.4);
    float sgn = q.z < 0.0 ? -1.0 : 1.0;
    if (misc.y > 0.01) {
        float r = length(e), a = atan(e.y, e.x * sgn);
        float sp = abs(fract((r * 0.62 - (a + misc.x * 8.0) / 6.2832)) - 0.5) / 0.62;
        c = mix(c, ink.rgb, band(0.8 - sp, 0.25) * band(r, 3.6) * front * misc.y);
    }
    float open = face.x;
    vec2 er = vec2(2.75, 3.75 * max(open, 0.08)) * (1.0 + face.w * 0.25);
    if (gPx) er = max(er * 1.15, vec2(0.75 * unit) * step(0.2, open));     // at least one whole pixel
    float ed = (length(e / er) - 1.0) * min(er.x, er.y);
    float eyeA = band(ed, 0.0) * smoothstep(0.12, 0.34, open);
    if (gPx) {                                     // a dark eye with its colour at the bottom, the way sprites draw it
        vec3 iris = q.z < 0.0 ? eye2.rgb : eyec.rgb;
        c = mix(c, e.y < -0.35 * er.y ? iris : ink.rgb, step(0.2, open) * band(ed, 0.0) * front * (1.0 - misc.y));
        eyeA = 0.0;
    }
    vec3 iris = q.z < 0.0 ? eye2.rgb : eyec.rgb;
    iris = mix(iris, min(iris * 1.25 + 0.06, vec3(1.0)), smoothstep(0.5, -2.6, e.y) * step(0.3, max(iris.r, max(iris.g, iris.b))));       // light gathers at the bottom
    if (kind.y > 0.5) c = mix(c, light.rgb, band(abs(length(e / er) - 1.32) * min(er.x, er.y), 0.75) * front);   // a bird's eye ring
    vec3 ec = mix(ink.rgb, iris, band(length(e / er) * 3.0, 2.52));
    ec = mix(ec, ink.rgb, band(length((e + vec2(0.0, -0.25)) / (er * vec2(0.5 + face.w * 0.14, 0.64))) * 2.0 - 2.0, 0.0));                    // wide, friendly pupils
    vec2 g = vec2(e.x * sgn - hl * 0.95, e.y - 1.35 * open);
    ec = mix(ec, vec3(1.0), band(length(g), 1.15));
    ec = mix(ec, vec3(1.0), band(length(g + vec2(hl * 1.9, 2.5 * open)), 0.5) * 0.8);
    c = mix(c, ec, eyeA * front * (1.0 - misc.y));
    // closed eye: curves up when happy, down in a blink
    float bow = mix(-0.11, 0.17, face.z);
    float ld = abs(e.y + bow * e.x * e.x - bow * 4.0) - (gPx ? 0.55 * unit : 0.62 - 0.06 * abs(e.x));
    float la = band(ld, 0.0) * band(abs(e.x), 2.9) * (1.0 - smoothstep(0.12, 0.34, open));
    c = mix(c, ink.rgb, la * front * (1.0 - misc.y));
    // mouth and nose
    float mo = face.y;
    vec2 m = vec2(q.z, q.y + 5.9 + 1.2 * snout);
    vec2 mr = vec2(2.0 + mo * 1.2, 0.3 + mo * 3.6);
    float md = (length((m + vec2(0.0, mo * 2.4)) / mr) - 1.0) * min(mr.x, mr.y);
    float ma = band(md, 0.0) * smoothstep(0.06, 0.2, mo);
    vec3 mc = mix(vec3(0.46, 0.16, 0.17), vec3(0.94, 0.55, 0.52), band(length((m + vec2(0.0, mo * 4.4)) / vec2(1.0, 0.8)) - 1.7, 0.0));
    c = mix(c, mc, ma * tip);
    float sm = abs(length(vec2(abs(q.z) - 1.75, min(q.y + 5.7, 0.0))) - 1.7) - 0.36;
    if (!gPx) c = mix(c, ink.rgb, band(sm, 0.0) * step(q.y, -5.4) * (1.0 - smoothstep(0.06, 0.25, mo)) * tip);
    float nr = 1.75 + 0.9 * snout;
    float nd = length(vec2(q.z, (q.y + 3.4 - 1.4 * snout) * 1.45 + abs(q.z) * 0.35)) - (gPx ? max(nr, 0.75 * unit) : nr);
    vec3 nose = mix(vec3(0.83, 0.35, 0.34), ink.rgb * 1.1, step(0.3, kind.x));                 // pink on cats and rabbits, dark on dogs
    c = mix(c, nose, band(nd, 0.0) * tip);
    return c;
}

vec3 material(vec3 p, vec3 n) {
    float trunk = gTrunk, skull = gSkull, ears = gEars, tail = gTail, leg = gLeg, paw = gPaw;
    if (A[23].w > 0.1 && cone(p, 23) < 0.12) {
        if (kind.y > 0.5) return mix(horn.rgb, horn.rgb * 0.78, smoothstep(0.1, -0.4, n.y));     // the beak
        vec3 c = mix(vec3(0.97, 0.79, 0.28), vec3(0.85, 0.6, 0.16), smoothstep(0.1, -0.3, n.y));
        return mix(c, ink.rgb, band(length(p.xy - A[23].xy + vec2(0.0, 1.0)), 0.7));
    }
    vec3 nb = vec3(dot(n, body[0].xyz), dot(n, body[1].xyz), dot(n, body[2].xyz));
    vec3 pb = p - body[3].xyz;
    pb = vec3(dot(pb, body[0].xyz), dot(pb, body[1].xyz), dot(pb, body[2].xyz));
    float headish = smoothstep(-1.0, 1.0, trunk - min(skull, ears));
    vec3 c = fur.rgb;

    // belly and chest
    float belly = smoothstep(0.34, 0.46, -nb.y + max(nb.x, 0.0) * 0.6 - max(-nb.x, 0.0) * 0.9);
    belly *= (1.0 - headish) * smoothstep(-2.6, 0.4, min(leg, tail) - trunk);
    c = mix(c, light.rgb, belly);
    // back stripes
    float up = smoothstep(0.05, 0.8, nb.y);
    for (int i = 0; i < 4; i++) {
        float x = -13.0 + float(i) * 6.4 + 1.5 * (1.0 - nb.y);
        c = mix(c, mark.rgb, band(abs(pb.x - x), gPx ? max(1.5 * up, 0.55 * unit) : 1.5 * up) * step(0.08, up) * pat.x * (1.0 - headish) * smoothstep(-0.5, 1.0, min(leg, tail) - trunk));
    }
    // spots scattered in body coordinates
    if (pat.y > 0.01) {
        for (int i = 0; i < 9; i++) {
            float k = float(i);
            float a = sin(k * 4.1) * 1.75;                     // from the back to the sides, never on the belly
            vec2 skin = normalize(pb.yz + 1e-4) * 12.0;
            vec3 v = vec3(pb.x + 15.0 - 29.0 * fract(k * 7.3 / 29.0), skin - 12.0 * vec2(cos(a), sin(a)));
            float sp = length(v) - (3.3 + 1.0 * sin(k * 3.7)) * pat.y;
            c = mix(c, mark.rgb, band(sp, 0.0) * (1.0 - headish) * smoothstep(-0.5, 1.0, min(leg, tail) - trunk));
        }
    }
    if (pat3.x > 0.01) c = mix(c, patches(pb, c, pat3.x), (1.0 - headish) * (1.0 - belly) * smoothstep(-0.5, 1.0, min(leg, tail) - trunk));
    // tail rings and tip
    if (tail < trunk && tail < leg && tail < skull) {
        float len = 47.0 * shape.w;
        c = mix(c, mark.rgb, max(band((0.16 - gAlong) * len, 0.0) * step(0.5, pat3.y), smoothstep(0.02, 0.4, gAlong) * pat3.z));      // Van and Siamese tails
        if (pat3.x > 0.01) c = mix(c, gAlong < 0.5 ? patch2.rgb : mark.rgb, band((0.26 - gAlong) * len, 0.0));
        float ring = band(abs(gAlong - 0.6) * len, 1.5) + band(abs(gAlong - 0.42) * len, 1.4);
        c = mix(c, mark.rgb, clamp(ring, 0.0, 1.0) * pat2.x);
        c = mix(c, pat2.y > 1.5 ? light.rgb : mark.rgb, band((0.76 - gAlong) * len, 0.0) * step(0.5, pat2.y));
    }
    // points on the legs, then socks
    c = mix(c, mark.rgb, smoothstep(5.0, 0.5, paw) * step(min(leg, paw), min(trunk, min(skull, tail)) + 0.6) * 0.92 * pat3.z);
    c = mix(c, light.rgb, smoothstep(0.5, -0.1, paw - 0.05) * step(paw, min(trunk, min(skull, tail)) + 0.6) * pat.w);
    c = mix(c, horn.rgb, smoothstep(0.5, -0.1, paw - 0.05) * step(paw, min(trunk, min(skull, tail)) + 0.6) * kind.y);   // webbed feet

    // collar
    vec3 nk = p - neck.xyz;
    float along = dot(nk, axis.xyz);
    float near = 1.0 - smoothstep(13.5, 15.5, length(nk));
    float strap = near * smoothstep(-0.4, 0.6, min(min(ears, skull), min(leg, tail)) - trunk + 0.9) * (1.0 - kind.y);
    c = mix(c, ink.rgb, band(abs(along + 1.4), 2.65) * strap);
    c = mix(c, collar.rgb, band(abs(along + 1.4), 1.95) * strap);

    if (headish > 0.01) {
        vec3 q = toHead(p);
        vec3 lug = q.z > 0.0 ? mark.rgb : patch2.rgb;              // ears take the colour of the cap, patch or points they stand on
        vec3 h = ears < skull - 0.3 ? mix(c, pat3.x > 0.01 ? lug : mark.rgb, max(step(0.35, pat3.x), max(step(0.5, pat3.y), pat3.z)))
                                    : paintFace(q, fur.rgb);
        vec3 nh = vec3(dot(n, head[0].xyz), dot(n, head[1].xyz), dot(n, head[2].xyz));
        float et = (q.y - 7.0) / (11.6 * shape.y);                 // 0..1 along the ear
        float lat = abs(abs(q.z) - 8.2 - et * 3.1);
        float inner = smoothstep(0.1, 0.4, nh.x) * smoothstep(-2.0, -0.5, q.x) * smoothstep(9.6, 10.6, q.y)
                    * band(lat, 3.0 * shape.z * clamp((0.98 - et) / 0.73, 0.0, 1.0));
        if (kind.w > 0.5) h = mix(h, mark.rgb, step(ears, skull - 0.3) * step(0.0, -kind.y));     // a dog's ears are darker
        h = mix(h, vec3(0.93, 0.6, 0.56), inner * 0.9 * (1.0 - kind.w));
        c = mix(c, h, headish);
    }
    return c;
}

vec4 over(vec4 top, vec4 under) { return top + under * (1.0 - top.a); }

// Rough screen distance to the body: empty pixels never march a ray.
float footprint(vec2 s) {
    float d = length(s - head[3].xy) - (17.5 + 11.0 * kind.x + 9.0 * kind.y) * shape.x;
    for (int i = 0; i < 24; i++) {
        vec2 pa = s - A[i].xy, ba = B[i].xy - A[i].xy;
        float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-4), 0.0, 1.0);
        d = min(d, length(pa - ba * h) - max(A[i].w, B[i].w));
    }
    for (int i = 1; i < 10; i += 2) {              // tail pieces between the point pairs
        vec2 pa = s - T[i].xy, ba = T[i + 1].xy - T[i].xy;
        float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-4), 0.0, 1.0);
        d = min(d, length(pa - ba * h) - max(T[i].w, T[i + 1].w));
    }
    return d;
}

// One loop, six jobs: (first sample only) march the pixel centre while no sample can be near anything, march the ray,
// sharpen the closest near miss, take its direction, take the normal, then look at the surface point itself.
vec4 trace(vec2 s, vec2 centre, bool empty, bool first) {
    const int MARCH = 0, NEAR = 1, EDGE = 2, NORMAL = 3, PAINT = 4, AHEAD = 5;
    float z = first ? 58.0 : gStart, prev = 1e3, prevZ = z;
    float near = 1e3, nearZ = 0.0, inkA = 0.0, h = 0.0;
    bool hit = false;
    float limit = misc.w * 2.0 + unit;
    float spread = 0.4 * unit + limit + 1.0;    // no sample of this pixel can find anything closer than this
    int job = first ? AHEAD : MARCH, k = 0, steps = 0;
    vec3 n = vec3(0.0);
    vec4 col = vec4(0.0);
    for (int i = 0; i < 140 && !empty; i++) {
        vec3 e = vec3(0.0), p = vec3(s, z);
        if (job == AHEAD) p.xy = centre;
        else if (job == NEAR) p.z = nearZ + ((k & 1) == 0 ? h : -h);
        else if (job == EDGE) { e.xy = k < 2 ? vec2(k == 0 ? 1.0 : -1.0, 0.0) : vec2(0.0, k == 2 ? 1.0 : -1.0); p = vec3(s, nearZ) + 0.2 * e; }
        else if (job == NORMAL) { e = 0.5773 * (2.0 * vec3(float(((k + 3) >> 1) & 1), float((k >> 1) & 1), float(k & 1)) - 1.0); p += 0.2 * e; }
        float d = map(p);
        bool done = false;
        if (job == AHEAD) {
            // one ray down the pixel centre for all samples, as long as none of them can be near anything
            if (d < spread) { job = MARCH; prevZ = z; gStart = z; }
            else { z -= (d - spread + 1.0) * 0.9; if (z < -58.0) { gStart = -1e3; break; } }
        } else if (job == MARCH) {
            if (d < 0.02) { hit = true; done = true; }
            else {
                if (d > prev && prev < limit && prevZ < 57.0 && prev < near) { near = prev; nearZ = prevZ; }
                prev = d; prevZ = z;
                z -= max(d * 0.9, 0.05);
                done = z < -58.0 || ++steps > 108;
            }
            if (done) {
                job = near < limit ? NEAR : hit ? NORMAL : -1;
                h = max(near * 0.9, 0.3);                    // without sharpening, the line edge would shimmer in steps
            }
        } else if (job == NEAR) {
            if (d < near) { nearZ = p.z; near = d; }
            if ((k & 1) == 1) h *= 0.5;
            if (++k == 8) { job = EDGE; k = abs(nearZ - gEdgeZ) < 1.0 ? 3 : 0; }     // a neighbouring sample measured this line
        } else if (job == EDGE) {
            n += e * d;
            if (++k == 4) {
                if (abs(nearZ - gEdgeZ) >= 1.0) { gPen = penWidth(n.xy / max(length(n.xy), 1e-4), vec3(s, nearZ)); gEdgeZ = nearZ; }
                float w = gPen;
                if (hit) w *= 0.8 * smoothstep(1.2, 7.0, nearZ - z);     // the line thins out where a limb melts into the body
                inkA = gPx ? step(near, w) * float(hit) : (1.0 - smoothstep(w - unit * 0.75, w + unit * 0.75, near)) * smoothstep(0.0, unit, w);
                job = hit ? NORMAL : -1; k = 0; n = vec3(0.0);
            }
        } else if (job == NORMAL) {
            n += e * d;
            if (++k == 4) { n = normalize(n); job = PAINT; }
        } else {
            vec3 c = material(p, n);
            float l = dot(n, normalize(vec3(-0.42, 0.8, 0.45)));
            vec3 dark = c * (shade.rgb / max(fur.rgb, vec3(0.05)));
            if (gPx) {                            // three flat tones, like a hand-picked palette
                vec3 mid = mix(dark, c, 0.55);
                c = l < -0.3 ? dark : l < -0.02 ? mid : l > 0.78 ? min(c * 1.07 + 0.02, vec3(1.0)) : c;
            } else {
                c = mix(dark, c, smoothstep(-0.32, 0.02, l));
                c = mix(c, min(c * 1.07 + 0.02, vec3(1.0)), smoothstep(0.72, 0.9, l) * 0.8);
            }
            col = vec4(c, 1.0);
            break;
        }
        if (job < 0) break;
    }
    col = over(vec4(ink.rgb, 1.0) * inkA, col);

    // whiskers
    float wl = 10.0 * kind.x * 0.85;            // on a muzzle they start further forward
    for (int k = 0; k < 4 && !gPx && kind.z > 0.01; k++) {       // whiskers thinner than a pixel would only flicker
        float sd = k < 2 ? 1.0 : -1.0, r = float(k & 1);
        vec3 a = head[3].xyz + (head[0].xyz * (9.5 + wl) + head[1].xyz * (-4.0 - r * 1.8) + head[2].xyz * sd * 7.6) * shape.x;
        float sway = sin(misc.x * 2.0 + float(k)) * 0.5;
        vec3 b = head[3].xyz + (head[0].xyz * (8.0 + wl) + head[1].xyz * (-2.6 - r * 4.2 + sway) + head[2].xyz * sd * (7.6 + 12.4 * kind.z)) * shape.x;
        float vis = smoothstep(-0.25, 0.25, head[0].z + sd * head[2].z * 0.55);
        float h = clamp(dot(s - a.xy, b.xy - a.xy) / max(dot(b.xy - a.xy, b.xy - a.xy), 1e-3), 0.0, 1.0);
        float d = length(s - a.xy - (b.xy - a.xy) * h - vec2(0.0, sin(h * 3.14) * 0.6));
        col = over(vec4(ink.rgb, 1.0) * band(d, 0.42 * (1.0 - h * 0.75)) * 0.75 * vis, col);
    }
    // shadow
    vec2 g = (s - vec2(shadow.x, shadow.y)) / vec2(shadow.z, shadow.z * 0.34);
    float sh = (gPx ? step(length(g), 0.82) : 1.0 - smoothstep(0.55, 1.05, length(g))) * 0.2 * shadow.w;
    return over(col, vec4(vec3(0.07, 0.04, 0.03) * sh, sh));
}

void main() {
    A[0] = p0[0]; B[0] = p0[1]; A[1] = p0[2]; B[1] = p0[3];
    A[2] = p1[0]; B[2] = p1[1]; A[3] = p1[2]; B[3] = p1[3];
    A[4] = p2[0]; B[4] = p2[1]; A[5] = p2[2]; B[5] = p2[3];
    A[6] = p3[0]; B[6] = p3[1]; A[7] = p3[2]; B[7] = p3[3];
    A[8] = p4[0]; B[8] = p4[1]; A[9] = p4[2]; B[9] = p4[3];
    A[10] = p5[0]; B[10] = p5[1]; A[11] = p5[2]; B[11] = p5[3];
    A[12] = p6[0]; B[12] = p6[1]; A[13] = p6[2]; B[13] = p6[3];
    A[14] = p7[0]; B[14] = p7[1]; A[15] = p7[2]; B[15] = p7[3];
    A[16] = p8[0]; B[16] = p8[1]; A[17] = p8[2]; B[17] = p8[3];
    A[18] = p9[0]; B[18] = p9[1]; A[19] = p9[2]; B[19] = p9[3];
    A[20] = p10[0]; B[20] = p10[1]; A[21] = p10[2]; B[21] = p10[3];
    A[22] = p11[0]; B[22] = p11[1]; A[23] = p11[2]; B[23] = p11[3];
    T[0] = A[15]; T[1] = B[15]; T[2] = A[16]; T[3] = B[16]; T[4] = A[17]; T[5] = B[17];
    T[6] = A[18]; T[7] = B[18]; T[8] = A[19]; T[9] = B[19]; T[10] = A[20]; T[11] = B[20];
    vec3 lo = T[0].xyz, hi = T[0].xyz;
    for (int i = 1; i < 12; i++) { lo = min(lo, T[i].xyz); hi = max(hi, T[i].xyz); }
    tailBall = vec4(0.5 * (lo + hi), 0.0);
    for (int i = 0; i < 12; i++) tailBall.w = max(tailBall.w, length(T[i].xyz - tailBall.xyz) + T[i].w);
    gPx = pat3.w > 0.5;
    vec2 s = vec2(qt_TexCoord0.x - 0.5, ground - qt_TexCoord0.y) * 2.0 * extent;
    bool empty = footprint(s) > misc.w * 2.0 + 5.0;
    vec4 c = vec4(0.0);
    for (int i = 0; i < 4; i++) {                   // four samples on a rotated grid
        vec2 o = i == 0 ? vec2(0.125, 0.375) : i == 1 ? vec2(-0.375, 0.125) : i == 2 ? vec2(0.375, -0.125) : vec2(-0.125, -0.375);
        if (pat2.w < 2.0) o = vec2(0.0);
        else if (pat2.w < 3.0 && i == 1) o = -o;                  // two samples: opposite corners
        c += trace(s + unit * o, s, empty || gStart < -100.0, i == 0);
        if (float(i) + 1.5 > pat2.w) break;                       // fewer samples on weak graphics cards
    }
    fragColor = c / clamp(pat2.w, 1.0, 4.0) * qt_Opacity;
}
