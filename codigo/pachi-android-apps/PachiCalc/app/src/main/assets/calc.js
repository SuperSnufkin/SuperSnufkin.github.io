'use strict';
const CB = ['C', '( )', '%', '÷', '7', '8', '9', '×', '4', '5', '6', '−', '1', '2', '3', '+', '0', '.', '⌫', '='];
const CC = ['sin', 'cos', 'tan', '(', ')', '√', 'xʸ', 'log', 'ln', 'π', '7', '8', '9', '⌫', 'C', '4', '5', '6', '×', '÷', '1', '2', '3', '+', '−', '0', '.', '±', '%', '='];
const SEG = { sin: 'sin⁻¹', cos: 'cos⁻¹', tan: 'tan⁻¹', '√': 'x²', 'xʸ': 'x!', log: '10ˣ', ln: 'eˣ', 'π': 'e' };
const VOZ = { '⌫': 'Borrar', C: 'Limpiar', '÷': 'entre', '×': 'por', '−': 'menos', '+': 'más', '=': 'igual', '√': 'raíz cuadrada', 'xʸ': 'potencia', '±': 'cambiar signo', '( )': 'paréntesis', 'x²': 'al cuadrado', 'x!': 'factorial', '.': 'punto', '%': 'por ciento', 'π': 'pi' };
const calc = Object.assign({ modo: 'basica', grados: true, ans: 0, hist: [] }, leer('calc') || {});
let segunda = false, hecho = false, ultimo = '';
const guardarCalc = () => escribir('calc', calc);
const ex = $('#expr'), res = $('#res');

function pintarTeclas() {
  const cien = calc.modo === 'cientifica', c = $('#teclas');
  c.className = 'teclas crudo' + (cien ? ' cien' : ''); c.style.gridTemplateColumns = `repeat(${cien ? 5 : 4},minmax(0,1fr))`;
  c.innerHTML = (cien ? CC : CB).map((k) => { const v = segunda && cien && SEG[k] || k, num = /^[\d.]$/.test(k); return `<button data-k="${v}" aria-label="${VOZ[v] || v}" class="${k === '=' ? 'ig' : num ? '' : 'f'}${v.length > 1 ? ' t' : ''}">${v}</button>`; }).join('');
  $('#b2a').hidden = $('#bAng').hidden = !cien; $('#b2a').setAttribute('aria-pressed', segunda); $('#bAng').textContent = calc.grados ? 'grados' : 'radianes';
}
function poner(s) { // inserta donde está el cursor
  const a = ex.selectionStart, b = ex.selectionEnd; ex.value = ex.value.slice(0, a) + s + ex.value.slice(b);
  ex.setSelectionRange(a + s.length, a + s.length);
}
function previo() {
  res.className = 'crudo previo';
  if (!ex.value.trim()) { res.textContent = '0'; return; }
  try { res.textContent = Motor.formato(Motor.evaluar(ex.value, calc.grados, calc.ans)); } catch (e) { res.textContent = ''; }
}
function tecla(k) {
  tic(); ex.focus({ preventScroll: true });
  if (k === '=') return igual();
  if (hecho) { // tras un resultado: un número empieza de nuevo; una operación sigue con él
    hecho = false;
    if (/^([\d.]|√|π|e|\(|\( \)|sin|cos|tan|log|ln|10ˣ|eˣ)/.test(k)) ex.value = ''; else if (k !== '⌫') ex.value = ultimo;
    ex.setSelectionRange(ex.value.length, ex.value.length);
  }
  const antes = ex.value.slice(0, ex.selectionStart);
  if (k === 'C') ex.value = '';
  else if (k === '⌫') {
    let a = ex.selectionStart; const b = ex.selectionEnd;
    if (a === b && a) { const m = /(?:sin⁻¹|cos⁻¹|tan⁻¹|sin|cos|tan|log|ln)\($|Ans$/.exec(antes); a -= m ? m[0].length : 1; }
    ex.value = ex.value.slice(0, a) + ex.value.slice(b); ex.setSelectionRange(a, a);
  } else if (k === '( )') { const n = (antes.match(/\(/g) || []).length - (antes.match(/\)/g) || []).length; poner(n > 0 && /[\d)%.πe!²]$/.test(antes) ? ')' : '('); }
  else if (k === '±') {
    const m = /(\(−)?(\d[\d,.]*(?:E[−+]?\d+)?)$/.exec(antes); let n;
    if (m) { n = antes.slice(0, m.index) + (m[1] ? m[2] : '(−' + m[2]); } else n = antes.endsWith('(−') ? antes.slice(0, -2) : antes + '(−';
    ex.value = n + ex.value.slice(ex.selectionEnd); ex.setSelectionRange(n.length, n.length);
  } else if (k === 'xʸ') poner('^'); else if (k === 'x²') poner('²'); else if (k === 'x!') poner('!'); else if (k === '10ˣ') poner('10^'); else if (k === 'eˣ') poner('e^');
  else if (/^(sin|cos|tan|log|ln)/.test(k)) poner(k + '('); else if (k === '√') poner('√');
  else if (/^[+×÷−]$/.test(k)) {
    if (!antes && k !== '−') { if (calc.hist.length) poner('Ans' + k); }
    else if (/[+×÷−]$/.test(antes) && !(k === '−' && /[×÷]$/.test(antes)) && ex.selectionStart === ex.selectionEnd) { const a = antes.replace(/[+×÷−]+$/, ''); if (a && !/[(^]$/.test(a)) { ex.value = a + k + ex.value.slice(ex.selectionStart); ex.setSelectionRange(a.length + 1, a.length + 1); } }
    else poner(k);
  } else if (k === '.') { const n = /[\d,.]*$/.exec(antes)[0]; if (!n.includes('.')) poner(n ? '.' : '0.'); }
  else poner(k);
  ex.scrollLeft = ex.selectionStart >= ex.value.length ? 1e6 : ex.scrollLeft; previo();
}
function igual() {
  if (!ex.value.trim()) return;
  try {
    const v = Motor.evaluar(ex.value, calc.grados, calc.ans), s = Motor.formato(v);
    calc.hist.unshift({ e: ex.value, r: s }); calc.hist.length = Math.min(calc.hist.length, 200); calc.ans = v; guardarCalc();
    res.className = 'crudo'; res.textContent = s; ultimo = s; hecho = true;
  } catch (e) { res.className = 'crudo falla'; res.textContent = e instanceof Motor.Falla ? (e.message || 'Falta terminar la operación') : 'Revisa la operación'; }
}
function historial() {
  const h = hoja(`<h2>Historial</h2>${calc.hist.length ? calc.hist.map((x, i) => `<button class="hist crudo" data-i="${i}"><small>${esc(x.e)}</small><b>${esc(x.r)}</b></button>`).join('') + '<div class="par"><button class="boton peligro" data-b>Borrar historial</button></div>' : '<p>Aquí aparecerán tus operaciones.</p>'}`);
  $$('[data-i]', h.v).forEach((b) => b.onclick = () => { if (hecho) { ex.value = ''; hecho = false; } const r = calc.hist[b.dataset.i].r; poner(r.startsWith('−') && ex.value ? '(' + r + ')' : r); h.cerrar(); previo(); });
  const b = $('[data-b]', h.v); if (b) b.onclick = () => { const v = calc.hist; calc.hist = []; guardarCalc(); h.cerrar(); pan('Historial borrado', 'Deshacer', () => { calc.hist = v; guardarCalc(); }); };
}
$('#teclas').onclick = (e) => { const b = e.target.closest('[data-k]'); if (b) tecla(b.dataset.k); };
$('#bHist').onclick = historial;
$('#bAng').onclick = () => { calc.grados = !calc.grados; guardarCalc(); pintarTeclas(); if (!hecho) previo(); };
$('#b2a').onclick = () => { segunda = !segunda; pintarTeclas(); };
// Copiar: tocar el resultado. Pegar u otro teclado: se limpian los caracteres que no sirven.
res.onclick = () => { if (res.textContent && !res.classList.contains('falla')) { const t = res.textContent.replace(/,/g, '').replace(/−/g, '-'); P ? P.copiar(t) : 0; pan('Resultado copiado'); } };
ex.oninput = () => { const c = ex.selectionStart; ex.value = ex.value.replace(/\*/g, '×').replace(/\//g, '÷').replace(/-/g, '−').replace(/[^\d.,E+−×÷^²!%()√πeA-Za-z⁻¹]/g, ''); ex.setSelectionRange(c, c); hecho = false; previo(); };
ex.onkeydown = (e) => { if (e.key === 'Enter' || e.key === '=') { e.preventDefault(); igual(); } else if (hecho && /^[\d.]$/.test(e.key)) { ex.value = ''; hecho = false; } };
