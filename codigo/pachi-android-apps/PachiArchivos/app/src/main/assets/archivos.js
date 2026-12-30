'use strict';
const APP = { nombre: 'PachiArchivos', privacidad: 'No pide permiso de internet. Usa el acceso a todos los archivos solo para mostrarlos y moverlos cuando tú lo pides.' };
Object.assign(ICO, { rejilla: '<path d="M4 5h16M4 12h16M4 19h10"/><path d="M18 16v5M15.500 18.500L18 21l2.500-2.500"/>' });
$('#bAj').innerHTML = ico('ajustes'); $('#bBus').innerHTML = ico('buscar'); $('#bVer').innerHTML = ico('rejilla'); $('#bVolver').innerHTML = $('#bAtras').innerHTML = ico('atras');
const G = { dir: 'M3 6a2 2 0 0 1 2-2h4.500l2.500 3H19a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z', doc: 'M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zM13 3.500V8h4.500z', zip: 'M5 2h14v20H5zM11 3v2.500h2V3zM11 8v2.500h2V8zM10.500 13v5h3v-5z', son: 'M9 4l11-2v14.500a3.500 3.500 0 1 1-2-3.200V7l-7 1.300v10.200a3.500 3.500 0 1 1-2-3.200z', apk: 'M7 9h10v10H7zM8 8a4 4 0 0 1 8 0zM4 10h2v6H4zM18 10h2v6h-2zM9 20h2v2H9zM13 20h2v2h-2z', img: 'M3 4h18v16H3zM6 17l4-6 3 4 2-2 3 4z' };
const X = { zip: ['zip', 'jar', 'cbz'], son: ['mp3', 'm4a', 'wav', 'ogg', 'opus', 'flac', 'aac', 'amr'], img: ['jpg', 'jpeg', 'png', 'webp', 'gif', 'heic', 'heif', 'avif', 'bmp', 'dng', 'nef', 'nrw', 'cr2', 'cr3', 'arw', 'raf', 'orf', 'rw2', 'pef', 'srw', 'x3f', '3fr', 'gpr'], vid: ['mp4', 'mkv', 'webm', 'mov', '3gp', 'avi', 'm4v', 'ts'], apk: ['apk'], pdf: ['pdf'] }, RAW = X.img.slice(9);
const TIPO = {}; for (const k in X) for (const e of X[k]) TIPO[e] = k;
const ext = (n) => { const i = n.lastIndexOf('.'); return i > 0 ? n.slice(i + 1).toLowerCase() : ''; }, tipo = (x) => x.d ? 'dir' : TIPO[ext(x.n)] || 'doc', visible = (x) => ['img', 'vid'].includes(tipo(x));
const DM = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'], dos = (n) => String(n).padStart(2, '0');
const peso = (b) => b < 1000 ? b + ' bytes' : b < 1e6 ? Math.round(b / 1e3) + ' KB' : b < 1e9 ? (b / 1e6).toFixed(1).replace(/\.0$/, '') + ' MB' : (b / 1e9).toFixed(1).replace(/\.0$/, '') + ' GB';
function dia(t) { const d = new Date(t), h = new Date(), a = new Date(h.getFullYear(), h.getMonth(), h.getDate() - 1); return d.toDateString() === h.toDateString() ? 'hoy, ' + d.getHours() + ':' + dos(d.getMinutes()) : d.toDateString() === a.toDateString() ? 'ayer' : `${d.getDate()} ${DM[d.getMonth()]}${d.getFullYear() !== h.getFullYear() ? ' ' + d.getFullYear() : ''}`; }
const C = Object.assign({ orden: 'nombre', baja: false, cuad: false, ocultos: false }, leer('vista')), guardarC = () => escribir('vista', C);
let ruta = null, base = null, L = [], ver = [], q = 0, sel = new Set(), porta = null, pos = {}, modo = 'inicio', ini = null, trabaja = false, espera = 0;

function orden(l) { const s = C.baja ? -1 : 1, n = (a, b) => a.n.localeCompare(b.n, 'es', { numeric: true, sensitivity: 'base' }); return l.filter((x) => C.ocultos || x.n[0] !== '.').sort((a, b) => !!b.d - !!a.d || s * (C.orden === 'fecha' ? a.m - b.m : C.orden === 'peso' ? (a.t || 0) - (b.t || 0) : C.orden === 'tipo' ? ext(a.n).localeCompare(ext(b.n)) : 0) || (C.orden === 'nombre' ? s : 1) * n(a, b)); }
function fila(x, i) {
  const t = tipo(x), m = ['img', 'vid', 'apk', 'pdf', 'son'].includes(t), info = x.d ? (x.c >= 0 ? x.c + (x.c === 1 ? ' elemento' : ' elementos') : dia(x.m)) : peso(x.t) + ' · ' + dia(x.m), s = sel.has(x.r);
  return `<div class="it${s ? ' si' : ''}" role="button" tabindex="0" data-i="${i}"><span class="mi"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill-rule="evenodd" d="${G[t === 'vid' ? 'img' : t === 'pdf' ? 'doc' : t]}"/></svg>${m ? `<img loading="lazy" alt="" src="https://pachi.local/mini?r=${encodeURIComponent(x.r)}&v=${x.m}" onerror="this.remove()">` : ''}${t === 'vid' ? '<svg class="pl" viewBox="0 0 24 24"><path d="M7 4l13 8-13 8z"/></svg>' : ''}${RAW.includes(ext(x.n)) ? '<em>RAW</em>' : ''}</span><span class="cuerpo"><b>${esc(x.n)}</b><small>${info}</small></span>${t === 'zip' && !sel.size ? `<button class="ex" data-ex="${i}">Extraer</button>` : ''}<span class="ok"><svg viewBox="0 0 24 24"><path d="M4 12l6 6L20 6"/></svg></span></div>`;
}
// Se dibujan por tandas: una carpeta con miles de fotos abre igual de rápido.
let puestos = 0; const ojo = new IntersectionObserver((e) => { if (e[0].isIntersecting) tanda(); }, { root: $('#lista'), rootMargin: '900px' });
function tanda() { const c = $('#cajaL'), f = $('#fin'); if (!c || puestos >= ver.length) return; const n = Math.min(ver.length, puestos + 120); c.insertAdjacentHTML('beforeend', ver.slice(puestos, n).map((x, i) => fila(x, puestos + i)).join('')); puestos = n; ojo.unobserve(f); if (n < ver.length) ojo.observe(f); }
function pintarLista(hasta = 0, vacio = 'Esta carpeta está vacía.') {
  const c = $('#lista'); puestos = 0; c.innerHTML = ver.length ? `<div id="cajaL" class="${C.cuad ? 'cuad' : ''}"></div><div id="fin" style="height:1px"></div>` : `<p class="vacio">${vacio}</p>`; tanda(); while (puestos < ver.length && c.scrollHeight < hasta + c.clientHeight) tanda(); c.scrollTop = hasta; pintarPie();
}
function cabecera() {
  const v = ini.v.find((d) => ruta && (ruta === d.r || ruta.startsWith(d.r + '/'))); $('#bAtras').hidden = modo === 'inicio'; $('#bVer').hidden = $('#bBus').hidden = modo === 'inicio' || modo === 'papelera';
  $('#tit').textContent = modo === 'inicio' ? 'Archivos' : modo === 'papelera' ? 'Papelera' : ruta === v?.r ? v.n : ruta.split('/').pop(); $('#tit').className = modo === 'carpeta' && ruta !== v?.r ? 'crudo' : '';
  const m = $('#migas'); m.innerHTML = ''; if (modo !== 'carpeta' || !v) return; let r = v.r; const p = [[v.n, r], ...ruta.slice(v.r.length).split('/').filter(Boolean).map((n) => [n, r += '/' + n])];
  m.innerHTML = p.map(([n, x]) => `<button data-r="${esc(x)}">${esc(n)}</button>`).join('<i>/</i>'); m.scrollLeft = 1e5; $$('button', m).forEach((b) => b.onclick = () => ir(b.dataset.r));
}
function inicio() {
  modo = 'inicio'; ruta = null; sel.clear(); cerrarBus(); ini = JSON.parse(P.inicio()); cabecera(); const c = $('#lista');
  if (!P.permiso()) { c.innerHTML = '<p class="vacio">Para mostrar tus archivos, Android pide que le des a PachiArchivos el acceso a todos los archivos.<br><br>No sale nada del teléfono: la app no tiene internet.</p><div style="padding:0 8px"><button class="boton dorado" id="bP">Dar acceso</button></div>'; $('#bP').onclick = () => P.pedirPermiso(); pintarPie(); return; }
  c.innerHTML = `<div style="padding:0 8px">${ini.v.map((v) => `<button class="disco" data-r="${esc(v.r)}"><b>${esc(v.n)}</b><small>${peso(v.libre)} libres de ${peso(v.total)}</small><div class="barra"><i style="width:${(1 - v.libre / v.total) * 100}%"></i></div></button>`).join('')}<div class="atajos">${ini.c.map((x) => `<button data-r="${esc(x.r)}">${esc(x.n)}</button>`).join('')}<button id="bPap">Papelera</button></div></div>`;
  $$('[data-r]', c).forEach((b) => b.onclick = () => ir(b.dataset.r)); $('#bPap').onclick = papelera; c.scrollTop = 0; pintarPie();
}
function ir(r, quieto) { if (ruta && modo === 'carpeta') pos[ruta] = $('#lista').scrollTop; if (!quieto) { sel.clear(); cerrarBus(); } modo = 'carpeta'; ruta = r; cabecera(); espera = quieto ? $('#lista').scrollTop : pos[r] || 0; P.carpeta(r, ++q); }
const refrescar = () => modo === 'carpeta' ? (buscando() ? buscar() : ir(ruta, true)) : modo === 'papelera' ? P.papelera() : inicio();
function subir() { const v = ini.v.find((d) => ruta === d.r); if (modo === 'papelera' || v || !ruta) return inicio(); ir(ruta.slice(0, ruta.lastIndexOf('/'))); }
oyentes.carpeta = (d) => { if (d.q !== q || modo !== 'carpeta') return; L = d.i; ver = orden(L); for (const s of [...sel]) if (!L.some((x) => x.r === s)) sel.delete(s); pintarLista(espera, d.no ? 'Android no deja ver esta carpeta.' : L.length ? 'Solo hay archivos ocultos.' : undefined); };

const buscando = () => !$('#cajaBus').hidden && $('#busca').value.trim().length > 1; let tb;
function cerrarBus() { $('#cajaBus').hidden = true; $('#busca').value = ''; }
function buscar() { clearTimeout(tb); tb = setTimeout(() => { sel.clear(); if (!buscando()) return ir(ruta, true); $('#lista').innerHTML = '<p class="vacio">Buscando…</p>'; P.buscar(ruta, $('#busca').value.trim(), C.ocultos, ++q); }, 250); }
$('#busca').oninput = buscar; $('#bBus').onclick = () => { const c = $('#cajaBus'); c.hidden = !c.hidden; if (!c.hidden) $('#busca').focus(); else { cerrarBus(); ir(ruta, true); } };
oyentes.hallado = (d) => { if (d.q !== q || modo !== 'carpeta') return; L = d.i; ver = orden(L); pintarLista(d.sigue ? $('#lista').scrollTop : 0, 'No encontré nada con ese nombre.'); };

const elegidos = () => ver.filter((x) => sel.has(x.r)), J = (l) => JSON.stringify(l.map((x) => x.r));
function abrir(x) {
  const t = tipo(x); if (x.d) return ir(x.r); if (visible(x)) { const v = ver.filter(visible), i = v.indexOf(x), a = Math.max(0, i - 1500); return P.ver(x.r, J(v.slice(a, i + 1500))); }
  if (t === 'zip') return P.zip(x.r); P.abrirArchivo(x.r, false);
}
function marcar(x) { sel.has(x.r) ? sel.delete(x.r) : sel.add(x.r); const y = $('#lista').scrollTop; $$('.it').forEach((e) => { const s = sel.has(ver[+e.dataset.i].r); e.classList.toggle('si', s); }); $$('.ex').forEach((e) => { e.style.display = sel.size ? 'none' : ''; }); pintarPie(); $('#lista').scrollTop = y; }
let largo, fue = false;
$('#lista').addEventListener('pointerdown', (e) => { const f = e.target.closest('.it[data-i]'); fue = false; clearTimeout(largo); if (!f || modo !== 'carpeta') return; const x0 = e.clientX, y0 = e.clientY; largo = setTimeout(() => { fue = true; tic(); marcar(ver[+f.dataset.i]); }, 420); const m = (v) => { if (Math.hypot(v.clientX - x0, v.clientY - y0) > 10) clearTimeout(largo); }; f.onpointermove = m; });
for (const n of ['pointerup', 'pointercancel', 'scroll']) $('#lista').addEventListener(n, () => clearTimeout(largo), { passive: true });
$('#lista').addEventListener('contextmenu', (e) => e.preventDefault());
$('#lista').addEventListener('click', (e) => { if (fue) { fue = false; return; } const z = e.target.closest('[data-ex]'), f = e.target.closest('.it[data-i]'); if (modo !== 'carpeta' || !f) return; const x = ver[+f.dataset.i]; if (z) return extraer(x.r); sel.size ? marcar(x) : abrir(x); });
const extraer = (r) => P.hacer('extraer', JSON.stringify([r]), r.slice(0, r.lastIndexOf('/')));

function pintarPie() {
  const p = $('#pie'); document.body.classList.toggle('sel', sel.size > 0); $('#lista').classList.toggle('sel', sel.size > 0);
  if (sel.size) {
    const e = elegidos(), t = e.reduce((s, x) => s + (x.t || 0), 0); p.hidden = false;
    p.innerHTML = `<div class="n"><button data-o="nada">Quitar</button><span>${sel.size} ${sel.size === 1 ? 'seleccionado' : 'seleccionados'}${t ? ' · ' + peso(t) : ''}</span><button data-o="todo">Todos</button></div><div class="a"><button data-o="copiar">Copiar</button><button data-o="mover">Mover</button><button data-o="comprimir">Comprimir</button><button class="peligro" data-o="tirar">Borrar</button><button data-o="mas">Más</button></div>`;
  } else if (porta && modo === 'carpeta') { p.hidden = false; p.innerHTML = `<div class="n"><span style="padding:8px 0">${porta.t === 'copiar' ? 'Copiar' : 'Mover'} ${porta.l.length === 1 ? '<span class="crudo">«' + esc(porta.n) + '»</span>' : porta.l.length + ' elementos'} a esta carpeta</span></div><div class="a"><button data-o="cancela">Cancelar</button><button data-o="carpeta">Carpeta nueva</button><button data-o="pega">Pegar aquí</button></div>`; }
  else p.hidden = true;
}
$('#pie').onclick = async (e) => {
  const o = e.target.dataset.o, s = elegidos(); if (!o) return;
  if (o === 'nada') { sel.clear(); refr(); } if (o === 'todo') { ver.forEach((x) => sel.add(x.r)); refr(); }
  if (o === 'copiar' || o === 'mover') { porta = { t: o, l: s.map((x) => x.r), n: s[0].n }; sel.clear(); refr(); pan('Abre la carpeta de destino y toca «Pegar aquí»'); }
  if (o === 'cancela') { porta = null; pintarPie(); } if (o === 'carpeta') carpetaNueva(); if (o === 'pega') { P.hacer(porta.t, JSON.stringify(porta.l), ruta); porta = null; pintarPie(); }
  if (o === 'comprimir') { const n = await preguntar('Crear ZIP', (s.length === 1 ? s[0].n.replace(/(.)\.[^.]+$/, '$1') : ruta.split('/').pop()), 'Comprimir', { max: 120 }); if (n) { P.hacer('comprimir', J(s), ruta + '/' + n.replace(/[/\0]/g, '-').replace(/\.zip$/i, '') + '.zip'); sel.clear(); refr(); } }
  if (o === 'tirar' && await confirmar('¿Enviar a la papelera?', `${s.length === 1 ? '«' + s[0].n + '»' : s.length + ' elementos'}. Puedes restaurarlo después.`, 'Enviar', true)) { P.hacer('tirar', J(s), ''); sel.clear(); refr(); }
  if (o === 'mas') mas(s);
};
function refr() { const y = $('#lista').scrollTop; pintarLista(y); }
function mas(s) {
  const u = s.length === 1 ? s[0] : null, h = hoja(`<h2 class="crudo">${u ? esc(u.n) : s.length + ' elementos'}</h2>${s.some((x) => !x.d) ? '<button class="op" data-o="c">Compartir</button>' : ''}${u ? '<button class="op" data-o="n">Cambiar nombre</button>' : ''}${u && !u.d ? '<button class="op" data-o="a">Abrir con otra app</button>' : ''}<button class="op" data-o="d">Detalles</button><button class="op peligro" data-o="b">Borrar para siempre</button><button class="op" data-o="x" style="border:0">Cancelar</button>`);
  h.v.addEventListener('click', async (e) => {
    const o = e.target.dataset.o; if (!o) return; h.cerrar();
    if (o === 'c') P.compartir(J(s.filter((x) => !x.d))); if (o === 'a') P.abrirArchivo(u.r, true); if (o === 'd') P.detalles(J(s));
    if (o === 'n') { const n = await preguntar('Cambiar nombre', u.n, 'Guardar', { max: 200 }); if (n && n !== u.n) { const m = P.renombrar(u.r, n); if (m) pan(m); else { sel.clear(); refrescar(); } } }
    if (o === 'b' && await confirmar('¿Borrar para siempre?', `${u ? '«' + u.n + '»' : s.length + ' elementos'}. No se puede deshacer.`, 'Borrar', true)) { P.hacer('borrar', J(s), ''); sel.clear(); refr(); }
  });
}
async function carpetaNueva() { const n = await preguntar('Carpeta nueva', '', 'Crear', { max: 200 }); if (n) { const m = P.crear(ruta, n); m ? pan(m) : ir(ruta, true); } }
$('#bVer').onclick = () => {
  const O = { nombre: 'Nombre', fecha: 'Fecha', peso: 'Tamaño', tipo: 'Tipo' }, h = hoja(`<h2>Ver y ordenar</h2><div class="chips"><button class="chip" data-v="0" aria-pressed="${!C.cuad}">Lista</button><button class="chip" data-v="1" aria-pressed="${C.cuad}">Cuadrícula</button></div><span class="et">Ordenar por</span><div class="chips">${Object.entries(O).map(([k, n]) => `<button class="chip" data-k="${k}" aria-pressed="${k === C.orden}">${n}${k === C.orden ? (C.baja ? ' ↓' : ' ↑') : ''}</button>`).join('')}</div>${interruptor('vO', 'Mostrar archivos ocultos', '', C.ocultos)}<button class="boton" id="vN" style="margin-top:16px">Carpeta nueva</button>`), fin = () => { guardarC(); h.cerrar(); ver = orden(L); pintarLista(0); };
  $$('[data-v]', h.v).forEach((b) => b.onclick = () => { C.cuad = b.dataset.v === '1'; fin(); }); $$('[data-k]', h.v).forEach((b) => b.onclick = () => { const k = b.dataset.k; if (k === C.orden) C.baja = !C.baja; else { C.orden = k; C.baja = k === 'fecha' || k === 'peso'; } fin(); });
  $('#vO', h.v).onclick = () => { C.ocultos = !C.ocultos; fin(); }; $('#vN', h.v).onclick = () => { h.cerrar(); carpetaNueva(); };
};
oyentes.detalles = (l) => { const h = hoja(`<h2>Detalles</h2>${l.map(([k, v]) => `<div class="dato"><small>${esc(k)}</small><span class="crudo">${esc(v)}</span></div>`).join('')}<div class="par"><button class="boton" data-n>Cerrar</button></div>`); $('[data-n]', h.v).onclick = () => h.cerrar(); };
oyentes.zip = ({ r, i }) => { const n = r.split('/').pop(), h = hoja(`<h2 class="crudo">${esc(n)}</h2><p>${i.length >= 2000 ? 'Más de 2,000' : i.length} archivos, ${peso(i.reduce((s, x) => s + x.t, 0))} al extraer.</p><button class="boton lleno" data-e>Extraer aquí</button><div style="margin-top:12px">${i.slice(0, 300).map((x) => `<div class="dato"><span class="crudo">${esc(x.n)}</span><small>${peso(x.t)}</small></div>`).join('')}</div>`); $('[data-e]', h.v).onclick = () => { h.cerrar(); extraer(r); }; };

function papelera() { modo = 'papelera'; ruta = null; sel.clear(); cerrarBus(); cabecera(); pintarPie(); $('#lista').innerHTML = ''; P.papelera(); }
oyentes.papelera = (a) => {
  if (modo !== 'papelera') return; a.sort((x, y) => y.t - x.t); const c = $('#lista');
  c.innerHTML = a.length ? `<div style="padding:0 8px 8px"><p class="nota">Lo que borras se queda aquí hasta que vacíes la papelera, y sigue ocupando espacio: ${peso(a.reduce((s, x) => s + x.b, 0))}.</p><button class="boton peligro" id="pV">Vaciar papelera</button></div>` + a.map((x, i) => `<button class="it" data-p="${i}"><span class="mi"><svg viewBox="0 0 24 24"><path fill-rule="evenodd" d="${G[x.d ? 'dir' : 'doc']}"/></svg></span><span class="cuerpo"><b>${esc(x.de.split('/').pop())}</b><small>${peso(x.b)} · ${dia(x.t)}</small></span></button>`).join('') : '<p class="vacio">La papelera está vacía.</p>';
  const v = $('#pV'); if (v) v.onclick = async () => { if (await confirmar('¿Vaciar la papelera?', `Se borran ${a.length} elementos para siempre.`, 'Vaciar', true)) P.dePapelera('vaciar', JSON.stringify(a.map((x) => x.id))); };
  $$('[data-p]', c).forEach((b) => b.onclick = () => { const x = a[+b.dataset.p], h = hoja(`<h2 class="crudo">${esc(x.de.split('/').pop())}</h2><p>Estaba en <span class="crudo">${esc(x.de.slice(0, x.de.lastIndexOf('/')))}</span></p><button class="boton lleno" data-r>Restaurar</button><button class="boton peligro" data-b style="margin-top:10px">Borrar para siempre</button>`); $('[data-r]', h.v).onclick = () => { h.cerrar(); P.dePapelera('restaurar', JSON.stringify([x.id])); }; $('[data-b]', h.v).onclick = async () => { h.cerrar(); if (await confirmar('¿Borrar para siempre?', 'No se puede deshacer.', 'Borrar', true)) P.dePapelera('vaciar', JSON.stringify([x.id])); }; });
};
oyentes.avance = (d) => { const f = $('#faena'); f.hidden = false; $('b', f).textContent = d.t; $('small', f).textContent = d.a; $('i', f).style.width = (d.n ? d.h / d.n * 100 : 0) + '%'; };
oyentes.fin = (d) => { $('#faena').hidden = true; pan(d.m); refrescar(); };
$('#faena button').onclick = () => P.alto();
oyentes.mensaje = (m) => pan(m);
let teniaPermiso = P.permiso(); oyentes.volvi = (p) => { if (p !== teniaPermiso) { teniaPermiso = p; inicio(); } else if (p && !hojas.length && !sel.size && $('#opc').hidden) refrescar(); };
const verOpciones = () => opciones($('#opcCaja'), APP, (x) => { x.innerHTML = '<p class="nota" style="margin-top:18px">Al copiar o mover nunca se encima un archivo: si el nombre ya existe, se agrega un número. La papelera es propia de PachiArchivos; si desinstalas la app, queda en la carpeta oculta .PachiPapelera.</p>'; });
function abrirOpc(si) { $('#opc').hidden = !si; $('#principal').hidden = si; if (si) { verOpciones(); $('#opcCaja').scrollTop = 0; } }
$('#bAj').onclick = () => abrirOpc(true); $('#bVolver').onclick = () => abrirOpc(false); $('#bAtras').onclick = subir;
oyentes.estilo = () => { if (!$('#opc').hidden) verOpciones(); };
window.atras = () => { if (hojas.length) { hojas[hojas.length - 1].cerrar(); return true; } if (!$('#opc').hidden) { abrirOpc(false); return true; } if (sel.size) { sel.clear(); refr(); return true; } if (!$('#cajaBus').hidden) { cerrarBus(); ir(ruta, true); return true; } if (modo !== 'inicio') { subir(); return true; } return false; };
inicio();
