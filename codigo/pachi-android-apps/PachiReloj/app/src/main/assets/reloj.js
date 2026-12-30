'use strict';
const APP = { nombre: 'PachiReloj', privacidad: 'No pide permiso de internet. Tus alarmas, recordatorios y canciones se quedan en el teléfono.' };
const SON = { campanas: 'Campanas', amanecer: 'Amanecer', terminal: 'Terminal' }, DIAS = ['L', 'M', 'X', 'J', 'V', 'S', 'D'], DN = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'], DC = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom'];
const MES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const REP = { no: 'No se repite', dia: 'Cada día', semana: 'Cada semana', mes: 'Cada mes', anio: 'Cada año' }, dos = (n) => String(n).padStart(2, '0');
$('#bAj').innerHTML = ico('ajustes'); $('#bVolver').innerHTML = ico('atras');
let D = { alarmas: [], avisos: [], faltan: {} }, pest = (leer('vista') || {}).t || 'alarmas', K = Object.assign({ ini: 0, ac: 0, v: [] }, leer('crono')), alMusica = null;
try { D = JSON.parse(P.datos()); } catch (e) {}
let tmp = Object.assign({ h: 0, m: 5, s: 0, son: 'campanas', sonN: '' }, leer('timer'));
const fh = (h, m) => D.f12 ? `${h % 12 || 12}:${dos(m)}` : `${h}:${dos(m)}`, ap = (h) => D.f12 ? (h < 12 ? ' a. m.' : ' p. m.') : '';
const hm = (t) => { const d = new Date(t); return fh(d.getHours(), d.getMinutes()) + ap(d.getHours()); };
const dsem = (d) => (d.getDay() + 6) % 7;
function cuando(t) { const d = new Date(t), h = new Date(), n = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(h.getFullYear(), h.getMonth(), h.getDate())) / 864e5); return (n === 0 ? 'hoy' : n === 1 ? 'mañana' : n === -1 ? 'ayer' : n > 1 && n < 7 ? 'el ' + DN[dsem(d)] : `el ${d.getDate()} de ${MES[d.getMonth()]}${d.getFullYear() !== h.getFullYear() ? ' de ' + d.getFullYear() : ''}`) + ', ' + hm(t); }
function falta(ms) { const m = Math.max(1, Math.round(ms / 6e4)), d = Math.floor(m / 1440), h = Math.floor(m / 60) % 24, q = m % 60, x = []; if (d) x.push(d + (d === 1 ? ' día' : ' días')); if (h) x.push(h + ' h'); if (q && !d) x.push(q + ' min'); return x.join(' y '); }
const repite = (n) => n === 0 ? 'Una vez' : n === 127 ? 'Todos los días' : n === 31 ? 'Lunes a viernes' : n === 96 ? 'Fin de semana' : DC.filter((_, i) => n >> i & 1).join(', ');
const nombreSon = (o) => o.son && o.son.startsWith('m:') ? o.sonN || 'Tu canción' : SON[o.son] || 'Campanas';
const crudoSon = (o) => `<span class="${o.son && o.son.startsWith('m:') ? 'crudo' : ''}">${esc(nombreSon(o))}</span>`;
function prox(h, m, n) { const a = new Date(); for (let i = 0; i < 8; i++) { const d = new Date(a.getFullYear(), a.getMonth(), a.getDate() + i, h, m); if (n && !(n >> dsem(d) & 1)) continue; if (d > a) return +d; } }

// Dígitos de pixel del estilo Terminal
const PX = { 0: '####|#  #|#  #|#  #|#  #|#  #|####', 1: ' #|##| #| #| #| #|###', 2: '####|   #|   #|####|#|#|####', 3: '####|   #|   #| ###|   #|   #|####', 4: '#  #|#  #|#  #|####|   #|   #|   #', 5: '####|#|#|####|   #|   #|####', 6: '####|#|#|####|#  #|#  #|####', 7: '####|   #|   #|  #|  #| #| #', 8: '####|#  #|#  #|####|#  #|#  #|####', 9: '####|#  #|#  #|####|   #|   #|####', ':': '||#||#||' };
function pixeles(s) { let x = 0, d = ''; for (const c of s) { const f = PX[c].split('|'), w = Math.max(...f.map((r) => r.length)); f.forEach((r, y) => [...r].forEach((q, i) => { if (q === '#') d += `M${x + i} ${y}h1.02v1.02h-1.02z`; })); x += w + 1; } return `<svg viewBox="0 0 ${x - 1} 7" role="img" aria-label="${s}"><path d="${d}"/></svg>`; }

let ultimaHora = '';
function cara(forzar) {
  const c = $('#cara'); if (!c) return; const d = new Date(), h = fh(d.getHours(), d.getMinutes()), k = h + E.estilo; if (!forzar && k === ultimaHora) return; ultimaHora = k;
  const p = D.alarmas.map((a) => a.prox).filter((t) => t > Date.now()).sort((a, b) => a - b)[0];
  c.innerHTML = (E.estilo === 'terminal' ? pixeles(h) : `<strong>${h}</strong>`) + `<p>${D.f12 ? ap(d.getHours()).trim() + ' · ' : ''}${DN[dsem(d)].replace(/^./, (x) => x.toUpperCase())} ${d.getDate()} de ${MES[d.getMonth()]}<br>${p ? 'Suena en ' + falta(p - Date.now()) : 'Sin alarmas activas'}</p>`;
}
function pintar() {
  $$('.pest button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.t === pest)); const c = $('#hojaA'), y = c.scrollTop; ultimaHora = '';
  if (pest === 'alarmas') {
    const F = D.faltan || {}, L = [...D.alarmas].sort((a, b) => a.h * 60 + a.m - b.h * 60 - b.m);
    const q = L.length && (F.avisos ? ['Las notificaciones están apagadas y la alarma no puede mostrarse.', 'avisos'] : F.pantalla ? ['Falta permitir que la alarma encienda la pantalla.', 'pantalla'] : null);
    c.innerHTML = `${q ? `<div class="aviso-p">${q[0]} <button data-p="${q[1]}">Activar</button></div>` : ''}<div class="cara" id="cara"></div>
    ${L.map((a) => `<div class="al${a.on || a.prox ? '' : ' no'}"><button class="fila" data-a="${a.id}"><span class="cuerpo"><span class="h">${fh(a.h, a.m)}<small style="font-size:16px;letter-spacing:0">${ap(a.h)}</small></span><small>${a.sz && a.prox ? 'Pospuesta: suena ' + hm(a.prox) : (a.nombre ? `<span class="crudo">${esc(a.nombre)}</span> · ` : '') + repite(a.dias) + ' · ' + crudoSon(a)}</small></span></button><button role="switch" aria-checked="${!!(a.on || a.prox)}" aria-label="Alarma de las ${fh(a.h, a.m)}" data-s="${a.id}"><span class="sw"></span></button></div>`).join('') || '<p class="vacio">Todavía no tienes alarmas.</p>'}
    <button class="boton dorado mas-b" id="bN">+ Nueva alarma</button>`; cara(true);
    $('#bN').onclick = () => editarAlarma();
    $$('[data-a]', c).forEach((b) => b.onclick = () => editarAlarma(D.alarmas.find((a) => a.id === +b.dataset.a)));
    $$('[data-s]', c).forEach((b) => b.onclick = () => { const a = D.alarmas.find((x) => x.id === +b.dataset.s), on = !(a.on || a.prox); P.ponerAlarma(JSON.stringify({ ...a, on })); if (on) pan('Suena en ' + falta(prox(a.h, a.m, a.dias) - Date.now())); });
    $$('[data-p]', c).forEach((b) => b.onclick = () => P.permiso(b.dataset.p));
  } else if (pest === 'avisos') {
    const L = [...D.avisos].sort((a, b) => b.on - a.on || (a.on ? a.sig - b.sig : b.t - a.t));
    c.innerHTML = `${L.map((a) => `<button class="fila" data-v="${a.id}" style="${a.on ? '' : 'opacity:.65'}"><span class="cuerpo"><b class="crudo">${esc(a.texto)}</b><small>${a.on ? cuando(a.sig) : 'Pasó ' + cuando(a.t)}${a.rep !== 'no' ? ' · ' + REP[a.rep].toLowerCase() : ''}</small></span></button>`).join('') || '<p class="vacio">Anota lo que quieras recordar y elige cuándo te aviso.</p>'}<button class="boton dorado mas-b" id="bN">+ Nuevo recordatorio</button>`;
    $('#bN').onclick = () => editarAviso(); $$('[data-v]', c).forEach((b) => b.onclick = () => editarAviso(D.avisos.find((a) => a.id === +b.dataset.v)));
  } else if (pest === 'crono') {
    const v = K.v, dif = v.map((x, i) => x - (v[i - 1] || 0)), mj = v.length > 1 ? Math.min(...dif) : -1;
    c.innerHTML = `<div class="gran" id="cT"></div><div class="par"><button class="boton" id="cB">${K.ini ? 'Vuelta' : 'Reiniciar'}</button><button class="boton dorado" id="cA">${K.ini ? 'Detener' : K.ac ? 'Seguir' : 'Empezar'}</button></div><div style="margin-top:14px">${v.map((x, i) => `<div class="vuelta"><span>Vuelta ${i + 1}</span><b class="${dif[i] === mj ? 'mejor' : ''}">${ct(dif[i])}</b><span>${ct(x)}</span></div>`).reverse().join('')}</div>`;
    $('#cA').onclick = () => { tic(); if (K.ini) { K.ac += Date.now() - K.ini; K.ini = 0; } else K.ini = Date.now(); escribir('crono', K); pintar(); };
    $('#cB').onclick = () => { tic(); if (K.ini) K.v.push(K.ac + Date.now() - K.ini); else K = { ini: 0, ac: 0, v: [] }; escribir('crono', K); pintar(); };
    $('#cB').disabled = !K.ini && !K.ac; $('#cB').style.opacity = $('#cB').disabled ? .4 : 1; mover();
  } else {
    const T = D.timer, act = T && T.activo && (T.fin > Date.now() || T.resta > 0 && T.resta < T.total);
    if (act) {
      c.innerHTML = `<div class="gran" id="tT"></div><div class="barra"><i id="tB"></i></div><p class="cuando" id="tC"></p><div class="par" style="margin-top:18px"><button class="boton" id="tQ">Cancelar</button><button class="boton dorado" id="tP">${T.fin ? 'Pausa' : 'Seguir'}</button></div>`;
      $('#tQ').onclick = () => P.timer('quitar', '0', '', ''); $('#tP').onclick = () => { tic(); T.fin ? P.timer('pausa', '0', '', '') : P.timer('iniciar', '0', T.son, T.sonN || ''); }; mover();
    } else {
      c.innerHTML = `${selector([['h', tmp.h, 23, 'horas'], ['m', tmp.m, 59, 'minutos'], ['s', tmp.s, 59, 'segundos']], 'tres')}<div class="chips" style="justify-content:center;margin:20px 0 4px">${[1, 3, 5, 10, 15, 30].map((n) => `<button class="chip" data-n="${n}">${n} min</button>`).join('')}</div><button class="fila" id="tS"><span class="cuerpo"><b>Sonido</b><small>${crudoSon(tmp)}</small></span></button><button class="boton dorado mas-b" id="tI">Empezar</button>`;
      atarSelector(c, (k, v) => { tmp[k] = v; }); $$('[data-n]', c).forEach((b) => b.onclick = () => { tmp.h = 0; tmp.m = +b.dataset.n; tmp.s = 0; pintar(); });
      $('#tS').onclick = () => elegirSon(tmp, () => { escribir('timer', tmp); pintar(); });
      $('#tI').onclick = () => { const ms = ((tmp.h * 60 + tmp.m) * 60 + tmp.s) * 1000; if (!ms) return pan('Elige un tiempo'); escribir('timer', tmp); P.timer('iniciar', String(ms), tmp.son, tmp.sonN || ''); };
    }
  }
  c.scrollTop = y;
}
const ct = (ms) => { const c = Math.floor(ms / 10), s = Math.floor(c / 100), h = Math.floor(s / 3600); return `${h ? h + ':' + dos(Math.floor(s / 60) % 60) : Math.floor(s / 60)}:${dos(s % 60)}.${dos(c % 100)}`; };
const cr = (ms) => { const s = Math.ceil(ms / 1000), h = Math.floor(s / 3600); return `${h ? h + ':' + dos(Math.floor(s / 60) % 60) : Math.floor(s / 60)}:${dos(s % 60)}`; };
function mover() {
  if (document.hidden) return;
  if (pest === 'crono' && $('#cT')) { const t = ct(K.ac + (K.ini ? Date.now() - K.ini : 0)), i = t.lastIndexOf('.'); $('#cT').innerHTML = t.slice(0, i) + `<small>${t.slice(i)}</small>`; $('#cT').classList.toggle('l', t.length > 8); if (K.ini) requestAnimationFrame(mover); }
  if (pest === 'timer' && $('#tT')) {
    const T = D.timer, r = T.fin ? T.fin - Date.now() : T.resta; if (r <= 0) { T.fin = 0; T.resta = T.total; pintar(); return; }
    $('#tT').textContent = cr(r); $('#tB').style.width = Math.min(100, r / T.total * 100) + '%'; $('#tC').textContent = T.fin ? 'Suena a las ' + hm(T.fin) : 'En pausa'; if (T.fin) setTimeout(mover, 200);
  }
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) { mover(); cara(true); } });
setInterval(() => { if (!document.hidden) cara(new Date().getSeconds() === 0); }, 1000);

// Selector de números: flechas (se pueden dejar apretadas) o teclado
const FL = (a) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${a ? 'M5 15l7-7 7 7' : 'M5 9l7 7 7-7'}"/></svg>`;
const selector = (C, cl = '') => `<div class="sel ${cl}">${C.map(([k, v, mx, n], i) => `${i ? '<b>:</b>' : ''}<div data-k="${k}" data-mx="${mx}"><button type="button" data-d="1" aria-label="Más ${n}">${FL(1)}</button><input inputmode="numeric" maxlength="2" value="${dos(v)}" aria-label="${n}"><button type="button" data-d="-1" aria-label="Menos ${n}">${FL(0)}</button>${cl ? `<small>${n}</small>` : ''}</div>`).join('')}</div>`;
function atarSelector(r, fn) {
  $$('.sel [data-k]', r).forEach((g) => {
    const i = $('input', g), mx = +g.dataset.mx, pon = (v) => { v = (v + mx + 1) % (mx + 1); i.value = dos(v); fn(g.dataset.k, v); }; let t;
    $$('button', g).forEach((b) => { const paso = () => pon((+i.value || 0) + +b.dataset.d), fin = () => clearTimeout(t);
      b.onpointerdown = (e) => { e.preventDefault(); paso(); tic(); let v = 380; const rep = () => { paso(); v = Math.max(55, v * .8); t = setTimeout(rep, v); }; t = setTimeout(rep, 420); };
      b.onpointerup = b.onpointerleave = b.onpointercancel = fin; b.onclick = (e) => { if (e.detail === 0) paso(); }; });
    i.onfocus = () => i.select(); i.oninput = () => { i.value = i.value.replace(/\D/g, ''); const v = +i.value; if (v > mx) i.value = dos(mx); fn(g.dataset.k, Math.min(v, mx)); if (i.value.length === 2) { const s = g.nextElementSibling && g.nextElementSibling.nextElementSibling; if (s) $('input', s).focus(); } };
    i.onblur = () => { i.value = dos(+i.value || 0); };
  });
}
function elegirSon(o, listo) {
  const op = [...Object.entries(SON)]; if (o.son.startsWith('m:')) op.push([o.son, o.sonN || 'Tu canción']);
  const h = hoja(`<h2>Sonido</h2>${op.map(([k, n]) => `<button class="fila" data-q="${esc(k)}"><span class="cuerpo"><b class="${k.startsWith('m:') ? 'crudo' : ''}">${esc(n)}</b></span><span style="color:var(--app);font-weight:700">${k === o.son ? '●' : '○'}</span></button>`).join('')}<button class="boton" data-m style="margin-top:16px">Elegir una canción del teléfono</button><button class="boton lleno" data-l style="margin-top:10px">Listo</button>`, () => { P.oir(''); alMusica = null; listo(); });
  $$('[data-q]', h.v).forEach((b) => b.onclick = () => { o.son = b.dataset.q; if (!o.son.startsWith('m:')) o.sonN = ''; P.oir(o.son); $$('[data-q]', h.v).forEach((x) => { x.lastElementChild.textContent = x === b ? '●' : '○'; }); });
  $('[data-m]', h.v).onclick = () => { P.oir(''); alMusica = (m) => { o.son = m.son; o.sonN = m.n; h.cerrar(); }; P.elegirMusica(); }; $('[data-l]', h.v).onclick = () => h.cerrar();
}
function editarAlarma(a) {
  const d = new Date(Date.now() + 36e5), o = a ? { ...a } : { h: a ? 0 : d.getHours(), m: 0, dias: 0, nombre: '', on: true, son: 'campanas', sonN: '', vib: true, sube: true, pos: 10, ...(leer('ultima') || {}) };
  const h = hoja(`<h2>${a ? 'Editar alarma' : 'Nueva alarma'}</h2>${selector([['h', o.h, 23, 'horas'], ['m', o.m, 59, 'minutos']])}<p class="cuando"></p><span class="et">Repetir</span><div class="dias">${DIAS.map((x, i) => `<button type="button" data-i="${i}" aria-label="${DN[i]}" aria-pressed="${!!(o.dias >> i & 1)}">${x}</button>`).join('')}</div>
  <label class="et" for="aN">Nombre (opcional)</label><input class="campo" id="aN" maxlength="60" autocomplete="off" autocapitalize="sentences">
  <button class="fila" id="aS"><span class="cuerpo"><b>Sonido</b><small></small></span></button>${interruptor('aU', 'Subir el volumen poco a poco', '', o.sube)}${interruptor('aV', 'Vibrar', '', o.vib)}
  <span class="et">Posponer</span><div class="chips">${[5, 10, 15, 20].map((n) => `<button class="chip" data-z="${n}" aria-pressed="${n === o.pos}">${n} min</button>`).join('')}</div>
  <div class="par"><button class="boton${a ? ' peligro' : ''}" data-x>${a ? 'Borrar' : 'Cancelar'}</button><button class="boton lleno" data-g>Guardar</button></div>`);
  const v = h.v, ver = () => { $('.cuando', v).textContent = `Suena en ${falta(prox(o.h, o.m, o.dias) - Date.now())}${ap(o.h) ? ' · ' + fh(o.h, o.m) + ap(o.h) : ''}`; }, vs = () => { $('#aS small', v).innerHTML = crudoSon(o); };
  $('#aN', v).value = o.nombre || ''; atarSelector(v, (k, x) => { o[k] = x; ver(); }); ver(); vs();
  $$('.dias button', v).forEach((b) => b.onclick = () => { o.dias ^= 1 << +b.dataset.i; b.setAttribute('aria-pressed', !!(o.dias >> +b.dataset.i & 1)); ver(); });
  $('#aS', v).onclick = () => elegirSon(o, vs); for (const [i, k] of [['#aU', 'sube'], ['#aV', 'vib']]) $(i, v).onclick = (e) => { o[k] = !o[k]; e.currentTarget.setAttribute('aria-checked', o[k]); };
  $$('[data-z]', v).forEach((b) => b.onclick = () => { o.pos = +b.dataset.z; $$('[data-z]', v).forEach((x) => x.setAttribute('aria-pressed', x === b)); });
  $('[data-x]', v).onclick = () => { h.cerrar(); if (a) { P.borrarAlarma(a.id); pan('Alarma borrada', 'Deshacer', () => { const c = { ...a }; delete c.id; P.ponerAlarma(JSON.stringify(c)); }); } };
  $('[data-g]', v).onclick = () => { o.nombre = $('#aN', v).value.trim(); o.on = true; escribir('ultima', { son: o.son, sonN: o.sonN, sube: o.sube, vib: o.vib, pos: o.pos }); P.ponerAlarma(JSON.stringify(o)); h.cerrar(); pan('Suena en ' + falta(prox(o.h, o.m, o.dias) - Date.now())); };
}
const local = (ms) => { const d = new Date(ms); return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T${dos(d.getHours())}:${dos(d.getMinutes())}`; };
function editarAviso(a) {
  const m = new Date(); m.setDate(m.getDate() + 1); m.setHours(9, 0, 0, 0); const s = new Date(); s.setHours(20, 0, 0, 0); let rep = a ? a.rep : 'no';
  const h = hoja(`<h2>${a ? 'Editar recordatorio' : 'Nuevo recordatorio'}</h2><form><label class="et" for="vT">¿Qué te recuerdo?</label><input class="campo" id="vT" maxlength="120" autocomplete="off" autocapitalize="sentences"><label class="et" for="vF">¿Cuándo?</label><input class="campo" id="vF" type="datetime-local" required>
  <div class="chips" style="margin-top:10px"><button type="button" class="chip" data-q="${Date.now() + 36e5}">En 1 hora</button>${s - Date.now() > 36e5 ? `<button type="button" class="chip" data-q="${+s}">Hoy, ${hm(s)}</button>` : ''}<button type="button" class="chip" data-q="${+m}">Mañana, ${hm(m)}</button></div>
  <span class="et">Repetir</span><div class="chips">${Object.entries(REP).map(([k, n]) => `<button type="button" class="chip" data-r="${k}" aria-pressed="${k === rep}">${n.replace('No se repite', 'No')}</button>`).join('')}</div><div class="par"><button type="button" class="boton${a ? ' peligro' : ''}" data-x>${a ? 'Borrar' : 'Cancelar'}</button><button class="boton lleno">Guardar</button></div></form>`), v = h.v;
  $('#vT', v).value = a ? a.texto : ''; $('#vF', v).value = local(a ? (a.on ? a.sig : a.t) : Date.now() + 36e5); if (!a) $('#vT', v).focus();
  $$('[data-q]', v).forEach((b) => b.onclick = () => { $('#vF', v).value = local(+b.dataset.q); }); $$('[data-r]', v).forEach((b) => b.onclick = () => { rep = b.dataset.r; $$('[data-r]', v).forEach((x) => x.setAttribute('aria-pressed', x === b)); });
  $('[data-x]', v).onclick = () => { h.cerrar(); if (a) { P.borrarAviso(a.id); pan('Recordatorio borrado', 'Deshacer', () => { const c = { ...a }; delete c.id; P.ponerAviso(JSON.stringify(c)); }); } };
  $('form', v).onsubmit = (e) => {
    e.preventDefault(); const x = $('#vT', v).value.trim(), t = new Date($('#vF', v).value).getTime(); if (!x) { $('#vT', v).focus(); return pan('Escribe qué te recuerdo'); }
    if (!Number.isFinite(t)) return pan('Revisa la fecha'); if (t <= Date.now() && rep === 'no') return pan('Esa hora ya pasó');
    P.ponerAviso(JSON.stringify({ ...(a ? { id: a.id } : {}), texto: x, t, rep, on: true })); h.cerrar(); if (t > Date.now()) pan('Te aviso ' + cuando(t));
  };
}
function verOpciones() {
  opciones($('#opcCaja'), APP, (x) => {
    const F = D.faltan || {}, fila = (k, t, s) => `<button class="fila" data-p="${k}"><span class="cuerpo"><b>${t}</b><small>${s}</small></span></button>`;
    x.innerHTML = `<span class="et">Reloj</span>${interruptor('o12', 'Formato de 12 horas', '', D.f12)}<div class="par" style="margin-top:14px"><button class="boton" id="oW">Agregar widget</button><button class="boton" id="oP">Probar alarma</button></div>
    <span class="et">Para que siempre suene</span>${fila('avisos', 'Notificaciones', F.avisos ? 'Apagadas. Toca para activarlas.' : 'Activadas')}${F.pantalla ? fila('pantalla', 'Encender la pantalla', 'Falta el permiso. Toca para darlo.') : ''}${F.xiaomi ? fila('inicio', 'Inicio automático', 'Actívalo para PachiReloj en la lista de Xiaomi') + fila('app', 'Pantalla bloqueada', 'En Otros permisos, activa «Mostrar en pantalla de bloqueo»') : ''}${fila('bateria', 'Batería', F.bateria ? 'Con ahorro. Mejor elige «Sin restricciones».' : 'Sin restricciones')}
    <p class="nota">Las alarmas suenan aunque el teléfono esté en silencio, con el volumen de alarma de Android. No suenan si está apagado.</p>`;
    $('#o12').onclick = () => P.formato12(!D.f12); $('#oW').onclick = () => P.agregarWidget(); $('#oP').onclick = () => { P.probar(); pan('Bloquea el teléfono: suena en 5 segundos'); }; $$('[data-p]', x).forEach((b) => b.onclick = () => P.permiso(b.dataset.p === 'app' ? 'inicio-app' : b.dataset.p));
  });
}
function abrirOpc(si) { $('#opc').hidden = !si; $('#principal').hidden = si; if (si) { verOpciones(); $('#opcCaja').scrollTop = 0; } else pintar(); }
$('#bAj').onclick = () => abrirOpc(true); $('#bVolver').onclick = () => abrirOpc(false);
$$('.pest button').forEach((b) => b.onclick = () => { pest = b.dataset.t; escribir('vista', { t: pest }); $('#hojaA').scrollTop = 0; pintar(); });
oyentes.datos = (d) => { D = d; if ($('#opc').hidden) pintar(); else { const y = $('#opcCaja').scrollTop; verOpciones(); $('#opcCaja').scrollTop = y; } };
oyentes.musica = (m) => { if (alMusica) { alMusica(m); pan('Canción lista: ' + m.n); } };
oyentes.mensaje = (m) => pan(m); oyentes.estilo = () => { if ($('#opc').hidden) pintar(); else verOpciones(); };
window.atras = () => { if (hojas.length) { hojas[hojas.length - 1].cerrar(); return true; } if (!$('#opc').hidden) { abrirOpc(false); return true; } return false; };
pintar();
