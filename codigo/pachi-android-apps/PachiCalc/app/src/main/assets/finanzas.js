'use strict';
// Todo se guarda en centavos enteros para que no haya errores de redondeo.
const FIN = 'finanzas';
let fin = leer(FIN), verTodo = false;
const guardarFin = () => { if (!escribir(FIN, fin)) pan('No se pudo guardar. Revisa el espacio del teléfono.'); };
const TOPE = 1e14, nuevoId = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
const dinero = (c, signo) => { const a = Math.abs(c), s = '$' + Math.floor(a / 100).toLocaleString('en-US') + (a % 100 ? '.' + String(a % 100).padStart(2, '0') : ''); return (c < 0 ? '−' : signo && c > 0 ? '+' : '') + s; };
const vista = (c, s) => fin.oculto ? '$•••' : dinero(c, s);
/** Lee «1,250.50» o una suma como «120+35». Devuelve centavos o null. */
function centavos(t, cero) { try { const v = Motor.evaluar(String(t).replace(/\$/g, '').replace(/\*/g, '×').replace(/\//g, '÷')), c = Math.round(Number((v * 100).toPrecision(15))); return Number.isSafeInteger(c) && c < TOPE && (cero ? c > -TOPE : c > 0) ? c : null; } catch (e) { return null; } }
const saldo = (id) => fin.cuentas.filter((c) => !id || c.id === id).reduce((s, c) => s + c.ini, 0) + fin.movs.reduce((s, m) => s + (!id || m.c === id ? m.m : 0), 0);
const DM = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const dos = (n) => String(n).padStart(2, '0');
function dia(ms) { const d = new Date(ms), h = new Date(), a = new Date(h.getFullYear(), h.getMonth(), h.getDate() - 1); if (d.toDateString() === h.toDateString()) return 'Hoy'; if (d.toDateString() === a.toDateString()) return 'Ayer'; return d.getDate() + ' ' + DM[d.getMonth()] + (d.getFullYear() !== h.getFullYear() ? ' ' + d.getFullYear() : ''); }
const hora = (ms) => { const d = new Date(ms); return d.getHours() + ':' + dos(d.getMinutes()); };
const local = (ms) => { const d = new Date(ms); return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T${dos(d.getHours())}:${dos(d.getMinutes())}`; };

function pintarFin() {
  const c = $('#fin'), y = c.scrollTop;
  if (!fin) {
    c.innerHTML = `<form id="ini"><p style="font-size:18px;line-height:1.5">¿Cuánto dinero tienes en este momento? Después solo anotas lo que gastas y lo que ganas.</p>
    <label class="et" for="i1">Efectivo</label><input class="campo" id="i1" inputmode="decimal" autocomplete="off" placeholder="$0">
    <label class="et" for="i2">Tarjeta o banco</label><input class="campo" id="i2" inputmode="decimal" autocomplete="off" placeholder="$0">
    <button class="boton lleno" style="margin-top:22px">Empezar</button><p class="nota" style="margin-top:18px">Se guarda solo en este teléfono. Luego puedes cambiar los nombres o agregar otras cuentas.</p></form>`;
    $('#ini').onsubmit = (e) => {
      e.preventDefault(); const v = ['#i1', '#i2'].map((s) => $(s).value.trim() ? centavos($(s).value, true) : 0);
      if (v.includes(null)) return pan('Escribe solo números, por ejemplo 1250.50');
      fin = { v: 1, cuentas: [{ id: 'efectivo', nombre: 'Efectivo', ini: v[0] }, { id: 'tarjeta', nombre: 'Tarjeta', ini: v[1] }], movs: [], oculto: false }; guardarFin(); pintarModo();
    }; return;
  }
  const h = new Date(), mes = fin.movs.filter((m) => { const d = new Date(m.t); return !m.aj && d.getMonth() === h.getMonth() && d.getFullYear() === h.getFullYear(); });
  const g = -mes.reduce((s, m) => s + Math.min(m.m, 0), 0), w = mes.reduce((s, m) => s + Math.max(m.m, 0), 0), tot = vista(saldo());
  const L = [...fin.movs].sort((a, b) => b.t - a.t), ver = verTodo ? L : L.slice(0, 60); let ult = '';
  const nom = Object.fromEntries(fin.cuentas.map((x) => [x.id, x.nombre]));
  c.innerHTML = `<div class="saldo"><span>Tienes ahora</span><strong class="${tot.length > 9 ? 'largo' : ''}">${tot}</strong><div class="cuentas">${fin.cuentas.map((x) => `<button data-c="${x.id}" aria-label="Editar ${esc(x.nombre)}"><span class="crudo">${esc(x.nombre)}</span><b>${vista(saldo(x.id))}</b></button>`).join('')}</div></div>
  <div class="par"><button class="boton gasto" id="bG">− Gasté</button><button class="boton gana" id="bW">+ Gané</button></div>
  <p class="mes">Este mes gastaste <b>${vista(g)}</b> y ganaste <b>${vista(w)}</b>.</p>
  ${ver.map((m) => { const d = dia(m.t), t = d !== ult ? `<h2 class="dia">${d}</h2>` : ''; ult = d; return t + `<button class="fila" data-m="${m.id}"><span class="cuerpo"><b class="crudo">${esc(m.n || (m.m < 0 ? 'Gasto' : 'Ingreso'))}</b><small>${hora(m.t)} · <span class="crudo">${esc(nom[m.c])}</span></small></span><span class="monto ${m.m < 0 ? 'menos' : 'mas'}">${vista(m.m, true)}</span></button>`; }).join('') || '<p class="vacio">Todavía no hay movimientos.<br>Anota el primero con los botones de arriba.</p>'}
  ${L.length > ver.length ? `<button class="boton" id="bT" style="margin-top:18px">Ver los ${L.length} movimientos</button>` : ''}`;
  c.scrollTop = y;
  $('#bG').onclick = () => movimiento(-1); $('#bW').onclick = () => movimiento(1);
  $$('[data-m]', c).forEach((b) => b.onclick = () => { const m = fin.movs.find((x) => x.id === b.dataset.m); movimiento(m.m < 0 ? -1 : 1, m); });
  $$('[data-c]', c).forEach((b) => b.onclick = () => cuenta(b.dataset.c));
  const t = $('#bT'); if (t) t.onclick = () => { verTodo = true; pintarFin(); };
}
function movimiento(sg, m) {
  let cta = m ? m.c : fin.ultima && fin.cuentas.some((x) => x.id === fin.ultima) ? fin.ultima : fin.cuentas[0].id;
  const h = hoja(`<h2>${m ? 'Editar movimiento' : sg < 0 ? '¿Cuánto gastaste?' : '¿Cuánto ganaste?'}</h2><form>
  <label class="et" for="mM">Cantidad</label><input class="campo monto-in" id="mM" inputmode="decimal" autocomplete="off" placeholder="$0">
  <label class="et" for="mN">${sg < 0 ? '¿En qué?' : '¿De qué?'} (opcional)</label><input class="campo" id="mN" maxlength="80" autocomplete="off" autocapitalize="sentences" placeholder="${sg < 0 ? 'Comida' : 'Sesión de fotos'}">
  <span class="et">Cuenta</span><div class="chips">${fin.cuentas.map((x) => `<button type="button" class="chip crudo" data-c="${x.id}" aria-pressed="${x.id === cta}">${esc(x.nombre)}</button>`).join('')}</div>
  <label class="et" for="mT">Fecha</label><input class="campo" id="mT" type="datetime-local" required>
  <div class="par">${m ? '<button type="button" class="boton peligro" data-x>Borrar</button>' : '<button type="button" class="boton" data-n>Cancelar</button>'}<button class="boton lleno">Guardar</button></div></form>`);
  const v = h.v, M = $('#mM', v); $('#mT', v).value = local(m ? m.t : Date.now());
  if (m) { M.value = (Math.abs(m.m) / 100).toFixed(2).replace(/\.00$/, ''); $('#mN', v).value = m.n || ''; } else M.focus();
  const n = $('[data-n]', v); if (n) n.onclick = () => h.cerrar();
  $$('.chip', v).forEach((b) => b.onclick = () => { cta = b.dataset.c; $$('.chip', v).forEach((q) => q.setAttribute('aria-pressed', q === b)); });
  const x = $('[data-x]', v); if (x) x.onclick = () => { fin.movs = fin.movs.filter((q) => q !== m); guardarFin(); h.cerrar(); pintarFin(); pan('Movimiento borrado', 'Deshacer', () => { if (fin && fin.cuentas.some((q) => q.id === m.c)) { fin.movs.push(m); guardarFin(); pintarFin(); } }); };
  const original = m ? local(m.t) : '';
  $('form', v).onsubmit = (e) => {
    e.preventDefault(); const c = centavos(M.value), tt = $('#mT', v).value;
    if (c === null) { M.focus(); return pan('Escribe una cantidad mayor que cero'); }
    const t = m && tt === original ? m.t : new Date(tt).getTime(); if (!Number.isFinite(t)) return pan('Revisa la fecha');
    const d = { c: cta, m: sg * c, n: $('#mN', v).value.trim(), t };
    if (m) Object.assign(m, d); else fin.movs.push({ id: nuevoId(), ...d });
    fin.ultima = cta; guardarFin(); h.cerrar(); pintarFin();
  };
}
function cuenta(id) {
  const q = fin.cuentas.find((x) => x.id === id), usos = fin.movs.filter((m) => m.c === id).length;
  const h = hoja(`<h2 class="crudo">${esc(q.nombre)}</h2><form><label class="et" for="cN">Nombre</label><input class="campo" id="cN" maxlength="30" autocomplete="off" required>
  <label class="et" for="cS">Saldo real</label><input class="campo" id="cS" inputmode="decimal" autocomplete="off" required><p class="nota">Si no coincide con lo que tienes, corrígelo aquí. Queda anotado como ajuste y no cuenta como gasto ni ingreso.</p>
  <div class="par">${fin.cuentas.length > 1 ? '<button type="button" class="boton peligro" data-x>Borrar cuenta</button>' : '<button type="button" class="boton" data-n>Cancelar</button>'}<button class="boton lleno">Guardar</button></div></form><button class="boton" data-a style="margin-top:10px">Agregar otra cuenta</button>`);
  const v = h.v, s0 = saldo(id), t0 = (s0 / 100).toFixed(2).replace(/\.00$/, ''); $('#cN', v).value = q.nombre; $('#cS', v).value = t0;
  const n = $('[data-n]', v); if (n) n.onclick = () => h.cerrar();
  $('form', v).onsubmit = (e) => {
    e.preventDefault(); const nn = $('#cN', v).value.trim(), sv = $('#cS', v).value, s = sv === t0 ? s0 : centavos(sv, true);
    if (!nn) return pan('Ponle un nombre'); if (s === null) return pan('Revisa el saldo');
    q.nombre = nn; if (s !== s0) fin.movs.push({ id: nuevoId(), c: id, m: s - s0, n: 'Ajuste de saldo', t: Date.now(), aj: true });
    guardarFin(); h.cerrar(); pintarFin();
  };
  const x = $('[data-x]', v); if (x) x.onclick = async () => {
    if (!await confirmar('¿Borrar «' + q.nombre + '»?', `Se borran su saldo y ${usos === 1 ? 'su movimiento' : 'sus ' + usos + ' movimientos'}.`, 'Borrar', true)) return;
    fin.cuentas = fin.cuentas.filter((y) => y !== q); fin.movs = fin.movs.filter((m) => m.c !== id); guardarFin(); h.cerrar(); pintarFin();
  };
  $('[data-a]', v).onclick = async () => { h.cerrar(); const nn = await preguntar('Nueva cuenta', '', 'Agregar', { max: 30 }); if (nn) { const c = { id: nuevoId(), nombre: nn, ini: 0 }; fin.cuentas.push(c); guardarFin(); pintarFin(); cuenta(c.id); } };
}
const csv = (s) => { s = String(s); if (/^[=+\-@\t]/.test(s)) s = "'" + s; return '"' + s.replace(/"/g, '""') + '"'; };
function valido(o) {
  if (!o || o.app !== 'PachiCalc' || !Array.isArray(o.cuentas) || !o.cuentas.length || !Array.isArray(o.movs)) return null;
  const ent = (x) => Number.isSafeInteger(x) && Math.abs(x) < TOPE, id = (x) => typeof x === 'string' && /^[a-z0-9]{1,30}$/.test(x), ids = new Set();
  for (const c of o.cuentas) { if (!id(c.id) || ids.has(c.id) || typeof c.nombre !== 'string' || !ent(c.ini)) return null; ids.add(c.id); }
  for (const m of o.movs) if (!id(m.id) || !ids.has(m.c) || !ent(m.m) || !ent(m.t) || (m.n != null && typeof m.n !== 'string')) return null;
  return { v: 1, oculto: false, cuentas: o.cuentas.map((c) => ({ id: c.id, nombre: c.nombre.slice(0, 30), ini: c.ini })), movs: o.movs.map((m) => ({ id: m.id, c: m.c, m: m.m, n: (m.n || '').slice(0, 80), t: m.t, ...(m.aj ? { aj: true } : {}) })) };
}
function opcionesFin(x) {
  x.innerHTML = `<span class="et">Finanzas</span>${fin ? '<div class="chips"><button class="chip" id="oR">Respaldar</button><button class="chip" id="oV">Exportar a hoja de cálculo</button>' : '<div class="chips">'}<button class="chip" id="oI">Restaurar respaldo</button>${fin ? '<button class="chip peligro" id="oB">Borrar todo</button>' : ''}</div><p class="nota">Los respaldos no van cifrados: guárdalos en un lugar seguro. Si desinstalas la app sin respaldar, tus cuentas se pierden.</p>`;
  const hoy = local(Date.now()).slice(0, 10), al = (s, f) => { const b = $(s, x); if (b) b.onclick = f; };
  al('#oR', () => P && P.exportar(`pachicalc-${hoy}.json`, 'application/json', JSON.stringify({ app: 'PachiCalc', ...fin }, null, 1)));
  al('#oV', () => { const n = Object.fromEntries(fin.cuentas.map((c) => [c.id, c.nombre])); P && P.exportar(`pachicalc-${hoy}.csv`, 'text/csv', '\ufeff' + ['Fecha,Hora,Cuenta,Concepto,Cantidad', ...[...fin.movs].sort((a, b) => a.t - b.t).map((m) => [local(m.t).slice(0, 10), local(m.t).slice(11), csv(n[m.c]), csv(m.n || ''), (m.m / 100).toFixed(2)].join(','))].join('\r\n')); });
  al('#oI', () => P && P.abrir());
  al('#oB', async () => { if (await confirmar('¿Borrar tus finanzas?', 'Se borran todas las cuentas y movimientos. No se puede deshacer.', 'Borrar todo', true)) { fin = null; escribir(FIN, null); verOpciones(); pintarModo(); pan('Finanzas borradas'); } });
}
oyentes.guardado = (b) => pan(b ? 'Archivo guardado' : 'No se pudo guardar el archivo');
oyentes.abierto = async (t) => {
  let o = null; try { o = valido(JSON.parse(t)); } catch (e) {}
  if (!o) return pan('Ese archivo no es un respaldo de PachiCalc');
  if (fin && !await confirmar('¿Restaurar este respaldo?', `Tiene ${o.movs.length} movimientos y reemplaza lo que hay ahora.`, 'Restaurar')) return;
  fin = o; guardarFin(); pintarModo(); pan('Respaldo restaurado');
};
