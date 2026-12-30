'use strict';
// Motor de cálculo: lee la expresión por partes, nunca ejecuta texto como código.
const Motor = (() => {
  const PI2 = { 'π': Math.PI, e: Math.E };
  class Falla extends Error {}
  const limpio = (v) => { if (!Number.isFinite(v)) throw new Falla('Resultado fuera de rango'); return Math.abs(v) < 1e-300 ? 0 : v; };
  const redondo = (v) => Number(v.toPrecision(14));
  function evaluar(txt, grados = true, ans = 0) {
    const t = []; const re = /\s*(\d[\d,]*\.?\d*(?:E[+\-−]?\d+)?|\.\d+(?:E[+\-−]?\d+)?|sin⁻¹|cos⁻¹|tan⁻¹|sin|cos|tan|log|ln|Ans|π|e|[+\-−×÷*\/^²!%()√])/y;
    const s = txt.trim(); let i = 0;
    while (i < s.length) { re.lastIndex = i; const m = re.exec(s); if (!m) throw new Falla('No entiendo «' + s.slice(i, i + 5) + '»'); t.push(m[1]); i = re.lastIndex; }
    if (!t.length) throw new Falla('');
    let p = 0; const ve = () => t[p], es = (...x) => x.includes(t[p]);
    const ang = (x) => grados ? x * Math.PI / 180 : x, inv = (x) => grados ? x * 180 / Math.PI : x;
    const trig = (f, x) => {
      if (grados) { const g = ((x % 360) + 360) % 360; if (g % 90 === 0) { const k = g / 90; if (f === 'sin') return [0, 1, 0, -1][k]; if (f === 'cos') return [1, 0, -1, 0][k]; if (k % 2) throw new Falla('La tangente no existe ahí'); return 0; } }
      const r = Math[f](ang(x)); if (Math.abs(r) < 1e-15) return 0; if (f === 'tan' && Math.abs(r) > 1e15) throw new Falla('La tangente no existe ahí'); return r;
    };
    const FN = {
      sin: (x) => trig('sin', x), cos: (x) => trig('cos', x), tan: (x) => trig('tan', x),
      'sin⁻¹': (x) => { if (Math.abs(x) > 1) throw new Falla('Debe estar entre −1 y 1'); return inv(Math.asin(x)); },
      'cos⁻¹': (x) => { if (Math.abs(x) > 1) throw new Falla('Debe estar entre −1 y 1'); return inv(Math.acos(x)); },
      'tan⁻¹': (x) => inv(Math.atan(x)),
      log: (x) => { if (x <= 0) throw new Falla('El logaritmo pide un número mayor que 0'); return Math.log10(x); },
      ln: (x) => { if (x <= 0) throw new Falla('El logaritmo pide un número mayor que 0'); return Math.log(x); }
    };
    const raiz = (x) => { if (x < 0) throw new Falla('Raíz de un número negativo'); return Math.sqrt(x); };
    let hondo = 0;
    function suma() {
      if (++hondo > 200) throw new Falla('Demasiados paréntesis');
      let [a, pa] = mult();
      if (pa) a /= 100;
      while (es('+', '-', '−')) { const o = t[p++]; let [b, pb] = mult(); if (pb) b = a * b / 100; a = limpio(redondoSuma(a, o === '+' ? b : -b)); }
      hondo--; return a;
    }
    // Al restar números parecidos sobran cifras falsas; se recortan a la precisión real de los datos.
    function redondoSuma(a, b) {
      const r = a + b, m = Math.max(Math.abs(a), Math.abs(b)); if (!m || !Number.isFinite(r)) return r;
      const d = 14 - Math.floor(Math.log10(m)); return d < 0 || d > 100 ? r : Number(r.toFixed(d));
    }
    function mult() {
      let [a, pa] = signo();
      while (p < t.length && !es('+', '-', '−', ')', '%', '!', '^', '²')) {
        let o = '×'; if (es('×', '÷', '*', '/')) o = t[p++]; else if (/^[\d.]/.test(ve()) && /[\d.]$/.test(t[p - 1])) throw new Falla('Revisa la operación');
        let [b, pb] = signo(); if (pa) { a /= 100; pa = false; } if (pb) b /= 100;
        if (o === '÷' || o === '/') { if (b === 0) throw new Falla('No se puede dividir entre 0'); a = a / b; } else a = a * b;
        a = limpio(a);
      }
      return [a, pa];
    }
    function signo() {
      if (es('-', '−')) { p++; const [v, q] = signo(); return [-v, q]; }
      if (es('+')) { p++; return signo(); }
      return potencia();
    }
    function potencia() {
      const [b, q] = despues();
      if (es('^')) { p++; const [x, qx] = signo(); const r = Math.pow(q ? b / 100 : b, qx ? x / 100 : x); if (Number.isNaN(r)) throw new Falla('Esa potencia no es un número real'); return [limpio(r), false]; }
      return [b, q];
    }
    function despues() {
      let v = base(), q = false;
      while (es('!', '%', '²')) {
        const o = t[p++]; if (q) { v /= 100; q = false; }
        if (o === '²') v = limpio(v * v);
        else if (o === '%') q = true;
        else { if (v < 0 || v % 1 || v > 170) throw new Falla('El factorial pide un entero de 0 a 170'); let r = 1; for (let k = 2; k <= v; k++) r *= k; v = r; }
      }
      return [v, q];
    }
    function base() {
      const x = t[p++];
      if (x === undefined) throw new Falla('');
      if (/^[\d.]/.test(x)) return limpio(Number(x.replace(/,/g, '').replace('−', '-')));
      if (x in PI2) return PI2[x];
      if (x === 'Ans') return ans;
      if (x === '(') { const v = suma(); if (es(')')) p++; else if (p < t.length) throw new Falla('Revisa los paréntesis'); return v; }
      if (x === '√') return raiz(base());
      if (FN[x]) { if (!es('(')) return limpio(FN[x](base())); p++; const v = suma(); if (es(')')) p++; return limpio(FN[x](v)); }
      throw new Falla('Revisa la operación');
    }
    const r = suma(); if (p < t.length) throw new Falla('Revisa la operación');
    return Number(redondo(r).toPrecision(13)) || 0;
  }
  function formato(v) {
    const a = Math.abs(v);
    if (a !== 0 && (a >= 1e15 || a < 1e-9)) { const [m, x] = v.toExponential(9).split('e'); return (String(Number(m)) + 'E' + Number(x)).replace(/-/g, '−'); }
    let s = Number(v.toPrecision(13)).toFixed(12).replace(/\.?0+$/, ''); if (a < 1e-3 && a) s = Number(v.toPrecision(10)).toFixed(18).replace(/\.?0+$/, '');
    const [n, d] = s.split('.'); return (n.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + (d ? '.' + d : '')).replace('-', '−');
  }
  return { evaluar, formato, Falla };
})();
if (typeof module !== 'undefined') module.exports = Motor;
