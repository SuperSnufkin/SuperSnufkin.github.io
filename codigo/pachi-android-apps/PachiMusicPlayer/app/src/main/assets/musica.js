'use strict';
const APP = { nombre: 'PachiMusicPlayer', privacidad: 'No pide permiso de internet, no tiene cuentas ni anuncios. Solo lee la música que ya está en tu teléfono y nunca cambia tus archivos.' };
Object.assign(ICO, {
  play: '<path class="lle" d="M7 4l13 8-13 8z"/>', pausa: '<path class="lle" d="M6 4h4v16H6zM14 4h4v16h-4z"/>', sig: '<path class="lle" d="M5 5l10 7-10 7zM16 5h3v14h-3z"/>', ant: '<path class="lle" d="M19 5L9 12l10 7zM5 5h3v14H5z"/>',
  azar: '<path d="M3 7h4l9 10h5M3 17h4l3-3.300M13.500 9.500L16 7h5M18.500 4L21 7l-2.500 3M18.500 14l2.500 3-2.500 3"/>', rep: '<path d="M4 11V8h15M16 5l3 3-3 3M20 13v3H5M8 13l-3 3 3 3"/>', fav: '<path d="M12 20s-7.500-4.600-7.500-10.200A4.200 4.200 0 0 1 12 7.200a4.200 4.200 0 0 1 7.500 2.600C19.500 15.400 12 20 12 20z"/>',
  baja: '<path d="M5 9l7 7 7-7"/>', letra: '<path d="M4 6h16M4 11h11M4 16h16M4 21h8"/>', cola: '<path d="M4 6h16M4 11h16M4 16h8M15 14.500v6l5-3z"/>', eq: '<path d="M6 4v16M12 4v16M18 4v16"/><path d="M3.500 15h5M9.500 8h5M15.500 13h5" stroke-width="3"/>', dormir: '<path d="M19 14.500A8 8 0 1 1 9.500 5a6.500 6.500 0 0 0 9.500 9.500z"/>', asa: '<path d="M5 9h14M5 15h14"/>', x: '<path d="M6 6l12 12M18 6L6 18"/>'
});
const NOTA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 4h13v13.500a3.200 3.200 0 1 1-2-3V8h-9v11.500a3.200 3.200 0 1 1-2-3z"/></svg>';
for (const [i, n] of Object.entries({ bAj: 'ajustes', bBus: 'buscar', bAtras: 'atras', bVolver: 'atras', mS: 'sig', sB: 'baja', sF: 'fav', sM: 'puntos', kZ: 'azar', kA: 'ant', kS: 'sig' })) $('#' + i).innerHTML = ico(n);
Object.entries({ letra: 'Letra', cola: 'Cola', eq: 'Sonido', dormir: 'Dormir' }).forEach(([k, t]) => { $(`[data-v=${k}]`).innerHTML = ico(k) + `<span>${t}</span>`; });
const May = (s) => s ? s[0].toUpperCase() + s.slice(1) : s, sinAc = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''), cta = (n, u, v) => `${n.toLocaleString('en-US')} ${n === 1 ? u : v}`, dos = (n) => String(n).padStart(2, '0');
const dura = (ms) => { const s = Math.max(0, Math.floor(ms / 1000)); return (s >= 3600 ? Math.floor(s / 3600) + ':' + dos(Math.floor(s / 60) % 60) : Math.floor(s / 60)) + ':' + dos(s % 60); }, tiempo = (ms) => { const m = Math.round(ms / 6e4); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : m + ' min'; };
const col = new Intl.Collator('es', { sensitivity: 'base', numeric: true }), ord = (a, b) => col.compare(a, b);
const C = Object.assign({ fuera: [], cortos: true, pest: 'canciones', oc: 'nombre', oa: 'nombre' }, leer('vista')), guardarC = () => escribir('vista', C);

// ---------- biblioteca ----------
let T = [], B = [], porId = new Map(), porK = new Map(), Al = [], Ar = [], Ca = [], Cat = [], perm = 'cargando';
const clave = (s) => s.c + '/' + s.f, corta = (p) => p.replace(/^\/storage\/emulated\/0\/?/, '').replace(/^\/storage\/([^/]+)\/?/, 'SD/') || 'Memoria interna';
function cargar() {
  T = JSON.parse(P.biblioteca()).map((a) => ({ id: a[0], t: a[1], a: a[2], al: a[3], ai: a[4], c: a[5], f: a[6], d: a[7], n: a[8], m: a[9], q: sinAc(a[1] + ' ' + a[2] + ' ' + a[3]) })); porId = new Map(T.map((s) => [s.id, s])); porK = new Map(T.map((s) => [clave(s), s])); armar();
}
const grupo = (l, k) => { const m = new Map(); for (const s of l) { const v = k(s), g = m.get(v); if (g) g.push(s); else m.set(v, [s]); } return m; };
const porPista = (a, b) => a.n - b.n || ord(a.t, b.t);
function armar() {
  const base = C.cortos ? T.filter((s) => s.d >= 30000 || !s.d) : T, fu = new Set(C.fuera); Cat = [...grupo(base, (s) => s.c)].map(([c, l]) => ({ id: c, n: c.split('/').pop() || c, l: l.sort(porPista) })).sort((a, b) => ord(a.id, b.id));
  B = base.filter((s) => !fu.has(s.c)); Ca = Cat.filter((c) => !fu.has(c.id));
  Al = [...grupo(B, (s) => s.ai)].map(([id, l]) => { const a = new Set(l.map((s) => s.a)); return { id, n: l[0].al, a: a.size === 1 ? l[0].a : 'Varios artistas', l: l.sort(porPista), m: Math.max(...l.map((s) => s.m)) }; });
  Ar = [...grupo(B, (s) => s.a)].map(([n, l]) => ({ id: n, n, l: l.sort((a, b) => ord(a.al, b.al) || porPista(a, b)), al: new Set(l.map((s) => s.ai)).size })).sort((a, b) => ord(a.n, b.n));
}
// Favoritas y listas recuerdan el archivo además del número: si Android vuelve a numerar la música, no se pierden.
const G = Object.assign({ fav: [], listas: [] }, leer('listas')), guardarG = () => { if (!escribir('listas', G)) pan('No se pudo guardar. Revisa si queda espacio.'); }, ficha = (s) => ({ id: s.id, k: clave(s) });
const real = (e) => { const s = porId.get(e.id); return s && clave(s) === e.k ? s : porK.get(e.k); }, esFav = (s) => G.fav.some((e) => e.k === clave(s));
function favorita(s) { const k = clave(s), i = G.fav.findIndex((e) => e.k === k); if (i >= 0) G.fav.splice(i, 1); else G.fav.unshift(ficha(s)); guardarG(); return i < 0; }
const lista = (id) => id === 'fav' ? { id: 'fav', n: 'Favoritas', c: G.fav } : G.listas.find((l) => l.id === id);

// ---------- pantallas ----------
let ver = null, bus = null, X = null; // ver: {q, id} cuando se abrió un álbum, artista, carpeta o lista; X: estado del motor
const L = $('#lista'), port = (s, w = 160) => `<span class="por">${NOTA}${s ? `<img loading="lazy" decoding="async" alt="" src="https://pachi.local/p?al=${s.ai}&id=${s.id}&w=${w}" onerror="this.remove()">` : ''}</span>`;
const fila = (s, i, n) => `<div class="can${X && X.x && X.x.id === s.id ? ' ya' : ''}" data-id="${s.id}"><button class="c crudo" data-i="${i}">${n === undefined ? port(s) : `<span class="n">${n}</span>`}<span class="cuerpo"><b>${esc(s.t)}</b><small>${esc(s.a)}</small></span><span class="du">${dura(s.d)}</span></button><button class="ico" data-m="${i}" aria-label="Opciones de ${esc(s.t)}">${ico('puntos')}</button></div>`;
const item = (q, g, s, t2) => `<button class="itm crudo" data-q="${q}" data-g="${esc(g.id)}">${s === null ? '' : port(s, 200)}<span class="cuerpo"><b>${esc(g.n)}</b><small>${esc(t2)}</small></span></button>`;
let R = [], fin = 0, hacer = null; const ojo = new IntersectionObserver((e) => { if (e[0].isIntersecting) tanda(); }, { root: L, rootMargin: '1500px' });
function tanda(n = 80) { const f = $('#fin'); if (!f || fin >= R.length) return; const t = Math.min(R.length, fin + n); let h = ''; for (; fin < t; fin++) h += hacer(R[fin], fin); f.insertAdjacentHTML('beforebegin', h); ojo.unobserve(f); if (fin < R.length) ojo.observe(f); }
function poblar(l, f, antes, y) { R = l; fin = 0; hacer = f; L.innerHTML = (antes || '') + '<div id="fin" style="height:1px"></div>'; tanda(); while (fin < R.length && L.scrollHeight < y + L.clientHeight) tanda(400); L.scrollTop = y; }
const ORC = { nombre: ['Nombre', (a, b) => ord(a.t, b.t)], fecha: ['Más nuevas', (a, b) => b.m - a.m || ord(a.t, b.t)], larga: ['Más largas', (a, b) => b.d - a.d], breve: ['Más cortas', (a, b) => a.d - b.d] }, ORA = { nombre: ['Nombre', (a, b) => ord(a.n, b.n)], artista: ['Artista', (a, b) => ord(a.a, b.a) || ord(a.n, b.n)], fecha: ['Más nuevos', (a, b) => b.m - a.m || ord(a.n, b.n)] };
let sonar = []; // la lista que se toca al elegir una canción
function pintar(guarda) {
  const y = guarda ? L.scrollTop : 0, F = $('#filtros'), t = C.pest; F.hidden = true; $('#cajaBus').hidden = bus === null; $('#bAtras').hidden = !ver && bus === null; $('#bBus').hidden = bus !== null || perm !== 'si' || !T.length; $$('.pest button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.t === t)); $('#tit').className = '';
  if (perm !== 'si') return sinPermiso(); sonar = [];
  if (bus !== null) { $('#tit').textContent = 'Buscar'; return buscando(y); }
  if (ver) return pintarGrupo(y); $('#tit').textContent = May(t === 'albumes' ? 'álbumes' : t);
  if (t !== 'listas' && !B.length) { L.innerHTML = `<p class="vacio">${T.length ? 'No hay música en las carpetas elegidas. Revísalas en Opciones.' : 'No encontré música en este teléfono. Cópiala, por ejemplo, a la carpeta Music.'}</p><div class="acc"><button class="boton lleno" id="vE">Buscar otra vez</button></div>`; $('#vE').onclick = () => P.escanear(); return; }
  const orden = (O, k) => { F.hidden = false; F.innerHTML = Object.entries(O).map(([q, [n]]) => `<button class="chip" data-o="${q}" aria-pressed="${C[k] === q}">${n}</button>`).join(''); $$('[data-o]', F).forEach((b) => b.onclick = () => { C[k] = b.dataset.o; guardarC(); pintar(); }); };
  if (t === 'canciones') { orden(ORC, 'oc'); sonar = [...B].sort(ORC[C.oc][1]); poblar(sonar, (s, i) => fila(s, i), botones(cta(B.length, 'canción', 'canciones')), y); }
  if (t === 'albumes') { orden(ORA, 'oa'); poblar([...Al].sort(ORA[C.oa][1]), (g) => item('albumes', g, g.l[0], `${g.a} · ${g.l.length}`), '', y); }
  if (t === 'artistas') poblar(Ar, (g) => item('artistas', g, g.l[0], `${cta(g.al, 'álbum', 'álbumes')} · ${cta(g.l.length, 'canción', 'canciones')}`), '', y);
  if (t === 'carpetas') poblar(Ca, (g) => item('carpetas', g, g.l[0], `${corta(g.id)} · ${g.l.length}`), '', y);
  if (t === 'listas') {
    const ls = [lista('fav'), ...G.listas]; poblar(ls, (l) => { const v = l.c.map(real).filter(Boolean); return item('listas', l, v[0], cta(v.length, 'canción', 'canciones')); }, '', y);
    L.insertAdjacentHTML('beforeend', '<div class="acc" style="padding-top:14px"><button class="boton lleno" id="lN">Lista nueva</button><button class="boton" id="lI">Importar M3U</button></div>');
    $('#lN').onclick = async () => { const n = await preguntar('Lista nueva', '', 'Crear'); if (n) { const l = crear(n, []); ver = { q: 'listas', id: l.id }; pintar(); } }; $('#lI').onclick = () => P.abrir();
  }
}
const botones = (t) => `<div class="acc"><button class="boton lleno" data-p="0">Tocar</button><button class="boton" data-p="1">Aleatorio</button></div>`;
function sinPermiso() { $('#tit').textContent = 'Música'; L.innerHTML = perm === 'cargando' ? '<p class="vacio">Buscando tu música…</p>' : perm === 'falla' ? '<p class="vacio">Android no respondió.</p><div class="acc"><button class="boton lleno" id="bP">Intentar de nuevo</button></div>' : `<p class="vacio">Para mostrar tu música, PachiMusicPlayer necesita permiso para leer los audios del teléfono.<br><br>No tiene internet: nada sale de aquí.</p><div class="acc"><button class="boton lleno" id="bP">${perm === 'nunca' ? 'Abrir ajustes' : 'Dar permiso'}</button></div>`; const b = $('#bP'); if (b) b.onclick = () => perm === 'falla' ? P.escanear() : perm === 'nunca' ? P.ajustesApp() : P.pedirPermiso(); }
function pintarGrupo(y) {
  const { q, id } = ver, es = q === 'listas', g = es ? lista(id) : (q === 'albumes' ? Al : q === 'artistas' ? Ar : Ca).find((x) => String(x.id) === String(id)); if (!g) { ver = null; return pintar(); }
  const l = es ? g.c.map(real).filter(Boolean) : g.l, tot = l.reduce((a, s) => a + s.d, 0); sonar = l; $('#tit').className = 'crudo'; $('#tit').textContent = g.n;
  const p = q === 'albumes' ? g.a : q === 'carpetas' ? corta(g.id) : q === 'artistas' ? cta(g.al, 'álbum', 'álbumes') : l.length < g.c.length ? (g.c.length - l.length === 1 ? 'Una no está' : g.c.length - l.length + ' no están') + ' en el teléfono' : '';
  const enc = `<div class="enc crudo">${port(l[0], 320)}<p>${p ? esc(p) + '<br>' : ''}${cta(l.length, 'canción', 'canciones')}<br>${tiempo(tot)}</p></div>${l.length ? botones() : `<p class="vacio">${id === 'fav' ? 'Toca el corazón en una canción para guardarla aquí.' : 'Esta lista está vacía. Agrega canciones desde los tres puntos de cada una.'}</p>`}${es ? '<div class="acc"><button class="boton" id="gO">Opciones de la lista</button></div>' : ''}`;
  if (q === 'artistas') { let u = null; poblar(l, (s, i) => { const h = s.ai !== u ? `<h2 class="crudo">${esc(s.al)}</h2>` : ''; u = s.ai; return h + fila(s, i, s.n % 1000 || '·'); }, enc, y); }
  else if (es) { poblar(l, (s, i) => fila(s, i).replace(/<\/div>$/, `<span class="asa" data-a="${i}">${ico('asa')}</span></div>`), enc, y); arrastrar(L, '.can', (de, a) => { const x = g.c.findIndex((e) => real(e) === l[de]), z = g.c.findIndex((e) => real(e) === l[a]); g.c.splice(z, 0, g.c.splice(x, 1)[0]); guardarG(); pintar(true); }); $('#gO').onclick = () => opcionesLista(g, l); }
  else poblar(l, (s, i) => fila(s, i, q === 'albumes' ? s.n % 1000 || i + 1 : i + 1), enc, y);
}
function buscando(y) {
  const w = sinAc(bus).split(/\s+/).filter(Boolean); if (!w.length) { L.innerHTML = '<p class="vacio">Escribe para buscar en toda tu música.</p>'; return; } const va = (t) => w.every((x) => t.includes(x));
  const c = B.filter((s) => va(s.q)), ar = Ar.filter((g) => va(sinAc(g.n))).slice(0, 5), al = Al.filter((g) => va(sinAc(g.n + ' ' + g.a))).slice(0, 8), ca = Ca.filter((g) => va(sinAc(g.n))).slice(0, 5), li = [lista('fav'), ...G.listas].filter((l) => va(sinAc(l.n)));
  const h = (t, x) => x ? `<h2>${t}</h2>${x}` : ''; sonar = c; if (!c.length && !ar.length && !al.length && !ca.length && !li.length) { L.innerHTML = '<p class="vacio">No hay nada con esas palabras.</p>'; return; }
  poblar(c, (s, i) => fila(s, i), h('Artistas', ar.map((g) => item('artistas', g, g.l[0], cta(g.l.length, 'canción', 'canciones'))).join('')) + h('Álbumes', al.map((g) => item('albumes', g, g.l[0], g.a)).join('')) + h('Listas', li.map((g) => item('listas', g, g.c.map(real).find(Boolean), cta(g.c.length, 'canción', 'canciones'))).join('')) + h('Carpetas', ca.map((g) => item('carpetas', g, g.l[0], corta(g.id))).join('')) + (c.length ? '<h2>Canciones</h2>' : ''), y);
}
const ids = (l) => JSON.stringify(l.map((s) => s.id)); let antes = null; // a dónde regresar al cerrar lo que se abrió desde la búsqueda
L.onclick = (e) => {
  const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
  if (d.i !== undefined) { P.poner(ids(sonar), +d.i, !!(X && X.az)); return prontoEstado(); } if (d.m !== undefined) return opcionesCancion(sonar[+d.m]); if (d.p !== undefined) { P.poner(ids(sonar), d.p === '1' ? -1 : 0, d.p === '1'); return prontoEstado(); }
  if (d.q) { antes = { bus, y: L.scrollTop, ver }; bus = null; ver = { q: d.q, id: d.g }; pintar(); }
};
function regresar() { if (bus !== null && !ver) { bus = null; $('#bus').value = ''; antes = null; return pintar(); } ver = antes ? antes.ver : null; bus = antes ? antes.bus : null; const y = antes ? antes.y : 0; antes = null; pintar(); while (fin < R.length && L.scrollHeight < y + L.clientHeight) tanda(400); L.scrollTop = y; }
$('#bAtras').onclick = regresar; $('#bBus').onclick = () => { bus = ''; ver = null; antes = null; $('#bus').value = ''; pintar(); $('#bus').focus(); }; let rb; $('#bus').oninput = (e) => { bus = e.target.value; clearTimeout(rb); rb = setTimeout(() => bus !== null && pintar(), 120); };
$$('.pest button').forEach((b) => b.onclick = () => { C.pest = b.dataset.t; guardarC(); ver = null; bus = null; antes = null; $('#bus').value = ''; pintar(); });

// arrastrar por el asa para cambiar el orden
function arrastrar(caja, sel, alSoltar) {
  caja.onpointerdown = (e) => {
    const a = e.target.closest('.asa'); if (!a) return; e.preventDefault(); const f = a.closest(sel), H = f.offsetHeight, hs = $$(sel, caja), de = hs.indexOf(f), y0 = e.clientY, s0 = caja.scrollTop; let k = de, yy = e.clientY, rl; a.setPointerCapture(e.pointerId); f.classList.add('mov'); tic();
    const poner = () => { const dy = yy - y0 + caja.scrollTop - s0; f.style.transform = `translateY(${dy}px)`; k = Math.max(0, Math.min(hs.length - 1, de + Math.round(dy / H))); hs.forEach((x, i) => { if (x !== f) x.style.transform = i > de && i <= k ? `translateY(${-H}px)` : i < de && i >= k ? `translateY(${H}px)` : ''; }); };
    const rodar = () => { const r = caja.getBoundingClientRect(), v = yy < r.top + 50 ? -9 : yy > r.bottom - 50 ? 9 : 0; if (v) { caja.scrollTop += v; poner(); } rl = requestAnimationFrame(rodar); }; rl = requestAnimationFrame(rodar);
    a.onpointermove = (v) => { yy = v.clientY; poner(); }; a.onpointerup = a.onpointercancel = (v) => { cancelAnimationFrame(rl); a.onpointermove = a.onpointerup = a.onpointercancel = null; hs.forEach((x) => { x.style.transform = ''; x.classList.remove('mov'); }); if (v.type === 'pointerup' && k !== de) alSoltar(+a.dataset.a, +$('.asa', hs[k]).dataset.a); };
  };
}
// ---------- canciones y listas ----------
const crear = (n, c) => { const l = { id: 'l' + Date.now().toString(36) + Math.floor(Math.random() * 1e4), n, c }; G.listas.push(l); guardarG(); return l; };
const op = (o, t, s, m) => `<button class="fila" data-o="${o}"><span class="cuerpo"><b${m ? ' class="peligro"' : ''}>${t}</b>${s ? `<small class="crudo">${esc(s)}</small>` : ''}</span></button>`;
function opcionesCancion(s) {
  if (!s) return; const en = ver && ver.q === 'listas' && ver.id !== 'fav' ? lista(ver.id) : null;
  const h = hoja(`<h2 class="crudo">${esc(s.t)}</h2><p class="crudo">${esc(s.a)}</p>${op('d', 'Tocar después')}${op('f', 'Agregar al final de la cola')}${op('l', 'Agregar a una lista')}${op('v', esFav(s) ? 'Quitar de favoritas' : 'Agregar a favoritas')}${en ? op('q', 'Quitar de esta lista') : ''}${op('a', 'Ver el álbum', s.al)}${op('r', 'Ver el artista', s.a)}<p class="nota crudo">${esc(corta(s.c) + '/' + s.f)}</p><button class="boton" data-o="x">Cerrar</button>`);
  $$('[data-o]', h.v).forEach((b) => b.onclick = () => {
    const o = b.dataset.o; h.cerrar(); if (o === 'd') { P.despues(ids([s])); pan('Sigue después de esta'); } if (o === 'f') { P.alFinal(ids([s])); pan('Al final de la cola'); } if (o === 'l') aLista([s]); if (o === 'v') { pan(favorita(s) ? 'En favoritas' : 'Ya no está en favoritas'); if (!$('#principal').hidden) pintar(true); pintarFav(); }
    if (o === 'q') { const i = en.c.findIndex((e) => real(e) === s), [e] = en.c.splice(i, 1); guardarG(); pintar(true); pan('Quitada de la lista', 'Deshacer', () => { en.c.splice(i, 0, e); guardarG(); pintar(true); }); }
    if (o === 'a' || o === 'r') { cerrarSon(); bus = null; antes = null; ver = o === 'a' ? { q: 'albumes', id: s.ai } : { q: 'artistas', id: s.a }; pintar(); } if (o !== 'x') prontoEstado();
  });
}
function aLista(l) {
  const h = hoja(`<h2>Agregar a una lista</h2>${G.listas.map((x, i) => op(i, esc(x.n), cta(x.c.length, 'canción', 'canciones'))).join('')}<div class="par"><button class="boton" data-o="x">Cancelar</button><button class="boton lleno" data-o="n">Lista nueva</button></div>`);
  const meter = (g) => { const ya = new Set(g.c.map((e) => e.k)), n = l.filter((s) => !ya.has(clave(s))); g.c.push(...n.map(ficha)); guardarG(); pan(n.length ? `En «${g.n}»` : `Ya estaba en «${g.n}»`); };
  $$('[data-o]', h.v).forEach((b) => b.onclick = async () => { const o = b.dataset.o; h.cerrar(); if (o === 'x') return; if (o === 'n') { const n = await preguntar('Lista nueva', '', 'Crear'); if (n) meter(crear(n, [])); } else meter(G.listas[+o]); });
}
function opcionesLista(g, l) {
  const f = g.id === 'fav', h = hoja(`<h2 class="crudo">${esc(g.n)}</h2>${l.length ? op('d', 'Tocar después') + op('f', 'Agregar al final de la cola') + op('e', 'Exportar como M3U', 'Sirve en otros reproductores') : ''}${f ? '' : op('n', 'Cambiar nombre') + op('b', 'Borrar lista', 'Tus canciones no se borran', 1)}<button class="boton" data-o="x" style="margin-top:16px">Cerrar</button>`);
  $$('[data-o]', h.v).forEach((b) => b.onclick = async () => {
    const o = b.dataset.o; h.cerrar(); if (o === 'd') { P.despues(ids(l)); pan('Siguen después de esta'); } if (o === 'f') { P.alFinal(ids(l)); pan('Al final de la cola'); } if (o === 'e') P.exportar(g.n.replace(/[\\/:*?"<>|]/g, ' ').trim() + '.m3u8', 'audio/x-mpegurl', aM3u(g.n, l));
    if (o === 'n') { const n = await preguntar('Cambiar nombre', g.n, 'Guardar'); if (n) { g.n = n; guardarG(); pintar(true); } } if (o === 'b' && await confirmar('¿Borrar la lista?', `Se borra «${g.n}». Las canciones siguen en tu teléfono.`, 'Borrar', true)) { const i = G.listas.indexOf(g); G.listas.splice(i, 1); guardarG(); regresar(); pan('Lista borrada', 'Deshacer', () => { G.listas.splice(i, 0, g); guardarG(); pintar(true); }); }
  });
}
const aM3u = (n, l) => `#EXTM3U\n#PLAYLIST:${n}\n` + l.map((s) => `#EXTINF:${Math.round(s.d / 1000)},${s.a} - ${s.t}\n${clave(s)}\n`).join('');
/** Encuentra las canciones de un M3U aunque venga de otro aparato: ruta completa, final de la ruta o nombre del archivo. */
function deM3u(t) {
  const nom = (t.match(/^#PLAYLIST:(.+)$/m) || [])[1], r = []; let faltan = 0; const lim = (s) => sinAc(s).replace(/[^\x20-\x7e]/g, ''), dosU = new Map(), una = new Map();
  for (const s of T) { const a = lim(s.f), b = lim(s.c.split('/').pop()) + '/' + a; dosU.set(b, s); una.set(a, una.has(a) ? null : s); }
  for (let x of t.replace(/^\uFEFF/, '').split(/\r?\n/)) { x = x.trim(); if (!x || x[0] === '#') continue; if (/^file:|%[0-9a-f]{2}/i.test(x)) try { x = decodeURIComponent(x.replace(/^file:\/\//i, '')); } catch (e) {} x = x.replace(/\\/g, '/'); const p = x.split('/'), s = porK.get(x) || dosU.get(lim(p.slice(-2).join('/'))) || una.get(lim(p[p.length - 1])); if (s) r.push(s); else faltan++; }
  return { nom: nom && nom.trim(), l: r, faltan };
}
oyentes.abierto = async (t) => { if (t == null) return pan('No se pudo leer el archivo'); const m = deM3u(t); if (!m.l.length) return pan(m.faltan ? 'Ninguna canción de esa lista está en el teléfono' : 'Ese archivo no es una lista M3U'); const n = await preguntar('Guardar lista importada', m.nom || 'Lista importada', 'Guardar'); if (!n) return; const g = crear(n, m.l.map(ficha)); C.pest = 'listas'; ver = { q: 'listas', id: g.id }; bus = null; pintar(); pan(m.faltan ? `${cta(m.l.length, 'canción', 'canciones')}. ${m.faltan === 1 ? 'Una no está' : m.faltan + ' no están'} en el teléfono.` : cta(m.l.length, 'canción', 'canciones')); };
oyentes.guardado = (si) => pan(si ? 'Lista exportada' : 'No se pudo guardar');

// ---------- lo que suena ----------
let modo = '', vc = -1, sonX = '', arr = false, reloj = 0, LT = null, desdeT = 0;
const posAhora = () => X ? Math.min(X.d || 1e12, X.p + (X.s && !arr ? performance.now() - desdeT : 0)) : 0;
function estado() {
  const a = X; X = JSON.parse(P.estado()); desdeT = performance.now(); if (X.m) pan(X.m); const x = X.x; $('#mini').hidden = !x; document.documentElement.classList.toggle('suena', X.s);
  if (!x) { if (!$('#son').hidden) cerrarSon(); return; } const u = x.u + '|' + x.id;
  if (u !== sonX) {
    sonX = u; $('#mA .por').outerHTML = port(x); $('#mA b').textContent = $('#sT').textContent = x.t; $('#mA small').textContent = x.a; $('#sA').textContent = x.a + ' · ' + x.al; LT = null;
    $$('#lista .can').forEach((f) => f.classList.toggle('ya', +f.dataset.id === x.id)); pintarFav(); if (!$('#son').hidden && modo !== 'cola') centro();
  }
  if (!a || a.s !== X.s || !$('#mT').innerHTML) { const i = X.s ? 'pausa' : 'play', t = X.s ? 'Pausar' : 'Tocar'; $('#mT').innerHTML = $('#kT').innerHTML = ico(i); $('#mT').setAttribute('aria-label', t); $('#kT').setAttribute('aria-label', t); }
  $('#sD').textContent = E.estilo === 'terminal' ? 'pachi@musica:~$ ' + (X.s ? 'play' : 'pause') : `${X.i + 1} de ${X.n}`; $('#kZ').setAttribute('aria-pressed', X.az); $('#kR').setAttribute('aria-pressed', X.r > 0); $('#kR').setAttribute('aria-label', ['No repetir', 'Repetir todo', 'Repetir esta'][X.r]); if ($('#kR').dataset.r !== String(X.r)) { $('#kR').dataset.r = X.r; $('#kR').innerHTML = ico('rep') + (X.r === 2 ? '<em>1</em>' : ''); }
  $('[data-v=dormir] span').textContent = X.do > 0 ? Math.ceil(X.do / 6e4) + ' min' : X.do < 0 ? 'Al final' : 'Dormir'; $('[data-v=dormir]').setAttribute('aria-pressed', X.do !== 0);
  if (vc !== X.vc) { vc = X.vc; if (modo === 'cola' && !$('#son').hidden && !$('.mov')) centro(true); } avance();
}
function avance() {
  if (!X || !X.x) return; const p = posAhora(), f = X.d ? Math.min(1, p / X.d) : 0; $('#mP').style.width = f * 100 + '%'; if ($('#son').hidden) return;
  if (!arr) { const r = $('#sR'); r.value = f * 1000; r.style.setProperty('--v', f * 100 + '%'); $('#sP').textContent = dura(p); } $('#sU').textContent = dura(X.d); if (modo === 'letra') seguirLetra(p);
}
function latir() { clearTimeout(reloj); if (document.hidden) return; estado(); reloj = setTimeout(latir, 1000); }
setInterval(() => { if (!document.hidden && X && X.s) avance(); }, 200); document.addEventListener('visibilitychange', latir);
const prontoEstado = () => { setTimeout(estado, 60); setTimeout(estado, 400); }, manda = (f) => () => { tic(); f(); prontoEstado(); };
$('#mT').onclick = $('#kT').onclick = manda(() => P.alternar()); $('#mS').onclick = $('#kS').onclick = manda(() => P.siguiente()); $('#kA').onclick = manda(() => P.anterior()); $('#kZ').onclick = manda(() => P.aleatorio()); $('#kR').onclick = manda(() => P.repetir());
const rg = $('#sR'); rg.oninput = () => { arr = true; rg.style.setProperty('--v', rg.value / 10 + '%'); $('#sP').textContent = dura(rg.value / 1000 * X.d); }; rg.onchange = () => { const ms = Math.round(rg.value / 1000 * X.d); P.buscar(ms); X.p = ms; desdeT = performance.now(); arr = false; prontoEstado(); };
$('#mA').onclick = () => { $('#principal').hidden = true; $('#son').hidden = false; modo = ''; centro(); estado(); }; const cerrarSon = () => { if ($('#son').hidden) return; $('#son').hidden = true; $('#principal').hidden = false; pintar(true); }; $('#sB').onclick = cerrarSon;
const actual = () => X && X.x && (porId.get(X.x.id) || null); function pintarFav() { const s = actual(); $('#sF').setAttribute('aria-pressed', !!(s && esFav(s))); }
$('#sF').onclick = () => { const s = actual(); if (s) { tic(); pan(favorita(s) ? 'En favoritas' : 'Ya no está en favoritas'); pintarFav(); } }; $('#sM').onclick = () => { const s = actual(); if (s) { const v = ver; ver = null; opcionesCancion(s); ver = v; } else pan('Esa canción ya no está en el teléfono'); };
$$('[data-v]').forEach((b) => b.onclick = () => { const v = b.dataset.v; if (v === 'eq') return sonido(); if (v === 'dormir') return dormir(); modo = modo === v ? '' : v; centro(); });
function centro(guarda) {
  const c = $('#sC'), v = $('.ro', c), y = guarda && v ? v.scrollTop : -1; $$('.barraS [data-v=letra],.barraS [data-v=cola]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.v === modo)); if (!X || !X.x) return;
  if (!modo) c.innerHTML = port(X.x, 900);
  if (modo === 'letra') { if (LT && LT.id === X.x.id) pintarLetra(); else { c.innerHTML = '<p class="vacio">Buscando la letra…</p>'; P.pedirLetra(String(X.x.id)); } }
  if (modo === 'cola') {
    const l = JSON.parse(P.cola()), a = Math.max(0, X.i - 30), z = Math.min(l.length, X.i + 200);
    c.innerHTML = `<div class="ro">${l.slice(a, z).map((s, k) => `<div class="can${a + k === X.i ? ' ya' : ''}"><button class="c crudo" data-u="${s.u}"><span class="cuerpo"><b>${esc(s.t)}</b><small>${esc(s.a)}</small></span></button><button class="ic" data-x="${s.u}" aria-label="Quitar ${esc(s.t)}">${ico('x')}</button><span class="asa" data-a="${a + k}">${ico('asa')}</span></div>`).join('')}${z < l.length ? `<p class="vacio" style="padding:16px">y ${cta(l.length - z, 'más', 'más')}</p>` : ''}<div class="acc" style="padding-top:12px"><button class="boton" id="cG">Guardar lista</button><button class="boton" id="cL">Vaciar</button></div></div>`;
    const r = $('.ro', c), h = $('.ya', r); r.scrollTop = y >= 0 ? y : h ? h.offsetTop - r.offsetTop - 70 : 0;
    r.onclick = (e) => { const b = e.target.closest('button'); if (!b) return; if (b.dataset.u) { P.irA(b.dataset.u); prontoEstado(); } if (b.dataset.x) { P.quitar(b.dataset.x); prontoEstado(); } }; arrastrar(r, '.can', (de, k) => { P.mover(de, k); prontoEstado(); });
    $('#cG').onclick = async () => { const n = await preguntar('Guardar la cola como lista', '', 'Guardar'); if (n) { crear(n, l.map((s) => porId.get(s.id)).filter(Boolean).map(ficha)); pan(`En «${n}»`); } }; $('#cL').onclick = async () => { if (await confirmar('¿Vaciar la cola?', 'Solo se queda la canción que está sonando.', 'Vaciar')) { P.limpiarCola(); prontoEstado(); } };
  }
}
oyentes.letraLista = (r) => { LT = { id: r.id, mia: r.mia, l: r.l, k: -2 }; if (X && X.x && X.x.id === r.id && modo === 'letra' && !$('#son').hidden) pintarLetra(); }; oyentes.letra = (id) => { if (LT && String(LT.id) === String(id)) LT = null; if (modo === 'letra') centro(); };
function pintarLetra() {
  const c = $('#sC'), id = String(LT.id); if (!LT.l.length) { c.innerHTML = `<div class="ro let sin"><p>Esta canción no trae letra.</p><p style="color:var(--sub)">Puedes elegir un archivo .lrc o .txt, o indicar en Opciones una carpeta donde tengas tus letras.</p><button class="boton" id="lE">Elegir archivo</button></div>`; $('#lE').onclick = () => P.elegirLetra(id); return; }
  const con = LT.l[0][0] >= 0; LT.k = -2; c.innerHTML = `<div class="ro let${con ? '' : ' sin'}">${LT.l.map(([m, x], i) => `<p data-k="${i}">${esc(x) || (con ? '♪' : '')}</p>`).join('')}<button class="lig" id="lE">${LT.mia ? 'Quitar esta letra' : 'Usar otro archivo'}</button></div>`; $('#lE').onclick = () => LT.mia ? P.quitarLetra(id) : P.elegirLetra(id);
  if (con) $$('[data-k]', c).forEach((p) => p.onclick = () => { P.buscar(LT.l[+p.dataset.k][0]); prontoEstado(); }); let q = 0; $('.ro', c).onscroll = () => { LT.t = performance.now(); }; seguirLetra(posAhora());
}
function seguirLetra(p) {
  if (!LT || !LT.l.length || LT.l[0][0] < 0 || LT.id !== X.x.id) return; let k = -1; while (k + 1 < LT.l.length && LT.l[k + 1][0] <= p + 150) k++; if (k === LT.k) return; const c = $('.ro.let'); if (!c) return; $('.y', c)?.classList.remove('y'); const n = $(`[data-k="${k}"]`, c); LT.k = k; if (!n) return; n.classList.add('y');
  if (LT.auto || !LT.t || performance.now() - LT.t > 3000) { LT.auto = true; c.scrollTo({ top: n.offsetTop - c.offsetTop - c.clientHeight * .35, behavior: 'smooth' }); setTimeout(() => { if (LT) { LT.auto = false; LT.t = 0; } }, 700); }
}
// ---------- sonido y temporizador ----------
const EQ = { Plano: [0, 0, 0, 0, 0], Graves: [6, 4, 0, 0, 0], Agudos: [0, 0, 0, 4, 6], Voz: [-3, 0, 4, 3, -1], Rock: [4, 2, -1, 2, 4], 'Clásica': [3, 2, 0, 2, 3], Noche: [-4, 0, 2, 1, -3] };
function sonido() {
  const h = hoja('<div id="eQ"></div>'), c = $('#eQ'), e = JSON.parse(P.ecualizador()); let on = e.on, db = e.db; const mio = leer('eq-mio');
  const mandar = () => P.ponerEcualizador(on, JSON.stringify(db)), pinta = () => {
    const Q = mio ? { ...EQ, 'Mío': mio } : EQ, es = Object.keys(Q).find((k) => Q[k].every((v, i) => Math.abs(v - db[i]) < .3));
    c.className = on ? '' : 'apag'; c.innerHTML = `<h2>Ecualizador</h2>${interruptor('eO', 'Usar el ecualizador', e.sirve ? '' : 'Este teléfono no lo permitió la última vez', on)}<div class="chips" style="margin-top:14px">${Object.keys(Q).map((k) => `<button class="chip" data-k="${k}" aria-pressed="${on && k === es}">${k}</button>`).join('')}</div><div class="bandas">${['60', '230', '910', '3.6k', '14k'].map((n, i) => `<div><b>${db[i] > 0 ? '+' : ''}${Math.round(db[i])}</b><span class="v" data-b="${i}" role="slider" tabindex="0" aria-label="${n} hercios" aria-valuemin="-12" aria-valuemax="12" aria-valuenow="${Math.round(db[i])}"><i style="top:${50 - db[i] / 12 * 44}%"></i></span>${n}</div>`).join('')}</div><div class="par"><button class="boton" id="eG">Guardar</button><button class="boton lleno" id="eC">Listo</button></div>`;
    $('#eO').onclick = () => { on = !on; mandar(); pinta(); }; $$('[data-k]', c).forEach((b) => b.onclick = () => { db = [...Q[b.dataset.k]]; on = true; mandar(); pinta(); }); $('#eC').onclick = () => h.cerrar(); $('#eG').onclick = () => { escribir('eq-mio', db); h.cerrar(); pan('Guardado como «Mío»'); };
    $$('.v', c).forEach((v) => { const i = +v.dataset.b, z = (y) => { const r = v.getBoundingClientRect(); let d = (0.5 - (y - r.top) / r.height) / .44 * 12; d = Math.max(-12, Math.min(12, Math.round(d))); if (Math.abs(d) < 1) d = 0; if (d === db[i]) return; db[i] = d; on = true; c.className = ''; $('i', v).style.top = 50 - d / 12 * 44 + '%'; v.previousElementSibling.textContent = (d > 0 ? '+' : '') + d; mandar(); }; v.onpointerdown = (p) => { v.setPointerCapture(p.pointerId); z(p.clientY); v.onpointermove = (q) => z(q.clientY); v.onpointerup = v.onpointercancel = () => { v.onpointermove = null; pinta(); }; }; });
  }; pinta();
}
function dormir() {
  const h = hoja(`<h2>Temporizador para dormir</h2><p>${X.do > 0 ? `Faltan ${cta(Math.ceil(X.do / 6e4), 'minuto', 'minutos')}. ` : X.do < 0 ? 'Se detiene al terminar esta canción. ' : ''}El volumen baja poco a poco al final.</p><div class="chips">${[10, 20, 30, 45, 60, 90].map((m) => `<button class="chip" data-d="${m}">${m} min</button>`).join('')}<button class="chip" data-d="-1">Al terminar la canción</button></div><div class="par">${X.do ? '<button class="boton peligro" data-d="0">Quitar</button>' : ''}<button class="boton" data-d="x">Cerrar</button></div>`);
  $$('[data-d]', h.v).forEach((b) => b.onclick = () => { h.cerrar(); if (b.dataset.d === 'x') return; const m = +b.dataset.d; P.dormir(m); prontoEstado(); pan(m > 0 ? `Se apaga en ${m} minutos` : m < 0 ? 'Se detiene al terminar la canción' : 'Temporizador quitado'); });
}
// ---------- opciones ----------
const PROPIO = (c) => {
  const fu = new Set(C.fuera), cl = P.carpetaLetras();
  c.innerHTML = `<span class="et">Tu música</span><p class="nota">${cta(B.length, 'canción', 'canciones')}, ${cta(Al.length, 'álbum', 'álbumes')}, ${cta(Ar.length, 'artista', 'artistas')}</p><button class="fila" id="oE"><span class="cuerpo"><b>Buscar música otra vez</b><small>Lo nuevo aparece solo; esto lo hace en este momento</small></span></button>${interruptor('oC', 'Ignorar audios de menos de 30 segundos', 'Notas de voz y tonos', C.cortos)}
  <span class="et">Letras</span><button class="fila" id="oL"><span class="cuerpo"><b>Carpeta de letras</b><small class="crudo">${cl ? esc(cl) : 'Elige dónde guardas tus archivos .lrc. Deben llamarse igual que la canción.'}</small></span></button>${cl ? '<button class="fila" id="oQ"><span class="cuerpo"><b>Dejar de usar esa carpeta</b></span></button>' : ''}
  <span class="et">Carpetas con música</span>${Cat.length ? '<div class="chips"><button class="chip" id="oT">Todas</button><button class="chip" id="oN">Ninguna</button></div>' : '<p class="nota">Todavía no hay carpetas.</p>'}${Cat.map((g, i) => `<button class="fila crudo" role="switch" data-c="${i}" aria-checked="${!fu.has(g.id)}"><span class="cuerpo"><b>${esc(g.n)}</b><small>${esc(corta(g.id))} · ${g.l.length}</small></span><span class="sw"></span></button>`).join('')}`;
  const y = () => { armar(); guardarC(); const z = $('#opcCaja').scrollTop; PROPIO(c); $('#opcCaja').scrollTop = z; };
  $('#oE').onclick = () => P.escanear(); $('#oC').onclick = () => { C.cortos = !C.cortos; y(); }; $('#oL').onclick = () => P.elegirCarpeta(); if (cl) $('#oQ').onclick = () => P.quitarCarpeta(); if (Cat.length) { $('#oT').onclick = () => { C.fuera = []; y(); }; $('#oN').onclick = () => { C.fuera = Cat.map((g) => g.id); y(); }; }
  $$('[data-c]', c).forEach((b) => b.onclick = () => { const id = Cat[+b.dataset.c].id; C.fuera = fu.has(id) ? C.fuera.filter((x) => x !== id) : [...C.fuera, id]; y(); });
};
const verOpciones = () => { $('#principal').hidden = true; $('#opc').hidden = false; opciones($('#opcCaja'), APP, PROPIO); }; $('#bAj').onclick = verOpciones; $('#bVolver').onclick = () => { $('#opc').hidden = true; $('#principal').hidden = false; pintar(); };
oyentes.biblioteca = (p) => { perm = p === 'falla' && T.length ? 'si' : p; if (p === 'si') cargar(); if (!$('#principal').hidden) pintar(true); else if (!$('#opc').hidden) PROPIO($('#oExtra')); pintarFav(); }; oyentes.carpeta = () => { LT = null; if (!$('#opc').hidden) PROPIO($('#oExtra')); };
oyentes.mensaje = (t) => pan(t); oyentes.estilo = () => { if (!$('#opc').hidden) verOpciones(); };
window.atras = () => { if (hojas.length) { hojas[hojas.length - 1].cerrar(); return true; } if (!$('#son').hidden) { if (modo) { modo = ''; centro(); } else cerrarSon(); return true; } if (!$('#opc').hidden) { $('#bVolver').onclick(); return true; } if (ver || bus !== null) { regresar(); return true; } return false; };
pintar(); latir();
