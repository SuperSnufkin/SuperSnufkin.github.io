'use strict';
const APP = { nombre: 'PachiCalc', privacidad: 'No pide permiso de internet ni ningún otro. Tus cuentas no salen del teléfono.' };
$('#bAj').innerHTML = ico('ajustes'); $('#bVolver').innerHTML = ico('atras');
function pintarModo() {
  const f = calc.modo === 'finanzas';
  $$('.modos button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.m === calc.modo));
  $('#calc').hidden = f; $('#fin').hidden = !f; $('#bOjo').hidden = !f || !fin;
  if (f) { $('#bOjo').innerHTML = ico(fin && fin.oculto ? 'ojoNo' : 'ojo'); $('#bOjo').setAttribute('aria-label', fin && fin.oculto ? 'Mostrar cantidades' : 'Ocultar cantidades'); pintarFin(); } else pintarTeclas();
}
$$('.modos button').forEach((b) => b.onclick = () => { calc.modo = b.dataset.m; guardarCalc(); pintarModo(); });
$('#bOjo').onclick = () => { fin.oculto = !fin.oculto; guardarFin(); pintarModo(); };
const verOpciones = () => opciones($('#opcCaja'), APP, opcionesFin);
function abrirOpc(si) { $('#opc').hidden = !si; $('#principal').hidden = si; if (si) { verOpciones(); $('#opcCaja').scrollTop = 0; } else pintarModo(); }
$('#bAj').onclick = () => abrirOpc(true); $('#bVolver').onclick = () => abrirOpc(false);
oyentes.estilo = () => { if (!$('#opc').hidden) verOpciones(); };
window.atras = () => { if (hojas.length) { hojas[hojas.length - 1].cerrar(); return true; } if (!$('#opc').hidden) { abrirOpc(false); return true; } return false; };
pintarModo(); previo();
