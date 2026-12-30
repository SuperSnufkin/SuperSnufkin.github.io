'use strict';
const APP = { nombre: 'PachiGalería', privacidad: 'No pide permiso de internet. El álbum con candado se cifra con AES-256 y nadie puede abrirlo sin tu contraseña o tu clave de recuperación.' };
Object.assign(ICO, { mes: '<path d="M4 6h16v14H4zM4 10.500h16M8.500 3v4M15.500 3v4"/>' });
$('#bAj').innerHTML = ico('ajustes'); $('#bMes').innerHTML = ico('mes'); $('#bVolver').innerHTML = $('#bAtras').innerHTML = ico('atras');
const DS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'], ME = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'], dos = (n) => String(n).padStart(2, '0');
const C = Object.assign({ col: 3 }, leer('vista')); const FIL = [['todo', 'Todo'], ['fotos', 'Fotos'], ['videos', 'Videos'], ['raw', 'RAW'], ['fav', 'Favoritos']];
let M = [], fav = new Set(), pest = 'fotos', fil = 'todo', album = null, ver = [], sel = new Set(), K = [], basura = null, permiso = P.permiso();
const cta = (n, u, v) => `${n.toLocaleString('en-US')} ${n === 1 ? u : v}`, dura = (ms) => { const s = Math.round(ms / 1000); return s >= 3600 ? Math.floor(s / 3600) + ':' + dos(Math.floor(s / 60) % 60) + ':' + dos(s % 60) : Math.floor(s / 60) + ':' + dos(s % 60); };
// Cada medio llega como lista: id, nombre, clase (0 foto, 1 video, 2 RAW), fecha, álbum, id de álbum, duración, tamaño, modificado
const med = (a) => ({ id: a[0], n: a[1], k: a[2], f: a[3], al: a[4], ai: a[5], d: a[6], b: a[7], m: a[8] });
function diaDe(t) { const d = new Date(t), h = new Date(), a = new Date(h.getFullYear(), h.getMonth(), h.getDate() - 1); if (d.toDateString() === h.toDateString()) return 'Hoy'; if (d.toDateString() === a.toDateString()) return 'Ayer'; const s = `${DS[d.getDay()]} ${d.getDate()} de ${ME[d.getMonth()]}${d.getFullYear() !== h.getFullYear() ? ' de ' + d.getFullYear() : ''}`; return s[0].toUpperCase() + s.slice(1); }
const cual = () => pest === 'candado' ? 'candado' : 'mini', src = (x) => pest === 'candado' ? `https://pachi.local/candado?id=${x.id}` : `https://pachi.local/mini?id=${x.id}&v=${x.m}&l=${C.col > 3 ? 220 : 320}`;
const celda = (x, i) => `<button class="f${sel.has(x.id) ? ' si' : ''}" data-i="${i}" aria-label="${x.k === 1 ? 'Video' : 'Foto'}, ${esc(x.n)}"><img loading="lazy" decoding="async" alt="" src="${src(x)}" onerror="this.style.visibility='hidden'">${x.k === 1 ? `<em>${x.d ? dura(x.d) : '▶'}</em>` : x.k === 2 ? '<em>RAW</em>' : ''}${pest !== 'candado' && fav.has(x.id) ? '<svg class="fv" viewBox="0 0 24 24"><path d="M12 20s-7.500-4.600-7.500-10.200A4.200 4.200 0 0 1 12 7.200a4.200 4.200 0 0 1 7.500 2.600C19.500 15.400 12 20 12 20z"/></svg>' : ''}<span class="ok"><svg viewBox="0 0 24 24"><path d="M4 12l6 6L20 6"/></svg></span></button>`;
let puestos = 0, ultD = ''; const ojo = new IntersectionObserver((e) => { if (e[0].isIntersecting) tanda(); }, { root: $('#lista'), rootMargin: '1200px' });
function tanda(n = 180) {
  const c = $('#rejas'), f = $('#fin'); if (!c || puestos >= ver.length) return; const t = Math.min(ver.length, puestos + n);
  while (puestos < t) { const d = diaDe(ver[puestos].f); let h = '', j = puestos; while (j < t && diaDe(ver[j].f) === d) h += celda(ver[j], j++); if (d === ultD) c.lastElementChild.insertAdjacentHTML('beforeend', h); else c.insertAdjacentHTML('beforeend', `<h2 class="dia">${d}</h2><div class="rej">${h}</div>`); ultD = d; puestos = j; }
  ojo.unobserve(f); if (puestos < ver.length) ojo.observe(f);
}
function rejas(vacio, y = 0, antes = '') { const c = $('#lista'); puestos = 0; ultD = ''; c.style.setProperty('--col', C.col); c.innerHTML = antes + (ver.length ? '<div id="rejas"></div><div id="fin" style="height:1px"></div>' : `<p class="vacio">${vacio}</p>`); tanda(); while (puestos < ver.length && c.scrollHeight < y + c.clientHeight) tanda(600); c.scrollTop = y; }

function pintar(guardar) {
  const y = guardar ? $('#lista').scrollTop : 0, L = $('#lista'), F = $('#filtros'); $$('.pest button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.t === pest)); P.secreto(pest === 'candado');
  $('#bAtras').hidden = !album && !basura; $('#bMes').hidden = pest === 'candado' || !!basura || pest === 'albumes' && !album; F.hidden = pest !== 'fotos' || !permiso; $('#tit').className = album ? 'crudo' : ''; $('#tit').textContent = basura ? 'Papelera' : album ? album.n : pest === 'albumes' ? 'Álbumes' : pest === 'candado' ? 'Candado' : 'Galería';
  if (pest === 'candado') { pintarCandado(y); return pie(); }
  if (!permiso) { L.innerHTML = '<p class="vacio">Para mostrar tus fotos y videos, PachiGalería necesita permiso para verlos.<br><br>No tiene internet: nada sale del teléfono.</p><div style="padding:0 18px"><button class="boton dorado" id="bP">Dar permiso</button></div>'; $('#bP').onclick = () => P.pedirPermiso(); return pie(); }
  if (basura) { ver = basura; rejas('La papelera está vacía.', y, '<p class="nota" style="padding:0 14px">Android borra lo que está aquí a los 30 días. Selecciona para restaurar o borrar.</p>'); return pie(); }
  if (pest === 'albumes' && !album) {
    const A = new Map(); for (const x of M) { const a = A.get(x.ai); if (a) a.c++; else A.set(x.ai, { id: x.ai, n: x.al, c: 1, x }); }
    L.innerHTML = `<div class="albs">${[...A.values()].map((a) => `<button class="alb" data-a="${a.id}"><span class="f"><img loading="lazy" alt="" src="${src(a.x)}" onerror="this.remove()"></span><b>${esc(a.n)}</b><small>${cta(a.c, 'elemento', 'elementos')}</small></button>`).join('')}</div><div style="padding:18px 14px"><button class="boton" id="bPap">Papelera</button></div>`; L.scrollTop = y;
    $$('[data-a]', L).forEach((b) => b.onclick = () => { album = A.get(b.dataset.a); sel.clear(); pintar(); }); $('#bPap').onclick = () => { basura = []; sel.clear(); pintar(); P.papelera(); }; return pie();
  }
  if (pest === 'fotos') { F.innerHTML = FIL.map(([k, n]) => `<button class="chip" data-f="${k}" aria-pressed="${k === fil}">${n}</button>`).join(''); $$('[data-f]', F).forEach((b) => b.onclick = () => { fil = b.dataset.f; sel.clear(); const x = F.scrollLeft; pintar(); F.scrollLeft = x; }); }
  ver = album ? M.filter((x) => x.ai === album.id) : fil === 'todo' ? M : M.filter((x) => fil === 'fotos' ? x.k !== 1 : fil === 'videos' ? x.k === 1 : fil === 'raw' ? x.k === 2 : fav.has(x.id));
  rejas({ todo: 'Todavía no hay fotos ni videos.', fav: 'Abre una foto y toca el corazón para guardarla aquí.', raw: 'No hay fotos RAW.' }[fil] || 'No hay nada aquí.', y, permiso === 1 && !album ? '<p class="nota" style="padding:0 14px">Solo diste permiso a algunas fotos. <button style="font-weight:700;text-decoration:underline" onclick="P.pedirPermiso()">Elegir más</button></p>' : ''); pie();
}

// ---------- candado ----------
const LOCK = () => E.estilo === 'terminal' ? '<svg viewBox="0 0 12 12" shape-rendering="crispEdges" aria-hidden="true"><path fill="var(--ac)" d="M4 1h4v1H4zM3 2h1v2H3zM8 2h1v2H8zM2 4h8v1H2zM2 5h1v5H2zM9 5h1v5H9zM2 9h8v1H2z"/><path fill="var(--ac2)" d="M5 6h2v2H5z"/></svg>' : '<svg viewBox="0 0 12 12" aria-hidden="true"><path fill="#C22A60" fill-rule="evenodd" d="M3.600 5V3.600a2.400 2.400 0 0 1 4.800 0V5H9a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM4.700 5h2.600V3.600a1.300 1.300 0 0 0-2.600 0z"/><circle cx="6" cy="8" r="1" fill="#FFC928"/></svg>';
const clave = (id, t) => `<label class="et" for="${id}">${t}</label><input class="campo" id="${id}" type="password" autocomplete="off" maxlength="128">`;
function pintarCandado(y) {
  const L = $('#lista'), S = JSON.parse(P.estadoCandado());
  if (S.abierto) { K = JSON.parse(P.listaCandado()).map((x) => ({ id: x.id, n: x.n, k: x.v ? 1 : x.raw ? 2 : 0, f: x.f, b: x.b, d: 0 })).sort((a, b) => b.f - a.f); ver = K; rejas('Está vacío. En Fotos, mantén presionada una y toca «Candado».', y, '<div class="acc"><button class="chip" id="kC">Cerrar candado</button><button class="chip" id="kO">Contraseña y respaldo</button></div>'); $('#kC').onclick = () => P.cerrarCandado(); $('#kO').onclick = opcionesCandado; return; }
  ver = [];
  if (!S.existe) {
    L.innerHTML = `<div class="cand">${LOCK()}<p>Guarda fotos y videos cifrados que solo se abren con tu contraseña.</p><form>${clave('k1', 'Contraseña nueva (6 o más caracteres)')}${clave('k2', 'Escríbela otra vez')}<button class="boton lleno">Crear candado</button></form><button class="lig" id="kR">Restaurar un respaldo</button></div>`;
    $('#kR').onclick = () => P.restaurarCandado();
    $('form', L).onsubmit = (e) => { e.preventDefault(); const a = $('#k1').value; if (a.length < 6) return pan('Usa 6 caracteres o más'); if (a !== $('#k2').value) return pan('Las contraseñas no coinciden'); $('form button', L).textContent = 'Creando…'; P.crearCandado(a); };
  } else {
    L.innerHTML = `<div class="cand">${LOCK()}<p>Tus fotos están cifradas en este teléfono.</p><form>${clave('k1', 'Contraseña')}<button class="boton lleno">Abrir</button></form><button class="lig" id="kR">Usar clave de recuperación</button></div>`;
    $('form', L).onsubmit = (e) => { e.preventDefault(); const a = $('#k1').value; if (!a) return; const s = JSON.parse(P.estadoCandado()).espera; if (s) return pan('Muchos intentos. Espera ' + (s > 9e4 ? Math.ceil(s / 6e4) + ' minutos' : Math.ceil(s / 1e3) + ' segundos')); $('form button', L).textContent = 'Abriendo…'; P.abrirCandado(a); };
    $('#kR').onclick = () => { const h = hoja(`<h2>Recuperar el candado</h2><p>Escribe la clave de 20 caracteres que guardaste y una contraseña nueva.</p><form><label class="et" for="r0">Clave de recuperación</label><input class="campo" id="r0" autocomplete="off" autocapitalize="characters" placeholder="XXXX-XXXX-XXXX-XXXX-XXXX" maxlength="40">${clave('r1', 'Contraseña nueva')}${clave('r2', 'Escríbela otra vez')}<div class="par"><button type="button" class="boton" data-n>Cancelar</button><button class="boton lleno">Recuperar</button></div></form>`); $('[data-n]', h.v).onclick = () => h.cerrar(); $('form', h.v).onsubmit = (e) => { e.preventDefault(); const a = $('#r1', h.v).value, s = JSON.parse(P.estadoCandado()).espera; if (s) return pan('Muchos intentos. Espera ' + Math.ceil(s / 1e3) + ' segundos'); if (a.length < 6) return pan('Usa 6 caracteres o más'); if (a !== $('#r2', h.v).value) return pan('Las contraseñas no coinciden'); P.recuperarCandado($('#r0', h.v).value, a); h.cerrar(); }; };
  }
}
oyentes.creado = (r) => {
  if (!r) { pintar(); return pan('No se pudo crear el candado'); } pintar();
  const h = hoja(`<h2>Guarda esta clave</h2><p>Si olvidas la contraseña, es la única forma de abrir el candado. No se vuelve a mostrar. Anótala en papel o guárdala fuera de este teléfono.</p><div class="rec">${r.slice(0, 14)}<br>${r.slice(15)}</div><button class="boton" data-c>Copiar</button>${interruptor('rS', 'Ya la guardé', '', false)}<button class="boton lleno" data-l style="margin-top:14px;opacity:.4" disabled>Continuar</button>`); h.v.onclick = null; h.fija = true;
  $('[data-c]', h.v).onclick = () => { P.copiar(r); pan('Copiada. Pégala donde la vayas a guardar.'); }; $('#rS', h.v).onclick = (e) => { const s = e.currentTarget.getAttribute('aria-checked') !== 'true'; e.currentTarget.setAttribute('aria-checked', s); const b = $('[data-l]', h.v); b.disabled = !s; b.style.opacity = s ? 1 : .4; }; $('[data-l]', h.v).onclick = () => { h.fija = false; h.cerrar(); };
};
oyentes['abierto-c'] = (si) => { if (si) return pintar(); if (pest === 'candado') { const b = $('#lista form button'); if (b) b.textContent = 'Abrir'; const k = $('#k1'); if (k) { k.value = ''; k.focus(); } } pan('No es correcta'); };
oyentes.cerrado = () => { if (pest === 'candado') { sel.clear(); while (hojas.length && !hojas[hojas.length - 1].fija) hojas[hojas.length - 1].cerrar(); pintar(); } };
oyentes.candado = () => { if (pest === 'candado') { sel.clear(); pintar(true); } };
function opcionesCandado() {
  const h = hoja(`<h2>Candado</h2><button class="op fila" data-o="c"><span class="cuerpo"><b>Cambiar contraseña</b></span></button><button class="fila" data-o="r"><span class="cuerpo"><b>Respaldar</b><small>Un archivo cifrado para guardar en otro lugar. Si desinstalas la app sin respaldo, estas fotos se pierden.</small></span></button><button class="fila" data-o="b"><span class="cuerpo"><b class="peligro">Borrar el candado y todo lo que tiene</b></span></button><button class="boton" data-o="x" style="margin-top:16px">Cerrar</button>`);
  $$('[data-o]', h.v).forEach((b) => b.onclick = async () => {
    const o = b.dataset.o; h.cerrar(); if (o === 'r') P.respaldarCandado();
    if (o === 'c') { const q = hoja(`<h2>Cambiar contraseña</h2><form>${clave('c0', 'Contraseña actual')}${clave('c1', 'Contraseña nueva')}${clave('c2', 'Escríbela otra vez')}<p class="nota">Tu clave de recuperación sigue siendo la misma.</p><div class="par"><button type="button" class="boton" data-n>Cancelar</button><button class="boton lleno">Cambiar</button></div></form>`); $('[data-n]', q.v).onclick = () => q.cerrar(); $('form', q.v).onsubmit = (e) => { e.preventDefault(); const a = $('#c1', q.v).value; if (a.length < 6) return pan('Usa 6 caracteres o más'); if (a !== $('#c2', q.v).value) return pan('Las contraseñas no coinciden'); P.cambiarClave($('#c0', q.v).value, a); q.cerrar(); }; }
    if (o === 'b' && await confirmar('¿Borrar el candado?', `Se pierden ${cta(K.length, 'elemento', 'elementos')} para siempre. Si los quieres conservar, primero sácalos.`, 'Borrar todo', true)) P.destruirCandado();
  });
}

// ---------- selección ----------
let largo, fue = false; const L = $('#lista'), ids = () => JSON.stringify([...sel]);
L.addEventListener('pointerdown', (e) => { const f = e.target.closest('.f[data-i]'); fue = false; clearTimeout(largo); if (!f) return; const x = e.clientX, y = e.clientY; largo = setTimeout(() => { fue = true; tic(); marcar(+f.dataset.i); }, 400); f.onpointermove = (v) => { if (Math.hypot(v.clientX - x, v.clientY - y) > 10) clearTimeout(largo); }; });
for (const n of ['pointerup', 'pointercancel', 'scroll']) L.addEventListener(n, () => clearTimeout(largo), { passive: true }); L.addEventListener('contextmenu', (e) => e.preventDefault());
L.addEventListener('click', (e) => { if (fue) { fue = false; return; } const f = e.target.closest('.f[data-i]'); if (!f) return; const i = +f.dataset.i; if (sel.size || basura) return marcar(i); if (pest === 'candado') return P.verCandado(ver[i].id); const a = Math.max(0, i - 1500); P.ver(ver[i].id, JSON.stringify(ver.slice(a, i + 1500).map((x) => x.id))); });
function marcar(i) { const x = ver[i].id; sel.has(x) ? sel.delete(x) : sel.add(x); const f = $(`.f[data-i="${i}"]`); if (f) f.classList.toggle('si', sel.has(x)); pie(); }
function pie() {
  const p = $('#pie'); L.classList.toggle('sel', sel.size > 0); p.hidden = !sel.size; $('.pest').hidden = sel.size > 0; if (!sel.size) return; const S = ver.filter((x) => sel.has(x.id)), b = S.reduce((s, x) => s + x.b, 0);
  p.innerHTML = `<div class="n"><button data-o="nada">Quitar</button><span>${sel.size} · ${b < 1e9 ? (b / 1e6).toFixed(1) + ' MB' : (b / 1e9).toFixed(1) + ' GB'}</span><button data-o="todo">Todos</button></div><div class="a">${basura ? '<button data-o="rest">Restaurar</button><button class="peligro" data-o="bpap">Borrar ya</button>' : pest === 'candado' ? '<button data-o="sacar">Sacar</button><button class="peligro" data-o="bcan">Borrar</button>' : `<button data-o="comp">Compartir</button><button data-o="fav">${S.every((x) => fav.has(x.id)) ? 'Quitar ♥' : 'Favorito'}</button><button data-o="cand">Candado</button><button class="peligro" data-o="borrar">Borrar</button>`}</div>`;
}
$('#pie').onclick = async (e) => {
  const o = e.target.dataset.o, n = sel.size, s = ids(), fin = () => { sel.clear(); pintar(true); }; if (!o) return;
  if (o === 'nada') fin(); if (o === 'todo') { ver.forEach((x) => sel.add(x.id)); $$('.f[data-i]').forEach((f) => f.classList.add('si')); pie(); }
  if (o === 'comp') P.compartir(s); if (o === 'fav') { const q = !ver.filter((x) => sel.has(x.id)).every((x) => fav.has(x.id)); sel.forEach((x) => q ? fav.add(x) : fav.delete(x)); P.favorito(s, q); fin(); }
  if (o === 'borrar') { P.borrar(s); sel.clear(); pie(); $$('.f.si').forEach((f) => f.classList.remove('si')); }
  if (o === 'rest' || o === 'bpap') { P.dePapelera(s, o === 'bpap'); sel.clear(); pie(); }
  if (o === 'cand') { const S = JSON.parse(P.estadoCandado()); if (!S.abierto) return pan(S.existe ? 'Primero abre el candado' : 'Primero crea tu candado', 'Ir', () => { sel.clear(); ir('candado'); }); if (await confirmar(`¿Guardar ${cta(n, 'elemento', 'elementos')} en el candado?`, 'Se cifran, se comprueba la copia y después Android te pide permiso para borrar los originales.', 'Guardar')) { P.aCandado(s); fin(); } }
  if (o === 'sacar') { P.deCandado(s); sel.clear(); pie(); } if (o === 'bcan' && await confirmar('¿Borrar para siempre?', `${cta(n, 'elemento', 'elementos')} del candado. No hay otra copia.`, 'Borrar', true)) { P.borrarCandado(s); sel.clear(); pie(); }
};
$('#bMes').onclick = () => {
  const m = new Map(); ver.forEach((x, i) => { const d = new Date(x.f), k = d.getFullYear() * 12 + d.getMonth(); if (m.has(k)) m.get(k).c++; else m.set(k, { i, c: 1, n: ME[d.getMonth()][0].toUpperCase() + ME[d.getMonth()].slice(1) + ' ' + d.getFullYear() }); });
  const h = hoja(`<h2>Ver</h2><span class="et">Fotos por fila</span><div class="chips">${[2, 3, 4, 5].map((n) => `<button class="chip" data-n="${n}" aria-pressed="${n === C.col}">${n}</button>`).join('')}</div><span class="et">Ir a</span>${[...m.values()].map((x) => `<button class="fila" style="min-height:52px" data-i="${x.i}"><span class="cuerpo"><b>${x.n}</b></span><small>${x.c.toLocaleString('en-US')}</small></button>`).join('')}`);
  $$('[data-n]', h.v).forEach((b) => b.onclick = () => { C.col = +b.dataset.n; escribir('vista', C); h.cerrar(); pintar(); }); $$('[data-i]', h.v).forEach((b) => b.onclick = () => { h.cerrar(); const i = +b.dataset.i; while (puestos <= i) tanda(1000); const f = $(`.f[data-i="${i}"]`); L.scrollTop += f.getBoundingClientRect().top - L.getBoundingClientRect().top - 44; });
};
function ir(t) { pest = t; album = null; basura = null; sel.clear(); pintar(); }
$$('.pest button').forEach((b) => b.onclick = () => ir(b.dataset.t));
$('#bAtras').onclick = () => { sel.clear(); if (basura) basura = null; else album = null; pintar(); };
oyentes.medios = (p) => { permiso = p; M = JSON.parse(P.medios()).map(med); const v = new Set(M.map((x) => x.id)); if (pest !== 'candado' && !basura) { for (const s of [...sel]) if (!v.has(s)) sel.delete(s); if (album && !M.some((x) => x.ai === album.id)) album = null; pintar(true); } };
oyentes.papelera = (a) => { if (basura) { basura = a.map(med); sel.clear(); pintar(true); } };
oyentes.favs = () => { fav = new Set(JSON.parse(P.favoritos())); if (pest !== 'candado') pintar(true); };
oyentes.sinPermiso = async () => { if (await confirmar('Falta el permiso', 'Android ya no pregunta. Actívalo en Permisos > Fotos y videos.', 'Abrir ajustes')) P.ajustesApp(); };
oyentes.avance = (d) => { const f = $('#faena'); f.hidden = false; $('b', f).textContent = d.t; $('small', f).textContent = d.a; $('i', f).style.width = (d.n ? d.h / d.n * 100 : 3) + '%'; };
oyentes.fin = (m) => { $('#faena').hidden = true; pan(m); if (pest === 'candado') pintar(true); }; oyentes.mensaje = (m) => pan(m);
const verOpciones = () => opciones($('#opcCaja'), APP, (x) => { x.innerHTML = '<p class="nota" style="margin-top:18px">Los RAW se muestran con la vista previa que guarda la cámara. Para revelarlos, abre la foto y toca «Abrir con» > PachiRAW.<br><br>El candado se cierra solo al salir de la app y no permite capturas de pantalla. Si desinstalas PachiGalería sin respaldarlo, lo que tiene se pierde.</p>'; });
function abrirOpc(si) { $('#opc').hidden = !si; $('#principal').hidden = si; if (si) { verOpciones(); $('#opcCaja').scrollTop = 0; } }
$('#bAj').onclick = () => abrirOpc(true); $('#bVolver').onclick = () => { abrirOpc(false); pintar(true); };
oyentes.estilo = () => { if (!$('#opc').hidden) verOpciones(); else if (pest === 'candado') pintar(true); };
window.atras = () => { if (hojas.length) { const h = hojas[hojas.length - 1]; if (h.fija) pan('Primero guarda tu clave'); else h.cerrar(); return true; } if (!$('#opc').hidden) { $('#bVolver').click(); return true; } if (sel.size) { sel.clear(); pintar(true); return true; } if (album || basura) { $('#bAtras').click(); return true; } if (pest !== 'fotos') { ir('fotos'); return true; } return false; };
fav = new Set(JSON.parse(P.favoritos())); pintar();
