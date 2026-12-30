'use strict';
const APP = { nombre: 'PachiGrabadora', privacidad: 'No pide permiso de internet. El micrófono solo se abre cuando grabas, y mientras tanto ves un aviso. Tus audios no salen del teléfono si no los compartes.' };
const CAL = { VOZ: ['Ligera', 'M4A, unos 29 MB por hora. Para notas y clases.'], ALTA: ['Alta', 'M4A estéreo, unos 86 MB por hora. Para casi todo.'], WAV: ['Sin pérdida', 'WAV, unos 346 MB por hora. Para editar después.'] };
const DM = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'], dos = (n) => String(n).padStart(2, '0');
$('#bAj').innerHTML = ico('ajustes'); $('#bBus').innerHTML = ico('buscar'); $('#bVolver').innerHTML = ico('atras');
const PLAY = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 3l12 7-12 7z"/></svg>', PAUSA = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 3h4v14H4zM12 3h4v14h-4z"/></svg>';
let L = null, S = { g: 0, ms: 0 }, abierto = null, arrastra = false, niveles = Array(40).fill(0), cal = 'ALTA';
const reloj = (ms) => { const s = Math.floor(ms / 1000), h = Math.floor(s / 3600); return (h ? h + ':' + dos(Math.floor(s / 60) % 60) : dos(Math.floor(s / 60))) + ':' + dos(s % 60); };
const corto = (ms) => { const s = Math.round(ms / 1000), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60; return (h ? h + ':' + dos(m) : m) + ':' + dos(s % 60); };
const hora = (t) => { const d = new Date(t); return d.getHours() + ':' + dos(d.getMinutes()); };
function dia(t) { const d = new Date(t), h = new Date(), a = new Date(h.getFullYear(), h.getMonth(), h.getDate() - 1); return d.toDateString() === h.toDateString() ? 'Hoy' : d.toDateString() === a.toDateString() ? 'Ayer' : `${d.getDate()} ${DM[d.getMonth()]}${d.getFullYear() !== h.getFullYear() ? ' ' + d.getFullYear() : ''}`; }
const peso = (b) => b < 1e6 ? Math.max(1, Math.round(b / 1e3)) + ' KB' : b < 1e9 ? (b / 1e6).toFixed(1) + ' MB' : (b / 1e9).toFixed(2) + ' GB';
const titulo = (a) => /^Grabación \d{4}-\d\d-\d\d \d\d\.\d\d\.\d\d( \(\d+\))?$/.test(a.n) ? 'Grabación' : a.n;
const plano = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

function onda() {
  $('#ondaP').setAttribute('d', niveles.map((v, i) => { const h = Math.max(4, Math.min(60, Math.pow(v / 32768, .55) * 66)); return `M${i * 8 + 1} ${(32 - h / 2).toFixed(1)}h5v${h.toFixed(1)}h-5z`; }).join(''));
}
function pintarEstado(antes) {
  const g = S.g; $('#tiempo').textContent = reloj(g ? S.ms : 0);
  if (g === 1) { niveles.push(S.nivel || 0); niveles.shift(); onda(); }
  if (antes !== g) {
    $('#quieta').hidden = g === 1 || g === 2; $('#activa').hidden = !(g === 1 || g === 2);
    $('#bGrabar').disabled = g === 3; $('#bGrabar').textContent = g === 3 ? 'Guardando…' : 'Grabar';
    $('#bPausa').textContent = g === 2 ? 'Seguir' : 'Pausa'; $('.panel').classList.toggle('pausada', g === 2);
    if (!g) { niveles.fill(0); onda(); }
  }
}
function pulso() {
  if (document.hidden) return; const a = S; try { S = JSON.parse(P.estado()); } catch (e) { return; }
  pintarEstado(a.g); if (S.error) pan(S.error); if (S.nuevo) { P.pedirLista(); pan('Grabación guardada'); }
  if (a.id !== S.id) { abierto = S.id || null; pintarLista(); } else if (S.id) pintarRep();
}
function pintarRep() {
  const c = $('.audio.abierto'); if (!c) return;
  const b = $('.toca', c), q = S.suena ? 'Pausar' : 'Reproducir'; if (b.getAttribute('aria-label') !== q) { b.setAttribute('aria-label', q); b.innerHTML = S.suena ? PAUSA : PLAY; }
  const r = $('input', c); if (!arrastra) { r.max = S.dur || 1; r.value = S.pos; }
  r.style.setProperty('--p', (r.value / r.max * 100) + '%'); $('[data-p]', c).textContent = corto(+r.value); $('[data-f]', c).textContent = '−' + corto(Math.max(0, r.max - r.value));
  $('[data-v]', c).textContent = S.vel + '×';
}
function pintarLista() {
  const c = $('#lista'); if (!L) { c.innerHTML = ''; return; }
  const q = $('#cajaBus').hidden ? '' : plano($('#busca').value.trim()); let u = '';
  const F = q ? L.filter((a) => plano(a.n + ' ' + dia(a.t)).includes(q)) : L;
  c.innerHTML = F.map((a) => {
    const d = dia(a.t), t = d !== u ? `<h2 class="dia">${d}</h2>` : '', ab = a.id === abierto; u = d;
    return `${t}<div class="audio${ab ? ' abierto' : ''}" data-id="${a.id}"><div><button class="toca" aria-label="Reproducir">${PLAY}</button><button class="fila" data-menu aria-label="Opciones de ${esc(titulo(a))}"><span class="cuerpo"><b class="crudo">${esc(titulo(a))}</b><small>${hora(a.t)} · ${peso(a.b)}</small></span><span class="dura">${corto(a.d)}</span></button></div>
    ${ab ? `<div class="rep"><input type="range" min="0" step="100" aria-label="Posición"><div class="t"><span data-p></span><span data-f></span></div><div class="par" style="margin-top:8px"><button data-s="-10000">−10 s</button><button data-v aria-label="Velocidad"></button><button data-s="10000">+10 s</button></div></div>` : ''}</div>`;
  }).join('') || `<p class="vacio">${q ? 'No hay grabaciones con ese nombre.' : 'Tus grabaciones aparecerán aquí, ordenadas por fecha.'}</p>`;
  pintarRep();
}
const deId = (e) => { const x = e.target.closest('[data-id]'); return x && L.find((a) => a.id === x.dataset.id); };
$('#lista').onclick = (e) => {
  const a = deId(e); if (!a) return;
  if (e.target.closest('.toca')) { if (S.g) return pan('Termina la grabación para poder escuchar'); if (S.id === a.id) P.alternar(); else P.tocar(a.id, titulo(a)); }
  else if (e.target.closest('[data-s]')) P.ir(Math.max(0, Math.min(S.dur, S.pos + +e.target.closest('[data-s]').dataset.s)));
  else if (e.target.closest('[data-v]')) { const V = [1, 1.25, 1.5, 2, .75]; P.velocidad(String(V[(V.indexOf(S.vel) + 1) % V.length])); }
  else if (e.target.closest('[data-menu]')) menu(a);
};
$('#lista').addEventListener('input', (e) => { if (e.target.type === 'range') { arrastra = true; pintarRep(); } });
$('#lista').addEventListener('change', (e) => { if (e.target.type === 'range') { P.ir(+e.target.value); S.pos = +e.target.value; arrastra = false; } });
function menu(a) {
  const h = hoja(`<h2 class="crudo">${esc(titulo(a))}</h2><p>${dia(a.t)}, ${hora(a.t)} · ${corto(a.d)} · ${peso(a.b)} · ${esc(a.x.toUpperCase())}<br>Carpeta <span class="crudo">${esc(a.r)}</span></p><button class="op" data-o="c">Compartir</button><button class="op" data-o="n">Cambiar nombre</button><button class="op peligro" data-o="b">Borrar</button><button class="op" data-o="x" style="border:0">Cancelar</button>`);
  h.v.addEventListener('click', async (e) => {
    const o = e.target.dataset.o; if (!o) return; h.cerrar();
    if (o === 'c') P.compartir(a.id, a.x);
    if (o === 'n') { const n = await preguntar('Cambiar nombre', titulo(a) === 'Grabación' ? '' : a.n, 'Guardar'); if (n && n !== a.n) P.renombrar(a.id, n, a.x); }
    if (o === 'b' && await confirmar('¿Borrar esta grabación?', `«${titulo(a)}», ${corto(a.d)}. No se puede deshacer.`, 'Borrar', true)) P.borrar(a.id);
  });
}
function pintarCual() { try { cal = P.calidad(); } catch (e) {} $('#bCual').textContent = 'Calidad: ' + CAL[cal][0].toLowerCase(); }
function elegirCalidad(luego) {
  const h = hoja(`<h2>Calidad</h2>${Object.entries(CAL).map(([k, v]) => `<button class="fila cal" role="radio" aria-checked="${k === cal}" data-q="${k}"><span class="cuerpo"><b>${v[0]}</b><small>${v[1]}</small></span><span style="color:var(--app);font-weight:700">${k === cal ? '●' : '○'}</span></button>`).join('')}`);
  $$('[data-q]', h.v).forEach((b) => b.onclick = () => { P.ponerCalidad(b.dataset.q); pintarCual(); h.cerrar(); luego && luego(); });
}
$('#bGrabar').onclick = () => { tic(); P.grabar(); };
$('#bPausa').onclick = () => { tic(); P.orden(S.g === 2 ? 'seguir' : 'pausa'); };
$('#bGuardar').onclick = () => { tic(); P.orden('guardar'); };
$('#bDescartar').onclick = async () => { if (await confirmar('¿Descartar la grabación?', `Se pierden ${corto(S.ms)} de audio. No se puede deshacer.`, 'Descartar', true)) P.orden('descartar'); };
$('#bCual').onclick = () => elegirCalidad();
$('#bBus').onclick = () => { const c = $('#cajaBus'); c.hidden = !c.hidden; if (!c.hidden) $('#busca').focus(); else $('#busca').value = ''; pintarLista(); };
$('#busca').oninput = pintarLista;
function verOpciones() {
  opciones($('#opcCaja'), APP, (x) => {
    x.innerHTML = `<span class="et">Grabar con un toque</span><p class="nota" style="margin:0 0 12px">El primer toque graba y el segundo guarda, sin abrir la app.</p><div class="par"><button class="boton" id="oA">Ajustes rápidos</button><button class="boton" id="oW">Widget</button></div>
    <button class="fila" id="oC" style="margin-top:8px"><span class="cuerpo"><b>Calidad: ${CAL[cal][0].toLowerCase()}</b><small>${CAL[cal][1]}</small></span></button>
    <p class="nota">Los audios se guardan en la carpeta Recordings/PachiGrabadora, por mes, y no se borran si desinstalas la app. Durante una llamada, Android silencia el micrófono.</p>`;
    $('#oA').onclick = () => P.agregarAzulejo(); $('#oW').onclick = () => P.agregarWidget(); $('#oC').onclick = () => elegirCalidad(verOpciones);
  });
}
function abrirOpc(si) { $('#opc').hidden = !si; $('#principal').hidden = si; if (si) { verOpciones(); $('#opcCaja').scrollTop = 0; } else pintarCual(); }
$('#bAj').onclick = () => abrirOpc(true); $('#bVolver').onclick = () => abrirOpc(false);
oyentes.estilo = () => { if (!$('#opc').hidden) verOpciones(); };
oyentes.lista = (l) => { L = l; if (!arrastra) pintarLista(); };
oyentes.mensaje = (m) => pan(m);
oyentes.sinPermiso = async (fijo) => { if (!fijo) return pan('Sin permiso de micrófono no se puede grabar'); if (await confirmar('Falta el micrófono', 'Android ya no pregunta por este permiso. Actívalo en Permisos > Micrófono.', 'Abrir ajustes')) P.ajustesApp(); };
window.atras = () => { if (hojas.length) { hojas[hojas.length - 1].cerrar(); return true; } if (!$('#opc').hidden) { abrirOpc(false); return true; } if (!$('#cajaBus').hidden) { $('#bBus').click(); return true; } return false; };
pintarCual(); onda(); if (P) { pulso(); setInterval(pulso, 120); }
