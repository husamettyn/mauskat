/* The Mauskat site: the real engine (engine.js is transpiled from Python) and the real shader (WebGL 2). */
(() => {
'use strict';
const {Cat, Home, Yarn, furnish, layers, clamp, lerp, ease, build, feet, kind_of} = Engine, {characters, limits, natural, repo, shader} = DATA;
const EXT = 78, PEN = 1.55, INK = '#3b2620', TAU = 2 * Math.PI;
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const el = (tag, props = {}) => Object.assign(document.createElement(tag), props);
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
const light = h => { const [r, g, b] = rgb(h).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
const contrast = (a, b) => { const [x, y] = [light(a), light(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
const textOn = (bg, soft) => contrast(bg, soft) >= Math.max(4.5, contrast(bg, '#2b1a15')) ? soft : contrast(bg, '#2b1a15') >= contrast(bg, '#ffffff') ? '#2b1a15' : '#ffffff';

/* -- painter: one WebGL canvas, copied into whichever 2D canvas needs a cat ---------------- */
let quality = 1;
// Pixel art, as in the desktop app: CELLS art pixels across, one colour each, a one-pixel outline around the cat.
const CELLS = 52;
let pixelArt = false;
try { pixelArt = localStorage.getItem('mauskat-pixel') === '1'; } catch (e) { /* private mode */ }
class Painter {
  constructor() {
    this.c = el('canvas');
    this.c.width = this.c.height = 512;
    const gl = this.gl = this.c.getContext('webgl2', {alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'high-performance'});
    this.ready = false;
    if (!gl) return;
    const vert = '#version 300 es\nout vec2 qt_TexCoord0;\nvoid main() { vec2 p = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0); qt_TexCoord0 = vec2(p.x + 1.0, 1.0 - p.y) * 0.5; gl_Position = vec4(p, 0.0, 1.0); }';
    const p = this.p = gl.createProgram();
    for (const [t, s] of [[gl.VERTEX_SHADER, vert], [gl.FRAGMENT_SHADER, shader]]) { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); gl.attachShader(p, o); }
    gl.linkProgram(p);
    this.par = gl.getExtension('KHR_parallel_shader_compile');
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    // Without a graphics card the browser draws on the CPU: one sample per pixel and a small picture from the start.
    this.soft = /swiftshader|llvmpipe|basic render|software/i.test(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : '');
    if (this.soft) quality = .5;
  }
  /* Compiling takes a second or two on some graphics cards; wait without freezing the page. */
  wait() {
    const {gl, p} = this;
    if (this.ready || !gl) return this.ready;
    if (this.par && !gl.getProgramParameter(p, this.par.COMPLETION_STATUS_KHR)) return false;
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) { console.error(gl.getProgramInfoLog(p), gl.getAttachedShaders(p).map(s => gl.getShaderInfoLog(s)).join('\n')); this.gl = null; return false; }
    gl.useProgram(p);
    this.u = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; this.u[n] = gl.getUniformLocation(p, n); }
    return this.ready = true;
  }
  draw(ctx, cat, who, px, samples = quality < .6 ? 1 : 4) {
    if (!this.wait()) return false;
    const {gl, u, c} = this, crisp = pixelArt;
    const cv = ctx.canvas, look = crisp ? 'pixelated' : '';
    if (crisp && cv !== canvas) fit(cv); else if (!crisp) unfit(cv);
    if (cv.style.imageRendering !== look) cv.style.imageRendering = look;
    if (crisp) { px = CELLS; samples = 1; }
    px = Math.round(px);
    if (c.width < px) c.width = c.height = px;
    gl.viewport(0, 0, px, px);
    const g = build(cat, who.shape, who.species || 'cat'), P = cat.p, r = who.colors, b = who.shape, d = who.pattern, K = kind_of(who.species || 'cat');
    const m4 = (n, v) => gl.uniformMatrix4fv(u[n], false, v), v4 = (n, ...v) => gl.uniform4f(u[n], ...v);
    for (let i = 0; i < 12; i++) { const [a, ra, e, re] = g.prims[2 * i], [f, rf, h, rh] = g.prims[2 * i + 1]; m4('p' + i, [...a, ra, ...e, re, ...f, rf, ...h, rh]); }
    for (const n of ['head', 'body']) { const [f, up, s, o] = g[n]; m4(n, [...f, 0, ...up, 0, ...s, 0, ...o, 1]); }
    v4('neck', ...g.neck, 0); v4('axis', ...g.axis, 0); v4('shadow', ...g.shadow);
    v4('face', P.eye, P.mouth, P.happy, P.wide);
    v4('misc', cat.t % 1000, cat.dizzy.x, cat.run.x, crisp ? .8 * 2 * EXT / px : PEN * clamp(170 / px, 1, 1.5));
    gl.uniform1f(u.unit, 2 * EXT / px); gl.uniform1f(u.extent, EXT); gl.uniform1f(u.ground, feet(cat));
    for (const [n, k] of [['fur', 'fur'], ['shade', 'shade'], ['light', 'belly'], ['mark', 'mark'], ['collar', 'collar'], ['eyec', 'eyes'], ['patch2', 'patch'], ['eye2', 'eyes2'], ['horn', 'horn']]) v4(n, ...rgb(r[k]), 1);
    v4('kind', K.snout, K.beak, K.whisk, K.droop || K.ear < .5 ? 1 : 0);
    v4('ink', ...rgb(INK), 1);
    v4('shape', b.head, b.ear_length, b.ear_width, b.tail_length); v4('pat', d.stripes, d.spots, d.mask, d.socks);
    v4('pat2', d.rings, ['none', 'mark', 'belly'].indexOf(d.tail_tip), 1, samples); v4('pat3', d.patches, d.crown, d.points, crisp ? 1 : 0);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    const W = ctx.canvas.width, H = ctx.canvas.height, s = Math.min(W, H);
    ctx.clearRect(0, 0, W, H);
    if (crisp) return this.pixels(ctx, cat, who, W, H, s);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(c, 0, c.height - px, px, px, (W - s) / 2, (H - s) / 2, s, s);
    ctx.save(); ctx.translate(W / 2, (H - s) / 2 + s * feet(cat)); ctx.scale(s / (2 * EXT), s / (2 * EXT));
    particles(ctx, cat, r.belly);
    ctx.restore();
    return true;
  }
  /* Pixel art: the shader drew CELLS x CELLS art pixels. Every empty one next to the cat becomes ink, then the
     picture is blown up by a whole number, so all art pixels on screen have the same size. */
  pixels(ctx, cat, who, W, H, s) {
    const n = CELLS, c = this.c;
    const t = this.small || (this.small = el('canvas', {width: n, height: n})), x = t.getContext('2d', {willReadFrequently: true});
    x.clearRect(0, 0, n, n);
    x.drawImage(c, 0, c.height - n, n, n, 0, 0, n, n);
    const img = x.getImageData(0, 0, n, n), a = img.data, ink = rgb(INK).map(v => Math.round(v * 255));
    const solid = (i, j) => i >= 0 && j >= 0 && i < n && j < n && a[(j * n + i) * 4 + 3] >= 128;
    const edge = [];
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++)
      if (!solid(i, j) && (solid(i + 1, j) || solid(i - 1, j) || solid(i, j + 1) || solid(i, j - 1))) edge.push((j * n + i) * 4);
    for (const k of edge) { a[k] = ink[0]; a[k + 1] = ink[1]; a[k + 2] = ink[2]; a[k + 3] = 255; }
    x.putImageData(img, 0, 0);
    x.save(); x.translate(n / 2, n * feet(cat)); x.scale(n / (2 * EXT), n / (2 * EXT));
    particles(x, cat, who.colors.belly);
    x.restore();
    const d = Math.max(n, Math.floor(s / n) * n);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(t, Math.round((W - d) / 2), Math.round((H - s) / 2 + (s - d) * feet(cat)), d, d);
    return true;
  }
}
/* In pixel art a canvas holds exactly the device pixels it covers, or the browser would blur the art pixels. */
function fit(cv) {
  if (!cv.dataset.w) cv.dataset.w = cv.width;
  const r = cv.getBoundingClientRect(), dpr = devicePixelRatio || 1, w = Math.round(r.width * dpr), h = Math.round(r.height * dpr);
  if (w > 8 && h > 8 && (cv.width !== w || cv.height !== h)) { cv.width = w; cv.height = h; }
}
function unfit(cv) { if (cv.dataset.w) { cv.width = cv.height = +cv.dataset.w; delete cv.dataset.w; } }
function particles(x, cat, soft) {
  x.lineJoin = x.lineCap = 'round';
  if (cat.wait.x > .02) for (let i = 0; i < 8; i++) {
    const a = i / 8 * TAU, glow = (((i / 8 - cat.t * 1.1) % 1) + 1) % 1, r = 1.2 + .9 * glow;
    x.globalAlpha = cat.wait.x * (.25 + .75 * glow); x.fillStyle = soft; x.strokeStyle = INK; x.lineWidth = 1.1;
    x.beginPath(); x.arc(10 * (Math.cos(cat.yaw_c.x) >= 0 ? 1 : -1) + Math.cos(a) * 7, -84 + Math.sin(a) * 7, r, 0, TAU); x.fill(); x.stroke();
  }
  for (const q of cat.particles) {
    const a = 1 - q.age / q.life, g = Math.min(1, q.age / .18);
    x.save(); x.fillStyle = soft; x.strokeStyle = INK;
    if (q.kind === 'dust') {
      x.globalAlpha = a * a * .75; const r = q.size * (1.7 - a * .9);
      x.beginPath(); x.ellipse(q.x, q.y, r, r * .8, 0, 0, TAU); x.fill();
    } else if (q.kind === 'zed') {
      x.globalAlpha = Math.min(1, a * 5); const k = q.size * (1.6 - a * .7) / 20 * g;
      x.translate(q.x + Math.sin(q.age * 2.4) * 4, q.y); x.rotate(Math.sin(q.age * 2) * .157); x.scale(k, k);
      x.font = '800 22px Onest, sans-serif'; x.lineWidth = 6; x.strokeText('z', -6, 6); x.fillText('z', -6, 6);
    } else if (q.kind === 'meow') {
      const k = g * (1 + .3 * Math.sin(Math.PI * g)), f = q.x > 0 ? 1 : -1;
      x.globalAlpha = Math.min(1, a * 5); x.translate(q.x, q.y); x.scale(k, k); x.lineWidth = 3.6;
      const b = new Path2D(); b.roundRect(-20, -8, 40, 16, 8); b.moveTo(-8 * f, 5); b.lineTo(-11 * f, 13); b.lineTo(-2 * f, 6); b.closePath();
      x.stroke(b); x.fill(b); x.fillStyle = INK; x.font = '800 12px Onest, sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText('meow', 0, .5);
    } else {
      x.globalAlpha = Math.min(1, a * 2); const k = q.size / 5 * (1 + .25 * Math.sin(Math.PI * g)) * g;
      x.translate(q.x, q.y); x.scale(k, k); x.beginPath(); x.moveTo(0, 4);
      x.bezierCurveTo(-8, -2, -4, -7, 0, -3); x.bezierCurveTo(4, -7, 8, -2, 0, 4);
      x.lineWidth = 1.6; x.fillStyle = '#ea5f6b'; x.fill(); x.stroke();
    }
    x.restore();
  }
}
/* House and bowl of home mode: the shapes come from props.py, the desktop app draws the same ones. */
const tint = (h, k) => 'rgb(' + rgb(h).map(v => Math.round(255 * clamp(k > 1 ? v + (1 - v) * (k - 1) * .55 : v * k))).join() + ')';
const TINTS = {ink: INK, shadow: '#1e120e2e', room: '#4a3029', 'room+': '#6b483b', kibble: '#b0713d', 'kibble+': '#c98a50'};
const tone = (who, n) => TINTS[n] || (n.endsWith('+') ? tint(who.colors[n.slice(0, -1)], 1.35) : n.endsWith('-') ? tint(who.colors[n.slice(0, -1)], .67) : who.colors[n]);
function paint(x, who, shapes, shown) {
  const k = shown * (1 + .5 * (1 - shown));
  x.save(); x.scale(k, k); x.lineJoin = x.lineCap = 'round';
  for (const [fill, pen, path, drop, hole] of shapes) {
    x.save(); x.translate(0, drop);
    if (hole) { const h = new Path2D(hole); h.rect(-200, -200, 400, 400); x.clip(h, 'evenodd'); }
    const p = new Path2D(path); x.fillStyle = x.strokeStyle = tone(who, fill); x.fill(p);
    if (pen) { if (pen < 1) x.strokeStyle = INK; x.lineWidth = pen; x.stroke(p); }
    x.restore();
  }
  x.restore();
}
class Prop {
  draw(who, shown, food) { paint(this.x, who, this.shapes(food), shown); }
  constructor(id, [half, up, down], shapes) { Object.assign(this, {e: $(id), half, up, down, shapes, was: ''}); this.x = this.e.getContext('2d'); }
  put(left, top, scale, dpr, who, shown, food = 0) {
    const {e, x, half, up, down} = this, k = pixelArt ? CELLS / (2 * EXT) : scale * dpr, was = [k.toFixed(3), scale.toFixed(3), who.slug, shown.toFixed(2), food].join();
    e.style.transform = `translate(${left - half * scale}px, ${top - up * scale}px)`;
    if (was === this.was) return;
    this.was = was;
    e.width = Math.ceil(2 * half * k); e.height = Math.ceil((up + down) * k); e.style.width = 2 * half * scale + 'px';
    e.style.imageRendering = pixelArt ? 'pixelated' : '';
    x.setTransform(k, 0, 0, k, half * k, up * k);
    this.draw(who, shown, food);
  }
}
class Ball extends Prop {                                 // the strands turn, light and shadow stay
  draw(who, shown, angle) { const {x} = this; paint(x, who, YARN.under, shown); x.translate(0, -10); x.rotate(angle); paint(x, who, YARN.ball, shown); }
}
const {bowl: BOWL, house: HOUSE, yarn: YARN} = DATA.props;
const painter = new Painter();

/* -- the chosen cat colours the page ------------------------------------------------------ */
let who = characters[0];
function choose(k) {
  who = k;
  const s = document.documentElement.style, r = k.colors;
  s.setProperty('--stage', r.stage); s.setProperty('--on-stage', textOn(r.stage, r.belly));
  s.setProperty('--fur', r.fur); s.setProperty('--on-fur', textOn(r.fur, r.belly)); s.setProperty('--paper', r.belly);
  $('meta[name=theme-color]').content = r.stage;
  $$('.pet[data-slug]').forEach(e => e.setAttribute('aria-pressed', e.dataset.slug === k.slug));
  tell(k);
}
function tell(k) { $('#who').replaceChildren(el('b', {textContent: k.name}), k.motto, el('small', {textContent: '@' + k.author})); }

/* -- the live cat ------------------------------------------------------------------------- */
const canvas = $('#cat'), ctx = canvas.getContext('2d'), arrow = $('#arrow'), perch = $('#i');
const back = new Prop('#back', HOUSE.box, () => HOUSE.back), front = new Prop('#front', HOUSE.box, () => HOUSE.front);
const bowl = new Prop('#bowl', BOWL.box, n => [...BOWL.under, ...BOWL.food.slice(0, n), ...BOWL.over]), furniture = {back, front, bowl}, ball = new Ball('#yarn', YARN.box);
const cat = new Cat();
cat.nap_after = 9;
let mouse = null, buttons = 0, queue = [], form = null, paused = false, show = null, slow = 0, scale = 2.4;
const at = {x: -200, y: -200, s: 1};                     // the arrow resting between the letters

const heroScale = () => clamp(innerWidth / 440, 1.35, 3.3);
function nest() {
  const r = perch.getBoundingClientRect(), f = parseFloat(getComputedStyle(perch).fontSize), s = f * .2 / 24;
  return {x: r.left + r.width * .5 - 6 * s, y: r.top - f * .055, s};
}
/* While nobody moves the mouse, the arrow escapes and the cat chases it across the letters. */
let escape = 4;
function dotPlace(t) {
  const y = nest();
  if (still || mouse || show || cat.home) { escape = t + 3; return y; }
  const u = t - escape;
  if (u < 0 || scrollY > innerHeight * .5) return y;
  const length = 7.5;
  if (u > length) { escape = t + 4.5; return y; }
  const k = ease(u / .7) * (1 - ease(u - length + 1)), a = u * 1.35;
  const x = innerWidth * (.5 - .36 * Math.cos(a)), yy = y.y - innerHeight * .05 - Math.abs(Math.sin(a * 1.6)) * innerHeight * .1;
  return {x: lerp(y.x, x, k), y: lerp(y.y, yy, k), s: lerp(y.s, y.s * .8, k)};
}
let release = 0;
addEventListener('pointermove', e => {
  if (e.pointerType === 'touch') return;
  mouse = {x: e.clientX, y: e.clientY};
  form = e.target.closest && e.target.closest('.calm');
}, {passive: true});
addEventListener('pointerdown', e => { mouse = {x: e.clientX, y: e.clientY}; if (e.pointerType === 'touch') { show = null; clearTimeout(release); } queue.push(e.buttons || 1); }, {passive: true});
addEventListener('pointerup', e => { queue.push(e.buttons); if (e.pointerType === 'touch') release = setTimeout(() => mouse = null, 6000); }, {passive: true});
addEventListener('pointercancel', () => queue.push(0), {passive: true});
addEventListener('blur', () => queue.push(0));
document.documentElement.addEventListener('mouseleave', () => { mouse = null; queue.push(0); });
addEventListener('wheel', () => cat.scroll(), {passive: true});
$('#play').addEventListener('contextmenu', e => e.preventDefault());
$('#play').addEventListener('mousedown', e => { if (e.button === 1) e.preventDefault(); });
addEventListener('dragstart', e => e.preventDefault());
addEventListener('keydown', e => { if (e.key.toLowerCase() === 'h' && !e.ctrlKey && !e.metaKey && !e.altKey && !e.target.closest('input, select, textarea')) goHome(); });
addEventListener('keydown', e => { if (e.key.toLowerCase() === 'p' && !e.ctrlKey && !e.metaKey && !e.altKey && !e.target.closest('input, select, textarea')) setPixel(!pixelArt); });
addEventListener('keydown', e => { if (e.key.toLowerCase() === 'y' && !e.ctrlKey && !e.metaKey && !e.altKey && !e.target.closest('input, select, textarea')) throwYarn(); });

const room = () => furnish(0, innerWidth, innerHeight - 5 * scale, .78, scale);
function throwYarn() {
  if (paused || cat.x === null || cat.home) return;
  if (cat.yarn) { cat.yarn.leaving = true; return; }
  const from = mouse || {x: cat.x + 60 * scale, y: cat.y}, way = from.x < innerWidth / 2 ? 1 : -1;
  cat.yarn = new Yarn(from.x + way * 50, clamp(from.y, 120, innerHeight - 20), [0, 90, innerWidth, innerHeight]);
  cat.yarn.kick(way > 0 ? .2 : 2.94, 520 * scale); cat.yarn.fun = 4; found('yarn');
}
function goHome() {
  if (paused || cat.x === null) return;
  if (cat.home && !cat.home.leaving && !cat.home.calling && !cat.pending) cat.call();
  else { cat.send_home(new Home(...room())); found('home'); }
}
function target(t) {
  if (show) { const g = show(t); if (g) return g; show = null; }
  if (mouse) {
    return form ? {...mouse, b: 0} : mouse;               // over a form it only follows: no hanging on while a slider is dragged
  }
  return {x: at.x, y: at.y + 4 * at.s};
}
/* The cat turns see-through while it sits on the text field you are typing in. */
let clear = 1;
function veil(dt) {
  const f = document.activeElement;
  let over = false;
  if (f && f.matches('input:not([type=range]):not([type=color])')) {
    const r = f.getBoundingClientRect(), w = 40 * scale;
    over = cat.x + w > r.left && cat.x - w < r.right && cat.y + 8 * scale > r.top && cat.y - 72 * scale < r.bottom;
  }
  clear = lerp(clear, over ? .22 : 1, 1 - Math.exp(-12 * dt));
  canvas.style.opacity = clear > .99 ? '' : clear.toFixed(2);
}
function live(t, dt) {
  const n = dotPlace(t), f = 1 - Math.exp(-14 * dt);
  if (at.x < -150) Object.assign(at, n);
  const nested = !(!mouse && !show && t > escape && t - escape < 7.5);
  at.x = nested && Math.abs(at.x - n.x) < 3 ? n.x : lerp(at.x, n.x, f);
  at.y = nested && Math.abs(at.y - n.y) < innerHeight * .4 && Math.abs(at.x - n.x) < 3 ? n.y : lerp(at.y, n.y, f);
  at.s = lerp(at.s, n.s, f);
  arrow.style.transform = `translate(${at.x}px, ${at.y}px) scale(${at.s})`;
  if (paused) return;
  const small = innerWidth < 700 ? .95 : 1.2, want = cat.home ? small * 1.3 : form && !show ? small * .8 : lerp(small, heroScale(), ease(clamp(1 - scrollY / (innerHeight * .75), 0, 1)));
  scale = lerp(scale, want, 1 - Math.exp(-6 * dt));
  const h = target(t);
  cat.scale = scale;
  if (cat.home) cat.home.fit(...room());
  if (queue.length) buttons = queue.shift();
  veil(dt);
  cat.area = [0, 0, innerWidth, innerHeight];
  cat.update(dt, [h.x, h.y], h.b ?? buttons);
  cat.sounds = [];
  watch();
  const size = 2 * EXT * scale, dpr = Math.min(devicePixelRatio || 1, 2), W = Math.round(size * dpr);
  const wiped = Math.abs(canvas.width - W) > 1;
  if (wiped) { canvas.width = canvas.height = W; canvas.style.width = canvas.style.height = size + 'px'; }
  const on = v => pixelArt ? Math.round(v * dpr) / dpr : v;               // art pixels sit on device pixels
  canvas.style.transform = `translate(${on(cat.x - size / 2)}px, ${on(cat.y - size * feet(cat))}px)`;
  const order = layers(cat), there = order.includes('back');     // home.py decides what lies in front of what
  order.forEach((name, i) => { (name === 'cat' ? canvas : name === 'yarn' ? ball.e : furniture[name].e).style.zIndex = 24 + i; });
  for (const p of Object.values(furniture)) p.e.hidden = !there;
  if (there) {
    const h = cat.home;
    back.put(h.house, h.floor, scale, dpr, who, h.shown.x); front.put(h.house, h.floor, scale, dpr, who, h.shown.x);
    bowl.put(h.bowl, h.floor, scale, dpr, who, h.shown.x, Math.ceil(h.level * BOWL.food.length));
  }
  const y = cat.ball;
  ball.e.hidden = !y;
  if (y) {
    if (y === cat.yarn) y.area = [0, 90, innerWidth, innerHeight];
    ball.put(y.x, y.y, scale, dpr, who, y.shown.x, Math.round(y.angle * 10) / 10);
  }
  if (cat.y < -40 || cat.y - size > innerHeight) return;
  const resting = (cat.calm || painter.soft && (cat.mode === 'sit' || cat.mode === 'nap') && cat.idle > 1) && !cat.action && !cat.particles.length;
  if (resting && !wiped && (odd = !odd)) return;                     // a sleeping cat needs half the frames
  painter.draw(ctx, cat, who, Math.min(size * dpr, painter.soft ? 400 : 640) * quality);
}
let odd = false;

/* -- things to try ------------------------------------------------------------------------ */
const done = new Set();
function found(k) { if (!done.has(k)) { done.add(k); $(`[data-move=${k}]`).parentElement.classList.add('done'); } }
function watch() {
  const k = ['swipe', 'roll', 'purr', 'dizzy'].includes(cat.action) ? cat.action : cat.mode === 'carry' || cat.mode === 'nap' ? cat.mode : null;
  if (k && !cat.home && scrollY > innerHeight * .4) found(k);           // the chase in the hero does not count
}
$('#moves').addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b) return;
  const k = b.dataset.move;
  if (k === 'home') return goHome();
  if (k === 'yarn') return throwYarn();
  if (k === 'pixel') return setPixel(!pixelArt);
  if (e.detail > 0 && matchMedia('(pointer: fine)').matches) return;       // with a mouse, do it for real
  const r = b.getBoundingClientRect(), t0 = clock, y0 = Math.min(r.bottom + 150, innerHeight - 60), x0 = r.left + r.width * .55;
  if (cat.home) cat.call();
  if (k === 'carry') show = t => { const u = t - t0; return u > 4 ? null : {x: x0 + Math.sin(u * 3) * Math.min(120, innerWidth * .2), y: y0 - 90 * ease(u), b: u > .5 && u < 3.4 ? 1 : 0}; };
  else if (k === 'nap') { show = t => t - t0 > 7 ? null : {x: x0, y: y0}; setTimeout(() => cat.trick('yawn'), 700); }
  else { show = t => t - t0 > 3 ? null : {x: x0, y: y0}; setTimeout(() => k === 'swipe' ? cat.press(1) : cat.trick(k), 550); }
});

/* -- the cast ----------------------------------------------------------------------------- */
const pets = characters.map((k, i) => {
  const e = el('button', {type: 'button', className: 'pet'}), cv = el('canvas', {width: 520, height: 520});
  e.dataset.slug = k.slug; e.setAttribute('aria-label', k.name);
  cv.setAttribute('aria-hidden', 'true');
  e.append(cv);
  const c = new Cat(), s = {e, k, c, ctx: cv.getContext('2d'), over: false, drawn: false};
  c.nap_after = 1e9; c.lock = lerp(1.0, 2.14, i / (characters.length - 1));     // the row faces its middle
  for (let n = 0; n < 150; n++) { c.next_fidget = 9; c.update(1 / 60, [0, 0], 0); }
  c.blink_t = 9;
  const enter = () => { s.over = true; tell(k); }, leave = () => { s.over = false; tell(who); };
  e.addEventListener('pointerenter', () => { enter(); c.act('meow'); });
  e.addEventListener('pointerleave', leave); e.addEventListener('focus', enter); e.addEventListener('blur', leave);
  e.addEventListener('click', () => { choose(k); c.act('hop'); });
  $('#lineup').append(e);
  return s;
});
{
  const e = el('a', {href: '#studio', className: 'pet you'});
  e.innerHTML = '<svg viewBox="0 0 120 150" aria-hidden="true"><path d="M34 52 30 12l24 18c4-1 8-1 12 0l24-18-4 40c4 10 2 22-6 29 14 12 20 34 14 52-3 8-10 11-18 11H44c-8 0-15-3-18-11-6-18 0-40 14-52-8-7-10-19-6-29z"/></svg><span>Yours</span>';
  $('#lineup').append(e);
}

/* -- studio ------------------------------------------------------------------------------- */
const COLORS = {fur: 'Fur', shade: 'Shade', belly: 'Belly', mark: 'Marks', patch: 'Patches', eyes: 'Eyes', eyes2: 'Other eye', collar: 'Collar', horn: 'Beak', stage: 'Stage'};
const ANIMALS = {cat: 'Cat', dog: 'Dog', fox: 'Fox', rabbit: 'Rabbit', sealion: 'Sea lion', penguin: 'Penguin'};
const SHAPE = {head: 'Head', body: 'Tummy', ear_length: 'Ear length', ear_width: 'Ear width', ear_round: 'Round ears', tail_length: 'Tail length', tail_width: 'Tail width', tail_fluff: 'Tail fluff'};
const PATTERN = {stripes: 'Stripes', rings: 'Tail rings', mask: 'White face', socks: 'Socks', patches: 'Patches', crown: 'Van cap', points: 'Siamese', spots: 'Spots'};
const copy = o => JSON.parse(JSON.stringify(o));
const draft = copy(characters[0]);
draft.colors = {fur: '#d98d4a', shade: '#bd7638', belly: '#fff8ee', mark: '#b06228', patch: '#b06228', collar: '#3aa39a', horn: '#ec923a', eyes: '#a9b84a', eyes2: '#a9b84a', stage: '#2c4a7c'};
Object.assign(draft.shape, {ear_length: 1.1, tail_fluff: .7}); Object.assign(draft.pattern, {rings: 1, mask: .8});
const base = $('#f-base'), field = {};
base.append(new Option('Clementine', ''), ...characters.map(k => new Option(k.name, k.slug)));
for (const [k, name] of Object.entries(COLORS)) {
  const l = el('label'), i = el('input', {type: 'color'});
  l.append(i, el('span', {textContent: name})); $('#f-colors').append(l);
  if (k === 'horn') l.id = 'f-horn';
  field['colors.' + k] = i; i.addEventListener('input', () => {
    const c = draft.colors, twin = {eyes: 'eyes2', mark: 'patch'}[k];
    if (twin && c[twin] === c[k]) c[twin] = field['colors.' + twin].value = i.value;          // the same until you choose otherwise
    if (k === 'fur') c.shade = field['colors.shade'].value = darker(i.value);
    c[k] = i.value; refresh();
  });
}
for (const [group, names, place] of [['shape', SHAPE, '#f-shape'], ['pattern', PATTERN, '#f-pattern']]) for (const [k, name] of Object.entries(names)) {
  const [, lo, hi] = limits[group][k], l = el('label'), i = el('input', {type: 'range', min: lo, max: hi, step: .01});
  l.append(el('span', {textContent: name}), i); $(place).append(l);
  field[group + '.' + k] = i; i.addEventListener('input', () => { draft[group][k] = +i.value; refresh(); });
}
{
  const l = el('label'), s = el('select');
  s.append(new Option('Like the marks', 'mark'), new Option('Like the belly', 'belly'), new Option('Like the fur', 'none'));
  l.append(el('span', {textContent: 'Tail tip'}), s); $('#f-pattern').append(l);
  field['pattern.tail_tip'] = s; s.addEventListener('change', () => { draft.pattern.tail_tip = s.value; refresh(); });
}
{
  const l = el('label'), s = el('select');
  s.append(...Object.entries(ANIMALS).map(([k, name]) => new Option(name, k)));
  l.append(el('span', {textContent: 'Animal'}), s); $('#f-shape').prepend(l);
  field['species'] = s; s.addEventListener('change', () => { draft.species = s.value; refresh(); model.act('hop'); });
}
function fill() { for (const [k, i] of Object.entries(field)) { const [g, a] = k.split('.'); i.value = a ? draft[g][a] : draft[g] || 'cat'; } refresh(); }
base.addEventListener('change', () => { const k = characters.find(x => x.slug === base.value); if (!k) return; for (const g of ['colors', 'shape', 'pattern']) draft[g] = copy(k[g]); draft.species = k.species || 'cat'; fill(); });
const darker = h => '#' + rgb(h).map(v => Math.round(255 * v * .84).toString(16).padStart(2, '0')).join('');
const apart = (a, b) => { const x = rgb(a), y = rgb(b); return Math.sqrt([.3, .59, .11].reduce((s, k, i) => s + k * (x[i] - y[i]) ** 2, 0)); };
/* A coat that real cats have; the desktop app rolls the same dice (surprise() in characters.py). */
$('#f-dice').addEventListener('click', () => {
  const r = Math.random, one = a => a[Math.floor(r() * a.length)], near = (lo, hi) => Math.round((lo + r() * (hi - lo)) * 100) / 100;
  const {pattern, pale, ...coat} = one(natural.coats), eye = kind => one(natural[kind].filter(c => apart(c, coat.fur) > .16));
  const eyes = eye(pale && r() < .8 ? 'pale' : 'eyes');
  draft.colors = {patch: coat.mark, ...coat, shade: darker(coat.fur), eyes, eyes2: pale && r() < .3 ? eye('eyes') : eyes,
    collar: one(natural.collars.filter(c => apart(c, coat.fur) > .2)), horn: draft.colors.horn, stage: one(natural.stages.filter(c => apart(c, coat.fur) > .2))};
  for (const [k, [std, lo, hi]] of Object.entries(limits.shape)) draft.shape[k] = Math.round((std + (near(lo, hi) - std) * .4) * 100) / 100;
  Object.assign(draft.shape, {ear_length: near(.8, 1.15), tail_length: near(.85, 1.08), ear_round: near(0, .4), tail_fluff: Math.max(0, near(-1, 1))});
  for (const [k, [std]] of Object.entries(limits.pattern)) draft.pattern[k] = std;
  Object.assign(draft.pattern, {tail_tip: 'mark'}, pattern);
  base.value = ''; fill(); model.act('hop');
});
const slug = s => s.toLowerCase().replace(/\u0131/g, 'i').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^[-0-9]+|-+$/g, '').slice(0, 24);
function file() {
  const kind = draft.species && draft.species !== 'cat' ? {species: draft.species} : {};
  const r = {name: $('#f-name').value.trim(), motto: $('#f-motto').value.trim(), author: $('#f-author').value.trim().replace(/^@/, ''), ...kind, colors: {...draft.colors}, shape: {}, pattern: {}};
  if (r.colors.horn === r.colors.collar || draft.species !== 'penguin') delete r.colors.horn;
  if (r.colors.patch === r.colors.mark) delete r.colors.patch;
  if (r.colors.eyes2 === r.colors.eyes) delete r.colors.eyes2;
  for (const g of ['shape', 'pattern']) for (const [k, [std]] of Object.entries(limits[g])) if (Math.abs(draft[g][k] - std) > .004) r[g][k] = Math.round(draft[g][k] * 100) / 100;
  if (draft.pattern.tail_tip !== 'mark') r.pattern.tail_tip = draft.pattern.tail_tip;
  for (const g of ['shape', 'pattern']) if (!Object.keys(r[g]).length) delete r[g];
  const id = slug(r.name), k = draft.colors, issues = [];
  if (id.length < 2) issues.push('Give it a name with at least two letters.');
  if (characters.some(x => x.slug === id)) issues.push('That name is taken, try another one.');
  if (!r.motto) issues.push('Write one line about it.');
  if (!/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/i.test(r.author)) issues.push('Add your GitHub user name. It is shown under your cat.');
  if (apart(k.fur, k.stage) < .12) issues.push('The stage is too close to the fur, the cat disappears.');
  if (apart(k.fur, k.collar) < .1) issues.push('The collar has the same colour as the fur.');
  if (apart(k.eyes, k.fur) < .15) issues.push('The eyes get lost in the fur.');
  return {id: id || 'cat', text: JSON.stringify(r, null, 2) + '\n', issues};
}
let touched = false;
function refresh() {
  const d = file(), pr = $('#f-pr');
  $('.stage').style.setProperty('--own', draft.colors.stage);
  $('#f-horn').style.display = draft.species === 'penguin' ? '' : 'none';
  $('#f-issues').replaceChildren(...(touched ? d.issues : d.issues.filter(m => !m.includes('GitHub'))).map(m => el('li', {textContent: m})));
  pr.href = `https://github.com/${repo}/new/main/characters?filename=${d.id}.json&value=${encodeURIComponent(d.text)}`;
  pr.setAttribute('aria-disabled', d.issues.length > 0);
}
['#f-name', '#f-author', '#f-motto'].forEach(s => $(s).addEventListener('input', () => { touched = true; refresh(); }));
$('#panel').addEventListener('submit', e => e.preventDefault());
$('#f-pr').addEventListener('click', e => { const m = file().issues; if (m.length) { e.preventDefault(); touched = true; refresh(); toast(m[0]); } });
$('#f-save').addEventListener('click', () => { const d = file(), a = el('a', {download: d.id + '.json', href: URL.createObjectURL(new Blob([d.text], {type: 'application/json'}))}); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); });
const model = new Cat(), mctx = $('#stage').getContext('2d');
let pose = 'sit', mx = 0;
model.nap_after = 1e9; model.lock = 1.1;
$('#poses').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  pose = b.dataset.pose; $$('#poses button').forEach(x => x.setAttribute('aria-pressed', x === b));
  model.nap_after = pose === 'nap' ? .5 : 1e9; model.lock = pose === 'back' ? -2.1 : pose === 'sit' ? 1.1 : null;
});
function drawModel(dt) {
  if (pose === 'run') mx += 620 * dt;
  model.next_fidget = 9;
  model.update(dt, [mx, 0], 0); model.sounds = [];
  if (!lazy()) painter.draw(mctx, model, draft, 900 * quality);
}

/* -- small things ------------------------------------------------------------------------- */
const seen = new Set(), eye = new IntersectionObserver(l => l.forEach(x => x.isIntersecting ? seen.add(x.target.id) : seen.delete(x.target.id)), {rootMargin: '80px'});
['cats', 'studio'].forEach(i => eye.observe($('#' + i)));
let skip = 0;
const lazy = () => quality < .6 && ++skip % 3;            // on weak cards the side scenes are drawn less often
let hide = 0;
function toast(m) { const b = $('#toast'); b.textContent = m; b.classList.add('on'); clearTimeout(hide); hide = setTimeout(() => b.classList.remove('on'), 2600); }
$$('[data-repo]').forEach(a => a.href = `https://github.com/${repo}${a.dataset.repo}`);
const ua = navigator.userAgent, os = /Windows/.test(ua) ? 'win' : /Mac/.test(ua) && !navigator.maxTouchPoints ? 'mac' : /Linux/.test(ua) && !/Android/.test(ua) ? 'linux' : '';
if (os) { const a = $(`[data-os=${os}]`); a.classList.add('yours'); $('#get').textContent = 'Download for ' + a.querySelector('b').textContent; }
/* Pixel art for every cat on the page: the live one, the line-up and the one being made. */
function setPixel(v) {
  pixelArt = v;
  try { localStorage.setItem('mauskat-pixel', v ? '1' : '0'); } catch (e) { /* private mode */ }
  $('[data-move=pixel]').setAttribute('aria-pressed', v);
  for (const s of pets) s.drawn = false;
  if (v) found('pixel');
}
$('[data-move=pixel]').setAttribute('aria-pressed', pixelArt);
const pauseButton = $('#pause');
function pause(v) { paused = v; pauseButton.setAttribute('aria-pressed', v); pauseButton.textContent = v ? 'Call the cat' : 'Pause the cat'; for (const e of [canvas, ...Object.values(furniture).map(p => p.e), ball.e]) e.style.visibility = v ? 'hidden' : ''; }
pauseButton.addEventListener('click', () => pause(!paused));
if (still) pause(true);
if (matchMedia('(pointer: coarse)').matches) for (const [k, name] of Object.entries({swipe: 'Swat', roll: 'Roll', purr: 'Purr', yarn: 'Throw yarn', carry: 'Hang on', dizzy: 'Get dizzy', nap: 'Nap', home: 'Go home', pixel: 'Pixel art'})) $(`[data-move=${k}]`).textContent = name;
const onScroll = () => document.body.classList.toggle('start', scrollY < innerHeight * .5);
addEventListener('scroll', onScroll, {passive: true}); onScroll();

/* -- loop --------------------------------------------------------------------------------- */
let last = 0, clock = 0;
function frame(ms) {
  requestAnimationFrame(frame);
  const raw = (ms - last) / 1000, dt = clamp(raw, .001, .05);
  last = ms; clock += dt;
  // On a slow card lower the resolution. Judged by time, not by frame count: at 3 fps nobody waits for 40 frames.
  if (painter.ready && !document.hidden) {
    slow = clamp(slow + (raw > .024 ? Math.min(raw, .5) : -raw * .5), 0, 2);
    if (slow > .7 && quality > .3) { quality = Math.max(.3, quality * (raw > .08 ? .5 : .8)); slow = 0; }
  }
  live(clock, dt);
  if (seen.has('studio')) drawModel(dt);
  if (seen.has('cats')) for (const s of pets) {
    if (s.drawn && !s.over && !s.c.action) continue;
    if (s.drawn) { s.c.next_fidget = 9; s.c.update(dt, [0, 0], 0); s.c.sounds = []; }
    if (painter.draw(s.ctx, s.c, s.k, 480 * quality)) s.drawn = true;
  }
}
choose(who); fill();
document.fonts.ready.then(() => { at.x = -200; });
requestAnimationFrame(frame);
window.MAUSKAT = {cat, painter, choose, characters, goHome, throwYarn, get state() { return {quality, done: [...done], ready: painter.ready, who: who.slug, home: !!cat.home, plan: cat.home && cat.home.plan, mode: cat.mode}; }};
})();
