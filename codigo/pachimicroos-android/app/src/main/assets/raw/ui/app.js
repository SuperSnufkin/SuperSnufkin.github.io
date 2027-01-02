// PachiRAW - interfaz. Copyright (C) 2026 Israel G. Bistrain y Pachi. GPL-3.0-or-later
'use strict';
const $ = s => document.querySelector(s), N = window.Nativo;
const el = (t, c, h) => { const e = document.createElement(t); if (c) e.className = c; if (h != null) e.innerHTML = h; return e; };
const txt = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const lim = (x, a, b) => Math.min(b, Math.max(a, x));
const RUTA = N.rutaMini(), mini = (id, v) => `${RUTA}${id}.jpg?${v || 0}`;
const NOMBRES = N.nombres().split(',').filter(Boolean), IDX = Object.fromEntries(NOMBRES.map((n, i) => [n, i]));
const CP = 16, CL = 1 + 2 * CP, MM = 8, ML = 16, LARGO = NOMBRES.length + 4 * CL + 1 + MM * ML;

// ---------- Definicion de los controles: nombre, clave, min, max, paso, defecto, fondo ----------
const TEMP = 'linear-gradient(90deg,#4d7fe0,#d9d9d9,#e8a13c)', MAT = 'linear-gradient(90deg,#4fae5c,#d9d9d9,#c659b8)', TONO = 'linear-gradient(90deg,#ff7a94,#e89a3c,#b8b030,#3fbf6a,#2fb8c0,#6a92ff,#c07cf0,#ff7a94)';
const BAND = [['Rojos', '#e0483e'], ['Naranjas', '#ea8a2c'], ['Amarillos', '#e3c42e'], ['Verdes', '#4faa46'], ['Aguamarinas', '#2fb3ac'], ['Azules', '#3f74e0'], ['Púrpuras', '#8a5be0'], ['Magentas', '#d24bb0']];
const C = {
  luz: [['Exposición', 'ev', -5, 5, .05, 0], ['Contraste', 'co', -100, 100, 1, 0], ['Altas luces', 'al', -100, 100, 1, 0], ['Sombras', 'so', -100, 100, 1, 0], ['Blancos', 'bl', -100, 100, 1, 0], ['Negros', 'ne', -100, 100, 1, 0]],
  color: [['Temperatura', 'te', 2000, 12000, 50, 0, TEMP], ['Matiz', 'ma', -100, 100, 1, 0, MAT], ['Intensidad', 'vi', -100, 100, 1, 0], ['Saturación', 'sa', -100, 100, 1, 0]],
  efectos: [['Textura', 'tx', -100, 100, 1, 0], ['Claridad', 'cl', -100, 100, 1, 0], ['Quitar neblina', 'nb', -100, 100, 1, 0], ['Viñeta', 'vn', -100, 100, 1, 0], ['Alcance', 'vm', 0, 100, 1, 50], ['Grano', 'gr', 0, 100, 1, 0], ['Tamaño grano', 'gt', 0, 100, 1, 30]],
  detalle: [['Nitidez', 'ni', 0, 150, 1, 40], ['Radio', 'nr', .5, 3, .1, 1], ['Máscara', 'nm', 0, 100, 1, 10], ['Ruido', 'rl', 0, 100, 1, 0], ['Ruido de color', 'rc', 0, 100, 1, 25]],
  optica: [['Distorsión', 'di', -100, 100, 1, 0], ['Viñeta lente', 'vo', -100, 100, 1, 0], ['Halo rojo/cian', 'car', -100, 100, 1, 0], ['Halo azul/amar.', 'cab', -100, 100, 1, 0]],
  encuadre: [['Enderezar', 'gi', -45, 45, .1, 0], ['Vertical', 'pv', -100, 100, 1, 0], ['Horizontal', 'ph', -100, 100, 1, 0]]
};
const DEF = { te: 0, br: .3, bg: .59, bb: .11, bn: 0, perfil: 0, rot: 0, fh: 0, fv: 0 };
Object.values(C).flat().forEach(r => DEF[r[1]] = r[5]);
for (let i = 0; i < 8; i++) for (const k of 'hslb') DEF[k + i] = 0;
for (const z of ['gs', 'gm', 'ga']) { DEF[z + 'h'] = z === 'ga' ? 60 : 220; DEF[z + 's'] = 0; DEF[z + 'l'] = 0; }
const PERFILES = ['Natural', 'Intenso', 'Plano', 'Lineal'];
const GEO = ['gi', 'pv', 'ph', 'di', 'car', 'cab', 'vo', 'rot', 'fh', 'fv'];
const FICHAS = [['luz', 'Luz', 'M12 7a5 5 0 100 10 5 5 0 000-10zM12 1v3M12 20v3M1 12h3M20 12h3M4 4l2 2M18 18l2 2M20 4l-2 2M6 18l-2 2'], ['color', 'Color', 'M12 3s7 7 7 12a7 7 0 01-14 0c0-5 7-12 7-12z'], ['curva', 'Curva', 'M3 3v18h18M4 20C13 19 11 6 20 5'], ['mezcla', 'Mezcla', 'M9 14a6 6 0 100-12 6 6 0 000 12zM15 22a6 6 0 100-12 6 6 0 000 12z'], ['efectos', 'Efectos', 'M12 3v18M3 12h18M6 6l12 12M18 6L6 18'], ['detalle', 'Detalle', 'M12 4L3 20h18z'], ['encuadre', 'Encuadre', 'M7 2v15h15M2 7h15v15'], ['mascaras', 'Máscaras', 'M3 5h18v14H3zM12 9a3 3 0 100 6 3 3 0 000-6'], ['optica', 'Óptica', 'M12 3a9 9 0 100 18 9 9 0 000-18zM12 8a4 4 0 100 8 4 4 0 000-8'], ['marca', 'Marca', 'M4 20h16M6 16L12 4l6 12M8.2 12h7.6'], ['preajustes', 'Preajustes', 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z']];
const PRE = [
  ['Color vivo', { vi: 35, co: 12, cl: 10, al: -20, so: 15 }], ['Color suave', { co: -18, sa: -12, so: 25, al: -25, ne: 12 }], ['Atardecer', { vi: 20, gas: 30, gah: 60, gss: 18, gsh: 300, so: 12 }], ['Cine frío', { gss: 35, gsh: 215, gas: 22, gah: 58, co: 10, sa: -8 }], ['Retrato', { tx: -18, cl: -8, so: 18, al: -18, l1: 12, s1: -8 }], ['Paisaje', { nb: 18, cl: 18, vi: 25, al: -35, so: 22, s3: 10, l5: -15 }], ['Noche', { al: -45, so: 20, ne: -10, rl: 35, rc: 50, vi: 10 }],
  ['B/N clásico', { bn: 1, co: 15, cl: 10 }], ['B/N dramático', { bn: 1, br: .75, bg: .3, bb: -.05, b5: -40, co: 40, cl: 28, vn: -20 }], ['B/N calle', { bn: 1, co: 30, cl: 22, tx: 15, gr: 38, gt: 35, ne: -15 }], ['B/N suave', { bn: 1, co: -15, so: 25, al: -20 }], ['Sepia', { bn: 1, gsh: 68, gss: 32, gmh: 72, gms: 28, co: 8 }], ['Selenio', { bn: 1, gsh: 320, gss: 16, gmh: 310, gms: 7, co: 14 }]
];
const FILTROS = [['Neutro', '#9a9a9a', .3, .59, .11, 0], ['Amarillo', '#f0c419', .42, .56, .02, -12], ['Naranja', '#ea7a1a', .62, .4, -.02, -25], ['Rojo', '#cf2323', .95, .12, -.07, -45], ['Verde', '#2f8f3f', .12, .82, .06, 0], ['Azul', '#2c56c8', .08, .22, .7, 15]];
const LUZ_WB = [['Según la toma', 0, 0], ['Día', 5500, 5], ['Nublado', 6500, 5], ['Sombra', 7500, 8], ['Tungsteno', 2850, 0], ['Fluorescente', 3900, 20], ['Flash', 5900, 0]];

// ---------- Estado ----------
let fotos = [], sel = null, foto = null, info = null, E = null, hist = [], pos = 0, ficha = 'luz', antes = false, avisar = false, modo = null, canal = 0, banda = 5, subMez = 0, zona = 0, mSel = -1, med = [1, 1], lista = false;
let vista = { z: 1, x: .5, y: .5 }, R = { x: 0, y: 0, w: 1, h: 1 }, ptoSel = -1, ultHist = null;
const jp = () => foto && foto.jpg;
const def = (k, j) => j && (k === 'ni' || k === 'rc') ? 0 : DEF[k];
const nuevo = () => ({ a: {}, c: [[], [], [], []], m: [], r: [0, 0, 1, 1], asp: 0 });
const v = k => { const x = E.a[k]; if (x != null) return x; if (k === 'te') return info ? info.te : 5500; if (k === 'ma' && !E.a.te) return info ? info.ma : 0; return def(k, jp()); };
function pon(k, x) {
  if ((k === 'te' || k === 'ma') && !E.a.te) { E.a.te = info.te; E.a.ma = info.ma; }
  if (x === def(k, jp()) && k !== 'te' && k !== 'ma') delete E.a[k]; else E.a[k] = x;
}
const leeEd = s => { try { return Object.assign(nuevo(), JSON.parse(s)); } catch (e) { return nuevo(); } };
function aplana(ed, j, o = {}) {
  const p = new Float32Array(LARGO);
  for (const k in DEF) if (k in IDX) p[IDX[k]] = ed.a[k] != null ? ed.a[k] : def(k, j);
  const r = o.sinRecorte ? [0, 0, 1, 1] : ed.r; ['cx0', 'cy0', 'cx1', 'cy1'].forEach((k, i) => p[IDX[k]] = r[i]);
  if (o.antes) { for (const k in DEF) if (k in IDX && !GEO.includes(k)) p[IDX[k]] = def(k, j); }
  else {
    ed.c.forEach((c, i) => { const q = NOMBRES.length + i * CL; if (c.length > 1) { p[q] = c.length; c.forEach((t, n) => { p[q + 1 + 2 * n] = t[0]; p[q + 2 + 2 * n] = t[1]; }); } });
    let q = NOMBRES.length + 4 * CL; p[q++] = ed.m.length; ed.m.forEach((m, i) => m.forEach((x, n) => p[q + i * ML + n] = x));
  }
  if (o.aviso) p[IDX.aviso] = 1; if (o.masc != null) p[IDX.vermasc] = o.masc + 1;
  return Array.from(p, x => +x.toFixed(5)).join(',');
}

// ---------- Vista: la foto la dibuja la parte nativa debajo de esta pagina ----------
const escena = $('#escena'), DPR = () => window.devicePixelRatio || 1;
const opc = () => ({ sinRecorte: modo === 'encuadre', antes, aviso: avisar && !antes, masc: modo === 'mascaras' && mSel >= 0 && verMasc ? mSel : null });
let verMasc = false, pend = 0;
function coloca() {
  const b = escena.getBoundingClientRect(), W = b.width, H = b.height, mg = modo === 'encuadre' ? 22 : 0; let k = Math.min((W - 2 * mg) / med[0], (H - 2 * mg) / med[1]);
  const w = med[0] * k * vista.z, h = med[1] * k * vista.z;
  vista.x = w <= W ? .5 : lim(vista.x, W / 2 / w, 1 - W / 2 / w); vista.y = h <= H ? .5 : lim(vista.y, H / 2 / h, 1 - H / 2 / h);
  R = { x: W / 2 - vista.x * w, y: H / 2 - vista.y * h, w, h, W, H, uno: 1 / DPR() / k };
  const d = DPR(); N.rect((b.left + R.x) * d, (b.top + R.y) * d, w * d, h * d, b.left * d, b.top * d, W * d, H * d);
  const pv = $('#previa'); pv.style.cssText = `left:${R.x}px;top:${R.y}px;width:${w}px;height:${h}px`;
  pintaMarca(); $('#zoomv').hidden = vista.z < 1.02; $('#zoomv').textContent = Math.round(vista.z / R.uno * 100) + ' %';
  dibujaCapa();
}
function medida() { med = N.medida(aplana(E, jp(), opc())).split(',').map(Number); }
function revela() { if (!lista || pend) return; pend = requestAnimationFrame(() => { pend = 0; revelaYa(); }); }
function revelaYa() { if (!lista) return; const d = DPR(), k = Math.min(R.W / med[0], R.H / med[1]) * d, bw = Math.max(1, Math.round(med[0] * Math.min(1, k))), bh = Math.max(1, Math.round(med[1] * Math.min(1, k)));
  let q = [0, 0, 0, 0, 0, 0]; if (vista.z > 1.02) { const x0 = Math.max(0, -R.x / R.w), y0 = Math.max(0, -R.y / R.h), x1 = Math.min(1, (R.W - R.x) / R.w), y1 = Math.min(1, (R.H - R.y) / R.h), pw = (x1 - x0) * R.w * d, ph = (y1 - y0) * R.h * d; q = [x0, y0, x1 - x0, y1 - y0, Math.round(pw), Math.round(ph)]; }
  N.revelar(aplana(E, jp(), opc()), bw, bh, ...q); }
let tGuarda = 0;
function cambio(geo) { if (geo) { medida(); coloca(); } revela(); pintaBotones(); clearTimeout(tGuarda); tGuarda = setTimeout(guarda, 700); }
function guarda() { clearTimeout(tGuarda); if (foto && E) N.guardar(foto.id, JSON.stringify(E)); }
function marca() { const s = JSON.stringify(E); if (hist[pos] === s) return; hist = hist.slice(0, pos + 1); hist.push(s); if (hist.length > 80) hist.shift(); pos = hist.length - 1; pintaBotones(); }
function salta(n) { if (!hist[pos + n]) return; pos += n; E = leeEd(hist[pos]); mSel = Math.min(mSel, E.m.length - 1); cambio(true); pintaPanel(); }
function pintaBotones() { $('#eDes').disabled = pos < 1; $('#eReh').disabled = pos >= hist.length - 1; const bn = v('bn') > .5; $('#rBN').classList.toggle('on', bn); $('#rBN').setAttribute('aria-pressed', bn); $('#rPerfil').textContent = jp() ? 'Foto JPG' : 'Perfil: ' + PERFILES[v('perfil')]; $('#histo').classList.toggle('on', avisar); }

// ---------- Histograma ----------
function pintaHist(h) {
  ultHist = h; const c = $('#histo canvas'), g = c.getContext('2d'), W = c.width, H = c.height; g.clearRect(0, 0, W, H); const s = (o) => { const r = []; for (let i = 0; i < 128; i++) r.push(Math.sqrt(h[o + 2 * i] + h[o + 2 * i + 1])); return r; };
  const bn = E && v('bn') > .5 && !antes && !v('gss') && !v('gms') && !v('gas'), L = bn ? [[s(768), '#d6d6d6']] : [[s(0), '#d0443e'], [s(256), '#3d9a4c'], [s(512), '#4468d8']];
  const t = [].concat(...L.map(x => x[0].slice(1, -1))).sort((a, b) => a - b), mx = Math.max(1, t[Math.floor(t.length * .985)] * 1.12); g.globalCompositeOperation = 'lighter';
  for (const [r, col] of L) { g.fillStyle = col; g.beginPath(); g.moveTo(0, H); r.forEach((y, i) => g.lineTo(i / 127 * W, H - Math.min(1, y / mx) * H)); g.lineTo(W, H); g.fill(); }
  g.globalCompositeOperation = 'source-over'; const tot = h.slice(768).reduce((a, b) => a + b, 0) || 1, m = (o, i) => Math.max(h[i], h[256 + i], h[512 + i]) / tot; g.fillStyle = '#5b8cff'; if (Math.min(h[0], h[256], h[512]) / tot > .001) g.fillRect(0, 0, 14, 14); g.fillStyle = '#ff5b4d'; if (m(0, 255) > .001) g.fillRect(W - 14, 0, 14, 14);
  if (ficha === 'curva') fondoCurva();
}

// ---------- Deslizador: se arrastra desde cualquier punto, el valor se toca para escribirlo ----------
const fmt = (r, x) => r[1] === 'te' ? Math.round(x) + ' K' : (r[2] < 0 && x > 0 ? '+' : '') + (r[4] < .1 ? x.toFixed(2) : r[4] < 1 ? x.toFixed(1) : Math.round(x)) + (r[1] === 'gi' ? '°' : '');
function desliza(r, lee, escribe, fin) {
  const f = el('div', 'cont'), n = el('span', '', txt(r[0])), p = el('div', 'pista', '<u></u><b></b>'), b = el('button', 'val'); f.append(n, p, b); if (r[6]) p.style.setProperty('--g', r[6]);
  p.tabIndex = 0; p.setAttribute('role', 'slider'); p.setAttribute('aria-label', r[0]); p.setAttribute('aria-valuemin', r[2]); p.setAttribute('aria-valuemax', r[3]); b.setAttribute('aria-label', 'Escribir valor de ' + r[0]);
  const u = p.children[0], c = p.children[1], pc = x => (lim(x, r[2], r[3]) - r[2]) / (r[3] - r[2]) * 100, pinta = () => { const x = +lee(), a = pc(x), z = pc(r[2] < 0 ? 0 : r[2]); c.style.left = a + '%'; if (r[6]) u.style.width = 0; else { u.style.left = Math.min(a, z) + '%'; u.style.width = Math.abs(a - z) + '%'; } b.textContent = fmt(r, x); p.setAttribute('aria-valuenow', x); p.setAttribute('aria-valuetext', fmt(r, x)); };
  const pone = x => { x = lim(Math.round(x / r[4]) * r[4], r[2], r[3]); x = +x.toFixed(3); if (Math.abs(x) < 1e-6) x = 0; if (x !== +lee()) { escribe(x); pinta(); return true; } };
  let a = null, ut = 0; const cero = () => { escribe(r[5], true); pinta(); fin && fin(); };
  p.onpointerdown = e => { a = { x: e.clientX, y: e.clientY, v: +lee(), w: p.clientWidth, m: false }; p.setPointerCapture(e.pointerId); };
  p.onpointermove = e => { if (!a) return; const d = e.clientX - a.x; if (!a.m && Math.abs(d) < 4) return; if (!a.m) { a.m = true; a.x = e.clientX; return; } pone(a.v + d / a.w * (r[3] - r[2])); };
  p.onpointerup = () => { if (a && a.m) fin && fin(); else if (a) { const t = Date.now(); if (t - ut < 350) { cero(); ut = 0; } else ut = t; } a = null; }; p.onpointercancel = () => { if (a && a.m) fin && fin(); a = null; };
  p.onkeydown = e => { const s = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key]; if (s) { e.preventDefault(); if (pone(+lee() + s * r[4])) fin && fin(); } };
  n.ondblclick = cero; b.onclick = () => teclado(r, +lee(), x => { pone(x); fin && fin(); }, cero); pinta(); f.pinta = pinta; return f;
}
function teclado(r, x, ok, cero) {
  hoja(`<h2>${txt(r[0])}</h2><input id="tv" type="text" inputmode="decimal" aria-label="${txt(r[0])}" value="${+(+x).toFixed(2)}"><p>De ${r[2]} a ${r[3]}</p><div class="par"><button class="gris" id="t0">Restablecer</button><button class="claro" id="t1">Aplicar</button></div>`);
  const i = $('#tv'); i.focus(); i.select(); const ap = () => { const n = parseFloat(i.value.replace(',', '.')); cierra(); if (!isNaN(n)) ok(n); }; $('#t1').onclick = ap; i.onkeydown = e => { if (e.key === 'Enter') ap(); }; $('#t0').onclick = () => { cierra(); cero(); };
}
const ajuste = (r, geo) => desliza(r, () => v(r[1]), (x, cero) => { if (cero && (r[1] === 'te' || r[1] === 'ma')) { if (r[1] === 'te') { delete E.a.te; delete E.a.ma; } else pon('ma', info.ma); pintaPanel(); } else pon(r[1], x); if (geo) ajustaRecorte(); cambio(geo); }, marca);

// ---------- Paneles ----------
const caja = () => $('#controles'), chip = (t, on, f) => { const b = el('button', 'past' + (on ? ' on' : ''), txt(t)); b.setAttribute('aria-pressed', !!on); b.onclick = f; return b; };
function tira(...x) { const d = el('div', 'tira'); d.append(...x); return d; }
function pintaPanel() {
  const c = caja(), y = c.scrollTop; c.textContent = ''; PANEL[ficha](c); c.scrollTop = y; [...$('#fichas').children].forEach(b => { b.classList.toggle('on', b.dataset.f === ficha); b.setAttribute('aria-pressed', b.dataset.f === ficha); }); dibujaCapa(); pintaBotones();
}
const PANEL = {
  luz: c => C.luz.forEach(r => c.append(ajuste(r))),
  color: c => {
    if (v('bn') > .5) { PANEL.bn(c); return; }
    c.append(tira(chip('Cuentagotas', modo === 'gotero', () => { modo = modo === 'gotero' ? null : 'gotero'; avisa(modo ? 'Toca algo gris o blanco en la foto' : ''); pintaPanel(); }), ...LUZ_WB.map(([n, t, m]) => chip(n, t ? E.a.te === t && E.a.ma === m : !E.a.te, () => { if (t) { E.a.te = t; E.a.ma = m; } else { delete E.a.te; delete E.a.ma; } cambio(); marca(); pintaPanel(); }))));
    C.color.forEach(r => c.append(ajuste(r))); PANEL.grad(c);
  },
  grad: c => { c.append(el('div', 'tit', v('bn') > .5 ? 'Virado' : 'Gradación de color')); const Z = [['Sombras', 'gs'], ['Medios', 'gm'], ['Luces', 'ga']]; c.append(tira(...Z.map((z, i) => chip(z[0], zona === i, () => { zona = i; pintaPanel(); })))); const z = Z[zona][1]; [['Tono', z + 'h', 0, 360, 1, DEF[z + 'h'], TONO], ['Fuerza', z + 's', 0, 100, 1, 0], ['Luz', z + 'l', -100, 100, 1, 0]].forEach(r => c.append(ajuste(r))); },
  bn: c => {
    c.append(el('div', 'tit', 'Filtro de color sobre el lente')); c.append(tira(...FILTROS.map(f => { const on = Math.abs(v('br') - f[2]) < .01 && Math.abs(v('bg') - f[3]) < .01, b = chip(f[0], on, () => { pon('br', f[2]); pon('bg', f[3]); pon('bb', f[4]); pon('b5', f[5]); cambio(); marca(); pintaPanel(); }); b.prepend(el('i', '', '')); b.firstChild.style.cssText = `width:16px;height:16px;border-radius:50%;background:${f[1]}`; return b; })));
    c.append(el('div', 'tit', 'Claridad de cada color')); BAND.forEach((b, i) => c.append(ajuste([b[0], 'b' + i, -100, 100, 1, 0, `linear-gradient(90deg,#111,${b[1]},#fff)`]))); PANEL.grad(c);
  },
  mezcla: c => {
    if (v('bn') > .5) { PANEL.bn(c); return; }
    c.append(tira(...BAND.map((b, i) => { const x = el('button', 'bola' + (banda === i ? ' on' : ''), '<i></i>'); x.style.setProperty('--c', b[1]); x.setAttribute('aria-label', b[0]); x.setAttribute('aria-pressed', banda === i); x.onclick = () => { banda = i; pintaPanel(); }; return x; }))); c.append(el('div', 'tit', BAND[banda][0]));
    const a = BAND[(banda + 7) % 8][1], m = BAND[banda][1], z = BAND[(banda + 1) % 8][1]; [['Tono', 'h' + banda, -100, 100, 1, 0, `linear-gradient(90deg,${a},${m},${z})`], ['Saturación', 's' + banda, -100, 100, 1, 0, `linear-gradient(90deg,#8a8a8a,${m})`], ['Luminancia', 'l' + banda, -100, 100, 1, 0, `linear-gradient(90deg,#111,${m},#fff)`]].forEach(r => c.append(ajuste(r)));
  },
  efectos: c => C.efectos.forEach(r => c.append(ajuste(r))),
  detalle: c => { C.detalle.forEach(r => c.append(ajuste(r))); c.append(el('div', 'tit', 'Para verlo bien, toca dos veces la foto y amplía al 100 %.')); },
  optica: c => { C.optica.forEach(r => c.append(ajuste(r, r[1] === 'di'))); c.append(el('div', 'tit', 'Si el DNG trae la corrección del lente, ya está aplicada.')); },
  curva: c => {
    const d = el('div'); d.id = 'curva'; d.innerHTML = '<svg viewBox="0 0 256 256" preserveAspectRatio="none" role="img" aria-label="Curva de tonos"><path id="cf" fill="#3a3a3c"/><path d="M64 0V256M128 0V256M192 0V256M0 64H256M0 128H256M0 192H256" stroke="#38383a" vector-effect="non-scaling-stroke"/><path d="M0 256L256 0" stroke="#5a5a5c" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/><path id="cl" fill="none" stroke-width="2.5" vector-effect="non-scaling-stroke"/></svg><div class="lado"></div>'; c.append(d);
    [['Luma', '#ededed'], ['Rojo', '#ff9a92'], ['Verde', '#8fdc9a'], ['Azul', '#a9bcff']].forEach((q, i) => { const b = chip(q[0], canal === i, () => { canal = i; ptoSel = -1; pintaPanel(); }); if (canal !== i) b.style.color = q[1]; d.lastChild.append(b); }); const z = chip('Borrar', false, () => { E.c[canal] = []; ptoSel = -1; cambio(); marca(); pintaPanel(); }); d.lastChild.append(z, el('p', '', '')); d.lastChild.lastChild.id = 'cv'; gestosCurva(d.firstChild); dibujaCurva(); if (ultHist) fondoCurva();
  },
  encuadre: c => {
    c.append(tira(chip('Línea guía', modoG, () => { modoG = !modoG; avisa(modoG ? 'Traza una línea sobre el horizonte o una pared' : ''); pintaPanel(); }), ...[['Libre', 0], ['Original', -1], ['1:1', 1], ['4:5', .8], ['3:2', 1.5], ['4:3', 4 / 3], ['16:9', 16 / 9], ['9:16', 9 / 16]].map(q => chip(q[0], E.asp === q[1], () => aspecto(q[1])))));
    c.append(tira(chip('Girar', 0, () => gira90()), chip('Espejo', v('fh'), () => { pon('fh', v('fh') ? 0 : 1); E.r = [1 - E.r[2], E.r[1], 1 - E.r[0], E.r[3]]; cambio(true); marca(); pintaPanel(); }), chip('Voltear', v('fv'), () => { pon('fv', v('fv') ? 0 : 1); E.r = [E.r[0], 1 - E.r[3], E.r[2], 1 - E.r[1]]; cambio(true); marca(); pintaPanel(); }), chip('Restablecer', 0, () => { ['gi', 'pv', 'ph', 'rot', 'fh', 'fv'].forEach(k => delete E.a[k]); E.r = [0, 0, 1, 1]; E.asp = 0; E.rq = null; cambio(true); marca(); pintaPanel(); }))); C.encuadre.forEach(r => c.append(ajuste(r, true)));
  },
  mascaras: c => {
    const add = t => { if (E.m.length >= MM) return tosta('Máximo 8 máscaras'); const r = E.r, x = (r[0] + r[2]) / 2, y = (r[1] + r[3]) / 2, h = r[3] - r[1]; E.m.push(t === 1 ? [1, x, r[1] + h * .1, x, r[1] + h * .5, .5, 0, -.7, 0, 0, 0, 0, 0, 0, 0, 0] : [2, x, y, (r[2] - r[0]) * .28, h * .28, .6, 0, .7, 0, 0, 0, 0, 0, 0, 0, 0]); mSel = E.m.length - 1; cambio(); marca(); pintaPanel(); };
    c.append(tira(chip('+ Lineal', 0, () => add(1)), chip('+ Radial', 0, () => add(2)), ...E.m.map((m, i) => chip((m[0] === 1 ? 'Lineal ' : 'Radial ') + (i + 1), mSel === i, () => { mSel = mSel === i ? -1 : i; cambio(); pintaPanel(); }))));
    const m = E.m[mSel]; if (!m) { c.append(el('div', 'tit', E.m.length ? 'Elige una máscara para editarla.' : 'Un degradado lineal oscurece un cielo o aclara un piso. Uno radial destaca un rostro.')); return; }
    c.append(tira(chip('Ver zona', verMasc, () => { verMasc = !verMasc; cambio(); pintaPanel(); }), chip('Invertir', m[6], () => { m[6] = m[6] ? 0 : 1; cambio(); marca(); pintaPanel(); }), chip('Quitar', 0, () => { E.m.splice(mSel, 1); mSel = -1; cambio(); marca(); pintaPanel(); })));
    const f = (n, i, a, b, s, g, k = 1) => c.append(desliza([n, 'm', a, b, s, i === 5 ? 50 : 0, g], () => m[i] * k, x => { m[i] = x / k; cambio(); dibujaCapa(); }, marca)); f('Exposición', 7, -4, 4, .05); f('Contraste', 8, -100, 100, 1); f('Altas luces', 9, -100, 100, 1); f('Sombras', 10, -100, 100, 1); f('Temperatura', 11, -100, 100, 1, TEMP); f('Matiz', 12, -100, 100, 1, MAT); f('Saturación', 13, -100, 100, 1); f('Claridad', 14, -100, 100, 1); if (m[0] === 2) f('Suavidad', 5, 2, 100, 1, null, 100);
  },
  preajustes: c => {
    const mios = JSON.parse(N.pref('preajustes') || '[]'), aplica = a => { const g = {}; for (const k in E.a) if (GEO.includes(k) || k === 'te' || k === 'ma') g[k] = E.a[k]; E.a = { ...g, ...(a.a || a) }; if (a.c) E.c = JSON.parse(JSON.stringify(a.c)); else E.c = [[], [], [], []]; cambio(); marca(); pintaPanel(); };
    const g = (t, L, mio) => { c.append(el('div', 'tit', t)); const d = el('div'); d.style.cssText = 'display:grid;grid-template-columns:1fr 1fr;gap:8px'; L.forEach((p, i) => { const b = chip(p[0], false, () => aplica(p[1])); if (mio) b.oncontextmenu = e => { e.preventDefault(); confirma('¿Borrar «' + p[0] + '»?', 'Borrar', () => { mios.splice(i, 1); N.prefPon('preajustes', JSON.stringify(mios)); pintaPanel(); }); }; d.append(b); }); c.append(d); };
    c.append(tira(chip('Guardar el actual', 0, () => { hoja('<h2>Guardar preajuste</h2><input id="tn" type="text" maxlength="28" placeholder="Nombre" aria-label="Nombre"><div class="par"><button class="gris" id="t0">Cancelar</button><button class="claro" id="t1">Guardar</button></div>'); $('#tn').focus(); $('#t0').onclick = cierra; $('#t1').onclick = () => { const n = $('#tn').value.trim(); if (!n) return; const a = {}; for (const k in E.a) if (!GEO.includes(k) && k !== 'te' && k !== 'ma') a[k] = E.a[k]; mios.push([n, { a, c: E.c }]); N.prefPon('preajustes', JSON.stringify(mios)); cierra(); pintaPanel(); }; }))); if (mios.length) g('Míos (mantén presionado para borrar)', mios, true); g('Color', PRE.filter(p => !p[1].bn)); g('Blanco y negro', PRE.filter(p => p[1].bn));
  }
};

// ---------- Curva ----------
const puntos = () => E.c[canal].length > 1 ? E.c[canal] : [[0, 0], [1, 1]];
function evalua(p, x) { const n = p.length; if (x <= p[0][0]) return p[0][1]; if (x >= p[n - 1][0]) return p[n - 1][1]; const d = [], m = []; for (let i = 0; i < n - 1; i++) d.push((p[i + 1][1] - p[i][1]) / Math.max(1e-4, p[i + 1][0] - p[i][0])); m[0] = d[0]; m[n - 1] = d[n - 2]; for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]); let k = 0; while (k < n - 2 && x > p[k + 1][0]) k++; const h = Math.max(1e-4, p[k + 1][0] - p[k][0]), t = (x - p[k][0]) / h, a = t * t, b = a * t; return lim((2 * b - 3 * a + 1) * p[k][1] + (b - 2 * a + t) * h * m[k] + (3 * a - 2 * b) * p[k + 1][1] + (b - a) * h * m[k + 1], 0, 1); }
function dibujaCurva() { const s = $('#curva svg'); if (!s) return; const p = puntos(), col = ['#f2f2f2', '#ff7a6b', '#63cf72', '#7f9cff'][canal]; let d = ''; for (let i = 0; i <= 64; i++) d += (i ? 'L' : 'M') + i * 4 + ' ' + (256 - evalua(p, i / 64) * 256).toFixed(1); const l = s.querySelector('#cl'); l.setAttribute('d', d); l.setAttribute('stroke', col); s.querySelectorAll('ellipse').forEach(e => e.remove()); const r = s.getBoundingClientRect(), kx = 256 / r.width, ky = 256 / r.height; p.forEach((q, i) => { const e = document.createElementNS('http://www.w3.org/2000/svg', 'ellipse'); e.setAttribute('cx', q[0] * 256); e.setAttribute('cy', 256 - q[1] * 256); e.setAttribute('rx', (i === ptoSel ? 9 : 6.5) * kx); e.setAttribute('ry', (i === ptoSel ? 9 : 6.5) * ky); e.setAttribute('fill', col); s.append(e); }); $('#cv').textContent = p[ptoSel] ? `${Math.round(p[ptoSel][0] * 255)} → ${Math.round(p[ptoSel][1] * 255)}` : ''; }
function fondoCurva() { const f = $('#cf'); if (!f || !ultHist) return; const o = canal ? (canal - 1) * 256 : 768, r = []; for (let i = 0; i < 64; i++) { let s = 0; for (let j = 0; j < 4; j++) s += ultHist[o + i * 4 + j]; r.push(Math.sqrt(s)); } const m = Math.max(1, ...r.slice(1, -1)); f.setAttribute('d', 'M0 256' + r.map((y, i) => `L${i * 256 / 63} ${256 - Math.min(1, y / m) * 230}`).join('') + 'L256 256Z'); }
function gestosCurva(s) {
  let ac = -1, ut = 0, up = -1; const xy = e => { const r = s.getBoundingClientRect(); return [lim((e.clientX - r.left) / r.width, 0, 1), lim(1 - (e.clientY - r.top) / r.height, 0, 1), r]; };
  s.onpointerdown = e => { s.setPointerCapture(e.pointerId); const [x, y, r] = xy(e); let p = puntos().map(q => [...q]), b = -1, bd = 28; p.forEach((q, i) => { const d = Math.hypot((q[0] - x) * r.width, (q[1] - y) * r.height); if (d < bd) { bd = d; b = i; } });
    const t = Date.now(); if (b > 0 && b < p.length - 1 && b === up && t - ut < 350) { p.splice(b, 1); E.c[canal] = p; ptoSel = -1; ac = -1; up = -1; cambio(); marca(); dibujaCurva(); return; } ut = t;
    if (b < 0 && p.length < CP) { b = p.findIndex(q => q[0] > x); if (b < 0) b = p.length - 1; if (b === 0) b = 1; p.splice(b, 0, [x, evalua(p, x)]); } up = b; ac = b; ptoSel = b; E.c[canal] = p; dibujaCurva(); };
  s.onpointermove = e => { if (ac < 0) return; const [x, y] = xy(e), p = E.c[canal], a = ac ? p[ac - 1][0] + .015 : 0, b = ac < p.length - 1 ? p[ac + 1][0] - .015 : 1; p[ac] = [lim(x, a, b), y]; cambio(); dibujaCurva(); }; s.onpointerup = s.onpointercancel = () => { if (ac >= 0) marca(); ac = -1; };
}

// ---------- Encuadre ----------
let modoG = false, linea = null;
const marco = () => { const r = v('rot') & 1; return [r ? info.h : info.w, r ? info.w : info.h]; };
function dentro(cu, cv) { const [W, H] = marco(), a = v('gi') * Math.PI / 180, D = Math.hypot(W, H) / 2, X = (cu - .5) * W, Y = (cv - .5) * H; let x = X * Math.cos(a) + Y * Math.sin(a), y = -X * Math.sin(a) + Y * Math.cos(a); const q = Math.max(.2, 1 + (v('pv') * .004 * y + v('ph') * .004 * x) / D); x /= q; y /= q; const k = 1 + v('di') * .0015 * (x * x + y * y) / (D * D); const e = .0008; return Math.abs(x * k / W) <= .5 + e && Math.abs(y * k / H) <= .5 + e; }
const cabe = r => { for (let i = 0; i <= 4; i++) { const t = i / 4, x = r[0] + (r[2] - r[0]) * t, y = r[1] + (r[3] - r[1]) * t; if (!dentro(x, r[1]) || !dentro(x, r[3]) || !dentro(r[0], y) || !dentro(r[2], y)) return false; } return true; };
function ajustaRecorte() { // encoge el recorte pedido hasta que no queden esquinas vacias
  const q = E.rq || E.r; E.rq = q; if (cabe(q)) { E.r = [...q]; return; } let cx = (q[0] + q[2]) / 2, cy = (q[1] + q[3]) / 2; if (!dentro(cx, cy)) cx = cy = .5; const a = (q[2] - q[0]) / 2, b = (q[3] - q[1]) / 2; let lo = .05, hi = 1; for (let i = 0; i < 18; i++) { const m = (lo + hi) / 2; if (cabe([cx - a * m, cy - b * m, cx + a * m, cy + b * m])) lo = m; else hi = m; } E.r = [cx - a * lo, cy - b * lo, cx + a * lo, cy + b * lo].map(x => lim(x, 0, 1));
}
const razon = () => { const [W, H] = marco(); return E.asp === 0 ? 0 : (E.asp === -1 ? W / H : E.asp) * H / W; }; // en unidades normalizadas w/h
function aspecto(a) { E.asp = a; const k = razon(); if (k) { let w = 1, h = 1 / k; if (h > 1) { h = 1; w = k; } E.rq = [.5 - w / 2, .5 - h / 2, .5 + w / 2, .5 + h / 2]; } else E.rq = [...E.r]; ajustaRecorte(); cambio(true); marca(); pintaPanel(); }
function gira90() { pon('rot', (v('rot') + 1) & 3); const r = E.r; E.r = [1 - r[3], r[0], 1 - r[1], r[2]]; if (E.asp > 0) E.asp = 0; E.rq = null; ajustaRecorte(); cambio(true); marca(); pintaPanel(); }
function dibujaCapa() {
  const s = $('#capa'); if (!E || !lista) { s.innerHTML = ''; return; } let h = ''; const P = (x, y) => [R.x + x * R.w, R.y + y * R.h];
  if (modo === 'encuadre') { const r = E.r, [x0, y0] = P(r[0], r[1]), [x1, y1] = P(r[2], r[3]), w = x1 - x0, a = y1 - y0; h = `<path d="M0 0H${R.W}V${R.H}H0ZM${x0} ${y0}V${y1}H${x1}V${y0}Z" fill="rgba(0,0,0,.6)" stroke="none"/><rect x="${x0}" y="${y0}" width="${w}" height="${a}" stroke="#fff" stroke-width="1.5"/>`; for (const t of [1 / 3, 2 / 3]) h += `<path d="M${x0 + w * t} ${y0}V${y1}M${x0} ${y0 + a * t}H${x1}" stroke="rgba(255,255,255,.55)" stroke-width="1"/>`; const L = Math.min(22, w / 3, a / 3); h += `<path stroke="#fff" stroke-width="4" d="M${x0 - 2} ${y0 + L}V${y0 - 2}H${x0 + L}M${x1 - L} ${y0 - 2}H${x1 + 2}V${y0 + L}M${x1 + 2} ${y1 - L}V${y1 + 2}H${x1 - L}M${x0 + L} ${y1 + 2}H${x0 - 2}V${y1 - L}"/>`; if (linea) h += `<path d="M${linea[0]} ${linea[1]}L${linea[2]} ${linea[3]}" stroke="#ff7a6b" stroke-width="2.5"/>`; }
  if (modo === 'mascaras') { const r = E.r, q = (x, y) => P((x - r[0]) / (r[2] - r[0]), (y - r[1]) / (r[3] - r[1])); E.m.forEach((m, i) => { const on = i === mSel, [x, y] = q(m[1], m[2]), c = on ? '#fff' : 'rgba(255,255,255,.5)'; if (on && m[0] === 1) { const [x2, y2] = q(m[3], m[4]), l = Math.hypot(x2 - x, y2 - y) || 1, nx = -(y2 - y) / l * 2000, ny = (x2 - x) / l * 2000; h += `<path d="M${x - nx} ${y - ny}L${x + nx} ${y + ny}M${x2 - nx} ${y2 - ny}L${x2 + nx} ${y2 + ny}" stroke="#fff" stroke-width="1.5"/><path d="M${x} ${y}L${x2} ${y2}" stroke="#fff" stroke-dasharray="5 4"/><circle cx="${x2}" cy="${y2}" r="9" fill="#1b1b1c" stroke="#fff" stroke-width="2.5"/>`; } if (on && m[0] === 2) { const [ax, ay] = q(m[1] + m[3], m[2] + m[4]), rx = Math.abs(ax - x), ry = Math.abs(ay - y), k = 1 - m[5]; h += `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" stroke="#fff" stroke-width="1.5"/><ellipse cx="${x}" cy="${y}" rx="${rx * k}" ry="${ry * k}" stroke="#fff" stroke-dasharray="5 4"/><circle cx="${x + rx}" cy="${y}" r="9" fill="#1b1b1c" stroke="#fff" stroke-width="2.5"/><circle cx="${x}" cy="${y + ry}" r="9" fill="#1b1b1c" stroke="#fff" stroke-width="2.5"/>`; } h += `<circle cx="${x}" cy="${y}" r="9" fill="${c}" stroke="rgba(0,0,0,.6)"/>`; }); }
  s.innerHTML = h;
}
// ---------- Gestos sobre la foto ----------
const ded = new Map(); let gst = null, uTap = 0;
escena.onpointerdown = e => {
  if (!lista || e.target.closest('#histo')) return; try { escena.setPointerCapture(e.pointerId); } catch (_) { } const b = escena.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; ded.set(e.pointerId, [x, y]);
  if (ded.size === 2) { const [p, q] = [...ded.values()]; gst = { t: 'pellizco', d: Math.hypot(p[0] - q[0], p[1] - q[1]), z: vista.z, u: ((p[0] + q[0]) / 2 - R.x) / R.w, v: ((p[1] + q[1]) / 2 - R.y) / R.h }; linea = null; return; } if (ded.size > 2) return;
  gst = { t: 'nada', x, y, x0: x, y0: y, vx: vista.x, vy: vista.y, m: false };
  if (ficha === 'marca' && mkBox && x > mkBox[0] - 16 && x < mkBox[0] + mkBox[2] + 16 && y > mkBox[1] - 16 && y < mkBox[1] + mkBox[3] + 16) { gst.t = 'marca'; gst.o = [MK.ax, MK.ay]; return; }
  if (modo === 'encuadre') { if (modoG) { gst.t = 'linea'; linea = [x, y, x, y]; return; } const r = E.r, u = (x - R.x) / R.w, w = (y - R.y) / R.h, tx = 30 / R.w, ty = 30 / R.h, l = Math.abs(u - r[0]) < tx, d = Math.abs(u - r[2]) < tx, a = Math.abs(w - r[1]) < ty, ab = Math.abs(w - r[3]) < ty, ix = u > r[0] - tx && u < r[2] + tx, iy = w > r[1] - ty && w < r[3] + ty; if (ix && iy) { gst.t = 'recorte'; gst.r = [...r]; gst.b = [l && !(d && u > (r[0] + r[2]) / 2), a && !(ab && w > (r[1] + r[3]) / 2), 0, 0]; gst.b[2] = d && !gst.b[0]; gst.b[3] = ab && !gst.b[1]; gst.u = u; gst.v = w; } }
  if (modo === 'mascaras') { const r = E.r, mu = r[0] + (x - R.x) / R.w * (r[2] - r[0]), mv = r[1] + (y - R.y) / R.h * (r[3] - r[1]), D = (a, b2) => Math.hypot((a - mu) / (r[2] - r[0]) * R.w, (b2 - mv) / (r[3] - r[1]) * R.h), m = E.m[mSel]; if (m) { const c = m[0] === 1 ? [['b', D(m[3], m[4])], ['c', D(m[1], m[2])]] : [['x', D(m[1] + m[3], m[2])], ['y', D(m[1], m[2] + m[4])], ['c', D(m[1], m[2])]]; c.sort((p, q) => p[1] - q[1]); if (c[0][1] < 34) { gst.t = 'masc'; gst.h = c[0][0]; gst.o = [...m]; gst.u = mu; gst.v = mv; return; } } const i = E.m.findIndex(q => D(q[1], q[2]) < 30); if (i >= 0) { mSel = i; pintaPanel(); cambio(); gst.t = 'masc'; gst.h = 'c'; gst.o = [...E.m[i]]; gst.u = mu; gst.v = mv; } }
};
escena.onpointermove = e => {
  if (!ded.has(e.pointerId) || !gst) return; const b = escena.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; ded.set(e.pointerId, [x, y]);
  if (gst.t === 'pellizco') { if (ded.size < 2 || modo === 'encuadre') return; const [p, q] = [...ded.values()], z = lim(gst.z * Math.hypot(p[0] - q[0], p[1] - q[1]) / gst.d, 1, Math.max(4, R.uno * 4)), cx = (p[0] + q[0]) / 2, cy = (p[1] + q[1]) / 2, w = R.w / vista.z * z, h = R.h / vista.z * z; vista.z = z; vista.x = gst.u - (cx - R.W / 2) / w; vista.y = gst.v - (cy - R.H / 2) / h; coloca(); revela(); return; }
  if (Math.hypot(x - gst.x0, y - gst.y0) > 6) gst.m = true; if (!gst.m) return;
  if (gst.t === 'marca') { const m = MK.mg / 100 * Math.min(R.w, R.h), lx = R.w - 2 * m - mkBox[2], ly = R.h - 2 * m - mkBox[3]; if (lx > 1) MK.ax = lim(gst.o[0] + (x - gst.x0) / lx, 0, 1); if (ly > 1) MK.ay = lim(gst.o[1] + (y - gst.y0) / ly, 0, 1); for (const k of ['ax', 'ay']) if (Math.abs(MK[k] - .5) < .025) MK[k] = .5; pintaMarca(); return; }
  if (gst.t === 'linea') { linea[2] = x; linea[3] = y; dibujaCapa(); }
  else if (gst.t === 'recorte') { const du = (x - gst.x0) / R.w, dv = (y - gst.y0) / R.h, r = [...gst.r], B = gst.b, k = razon(); if (!B.some(Boolean)) { const w = r[2] - r[0], h = r[3] - r[1]; r[0] = lim(r[0] + du, 0, 1 - w); r[1] = lim(r[1] + dv, 0, 1 - h); r[2] = r[0] + w; r[3] = r[1] + h; } else { const mn = .06; if (B[0]) r[0] = lim(r[0] + du, 0, r[2] - mn); if (B[1]) r[1] = lim(r[1] + dv, 0, r[3] - mn); if (B[2]) r[2] = lim(r[2] + du, r[0] + mn, 1); if (B[3]) r[3] = lim(r[3] + dv, r[1] + mn, 1); if (k) { let w = r[2] - r[0], h = r[3] - r[1]; if (B[0] || B[2]) h = w / k; else w = h * k; const izq = B[0], arr = B[1]; const mw = izq ? r[2] : 1 - r[0], mh = arr ? r[3] : 1 - r[1], s = Math.min(1, mw / w, mh / h); w *= s; h *= s; if (izq) r[0] = r[2] - w; else r[2] = r[0] + w; if (arr) r[1] = r[3] - h; else r[3] = r[1] + h; } } if (cabe(r)) { E.r = r; E.rq = [...r]; dibujaCapa(); } }
  else if (gst.t === 'masc') { const r = E.r, m = E.m[mSel], o = gst.o, du = (x - gst.x0) / R.w * (r[2] - r[0]), dv = (y - gst.y0) / R.h * (r[3] - r[1]); if (gst.h === 'c') { m[1] = o[1] + du; m[2] = o[2] + dv; if (m[0] === 1) { m[3] = o[3] + du; m[4] = o[4] + dv; } } else if (gst.h === 'b') { m[3] = o[3] + du; m[4] = o[4] + dv; } else if (gst.h === 'x') m[3] = Math.max(.02, o[3] + du); else m[4] = Math.max(.02, o[4] + dv); dibujaCapa(); cambio(); }
  else if (vista.z > 1.02) { vista.x = gst.vx - (x - gst.x0) / R.w; vista.y = gst.vy - (y - gst.y0) / R.h; coloca(); revela(); }
};
escena.onpointerup = escena.onpointercancel = e => {
  if (!ded.delete(e.pointerId) || !gst) return; const g = gst; if (ded.size) { if (g.t === 'pellizco') gst = { t: 'fin' }; return; } gst = null;
  if (g.t === 'linea') { const [a, b, c, d] = linea; linea = null; if (Math.hypot(c - a, d - b) > 30) { let t = Math.atan2(d - b, c - a) * 180 / Math.PI; while (t > 45) t -= 90; while (t < -45) t += 90; pon('gi', lim(+(v('gi') - t).toFixed(1), -45, 45)); ajustaRecorte(); modoG = false; avisa(''); cambio(true); marca(); pintaPanel(); } else dibujaCapa(); return; }
  if (g.t === 'marca') { guardaMK(); rehazMarca(); pintaPanel(); return; }
  if (g.t === 'recorte' || g.t === 'masc') { if (g.m) { cambio(); marca(); } return; } if (g.m || g.t !== 'nada') { revela(); return; }
  if (modo === 'gotero') { const x = (g.x0 - R.x) / R.w, y = (g.y0 - R.y) / R.h; if (x < 0 || y < 0 || x > 1 || y > 1) return; const [t, m] = N.gotero(aplana(E, jp(), opc()), x, y).split(',').map(Number); E.a.te = Math.round(t / 10) * 10; E.a.ma = Math.round(m); modo = null; avisa(''); cambio(); marca(); pintaPanel(); return; }
  if (modo === 'encuadre') return; const t = Date.now(); if (t - uTap < 320) { uTap = 0; if (vista.z > 1.05) vista = { z: 1, x: .5, y: .5 }; else { const u = (g.x0 - R.x) / R.w, w = (g.y0 - R.y) / R.h; vista = { z: Math.max(1.5, R.uno), x: u, y: w }; } coloca(); revela(); } else uTap = t;
};

// ---------- Avisos y hojas ----------
function avisa(t) { $('#aviso').hidden = !t; $('#aviso').textContent = t; }
let tT = 0; function tosta(t, b, f) { const d = $('#tostada'); d.textContent = ''; d.append(el('span', '', txt(t))); if (b) { const q = el('button', '', txt(b)); q.onclick = () => { d.hidden = true; f(); }; d.append(q); } d.hidden = false; clearTimeout(tT); tT = setTimeout(() => d.hidden = true, b ? 7000 : 3200); }
let alCerrar = null; function hoja(h, f) { $('#tostada').hidden = true; $('#hoja').innerHTML = h; $('#hoja').hidden = $('#velo').hidden = false; alCerrar = f || null; } function cierra() { const f = alCerrar; alCerrar = null; $('#hoja').hidden = $('#velo').hidden = true; if (f) f(); } $('#velo').onclick = () => { if (!exportando) cierra(); };
function menu(t, L) { hoja(`<h2>${txt(t)}</h2>`); L.forEach(([n, f, on]) => { const b = el('button', 'op' + (on ? ' on' : ''), txt(n)); b.onclick = () => { cierra(); f(); }; $('#hoja').append(b); }); }
function confirma(t, si, f) { hoja(`<h2>${txt(t)}</h2><div class="par"><button class="gris" id="t0">Cancelar</button><button class="claro" id="t1">${txt(si)}</button></div>`); $('#t0').onclick = cierra; $('#t1').onclick = () => { cierra(); f(); }; }

// ---------- Marca de agua: se dibuja una sola vez aqui, y Android solo la coloca al exportar ----------
const LETRAS = [['Montserrat', 'montserrat'], ['Montserrat fina', 'montserrat-fina'], ['Playfair', 'playfair'], ['Cormorant', 'cormorant'], ['Bebas', 'bebas'], ['Courier', 'courier'], ['Caveat', 'caveat'], ['Firma', 'greatvibes']];
const COLORES = [['Blanco', '#ffffff'], ['Gris', '#9a9a9a'], ['Negro', '#000000'], ['Dorado', '#d8b45a'], ['Rojo', '#d8382f'], ['Azul', '#3f74e0']];
const MK = Object.assign({ on: 0, t: 'texto', x: '© Tu nombre', fu: 'mont', c: '#ffffff', op: 80, tam: 38, esp: 2, gi: 0, mg: 4, so: 1, rep: 0, ax: 1, ay: 1, tin: '', fb: 0 }, JSON.parse(N.pref('marca') || '{}'));
const esMont = n => /^mont(?!serrat)/i.test(n), propias = () => JSON.parse(N.fuentes());
let selloImg = null, fEstado = {}, mkLienzo = null, mkBox = null;
const guardaMK = () => N.prefPon('marca', JSON.stringify(MK));
const b64 = s => { const b = atob(s), a = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) a[i] = b.charCodeAt(i); return a.buffer; };
/** Archivo de letra que corresponde a lo elegido. «Mont» usa la que haya subido la persona; si no hay, Montserrat. */
function archivoLetra() { const p = propias(); if (MK.fu === 'mont') return p.find(esMont) || 'montserrat'; return p.includes(MK.fu) || LETRAS.some(l => l[1] === MK.fu) ? MK.fu : 'montserrat'; }
async function cargaLetra(a) { const n = 'F_' + a.replace(/\W/g, '_'); if (fEstado[a] === 1) return n; const f = new FontFace(n, b64(N.leerFuente(a))); await f.load(); document.fonts.add(f); fEstado[a] = 1; return n; }
async function cargaSello() { const s = N.leerSello(); if (!s) { selloImg = null; return; } const i = new Image(); i.src = s; await i.decode(); selloImg = i; }
/** Dibuja la marca con el lado mayor en L pixeles. Devuelve lienzo y ancho sin girar. */
async function dibujaMarca(L) {
  const c = document.createElement('canvas'), g = c.getContext('2d'); let w, h;
  if (MK.t === 'sello') { if (!selloImg) await cargaSello(); if (!selloImg) return null; const iw = selloImg.naturalWidth || 512, ih = selloImg.naturalHeight || 512, k = L / Math.max(iw, ih); w = Math.max(1, Math.round(iw * k)); h = Math.max(1, Math.round(ih * k)); c.width = w; c.height = h; g.imageSmoothingQuality = 'high'; g.drawImage(selloImg, 0, 0, w, h);
    if (MK.fb) { const d = g.getImageData(0, 0, w, h), p = d.data; for (let i = 0; i < p.length; i += 4) { const y = Math.min(p[i], p[i + 1], p[i + 2]); p[i + 3] = p[i + 3] * lim((250 - y) / 70, 0, 1); } g.putImageData(d, 0, 0); }
    if (MK.tin) { g.globalCompositeOperation = 'source-in'; g.fillStyle = MK.tin; g.fillRect(0, 0, w, h); }
  } else { const x = (MK.x || '').split('\n').map(s => s.trim()).filter(Boolean); if (!x.length) return null; let fam; try { fam = await cargaLetra(archivoLetra()); } catch (e) { fam = await cargaLetra('montserrat'); }
    const pone = s => { g.font = `${s}px "${fam}", sans-serif`; if ('letterSpacing' in g) g.letterSpacing = s * MK.esp / 100 + 'px'; }; pone(100); const med1 = g.measureText.bind(g); let mw = 1; x.forEach(q => { const m = med1(q); mw = Math.max(mw, m.width, m.actualBoundingBoxRight + m.actualBoundingBoxLeft); });
    const s = 100 * L / (mw + 24), al = 1.22 * s; pone(s); let up = 0, dn = 0; x.forEach(q => { const m = g.measureText(q); up = Math.max(up, m.actualBoundingBoxAscent); dn = Math.max(dn, m.actualBoundingBoxDescent); }); const pad = .12 * s; w = L; h = Math.max(1, Math.ceil(up + dn + al * (x.length - 1) + 2 * pad)); c.width = w; c.height = h; pone(s); g.fillStyle = MK.c; g.textBaseline = 'alphabetic'; const alin = MK.ax < .34 ? 0 : MK.ax > .66 ? 2 : 1;
    x.forEach((q, i) => { const m = g.measureText(q), tw = Math.max(m.width, m.actualBoundingBoxRight); g.fillText(q, alin === 0 ? pad + Math.max(0, m.actualBoundingBoxLeft) : alin === 2 ? w - pad - tw : (w - tw) / 2, pad + up + i * al); }); }
  const sm = MK.so ? Math.max(2, Math.round((MK.t === 'sello' ? .02 * L : .06 * h / Math.max(1, (MK.x || '').split('\n').length) * 1.6))) : 0, a = MK.gi * Math.PI / 180, C = Math.abs(Math.cos(a)), S = Math.abs(Math.sin(a)), W = Math.ceil(w * C + h * S) + 4 * sm, H = Math.ceil(w * S + h * C) + 4 * sm, o = document.createElement('canvas'); o.width = W; o.height = H; const q = o.getContext('2d'), claro = (() => { const k = MK.t === 'sello' ? MK.tin || '#ffffff' : MK.c; return parseInt(k.slice(1, 3), 16) + parseInt(k.slice(3, 5), 16) + parseInt(k.slice(5, 7), 16) > 300; })();
  const m = document.createElement('canvas'); m.width = W; m.height = H; const e = m.getContext('2d'); if (sm) { e.shadowColor = claro ? 'rgba(0,0,0,.6)' : 'rgba(255,255,255,.55)'; e.shadowBlur = sm * 1.3; e.shadowOffsetY = sm * .3; } e.translate(W / 2, H / 2); e.rotate(a); e.drawImage(c, -w / 2, -h / 2); q.globalAlpha = MK.op / 100; q.drawImage(m, 0, 0); return { c: o, u: w };
}
/** Misma cuenta que Marca.kt: posiciones de la marca en una foto de W x H. */
function lugares(W, H, m) {
  const S = Math.min(W, H), mg = m.mg * S; let w = m.esc * S, h = w * m.alto; const k = Math.min(1, (W - 2 * mg) / w, (H - 2 * mg) / h); w *= k; h *= k; if (!m.rep) return { w, h, p: [[mg + m.ax * (W - 2 * mg - w), mg + m.ay * (H - 2 * mg - h)]] };
  const gx = .16 * S, gy = .16 * S, p = []; let f = 0; for (let y = -h / 2; y < H; y += h + gy, f++) for (let x = -w / 2 - (f & 1) * (w + gx) / 2; x < W; x += w + gx) p.push([x, y]); return { w, h, p };
}
const datosMarca = d => ({ esc: MK.tam / 100 * d.c.width / d.u, alto: d.c.height / d.c.width, mg: MK.mg / 100, ax: MK.ax, ay: MK.ay, rep: MK.rep ? 1 : 0 });
let mkN = 0; async function rehazMarca() { const n = ++mkN; let d = null; try { if (MK.on) d = await dibujaMarca(1100); } catch (e) { d = null; } if (n !== mkN) return; mkLienzo = d; pintaMarca(); }
function pintaMarca() {
  const c = $('#marcaC'), g = c.getContext('2d'), k = DPR(), W = escena.clientWidth, H = escena.clientHeight; if (c.width !== Math.round(W * k) || c.height !== Math.round(H * k)) { c.width = Math.round(W * k); c.height = Math.round(H * k); } g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, c.width, c.height); mkBox = null; if (!mkLienzo || !lista || !MK.on || antes || modo) return;
  g.setTransform(k, 0, 0, k, 0, 0); g.save(); g.beginPath(); g.rect(R.x, R.y, R.w, R.h); g.clip(); g.imageSmoothingQuality = 'high'; const l = lugares(R.w, R.h, datosMarca(mkLienzo)); l.p.forEach(p => g.drawImage(mkLienzo.c, R.x + p[0], R.y + p[1], l.w, l.h)); g.restore(); if (!MK.rep) mkBox = [R.x + l.p[0][0], R.y + l.p[0][1], l.w, l.h];
}
async function preparaMarca() { if (!MK.on) return null; const d = await dibujaMarca(2600); if (!d) return null; N.marcaPon(d.c.toDataURL('image/png').split(',')[1]); return datosMarca(d); }
PANEL.marca = c => {
  const ch = () => { guardaMK(); rehazMarca(); }, re = () => { ch(); pintaPanel(); };
  c.append(tira(chip(MK.on ? 'Activada' : 'Activar', MK.on, () => { MK.on = MK.on ? 0 : 1; re(); }), chip('Texto', MK.t === 'texto', () => { MK.t = 'texto'; MK.on = 1; re(); }), chip('Sello', MK.t === 'sello', () => { MK.t = 'sello'; MK.on = 1; re(); if (!N.leerSello()) N.subirSello(); })));
  if (!MK.on) { c.append(el('div', 'tit', 'Pon tu nombre o tu sello en las fotos al exportarlas. Se usa la misma marca en todas.')); return; }
  if (MK.t === 'texto') {
    const b = el('button', 'past', ''); b.style.cssText = 'width:100%;justify-content:flex-start;margin:4px 0;overflow:hidden'; b.textContent = MK.x || 'Escribe el texto'; b.setAttribute('aria-label', 'Cambiar el texto'); b.onclick = () => { hoja('<h2>Texto de la marca</h2><textarea id="tm" rows="2" maxlength="120" aria-label="Texto"></textarea><div class="tira" id="tms"></div><div class="par"><button class="gris" id="t0">Cancelar</button><button class="claro" id="t1">Aplicar</button></div>'); const i = $('#tm'); i.value = MK.x; ['©', '®', '™', '·', '@', String(new Date().getFullYear())].forEach(s => $('#tms').append(chip(s, 0, () => { i.setRangeText(s, i.selectionStart, i.selectionEnd, 'end'); i.focus(); }))); i.focus(); i.select(); $('#t0').onclick = cierra; $('#t1').onclick = () => { MK.x = i.value.trim(); cierra(); re(); }; }; c.append(b);
    const pr = propias(), hay = pr.find(esMont); c.append(el('div', 'tit', 'Tipografía')); c.append(tira(chip('Mont', MK.fu === 'mont', () => { MK.fu = 'mont'; re(); }), ...pr.map(a => { const q = chip(a.replace(/\.\w+$/, ''), MK.fu === a, () => { MK.fu = a; re(); }); q.oncontextmenu = e => { e.preventDefault(); confirma('¿Quitar la tipografía «' + a + '»?', 'Quitar', () => { N.quitarFuente(a); delete fEstado[a]; if (MK.fu === a) MK.fu = 'mont'; re(); }); }; return q; }), ...LETRAS.map(l => { const q = chip(l[0], MK.fu === l[1], () => { MK.fu = l[1]; re(); }); cargaLetra(l[1]).then(f => q.style.fontFamily = `"${f}"`).catch(() => { }); return q; }), chip('+ Subir', 0, () => N.subirFuente())));
    if (MK.fu === 'mont' && !hay) { const n = el('div', 'tit', 'Mont tiene licencia de pago y no viene incluida. Sube tu archivo .otf o .ttf; mientras tanto se usa Montserrat. '); const q = el('button', 'enl', 'Subir Mont'); q.onclick = () => N.subirFuente(); n.append(q); c.append(n); }
    c.append(el('div', 'tit', 'Color')); c.append(tira(...COLORES.map(k => { const x = el('button', 'bola' + (MK.c === k[1] ? ' on' : ''), '<i></i>'); x.style.setProperty('--c', k[1]); x.firstChild.style.boxShadow = '0 0 0 1px #77777b'; x.setAttribute('aria-label', k[0]); x.setAttribute('aria-pressed', MK.c === k[1]); x.onclick = () => { MK.c = k[1]; re(); }; return x; })));
  } else { c.append(tira(chip(selloImg ? 'Cambiar sello' : '+ Subir sello', 0, () => N.subirSello()), chip('Quitar fondo blanco', MK.fb, () => { MK.fb = MK.fb ? 0 : 1; re(); }), ...[['Original', ''], ['Blanco', '#ffffff'], ['Negro', '#000000']].map(k => chip(k[0], MK.tin === k[1], () => { MK.tin = k[1]; re(); })))); if (!selloImg) c.append(el('div', 'tit', 'Lo mejor es un PNG con fondo transparente. También sirve JPG, WEBP o SVG.')); }
  c.append(tira(chip('Sombra', MK.so, () => { MK.so = MK.so ? 0 : 1; re(); }), chip('Repetir en toda la foto', MK.rep, () => { MK.rep = MK.rep ? 0 : 1; re(); })));
  if (!MK.rep) { c.append(el('div', 'tit', 'Posición: elige un punto o arrastra la marca sobre la foto')); const d = el('div', 'nueve'), nom = [['Arriba', 'Centro', 'Abajo'], ['izquierda', 'centro', 'derecha']]; for (let y = 0; y < 3; y++) for (let x = 0; x < 3; x++) { const b = el('button', Math.abs(MK.ax - x / 2) < .01 && Math.abs(MK.ay - y / 2) < .01 ? 'on' : '', '<i></i>'); b.setAttribute('aria-label', nom[0][y] + ' ' + nom[1][x]); b.onclick = () => { MK.ax = x / 2; MK.ay = y / 2; re(); }; d.append(b); } c.append(d); }
  const f = (n, k, a, b, s, df) => c.append(desliza([n, k, a, b, s, df], () => MK[k], x => { MK[k] = x; ch(); })); f('Tamaño', 'tam', 5, 100, 1, 38); f('Opacidad', 'op', 5, 100, 1, 80); if (!MK.rep) f('Margen', 'mg', 0, 20, .5, 4); f('Giro', 'gi', -90, 90, 1, 0); if (MK.t === 'texto') f('Espaciado', 'esp', -5, 60, 1, 2);
};

// ---------- Exportar ----------
let exportando = false; const OE = Object.assign({ f: 'jpg', q: 95, l: 0 }, JSON.parse(N.pref('exportar') || '{}'));
function hojaExp(ids) {
  const pinta = () => { hoja(`<h2>Exportar ${ids.length > 1 ? ids.length + ' fotos' : ''}</h2>`); const H = $('#hoja'); const g = (t, L, k) => { H.append(el('div', 'tit', t)); H.append(tira(...L.map(q => chip(q[0], OE[k] === q[1], () => { OE[k] = q[1]; pinta(); })))); }; g('Formato', [['JPG', 'jpg'], ['TIFF 16 bits', 'tif'], ['PNG', 'png']], 'f'); g('Lado mayor', [['Completo', 0], ['4096 px', 4096], ['2048 px', 2048], ['1350 px', 1350], ['1080 px', 1080]], 'l'); if (OE.f === 'jpg') H.append(desliza(['Calidad', 'q', 60, 100, 1, 95], () => OE.q, x => OE.q = x)); H.append(tira(chip(MK.on ? 'Marca de agua: sí' : 'Marca de agua: no', MK.on, () => { MK.on = MK.on ? 0 : 1; guardaMK(); rehazMarca(); if (ficha === 'marca' && foto) pintaPanel(); pinta(); }))); H.append(el('p', '', 'Se guarda en Imágenes/PachiRAW. El archivo original no se modifica.')); const p = el('div', 'par'), a = el('button', 'gris', 'Cancelar'), b = el('button', 'claro', 'Exportar'); a.onclick = cierra; b.onclick = va; p.append(a, b); H.append(p); };
  const va = async () => { guarda(); N.prefPon('exportar', JSON.stringify(OE)); const t = ids.map(id => { const f = fotos.find(q => q.id === id), ed = foto && foto.id === id ? E : leeEd(N.cargar(id)); return { id, p: aplana(ed, f.jpg) }; }); exportando = true; hoja('<h2>Exportando</h2><p id="xp">Preparando…</p><div class="barrap"><i style="width:4%"></i></div>'); let mk = null; try { mk = await preparaMarca(); } catch (e) { mk = null; } if (MK.on && !mk) { exportando = false; cierra(); tosta(MK.t === 'sello' ? 'Falta subir el sello' : 'Falta el texto de la marca'); return; } N.exportar(JSON.stringify(t), JSON.stringify({ ...OE, marca: mk })); }; pinta();
}

// ---------- Galeria ----------
let copia = JSON.parse(N.pref('copia') || 'null');
function galeria() {
  fotos = JSON.parse(N.fotos()); const g = $('#rejilla'); g.textContent = ''; $('#vacio').hidden = fotos.length > 0;
  fotos.forEach(f => { const b = el('button', sel && sel.has(f.id) ? 'on' : '', `<img loading="lazy" alt="" src="${mini(f.id, f.v)}"><span>${txt(f.nombre)}</span>${f.ed ? '<em><svg viewBox="0 0 24 24"><path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/></svg></em>' : ''}`); b.setAttribute('aria-label', f.nombre + (f.ed ? ', editada' : '')); b.firstChild.onerror = function () { this.style.visibility = 'hidden'; }; let t = 0, largo = false; b.oncontextmenu = e => { e.preventDefault(); largo = true; if (!sel) sel = new Set(); sel.add(f.id); pintaSel(); setTimeout(() => largo = false, 600); }; b.onclick = () => { if (largo) return; if (sel) { sel.has(f.id) ? sel.delete(f.id) : sel.add(f.id); if (!sel.size) sel = null; pintaSel(); } else abre(f); }; b.dataset.id = f.id; g.append(b); });
}
function pintaSel() { $('#gSel').hidden = !sel; $('#galeria .barra').hidden = !!sel; $('#gAbrir').hidden = !!sel; if (sel) $('#gCuenta').textContent = sel.size; [...$('#rejilla').children].forEach(b => b.classList.toggle('on', !!sel && sel.has(b.dataset.id))); $('#gPegar').hidden = !copia; }
function abre(f) {
  foto = f; info = null; lista = false; E = leeEd(N.cargar(f.id)); hist = [JSON.stringify(E)]; pos = 0; antes = false; modo = null; mSel = -1; vista = { z: 1, x: .5, y: .5 }; avisa(''); $('#eNombre').textContent = f.nombre; $('#datos').textContent = ''; $('#datos').hidden = true; $('#galeria').hidden = true; $('#editor').hidden = false; $('#controles').textContent = ''; ficha = 'luz'; [...$('#fichas').children].forEach(b => b.classList.toggle('on', b.dataset.f === ficha));
  $('#capa').innerHTML = ''; const g = $('#histo canvas'); g.getContext('2d').clearRect(0, 0, g.width, g.height); const p = $('#previa'); p.hidden = false; p.style.cssText = 'left:0;top:0;width:100%;height:100%;object-fit:contain'; p.src = mini(f.id, f.v); carga('Leyendo el RAW…'); N.abrir(f.id);
}
function carga(t) { $('#cargando').hidden = !t; $('#cargando span').textContent = t || ''; }
function sale() { if (!foto) return; guarda(); if (lista) { modo = null; antes = avisar = false; vista = { z: 1, x: .5, y: .5 }; medida(); coloca(); revelaYa(); } N.cerrar(foto.id, Object.keys(E.a).length + E.m.length + E.c.filter(c => c.length).length > 0 || E.r.join() !== '0,0,1,1'); lista = false; foto = null; E = null; carga(''); $('#editor').hidden = true; $('#galeria').hidden = false; galeria(); }
const exif = i => [i.iso ? 'ISO ' + i.iso : '', i.obt > 0 ? (i.obt >= .4 ? +i.obt.toFixed(1) : '1/' + Math.round(1 / i.obt)) + ' s' : '', i.f > 0 ? 'f/' + (+i.f.toFixed(1)) : '', i.mm > 0 ? Math.round(i.mm) + ' mm' : ''].filter(Boolean).join(' · ');

// ---------- Llamadas desde Android ----------
window.ui = {
  biblioteca(n) { galeria(); pintaSel(); if (n >= 0) tosta(n ? (n === 1 ? '1 foto agregada' : n + ' fotos agregadas') : 'No encontré fotos nuevas ahí'); },
  mini(id, k) { const i = $(`#rejilla [data-id="${id}"] img`), f = fotos.find(q => q.id === id); if (f) f.v = k; if (i) { i.style.visibility = ''; i.src = mini(id, k); } },
  abierta(id, i) { if (!foto || foto.id !== id) return; info = i; lista = true; const t = exif(i); $('#datos').textContent = t; $('#datos').hidden = !t; medida(); coloca(); revela(); pintaPanel(); rehazMarca(); },
  async fuente(a) { delete fEstado[a]; try { await cargaLetra(a); MK.fu = a; MK.t = 'texto'; MK.on = 1; guardaMK(); tosta('Tipografía agregada'); } catch (e) { N.quitarFuente(a); tosta('Ese archivo no es una tipografía válida'); } if (ficha === 'marca' && foto) pintaPanel(); rehazMarca(); },
  async sello() { selloImg = null; try { await cargaSello(); MK.t = 'sello'; MK.on = 1; guardaMK(); } catch (e) { tosta('No pude leer esa imagen'); } if (ficha === 'marca' && foto) pintaPanel(); rehazMarca(); },
  lista() { $('#previa').hidden = true; carga(''); },
  fallo(id, m) { if (!foto || foto.id !== id) return; carga(''); lista = false; hoja(`<h2>No se pudo abrir</h2><p>${txt(m || 'Formato no reconocido')}</p><div class="par"><button class="claro" id="t1">Volver</button></div>`, sale); $('#t1').onclick = cierra; },
  hist(s) { pintaHist(s.split(',').map(Number)); },
  progreso(i, n, nom) { const p = $('#xp'); if (p) { p.textContent = `${i} de ${n} · ${nom}`; $('.barrap i').style.width = Math.max(4, (i - .5) / n * 100) + '%'; } },
  exportado(ok, mal, uri) { exportando = false; cierra(); if (!ok) tosta('No se pudo exportar'); else tosta((ok === 1 ? 'Foto guardada' : ok + ' fotos guardadas') + (mal ? `, ${mal} con error` : ''), 'Compartir', () => N.compartir()); if (sel) { sel = null; pintaSel(); } },
  atras() { if (!$('#hoja').hidden) { if (!exportando) cierra(); return true; } if (foto) { if (modo) { cambiaFicha('luz'); return true; } sale(); return true; } if (sel) { sel = null; pintaSel(); return true; } return false; },
  pausa() { guarda(); }
};
function cambiaFicha(f) { if (!lista) return; ficha = f; const m = f === 'encuadre' || f === 'mascaras' ? f : null, geo = (modo === 'encuadre') !== (m === 'encuadre'); modo = m; modoG = false; verMasc = false; avisa(''); if (m === 'mascaras' && mSel < 0 && E.m.length) mSel = 0; if (geo) { vista = { z: 1, x: .5, y: .5 }; } $('#histo').style.display = m === 'encuadre' ? 'none' : ''; $('#datos').style.display = m ? 'none' : ''; $('#controles').scrollTop = 0; const bf = $(`#fichas [data-f=${f}]`); $('#fichas').scrollTo({ left: bf.offsetLeft - ($('#fichas').clientWidth - bf.offsetWidth) / 2, behavior: 'smooth' }); medida(); coloca(); revela(); pintaPanel(); }

// ---------- Botones ----------
FICHAS.forEach(([f, n, d]) => { const b = el('button', '', `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>${n}`); b.dataset.f = f; b.onclick = () => cambiaFicha(f); $('#fichas').append(b); });
$('#eVolver').onclick = sale; $('#eDes').onclick = () => salta(-1); $('#eReh').onclick = () => salta(1); $('#eExp').onclick = () => lista && hojaExp([foto.id]);
$('#rBN').onclick = () => { if (!lista) return; pon('bn', v('bn') > .5 ? 0 : 1); cambio(); marca(); pintaPanel(); };
$('#rAuto').onclick = () => { if (!lista) return; const a = N.auto(aplana(E, jp())).split(',').map(Number); ['ev', 'co', 'al', 'so', 'bl', 'ne'].forEach((k, i) => pon(k, +a[i].toFixed(2))); cambio(); marca(); pintaPanel(); };
$('#rPerfil').onclick = () => { if (!lista || jp()) return; menu('Perfil de revelado', PERFILES.map((n, i) => [n + [' · equilibrado', ' · más contraste y color', ' · suave, para editar mucho', ' · sin curva, datos del sensor'][i], () => { pon('perfil', i); cambio(); marca(); }, v('perfil') === i])); };
{ const b = $('#rAntes'), s = x => { if (!lista || antes === x) return; antes = x; b.classList.toggle('on', x); revela(); pintaMarca(); }; b.onpointerdown = e => { b.setPointerCapture(e.pointerId); s(true); }; b.onpointerup = b.onpointercancel = () => s(false); b.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') s(true); }; b.onkeyup = () => s(false); }
$('#histo').onclick = () => { avisar = !avisar; if (avisar) tosta('Rojo: luces perdidas. Azul: sombras perdidas.'); pintaBotones(); revela(); };
const copiable = () => { const a = {}; for (const k in E.a) if (!GEO.includes(k)) a[k] = E.a[k]; return { a, c: E.c }; };
$('#eMas').onclick = () => lista && menu('Opciones', [['Copiar ajustes', () => { copia = copiable(); N.prefPon('copia', JSON.stringify(copia)); tosta('Ajustes copiados'); }], ...(copia ? [['Pegar ajustes', () => { pega(E, copia); cambio(); marca(); pintaPanel(); }]] : []), ['Restablecer todo', () => { E = nuevo(); mSel = -1; cambio(true); marca(); pintaPanel(); }], ['Datos de la foto', () => { hoja(`<h2>${txt(foto.nombre)}</h2>` + [[info.marca, info.modelo].filter(Boolean).join(' '), info.lente, exif(info), info.fecha ? new Date(info.fecha * 1000).toLocaleString('es-MX') : '', `${info.w} × ${info.h} px · ${(info.w * info.h / 1e6).toFixed(1)} MP`].filter(Boolean).map(x => `<p>${txt(x)}</p>`).join('')); }]]);
const pega = (ed, c) => { const g = {}; for (const k in ed.a) if (GEO.includes(k)) g[k] = ed.a[k]; ed.a = { ...g, ...c.a }; ed.c = JSON.parse(JSON.stringify(c.c)); };
$('#bFotos').onclick = () => N.elegir(); $('#bCarpeta').onclick = () => N.carpeta(); $('#gCancela').onclick = () => { sel = null; pintaSel(); };
$('#gQuitar').onclick = () => { const L = [...sel]; confirma(`¿Quitar ${L.length === 1 ? '1 foto' : L.length + ' fotos'} de PachiRAW? Los archivos originales se quedan en tu teléfono.`, 'Quitar', () => { N.quitar(L.join(',')); sel = null; galeria(); pintaSel(); }); };
$('#gPegar').onclick = () => { const L = [...sel]; L.forEach(id => { const ed = leeEd(N.cargar(id)); pega(ed, copia); N.guardar(id, JSON.stringify(ed)); }); N.rehacerMinis(JSON.stringify(L.map(id => ({ id, p: aplana(leeEd(N.cargar(id)), fotos.find(f => f.id === id).jpg) })))); tosta('Ajustes pegados en ' + L.length + (L.length === 1 ? ' foto' : ' fotos')); sel = null; galeria(); pintaSel(); };
$('#gExportar').onclick = () => hojaExp([...sel]);
$('#gAcerca').onclick = () => { hoja('<h2>PachiRAW ' + txt(N.version()) + '</h2><p>Revelador de fotos RAW libre y sin anuncios. Todo se procesa en tu teléfono y nada se sube a internet.</p><p>Hecho por Israel G. Bistrain y Pachi.</p><p>Software libre con licencia GPLv3. Usa LibRaw para leer los archivos, el método de interpolación RCD de Luis Sanz Rodríguez y el flujo de trabajo de darktable como guía. Incluye zlib, libjpeg-turbo y las letras Inter Tight, Montserrat, Playfair Display, Cormorant, Bebas Neue, Courier Prime, Caveat y Great Vibes (licencia OFL).</p><div class="par"><button class="gris" id="t0">Mi blog</button><button class="claro" id="t1">Cerrar</button></div>'); $('#t0').onclick = () => N.blog(); $('#t1').onclick = cierra; };
new ResizeObserver(() => { if (foto && lista) { coloca(); revela(); if (ficha === 'curva') dibujaCurva(); } }).observe(escena);
galeria();
