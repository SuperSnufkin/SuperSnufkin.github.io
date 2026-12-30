'use strict';
const APP = { nombre: 'PachiNotas', privacidad: 'No pide permiso de internet: nada de lo que escribes sale del teléfono. El candado y el diario se cifran con AES-256 y nadie puede abrirlos sin tu contraseña, tu huella o tu clave de recuperación.' };
Object.assign(ICO, {
  voz: '<path d="M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0zM5.500 11a6.500 6.500 0 0 0 13 0M12 17.500V21.500"/>', img: '<path d="M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4"/><circle cx="15.500" cy="9" r="1"/>',
  url: '<path d="M10 14l4-4M9 8l2-2a4 4 0 0 1 6 6l-2 2M15 16l-2 2a4 4 0 0 1-6-6l2-2"/>', lista: '<path d="M4 6l1.500 1.500L8.500 4.500M4 13l1.500 1.500L8.500 11.500M12 6h8M12 13h8M12 19h8M5 19h2"/>',
  etq: '<path d="M4 4h8l8 8-8 8-8-8z"/><path d="M8.500 8.500v.01" stroke-width="3"/>', fijar: '<path d="M8 4h8l-1 6 3 4H6l3-4zM12 14v6"/>',
  cand: '<path d="M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3"/>', candNo: '<path d="M6 11h12v9H6zM8.500 11V7a3.500 3.500 0 0 1 6.800-1.200"/>', x: '<path d="M6 6l12 12M18 6L6 18"/>', si: '<path d="M4 12l6 6L20 6"/>'
});
const PLAY = '<svg viewBox="0 0 24 24"><path d="M7 4l13 8-13 8z"/></svg>', PAUSA = '<svg viewBox="0 0 24 24"><path d="M6 4h4v16H6zM14 4h4v16h-4z"/></svg>';
$('#bAj').innerHTML = ico('ajustes'); $('#bBus').innerHTML = ico('buscar'); $('#bVoz').innerHTML = ico('voz'); $('#bVolver').innerHTML = $('#nAtras').innerHTML = ico('atras'); $('#nFijar').innerHTML = ico('fijar'); $('#nMas').innerHTML = ico('puntos'); $('#gNo').innerHTML = ico('x');
Object.entries({ voz: 'Voz', img: 'Imagen', url: 'Enlace', lista: 'Lista', etq: 'Etiqueta' }).forEach(([k, t]) => { $(`[data-g=${k}]`).innerHTML = ico(k) + t; });
const DS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'], ME = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'], dos = (n) => String(n).padStart(2, '0');
const C = Object.assign({ letra: 'n', vel: 1 }, leer('vista')); const guardarC = () => { document.documentElement.dataset.letra = C.letra; escribir('vista', C); }; document.documentElement.dataset.letra = C.letra;
const nuevoId = () => [...crypto.getRandomValues(new Uint8Array(12))].map((b) => b.toString(16).padStart(2, '0')).join('');
const clon = (o) => JSON.parse(JSON.stringify(o)), sinAc = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''), May = (s) => s ? s[0].toUpperCase() + s.slice(1) : s;
const dia = (d = new Date()) => `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`, deDia = (s) => { const [a, m, d] = s.split('-').map(Number); return new Date(a, m - 1, d); };
const largoDia = (s) => { const d = deDia(s); return May(`${DS[d.getDay()]} ${d.getDate()} de ${ME[d.getMonth()]}${d.getFullYear() !== new Date().getFullYear() ? ' de ' + d.getFullYear() : ''}`); };
function cuando(t) { const d = new Date(t), h = new Date(), a = new Date(h.getFullYear(), h.getMonth(), h.getDate() - 1), hr = d.getHours() + ':' + dos(d.getMinutes()); return d.toDateString() === h.toDateString() ? 'Hoy ' + hr : d.toDateString() === a.toDateString() ? 'Ayer ' + hr : `${d.getDate()} ${ME[d.getMonth()].slice(0, 3)}${d.getFullYear() !== h.getFullYear() ? ' ' + d.getFullYear() : ''}`; }
const dura = (ms) => { const s = Math.round(ms / 1000); return (s >= 3600 ? Math.floor(s / 3600) + ':' + dos(Math.floor(s / 60) % 60) : Math.floor(s / 60)) + ':' + dos(s % 60); };
const cta = (n, u, v) => `${n.toLocaleString('en-US')} ${n === 1 ? u : v}`, S = () => JSON.parse(P.estadoCandado());

// Cada nota: id, t título, x texto, l lista [{h hecho, x}], a adjuntos, e etiquetas, f creada, m modificada, p fijada, d día (solo diario), b fecha en que se borró.
let N = [], K = [], pest = 'notas', etq = null, bus = '', mes = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
function cargar(c) { const r = JSON.parse(P.notas(c)); if (r.malas) pan(`${cta(r.malas, 'nota no se pudo leer', 'notas no se pudieron leer')}. No se borró nada.`); return r.l.filter((n) => { if (n.b || !vacia(Object.assign({ t: '', x: '', l: [], a: [] }, n)) || Date.now() - n.m < 864e5) return true; P.quitar(n.id, c); return false; }); }
const cual = (c) => c ? K : N, vivas = (c) => cual(c).filter((n) => !n.b), secretas = () => P.secreto(pest !== 'notas' || S().abierto);
const imgUrl = (a, c, w) => `https://pachi.local/adj?id=${a.id}&c=${c ? 1 : 0}&w=${w}`;

// ---------- lista ----------
const enlaces = (t) => [...new Set([...(t || '').matchAll(/\b(?:https?:\/\/|www\.)[^\s<>"'«»]+/gi)].map((m) => { let u = m[0].replace(/[.,;:!?…]+$/, ''); if (u.endsWith(')') && !u.includes('(')) u = u.slice(0, -1); return /^www/i.test(u) ? 'https://' + u : u; }))];
/** Lo que se puede saber de un enlace sin conectarse: el sitio y las palabras que trae la dirección. */
function deEnlace(u) {
  let x; try { x = new URL(u); } catch (e) { return { s: u, t: u }; }
  const s = x.hostname.replace(/^(www|m|mobile)\./, ''); let p = x.pathname.split('/').filter(Boolean).pop() || ''; try { p = decodeURIComponent(p); } catch (e) {}
  p = p.replace(/\.(html?|php|aspx?)$/i, '').replace(/[-_+]+/g, ' ').trim(); const w = p.split(' ').filter((z) => /[a-záéíóúñü]{3,}/i.test(z));
  const vid = /(^|\.)(youtube\.com|youtu\.be|vimeo\.com)$/.test(s) ? 'Video en ' : '';
  return { s, t: !vid && w.length > 1 ? May(p) : vid + s };
}
const titulo = (n) => n.t || (n.d ? '' : (n.x || '').trim().split('\n')[0].slice(0, 90)) || (n.l?.[0]?.x) || ((n.a || []).some((a) => a.t === 'voz') ? 'Nota de voz' : (n.a || []).some((a) => a.t === 'img') ? 'Imagen' : '') || (n.a || []).map((a) => a.n)[0] || '';
function tarjeta(n, c) {
  const t = n.d ? n.t : titulo(n), a = n.a || [], im = a.find((z) => z.t === 'img'), l = n.l || [], vo = a.filter((z) => z.t === 'voz').length, en = a.filter((z) => z.t === 'url').length + enlaces(n.x).length;
  let x = (n.x || '').trim(); if (!n.t && !n.d && x.startsWith(t)) x = x.slice(t.length).trim(); if (l.length) x += (x ? '\n' : '') + l.slice(0, 3).map((i) => (i.h ? '☑ ' : '☐ ') + i.x).join('\n');
  const d = [n.p && !n.d ? '<span class="fij">Fijada</span>' : '', n.d ? '' : `<span>${cuando(n.m)}</span>`, l.length ? `<span>${l.filter((i) => i.h).length} de ${l.length}</span>` : '', vo ? `<span>${cta(vo, 'voz', 'voces')}</span>` : '', a.filter((z) => z.t === 'img').length > 1 ? `<span>${a.filter((z) => z.t === 'img').length} fotos</span>` : '', en ? `<span>${cta(en, 'enlace', 'enlaces')}</span>` : '', ...(n.e || []).map((e) => `<i>#${esc(e)}</i>`)].join('');
  return `<button class="tar" data-id="${n.id}"><span class="c">${n.d ? `<b class="fe">${largoDia(n.d)}</b>` : ''}${t ? `<b>${esc(t)}</b>` : ''}${x ? `<p>${esc(x.slice(0, 400))}</p>` : ''}${d ? `<small>${d}</small>` : ''}</span>${im ? `<img loading="lazy" alt="" src="${imgUrl(im, c, 220)}">` : ''}</button>`;
}
const casa = (n) => { const q = sinAc(bus).split(/\s+/).filter(Boolean), t = sinAc([n.t, n.x, (n.e || []).map((e) => '#' + e).join(' '), (n.l || []).map((i) => i.x).join(' '), (n.a || []).map((a) => a.t === 'url' ? a.n + ' ' + a.u : a.n).join(' '), n.d ? largoDia(n.d) : ''].join(' ')); return q.every((w) => t.includes(w)); };
function pintar(guarda) {
  const L = $('#lista'), y = guarda ? L.scrollTop : 0, F = $('#filtros'), c = pest !== 'notas', s = S(), ab = !c || s.abierto; secretas();
  $$('.pest button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.t === pest)); $('#tit').textContent = May(pest); $('#bBus').hidden = !ab; $('#cajaBus').hidden = !ab || $('#cajaBus').dataset.on !== '1'; $('#crear').hidden = !ab; $('#bNueva').textContent = pest === 'diario' ? 'Escribir hoy' : 'Escribir nota';
  if (!ab) { F.hidden = true; return formaCandado(L); }
  let l = vivas(c).filter((n) => pest === 'diario' ? n.d : !n.d); const E = [...new Set(l.flatMap((n) => n.e || []))].sort((a, b) => a.localeCompare(b, 'es')); if (!E.includes(etq)) etq = null;
  F.hidden = pest === 'diario' || !E.length; F.innerHTML = [null, ...E].map((e) => `<button class="chip crudo" aria-pressed="${e === etq}" data-e="${esc(e || '')}">${e ? '#' + esc(e) : E1()}</button>`).join(''); $$('[data-e]', F).forEach((b) => b.onclick = () => { etq = b.dataset.e || null; const x = F.scrollLeft; pintar(); F.scrollLeft = x; });
  if (etq && pest !== 'diario') l = l.filter((n) => (n.e || []).includes(etq)); if (bus) l = l.filter(casa);
  const acc = c ? '<button class="lig" id="kC" style="margin-top:10px">Cerrar candado</button>' : ''; let h = '';
  if (pest === 'diario') {
    l.sort((a, b) => a.d < b.d ? 1 : -1);
    if (!bus) { h = calendario(l); const M = dia(mes).slice(0, 7); l = l.filter((n) => n.d.startsWith(M)); }
    h += l.map((n) => tarjeta(n, c)).join('') || `<p class="vacio" style="padding:22px 6px">${bus ? 'No hay nada con esas palabras.' : 'No hay nada escrito este mes. Toca un día o empieza con hoy.'}</p>`;
  } else {
    l.sort((a, b) => b.m - a.m); const f = l.filter((n) => n.p), o = l.filter((n) => !n.p);
    h = (f.length ? f.map((n) => tarjeta(n, c)).join('') + (o.length ? '<h2>Las demás</h2>' : '') : '') + o.map((n) => tarjeta(n, c)).join('');
    if (!h) h = `<p class="vacio">${bus ? 'No hay nada con esas palabras.' : c ? 'Aquí todavía no hay notas. Lo que escribas en esta pestaña se guarda cifrado.' : 'Todavía no hay notas.<br>También puedes compartir texto, enlaces o fotos desde otra app hacia PachiNotas.'}</p>`;
  }
  L.innerHTML = h + acc; L.scrollTop = y;
  $$('[data-id]', L).forEach((b) => b.onclick = () => abrir(cual(c).find((n) => n.id === b.dataset.id), c)); $$('img', L).forEach((i) => i.onerror = () => i.remove());
  if (c) $('#kC').onclick = () => P.cerrarCandado();
  if (pest === 'diario' && !bus) { $('#mA').onclick = () => { mes.setMonth(mes.getMonth() - 1); pintar(); }; $('#mS').onclick = () => { mes.setMonth(mes.getMonth() + 1); pintar(); }; $$('[data-d]', L).forEach((b) => b.onclick = () => abrirDia(b.dataset.d)); }
}
const E1 = () => E.estilo === 'terminal' ? 'todas' : 'Todas';
function calendario(l) {
  const hay = new Set(l.map((n) => n.d)), h = dia(), a = mes.getFullYear(), m = mes.getMonth(), n = new Date(a, m + 1, 0).getDate(), v = (new Date(a, m, 1).getDay() + 6) % 7; let s = '';
  for (let i = 1; i <= n; i++) { const d = `${a}-${dos(m + 1)}-${dos(i)}`; s += `<button data-d="${d}" class="${hay.has(d) ? 'hay' : ''}${d === h ? ' hoy' : ''}" ${d > h ? 'disabled' : ''} ${i === 1 ? `style="grid-column:${v + 1}"` : ''} aria-label="${largoDia(d)}${hay.has(d) ? ', escrito' : ''}">${i}</button>`; }
  return `<div class="mes"><button class="ico" id="mA" aria-label="Mes anterior">${ico('atras')}</button><b>${May(ME[m])} ${a}</b><button class="ico" id="mS" aria-label="Mes siguiente" style="transform:scaleX(-1)" ${dia(new Date(a, m + 1, 1)) > h ? 'disabled hidden' : ''}>${ico('atras')}</button></div><div class="cal">${['L', 'M', 'M', 'J', 'V', 'S', 'D'].map((d) => `<span>${d}</span>`).join('')}${s}</div>`;
}
const abrirDia = (d) => { const n = K.find((z) => z.d === d && !z.b); if (n) abrir(n, true); else nueva(true, { d }); };
$$('.pest button').forEach((b) => b.onclick = () => irA(b.dataset.t));
function irA(t) { if (t !== pest) { buscar(false); etq = null; } pest = t; volver = null; pintar(); if (t !== 'notas') { const s = S(); if (!s.abierto && s.huella) P.abrirConHuella(); } }
function buscar(si) { $('#cajaBus').dataset.on = si ? '1' : ''; $('#cajaBus').hidden = !si; if (!si) { bus = ''; $('#bus').value = ''; } }
$('#bBus').onclick = () => { const si = $('#cajaBus').dataset.on !== '1'; buscar(si); pintar(); if (si) $('#bus').focus(); }; $('#bus').oninput = (e) => { bus = e.target.value.trim(); pintar(); };
$('#bNueva').onclick = () => pest === 'diario' ? abrirDia(dia()) : nueva(pest === 'candado', { e: etq ? [etq] : [] });
$('#bVoz').onclick = () => { if (pest === 'diario') abrirDia(dia()); else nueva(pest === 'candado', {}, false); agregar('voz'); };

// ---------- editor ----------
let A = null, Ac = false, sucia = false, reloj = 0, volver = null;
const alto = (t) => { t.style.height = 'auto'; t.style.height = t.scrollHeight + 'px'; };
function nueva(c, o = {}, foco = true) { const h = Date.now(); abrir(Object.assign({ id: nuevoId(), t: '', x: '', l: [], a: [], e: [], f: h, m: h }, o), c); if (foco) { $('#nX').focus(); P.teclado(); } }
function abrir(n, c) {
  if (!n) return; A = Object.assign({ t: '', x: '', l: [], a: [], e: [] }, clon(n)); Ac = c; sucia = false; volver = null;
  $('#principal').hidden = $('#opc').hidden = true; $('#nota').hidden = false; pintarNota(); $('#hojaNota').scrollTop = 0;
}
function pintarNota() {
  $('#nDonde').textContent = A.d ? largoDia(A.d) : Ac ? 'Con candado' : ''; $('#nFijar').hidden = $('#nCand').hidden = !!A.d; $('#nFijar').setAttribute('aria-pressed', !!A.p); $('#nFijar').setAttribute('aria-label', A.p ? 'Dejar de fijar' : 'Fijar arriba'); $('#nCand').innerHTML = ico(Ac ? 'candNo' : 'cand'); $('#nCand').setAttribute('aria-label', Ac ? 'Sacar del candado' : 'Mover al candado');
  const t = $('#nT'), x = $('#nX'); t.value = A.t; x.value = A.x; x.placeholder = A.d ? '¿Qué quieres recordar de este día?' : 'Escribe aquí…'; alto(t); alto(x); pintarItems(); pintarAdj(); pintarEtq(); pie();
}
const pie = () => { $('#nF').textContent = `${cta((A.x.trim().match(/\S+/g) || []).length, 'palabra', 'palabras')} · Guardada ${cuando(A.m).replace(/^(Hoy|Ayer)/, (z) => z.toLowerCase())}`; };
const vacia = (n) => !n.t.trim() && !n.x.trim() && !n.a.length && !n.l.some((i) => i.x.trim());
function cambio() { sucia = true; clearTimeout(reloj); reloj = setTimeout(guardarYa, 600); }
/** Guarda la nota abierta. También la llama la parte nativa cuando la app deja de verse. */
function guardarYa() {
  clearTimeout(reloj); if (!A || !sucia) return true; if (vacia(A) && !cual(Ac).some((n) => n.id === A.id)) return true;
  A.m = Date.now(); if (!P.guardar(JSON.stringify(A), Ac)) { pan('No se pudo guardar. Revisa si queda espacio en el teléfono.'); return false; }
  sucia = false; poner(A, Ac); if (!$('#nota').hidden) pie(); return true;
}
function poner(n, c) { const l = cual(c), i = l.findIndex((z) => z.id === n.id), k = clon(n); if (i < 0) l.push(k); else l[i] = k; }
const fuera = (id, c) => { if (c) K = K.filter((n) => n.id !== id); else N = N.filter((n) => n.id !== id); };
function cerrarNota() {
  if (!A) return true; if (!$('#graba').hidden) { P.terminarGrabacion(true); return false; } if (!guardarYa()) return false; P.callar(); document.activeElement?.blur();
  if (vacia(A) && cual(Ac).some((n) => n.id === A.id)) { P.quitar(A.id, Ac); fuera(A.id, Ac); } else if (A.d) mes = new Date(deDia(A.d).getFullYear(), deDia(A.d).getMonth(), 1);
  A = null; $('#nota').hidden = true; $('#principal').hidden = false; pintar(true); return true;
}
$('#nAtras').onclick = cerrarNota;
$('#nT').oninput = (e) => { const t = e.target; if (t.value.includes('\n')) { t.value = t.value.replace(/\n+/g, ' ').trim(); $('#nX').focus(); } A.t = t.value; alto(t); cambio(); };
let relE; $('#nX').oninput = (e) => { A.x = e.target.value; alto(e.target); cambio(); clearTimeout(relE); relE = setTimeout(() => A && pintarAdj(), 900); };
$('#nX').onblur = () => A && pintarAdj();
$('#nFijar').onclick = () => { A.p = !A.p; sucia = true; $('#nFijar').setAttribute('aria-pressed', A.p); guardarYa(); pan(A.p ? 'Fijada arriba' : 'Ya no está fijada'); };
$('#nCand').onclick = () => { if (vacia(A)) return pan('Primero escribe algo'); if (!$('#graba').hidden) return pan('Primero termina la grabación'); const id = A.id, de = Ac; pedirCandado(async () => {
  if (de && !await confirmar('¿Sacar del candado?', 'La nota quedará con las demás, sin contraseña.', 'Sacar')) return;
  if (!A) abrir(cual(de).find((n) => n.id === id), de); if (!A || !guardarYa()) return; P.callar(); P.mover(id, !de); }); };
oyentes.movida = ({ id, c }) => { const n = cual(!c).find((z) => z.id === id); fuera(id, !c); if (n) poner(n, c); if (A && A.id === id) { Ac = c; pintarNota(); } pintar(true); pan(c ? 'Guardada con candado' : 'Ya está fuera del candado'); };
$('#nMas').onclick = () => {
  const h = hoja(`<button class="fila" data-o="c"><span class="cuerpo"><b>Compartir como texto</b></span></button><button class="fila" data-o="b"><span class="cuerpo"><b class="peligro">Borrar ${A.d ? 'este día' : 'nota'}</b><small>Va a la papelera durante 30 días</small></span></button><button class="boton" data-o="x" style="margin-top:16px">Cancelar</button>`);
  $$('[data-o]', h.v).forEach((b) => b.onclick = () => { h.cerrar(); if (b.dataset.o === 'c') P.compartir(A.t || (A.d ? largoDia(A.d) : ''), comoTexto(A)); if (b.dataset.o === 'b') borrar(); });
};
const comoTexto = (n) => [n.d ? largoDia(n.d) : '', n.t, n.x, (n.l || []).map((i) => (i.h ? '☑ ' : '☐ ') + i.x).join('\n'), (n.a || []).filter((a) => a.t === 'url').map((a) => (a.n ? a.n + '\n' : '') + a.u).join('\n')].filter((s) => s && s.trim()).join('\n\n');
function borrar() {
  if (!$('#graba').hidden) P.terminarGrabacion(false); $('#graba').hidden = true; const id = A.id, c = Ac; if (vacia(A)) return cerrarNota(); A.b = Date.now(); sucia = true; if (!guardarYa()) { delete A.b; return; } P.callar(); A = null; $('#nota').hidden = true; $('#principal').hidden = false; pintar(true);
  pan('En la papelera', 'Deshacer', () => { const n = cual(c).find((z) => z.id === id); if (!n) return pan('El candado está cerrado. Está en Opciones, Papelera.'); restaurar(n, c); pintar(true); });
}
function restaurar(n, c) { const o = clon(n); delete o.b; if (o.d && K.some((z) => z.d === o.d && !z.b && z.id !== o.id)) { o.t = o.t || largoDia(o.d); delete o.d; pan('Ese día ya tenía otra entrada: quedó como nota con candado'); } if (P.guardar(JSON.stringify(o), c)) poner(o, c); }

// lista con casillas
function pintarItems(foco) {
  const L = $('#nL'); L.innerHTML = A.l.map((i, k) => `<div class="it${i.h ? ' ya' : ''}"><button class="m" role="checkbox" aria-checked="${!!i.h}" aria-label="Hecho" data-m="${k}"><span>${ico('si')}</span></button><textarea rows="1" data-i="${k}" placeholder="Pendiente" aria-label="Pendiente ${k + 1}"></textarea><button class="quita" data-q="${k}" aria-label="Quitar">${ico('x')}</button></div>`).join('') + (A.l.length ? '<button class="masIt" id="masIt">+ Agregar</button>' : '');
  $$('textarea', L).forEach((t) => {
    const k = +t.dataset.i; t.value = A.l[k].x; alto(t);
    t.oninput = () => { if (t.value.includes('\n')) { const p = t.value.split('\n'); A.l[k].x = p[0]; const r = p.slice(1); while (r.length > 1 && !r[r.length - 1]) r.pop(); A.l.splice(k + 1, 0, ...r.map((x) => ({ h: false, x }))); cambio(); return pintarItems(k + r.length); } A.l[k].x = t.value; alto(t); cambio(); };
    t.onkeydown = (e) => { if (e.key === 'Backspace' && !t.value) { e.preventDefault(); A.l.splice(k, 1); cambio(); pintarItems(Math.max(0, k - 1)); } };
  });
  $$('[data-m]', L).forEach((b) => b.onclick = () => { const i = A.l[+b.dataset.m]; i.h = !i.h; tic(); cambio(); pintarItems(); }); $$('[data-q]', L).forEach((b) => b.onclick = () => { A.l.splice(+b.dataset.q, 1); cambio(); pintarItems(); });
  if ($('#masIt')) $('#masIt').onclick = () => { A.l.push({ h: false, x: '' }); pintarItems(A.l.length - 1); };
  if (foco !== undefined) { const t = $(`[data-i="${foco}"]`, L); if (t) { t.focus(); t.setSelectionRange(t.value.length, t.value.length); } }
}
// adjuntos
function pintarAdj() {
  const im = A.a.filter((a) => a.t === 'img'), vo = A.a.filter((a) => a.t === 'voz'), en = A.a.filter((a) => a.t === 'url'), ya = new Set(en.map((a) => a.u)), suel = enlaces(A.x).filter((u) => !ya.has(u)).map((u) => ({ u, n: '' }));
  $('#nA').innerHTML = (im.length ? `<div class="fots">${im.map((a) => `<div><button class="ver" data-v="${a.id}" aria-label="Ver imagen"><img alt="${esc(a.n)}" src="${imgUrl(a, Ac, 900)}"></button><button class="mq" data-x="${a.id}" aria-label="Quitar imagen">${ico('x')}</button></div>`).join('')}</div>` : '')
    + vo.map((a) => `<div class="aj" data-z="${a.id}"><button class="play" aria-label="Escuchar">${PLAY}</button><div class="cuerpo">${a.n ? `<small>${esc(a.n)}</small>` : ''}<button class="onda" aria-label="Ir a un punto">${(a.o || Array(40).fill(30)).map((v) => `<i style="height:${Math.max(8, v)}%"></i>`).join('')}</button><small>${dura(a.d)}</small></div><button class="vel" aria-label="Velocidad">${C.vel}×</button><button class="quita" data-x="${a.id}" aria-label="Quitar grabación">${ico('x')}</button></div>`).join('')
    + [...en, ...suel].map((a) => { const d = deEnlace(a.u); return `<div class="aj"><span class="sello" aria-hidden="true">${esc(d.s[0])}</span><button class="cuerpo" data-u="${esc(a.u)}"><b>${esc(a.n || d.t)}</b><small>${esc(d.s)}</small><small>${esc(a.u.replace(/^https?:\/\//, ''))}</small></button>${a.id ? `<button class="quita" data-x="${a.id}" aria-label="Quitar enlace">${ico('x')}</button>` : '<span style="width:12px"></span>'}</div>`; }).join('');
  const B = $('#nA'); $$('[data-v]', B).forEach((b) => b.onclick = () => verFoto(A.a.find((a) => a.id === b.dataset.v), Ac)); $$('[data-u]', B).forEach((b) => b.onclick = () => P.abrirEnlace(b.dataset.u));
  $$('[data-x]', B).forEach((b) => b.onclick = () => { const i = A.a.findIndex((a) => a.id === b.dataset.x), [q] = A.a.splice(i, 1), id = A.id; if (q.t === 'voz') P.callar(); cambio(); pintarAdj(); pan({ img: 'Imagen quitada', voz: 'Grabación quitada', url: 'Enlace quitado' }[q.t], 'Deshacer', () => { if (!A || A.id !== id) return; A.a.splice(i, 0, q); cambio(); pintarAdj(); }); });
  $$('[data-z]', B).forEach((d) => { const a = A.a.find((z) => z.id === d.dataset.z); $('.play', d).onclick = () => { P.tocar(a.id, Ac, -1, String(C.vel)); latir(); }; $('.onda', d).onclick = (e) => { const r = e.currentTarget.getBoundingClientRect(); P.tocar(a.id, Ac, Math.round(Math.max(0, Math.min(.99, (e.clientX - r.left) / r.width)) * a.d), String(C.vel)); latir(); }; $('.vel', d).onclick = () => { const v = [1, 1.5, 2, .75]; C.vel = v[(v.indexOf(C.vel) + 1) % 4]; guardarC(); P.velocidad(String(C.vel)); $$('.vel', B).forEach((x) => x.textContent = C.vel + '×'); }; });
}
oyentes.adjuntos = ({ nota, c, a }) => {
  if (A && A.id === nota) { A.a.push(...a); sucia = true; guardarYa(); pintarAdj(); $('#nA').lastElementChild?.scrollIntoView({ block: 'nearest' }); return; }
  const n = cual(c).find((z) => z.id === nota) || (c && !S().abierto ? null : { id: nota, t: '', x: '', l: [], a: [], e: [], f: Date.now() }); if (!n) return; const o = clon(n); o.a = (o.a || []).concat(a); o.m = Date.now(); if (P.guardar(JSON.stringify(o), c)) { poner(o, c); pintar(true); }
};
let foto = null;
function verFoto(a, c) {
  foto = document.createElement('div'); foto.id = 'visor'; foto.innerHTML = `<div class="z"><img alt="${esc(a.n)}" src="${imgUrl(a, c, 2400)}"></div><div class="b"><button class="boton" data-k>Guardar copia</button><button class="boton" data-c>Cerrar</button></div>`; document.body.append(foto);
  const z = $('.z', foto); let ult = 0; z.onclick = (e) => { const t = Date.now(); if (t - ult < 350) { const r = z.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, g = z.classList.toggle('g'); if (g) { z.scrollLeft = (z.scrollWidth - r.width) * x; z.scrollTop = (z.scrollHeight - r.height) * (e.clientY - r.top) / r.height; } ult = 0; } else ult = t; };
  $('[data-c]', foto).onclick = cerrarFoto; $('[data-k]', foto).onclick = () => P.guardarCopia(a.id, c, a.n || 'imagen.jpg', a.m || 'image/*');
}
const cerrarFoto = () => { foto?.remove(); foto = null; };
function agregar(q) {
  if (q === 'voz') { if (!$('#graba').hidden) return; document.activeElement?.blur(); sucia = true; asegurar(); P.grabar(A.id, Ac); }
  if (q === 'img') { sucia = true; asegurar(); P.elegirImagen(A.id, Ac); }
  if (q === 'lista') { A.l.push({ h: false, x: '' }); pintarItems(A.l.length - 1); }
  if (q === 'url') {
    const h = hoja(`<h2>Agregar enlace</h2><form><label class="et" for="eu">Dirección</label><input class="campo" id="eu" inputmode="url" autocapitalize="off" autocomplete="off" placeholder="https://" maxlength="2000"><label class="et" for="en">Título (opcional)</label><input class="campo" id="en" autocomplete="off" maxlength="200"><div class="par"><button type="button" class="boton" data-n>Cancelar</button><button class="boton lleno">Agregar</button></div></form>`);
    $('#eu').focus(); $('[data-n]', h.v).onclick = () => h.cerrar(); $('form', h.v).onsubmit = (e) => { e.preventDefault(); let u = $('#eu', h.v).value.trim(); if (!/^https?:\/\//i.test(u)) u = 'https://' + u; try { if (!new URL(u).hostname.includes('.') || /\s/.test(u)) throw 0; } catch (x) { return pan('Revisa la dirección'); } A.a.push({ id: nuevoId(), t: 'url', u, n: $('#en', h.v).value.trim() }); h.cerrar(); cambio(); pintarAdj(); };
  }
  if (q === 'etq') elegirEtq();
}
// Antes de salir a grabar o a elegir una foto, la nota ya debe existir en el teléfono.
const asegurar = () => { if (!cual(Ac).some((n) => n.id === A.id)) { A.m = Date.now(); if (P.guardar(JSON.stringify(A), Ac)) poner(A, Ac); } else guardarYa(); };
$$('[data-g]').forEach((b) => b.onclick = () => agregar(b.dataset.g));
// etiquetas
function pintarEtq() { $('#nE').innerHTML = A.e.map((e) => `<button class="chip">#${esc(e)}</button>`).join(''); $$('button', $('#nE')).forEach((b) => b.onclick = elegirEtq); }
function elegirEtq() {
  const T = [...new Set([...vivas(Ac).flatMap((n) => n.e || []), ...A.e])].sort((a, b) => a.localeCompare(b, 'es'));
  const h = hoja(`<h2>Etiquetas</h2><div class="chips" id="eC"></div><form><label class="et" for="eN">Nueva etiqueta</label><input class="campo" id="eN" autocomplete="off" maxlength="30" placeholder="trabajo, ideas, recetas"><button class="boton lleno" style="margin-top:16px">Listo</button></form>`, () => { pintarEtq(); });
  const pc = () => { $('#eC').innerHTML = T.map((e, i) => `<button class="chip crudo" data-k="${i}" aria-pressed="${A.e.includes(e)}">#${esc(e)}</button>`).join(''); $$('[data-k]', h.v).forEach((b) => b.onclick = () => { const e = T[+b.dataset.k]; A.e = A.e.includes(e) ? A.e.filter((x) => x !== e) : [...A.e, e]; cambio(); pc(); }); }; pc();
  $('form', h.v).onsubmit = (e) => { e.preventDefault(); for (const s of $('#eN').value.split(',')) { const v = s.replace(/#/g, '').trim(); if (!v) continue; const y = T.find((t) => sinAc(t) === sinAc(v)) || v; if (!A.e.includes(y)) A.e.push(y); } cambio(); h.cerrar(); };
}
// voz: mientras algo suena o se graba se pregunta el estado varias veces por segundo
let late = 0; const niv = [];
function latir() {
  clearTimeout(late); const s = JSON.parse(P.estadoVoz());
  if (s.g) { $('#gT').textContent = dura(s.ms); niv.push(Math.sqrt(Math.min(1, s.nivel / 20000))); const k = $('#gO'), x = k.getContext('2d'); x.clearRect(0, 0, 300, 60); x.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--ac2'); if (E.estilo === 'punto') x.fillStyle = '#0E7490'; niv.slice(-43).forEach((v, i) => { const h = Math.max(4, v * 56); x.fillRect(i * 7, 30 - h / 2, 4, h); }); }
  $$('#nA [data-z]').forEach((d) => { const mio = s.id === d.dataset.z, a = A && A.a.find((z) => z.id === d.dataset.z); if (!a) return; const b = $('.play', d), q = mio && s.suena ? 'p' : 'r'; if (b.dataset.q !== q) { b.dataset.q = q; b.innerHTML = q === 'p' ? PAUSA : PLAY; b.setAttribute('aria-label', q === 'p' ? 'Pausar' : 'Escuchar'); } const f = mio ? s.pos / a.d : 0; $$('.onda i', d).forEach((i, k) => i.classList.toggle('y', mio && k / 40 < f)); $('.cuerpo>small:last-child', d).textContent = mio ? dura(s.pos) + ' de ' + dura(a.d) : dura(a.d); });
  if (s.g || s.suena) late = setTimeout(latir, 120);
}
oyentes.grabando = (si) => { $('#graba').hidden = !si; if (si) { niv.length = 0; latir(); } else if (A && vacia(A)) $('#nX').focus(); };
$('#gSi').onclick = () => P.terminarGrabacion(true); $('#gNo').onclick = async () => { if (JSON.parse(P.estadoVoz()).ms < 5000 || await confirmar('¿Descartar la grabación?', 'No se podrá recuperar.', 'Descartar', true)) P.terminarGrabacion(false); };
oyentes.sinMicro = (nunca) => { if (nunca) pan('Falta permiso para usar el micrófono', 'Dar permiso', () => P.ajustesApp()); else pan('Sin permiso de micrófono no se puede grabar'); };

// ---------- candado ----------
const LOCK = () => E.estilo === 'terminal' ? '<svg viewBox="0 0 12 12" shape-rendering="crispEdges" aria-hidden="true"><path fill="var(--ac)" d="M4 1h4v1H4zM3 2h1v2H3zM8 2h1v2H8zM2 4h8v1H2zM2 5h1v5H2zM9 5h1v5H9zM2 9h8v1H2z"/><path fill="var(--ac2)" d="M5 6h2v2H5z"/></svg>' : '<svg viewBox="0 0 12 12" aria-hidden="true"><path fill="#0E7490" fill-rule="evenodd" d="M3.600 5V3.600a2.400 2.400 0 0 1 4.800 0V5H9a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM4.700 5h2.600V3.600a1.300 1.300 0 0 0-2.600 0z"/><circle cx="6" cy="8" r="1" fill="#FFC928"/></svg>';
const clave = (id, t) => `<label class="et" for="${id}">${t}</label><input class="campo" id="${id}" type="password" autocomplete="off" maxlength="128">`;
const espera = () => { const s = S().espera; if (s) pan('Muchos intentos. Espera ' + (s > 9e4 ? Math.ceil(s / 6e4) + ' minutos' : Math.ceil(s / 1e3) + ' segundos')); return s; };
const igual = (a, b) => a.length < 6 ? pan('Usa 6 caracteres o más') : a !== b ? pan('Las contraseñas no coinciden') : true;
let tras = null, hojaC = null;
/** Sigue de inmediato si el candado está abierto; si no, primero pide la contraseña. */
function pedirCandado(luego) { if (S().abierto) return luego(); tras = luego; P.secreto(true); hojaC = hoja('<div></div>', (r) => { hojaC = null; if (!r) { tras = null; secretas(); } }); const s = S(); formaCandado($('.hoja > div', hojaC.v)); if (s.huella) P.abrirConHuella(); }
function formaCandado(L) {
  const s = S(), q = (x) => $(x, L);
  if (!s.existe) {
    L.innerHTML = `<div class="cand">${LOCK()}<p>Una sola contraseña protege las notas con candado y tu diario. Todo se guarda cifrado.</p><form>${clave('k1', 'Contraseña nueva (6 o más caracteres)')}${clave('k2', 'Escríbela otra vez')}<button class="boton lleno">Crear contraseña</button></form></div>`;
    q('form').onsubmit = (e) => { e.preventDefault(); const a = q('#k1').value; if (!igual(a, q('#k2').value)) return; q('form button').textContent = 'Creando…'; P.crearCandado(a); }; return;
  }
  L.innerHTML = `<div class="cand">${LOCK()}<p>${pest === 'diario' && L.id === 'lista' ? 'Tu diario está cifrado en este teléfono.' : 'Tus notas con candado están cifradas en este teléfono.'}</p><form>${clave('k1', 'Contraseña')}<button class="boton lleno">Abrir</button></form>${s.huella ? '<button class="boton" id="kH">Usar mi huella</button>' : ''}<button class="lig" id="kR">Olvidé mi contraseña</button></div>`;
  q('form').onsubmit = (e) => { e.preventDefault(); const a = q('#k1').value; if (!a || espera()) return; q('form button').textContent = 'Abriendo…'; P.abrirCandado(a); };
  if (s.huella) q('#kH').onclick = () => P.abrirConHuella();
  q('#kR').onclick = () => { const h = hoja(`<h2>Recuperar el candado</h2><p>Escribe la clave de 20 caracteres que guardaste y una contraseña nueva.</p><form><label class="et" for="r0">Clave de recuperación</label><input class="campo" id="r0" autocomplete="off" autocapitalize="characters" placeholder="XXXX-XXXX-XXXX-XXXX-XXXX" maxlength="40">${clave('r1', 'Contraseña nueva')}${clave('r2', 'Escríbela otra vez')}<div class="par"><button type="button" class="boton" data-n>Cancelar</button><button class="boton lleno">Recuperar</button></div></form>`); $('[data-n]', h.v).onclick = () => h.cerrar(); $('form', h.v).onsubmit = (e) => { e.preventDefault(); const a = $('#r1', h.v).value; if (espera() || !igual(a, $('#r2', h.v).value)) return; P.recuperarCandado($('#r0', h.v).value, a); h.cerrar(); }; };
}
function abierto() {
  K = cargar(true); const t = tras; tras = null; if (hojaC) hojaC.cerrar(true); if (!$('#principal').hidden) pintar(); else secretas();
  if (t) return t(); if (volver && !A) { const n = K.find((z) => z.id === volver && !z.b); volver = null; if (n) abrir(n, true); } if (!$('#opc').hidden) verOpciones();
}
oyentes.candado = (si) => { if (si) return abierto(); $$('.cand form button').forEach((b) => b.textContent = 'Abrir'); const k = $$('.cand #k1').pop(); if (k) { k.value = ''; k.focus(); } if (!espera()) pan('No es correcta'); };
oyentes.sinHuella = () => {};
oyentes.creado = (r) => {
  if (!r) { pintar(); return pan('No se pudo crear el candado'); } const t = tras; tras = null; abierto();
  const h = hoja(`<h2>Guarda esta clave</h2><p>Si olvidas la contraseña, es la única forma de abrir el candado y el diario. No se vuelve a mostrar. Anótala en papel o guárdala fuera de este teléfono.</p><div class="rec">${r.slice(0, 14)}<br>${r.slice(15)}</div><button class="boton" data-c>Copiar</button>${interruptor('rS', 'Ya la guardé', '', false)}<button class="boton lleno" data-l style="margin-top:14px;opacity:.4" disabled>Continuar</button>`, () => { if (t && S().abierto) t(); }); h.v.onclick = null; h.fija = true;
  $('[data-c]', h.v).onclick = () => { P.copiar(r); pan('Copiada. Pégala donde la vayas a guardar.'); }; $('#rS', h.v).onclick = (e) => { const s = e.currentTarget.getAttribute('aria-checked') !== 'true'; e.currentTarget.setAttribute('aria-checked', s); const b = $('[data-l]', h.v); b.disabled = !s; b.style.opacity = s ? 1 : .4; }; $('[data-l]', h.v).onclick = () => { h.fija = false; h.cerrar(); };
};
oyentes.cerrado = () => {
  K = []; if (A && Ac) { volver = A.id; A = null; sucia = false; clearTimeout(reloj); $('#nT').value = $('#nX').value = ''; $('#nL').innerHTML = $('#nA').innerHTML = $('#nE').innerHTML = ''; $('#graba').hidden = true; $('#nota').hidden = true; $('#principal').hidden = false; if (pest === 'notas') pest = 'candado'; }
  if (pest !== 'notas') { cerrarFoto(); buscar(false); $('#lista').innerHTML = ''; $('.pan')?.remove(); } while (hojas.length && !hojas[hojas.length - 1].fija) hojas[hojas.length - 1].cerrar(); if (!$('#opc').hidden) verOpciones(); if (!$('#principal').hidden) pintar();
};
oyentes.cambio = () => { N = cargar(false); if (S().abierto) K = cargar(true); if (!$('#principal').hidden) pintar(); };
oyentes.mensaje = (t) => pan(t);

// ---------- opciones ----------
const APPO = (c) => {
  const s = S(), r = P.recordatorio(), nb = [...N, ...K].filter((n) => n.b).length;
  c.innerHTML = `<span class="et">Tamaño de letra al escribir</span><div class="chips">${[['c', 'Chica'], ['n', 'Normal'], ['g', 'Grande']].map(([k, t]) => `<button class="chip" data-l="${k}" aria-pressed="${C.letra === k}">${t}</button>`).join('')}</div>
  <span class="et">Diario</span>${interruptor('oRec', 'Recordarme escribir', r ? 'Cada día, si todavía no has escrito' : '', !!r)}${r ? `<label class="fila" for="oHora"><span class="cuerpo"><b>Hora del aviso</b></span><input class="campo" id="oHora" type="time" value="${r}" style="width:auto"></label>` : ''}
  <span class="et">Candado y diario</span>${s.existe ? (s.hay ? interruptor('oHue', 'Abrir con huella', 'La contraseña siempre funciona', s.huella) : '') + '<button class="fila" id="oCla"><span class="cuerpo"><b>Cambiar contraseña</b></span></button><button class="fila" id="oDes"><span class="cuerpo"><b class="peligro">Borrar el candado y el diario</b></span></button>' : '<p class="nota">Crea tu contraseña en la pestaña Candado o Diario.</p>'}
  <span class="et">Guardar y recuperar</span><button class="fila" id="oPap"><span class="cuerpo"><b>Papelera</b><small>${nb ? cta(nb, 'nota', 'notas') : 'Vacía'}${s.existe && !s.abierto ? '. Lo que tiene candado se ve al abrirlo' : ''}</small></span></button><button class="fila" id="oRes"><span class="cuerpo"><b>Hacer un respaldo</b><small>Un ZIP con todo. El candado y el diario van cifrados; las demás notas se pueden leer. Si desinstalas la app sin respaldo, todo se pierde.</small></span></button><button class="fila" id="oRst"><span class="cuerpo"><b>Restaurar un respaldo</b><small>Agrega lo que falte, sin reemplazar lo que ya tienes</small></span></button>
  <span class="et">Acceso rápido</span><button class="fila" id="oWid"><span class="cuerpo"><b>Agregar el widget</b><small>Nota, voz o lista desde la pantalla de inicio</small></span></button>`;
  const y = () => { const z = $('#opcCaja').scrollTop; APPO(c); $('#opcCaja').scrollTop = z; }, on = (i, f) => { const b = $('#' + i, c); if (b) b.onclick = f; };
  $$('[data-l]', c).forEach((b) => b.onclick = () => { C.letra = b.dataset.l; guardarC(); y(); }); on('oRec', () => { P.ponerRecordatorio(r ? '' : '21:00'); setTimeout(y, 60); }); if (r) $('#oHora').onchange = (e) => { if (e.target.value) P.ponerRecordatorio(e.target.value); };
  on('oHue', () => { if (s.huella) P.ponerHuella(false); else pedirCandado(() => P.ponerHuella(true)); }); on('oPap', papelera); on('oRes', () => P.respaldar(`PachiNotas-${dia()}.zip`)); on('oRst', () => P.restaurar()); on('oWid', () => P.agregarWidget());
  on('oCla', () => { const q = hoja(`<h2>Cambiar contraseña</h2><form>${clave('c0', 'Contraseña actual')}${clave('c1', 'Contraseña nueva')}${clave('c2', 'Escríbela otra vez')}<p class="nota">Tu clave de recuperación sigue siendo la misma.</p><div class="par"><button type="button" class="boton" data-n>Cancelar</button><button class="boton lleno">Cambiar</button></div></form>`); $('[data-n]', q.v).onclick = () => q.cerrar(); $('form', q.v).onsubmit = (e) => { e.preventDefault(); const a = $('#c1', q.v).value; if (espera() || !igual(a, $('#c2', q.v).value)) return; P.cambiarClave($('#c0', q.v).value, a); q.cerrar(); }; });
  on('oDes', () => pedirCandado(async () => { if (await confirmar('¿Borrar el candado y el diario?', `Se pierden ${cta(K.length, 'nota', 'notas')} para siempre, con sus fotos y grabaciones.`, 'Borrar todo', true)) P.destruirCandado(); }));
};
oyentes.huella = (m) => { if (m) pan(m); if (!$('#opc').hidden) APPO($('#oExtra')); }; oyentes.sinAvisos = () => { pan('Sin permiso para avisos no se puede recordar', 'Dar permiso', () => P.ajustesApp()); if (!$('#opc').hidden) APPO($('#oExtra')); };
let enPapelera = false;
function verOpciones() { enPapelera = false; $('#opcT').textContent = 'Opciones'; $('#principal').hidden = true; $('#opc').hidden = false; opciones($('#opcCaja'), APP, APPO); }
function papelera() {
  enPapelera = true; $('#opcT').textContent = 'Papelera'; const l = [...N.map((n) => [n, false]), ...K.map((n) => [n, true])].filter(([n]) => n.b).sort((a, b) => b[0].b - a[0].b), c = $('#opcCaja'); c.scrollTop = 0;
  c.innerHTML = l.length ? `<p class="nota">Se borran solas a los 30 días.</p>${l.map(([n, k], i) => `<button class="fila" data-i="${i}"><span class="cuerpo crudo"><b>${esc((n.d ? largoDia(n.d) + '. ' : '') + titulo(n))}</b><small>${k ? 'Con candado · ' : ''}Borrada ${cuando(n.b).toLowerCase()}</small></span></button>`).join('')}<button class="boton peligro" id="pV" style="margin-top:20px">Vaciar papelera</button>` : '<p class="vacio">La papelera está vacía.</p>';
  const quitar = (n, k) => { if (P.quitar(n.id, k)) fuera(n.id, k); };
  $$('[data-i]', c).forEach((b) => b.onclick = () => { const [n, k] = l[+b.dataset.i], h = hoja(`<h2 class="crudo">${esc(titulo(n) || (n.d ? largoDia(n.d) : 'Nota'))}</h2><p class="crudo">${esc((n.x || '').slice(0, 300))}</p><button class="boton lleno" data-r>Restaurar</button><button class="boton peligro" data-b style="margin-top:10px">Borrar para siempre</button>`); $('[data-r]', h.v).onclick = () => { h.cerrar(); restaurar(n, k); papelera(); }; $('[data-b]', h.v).onclick = () => { h.cerrar(); quitar(n, k); papelera(); }; });
  if (l.length) $('#pV').onclick = async () => { if (await confirmar('¿Vaciar la papelera?', `Se ${l.length === 1 ? 'borra 1 nota' : 'borran ' + l.length + ' notas'} para siempre.`, 'Vaciar', true)) { l.forEach(([n, k]) => quitar(n, k)); papelera(); } };
}
$('#bAj').onclick = verOpciones; $('#bVolver').onclick = () => { if (enPapelera) return verOpciones(); $('#opc').hidden = true; $('#principal').hidden = false; pintar(); };
oyentes.estilo = () => { if (!$('#opc').hidden && !enPapelera) verOpciones(); else if (!$('#principal').hidden && !document.activeElement?.matches('input')) pintar(true); };

// ---------- lo que piden el widget, otras apps y el botón Atrás ----------
oyentes.pedido = () => {
  const s = P.pedido(); if (!s) return; const o = JSON.parse(s); if (A && !cerrarNota()) return pan('Primero termina la grabación'); while (hojas.length && !hojas[hojas.length - 1].fija) hojas[hojas.length - 1].cerrar(); if (hojas.length) return; $('#opc').hidden = true; $('#principal').hidden = false; buscar(false); etq = null;
  if (o.q === 'diario') { pest = 'diario'; pintar(); pedirCandado(() => { pest = 'diario'; abrirDia(dia()); }); return; } pest = 'notas'; pintar();
  if (o.q === 'compartido') { const u = enlaces(o.x), solo = u.length === 1, x = solo ? o.x.replace(/\b(?:https?:\/\/|www\.)[^\s<>"'«»]+/i, '').trim() : o.x, a = solo ? [{ id: nuevoId(), t: 'url', u: u[0], n: o.t || x.split('\n')[0].slice(0, 200) }] : [], v = { t: solo ? '' : o.t, x: solo && (x === a[0].n) ? '' : x, a: a.concat(o.a || []) }; if (!v.t && !v.x && !v.a.length) return; nueva(false, v, false); sucia = true; guardarYa(); return pan('Guardada en tus notas'); }
  nueva(false, {}, o.q === 'nota'); if (o.q === 'voz') agregar('voz'); if (o.q === 'lista') { agregar('lista'); P.teclado(); }
};
window.atras = () => {
  if (foto) { cerrarFoto(); return true; } if (hojas.length) { const h = hojas[hojas.length - 1]; if (!h.fija) h.cerrar(); return true; } if (A) { cerrarNota(); return true; } if (!$('#opc').hidden) { $('#bVolver').onclick(); return true; }
  if ($('#cajaBus').dataset.on === '1') { buscar(false); pintar(); return true; } if (etq) { etq = null; pintar(); return true; } if (pest !== 'notas') { irA('notas'); return true; } return false;
};
N = cargar(false); if (S().abierto) K = cargar(true); pintar(); oyentes.pedido();
