'use strict';
// Piezas comunes de las apps Pachi. Sin red ni bibliotecas externas.
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const P = window.Puente || null;
const COLORES = { hacker: '#4DF08A', 'ámbar': '#FFB238', dos: '#8FB4FF', red: '#FF7A70', candy: '#FF8AD0', gold: '#F0D04A', lime: '#C4F04A', cyan: '#52E5F0' };
const ICO = {
  ajustes: '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="3"/><circle cx="8" cy="17" r="3"/>',
  atras: '<path d="M15 5l-7 7 7 7"/>', ojo: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  ojoNo: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM4 21L20 3"/>', buscar: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>',
  mas: '<path d="M12 5v14M5 12h14"/>', puntos: '<path d="M12 5v.01M12 12v.01M12 19v.01" stroke-width="3.5"/>'
};
const ico = (n) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICO[n]}</svg>`;

let E = { estilo: 'terminal', color: 'hacker', todas: true, iconos: true };
try { E = JSON.parse(P ? P.estilo() : localStorage.estilo) || E; } catch (e) {}
function vestir() {
  const r = document.documentElement; r.dataset.estilo = E.estilo;
  if (E.estilo === 'terminal') { r.style.setProperty('--ac', COLORES[E.color]); r.style.setProperty('--ac2', E.color === 'ámbar' ? '#4DF08A' : '#FFB238'); }
  else { r.style.removeProperty('--ac'); r.style.removeProperty('--ac2'); }
}
vestir();
function cambiarEstilo(d) {
  Object.assign(E, d); vestir();
  if (P) P.ponerEstilo(JSON.stringify(E)); else localStorage.estilo = JSON.stringify(E);
}
const leer = (n) => { try { return JSON.parse(P ? P.leer(n) : localStorage['d-' + n]); } catch (e) { return null; } };
const escribir = (n, o) => { const s = JSON.stringify(o); if (P) return P.escribir(n, s); localStorage['d-' + n] = s; return true; };
const tic = () => { if (P) P.vibrar(); };

let relojPan;
function pan(texto, accion, fn) {
  $('.pan')?.remove(); clearTimeout(relojPan);
  const d = document.createElement('div'); d.className = 'pan'; d.setAttribute('role', 'status');
  d.innerHTML = `<span>${esc(texto)}</span>` + (accion ? `<button>${esc(accion)}</button>` : '');
  if (accion) $('button', d).onclick = () => { d.remove(); fn(); };
  document.body.append(d); relojPan = setTimeout(() => d.remove(), accion ? 7000 : 3500);
}
// Hojas inferiores: se apilan y el botón Atrás cierra la de arriba.
const hojas = [];
function hoja(html, alCerrar) {
  const v = document.createElement('div'); v.className = 'velo';
  v.innerHTML = `<div class="hoja" role="dialog" aria-modal="true">${html}</div>`;
  const h = { v, cerrar(r) { if (!hojas.includes(h)) return; hojas.splice(hojas.indexOf(h), 1); v.remove(); alCerrar && alCerrar(r); } };
  v.onclick = (e) => { if (e.target === v) h.cerrar(); };
  document.body.append(v); hojas.push(h); return h;
}
const confirmar = (titulo, texto, si, peligro) => new Promise((ok) => {
  const h = hoja(`<h2>${esc(titulo)}</h2><p>${esc(texto)}</p><div class="par"><button class="boton" data-n>Cancelar</button><button class="boton ${peligro ? 'peligro' : 'lleno'}" data-s>${esc(si)}</button></div>`, (r) => ok(!!r));
  $('[data-n]', h.v).onclick = () => h.cerrar(); $('[data-s]', h.v).onclick = () => h.cerrar(true);
});
const preguntar = (titulo, valor, si, o = {}) => new Promise((ok) => {
  const h = hoja(`<h2>${esc(titulo)}</h2><form><label class="et" for="pq">${esc(o.et || 'Nombre')}</label><input id="pq" class="campo" autocomplete="off" inputmode="${o.modo || 'text'}" maxlength="${o.max || 80}"><div class="par"><button type="button" class="boton" data-n>Cancelar</button><button class="boton lleno">${esc(si)}</button></div></form>`, (r) => ok(r ?? null));
  const i = $('#pq', h.v); i.value = valor ?? ''; i.focus(); i.select();
  $('[data-n]', h.v).onclick = () => h.cerrar();
  $('form', h.v).onsubmit = (e) => { e.preventDefault(); if (i.value.trim()) h.cerrar(i.value.trim()); };
});

const interruptor = (id, t, s, on) => `<button class="fila" role="switch" id="${id}" aria-checked="${!!on}"><span class="cuerpo"><b>${t}</b>${s ? `<small>${s}</small>` : ''}</span><span class="sw"></span></button>`;
const carpetaPx = () => { const f = ['#####', '#    #', '############', '#          #', '#  oooo    #', '#          #', '#  oooooo  #', '#          #', '############']; let a = '', b = ''; f.forEach((r, y) => [...r].forEach((q, x) => { const s = `M${24 + x * 5} ${31 + y * 5}h5v5h-5z`; if (q === '#') a += s; if (q === 'o') b += s; })); return `<path d="${a}" fill="var(--t1)"/><path d="${b}" fill="#FFB238"/>`; };
/** Dibuja Opciones. extra(caja) agrega lo propio de cada app antes de «Acerca de». */
function opciones(caja, app, extra) {
  const c = COLORES[E.color];
  caja.innerHTML = `<span class="et">Estilo</span><div class="estilos">
  <button data-e="terminal" aria-pressed="${E.estilo === 'terminal'}"><svg viewBox="0 0 108 108" style="--t1:${c}" aria-hidden="true"><rect width="108" height="108" rx="26" fill="#000"/>${carpetaPx()}</svg>Terminal</button>
  <button data-e="punto" aria-pressed="${E.estilo === 'punto'}"><svg viewBox="0 0 108 108" aria-hidden="true"><rect width="108" height="108" rx="30" fill="#2B59FF"/><path d="M24 36a7 7 0 0 1 7-7h15l8 9h23a7 7 0 0 1 7 7v28a7 7 0 0 1-7 7H31a7 7 0 0 1-7-7z" fill="#fff"/><circle cx="69" cy="65" r="8" fill="#FFC928"/></svg>Punto</button></div>
  ${E.estilo === 'terminal' ? `<span class="et">Color de la terminal</span><div class="colores">${Object.entries(COLORES).map(([n, v]) => `<button data-c="${n}" style="--c:${v}" aria-pressed="${n === E.color}">${n}</button>`).join('')}</div>` : ''}
  <div style="margin-top:10px">${interruptor('oTodas', 'Usarlo en todas las apps Pachi', '', E.todas)}${interruptor('oIconos', 'Cambiar también el ícono', 'Se aplica al salir de la app', E.iconos)}</div>
  <div id="oExtra"></div>
  <span class="et">Acerca de</span><p class="nota crudo">${app.nombre} ${esc(P ? P.version() : '1.0')}, de Israel G. Bistrain y Pachi. Software libre con licencia GNU GPL v3.<br>${app.privacidad}<br>Tipografías Figtree y JetBrains Mono, con licencia SIL OFL.</p>`;
  const otra = () => { const y = caja.scrollTop; opciones(caja, app, extra); caja.scrollTop = y; };
  $$('[data-e]', caja).forEach((b) => b.onclick = () => { cambiarEstilo({ estilo: b.dataset.e }); otra(); });
  $$('[data-c]', caja).forEach((b) => b.onclick = () => { cambiarEstilo({ color: b.dataset.c }); otra(); });
  $('#oTodas').onclick = () => { cambiarEstilo({ todas: !E.todas }); otra(); };
  $('#oIconos').onclick = () => { cambiarEstilo({ iconos: !E.iconos }); otra(); };
  if (extra) extra($('#oExtra'));
}
// Mensajes que llegan de la parte nativa.
const oyentes = {};
window.recibir = (t, d) => { if (t === 'estilo') { const antes = JSON.stringify(E); E = d; if (antes !== JSON.stringify(E)) { vestir(); oyentes.estilo && oyentes.estilo(); } return; } oyentes[t] && oyentes[t](d); };
