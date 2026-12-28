// Tu casa segura: la habitación se dibuja con lo que has comprado
const CASA = {
  procesador: ['Procesador', 250, 3, 'hydra y john van más rápido'],
  rele: ['Relé', 200, 3, 'Tardan más en rastrearte'],
  copias: ['Disco de copias', 200, 2, 'Pierdes menos créditos si te pillan, y ganas tiempo contra Cuervo'],
  monitor: ['Segundo monitor', 300, 1, 'Al buscar intrusos descartas la mitad de los sospechosos'],
  cafe: ['Cafetera', 120, 1, '10 segundos más en cada cuenta atrás'],
  gato: ['Bit, el gato', 150, 1, 'Celebra contigo cada caso. No sabe nada de redes'],
  neon: ['Luces de neón', 200, 1, 'Dos colores nuevos: violeta y rosa'],
};
function pintaCasa(cv, it, t = 0) {
  const g = cv.getContext('2d'), es = getComputedStyle(document.documentElement), c = k => es.getPropertyValue('--' + k).trim(), B = c('b'), G = c('g'), D = c('d'), T = c('t'), W = c('w'), n = k => it[k] || 0;
  const r = (x, y, w, h, k) => { g.fillStyle = k; g.fillRect(x, y, w, h); }, m = (x, y, w, h, k, f = '#000') => { r(x, y, w, h, k); r(x + 1, y + 1, w - 2, h - 2, f); };
  r(0, 0, 320, 150, '#000'); for (let x = 0; x < 320; x += 20) r(x, 0, 1, 112, T); r(0, 112, 320, 1, G); for (let i = 0; i < 6; i++) r(0, 114 + i * i * 1.3 + i * 2 | 0, 320, 1, T);
  // ventana con la ciudad y la antena del relé
  m(14, 14, 76, 56, G); [[18, 26], [27, 18], [37, 32], [50, 22], [60, 30], [72, 16]].forEach(([x, h], i) => { r(x, 69 - h, 9, h, T); for (let y = 0; y < h - 5; y += 5) for (const d of [2, 5]) if ((x * 7 + y * 3 + d + (t / 40 | 0) * i) % 5 < 2) r(x + d, 72 - h + y, 1, 2, B); }); r(51, 14, 1, 56, G); r(14, 41, 76, 1, G); r(78, 20, 6, 6, W); r(76, 18, 5, 6, '#000');
  for (let i = 0; i < n('rele'); i++) { const x = 98 + i * 13; r(x, 32, 1, 38, G); r(x - 4, 36, 9, 1, G); r(x - 3, 41, 7, 1, G); r(x - 1, 30, 3, 3, (t / 8 + i | 0) % 3 ? T : W); }
  // mesa y ordenador
  r(112, 92, 158, 4, G); r(118, 96, 4, 28, D); r(260, 96, 4, 28, D); m(150, 54, 52, 32, B); r(172, 86, 8, 4, G); r(164, 90, 24, 2, G); for (let i = 0; i < 6; i++) r(154, 59 + i * 4, 8 + (i * 13 + (t / 5 | 0) * 7) % 34, 1, i % 3 ? G : W); m(154, 95, 40, 3, D);
  if (n('monitor')) { m(208, 58, 42, 28, B); r(226, 86, 6, 4, G); r(218, 90, 22, 2, G); for (let x = 0; x < 34; x++) r(212 + x, 72 + Math.sin((x + t) * .45) * 7 * Math.sin(x * .13) | 0, 1, 1, W); }
  for (let i = 0; i < 1 + n('procesador'); i++) { const x = 122 + (i % 2) * 14, y = i < 2 ? 100 : 74; m(x, y, 12, i < 2 ? 22 : 17, G); r(x + 3, y + 3, 6, 1, D); r(x + 3, y + 6, 6, 1, D); r(x + 8, y + 10, 2, 2, (t / 4 + i * 3 | 0) % 4 ? B : T); }
  // estantería con discos
  m(278, 40, 36, 72, G); for (const y of [58, 76, 94]) r(278, y, 36, 1, G); for (let i = 0; i < 7; i++) r(281 + i * 4, 47 + i % 3, 3, 11 - i % 3, i % 2 ? D : T); for (let i = 0; i < n('copias'); i++) { m(281, 63 + i * 18, 30, 11, B); for (let k = 0; k < 4; k++) r(285 + k * 6, 68 + i * 18, 3, 2, (t / 3 + k + i | 0) % 4 ? G : W); }
  if (n('cafe')) { m(247, 76, 15, 16, W); r(250, 80, 9, 5, G); for (let i = 0; i < 3; i++) r(251 + i * 3 + Math.round(Math.sin(t / 6 + i)), 71 - (t / 4 + i * 2 | 0) % 6, 1, 2, D); }
  if (n('neon')) { g.font = '22px VT323,monospace'; g.fillStyle = B; g.shadowColor = B; g.shadowBlur = (t / 3 | 0) % 23 ? 8 : 0; g.fillText('NODO CERO', 164, 38); g.shadowBlur = 0; r(160, 44, 90, 1, B); }
  if (n('gato')) { const x = 40, y = 104, p = (t / 6 | 0) % 14 < 1; r(x, y, 26, 14, D); r(x + 20, y - 8, 14, 12, D); r(x + 20, y - 12, 4, 4, D); r(x + 30, y - 12, 4, 4, D); if (!p) { r(x + 23, y - 4, 2, 3, W); r(x + 29, y - 4, 2, 3, W); } for (let i = 0; i < 5; i++) r(x - 2 - i, y + 2 - i * 2 + Math.round(Math.sin(t / 7) * i * .6), 3, 3, D); for (const k of [2, 8, 16, 22]) r(x + k, y + 14, 3, 4, D); }
  // silla
  r(166, 104, 26, 4, D); r(168, 98, 22, 6, T); r(178, 108, 2, 14, D); r(168, 122, 22, 2, D);
}
