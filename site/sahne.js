/* Patimleç sitesi: gerçek motor (motor.js, Python'dan çevrilir) + gerçek shader (WebGL 2). */
(() => {
'use strict';
const {Cat, clamp, lerp, ease, build} = Motor, {karakterler, sinirlar, depo, shader} = VERI;
const EXT = 78, GROUND = .64, PEN = 1.55, INK = '#3b2620', TAU = 2 * Math.PI;
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const az = matchMedia('(prefers-reduced-motion: reduce)').matches;
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
const isik = h => { const [r, g, b] = rgb(h).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
const zitlik = (a, b) => { const [x, y] = [isik(a), isik(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
const yaziRengi = (zemin, acik) => zitlik(zemin, acik) >= Math.max(4.5, zitlik(zemin, '#2b1a15')) ? acik : zitlik(zemin, '#2b1a15') >= zitlik(zemin, '#ffffff') ? '#2b1a15' : '#ffffff';

/* -- çizici: tek WebGL tuvali, sonuç hedef 2B tuvale kopyalanır ------------------------ */
class Ressam {
  constructor() {
    this.c = document.createElement('canvas');
    this.c.width = this.c.height = 512;
    const gl = this.gl = this.c.getContext('webgl2', {alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'high-performance'});
    this.hazir = false;
    if (!gl) return;
    const vert = '#version 300 es\nout vec2 qt_TexCoord0;\nvoid main() { vec2 p = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0); qt_TexCoord0 = vec2(p.x + 1.0, 1.0 - p.y) * 0.5; gl_Position = vec4(p, 0.0, 1.0); }';
    const p = this.p = gl.createProgram();
    for (const [t, s] of [[gl.VERTEX_SHADER, vert], [gl.FRAGMENT_SHADER, shader]]) { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); gl.attachShader(p, o); }
    gl.linkProgram(p);
    this.par = gl.getExtension('KHR_parallel_shader_compile');
  }
  /* Derleme bazı ekran kartlarında saniyeler sürer; sayfayı dondurmadan bekle. */
  bekle() {
    const {gl, p} = this;
    if (this.hazir || !gl) return this.hazir;
    if (this.par && !gl.getProgramParameter(p, this.par.COMPLETION_STATUS_KHR)) return false;
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) { console.error(gl.getProgramInfoLog(p), gl.getAttachedShaders(p).map(s => gl.getShaderInfoLog(s)).join('\n')); this.gl = null; return false; }
    gl.useProgram(p);
    this.u = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; this.u[n] = gl.getUniformLocation(p, n); }
    return this.hazir = true;
  }
  ciz(ctx, kedi, kim, px, erime = 1, ornek = kalite < .6 ? 1 : 4) {
    if (!this.bekle()) return false;
    const {gl, u, c} = this;
    px = Math.round(px);
    if (c.width < px) c.width = c.height = px;
    gl.viewport(0, 0, px, px);
    const g = build(kedi, kim.bicim), P = kedi.p;
    if (erime < 1) {                       // parçaları gövdenin ortasından dışarı aç
      const o = g.body[3], f = .62 * (1 - erime) ** 1.3, it = v => { const d = v.map((x, i) => (x - o[i]) * f); return p => p.map((x, i) => x + d[i]); };
      g.prims = g.prims.map(([a, ra, b, rb]) => { const k = it(a.map((x, i) => (x + b[i]) / 2)); return [k(a), ra, k(b), rb]; });
      g.head[3] = it(g.head[3])(g.head[3]);
    }
    const r = kim.renkler, b = kim.bicim, d = kim.desen;
    const m4 = (n, v) => gl.uniformMatrix4fv(u[n], false, v), v4 = (n, ...v) => gl.uniform4f(u[n], ...v);
    for (let i = 0; i < 12; i++) { const [a, ra, e, re] = g.prims[2 * i], [f, rf, h, rh] = g.prims[2 * i + 1]; m4('p' + i, [...a, ra, ...e, re, ...f, rf, ...h, rh]); }
    for (const n of ['head', 'body']) { const [f, up, s, o] = g[n]; m4(n, [...f, 0, ...up, 0, ...s, 0, ...o, 1]); }
    v4('neck', ...g.neck, 0); v4('axis', ...g.axis, 0); v4('shadow', ...g.shadow);
    v4('face', P.eye, P.mouth, P.happy, P.wide);
    v4('misc', kedi.t % 1000, kedi.dizzy.x, kedi.run.x, PEN * clamp(170 / px, 1, 1.5));
    gl.uniform1f(u.unit, 2 * EXT / px); gl.uniform1f(u.extent, EXT); gl.uniform1f(u.ground, GROUND);
    for (const [n, k] of [['fur', 'tuy'], ['shade', 'golge'], ['light', 'acik'], ['mark', 'desen'], ['collar', 'tasma'], ['eyec', 'goz']]) v4(n, ...rgb(r[k]), 1);
    v4('ink', ...rgb(INK), 1);
    v4('shape', b.bas, b.kulak_boy, b.kulak_en, b.kuyruk_boy); v4('pat', d.cizgi, d.benek, d.maske, d.corap);
    v4('pat2', d.halka, ['yok', 'desen', 'acik'].indexOf(d.kuyruk_ucu), erime, ornek);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    const W = ctx.canvas.width, H = ctx.canvas.height, s = Math.min(W, H);
    ctx.clearRect(0, 0, W, H);
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(c, 0, c.height - px, px, px, (W - s) / 2, (H - s) / 2, s, s);
    ctx.save(); ctx.translate(W / 2, (H - s) / 2 + s * GROUND); ctx.scale(s / (2 * EXT), s / (2 * EXT));
    parcaciklar(ctx, kedi, r.acik);
    ctx.restore();
    return true;
  }
}
function parcaciklar(x, kedi, acik) {
  x.lineJoin = x.lineCap = 'round';
  for (const q of kedi.particles) {
    const a = 1 - q.age / q.life, g = Math.min(1, q.age / .18);
    x.save(); x.fillStyle = acik; x.strokeStyle = INK;
    if (q.kind === 'dust') {
      x.globalAlpha = a * a * .75; const r = q.size * (1.7 - a * .9);
      x.beginPath(); x.ellipse(q.x, q.y, r, r * .8, 0, 0, TAU); x.fill();
    } else if (q.kind === 'zed') {
      x.globalAlpha = Math.min(1, a * 5); const k = q.size * (1.6 - a * .7) / 20 * g;
      x.translate(q.x + Math.sin(q.age * 2.4) * 4, q.y); x.rotate(Math.sin(q.age * 2) * .157); x.scale(k, k);
      x.font = '800 22px Onest, sans-serif'; x.lineWidth = 6; x.strokeText('z', -6, 6); x.fillText('z', -6, 6);
    } else {
      x.globalAlpha = Math.min(1, a * 2); const k = q.size / 5 * (1 + .25 * Math.sin(Math.PI * g)) * g;
      x.translate(q.x, q.y); x.scale(k, k); x.beginPath(); x.moveTo(0, 4);
      x.bezierCurveTo(-8, -2, -4, -7, 0, -3); x.bezierCurveTo(4, -7, 8, -2, 0, 4);
      x.lineWidth = 1.6; x.fillStyle = '#ea5f6b'; x.fill(); x.stroke();
    }
    x.restore();
  }
}
const ressam = new Ressam();

/* -- tema ------------------------------------------------------------------ */
let kim = karakterler[0];
function tema(k) {
  kim = k;
  const s = document.documentElement.style, r = k.renkler;
  s.setProperty('--zemin', r.zemin); s.setProperty('--zemin-yazi', yaziRengi(r.zemin, r.acik));
  s.setProperty('--tuy', r.tuy); s.setProperty('--tuy-yazi', yaziRengi(r.tuy, r.acik)); s.setProperty('--acik', r.acik);
  document.querySelector('meta[name=theme-color]').content = r.zemin;
  $$('.serit[data-slug]').forEach(e => e.setAttribute('aria-pressed', e.dataset.slug === k.slug));
}

/* -- canlı kedi ---------------------------------------------------------------- */
const tuval = $('#kedi'), kctx = tuval.getContext('2d'), ok = $('#ok'), iHarf = $('#i');
const kedi = new Cat();
kedi.nap_after = 9;
let fare = null, dugmeler = 0, kuyruk = [], sakin = null, duruyor = false, gosteri = null, kalite = 1, yavas = 0;
const okYer = {x: -200, y: -200, s: 1};
const imlec = {x: 0, y: 0};
let olcek = 2.4;

const girisOlcek = () => clamp(innerWidth / 440, 1.35, 3.3);
/* i harfinin noktasının yeri */
function yuva() {
  const r = iHarf.getBoundingClientRect(), f = parseFloat(getComputedStyle(iHarf).fontSize);
  const s = f * .235 / 24;
  return {x: r.left + r.width / 2 - 6 * s, y: r.top + r.height * .5 - f * .53, s};
}
/* Kimse fareyi oynatmıyorsa nokta kaçar, kedi harflerin üstünde kovalar. */
let kacis = 0;
function noktaYeri(t) {
  const y = yuva();
  if (az || fare || gosteri) { kacis = t + 3; return y; }
  const u = t - kacis;
  if (u < 0 || scrollY > innerHeight * .5) return y;
  const sure = 7.5;
  if (u > sure) { kacis = t + 4.5; return y; }
  const w = ease(u / .7) * (1 - ease((u - sure + 1) / 1)), a = u * 1.35;
  const x = innerWidth * (.5 - .36 * Math.cos(a)), yy = y.y - innerHeight * .05 - Math.abs(Math.sin(a * 1.6)) * innerHeight * .1;
  return {x: lerp(y.x, x, w), y: lerp(y.y, yy, w), s: lerp(y.s, y.s * .8, w)};
}
addEventListener('pointermove', e => {
  if (e.pointerType === 'touch') return;
  fare = {x: e.clientX, y: e.clientY};
  sakin = e.target.closest && e.target.closest('.sakin');
}, {passive: true});
addEventListener('pointerdown', e => { fare = {x: e.clientX, y: e.clientY}; if (e.pointerType === 'touch') { gosteri = null; clearTimeout(birak); } kuyruk.push(e.buttons || 1); }, {passive: true});
let birak = 0;
addEventListener('pointerup', e => { kuyruk.push(e.buttons); if (e.pointerType === 'touch') birak = setTimeout(() => fare = null, 6000); }, {passive: true});
addEventListener('pointercancel', () => { kuyruk.push(0); }, {passive: true});
addEventListener('blur', () => kuyruk.push(0));
document.documentElement.addEventListener('mouseleave', () => { fare = null; kuyruk.push(0); });
$('#huylar').addEventListener('contextmenu', e => e.preventDefault());
$('#huylar').addEventListener('mousedown', e => { if (e.button === 1) e.preventDefault(); });
addEventListener('dragstart', e => e.preventDefault());

function hedef(t) {
  if (gosteri) { const g = gosteri(t); if (g) return g; gosteri = null; }
  if (fare) {
    if (sakin) { const r = sakin.getBoundingClientRect(); return {x: r.left - 14, y: clamp(fare.y, 120, innerHeight - 30)}; }   // form doldururken kenarda bekler
    return fare;
  }
  return {x: okYer.x, y: okYer.y + 4 * okYer.s};
}
function canli(t, dt) {
  const n = noktaYeri(t), f = 1 - Math.exp(-14 * dt);
  if (okYer.x < -150) Object.assign(okYer, n);
  const evde = !(!fare && !gosteri && t > kacis && t - kacis < 7.5);
  okYer.x = evde && Math.abs(okYer.x - n.x) < 3 ? n.x : lerp(okYer.x, n.x, f);
  okYer.y = evde && Math.abs(okYer.y - n.y) < innerHeight * .4 && Math.abs(okYer.x - n.x) < 3 ? n.y : lerp(okYer.y, n.y, f);
  okYer.s = lerp(okYer.s, n.s, f);
  ok.style.transform = `translate(${okYer.x}px, ${okYer.y}px) scale(${okYer.s})`;
  if (duruyor) return;
  const iste = clamp(1 - scrollY / (innerHeight * .75), 0, 1);
  olcek = lerp(olcek, lerp(innerWidth < 700 ? .95 : 1.2, girisOlcek(), ease(iste)), 1 - Math.exp(-6 * dt));
  const h = hedef(t);
  kedi.scale = olcek;
  if (kuyruk.length) dugmeler = kuyruk.shift();
  imlec.x = h.x; imlec.y = h.y;
  kedi.update(dt, [h.x, h.y], h.b ?? dugmeler);
  kedi.sounds = [];
  izle();
  const boy = 2 * EXT * olcek, dpr = Math.min(devicePixelRatio || 1, 2), px = Math.min(boy * dpr, 640) * kalite;
  const W = Math.round(boy * dpr);
  if (Math.abs(tuval.width - W) > 1) { tuval.width = tuval.height = W; tuval.style.width = tuval.style.height = boy + 'px'; }
  tuval.style.transform = `translate(${kedi.x - boy / 2}px, ${kedi.y - boy * GROUND}px)`;
  if (kedi.y < -40 || kedi.y - boy > innerHeight) return;
  ressam.ciz(kctx, kedi, kim, px);
}

/* -- huylar --------------------------------------------------------------- */
const bulunan = new Set();
function izle() {
  const h = kedi.action === 'swipe' || kedi.action === 'roll' || kedi.action === 'hop' || kedi.action === 'dizzy' ? kedi.action : kedi.mode === 'carry' || kedi.mode === 'nap' ? kedi.mode : null;
  if (!h || bulunan.has(h)) return;
  if (scrollY < innerHeight * .4) return;                        // girişteki kovalamaca sayılmaz
  bulunan.add(h);
  $(`[data-huy=${h}]`).parentElement.classList.add('oldu');
  $('#bulunan').textContent = bulunan.size;
  if (bulunan.size === 6) { bildir('Altı huyun altısı da tamam.'); setTimeout(() => kedi.act('hop'), 900); }
}
$('#huy-liste').addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b || e.detail && b.dataset.huy !== 'carry' && b.dataset.huy !== 'nap' && b.dataset.huy === 'swipe') return;   // farenin kendisi zaten pati attırdı
  if (e.detail > 0 && matchMedia('(pointer: fine)').matches) return;       // fareyle gerçekten denesin
  const h = b.dataset.huy, r = b.getBoundingClientRect(), t0 = saat, y0 = r.top + r.height * .6, x0 = r.left + r.width * .55;
  if (h === 'carry') gosteri = t => { const u = t - t0; return u > 4 ? null : {x: x0 + Math.sin(u * 3) * Math.min(120, innerWidth * .2), y: y0 - 90 * ease(u), b: u > .5 && u < 3.4 ? 1 : 0}; };
  else if (h === 'nap') { gosteri = t => t - t0 > 7 ? null : {x: x0, y: y0}; setTimeout(() => kedi.act('yawn'), 700); }
  else { gosteri = t => t - t0 > 3 ? null : {x: x0, y: y0}; setTimeout(() => kedi.act(h), 550); }
});

/* -- kadro ------------------------------------------------------------------ */
const seritler = karakterler.map(k => {
  const e = document.createElement('button');
  e.type = 'button'; e.className = 'serit'; e.dataset.slug = k.slug;
  e.style.setProperty('--r', k.renkler.zemin); e.style.setProperty('--y', yaziRengi(k.renkler.zemin, k.renkler.acik));
  const cv = document.createElement('canvas'); cv.width = cv.height = 560; cv.setAttribute('aria-hidden', 'true');
  const ad = Object.assign(document.createElement('span'), {className: 'isim', textContent: k.ad});
  const bilgi = Object.assign(document.createElement('span'), {className: 'bilgi', textContent: k.slogan});
  bilgi.append(Object.assign(document.createElement('small'), {textContent: '@' + k.yapan}));
  e.append(cv, ad, bilgi);
  const c = new Cat(), s = {e, k, c, ctx: cv.getContext('2d'), ustunde: false, cizildi: false, yon: [.62, 1.15, 1.57, 2, 2.5][k.ad.length % 5]};
  c.nap_after = 1e9; c.lock = s.yon;
  for (let i = 0; i < 150; i++) { c.next_fidget = 9; c.update(1 / 60, [0, 0], 0); }
  c.blink_t = 9;
  e.addEventListener('pointerenter', () => { s.ustunde = true; c.act('meow'); });
  e.addEventListener('pointerleave', () => s.ustunde = false);
  e.addEventListener('focus', () => s.ustunde = true); e.addEventListener('blur', () => s.ustunde = false);
  e.addEventListener('click', () => { tema(k); c.act('spin'); bildir(`${k.ad} artık seninle.`); });
  $('#seritler').append(e);
  return s;
});
{
  const e = document.createElement('a');
  e.href = '#atolye'; e.className = 'serit bos';
  e.innerHTML = '<svg viewBox="0 0 120 150" aria-hidden="true"><path d="M34 52 30 12l24 18c4-1 8-1 12 0l24-18-4 40c4 10 2 22-6 29 14 12 20 34 14 52-3 8-10 11-18 11H44c-8 0-15-3-18-11-6-18 0-40 14-52-8-7-10-19-6-29z"/></svg><span class="isim">Seninki</span><span class="bilgi">Atölyede çiz, projeye gönder.</span>';
  $('#seritler').append(e);
}

/* -- görünürlük ------------------------------------------------------------- */
const tembel = {n: 0, az: () => kalite < .6 && ++tembel.n % 3};          // zayıf kartta yan sahneler seyrek çizilir
const gorunen = new Set();
const goz = new IntersectionObserver(l => l.forEach(x => x.isIntersecting ? gorunen.add(x.target.id) : gorunen.delete(x.target.id)), {rootMargin: '80px'});
['kadro', 'erime', 'atolye'].forEach(i => goz.observe($('#' + i)));

/* -- erime ------------------------------------------------------------------- */
const ec = new Cat(), ectx = $('#erime-tuval').getContext('2d');
ec.nap_after = 1e9; ec.lock = .9;
for (let i = 0; i < 90; i++) ec.update(1 / 60, [0, 0], 0);
let erit = az ? 1 : 0, eritHedef = az ? 1 : 0, eritGoruldu = az, cevir = null, donus = .9;
$('#erit').addEventListener('input', e => { eritHedef = e.target.value / 100; eritGoruldu = true; $('#erit-deger').textContent = e.target.value; });
const et = $('#erime-tuval');
et.addEventListener('pointerdown', e => { cevir = e.clientX; et.setPointerCapture(e.pointerId); });
et.addEventListener('pointermove', e => { if (cevir !== null) { donus -= (e.clientX - cevir) * .011; cevir = e.clientX; } });
et.addEventListener('pointerup', () => cevir = null); et.addEventListener('pointercancel', () => cevir = null);
et.addEventListener('keydown', e => { if (e.key === 'ArrowLeft') donus += .25; else if (e.key === 'ArrowRight') donus -= .25; else return; e.preventDefault(); });
function erimeCiz(t, dt) {
  const r = et.getBoundingClientRect();
  if (!eritGoruldu && r.top < innerHeight * .45) { eritGoruldu = true; eritHedef = 1; }
  erit = lerp(erit, eritHedef, 1 - Math.exp(-(eritHedef === 1 && erit < .98 ? 1.6 : 9) * dt));
  if (cevir === null && !az) donus += dt * .22;
  ec.lock = donus; ec.next_fidget = 9;
  ec.update(dt, [0, 0], 0);
  if (!tembel.az()) ressam.ciz(ectx, ec, kim, 900 * kalite, erit);
}

/* -- atölye ------------------------------------------------------------------ */
const RENK = {tuy: 'Tüy', golge: 'Gölge', acik: 'Karın', desen: 'Desen', tasma: 'Tasma', goz: 'Göz', zemin: 'Sahne'};
const BICIM = {bas: 'Baş', govde: 'Tombulluk', kulak_boy: 'Kulak boyu', kulak_en: 'Kulak eni', kulak_yuvarlak: 'Kulak yuvarlaklığı', kuyruk_boy: 'Kuyruk boyu', kuyruk_kalin: 'Kuyruk kalınlığı', kuyruk_kabarik: 'Kuyruk kabarıklığı'};
const DESEN = {cizgi: 'Çizgi', benek: 'Benek', maske: 'Yüz maskesi', corap: 'Çorap', halka: 'Kuyruk halkası'};
const kopya = o => JSON.parse(JSON.stringify(o));
const taslak = kopya(karakterler.find(k => k.slug === 'kizilcik') || karakterler[0]);
taslak.renkler = {tuy: '#c9764a', golge: '#ad5d36', acik: '#ffe9d2', desen: '#7d3a22', tasma: '#3aa39a', goz: '#3b2620', zemin: '#2c4a7c'};
Object.assign(taslak.bicim, {kulak_boy: 1.1, kuyruk_kabarik: .7}); Object.assign(taslak.desen, {cizgi: 1, corap: 1, maske: .8});
const temel = $('#a-temel');
karakterler.forEach(k => temel.append(new Option(k.ad, k.slug)));
temel.prepend(new Option('Tarçın (örnek)', ''));
temel.value = '';
const alan = {};
for (const [k, ad] of Object.entries(RENK)) {
  const l = document.createElement('label'), i = Object.assign(document.createElement('input'), {type: 'color'});
  l.append(i, Object.assign(document.createElement('span'), {textContent: ad})); $('#a-renkler').append(l);
  alan['renkler.' + k] = i; i.addEventListener('input', () => { taslak.renkler[k] = i.value; yenile(); });
}
for (const [grup, adlar, yer] of [['bicim', BICIM, '#a-bicim'], ['desen', DESEN, '#a-desen']]) for (const [k, ad] of Object.entries(adlar)) {
  const [, lo, hi] = sinirlar[grup][k], l = document.createElement('label');
  const i = Object.assign(document.createElement('input'), {type: 'range', min: lo, max: hi, step: .01});
  l.append(Object.assign(document.createElement('span'), {textContent: ad}), i); $(yer).append(l);
  alan[grup + '.' + k] = i; i.addEventListener('input', () => { taslak[grup][k] = +i.value; yenile(); });
}
{
  const l = document.createElement('label'), s = document.createElement('select');
  [['desen', 'Desen rengi'], ['acik', 'Karın rengi'], ['yok', 'Tüyle aynı']].forEach(([v, a]) => s.append(new Option(a, v)));
  l.append(Object.assign(document.createElement('span'), {textContent: 'Kuyruk ucu'}), s); $('#a-desen').append(l);
  alan['desen.kuyruk_ucu'] = s; s.addEventListener('change', () => { taslak.desen.kuyruk_ucu = s.value; yenile(); });
}
function doldur() { for (const [k, i] of Object.entries(alan)) { const [g, a] = k.split('.'); i.value = taslak[g][a]; } yenile(); }
temel.addEventListener('change', () => { const k = karakterler.find(x => x.slug === temel.value); if (!k) return; for (const g of ['renkler', 'bicim', 'desen']) taslak[g] = kopya(k[g]); doldur(); });
const hex = (h, s, l) => { const f = n => { const k = (n + h / 30) % 12; return Math.round(255 * (l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, '0'); }; return '#' + f(0) + f(8) + f(4); };
$('#a-zar').addEventListener('click', () => {
  const r = Math.random, h = r() * 360, l = .5 + r() * .25, s = .3 + r() * .5, karsi = (h + 140 + r() * 80) % 360;
  taslak.renkler = {tuy: hex(h, s, l), golge: hex(h, s * .95, l * .84), acik: hex(h, .7, .93), desen: hex(h, s, l * .62), tasma: hex(karsi, .6, .42), goz: '#3b2620', zemin: hex(karsi, .45, .28)};
  for (const g of ['bicim', 'desen']) for (const [k, [std, lo, hi]] of Object.entries(sinirlar[g])) taslak[g][k] = Math.round((g === 'desen' ? (r() < .5 ? 0 : r()) : lerp(std, lo + r() * (hi - lo), .6)) * 100) / 100;
  taslak.desen.kuyruk_ucu = ['desen', 'acik', 'yok'][Math.floor(r() * 3)];
  temel.value = ''; doldur(); vk.act('hop');
});
const slug = s => s.toLocaleLowerCase('tr').replace(/[çğıöşü]/g, c => 'cgiosu'['çğıöşü'.indexOf(c)]).normalize('NFD').replace(/[^a-z0-9]+/g, '-').replace(/^[-0-9]+|-+$/g, '').slice(0, 24);
const uzak = (a, b) => { const x = rgb(a), y = rgb(b); return Math.sqrt([.3, .59, .11].reduce((s, w, i) => s + w * (x[i] - y[i]) ** 2, 0)); };
function dosya() {
  const r = {ad: $('#a-ad').value.trim(), slogan: $('#a-slogan').value.trim(), yapan: $('#a-yapan').value.trim().replace(/^@/, ''), renkler: taslak.renkler, bicim: {}, desen: {}};
  for (const g of ['bicim', 'desen']) for (const [k, [std]] of Object.entries(sinirlar[g])) if (Math.abs(taslak[g][k] - std) > .004) r[g][k] = Math.round(taslak[g][k] * 100) / 100;
  if (taslak.desen.kuyruk_ucu !== 'desen') r.desen.kuyruk_ucu = taslak.desen.kuyruk_ucu;
  for (const g of ['bicim', 'desen']) if (!Object.keys(r[g]).length) delete r[g];
  const ad = slug(r.ad), k = taslak.renkler, hata = [];
  if (ad.length < 2) hata.push('Karaktere en az iki harfli bir ad ver.');
  if (karakterler.some(x => x.slug === ad)) hata.push('Bu ad kadroda var, başka bir ad dene.');
  if (!r.slogan) hata.push('Huyunu tek cümleyle yaz.');
  if (!/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/i.test(r.yapan)) hata.push('GitHub adını yaz; karakterinin altında o görünecek.');
  if (uzak(k.tuy, k.zemin) < .12) hata.push('Sahne rengi tüye çok yakın, karakter kayboluyor.');
  if (uzak(k.tuy, k.tasma) < .1) hata.push('Tasma tüyle aynı renkte, görünmüyor.');
  if (uzak(k.goz, k.tuy) < .15) hata.push('Gözler tüyün içinde kayboluyor.');
  return {ad: ad || 'karakter', metin: JSON.stringify(r, null, 2) + '\n', hata};
}
function yenile() {
  const d = dosya(), pr = $('#a-pr');
  $('.vitrin').style.setProperty('--sahne', taslak.renkler.zemin);
  $('#a-sorunlar').replaceChildren(...d.hata.map(h => Object.assign(document.createElement('li'), {textContent: h})));
  pr.href = `https://github.com/${depo}/new/main/karakterler?filename=${d.ad}.json&value=${encodeURIComponent(d.metin)}`;
  pr.setAttribute('aria-disabled', d.hata.length > 0);
}
['#a-ad', '#a-yapan', '#a-slogan'].forEach(s => $(s).addEventListener('input', yenile));
$('#ayarlar').addEventListener('submit', e => e.preventDefault());
$('#a-pr').addEventListener('click', e => { const h = dosya().hata; if (h.length) { e.preventDefault(); bildir(h[0]); } });
$('#a-indir').addEventListener('click', () => { const d = dosya(), a = Object.assign(document.createElement('a'), {download: d.ad + '.json', href: URL.createObjectURL(new Blob([d.metin], {type: 'application/json'}))}); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); });
$('#a-kopya').addEventListener('click', async () => { try { await navigator.clipboard.writeText(dosya().metin); bildir('Dosya panoya kopyalandı.'); } catch { bildir('Kopyalanamadı, dosyayı indirebilirsin.'); } });
const vk = new Cat(), vctx = $('#vitrin-tuval').getContext('2d');
vk.nap_after = 1e9;
let poz = 'otur', vx = 0;
$('#pozlar').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  poz = b.dataset.poz; $$('#pozlar button').forEach(x => x.setAttribute('aria-pressed', x === b));
  vk.nap_after = poz === 'uyu' ? .5 : 1e9; vk.lock = poz === 'arka' ? -2.1 : poz === 'otur' ? 1.1 : null;
});
vk.lock = 1.1;
function vitrinCiz(t, dt) {
  if (poz === 'kos') vx += 620 * dt;
  vk.next_fidget = 9;
  vk.update(dt, [vx, 0], 0);
  if (!tembel.az()) ressam.ciz(vctx, vk, taslak, 900 * kalite);
}

/* -- ufak işler --------------------------------------------------------------- */
let bz = 0;
function bildir(m) { const b = $('#bildirim'); b.textContent = m; b.classList.add('acik'); clearTimeout(bz); bz = setTimeout(() => b.classList.remove('acik'), 2600); }
$$('[data-depo]').forEach(a => a.href = `https://github.com/${depo}${a.dataset.depo}`);
$$('[data-depo-ad]').forEach(a => a.textContent = depo);
const os = /Windows/.test(navigator.userAgent) ? 'win' : /Mac/.test(navigator.userAgent) && !navigator.maxTouchPoints ? 'mac' : /Linux/.test(navigator.userAgent) && !/Android/.test(navigator.userAgent) ? 'linux' : '';
if (os) $(`[data-os=${os}]`).classList.add('senin');
const durdur = $('#durdur');
function dur(v) { duruyor = v; durdur.setAttribute('aria-pressed', v); durdur.textContent = v ? 'Kediyi çağır' : 'Kediyi durdur'; tuval.style.visibility = v ? 'hidden' : ''; }
durdur.addEventListener('click', () => dur(!duruyor));
if (az) dur(true);
const kaydir = () => document.body.classList.toggle('asagida', scrollY > innerHeight * .7);
addEventListener('scroll', kaydir, {passive: true}); kaydir();

/* -- döngü -------------------------------------------------------------------- */
let son = 0, saat = 0;
function kare(ms) {
  requestAnimationFrame(kare);
  const ham = (ms - son) / 1000, dt = clamp(ham, .001, .05);
  son = ms; saat += dt;
  // Zayıf ekran kartında çözünürlüğü düşür. Süreye bakılır, kare sayısına değil: 3 fps'te 40 kare beklenmez.
  if (ressam.hazir && !document.hidden) {
    yavas = clamp(yavas + (ham > .024 ? Math.min(ham, .5) : -ham * .5), 0, 2);
    if (yavas > .7 && kalite > .3) { kalite = Math.max(.3, kalite * (ham > .08 ? .5 : .8)); yavas = 0; }
  }
  canli(saat, dt);
  if (gorunen.has('erime')) erimeCiz(saat, dt);
  if (gorunen.has('atolye')) vitrinCiz(saat, dt);
  if (gorunen.has('kadro')) for (const s of seritler) {
    if (s.cizildi && !s.ustunde && !s.c.action) continue;
    if (s.cizildi || s.ustunde) { s.c.next_fidget = 9; s.c.update(dt, [0, 0], 0); s.c.sounds = []; }
    if (ressam.ciz(s.ctx, s.c, s.k, 480 * kalite)) s.cizildi = true;
  }
}
tema(kim); doldur();
document.fonts.ready.then(() => { okYer.x = -200; });
kacis = 4;
requestAnimationFrame(kare);
window.PATIMLEC = {kedi, ressam, tema, karakterler, get durum() { return {kalite, bulunan: [...bulunan], hazir: ressam.hazir, kim: kim.slug}; }};
})();
