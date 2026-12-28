// Miku, tú y Cuervo: retratos dibujados por código, vistos a través de una señal de vídeo con interferencias
const MIKU = (() => {
  const W = 156, H = 180, K = 3, E = W * K / 208, cache = {}, T = { verde: [.1, 1, .22], ambar: [1, .68, .12], azul: [.36, .8, 1], violeta: [.72, .5, 1], rosa: [1, .45, .74] };
  function lienzo(fondo = true) {
    const c = document.createElement('canvas'); c.width = W * K; c.height = H * K; const g = c.getContext('2d', { willReadFrequently: true }); g.scale(E, E); g.lineJoin = g.lineCap = 'round'; const L = (v, a = 1) => `rgba(${v},${v},${v},${a})`;
    let sem = 7; const az = () => (sem = sem * 48271 % 2147483647) / 2147483647;
    const lin = (x0, y0, x1, y1, ...p) => { const q = g.createLinearGradient(x0, y0, x1, y1); p.forEach(([t, v, a]) => q.addColorStop(t, L(v, a ?? 1))); return q; }, rad = (x, y, r, ...p) => { const q = g.createRadialGradient(x, y, 0, x, y, r); p.forEach(([t, v, a]) => q.addColorStop(t, L(v, a ?? 1))); return q; };
    const f = (v, d) => { g.fillStyle = typeof v === 'number' ? L(v) : v; g.fill(d instanceof Path2D ? d : new Path2D(d)); }, s = (v, w, d) => { g.strokeStyle = typeof v === 'number' ? L(v) : v; g.lineWidth = w; g.stroke(new Path2D(d)); };
    const dentro = (d, h) => { g.save(); g.clip(new Path2D(d)); h(); g.restore(); };
    if (fondo) { f(lin(0, 0, 208, 240, [0, 34], [.55, 16], [1, 6]), 'M0 0H208V240H0Z'); f(rad(50, 70, 130, [0, 74, .7], [1, 0, 0]), 'M0 0H208V240H0Z'); }
    return { c, g, L, az, lin, rad, f, s, dentro };
  }
  // Hebras: líneas finas entre una raíz y una punta, para dar textura al pelo
  const hebras = (o, n, raiz, punta, claro, osc) => { for (let i = 0; i < n; i++) { const t = (i + o.az() * .8) / n, [a, b] = raiz(t), [x, y, cx, cy] = punta(t), v = o.az() < .45 ? claro : osc; o.s(o.L(v + o.az() * 30 | 0, .25 + o.az() * .5), .6 + o.az() * 1.1, `M${a} ${b}Q${cx} ${cy} ${x} ${y}`); } };
  function chica(ojos, boca, fondo) {
    const o = lienzo(fondo), { g, L, lin, rad, f, s, dentro, az } = o; g.translate(104, 210); g.rotate(-.05); g.translate(-104, -210);
    const mech = (d, x0, x1, a, b, n1, r, p, cl, os) => { f(lin(x0, 0, x1, 0, [0, a], [1, b]), d); dentro(d, () => hebras(o, n1, r, p, cl, os)); };
    const elip = (x, y, a, b) => { const e = new Path2D(); e.ellipse(x, y, a, b, 0, 0, 7); return e; };
    // ---- pelo de atrás
    mech('M104 26C58 24 36 56 38 98C38 140 32 176 10 222C36 236 60 230 74 210H134C148 230 172 236 198 222C176 176 170 140 170 98C172 56 150 24 104 26Z', 14, 194, 132, 40, 130, t => [44 + t * 120, 60], t => [8 + t * 192, 230, 26 + t * 156, 150], 176, 26);
    // ---- cuello y ropa
    f(lin(90, 0, 118, 0, [0, 214], [.6, 178], [1, 128]), 'M93 140H115V188L104 200L93 188Z'); f(L(60, .5), 'M93 151C98 164 110 164 115 153V160C110 173 98 173 93 164Z');
    f(lin(14, 0, 194, 0, [0, 118], [.5, 78], [1, 38]), 'M12 250C16 216 44 202 76 190H132C164 202 192 216 196 250Z'); f(lin(56, 0, 152, 0, [0, 158], [.5, 104], [1, 58]), 'M80 176C64 182 58 194 62 206C76 222 132 222 146 206C150 194 144 182 128 176C124 192 116 202 104 204C92 202 84 192 80 176Z'); s(22, 1.4, 'M80 176C84 192 92 202 104 204C116 202 124 192 128 176 M62 206C76 222 132 222 146 206'); s(235, 2.2, 'M92 212C90 224 91 234 89 244 M116 212C118 224 117 232 119 240'); f(235, 'M87.6 242h3v6h-3z M117.6 238h3v6h-3z');
    // ---- cara
    const cara = 'M63 94C62 118 67 132 79 144C89 154 98 161 104 161C110 161 119 154 129 144C141 132 146 118 145 94C142 58 66 58 63 94Z'; f(lin(62, 70, 148, 130, [0, 250], [.6, 240], [.85, 212], [1, 172]), cara);
    dentro(cara, () => { f(lin(0, 72, 0, 100, [0, 84, .6], [1, 84, 0]), 'M58 50H150V102H58Z'); f(L(90, .2), 'M136 86C138 108 134 128 120 143C114 150 110 155 106 162H152V86Z'); for (const x of [76, 132]) { f(rad(x, 136, 11, [0, 110, .5], [1, 110, 0]), `M${x - 13} 123h26v26h-26z`); s(L(100, .5), .9, `M${x - 4} 138l2.4-3.6 M${x} 138l2.4-3.6`); } });
    // ---- ojos
    for (const [x, k] of [[83, 1], [125, -1]]) {
      const X = v => x + k * v;
      if (ojos) {
        const al = `M${X(-13)} 116C${X(-12)} 102 ${X(6)} 97 ${X(12)} 110C${X(13)} 120 ${X(8)} 129 ${X(-1)} 129.5C${X(-9)} 129.5 ${X(-13)} 124 ${X(-13)} 116Z`; f(255, al);
        dentro(al, () => { f(L(70, .35), `M${x - 16} 95h32v11h-32z`); const ir = elip(x + .4, 115.5, 9.6, 13.2); f(lin(0, 103, 0, 129, [0, 14], [.4, 62], [.75, 150], [1, 225]), ir); g.strokeStyle = L(10); g.lineWidth = 1.4; g.stroke(ir); f(4, elip(x + .4, 114, 3.9, 6)); f(L(250, .7), elip(x + .4, 124, 5.6, 2.6)); });
        for (const [a, b, c, d] of [[-3.6, 108.6, 3.5, 4.2], [4.4, 120.6, 2, 2.2], [4.6, 109.8, 1.1, 1.3]]) f(255, elip(x + a, b, c, d));
        f(4, `M${X(-15.5)} 116C${X(-13)} 99.5 ${X(6)} 94.5 ${X(13)} 110C${X(6)} 100.6 ${X(-8)} 102.5 ${X(-12.4)} 116.5L${X(-15.5)} 118.5Z`); s(4, 1.5, `M${X(-14)} 112L${X(-18)} 108.6 M${X(-12.2)} 107.5L${X(-15.6)} 103`); s(L(80, .7), 1, `M${X(-8)} 129.8C${X(-4)} 131.4 ${X(3)} 131.2 ${X(6)} 129`);
      } else { s(4, 2.7, `M${X(-14)} 116C${X(-8)} 124 ${X(5)} 124 ${X(12)} 116.5`); s(4, 1.4, `M${X(-12.6)} 118L${X(-16.5)} 121 M${X(-8.6)} 121.4L${X(-11.8)} 125`); }
      s(L(70, .9), 1.6, `M${X(-12)} 91C${X(-6)} 86.4 ${X(4)} 87 ${X(10)} 90`);
    }
    s(L(120, .8), 1.1, 'M105 136L103.2 138.4');
    if (!boca) s(40, 1.6, 'M97 147.4C100.6 151.4 107.4 151.4 111 147.4'); else { const h = boca === 1 ? 4.6 : 8.2; f(34, `M96.5 147C100 146 108 146 111.5 147C110.6 ${148 + h} 97.4 ${148 + h} 96.5 147Z`); f(250, 'M98.4 147.2C102 146.6 106 146.6 109.6 147.2L108.6 149H99.4Z'); }
    // ---- mechones laterales y flequillo
    const lar = 214;
    mech(`M62 82C50 102 51 ${lar - 46} 49 ${lar - 26}C47 ${lar - 10} 43 ${lar - 4} 38 ${lar + 2}C52 ${lar} 60 ${lar - 14} 62 ${lar - 32}C65 130 62 108 72 88Z`, 40, 72, 206, 122, 20, t => [60 + t * 12, 84], t => [38 + t * 22, lar, 50 + t * 12, lar - 40], 232, 66); mech(`M146 82C158 102 157 ${lar - 46} 159 ${lar - 26}C161 ${lar - 10} 165 ${lar - 4} 170 ${lar + 2}C156 ${lar} 148 ${lar - 14} 146 ${lar - 32}C143 130 146 108 136 88Z`, 136, 168, 112, 70, 18, t => [136 + t * 12, 84], t => [148 + t * 22, lar, 146 + t * 12, lar - 40], 150, 34);
    const FL = ['M118 28C70 20 44 52 48 94C49 106 52 113 57 119C61 108 66 98 73 91C73 99 75 104 78 109C83 97 91 89 101 82C101 91 102 97 105 103C112 92 120 82 126 70C132 82 139 90 147 101C150 107 151 111 153 116C158 108 160 100 160 92C162 54 146 32 118 28Z', 'M57 119C61 108 66 98 73 91C80 76 92 64 108 54 M78 109C83 97 91 89 101 82C109 72 115 62 118 48 M105 103C112 92 120 82 126 70C126 60 124 50 121 42 M147 101C142 84 134 66 126 46'];
    const raya = 120; f(lin(48, 30, 162, 90, [0, 182], [.45, 134], [1, 72]), FL[0]);
    dentro(FL[0], () => { hebras(o, 90, t => [raya - 6 + t * 12, 28], t => [48 + t * 112, 113 - Math.sin(t * 3.14) * 16, 52 + t * 104, 46], 208, 52); g.globalCompositeOperation = 'lighter'; for (let i = 0; i < 46; i++) { const t = i / 45, x = 55 + t * 98, y = 70 - Math.sin(t * 3.14) * 15, h = (4 + az() * 8) * (.5 + Math.sin(t * 3.14) * .5), k = (t - .5) * 7; if (az() < .7) s(L(210, .16 + az() * .34), 1.5 + az() * 1.6, `M${x - k} ${y - h}Q${x} ${y} ${x + k} ${y + h}`); } g.globalCompositeOperation = 'source-over'; }); s(L(18, .8), 1.2, FL[1]); s(L(190, .9), 1.5, 'M101 29C97 21 101 15 110 15C106 18.6 106 23 108 29');
    // ---- gafas, por encima del pelo
    { const a = 22, b = 21, D = 21.6; s(L(30), 2.4, `M${104 - D - a} 113L52 109 M${104 + D + a} 113L156 109`); for (const x of [104 - D, 104 + D]) { const le = elip(x, 116, a, b); g.save(); g.clip(le); f(L(255, .1), le); g.globalCompositeOperation = 'lighter'; f(L(255, .24), `M${x - 16} 94h8l-15 42h-8z M${x - 3} 94h3.2l-15 42h-3.2z`); for (let i = 0; i < 11; i++) f(L(255, .4), `M${x + 6 + az() * 3} ${98 + i * 3.5}h${3 + az() * 9}v1.4h-12z`); g.restore(); g.strokeStyle = L(14); g.lineWidth = 3.6; g.stroke(le); g.strokeStyle = L(240); g.lineWidth = 1.2; g.beginPath(); g.ellipse(x - .3, 115.6, a, b, 0, 3, 5.5); g.stroke(); } s(14, 2.4, 'M101.6 112C103 110.4 105 110.4 106.4 112'); }
    // ---- cascos
    const gr = 1.25; s(lin(42, 0, 166, 0, [0, 250], [.5, 216], [1, 124]), 5 * gr, 'M48 104C38 54 66 22 104 22C142 22 170 54 160 104'); s(L(50, .9), 1, 'M52.4 98C46 56 70 26.4 104 26.4C138 26.4 162 56 155.6 98');
    for (const [x, b] of [[47, 1], [161, .62]]) { f(L(214 * b | 0), elip(x, 114, 10.5 * gr, 16 * gr)); f(18, elip(x, 114, 7 * gr, 11.6 * gr)); g.strokeStyle = L(255); g.lineWidth = 2; g.stroke(elip(x, 114, 4.6 * gr, 8.4 * gr)); }
    s(240, 2, 'M51 130C54 146 68 154.6 83 155'); f(255, 'M81 151.8h9v6.4h-9z');
    // ---- píxeles que se desprenden
    const px = [30, 176, 50]; for (let i = 0; i < px[0]; i++) { const l = i % 2 ? 1 : -1, y = px[1] + az() * px[2], d = 72 + (y - px[1]) * .36 + az() * 26, z = 2 + az() * 3.2; f(L(l < 0 ? 235 : 160, .3 + az() * .6), `M${104 + l * d} ${y}h${z}v${z}h-${z}z`); }
    return o.c;
  }

  function cuervo() { // emblema de Cuervo: la cabeza de perfil, a contraluz
    const { c, g, L, lin, rad, f, s, dentro, az } = lienzo(); f(rad(96, 104, 128, [0, 190, .8], [.6, 70, .5], [1, 0, 0]), 'M0 0H208V240H0Z');
    const cab = 'M208 250H40C52 214 66 196 70 172C58 158 54 142 56 126L6 138C14 118 34 104 60 98C68 68 96 48 128 52C168 56 190 92 192 140C194 184 204 214 208 250Z'; f(lin(40, 40, 190, 220, [0, 40], [.5, 12], [1, 4]), cab);
    dentro(cab, () => { for (let i = 0; i < 120; i++) { const x = 70 + az() * 130, y = 70 + az() * 170; s(L(60 + az() * 90 | 0, .2 + az() * .35), 1 + az() * 1.6, `M${x} ${y}q${8 + az() * 8} ${12 + az() * 10} ${4 + az() * 8} ${26 + az() * 18}`); } });
    f(lin(6, 110, 70, 130, [0, 150], [1, 50]), 'M6 138C14 118 34 104 60 98C64 108 62 118 56 126Z'); s(6, 2, 'M8 137C24 128 42 122 58 120'); s(L(220, .8), 1.8, 'M60 98C68 68 96 48 128 52C156 55 176 76 186 106 M6 138C14 118 34 104 60 98');
    g.fillStyle = L(255); g.beginPath(); g.arc(92, 96, 9, 0, 7); g.fill(); g.fillStyle = L(0); g.beginPath(); g.ellipse(91, 96, 2.6, 7, 0, 0, 7); g.fill(); s(4, 4, 'M76 84L104 86'); return c;
  }
  function tu(fondo) {
    const o = lienzo(fondo), { g, L, lin, rad, f, s, dentro } = o; g.translate(208, 0); g.scale(-1, 1); // mira hacia Miku, con la luz a su lado
    f(lin(30, 0, 180, 0, [0, 104], [.5, 52], [1, 24]), 'M0 250C6 212 26 196 58 182L104 200L150 182C182 196 202 212 208 250Z'); s(L(120, .8), 1.6, 'M152 183C182 196 200 212 206 246'); s(L(200, .6), 1.4, 'M56 183C28 196 10 212 3 246'); s(10, 1.6, 'M40 206C36 220 34 230 34 242 M168 206C172 220 174 230 174 242'); f(lin(84, 0, 126, 0, [0, 120], [1, 26]), 'M84 140H124V196H84Z');
    // cabeza con pelo corto y revuelto
    const cara = 'M66 80C64 112 68 134 80 150C90 162 98 167 104 167C112 167 120 162 128 150C140 134 144 112 142 80C138 46 70 46 66 80Z'; f(lin(62, 60, 148, 130, [0, 228], [.34, 180], [.62, 104], [1, 50]), cara); dentro(cara, () => { f(lin(0, 58, 0, 96, [0, 6, .85], [1, 6, 0]), 'M60 40H150V100H60Z'); f(L(8, .5), 'M108 70C112 96 114 120 108 132L114 168H150V60Z'); f(L(20, .35), 'M70 128L88 146L84 154L74 142Z'); s(L(255, .5), 1.8, 'M67 100C68 122 72 136 82 150'); f(L(30, .7), 'M105 116L111 134L103 135.5Z'); });
    f(lin(58, 0, 70, 0, [0, 190], [1, 110]), 'M67 98C58 94 56 104 59 114C61 124 66 128 70 124Z');
    const pelo = 'M60 104C52 84 52 62 60 50L50 48C58 40 66 36 72 32L66 22C80 24 88 22 94 20L96 10C106 16 114 18 120 22L132 16C134 24 140 30 146 36L158 38C154 46 156 58 156 66L162 72C158 84 152 94 148 104C146 94 144 86 138 80C134 86 128 88 122 88C122 82 120 78 118 74C112 84 102 90 92 92C94 86 94 82 94 78C86 86 78 90 70 92C66 96 62 98 60 104Z'; f(lin(50, 30, 160, 90, [0, 132], [.45, 64], [1, 26]), pelo); dentro(pelo, () => { hebras(o, 60, t => [104 + t * 10, 34], t => [50 + t * 56, 106 - t * 16, 56 + t * 44, 44], 156, 8); hebras(o, 34, t => [108 + t * 10, 32], t => [116 + t * 44, 90 + t * 14, 130 + t * 24, 44], 50, 2); }); s(L(200, .6), 1.2, 'M56 62C58 52 64 44 74 38 M72 32C78 28 86 26 94 24');
    // visor encendido
    const vis = 'M60 97L104 101L148 97L146 116C134 122 118 122 108 115H100C90 122 74 122 63 116Z'; f(12, vis); dentro(vis, () => { f(lin(60, 0, 148, 0, [0, 250], [.35, 190], [.7, 130], [1, 90]), 'M56 99.5L104 103.5L150 99.5V114H56Z'); f(L(255, .85), 'M70 98L82 98L74 122L62 122Z'); f(L(255, .4), 'M86 98L90 98L82 122L78 122Z'); f(L(0, .55), 'M56 104h96v1.4h-96z M56 108h96v1.4h-96z M56 112h96v1.4h-96z'); }); s(L(235, .9), 1.3, 'M60 97L104 101L148 97'); g.globalCompositeOperation = 'lighter'; f(rad(84, 108, 44, [0, 90, .5], [1, 0, 0]), 'M36 60H150V156H36Z'); g.globalCompositeOperation = 'source-over';
    // cuello alto que tapa la boca
    const cu = 'M56 130C72 145 90 151 104 151C118 151 136 145 152 130L162 192L104 222L46 192Z'; f(lin(48, 0, 160, 0, [0, 156], [.35, 92], [.62, 50], [1, 28]), cu); s(L(235, .85), 1.8, 'M56.5 131C72 145.5 90 151.5 104 151.5'); s(L(130, .8), 1.4, 'M104 151.5C118 151.5 136 145.5 151.5 131'); s(L(110, .8), 1.4, 'M152 132L161 190 M143 78C145 96 144 108 142 120 M146 37L156 40C154 48 156 58 156 66L161 73C158 84 153 92 149 102'); s(6, 1.6, 'M104 151V214 M72 160C82 166 92 168 100 168 M66 178C78 186 90 188 100 188'); for (let y = 154; y < 210; y += 5) f(110, `M102.5 ${y}h3v2h-3z`);
    s(200, 2.4, 'M61 116C62 134 72 142 84 143'); f(210, 'M55 96Q62 93 66 98V118Q60 122 55 117Z'); f(20, 'M58 101h5v12h-5z'); f(180, 'M150 222l22-8 2 5-22 8z');
    return o.c;
  }
  const baja = a => { const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d', { willReadFrequently: true }); g.imageSmoothingQuality = 'high'; g.drawImage(a, 0, 0, W, H); return g.getImageData(0, 0, W, H).data; };
  function luz(ojos, boca) { // retrato en 14 tonos de gris
    const id = ojos + '' + boca; if (cache[id]) return cache[id]; const d = baja(ojos < 0 ? tu() : ojos > 1 ? cuervo() : chica(ojos, boca)), v = new Float32Array(W * H); for (let i = 0; i < v.length; i++) v[i] = Math.round((d[i * 4] / 255) ** .8 * 13) / 13; return cache[id] = v;
  }
  function sombra(ojos) { // modo anónimo: solo la silueta, a contraluz
    const id = 's' + (ojos < 0); if (cache[id]) return cache[id]; const d = baja(ojos < 0 ? tu(false) : chica(1, 0, false)), v = new Float32Array(W * H), m = (x, y) => x < 0 || x >= W || y >= H ? 1 : y < 0 ? 0 : d[(y * W + x) * 4 + 3] / 255;
    const br = document.createElement('canvas'); br.width = W; br.height = H; const g = br.getContext('2d'); // en la sombra solo brillan las gafas y los cascos
    if (ojos >= 0) { const e = W / 208; g.scale(e, e); g.translate(104, 210); g.rotate(-.05); g.translate(-104, -210); g.strokeStyle = '#fff'; g.lineWidth = 3; for (const x of [82.4, 125.6]) { g.beginPath(); g.ellipse(x, 116, 22, 21, 0, 3.3, 5.2); g.stroke(); g.beginPath(); g.moveTo(x - 9, 128); g.lineTo(x - 1, 106); g.stroke(); } g.lineWidth = 2.4; g.beginPath(); g.moveTo(47, 98); g.bezierCurveTo(38, 52, 66, 22, 104, 22); g.bezierCurveTo(142, 22, 170, 52, 161, 98); g.stroke(); g.lineWidth = 5; for (const x of [47, 161]) { g.beginPath(); g.ellipse(x, 114, 8, 13, 0, 0, 7); g.stroke(); } g.lineWidth = 1.6; g.globalAlpha = .45; for (let i = 0; i < 9; i++) for (const k of [-1, 1]) { g.beginPath(); g.moveTo(104 + k * (46 + i * 2.4), 134); g.quadraticCurveTo(104 + k * (50 + i * 4), 176, 104 + k * (50 + i * 5.4), 208 + i % 3 * 6); g.stroke(); } for (let i = 0; i < 7; i++) { g.beginPath(); g.moveTo(116, 36); g.quadraticCurveTo(84 + i * 9, 56, 62 + i * 14, 94 - i % 2 * 8); g.stroke(); } g.lineWidth = 3; g.globalAlpha = .5; g.beginPath(); g.moveTo(51, 130); g.quadraticCurveTo(56, 154, 86, 155); g.stroke(); } const bd = g.getImageData(0, 0, W, H).data;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const a = m(x, y), k = Math.hypot((x - W / 2) / W, (y - H * .42) / H), fondo = Math.max(.07, .62 - k * .95), borde = Math.max(0, a - Math.min(m(x - 2, y), m(x + 2, y), m(x, y - 2))); v[y * W + x] = Math.round((fondo * (1 - a) + a * .035 + borde * .55 + bd[(y * W + x) * 4 + 3] / 255 * .7) * 13) / 13; } return cache[id] = v;
  }
  // t: tiempo en segundos; f: fuerza de la interferencia, de 0 (limpia) a 1 (casi perdida)
  function pinta(cv, ojos, boca, tono, t = 0, f = .12, anon = false, virus = false) {
    const v = anon && ojos < 2 ? sombra(ojos) : luz(ojos, boca), g = cv.getContext('2d'), m = g.createImageData(W, H), d = m.data, c = T[tono] || T.verde, R = Math.random, banda = (t * 46) % (H + 60) - 30, salto = f > .5 && R() < f * .5 ? (R() * H | 0) : 0; let rot = 0, dx = 0; const neg = virus && R() < .5 ? R() * H | 0 : -99, alto = 6 + R() * 30, col = 1 + (R() * 5 | 0);
    for (let y = 0; y < H; y++) {
      if (rot-- <= 0) { rot = 2 + R() * 14; dx = R() < f * .75 ? (R() - .5) * 90 * f * f + (R() - .5) * 5 : 0; }
      const eb = Math.max(0, 1 - Math.abs(y - banda) / 13), des = Math.round(dx + Math.sin(y * .11 + t * 7) * (.35 + 5 * f * f) + eb * (2 + 8 * f)), sy = (y + salto) % H * W, raya = y % 3 === 2 ? .56 : 1, perd = R() < f * f * .16;
      for (let x = 0; x < W; x++) {
        let sx = x - des; const p = sx >= 0 && sx < W ? v[sy + sx] : 0, q = sx - 5 >= 0 && sx - 5 < W ? v[sy + sx - 5] : 0; let l = p * .9 + q * (.1 + .25 * f) + (R() - .5) * (.07 + .75 * f) + eb * .13; if (y > neg && y < neg + alto) l = .75 - l + ((x / 6 | 0) * col + (y / 6 | 0)) % 5 * .05; if (perd) l = R() * .9; l = Math.max(0, Math.min(1, l * 1.06)) * raya; const w = Math.max(0, l - .62) * 1.35, i = (y * W + x) * 4, e = .035 + l;
        d[i] = 255 * Math.min(1, c[0] * e + w); d[i + 1] = 255 * Math.min(1, c[1] * e + w * .6); d[i + 2] = 255 * Math.min(1, c[2] * e + w); d[i + 3] = 255;
      }
    }
    g.putImageData(m, 0, 0);
  }
  return { W, H, pinta };
})();
