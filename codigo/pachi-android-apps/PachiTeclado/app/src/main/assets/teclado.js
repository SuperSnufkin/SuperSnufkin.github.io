'use strict';
const APP = { nombre: 'PachiTeclado', privacidad: 'No pide permiso de internet, así que no puede enviar lo que escribes. En contraseñas y modo incógnito no aprende nada.<br>Diccionario: frecuencias de FrequencyWords (CC BY-SA 4.0) revisadas con el diccionario es_MX de LibreOffice. Nombres de emojis: Emojibase (MIT).' };
$('#bAj').innerHTML = ico('ajustes'); $('#bVolver').innerHTML = ico('atras');
const OP = [['corregir', 'Autocorrección', 'Corrige al poner el espacio. Con borrar, regresa lo que escribiste.'], ['sugerencias', 'Sugerencias', ''], ['aprender', 'Aprender mis palabras', 'Se guardan solo en este teléfono'], ['numeros', 'Fila de números', ''], ['emojis', 'Fila de emojis recientes', ''], ['mayus', 'Mayúscula al empezar', ''], ['globos', 'Mostrar la letra al tocarla', ''], ['vibrar', 'Vibrar al teclear', '']];
let S = JSON.parse(P.estado()), prueba = '';
function pintar() {
  const c = $('#caja'), y = c.scrollTop, t = $('#prueba'); if (t) { prueba = t.value; if (document.activeElement === t) return estados(); }
  c.innerHTML = `<div id="pasos"></div><label class="et" for="prueba">Pruébalo aquí</label><textarea class="campo" id="prueba" placeholder="Escribe algo"></textarea>
  <span class="et">Al escribir</span>${OP.map(([k, n, s]) => interruptor('o-' + k, n, s, S[k])).join('')}
  <span class="et">Tamaño de las teclas</span><div class="chips">${['Chico', 'Normal', 'Grande', 'Muy grande'].map((n, i) => `<button class="chip" data-h="${i}" aria-pressed="${i === S.altura}">${n}</button>`).join('')}</div>
  <span class="et">Privacidad</span><button class="fila" id="bPal"><span class="cuerpo"><b>Palabras aprendidas</b><small id="nPal"></small></span></button>
  <p class="nota">Trucos: deja apretada una letra para ver acentos y signos. Desliza el dedo sobre la barra de espacio para mover el cursor, o déjala apretada para cambiar de teclado. Toca dos veces ⇧ para fijar las mayúsculas.</p>`;
  $('#prueba').value = prueba; estados(); c.scrollTop = y;
  for (const [k] of OP) $('#o-' + k).onclick = (e) => { S[k] = !S[k]; P.poner(k, S[k]); e.currentTarget.setAttribute('aria-checked', S[k]); };
  $$('[data-h]', c).forEach((b) => b.onclick = () => { S.altura = +b.dataset.h; P.altura(S.altura); $$('[data-h]', c).forEach((x) => x.setAttribute('aria-pressed', x === b)); });
  $('#bPal').onclick = palabras;
}
function estados() {
  const p = $('#pasos'), listo = S.activo && S.elegido; $('#nPal').textContent = S.mias ? S.mias + (S.mias === 1 ? ' palabra' : ' palabras') : 'Todavía ninguna';
  p.innerHTML = listo ? '' : `<button class="paso ${S.activo ? 'ya' : 'toca'}" id="p1"><span>${S.activo ? '✓' : '1'}</span><div><b>Activar PachiTeclado</b><small>Android avisa que un teclado puede leer lo que escribes. Sale con todos; este no tiene internet para enviarlo.</small></div></button><button class="paso ${S.activo ? 'toca' : ''}" id="p2"><span>2</span><div><b>Elegirlo como teclado</b><small>Tócalo en la lista que aparece.</small></div></button>`;
  if (!listo) { $('#p1').onclick = () => P.activar(); $('#p2').onclick = () => S.activo ? P.elegir() : pan('Primero actívalo en el paso 1'); }
}
function palabras() {
  const l = JSON.parse(P.palabras()), h = hoja(`<h2>Palabras aprendidas</h2><p>${l.length ? 'Se agregan cuando las escribes dos veces.' : 'Cuando escribas dos veces una palabra que no está en el diccionario, aparecerá aquí.'}</p>${l.map((w) => `<div class="pal"><span class="crudo">${esc(w)}</span><button class="peligro" style="padding:0 8px;font-weight:600" data-w="${esc(w)}">Olvidar</button></div>`).join('')}<div class="par"><button class="boton" data-n>Cerrar</button><button class="boton peligro" data-t>Olvidar todo</button></div>`);
  $('[data-n]', h.v).onclick = () => h.cerrar(); $$('[data-w]', h.v).forEach((b) => b.onclick = () => { P.olvidar(b.dataset.w); b.parentElement.remove(); });
  $('[data-t]', h.v).onclick = async () => { h.cerrar(); if (await confirmar('¿Olvidar todo lo aprendido?', 'Se borran tus palabras, las frases frecuentes y los emojis recientes.', 'Olvidar todo', true)) { P.olvidar(''); pan('Listo, no queda nada guardado'); } };
}
oyentes.estado = (e) => { S = e; estados(); };
const verOpciones = () => opciones($('#opcCaja'), APP);
function abrirOpc(si) { $('#opc').hidden = !si; $('#principal').hidden = si; if (si) { verOpciones(); $('#opcCaja').scrollTop = 0; } }
$('#bAj').onclick = () => abrirOpc(true); $('#bVolver').onclick = () => abrirOpc(false); oyentes.estilo = () => { if (!$('#opc').hidden) verOpciones(); };
window.atras = () => { if (hojas.length) { hojas[hojas.length - 1].cerrar(); return true; } if (!$('#opc').hidden) { abrirOpc(false); return true; } return false; };
pintar();
