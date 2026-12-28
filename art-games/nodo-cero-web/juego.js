// Motor de la terminal. No hace ninguna conexión real: todo ocurre dentro de casos.js
{
const $ = i => document.getElementById(i), out = $('out'), inp = $('in'), KEY = 'nodocero.v1', HOME = '/home/tu';
const nuevo = () => ({ cr: 100, mail: [], creds: {}, know: [], items: {}, fl: {}, learn: [], dl: {}, hechos: 0, final: null, pin: {}, seed: Math.floor(Math.random() * 1e6) + 1, color: 'verde', snd: true, mus: true, pista: {}, vis: [], guia: 0, alias: '', caidas: 0, llam: '', perdida: '', img: 'anon', dif: 'normal' });
let S = nuevo(); try { S = { ...S, ...JSON.parse(localStorage.getItem(KEY) || '{}') }; } catch {}
const guardar = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch {} };
// Dificultad: cuánto duran las cuentas atrás y cuánto se cobra
const DIF = { tranquila: ['Tranquila', 2, 1, 'El doble de tiempo y sin multas'], normal: ['Normal', 1, 1, 'Como está pensado el juego'], experta: ['Experta', .6, 1.25, 'Mucho menos tiempo, pero cobras un 25 % más'] }, ritmo = () => DIF[S.dif]?.[1] || 1, paga = c => Math.round(c.pay * (DIF[S.dif]?.[2] || 1));
let sesion = [], cwd = HOME, busy = false, stop = false, ask = null, hist = [], hi = 0, rastro = null, rapido = false, saltar = false, pines = {}, duelo = null, virus = null;
// Lo que aporta la casa segura
const extra = () => S.items.cafe ? 10 : 0, multa = () => { const m = S.dif === 'tranquila' ? 0 : Math.min(S.cr, [50, 25, 0][S.items.copias || 0]); S.cr -= m; return m; };
const casos = {}, caso = k => casos[k] ??= k[0] === 'g' ? contrato(parseInt(k.slice(1)), k.endsWith('j')) : [...CASOS, ...Object.values(HIST)].find(c => c.id === k);
const hosts = () => Object.assign({}, HOSTS, ...S.mail.filter(m => m.k[0] === 'g').map(m => caso(m.k).host));
const act = () => sesion.at(-1), rango = () => ['Aprendiz', 'Ayudante', 'Analista', 'Auditor', 'Especialista', 'Leyenda'][Math.min(5, Math.floor(S.hechos / 3))];
const espera = ms => rapido ? Promise.resolve() : new Promise(r => setTimeout(r, saltar ? 0 : ms)), limpio = t => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

// ---------- Sonido ----------
// Todo sintetizado: teclado mecánico, disco duro, módem y avisos
let ac, mg, ruido, prox = 0, paso = 0;
function audio() { if (ac) { if (ac.state === 'suspended' && !document.hidden) ac.resume(); return; } try { ac = new (window.AudioContext || window.webkitAudioContext)(); mg = ac.createGain(); mg.gain.value = 0; mg.connect(ac.destination); ruido = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const d = ruido.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } catch {} }
let bus = null; const sal = () => bus || ac.destination;
function bip(f, d = .06, v = .04, t = 'square', a = 0, f2 = 0) { if (!ac || !S.snd) return; const o = ac.createOscillator(), g = ac.createGain(), s = ac.currentTime + a; o.type = t; o.frequency.setValueAtTime(f, s); if (f2) o.frequency.exponentialRampToValueAtTime(f2, s + d); g.gain.setValueAtTime(v, s); g.gain.exponentialRampToValueAtTime(.0005, s + d); o.connect(g).connect(sal()); o.start(s); o.stop(s + d); }
function golpe(f, d, v, q = 1.2, a = 0) { if (!ac || !S.snd) return; const s = ac.createBufferSource(), g = ac.createGain(), b = ac.createBiquadFilter(), t = ac.currentTime + a; s.buffer = ruido; s.loop = true; b.type = 'bandpass'; b.frequency.value = f; b.Q.value = q; g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(.0005, t + d); s.connect(b).connect(g).connect(sal()); s.start(t, Math.random() * .8); s.stop(t + d); }
// Tono y ruido de volumen constante, como los de una línea de teléfono
const meseta = (g, t, d, v) => { g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + .008); g.gain.setValueAtTime(v, t + d - .01); g.gain.linearRampToValueAtTime(0, t + d); };
function tono(f, d, v, a = 0, t = 'sine', f2 = 0) { if (!ac || !S.snd) return; const o = ac.createOscillator(), g = ac.createGain(), s = ac.currentTime + a; o.type = t; o.frequency.setValueAtTime(f, s); if (f2) o.frequency.linearRampToValueAtTime(f2, s + d); meseta(g, s, d, v); o.connect(g).connect(sal()); o.start(s); o.stop(s + d); }
function soplo(lo, hi, d, v, a = 0) { if (!ac || !S.snd) return; const s = ac.createBufferSource(), g = ac.createGain(), h = ac.createBiquadFilter(), l = ac.createBiquadFilter(), t = ac.currentTime + a; s.buffer = ruido; s.loop = true; h.type = 'highpass'; h.frequency.value = lo; l.type = 'lowpass'; l.frequency.value = hi; meseta(g, t, d, v); s.connect(h).connect(l).connect(g).connect(sal()); s.start(t); s.stop(t + d); }
// Los sonidos largos van por su propio canal para poder cortarlos
const canales = {}; function canal(k, f) { corta(k); if (!ac || !S.snd) return; bus = canales[k] = ac.createGain(); bus.connect(ac.destination); f(); bus = null; }
function corta(k) { const g = canales[k]; if (g) { g.gain.setTargetAtTime(0, ac.currentTime, .015); delete canales[k]; } }
// Una tecla son tres ruidos: el clic al bajar, el golpe contra el fondo y la tecla al volver
function tecla(grande, a = 0) { const r = .85 + Math.random() * .3; golpe(3600 * r, .018, .2, 1.5, a); golpe((grande ? 480 : 950) * r, grande ? .075 : .045, grande ? .5 : .34, 1, a + .006); bip((grande ? 95 : 150) * r, .05, .07, 'sine', a + .006); golpe(2600 * r, .014, .07, 1.5, a + .075 + Math.random() * .02); }
const son = {
  tecla: () => tecla(), enter: () => tecla(true), dato: () => bip(1700 + Math.random() * 900, .012, .012), linea: () => golpe(5200, .01, .035, 2), disco: () => { for (let i = 0; i < 3; i++) if (Math.random() < .7) golpe(700 + Math.random() * 900, .02, .13, 5, i * .028); },
  ok: () => { tono(888, .07, .05, 0, 'square'); tono(666, .06, .04, .09, 'square'); tono(888, .16, .05, .17, 'square'); }, mal: () => { tono(334, .12, .05, 0, 'square'); tono(164, .3, .06, .14, 'square'); golpe(500, .4, .25, .8, .14); }, correo: () => { tono(1002, .07, .1, 0, 'square'); tono(1336, .1, .1, .09, 'square'); tono(1336, .1, .1, .24, 'square'); },
  // Sirena: sube de 290 a 408 Hz; con menos tiempo es más corta y aguda
  alarma: (p = 0) => canal('sirena', () => { const d = 2.1 - 1.3 * p, k = 1 + .45 * p; for (const [m, v] of [[1, .12], [2, .06], [5, .03]]) { tono(290 * k * m, d * .55, v, 0, 'sawtooth', 408 * k * m); tono(408 * k * m, d * .4, v, d * .55, 'sawtooth'); } }),
  // Módem corto: respuesta a 2100, portadora a 1800 con sus dos bandas y el ruido de los datos
  modem: () => canal('modem', () => { tono(2100, 1.1, .03); tono(1800, .52, .07, .94); tono(600, .3, .045, 1.16); tono(3000, .3, .045, 1.16); soplo(400, 3200, .5, .2, 1.46); }),
  // Módem completo: línea, marcación, llamada, negociación y 56 kbps
  modemLargo: () => canal('modem', () => {
    tono(350, 1, .04); tono(440, 1, .04); [[770, 1336], [770, 1336], [770, 1336], [941, 1336], [697, 1209], [770, 1209], [852, 1477]].forEach((p, i) => p.forEach(f => tono(f, .075, .05, 1.08 + i * .115))); golpe(300, .05, .3, 1, 1.95);
    tono(440, .8, .03, 2.15); tono(480, .8, .03, 2.15); golpe(900, .05, .35, 1, 3.2); for (let i = 0; i < 3; i++) tono(2100, .36, .045, 3.35 + i * .375); tono(1800, .45, .07, 4.5); tono(600, .3, .045, 4.65); tono(3000, .3, .045, 4.65);
    for (let i = 0; i < 9; i++) tono(i % 2 ? 2400 : 1200, .045, .05, 5 + i * .05, 'square'); tono(980, .25, .05, 5.5, 'sawtooth', 1180); tono(1650, .25, .05, 5.78, 'sawtooth', 1850); soplo(1100, 2300, .5, .3, 6.05); tono(150, .3, .12, 6.55, 'square'); tono(1800, .3, .05, 6.55); soplo(400, 3200, 1.3, .24, 6.85); tono(1050, 1.3, .012, 6.85, 'sawtooth', 1120);
  }), timbre: () => canal('timbre', () => { for (const a of [0, 1.1]) for (let i = 0; i < 20; i++) { tono(i % 2 ? 612 : 490, .04, .11, a + i * .04, 'square'); if (i % 2) tono(2450, .03, .03, a + i * .04, 'square'); } }),
  cuelga: () => { corta('modem'); golpe(900, .06, .3); tono(406, .16, .04, .1); tono(406, .16, .04, .36); }, codec: () => { tono(1900, .05, .03, 0, 'square'); tono(2400, .05, .03, .07, 'square'); tono(1900, .09, .03, .14, 'square'); soplo(800, 4000, .25, .05, .2); }, estatica: (v = .06, d = .22) => { soplo(900, 5000, d, v); golpe(2600, d * .7, v * 3, .6, .02); }, habla: (q, c = 0) => { // Miku habla con notas de una escala; cada letra tiene la suya
    if (q === 'cuervo') { tono(92 + c % 5 * 9, .07, .06, 0, 'sawtooth'); return golpe(500, .05, .08, 2); } const f = 523.25 * 2 ** ([0, 2, 4, 7, 9, 12, 14, 16][c % 8] / 12); if (q === 'mal') { tono(f * (.6 + Math.random() * .5), .07, .035, 0, 'square', f * .5); return golpe(2600, .04, .1, 1); } bip(f, .09, .05, 'triangle'); bip(f * 2, .05, .012, 'sine', .01); },
  miau: () => { tono(620, .16, .05, .5, 'triangle', 980); tono(980, .3, .05, .66, 'triangle', 540); }, grazna: () => { for (const a of [0, .3]) { tono(330, .2, .07, a, 'sawtooth', 210); golpe(1100, .2, .3, 2, a); } }, neon: () => { tono(120, .5, .04, 0, 'sawtooth'); golpe(4000, .05, .2, 2, .1); },
  arranque: () => { tono(650, .32, .05, 0, 'square'); golpe(300, 1.6, .1, .6, .2); bip(60, 2.2, .05, 'sawtooth', .2, 130); [2900, 3650, 820, 1240, 2750, 480, 1750, 900].forEach((f, i) => tono(f, .07, .018, .42 + i * .11, 'square')); tono(650, .3, .04, 1.35, 'square'); for (let i = 0; i < 16; i++) golpe(600 + Math.random() * 1200, .02, .13, 5, .7 + Math.random() * 1.7); },
};
function musica() {
  if (!ac || !mg) return; mg.gain.setTargetAtTime(S.mus && !document.hidden ? (canales.modem || canales.timbre ? .17 : .5) : 0, ac.currentTime, .3); if (!S.mus || ac.state !== 'running') return; if (prox < ac.currentTime) prox = ac.currentTime + .1;
  while (prox < ac.currentTime + .5) {
    const t = prox, tenso = rastro || duelo || virus, vel = tenso ? .16 : .3, ac4 = [[45, 52, 57, 60], [41, 48, 57, 60], [43, 50, 55, 59], [40, 47, 55, 59]][Math.floor(paso / 32) % 4], nota = (m, d, v, tp, at = .02) => { const o = ac.createOscillator(), g = ac.createGain(), f = ac.createBiquadFilter(); o.type = tp; o.frequency.value = 440 * 2 ** ((m - 69) / 12); f.type = 'lowpass'; f.frequency.value = tenso ? 1500 : 850; g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime(v, t + at); g.gain.exponentialRampToValueAtTime(.0001, t + d); o.connect(f).connect(g).connect(mg); o.start(t); o.stop(t + d + .05); };
    if (paso % 32 === 0) for (const m of ac4) nota(m, vel * 34, .035, 'sawtooth', 1.4);
    if (tenso ? paso % 2 === 0 : paso % 8 === 0) nota(ac4[0] - 12, tenso ? .2 : 1.6, .1, 'triangle');
    if (paso % 2 === 0 && Math.sin(paso * 12.9) > -.2) nota(ac4[(paso * 5 / 2 | 0) % 4] + 24, .5, .022, 'triangle');
    prox += vel; paso++;
  }
}
setInterval(musica, 200); document.addEventListener('visibilitychange', () => { if (document.hidden) ac?.suspend(); else audio(); });

// ---------- Pantalla ----------
function linea(t = '', c = '') { const d = document.createElement('div'); d.textContent = t; if (c) d.className = c; out.append(d); while (out.childElementCount > 500) out.firstChild.remove(); out.scrollTop = out.scrollHeight; return d; }
async function pon(t, c = '', ms = 22) { for (const l of String(t).split('\n')) { linea(l, c); if (ms && l) son.linea(); if (ms) await espera(ms); } }
const barra = (p, n = 20) => '█'.repeat(Math.round(p * n)) + '░'.repeat(n - Math.round(p * n));
const prompt = () => ask ? ask.t : (act() ? `${act().u}@${act().h}` : 'tu@nodo') + ':' + (cwd === HOME && !act() ? '~' : cwd) + '$';
function panel() {
  document.documentElement.dataset.c = S.color; $('ps').textContent = prompt(); const nu = S.mail.filter(m => !m.r).length, c = actual(), co = $('t-correo');
  $('ti').textContent = `=[ ${act() ? act().h : 'Nodo Cero'} ]=`; if (co) { co.textContent = 'Correo ' + nu; co.classList.toggle('nuevo', nu > 0); }
  $('s1').textContent = 'Encargos: ' + S.hechos; $('s2').textContent = 'Detenciones: ' + S.caidas; $('s3').textContent = `${S.alias || 'sin nombre'} · ${rango()} · ${S.cr} cr`; $('s4').textContent = 'Estado: ' + (act() ? 'en línea' : 'sin conexión'); $('s6').textContent = c ? `[${c.i + 1}] ${c.obj}` : nu ? 'Tienes un correo sin leer.' : 'Nada pendiente. Prueba: contratos';
  if (!rastro && !duelo && !virus) finRastro(); chips();
}
const actual = () => { for (let i = S.mail.length - 1; i >= 0; i--) if (!S.mail[i].ok && S.mail[i].r) return { ...caso(S.mail[i].k), i }; };

// ---------- Archivos ----------
function fs() {
  if (act()?.h === CEN) return { ...HOSTS[CEN].fs, '/miku/sumas.txt': Object.keys(MODULOS).map(k => `${huella(MODULOS[k])}  ${k}.mod`).join('\n'), ...Object.fromEntries((virus?.mal || []).map(k => [`/miku/${k}.mod`, MODULOS[k].slice(0, 12) + '#¬GRAZNIDO¬#\nolvidar(todo); olvidar(' + (S.alias || 'agente') + ');'])) };
  if (act()) return hosts()[act().h].fs; const f = { [HOME + '/leeme.txt']: 'TU EQUIPO\n\nmail    los encargos llegan por correo\nhelp    lista de comandos\nman     manual de cada comando\npista   si te atascas\n\nTodo lo que ves es un juego: ni los servidores ni las\nempresas existen. En la vida real, entrar sin permiso en\nequipos ajenos es delito. Con permiso, es una profesión.' };
  f[HOME + '/claves.txt'] = Object.entries(S.creds).map(([k, v]) => k + '   ' + v).join('\n') || '(aquí se guardan las claves que encuentres)'; f[HOME + '/apuntes.txt'] = S.learn.map(id => caso(id).learn.join('\n  ')).join('\n\n') || '(aquí se guarda lo que aprendes en cada caso)'; f[HOME + '/.bash_history'] = hist.join('\n');
  f[HOME + '/wordlists/basico.txt'] = '123456\nqwerty\ncontraseña\nfutbol\n... y 10 000 claves más, las más usadas del mundo'; if (S.items.diccionario) f[HOME + '/wordlists/grande.txt'] = 'abecedario\nabrelatas\nacuarela\n... y 900 000 claves más';
  for (const m of S.mail) for (const [n, t] of Object.entries(caso(m.k).files || {})) f[`${HOME}/adjuntos/${n}`] = t; for (const n in S.dl) f[`${HOME}/descargas/${n}`] = S.dl[n]; return f;
}
const ruta = p => { if (!p || p === '~') return act() ? cwd : HOME; if (p.startsWith('~/')) p = (act() ? '/home/' + act().u : HOME) + p.slice(1); const o = []; for (const s of (p[0] === '/' ? p : cwd + '/' + p).split('/')) if (s === '..') o.pop(); else if (s && s !== '.') o.push(s); return '/' + o.join('/'); };
const esDir = d => d === '/' || Object.keys(fs()).some(f => f.startsWith(d + '/'));
const lista = d => { const b = d === '/' ? '/' : d + '/', s = new Set(); for (const f in fs()) if (f.startsWith(b)) { const r = f.slice(b.length).split('/'); s.add(r[0] + (r.length > 1 ? '/' : '')); } return [...s].sort(); };
const lee = p => { const r = ruta(p), f = fs(); if (r in f) return f[r]; const alt = Object.keys(f).find(k => k.toLowerCase() === r.toLowerCase()); if (alt) return f[alt]; if (!p) throw 'Falta el nombre del archivo.'; throw esDir(r) ? `${p}: es una carpeta. Usa: ls ${p}` : `${p}: no existe el archivo o la carpeta`; };
const inicioDe = (h, u) => { if (h === CEN) return '/miku'; const f = Object.keys(hosts()[h].fs); return f.some(k => k.startsWith(`/home/${u}/`)) ? '/home/' + u : '/'; };

// ---------- Red ----------
const dominio = t => (t || '').replace(/^https?:\/\//, '').replace(/^.*@/, '').split('/')[0].toLowerCase();
function host(t) {
  const d = dominio(t), H = hosts(); if (!d) throw 'Falta el equipo. Ejemplo: nmap practicas.faro.nodo'; const n = H[d] ? d : Object.keys(H).find(k => H[k].ip === d); if (!n) throw `No encuentro ${d}. Revisa cómo está escrito.`;
  if (H[n].via && act()?.h !== H[n].via && act()?.h !== n) throw `${d} está en una red interna: solo se llega desde dentro.`; conoce(n); return [n, H[n]];
}
const conoce = n => { if (!S.know.includes(n)) S.know.push(n); };
const cerrado = (n, h) => h.pin && !S.pin[n];
function rastrea(n, h) { if (!h.trace || rastro) return; rastro = { h: n, t: 0, T: (h.trace * (1 + .4 * (S.items.rele || 0)) + extra()) * ritmo() }; linea('!! Defensa activada: están rastreando tu conexión.', 'bad'); son.alarma(); }
function finRastro() { if (rastro) corta('sirena'); rastro = null; $('tr').textContent = 'Rastreo: no detectado'; $('tr').className = ''; }
let ult = Date.now(), al = 0;
function reloj(dt) {
  if (duelo) pulsoDuelo(dt); if (virus) pulsoVirus(dt);
  if (!rastro) return; rastro.t += dt; const p = Math.min(1, rastro.t / rastro.T); $('tr').className = 'bad'; $('tr').textContent = `Rastreo: ${Math.round(p * 100)} % · ${Math.max(0, Math.ceil(rastro.T - rastro.t))} s`; if ((al += dt) > (p < .5 ? 5 : p < .8 ? 3 : 1.1) && p < 1) { al = 0; son.alarma(p); } const nv = p >= .8 ? 2 : p >= .5 ? 1 : 0; if (nv > (rastro.v || 0) && p < 1) { rastro.v = nv; }
  if (p >= 1) { const m = multa(); S.caidas++; finRastro(); sesion = []; cwd = HOME; stop = true; ask = null; linea(); linea(' TE HAN LOCALIZADO ', 'inv'); linea(`Conexión cortada. Pierdes ${m} créditos.`, 'bad'); linea('Vuelve a intentarlo: lo que ya descubriste sigue en claves.txt. El paquete proxychains te da más tiempo.', 'dim'); corta('modem'); son.mal(); guardar(); panel(); mensaje('TE HAN LOCALIZADO', `Conexión cortada. Pierdes ${m} créditos.\n\nVuelve a intentarlo: las claves que encontraste siguen en claves.txt.`); }
}
setInterval(() => { const n = Date.now(); reloj(document.hidden ? 0 : Math.min(1, (n - ult) / 1000)); ult = n; }, 250);
const pausa = async ms => { for (let t = 0; t < ms && !saltar && !rapido; t += 60) await espera(60); };
async function llamaModem(n) {
  if (rapido || S.fl.modem) { son.modem(); linea(`Conectando con ${n}...`, 'dim'); await pausa(1500); } else {
    S.fl.modem = 1; son.modemLargo(); linea('ATDT 5550149', 'dim'); await pausa(2100); linea('RING', 'dim'); await pausa(1200); linea('CARRIER 2100 Hz', 'dim'); await pausa(1600); linea('NEGOCIANDO V.90...', 'dim'); await pausa(3300); linea(`CONNECT 56000 · ${n}`, 'hi'); }
  if (saltar) corta('modem'); delete canales.modem;
}
async function entra(n, u) { sesion.push({ h: n, u, c: cwd }); cwd = inicioDe(n, u); await llamaModem(n); tono(888, .06, .04, 0, 'square'); tono(1332, .1, .04, .08, 'square'); linea(`Bienvenido a ${n} (Linux simulado). Usuario: ${u}`.replace('Bienvenido', 'Te damos la bienvenida'), 'hi'); rastrea(n, hosts()[n]); if (n === CEN && pendiente('m14')) infecta(); }

// ---------- Encargos ----------
async function llega(k) { if (S.mail.some(m => m.k === k)) return; S.mail.push({ k, r: 0, ok: 0 }); guardar(); son.correo(); linea(); linea(` CORREO NUEVO (${S.mail.length}): ${caso(k).as} `, 'inv'); linea(`Para leerlo: mail ${S.mail.length}`, 'dim'); panel(); }
async function logra(i) {
  const m = S.mail[i], c = caso(m.k); if (m.ok) return; m.ok = 1; S.hechos++; S.cr += paga(c); son.ok(); if (S.items.gato) son.miau(); if (LLAMADAS[c.id]) S.llam = c.id; await espera(300); linea(); linea(' ENCARGO COMPLETADO ', 'inv'); linea(`Cobras ${paga(c)} créditos. Rango: ${rango()}.`, 'hi');
  if (c.learn) { S.learn.push(c.id); linea('Guardado en apuntes.txt', 'dim'); linea(); linea('LO QUE HAS APRENDIDO: ' + c.learn[0], 'warn'); await pon(c.learn[1], 'warn'); }
  guardar(); panel(); mensaje('ENCARGO COMPLETADO', `Cobras ${paga(c)} créditos.` + (c.learn ? `\n\n${c.learn[0].toUpperCase()}\n${c.learn[1]}` : '')); const j = CASOS.indexOf(c); if (j >= 0 && CASOS[j + 1]) { await espera(1500); if (HIST[c.id]) { await llega(HIST[c.id].id); await espera(900); } await llega(CASOS[j + 1].id); } else if (HIST[c.id]) await llega(HIST[c.id].id); if (c.id === 'm3') linea('Nuevo: con contratos recibes encargos extra, sin fin.', 'hi');
}
const suceso = async e => { S.fl[e] = 1; guardar(); const i = S.mail.findIndex(m => !m.ok && caso(m.k).ev === e); if (i >= 0) await logra(i); };

// ---------- Comandos ----------
// man: [qué hace, uso, ejemplo, explicación]
const MAN = {
  man: ['muestra el manual de un comando', 'man <comando>', 'man nmap', 'Todo Linux trae su manual dentro. Cuando no recuerdes algo, man es tu mejor amigo.'],
  whoami: ['dice con qué usuario estás', 'whoami', 'whoami', 'Al entrar en un equipo, lo primero es saber quién eres allí: de eso dependen tus permisos.'],
  pwd: ['dice en qué carpeta estás', 'pwd', 'pwd', 'Viene de «print working directory». Las carpetas forman un árbol que empieza en /'],
  ls: ['lista los archivos de una carpeta', 'ls [-a] [carpeta]', 'ls -a', 'Los archivos que empiezan por punto están ocultos. Con -a (all) se ven también.'],
  cd: ['cambia de carpeta', 'cd <carpeta>', 'cd recetas', 'cd .. sube un nivel y cd ~ vuelve a tu carpeta personal.'],
  cat: ['muestra el contenido de un archivo', 'cat <archivo>', 'cat leeme.txt', 'Viene de «concatenate»: también sirve para pasar un archivo a otro comando con |'],
  grep: ['busca líneas que contienen un texto', 'grep [-i] [-v] <texto> <archivo>', 'grep FALLO acceso.log', 'Imprescindible con registros enormes. -i ignora mayúsculas y -v muestra las líneas que NO lo contienen.'],
  sort: ['ordena líneas', 'sort <archivo>', 'cat acceso.log | sort', 'Suele ir antes de uniq, que solo junta líneas iguales si están seguidas.'],
  uniq: ['junta líneas repetidas', 'uniq [-c]', 'sort acceso.log | uniq -c', 'Con -c cuenta cuántas veces sale cada una.'],
  wc: ['cuenta líneas', 'wc -l <archivo>', 'grep FALLO acceso.log | wc -l', 'Viene de «word count». Con | recibe lo que sale del comando anterior.'],
  head: ['muestra el principio de un archivo', 'head <archivo>', 'head acceso.log', 'Enseña las 10 primeras líneas. tail enseña las 10 últimas.'],
  tail: ['muestra el final de un archivo', 'tail <archivo>', 'tail acceso.log', 'En un registro, lo más reciente está al final.'],
  find: ['busca archivos por su nombre', 'find <carpeta> -name <texto>', 'find / -name leeme', 'Recorre todas las carpetas por ti.'],
  echo: ['escribe un texto', 'echo <texto>', 'echo aG9sYQ== | base64 -d', 'Muy útil para pasar un texto a otro comando con |'],
  ping: ['comprueba si un equipo responde', 'ping <equipo>', 'ping panluna.nodo', 'Envía un «¿estás ahí?» y mide cuánto tarda la respuesta.'],
  dig: ['averigua la IP de un dominio', 'dig <dominio>', 'dig panluna.nodo', 'Pregunta al DNS, que es la guía telefónica de internet: convierte nombres en direcciones.'],
  whois: ['dice de quién es un dominio o una IP', 'whois <dominio o IP>', 'whois banco-rio.nodo', 'Un dominio registrado hace dos días que dice ser un banco es muy sospechoso.'],
  nmap: ['descubre los puertos abiertos de un equipo', 'nmap [-sV] <equipo>   |   nmap -sn <red>', 'nmap -sV clinica.nodo', 'Es el primer paso de una auditoría: el reconocimiento. -sV averigua también la versión de cada programa y -sn busca equipos en una red.'],
  curl: ['descarga una página web como texto', 'curl <dominio>/<ruta>', 'curl instituto.nodo/robots.txt', 'Enseña lo que manda el servidor, sin adornos. robots.txt suele delatar carpetas que no quieren mostrar.'],
  gobuster: ['busca páginas ocultas en una web', 'gobuster dir -u <web> -w <diccionario>', 'gobuster dir -u instituto.nodo -w wordlists/basico.txt', 'Prueba nombres habituales de carpetas y anota las que existen. Por eso esconder una carpeta no la protege.'],
  ssh: ['abre una terminal en otro equipo', 'ssh <usuario>@<equipo>', 'ssh luna@panluna.nodo', 'Viene de «secure shell». Todo viaja cifrado. Se sale con exit.'],
  exit: ['cierra la conexión', 'exit', 'exit', 'Vuelves al equipo desde el que te habías conectado.'],
  scp: ['copia archivos entre equipos por ssh', 'scp <archivo> <usuario>@<equipo>:', 'scp maestra.key tu@nodo:', 'Desde un equipo remoto, envía el archivo al tuyo, que se llama tu@nodo. Aparece en la carpeta descargas.'],
  hydra: ['prueba muchas claves contra un servicio', 'hydra -l <usuario> -P <diccionario> ssh://<equipo>', 'hydra -l luna -P wordlists/basico.txt ssh://panluna.nodo', 'Es un ataque de diccionario. -l es el usuario y -P la lista de claves. Se frena con claves largas, límite de intentos y verificación en dos pasos.'],
  john: ['averigua la clave que hay detrás de un hash', 'john --wordlist=<diccionario> <archivo>', 'john --wordlist=wordlists/basico.txt adjuntos/hash.txt', 'Los sistemas no guardan claves, sino su huella o «hash». John calcula la huella de cada palabra y la compara. Con una clave larga no termina nunca.'],
  searchsploit: ['busca fallos publicados de un programa', 'searchsploit <programa>', 'searchsploit archivox', 'Consulta una base de fallos conocidos. Los defensores la usan para saber qué deben actualizar.'],
  msfconsole: ['abre Metasploit, para comprobar fallos conocidos', 'msfconsole', 'msfconsole', 'Dentro se escribe, por orden:\n  use <módulo>\n  set RHOSTS <equipo>\n  set RPORT <puerto>\n  run\nSe sale con exit. Los módulos de este juego son inventados.'],
  nc: ['habla directamente con un puerto', 'nc <equipo> <puerto>', 'nc pasarela.cuervo.nodo 4444', 'Netcat es la navaja suiza de las redes. En este juego algunos cortafuegos piden un PIN por el puerto 4444: ● cifra en su sitio, ○ cifra que va en otro sitio.'],
  base64: ['codifica o descodifica base64', 'base64 -d [archivo]', 'echo aG9sYQ== | base64 -d', 'Base64 solo cambia el aspecto de los datos: no los protege. Un texto que acaba en = suele ser base64.'],
  caesar: ['descifra el cifrado César', 'caesar [número] < o con |', 'cat adjuntos/mensaje.txt | caesar 19', 'Mueve cada letra ese número de puestos. Sin número prueba los 25. En Linux real viene en el paquete bsdgames.'],
  passwd: ['cambia la clave del usuario', 'passwd', 'passwd', 'Te pide la clave nueva. Mejor una frase larga: es más fuerte y más fácil de recordar.'],
  apt: ['instala y actualiza programas', 'apt list   |   sudo apt install <paquete>   |   sudo apt upgrade <paquete>', 'sudo apt install lucerna', 'Es la tienda de programas de Debian y Ubuntu. Aquí algunos paquetes cuestan créditos; en la vida real son gratis.'],
  ufw: ['maneja el cortafuegos', 'sudo ufw deny from <ip>', 'sudo ufw deny from 203.0.113.5', 'Decide quién puede entrar. deny from corta el paso a una dirección.'],
  who: ['dice quién está conectado a tu equipo', 'who', 'who', 'Cada persona conectada ocupa una terminal. Si aparece una que no es tuya, tienes visita.'],
  ps: ['lista los programas en marcha', 'ps aux', 'ps aux', 'Cada programa en marcha es un proceso con su número (PID). Los intrusos se disfrazan con nombres parecidos a los del sistema o se ejecutan desde /tmp.'],
  kill: ['detiene un proceso', 'kill <número>', 'kill 4021', 'Usa el PID que muestra ps. Si el proceso vuelve solo, es que algo lo relanza: mira crontab -l'],
  ss: ['muestra las conexiones abiertas', 'ss -tn', 'ss -tn', 'Enseña con qué direcciones habla tu equipo ahora mismo. La web segura usa el puerto 443; un puerto raro merece una mirada.'],
  crontab: ['muestra las tareas programadas', 'crontab -l', 'crontab -l', 'Los cinco primeros campos dicen cuándo: minuto, hora, día, mes y día de la semana. Cinco asteriscos significan «cada minuto».'],
  rm: ['borra un archivo', 'rm <archivo>', 'rm /tmp/basura', 'En Linux no hay papelera: lo que borra rm no vuelve.'],
  cp: ['copia un archivo', 'cp <origen> <destino>', 'cp copia/voz.mod .', 'El punto final significa «aquí», la carpeta en la que estás.'],
  sha256sum: ['calcula la huella de un archivo', 'sha256sum <archivo>   |   sha256sum -c <lista>', 'sha256sum -c sumas.txt', 'Si cambia una sola letra, cambia toda la huella. Con -c compara varios archivos con una lista de huellas buenas.'],
  sudo: ['ejecuta algo como administrador', 'sudo <comando>', 'sudo apt list', 'Se usa solo cuando hace falta: con todos los permisos, un error lo rompe todo.'],
  history: ['muestra los comandos que has usado', 'history', 'history', 'Queda guardado en .bash_history. Por eso nunca se escribe una clave dentro de un comando.'],
  ip: ['muestra tu dirección de red', 'ip a', 'ip a', 'La dirección IP identifica a cada equipo de una red.'],
  mail: ['lee y contesta el correo', 'mail   |   mail <número>   |   mail -r <número> <texto>', 'mail -r 1 FARO-7', 'mail es un programa clásico de Unix. Aquí se usa simplificado: -r contesta.'],
  clear: ['limpia la pantalla', 'clear', 'clear', 'No borra nada, solo despeja la vista.'],
};
const GR = { 'Lo básico': ['man', 'ls', 'cd', 'pwd', 'cat', 'find', 'whoami', 'echo', 'history', 'clear'], Texto: ['grep', 'sort', 'uniq', 'wc', 'head', 'tail'], Correo: ['mail'], 'Reconocer': ['ping', 'dig', 'whois', 'nmap', 'curl', 'gobuster', 'ip'], 'Acceder': ['ssh', 'exit', 'scp', 'hydra', 'john', 'searchsploit', 'msfconsole', 'nc'], Descifrar: ['base64', 'caesar'], Proteger: ['passwd', 'apt', 'ufw', 'sudo', 'sha256sum', 'cp'], 'Cazar intrusos': ['who', 'ps', 'kill', 'ss', 'crontab', 'rm'] };
const EXTRA = { pista: 'ayuda con el encargo actual', llamar: 'habla con Miku por el códec', contratos: 'pide un encargo extra', dificultad: 'tranquila, normal o experta', casa: 'tu casa segura y sus mejoras', revancha: 'repite el duelo contra Cuervo', tutorial: 'repite la guía inicial', color: 'verde, ambar, azul...', sonido: 'encender o apagar', musica: 'encender o apagar', reiniciar: 'empezar de cero' };
const ALIAS = { ayuda: 'help', '?': 'help', correo: 'mail', mutt: 'mail', dir: 'ls', leer: 'cat', less: 'cat', more: 'cat', escanear: 'nmap', web: 'curl', wget: 'curl', salir: 'exit', logout: 'exit', cls: 'clear', limpiar: 'clear', hint: 'pista', ifconfig: 'ip', tienda: 'casa', netstat: 'ss', w: 'who', top: 'ps', killall: 'kill', netcat: 'nc', music: 'musica', 'música': 'musica' };
const VIEJO = { crack: 'hydra', vulns: 'searchsploit', exploit: 'msfconsole', pin: 'nc', cesar: 'caesar', bloquear: 'ufw', actualizar: 'apt', descargar: 'scp', comprar: 'apt' };
const CARO = { lucerna: 'lucerna', wordlists: 'diccionario', 'gpu-driver': 'procesador', proxychains: 'rele' };
const arg = (a, i = 0) => a.filter(x => x[0] !== '-')[i];
const FILT = {
  cat: (a, t) => t ?? lee(arg(a)), sort: (a, t) => (t ?? lee(arg(a))).split('\n').sort().join('\n'), head: (a, t) => (t ?? lee(a.at(-1))).split('\n').slice(0, 10).join('\n'), tail: (a, t) => (t ?? lee(a.at(-1))).split('\n').slice(-10).join('\n'), echo: a => a.filter(x => x !== '-n').join(' '),
  grep: (a, t) => { const v = a.some(x => /^-\w*v/.test(x)), q = arg(a); if (!q) throw 'Uso: ' + MAN.grep[1]; return (t ?? lee(arg(a, 1))).split('\n').filter(l => l.toLowerCase().includes(q.toLowerCase()) !== v).join('\n'); },
  uniq: (a, t) => { const o = []; for (const l of (t ?? lee(arg(a))).split('\n')) if (o.at(-1)?.[0] === l) o.at(-1)[1]++; else o.push([l, 1]); return o.map(([l, n]) => a.includes('-c') ? `${String(n).padStart(4)} ${l}` : l).join('\n'); },
  wc: (a, t) => { t = t ?? lee(arg(a)); return '' + (t ? t.split('\n').length : 0); },
  base64: (a, t) => { t = t ?? lee(arg(a)); if (!a.some(x => /^(-d|--decode)$/.test(x))) return btoa(String.fromCharCode(...new TextEncoder().encode(t))); try { return new TextDecoder().decode(Uint8Array.from(atob(t.trim()), c => c.charCodeAt(0))); } catch { throw 'base64: entrada no válida'; } },
  caesar: (a, t) => { const n = a.find(x => /^\d+$/.test(x)), f = a.find(x => !/^\d+$/.test(x) && x !== '<'); t = t ?? lee(f); return n ? cesar(t, +n) : Array.from({ length: 25 }, (_, i) => `${String(i + 1).padStart(2)}  ${cesar(t.split('\n')[0], i + 1)}`).join('\n') + '\n¿Ves la que se entiende? Repite el comando con su número.'; },
};
const remoto = () => { if (!act()) throw 'Eso se hace dentro de un equipo remoto. Conéctate antes con ssh.'; return act().h; };
const local = c => { if (act()) throw `${c}: orden no encontrada en este equipo. Está en el tuyo: sal con exit.`; };
const permiso = n => { if (!S.mail.some(m => m.r && caso(m.k).know.includes(n))) throw 'Ese equipo no está en tus encargos. Sin permiso, no se toca.'; };
const dicc = p => { if (!p) throw 'Falta el diccionario. Tienes: wordlists/basico.txt'; lee(p); return /grande/.test(p) ? 2 : 1; };
async function fuerza(w, lv, d, etq) { // Animación de probar claves
  const si = lv <= d, T = Math.round((d === 2 ? 80 : 65) / (1 + .6 * (S.items.procesador || 0))), az = 'abcdefghijklmnopqrstuvwxyz0123456789', l = linea('', 'hi'); stop = false; linea('', 'dim').remove();
  for (let i = 0; i <= T; i++) { const k = si ? Math.floor(i / T * w.length) : 0; l.textContent = `${etq} ${[...Array(si ? w.length : 9)].map((_, j) => j < k ? w[j] : az[Math.random() * 36 | 0]).join('')}  ${barra(i / T, 12)}  ${Math.round(i / T * (d === 2 ? 900000 : 10000))}`; if (i % 2 === 0) son.dato(); await espera(75); if (stop) { linea('^C', 'warn'); return null; } }
  l.remove(); return si;
}
function pideClave(t, f) { ask = { t, f }; }
// Netcat contra un cortafuegos con PIN
function nc(n) {
  ask = { t: 'PIN>', s: () => [{ t: 'exit', v: 'exit', go: true }], f: async g => {
    if (/^(exit|quit|\^c)$/i.test(g)) return linea('Conexión cerrada.', 'dim'); if (!/^[1-6]{4}$/.test(g)) { linea('ERROR: 4 cifras del 1 al 6. Para salir: exit', 'warn'); return nc(n); }
    const p = pines[n] ??= { s: [1, 2, 3, 4].map(() => 1 + Math.floor(Math.random() * 6)).join(''), i: 0 }; p.i++; let ok = 0, ot = 0; const x = [], y = []; for (let i = 0; i < 4; i++) if (g[i] === p.s[i]) ok++; else { x.push(p.s[i]); y.push(g[i]); } for (const c of y) if (x.includes(c)) { ot++; x.splice(x.indexOf(c), 1); } await espera(200);
    linea(`${g}  en su sitio: ${'●'.repeat(ok) || '0'}  en otro sitio: ${'○'.repeat(ot) || '0'}  intento ${p.i} de 10`, ok === 4 ? 'hi' : ''); if (ok === 4) { S.pin[n] = 1; guardar(); son.ok(); return linea(`ACCESO PERMITIDO. Puertos abiertos: vuelve a usar nmap ${n}`, 'hi'); } if (p.i >= 10) { delete pines[n]; son.mal(); linea('BLOQUEADO: el PIN ha cambiado. Empieza de nuevo.', 'bad'); } nc(n);
  } };
}
// Consola de Metasploit con módulos inventados
function msf(o) {
  ask = { t: `msf6${o.mod ? ` exploit(${o.mod})` : ''} >`, s: v => { const p = v.split(' '); if (/^set RHOSTS /i.test(v)) return S.know.slice().reverse().map(x => ({ t: x, v: 'set RHOSTS ' + x, go: true })); if (/^use /i.test(v)) return Object.keys(S.items).includes('lucerna') ? [{ t: 'lucerna', v: 'use lucerna', go: true }] : []; if (/^set RPORT /i.test(v)) return Object.keys(hosts()[o.RHOSTS]?.ports || {}).map(x => ({ t: x, v: 'set RPORT ' + x, go: true })); return p.length > 1 && p[0] ? [] : [{ t: 'use', v: 'use ' }, { t: 'set RHOSTS', v: 'set RHOSTS ' }, { t: 'set RPORT', v: 'set RPORT ' }, { t: 'options', v: 'options', go: true }, { t: 'run', v: 'run', go: true }, { t: 'exit', v: 'exit', go: true }]; }, f: async t => {
    const p = t.trim().split(/\s+/), c = p[0].toLowerCase();
    if (c === 'exit' || c === 'quit') return linea('Hasta luego.', 'dim');
    if (c === 'use') { const m = (p[1] || '').split('/').pop(); if (m !== 'lucerna') linea(`[-] No existe el módulo ${p[1] || ''}. Búscalo antes con searchsploit.`, 'warn'); else if (!S.items.lucerna) linea('[-] El módulo lucerna no está instalado. Sal y usa: sudo apt install lucerna', 'warn'); else o.mod = m; }
    else if (c === 'set') { const k = (p[1] || '').toUpperCase(); if (!['RHOSTS', 'RHOST', 'RPORT'].includes(k) || !p[2]) linea('[-] Uso: set RHOSTS <equipo>   o   set RPORT <puerto>', 'warn'); else if (k === 'RPORT') { o.RPORT = p[2]; linea('RPORT => ' + p[2]); } else try { o.RHOSTS = host(p[2])[0]; linea('RHOSTS => ' + o.RHOSTS); } catch (e) { linea('[-] ' + e, 'warn'); } }
    else if (c === 'options' || (c === 'show' && p[1] === 'options')) linea(`RHOSTS  ${o.RHOSTS || '(falta)'}\nRPORT   ${o.RPORT || '(falta)'}`);
    else if (c === 'search') await pon(VULNS[(p[1] || '').toLowerCase()] || 'Sin resultados.');
    else if (c === 'run' || c === 'exploit') {
      if (!o.mod || !o.RHOSTS || !o.RPORT) linea('[-] Falta algo: use, set RHOSTS y set RPORT.', 'warn'); else {
        const n = o.RHOSTS, h = hosts()[n], v = h.vuln; await pon(`[*] Conectando con ${h.ip}:${o.RPORT}...`, 'dim', 500); try { permiso(n); } catch (e) { linea('[-] ' + e, 'warn'); return msf(o); }
        if (!h.ports[o.RPORT]) linea('[-] Puerto cerrado.', 'warn'); else if (!v || +o.RPORT !== v.p || v.mod !== o.mod || S.fl['fix:' + n]) linea('[-] El objetivo no es vulnerable.', 'warn'); else { rastrea(n, h); await pon(`[*] ${v.prog} detectado: versión vulnerable\n[*] Enviando la petición especial...`, 'dim', 600); if (!rastro && h.trace) return; linea('[+] Sesión 1 abierta', 'hi'); return entra(n, v.user); }
      }
    } else if (c === 'help' || c === '?') await pon(MAN.msfconsole[3]); else if (c) linea(`[-] Orden desconocida: ${c}. Escribe help.`, 'warn');
    msf(o);
  } };
}
const C = {
  async help() { linea('COMANDOS DE LINUX  (más detalles con: man <comando>)', 'hi'); for (const g in GR) { linea(g.toUpperCase(), 'warn'); for (const c of GR[g]) linea(`  ${c.padEnd(13)}${MAN[c][0]}`); await espera(40); } linea('PROPIOS DEL JUEGO', 'warn'); for (const c in EXTRA) linea(`  ${c.padEnd(13)}${EXTRA[c]}`); linea('Los botones de abajo escriben por ti. Tabulador completa y las flechas repiten.', 'dim'); },
  async man(a) { const c = ALIAS[a[0]] || a[0]; if (!c) return linea('¿Qué página del manual quieres? Ejemplo: man nmap'); const m = MAN[c]; if (!m) throw EXTRA[c] ? `${c}: orden propia del juego, ${EXTRA[c]}.` : `No hay manual para ${c}.`; linea(` ${c.toUpperCase()}(1) `, 'inv'); await pon(`QUÉ HACE\n  ${m[0]}\nUSO\n  ${m[1]}\nEJEMPLO\n  ${m[2]}\nEXPLICACIÓN`); await pon(m[3].split('\n').map(l => '  ' + l).join('\n'), 'hi'); },
  async whoami() { linea(act() ? act().u : 'tu'); }, async id() { const u = act() ? act().u : 'tu'; linea(`uid=1000(${u}) gid=1000(${u})`); }, async hostname() { linea(act() ? act().h : 'nodo'); }, async uname() { linea('Linux ' + (act() ? act().h : 'nodo') + ' (simulado)'); }, async date() { linea(new Date().toLocaleString('es')); },
  async history() { await pon(hist.map((h, i) => `${String(i + 1).padStart(4)}  ${h}`).join('\n'), '', 0); }, async pwd() { linea(cwd); },
  async ip() { await pon(`1: lo    127.0.0.1\n2: eth0  ${act() ? hosts()[act().h].ip : '192.0.2.77'}${act() && hosts()[act().h].lan ? '\n3: eth1  10.0.0.1   red interna 10.0.0.0/24' : ''}`); },
  async mail(a) {
    if (a[0] === '-r') return responde(a.slice(1)); if (!a[0]) { if (!S.mail.length) return linea('No hay correo para tu.'); for (const [i, m] of S.mail.entries()) linea(`${m.ok ? '✓' : m.r ? ' ' : 'N'} ${String(i + 1).padStart(2)}  ${caso(m.k).as}  <${caso(m.k).de}>`, m.ok ? 'dim' : m.r ? '' : 'hi'); return linea('Lee uno con: mail <número>', 'dim'); }
    const i = +a[0] - 1, m = S.mail[i]; if (!m) throw 'No tienes un correo con ese número.'; const c = caso(m.k); marca(i); linea('─'.repeat(30), 'dim'); linea('De:     ' + c.de, 'hi'); linea('Asunto: ' + c.as, 'hi'); linea('─'.repeat(30), 'dim'); await pon(num(c.txt, i)); if (c.files) linea('Adjuntos: ' + Object.keys(c.files).map(f => 'adjuntos/' + f).join('  '), 'warn'); if (c.cmd) linea('Comandos útiles: ' + c.cmd.split(' ').map(x => 'man ' + x).join(' · '), 'warn'); linea('─'.repeat(30), 'dim');
  },
  async pista() { const c = actual(); if (!c) return linea(S.mail.some(m => !m.r) ? 'Tienes correo sin leer. Escribe: mail' : 'No tienes encargos abiertos. Escribe: contratos'); const n = S.pista[c.id] || 0; linea(`Pista ${n + 1} de ${c.pistas.length}: ${num(c.pistas[n], c.i)}`, 'warn'); S.pista[c.id] = (n + 1) % c.pistas.length; guardar(); },
  async llamar() { const k = S.perdida || S.llam; S.llam = S.perdida = ''; if (rapido) return linea('Miku: ' + pistaMiku()); const mal = enferma(); codec(k ? LLAMADAS[k] : mal ? ['¿{a}? N0 te v3o...', 'Soy Marta, estoy en la misma línea. Miku no puede hablar. ' + pistaMiku()] : [pistaMiku()], k === 'm13' || (!k && mal)); },
  async contratos() { if (!S.mail.some(m => m.k === 'm3' && m.ok)) return linea('Los contratos extra se abren cuando resuelvas el caso del museo.', 'warn'); if (S.mail.some(m => m.k[0] === 'g' && !m.ok)) return linea('Termina antes el contrato que tienes abierto. Míralo con mail.', 'warn'); S.seed = (S.seed * 48271 + 11) % 2147483646 + 1; await llega('g' + S.seed + (S.mail.filter(m => m.k[0] === 'g').length % 4 === 1 ? 'j' : '')); },
  async tutorial() { if (S.hechos) { for (const [, t] of GUIA) await pon(t()); return; } S.guia = 0; guardar(); },
  async ls(a) { const h = a.some(x => /^-\w*a/.test(x)), d = ruta(arg(a)); if (!esDir(d)) throw `ls: no se puede acceder a '${arg(a)}': no existe`; const l = lista(d).filter(x => h || x[0] !== '.'); linea(l.join('   ')); if (!h && act() && lista(d).length > l.length) linea('(Aquí hay algo oculto: ls -a)', 'dim'); },
  async cd(a) { const d = ruta(a[0] || '~'); if (!esDir(d)) throw `cd: ${a[0]}: no existe esa carpeta`; cwd = d; },
  async find(a) { const q = (a[a.indexOf('-name') + 1] || '').replace(/\*/g, '').toLowerCase(), d = ruta(a[0]?.[0] === '-' ? '.' : a[0]); if (!a.includes('-name') || !q) throw 'Uso: ' + MAN.find[1]; await pon(Object.keys(fs()).filter(f => f.startsWith(d === '/' ? '/' : d + '/') && f.split('/').pop().toLowerCase().includes(q)).join('\n') || '(sin resultados)'); },
  async scp(a) { const n0 = remoto(), f = a[0]; if (!f || !/^tu@nodo:/.test(a[1] || '')) throw `Uso: scp ${f || '<archivo>'} tu@nodo:`; const t = lee(f), n = ruta(f).split('/').pop(), l = linea(n); stop = false; for (let i = 0; i <= 12; i++) { l.textContent = `${n}  ${barra(i / 12)} ${Math.round(i / 12 * 100)}%`; son.dato(); await espera(120); if (stop) return; } S.dl[n] = t; linea(`Copiado en tu equipo: ~/descargas/${n}`, 'hi'); await suceso('dl:' + n); },
  async ping(a) { const [n, h] = host(arg(a)); linea(`PING ${n} (${h.ip})`); for (let i = 1; i < 4; i++) { await espera(400); son.dato(); linea(`64 bytes desde ${h.ip}: icmp_seq=${i} tiempo=${(12 + Math.random() * 9).toFixed(1)} ms`); } },
  async dig(a) { const [n, h] = host(arg(a)); await pon(`;; RESPUESTA\n${n}.   IN   A   ${h.ip}`); },
  async nmap(a) {
    const t = arg(a) || ''; if (/^10\.0\.0\.(0|\*)/.test(t)) { const l = act() && hosts()[act().h].lan; if (!l) throw 'nmap: esa red no es alcanzable desde aquí.'; await trabaja('Buscando equipos en 10.0.0.0/24', 9); for (const x of l) { conoce(x); linea(`Equipo encontrado: ${x}`, 'hi'); } return; }
    const [n, h] = host(t), v = a.some(x => /^-(sV|A)/.test(x)); await trabaja(`Analizando ${n} (${h.ip})`, 10); const w = [8 + 2, 10, 13]; linea('PUERTO    ESTADO    SERVICIO' + (v ? '     VERSIÓN' : ''), 'hi'); if (cerrado(n, h)) { for (const p in h.ports) linea(`${(p + '/tcp').padEnd(w[0])}${'filtrado'.padEnd(w[1])}${h.ports[p][0]}`, 'dim'); linea('4444/tcp  abierto   control'); return linea(`Un cortafuegos filtra los puertos. Prueba: nc ${n} 4444`, 'warn'); }
    for (const p in h.ports) { linea(`${(p + '/tcp').padEnd(w[0])}${'abierto'.padEnd(w[1])}${v ? h.ports[p][0].padEnd(w[2]) + (S.fl['fix:' + n] && +p === h.vuln?.p ? h.vuln.prog + ' ' + h.vuln.fix : h.ports[p][1]) : h.ports[p][0]}`); await espera(120); } if (!v) linea('(Con -sV verás también la versión de cada programa)', 'dim');
  },
  async curl(a) { const u = arg(a), [n, h] = host(u), p = '/' + (u.replace(/^https?:\/\//, '').split('/').slice(1).join('/')); await espera(250); if (!h.web) throw `curl: (7) ${n} no tiene servidor web`; const t = h.web[p] ?? h.web[p + '/'] ?? h.web[p.replace(/\/$/, '')]; if (t == null) return linea('404 Not Found', 'warn'); await pon(t); for (const k of t.matchAll(/[a-z0-9.-]+\.nodo/g)) if (hosts()[k[0]]) conoce(k[0]); },
  async gobuster(a) { const u = a[a.indexOf('-u') + 1]; if (a[0] !== 'dir' || !a.includes('-u')) throw 'Uso: ' + MAN.gobuster[1]; dicc(a.includes('-w') && a[a.indexOf('-w') + 1]); local('gobuster'); const [n, h] = host(u); if (!h.web) throw 'Ese equipo no tiene servidor web.'; permiso(n); await trabaja(`Probando rutas en ${n}`, 22); for (const p in h.web) if (p !== '/' && !/usuarios/.test(p)) linea(`${p.padEnd(20)} (Estado: 200)`, 'hi'); if (Object.keys(h.web).length < 2) linea('Nada escondido.'); },
  async whois(a) { const d = dominio(arg(a)); if (!d) throw 'Uso: whois <dominio o IP>'; await espera(400); const H = hosts(), n = H[d] ? d : Object.keys(H).find(k => H[k].ip === d), base = d.split('.').slice(-2).join('.'); const t = n ? `${n}  ${H[n].ip}\n${H[n].whois}` : EXTRA_WHOIS[d] ?? (H[base] ? `${base} (dominio principal)\n${H[base].whois}` : EXTRA_WHOIS[base]); if (!t) return linea('Sin datos de ' + d, 'warn'); if (n) conoce(n); await pon(t); },
  async ssh(a) {
    const t = arg(a) || ''; if (!t.includes('@')) throw 'Uso: ssh <usuario>@<equipo>'; const u = t.split('@')[0].toLowerCase(), [n, h] = host(t); if (act()?.h === n) throw 'Ya estás en ese equipo.'; if (cerrado(n, h)) throw `ssh: ${n} puerto 22: tiempo de espera agotado (cortafuegos)`; if (!h.ports[22]) throw `ssh: ${n} puerto 22: conexión rechazada`;
    const k = `${u}@${n}`; if (S.creds[k]) { linea('(Usando la clave guardada en claves.txt)', 'dim'); return entra(n, u); }
    pideClave(`${k} contraseña:`, async v => { await espera(400); if (h.users[u] && v === (S.fl['np:' + n] || h.users[u][0])) { S.creds[k] = v; guardar(); return entra(n, u); } son.mal(); linea('Permission denied: usuario o contraseña incorrectos.', 'bad'); });
  },
  async exit() { if (!act()) return linea('Ya estás en tu propio equipo.', 'dim'); const s = sesion.pop(); cwd = s.c; if (virus && s.h === CEN) { virus = null; linea('Al salir, el virus vuelve a esconderse. Tendrás que empezar de nuevo.', 'warn'); } son.cuelga(); linea(`Conexión con ${s.h} cerrada.`, 'dim'); if (!act() || !hosts()[act().h].trace) finRastro(); },
  async hydra(a) {
    local('hydra'); const v = f => a.includes(f) && a[a.indexOf(f) + 1], u = (v('-l') || '').toLowerCase(), o = a.find(x => /^ssh:\/\//.test(x)); if (!u || !v('-P') || !o) throw 'Uso: ' + MAN.hydra[1]; const d = dicc(v('-P')), [n, h] = host(o.slice(6)); permiso(n); if (cerrado(n, h)) throw '[ERROR] el puerto 22 está filtrado por el cortafuegos'; if (!h.ports[22]) throw '[ERROR] el puerto 22 está cerrado';
    const q = h.users[u]; if (!q) return linea(`[ERROR] el usuario ${u} no existe en ese equipo.`, 'warn'); rastrea(n, h); linea(`[DATA] atacando ssh://${n}:22`, 'dim'); const r = await fuerza(q[0], q[1], d, '[INTENTO]'); if (r === null) return; if (!r) { son.mal(); return linea('0 claves válidas.' + (q[1] === 2 ? ' Prueba con un diccionario más grande: apt list' : ' No es una palabra de diccionario: busca otra forma.'), 'warn'); }
    S.creds[`${u}@${n}`] = q[0]; son.ok(); linea(`[22][ssh] equipo: ${n}   usuario: ${u}   clave: ${q[0]}`, 'hi'); linea(`Ya puedes entrar: ssh ${u}@${n}`, 'dim');
  },
  async john(a) { local('john'); const w = a.find(x => /^--wordlist=/.test(x)), f = arg(a); if (!w || !f) throw 'Uso: ' + MAN.john[1]; const d = dicc(w.split('=')[1]); lee(f); const nm = ruta(f).split('/').pop(), c = S.mail.map(m => caso(m.k)).reverse().find(c => c.hash && c.files[nm]); if (!c) throw 'No se ha encontrado ningún hash en ese archivo.'; linea('Cargado 1 hash (sha512crypt)', 'dim'); const r = await fuerza(c.hash[1], c.hash[2], d, 'probando'); if (r === null) return; if (!r) { son.mal(); return linea('Sesión terminada: 0 claves. Prueba con un diccionario más grande: apt list', 'warn'); } son.ok(); linea(`${c.hash[1]}   (${c.hash[0]})`, 'hi'); },
  async searchsploit(a) { local('searchsploit'); const p = (a[0] || '').toLowerCase(); if (!p) throw 'Uso: searchsploit <programa>. Los nombres salen con nmap -sV'; await espera(400); await pon(VULNS[p] || 'Exploits: sin resultados'); },
  async msfconsole() { local('msfconsole'); await pon('       =[ metasploit (simulado) ]\n+ -- --=[ módulos inventados para este juego ]', 'dim', 200); linea('Escribe help para ver los pasos.', 'dim'); msf({}); },
  async nc(a) { const [n, h] = host(arg(a)), p = arg(a, 1); if (!p) throw 'Uso: ' + MAN.nc[1]; if (p !== '4444' || !h.pin) throw h.ports[p] ? 'El servicio no contesta a mano.' : `nc: ${n} puerto ${p}: conexión rechazada`; permiso(n); if (S.pin[n]) return linea('CORTAFUEGOS: ya está abierto.', 'dim'); son.modem(); await pon('CORTAFUEGOS CENTINELA\nEscriba el PIN: 4 cifras del 1 al 6.', 'warn', 150); nc(n); },
  async passwd() { const n = remoto(); if (n !== 'camara.museo.nodo') throw 'Nadie te ha pedido cambiar la clave de este equipo.'; pideClave('Nueva contraseña:', async p => { const f = []; if (p.length < 12) f.push('tener 12 caracteres o más'); if (!/[a-záéíóúñ]/.test(p) || !/[A-ZÁÉÍÓÚÑ]/.test(p)) f.push('mezclar mayúsculas y minúsculas'); if (!/\d/.test(p)) f.push('llevar algún número'); if (!/[^\p{L}\d]/u.test(p)) f.push('llevar algún símbolo'); if (/1234|qwerty|vigia|admin|clave|(.)\1\1/i.test(p)) f.push('evitar lo previsible (1234, admin, el nombre...)'); linea(`Fuerza: ${barra(1 - f.length / 5, 15)}`, f.length ? 'warn' : 'hi'); if (f.length) return pon('CONTRASEÑA DÉBIL. Le falta:\n' + f.map(x => '  - ' + x).join('\n') + '\nVuelve a intentarlo con passwd', 'warn'); S.fl['np:' + n] = p; S.creds['admin@' + n] = p; linea('passwd: contraseña actualizada correctamente', 'hi'); await suceso('pw:' + n); }); },
  async apt(a) {
    const o = a[0], k = CARO[a[1]] ; if (act()) { const n = act().h, v = hosts()[n].vuln; if (!v) throw 'Todos los paquetes están actualizados.'; if (!/upgrade|install|update/.test(o || '')) throw `Uso: sudo apt upgrade ${v.prog}`; const p = a.filter(x => x[0] !== '-')[1]; if (p && p !== v.prog) throw `E: no se encuentra el paquete ${p}`; const l = linea(''); stop = false; for (let i = 0; i <= 16; i++) { l.textContent = `Actualizando ${v.prog} (${v.fix}) ${barra(i / 16)}`; son.dato(); await espera(130); if (stop) return; } linea('Hecho. El fallo ya no existe.', 'hi'); sesion = []; cwd = HOME; finRastro(); linea('Tu sesión se cierra: la puerta por la que entraste ya no está.', 'dim'); return suceso('fix:' + n); }
    if (!o || o === 'list') { linea(`Tienes ${S.cr} créditos.`, 'hi'); for (const n in CARO) { const [t, p, d, m] = TIENDA[CARO[n]], q = S.items[CARO[n]] || 0; linea(`${n.padEnd(13)}${q >= m ? '[instalado]' : p + ' cr'}`, q >= m ? 'dim' : ''); linea('  ' + d + (m > 1 ? ` · tienes ${q} de ${m}` : ''), 'dim'); } return linea('Para instalar: sudo apt install <paquete>', 'dim'); }
    if (o === 'update' || o === 'upgrade') return linea('Tu equipo está al día. Bien hecho.'); if (o !== 'install') throw 'Uso: ' + MAN.apt[1]; if (!k) throw `E: no se encuentra el paquete ${a[1] || ''}. Mira: apt list`; const t = TIENDA[k]; if ((S.items[k] || 0) >= t[3]) return linea(`${a[1]} ya está en su versión más reciente.`, 'dim'); if (S.cr < t[1]) return linea(`Te faltan ${t[1] - S.cr} créditos. Con contratos puedes ganar más.`, 'warn'); await trabaja(`Descargando ${a[1]}`, 10); S.cr -= t[1]; S.items[k] = (S.items[k] || 0) + 1; guardar(); son.ok(); linea(`${a[1]} instalado.` + (k === 'diccionario' ? ' Archivo nuevo: wordlists/grande.txt' : ''), 'hi');
  },
  async ufw(a) { if (!act() && duelo) return cortaIp(a); const n = remoto(), b = hosts()[n].block, x = a.at(-1) || ''; if (!b) throw 'En este equipo no hay que bloquear nada.'; if (a[0] !== 'deny' || a[1] !== 'from' || !/^\d+\.\d+\.\d+\.\d+$/.test(x)) throw 'Uso: sudo ufw deny from <ip>'; if (x !== b) { son.mal(); const m = Math.min(S.cr, 25); S.cr -= m; guardar(); return linea(`${x} era de alguien inocente. Retiras la regla y te cuesta ${m} créditos.`, 'bad'); } linea('Regla añadida', 'hi'); await suceso('blk:' + n); },
  async color(a) { const c = limpio(a[0] || ''); if (!colores().includes(c)) throw /violeta|rosa/.test(c) ? 'Ese color viene con las luces de neón de tu casa.' : 'Uso: color ' + colores().join(', '); S.color = c; guardar(); },
  async sonido() { S.snd = !S.snd; guardar(); linea('Sonido ' + (S.snd ? 'encendido' : 'apagado')); }, async musica() { S.mus = !S.mus; guardar(); musica(); linea('Música ' + (S.mus ? 'encendida' : 'apagada')); }, async clear() { out.replaceChildren(); },
  async casa(a) { const k = Object.keys(CASA).find(k => limpio(a.slice(a[0] === 'mejorar' ? 1 : 0).join(' ')).replace(/^el |^la /, '') === k); if (k) return linea(compra(k), 'hi'); for (const q in CASA) { const [n, p, m, d] = CASA[q], t = S.items[q] || 0; linea(`${q.padEnd(12)}${(t >= m ? 'completo' : p + ' cr').padEnd(10)}${t}/${m}  ${n}`, t >= m ? 'dim' : ''); linea('  ' + d, 'dim'); } linea('Para mejorar: casa mejorar gato', 'dim'); if (!rapido) casa(); },
  async dificultad(a) { const c = limpio(a[0] || ''); if (!DIF[c]) throw 'Uso: dificultad tranquila, normal o experta'; S.dif = c; guardar(); linea(`${DIF[c][0]}: ${DIF[c][3]}.`, 'hi'); },
  async revancha() { if (!S.fl.duelo) throw 'Todavía no has conocido a tu rival. Sigue la historia.'; local('revancha'); if (duelo) throw 'El duelo ya ha empezado.'; empieza(true); },
  async who() { solo('who'); const nv = !duelo && pendiente('m13'); if (nv) empieza(); linea('tu       tty1    192.0.2.77'); if (duelo && !duelo.ip.ok) linea('tu       pts/7   (dirección oculta: mira ss -tn)', 'bad'); },
  async ps() { const c = act()?.h === CEN && virus, l = c ? virus.ps : !act() && duelo ? duelo.ps : [['root', 1, '0.0', '/sbin/init'], [act()?.u || 'tu', 640, '0.1', '-bash']]; if (!c) alerta(); linea('USUARIO     PID  %CPU  PROGRAMA', 'hi'); for (const [u, p, k, n] of (c ? virus.ps : !act() && duelo ? duelo.ps : l)) { linea(`${u.padEnd(9)}${String(p).padStart(6)}${k.padStart(6)}  ${n}`); await espera(40); } if (duelo) duelo.vis.ps = 1; if (c) virus.vis = 1; },
  async ss() { solo('ss'); alerta(); linea('ESTADO  EQUIPO LOCAL        OTRO EXTREMO', 'hi'); if (!duelo) return linea('ESTAB   192.0.2.77:52110   192.0.2.10:443'); for (const [i, p] of duelo.ss) { linea(`ESTAB   192.0.2.77:${50000 + p % 9999}   ${i}:${p}`); await espera(40); } duelo.vis.ss = 1; },
  async crontab(a) { solo('crontab'); if (a[0] !== '-l') throw 'Uso: crontab -l'; alerta(); await pon(duelo ? duelo.cron.map(x => x[0].padEnd(13) + x[1]).join('\n') : '0 3 * * *    /usr/bin/copias --noche'); if (duelo) duelo.vis.cron = 1; },
  async kill(a) { const p = a.find(x => /^\d+$/.test(x)); if (!p) throw 'Uso: kill <número>. Los números salen con: ps aux'; if (act()?.h === CEN && virus) return mataVirus(+p); if (act() || !duelo) throw `kill: (${p}) - No existe el proceso o no hace falta detenerlo`; mata(+p); },
  async rm(a) { const f = arg(a); if (!f) throw 'Uso: ' + MAN.rm[1]; if (act() || !duelo) throw 'rm: mejor no borres nada que no sea de un intruso.'; borra(f); },
  async cp(a) { if (act()?.h !== CEN) throw 'cp: aquí no hace falta copiar nada.'; const f = arg(a), d = arg(a, 1); if (!f || !d) throw 'Uso: cp copia/<archivo> .'; const o = ruta(f), k = /^\/miku\/copia\/(\*|[a-z]+)\.mod$|^\/miku\/copia\/(\*)$/.exec(o), q = ruta(d); if (!k || !(k[1] === '*' || k[2] || k[1] in MODULOS)) { lee(f); throw 'cp: las copias buenas están en la carpeta copia'; } if (q !== '/miku' && q !== `/miku/${k[1]}.mod`) throw 'cp: el destino es la carpeta /miku. Ejemplo: cp copia/voz.mod .'; await restaura(k[2] || k[1]); },
  async sha256sum(a) { const f = arg(a), t = lee(f); if (!a.includes('-c')) { await espera(300); return linea(`${huella(t)}  ${f}`); } const b = ruta(f).split('/').slice(0, -1).join('/'); for (const l of t.split('\n')) { const [h, n] = l.split(/\s+/); if (!n) throw 'sha256sum: esa lista no tiene huellas'; await espera(180); son.disco(); const ok = huella(lee(b + '/' + n)) === h; linea(`${n}: ${ok ? 'La suma coincide' : 'FALLO'}`, ok ? '' : 'bad'); } },
  async reiniciar() { ask = { t: '¿Borrar todo tu progreso? Escribe si:', f: async v => { if (limpio(v) !== 'si') return linea('Tranquilidad: no se ha borrado nada.', 'dim'); const { color, snd, mus, alias, img, dif } = S; S = { ...nuevo(), color: /violeta|rosa/.test(color) ? 'verde' : color, snd, mus, alias, img, dif }; duelo = virus = null; for (const k in casos) if (k[0] === 'g') delete casos[k]; pines = {}; sesion = []; cwd = HOME; finRastro(); guardar(); out.replaceChildren(); await inicio(); } }; },
};
// ---------- Duelo contra Cuervo: un intruso en tu propio equipo ----------
const CEN = 'centralita.faro.nodo', azar = n => Math.floor(Math.random() * n), uno = l => l[azar(l.length)], mezcla = l => l.map(x => [Math.random(), x]).sort((a, b) => a[0] - b[0]).map(x => x[1]), colores = () => ['verde', 'ambar', 'azul', ...(S.items.neon ? ['violeta', 'rosa'] : [])];
const pendiente = k => S.mail.some(m => m.k === k && m.r && !m.ok), enferma = () => S.fl.duelo && !S.fl.miku2 && S.mail.some(m => m.k === 'm14' && !m.ok);
const solo = c => { if (act()) throw `${c}: aquí no hace falta. Úsalo en tu propio equipo.`; }, alerta = () => { if (!act() && !duelo && pendiente('m13')) empieza(); };
const huella = t => { let r = 7; for (const c of t) r = (r * 31 + c.codePointAt(0)) % 2147483647; const g = rng(r + 1); g(); return Array.from({ length: 24 }, () => '0123456789abcdef'[g() * 16 | 0]).join('') + '…'; };
const FICH = ['musica.txt', 'facturas.txt', 'recetas.txt', 'fotos-viaje.zip', 'diario.txt', 'claves.txt', 'apuntes.txt', 'wordlists/', 'pruebas-olmedo.zip', 'maestra.key'], DISF = ['/tmp/.x/sshd', '/usr/sbin/sshb', '/sbin/lnit', '/tmp/.cache/cron', '/usr/bin/rnail', '/usr/sbin/cr0n'];
function empieza(otra) {
  const m = S.items.monitor, pid = () => 1000 + azar(8000); duelo = { otra, t: 0, T: (150 + extra() + 20 * (S.items.copias || 0)) * ritmo(), n: 0, vis: {}, proc: {}, ip: { v: '203.0.113.' + (10 + azar(60)) }, tra: { v: `/tmp/.${uno(['pluma', 'nido', 'ala'])}/${uno(['graznido', 'pico', 'garra'])}` } };
  duelo.base = [['root', 1, '0.0', '/sbin/init'], ['root', 212, '0.0', '/usr/sbin/cron'], ['root', 301, '0.1', '/usr/sbin/sshd'], ['tu', 640, '0.1', '-bash'], ['tu', pid(), '38.5', '/usr/bin/copias'], ['tu', pid(), '4.2', '/usr/bin/musica'], ['tu', pid(), '1.3', '/usr/bin/mail']]; if (m) duelo.base = duelo.base.filter((_, i) => i % 2 === 0); lanza();
  duelo.ss = mezcla([[duelo.ip.v, uno([4455, 6667, 31337])], ...[['192.0.2.10', 443], ['192.0.2.130', 443], ['192.0.2.120', 443], ['203.0.113.' + (80 + azar(90)), 443]].slice(m ? 2 : 0)]); duelo.cron = mezcla([['* * * * *', duelo.tra.v], ...[['0 3 * * *', '/usr/bin/copias --noche'], ['30 8 * * 1', '/usr/bin/informe'], ['0 12 1 * *', '/usr/bin/limpieza']].slice(m ? 2 : 0)]);
  linea(); linea(' INTRUSO DETECTADO ', 'inv'); linea('cuervo> Vaya. Me has visto. Entonces ya no hace falta que tenga cuidado.', 'bad'); son.grazna(); son.alarma(.2); if (S.items.monitor) linea('El segundo monitor descarta los programas y conexiones de confianza.', 'dim'); panel();
}
function lanza() { const p = duelo.proc = { pid: 1000 + azar(8000), n: uno(DISF.filter(x => x !== duelo.proc.n)) }; duelo.ps = mezcla([...duelo.base, ['tu', p.pid, (30 + Math.random() * 30).toFixed(1), p.n]]); }
const BURLA = ['cuervo> Bonito equipo. Lástima.', 'cuervo> ¿Buscas en el sitio correcto?', 'cuervo> Tu amiga la del teléfono es la siguiente.', 'cuervo> Ya casi huelo la clave maestra.'];
function pulsoDuelo(dt) {
  const d = duelo; d.t += dt * (d.proc.ok ? .4 : 1); const p = Math.min(1, d.t / d.T), n = Math.floor(p * FICH.length), q = Math.max(0, Math.ceil(d.T - d.t)); $('tr').className = 'bad'; $('tr').textContent = `Cuervo: ${n}/${FICH.length} archivos · ${q} s`;
  if (n > d.n) { d.n = n; if (n <= FICH.length) linea(`cuervo> shred -u ${FICH[n - 1]}`, 'bad'); golpe(400, .2, .3, 1); if (n % 3 === 0 && BURLA[n / 3 - 1]) linea(BURLA[n / 3 - 1], 'bad'); if (n >= 7) { son.alarma(p); } }
  if (d.proc.ok && !d.tra.ok && (d.vuelve -= dt) <= 0) { lanza(); linea('cuervo> ¿Creías que era tan fácil? El proceso ha vuelto solo, con otro nombre y otro número.', 'bad'); linea('(Algo lo relanza cada minuto. Mira las tareas: crontab -l)', 'dim'); son.grazna(); d.vis.ps = 0; chips(); }
  if (p >= 1) { const m = multa(); S.caidas++; duelo = null; stop = true; ask = null; finRastro(); linea(); linea(' CUERVO HA GANADO ESTA VEZ ', 'inv'); linea(`Lo ha borrado todo. Restauras tus archivos desde la copia y pierdes ${m} créditos.`, 'bad'); linea(d.otra ? 'Para repetir: revancha' : 'Volverá a entrar. Cuando quieras otra oportunidad, escribe: who', 'dim'); son.mal(); guardar(); panel(); mensaje('CUERVO HA GANADO', `Pierdes ${m} créditos, pero tenías una copia de todo.\n\nPrueba este orden: primero la trampa (crontab -l), luego la conexión (ss -tn) y al final el proceso (ps aux).`); }
}
const castigo = (t, s = 8) => { duelo.t += s; son.mal(); linea(`${t} Pierdes ${s} segundos.`, 'warn'); };
function golpea(k, t) { duelo[k].ok = 1; son.ok(); linea(t, 'hi'); const f = [['proc', 'el proceso'], ['ip', 'la conexión'], ['tra', 'la trampa']].filter(([q]) => !duelo[q].ok).map(x => x[1]); if (f.length) return linea('Falta: ' + f.join(' y '), 'warn'); return gana(); }
let trasDuelo = null;
function gana() { const d = duelo, q = Math.ceil(d.T - d.t); duelo = null; finRastro(); linea(); linea(' INTRUSO EXPULSADO ', 'inv'); linea('cuervo> Esto no... conexión perdida', 'bad'); linea(`Has salvado la clave maestra con ${q} segundos de margen.`, 'hi'); son.cuelga(); if (d.otra) { S.cr += 120; guardar(); linea('Premio de la revancha: 120 créditos.', 'hi'); } else trasDuelo = 'duelo'; }
function mata(p) { const x = duelo.ps.find(l => l[1] === p); if (!x) throw `kill: (${p}) - No existe el proceso`; if (p !== duelo.proc.pid) return castigo(`${x[3]} era un programa legítimo. Lo vuelves a abrir.`); duelo.ps = duelo.ps.filter(l => l !== x); duelo.vuelve = 14; golpea('proc', `Proceso ${p} detenido: ${x[3]} era Cuervo disfrazado.`); }
function cortaIp(a) { const x = a.at(-1) || ''; if (a[0] !== 'deny' || a[1] !== 'from' || !/^\d+(\.\d+){3}$/.test(x)) throw 'Uso: sudo ufw deny from <ip>'; if (x !== duelo.ip.v) return castigo(`${x} era una conexión normal.`); if (duelo.ip.ok) return linea('Esa dirección ya está bloqueada.', 'dim'); duelo.ss = duelo.ss.filter(l => l[0] !== x); golpea('ip', `Regla añadida. ${x} se queda fuera.`); }
function borra(f) { const x = duelo.cron.find(l => l[1].split(' ')[0] === f); if (!x) throw `rm: no se puede borrar '${f}': no existe`; if (f !== duelo.tra.v) return castigo(`${f} era una tarea tuya. La recuperas.`); duelo.cron = duelo.cron.filter(l => l !== x); golpea('tra', 'Trampa borrada: ya nada relanza el proceso.'); }
// ---------- Miku en peligro: el virus de la centralita ----------
function infecta() {
  const p = { pid: 1000 + azar(8000), n: uno(['/miku/.graznido --olvidar-todo', '/tmp/.pluma/centralita', '/usr/bin/centra1ita --lineas 212']) }; virus = { t: 0, T: (170 + extra()) * ritmo(), n: 0, p, mal: mezcla(Object.keys(MODULOS)).slice(0, 2), ps: mezcla([['root', 1, '0.0', '/sbin/init'], ['root', 301, '0.1', '/usr/sbin/sshd'], ['miku', 411, '6.0', '/usr/bin/centralita --lineas 212'], ['miku', 412, '2.4', '/miku/hablar'], ['operador', 903, '0.1', '-bash'], ['miku', p.pid, '71.3', p.n]]) };
  linea(); linea(' EL VIRUS SABE QUE ESTÁS AQUÍ ', 'inv'); linea('miku> ¿{a}? N0 entres. Está m1rando.'.replace('{a}', S.alias || 'agente'), 'warn'); son.grazna(); son.estatica(.12, .7);
}
const DELIRA = ['miku> línea 4... línea 4... línea 4...', 'miku> ya no me acuerdo de la panadería', 'miku> {a}, sigue hablando. Te oigo muy lejos.', 'miku> ¿cómo se llamaba quien me puso n0mbre?', 'miku> c0rreo... c0rre... ¿cómo era?'];
function pulsoVirus(dt) {
  const v = virus; if (v.fin) return; v.t += dt * (v.p.ok ? .5 : 1); const p = Math.min(1, v.t / v.T), n = Math.floor(p * 6); $('tr').className = 'bad'; $('tr').textContent = `Miku: ${Math.round(100 - p * 100)} % · ${Math.max(0, Math.ceil(v.T - v.t))} s`;
  if (n > v.n && p < 1) { v.n = n; linea(DELIRA[n - 1].replace('{a}', S.alias || 'agente'), 'warn'); son.estatica(.07 + p * .06, .4); if (n === 5) { son.alarma(p); } }
  if (p >= 1) { virus = null; S.caidas++; sesion = []; cwd = HOME; stop = true; ask = null; finRastro(); linea(); linea(' SEÑAL PERDIDA ', 'inv'); linea('Marta desconecta la centralita a tiempo y la enciende desde la copia de ayer. El virus sigue dentro, pero Miku también.', 'bad'); linea('Vuelve a intentarlo: ssh operador@' + CEN, 'dim'); son.mal(); guardar(); panel(); mensaje('SEÑAL PERDIDA', 'Marta ha salvado una copia de Miku. Puedes volver a intentarlo.\n\nPrimero detén el proceso (ps aux y kill) y después recupera los módulos que fallen.'); }
}
function mataVirus(p) { const x = virus.ps.find(l => l[1] === p); if (!x) throw `kill: (${p}) - No existe el proceso`; if (p !== virus.p.pid) { virus.t += 10; son.mal(); return linea(`${x[3]} mantiene viva a Miku. Lo arrancas de nuevo, pero pierdes 10 segundos.`, 'bad'); } virus.p.ok = 1; virus.ps = virus.ps.filter(l => l !== x); son.ok(); linea(`Proceso ${p} detenido. El virus ya no puede extenderse.`, 'hi'); linea('Ahora busca qué ha estropeado: sha256sum -c sumas.txt', 'dim'); }
async function restaura(k) {
  if (!virus) return linea('Copiado. Todo estaba bien.', 'dim'); const l = k === '*' ? [...virus.mal] : virus.mal.includes(k) ? [k] : []; await trabaja('Copiando', 5); if (!virus) return; if (!virus.p.ok) { son.grazna(); return linea('El archivo se ha vuelto a infectar al instante: el virus sigue en marcha. Búscalo con ps aux.', 'bad'); }
  if (!l.length) return linea(`${k}.mod ya estaba bien.`, 'dim'); virus.mal = virus.mal.filter(x => !l.includes(x)); son.ok(); linea(`Recuperado: ${l.map(x => x + '.mod').join(', ')}`, 'hi'); if (virus.mal.length) return linea(`Queda ${virus.mal.length} módulo infectado.`, 'warn');
  virus.fin = 1; $('tr').className = ''; $('tr').textContent = 'Miku: a salvo'; linea(); await pon('miku> ...\nmiku> Hay alguien ahí. No sé quién eres.\nmiku> Recuerdo una cosa: yo escribía dos palabras cada vez que llegaba un encargo.\nmiku> Si eres quien creo que eres, las has leído muchas veces.', 'hi', 500); pregunta();
}
function pregunta() { ask = { t: 'miku> ¿Cuáles eran?', s: () => ['encargo completado', 'correo nuevo', 'conexión cerrada'].map(x => ({ t: x, v: x, go: true })), f: async t => {
  if (!/correo\s*nuevo/.test(limpio(t))) { son.estatica(.08, .3); linea('miku> No... esas no eran.', 'warn'); return pregunta(); }
  S.fl.miku2 = 1; virus = null; finRastro(); son.ok(); await pon('miku> Correo nuevo.\nmiku> ¡CORREO NUEVO! Eso es. Hola, ' + (S.alias || 'agente') + '. Te estaba esperando.', 'hi', 500); sesion = []; cwd = HOME; son.cuelga(); linea('Cierras la conexión. La centralita vuelve a sonar.', 'dim'); await suceso('miku'); } }; }
// ---------- Casa segura ----------
function compra(k) { const [n, p, m] = CASA[k], t = S.items[k] || 0; if (t >= m) return `${n}: ya lo tienes completo.`; if (S.cr < p) return `Te faltan ${p - S.cr} créditos para ${n}. Con contratos ganas más.`; S.cr -= p; S.items[k] = t + 1; guardar(); son.ok(); k === 'gato' ? son.miau() : k === 'neon' && son.neon(); return `${n}: instalado. Te quedan ${S.cr} créditos.`; }
function casa(nota = '') {
  const cv = el('canvas', 'cuarto'), l = Object.keys(CASA).map(k => { const [n, p, m, d] = CASA[k], t = S.items[k] || 0, r = el('div', 'mejora'), b = bt(t >= m ? 'Completo' : p + ' cr', () => { const y = vent.querySelector('.cuerpo').scrollTop; casa(compra(k)); vent.querySelector('.cuerpo').scrollTop = y; panel(); }); b.setAttribute('aria-label', `${n}: ${t >= m ? 'completo' : 'comprar por ' + p + ' créditos'}`); if (t >= m || S.cr < p) b.style.opacity = .5; r.append(el('span', 'hi', n + (m > 1 ? `  ${t}/${m}` : '')), b, el('span', '', d)); return r; });
  cv.width = 320; cv.height = 150; ventana('Casa segura', cv, el('div', nota ? 'inv' : 'hi', nota ? ` ${nota} ` : `Tienes ${S.cr} créditos.`), ...l); vent.classList.add('ancha'); let t = azar(90); pintaCasa(cv, S.items, t); const id = matchMedia('(prefers-reduced-motion:reduce)').matches ? 0 : setInterval(() => document.hidden || pintaCasa(cv, S.items, ++t), 110); vent.fin = () => clearInterval(id);
}
const num = (t, i) => t.replaceAll('{n}', i + 1).replaceAll('{a}', S.alias || 'agente');
function marca(i) { const m = S.mail[i], c = caso(m.k); m.r = 1; if (c.nar) m.ok = 1; for (const k of c.know) conoce(k); guardar(); }
async function trabaja(t, n) { const l = linea(t, 'dim'); stop = false; for (let i = 0; i < n; i++) { l.textContent = t + ' ' + '.'.repeat(i % 12 + 1); son.disco(); await espera(90); if (stop) throw '^C'; } }
async function responde(a) {
  const i = +a[0] - 1, m = S.mail[i], t = limpio(a.slice(1).join(' ')); if (!m) throw 'Uso: mail -r <número de correo> <texto>'; if (!t) throw `Escribe también la respuesta: mail -r ${a[0]} <texto>`; const c = caso(m.k); if (c.nar) return linea('Ese correo no espera respuesta.', 'dim'); if (m.ok) return linea('Ese encargo ya está cerrado.', 'dim'); await pon('Enviando...', 'dim', 400); if (!c.ok) return linea('Este encargo no se resuelve con una respuesta: ' + c.obj, 'warn');
  if (c.id === 'm10' && /hecho/.test(t) && !/\bno\b/.test(t)) { son.mal(); return pon('Un momento... ¿seguro que era Marta? Por suerte tenías otra copia de la clave. Mira bien el remitente y contesta otra vez.', 'bad'); }
  if (!c.ok.test(t)) { son.mal(); return linea(`${c.de}: «No es eso. ¿Puedes revisarlo?»`, 'warn'); }
  if (c.id === 'm12') { S.final = /publi/.test(t) ? 'publicar' : 'denunciar'; linea(); await pon(FINALES[S.final], 'hi', 60); }
  await logra(i); if (c.id === 'm12') { linea(); linea(' FIN DE LA HISTORIA ', 'inv'); await pon(`Has resuelto los ${CASOS.length} casos de Nodo Cero con el rango ${rango()}.\nPuedes seguir con contratos, repasar apuntes.txt o buscar el otro final con reiniciar.`); }
}
// Guía inicial: cada paso espera a que uses el comando
const GUIA = [
  [/^whoami$/, () => 'PASO 1 de 11. Esto es una terminal: escribes una orden y el equipo responde.\nEmpecemos por saber quién eres. Escribe: whoami'],
  [/^ls/, () => 'PASO 2. ls (list) muestra los archivos de la carpeta en la que estás. Escribe: ls'],
  [/^cat .*leeme/, () => 'PASO 3. cat enseña lo que hay dentro de un archivo. Escribe: cat leeme.txt'],
  [/^man /, () => 'PASO 4. ¿Dudas con un comando? man abre su manual. Pruébalo con: man nmap'],
  [/^mail 1/, () => 'PASO 5. Los encargos llegan por correo. Lee el primero con: mail 1'],
  [/^nmap .*practicas/, () => 'PASO 6. nmap mira qué puertos (puertas) tiene abiertos un equipo. Escribe: nmap practicas.faro.nodo'],
  [() => act()?.h === 'practicas.faro.nodo', () => 'PASO 7. El puerto 22 es ssh: sirve para entrar en otro equipo con usuario y clave.\nEscribe: ssh aprendiz@practicas.faro.nodo   y después la clave: faro2049'],
  [/^ls/, () => 'PASO 8. ¡Estás dentro! Fíjate en que ha cambiado el nombre antes del $. Mira qué hay: ls'],
  [/^cat .*bienvenida/, () => 'PASO 9. Lee el archivo: cat bienvenida.txt'],
  [/^exit/, () => 'PASO 10. Ya tienes el código. Desconéctate con: exit'],
  [/^mail -r/, () => 'PASO 11. Contesta a Marta con el código. -r significa responder. Escribe: mail -r 1 FARO-7'],
];
async function guia(t) { if (S.guia >= GUIA.length || S.hechos) return; const g = GUIA[S.guia]; if (t != null && !(g[0].test ? g[0].test(t) : g[0]())) return; if (t != null) S.guia++; guardar(); if (S.guia >= GUIA.length || S.hechos || ask) return; linea(); await pon(GUIA[S.guia][1](), 'warn'); }
async function ejecuta(t) {
  if (busy) return; t = t.trim(); const q = ask, pw = q && /contraseña/.test(q.t); linea(prompt() + ' ' + (pw ? '*'.repeat(t.length) : t), 'dim'); if (!t && !q) return; busy = true; saltar = false; stop = false; chips(); let bien = true, k;
  try {
    if (q) { ask = null; await q.f(t); }
    else {
      if (hist.at(-1) !== t) hist.push(t); hi = hist.length; const cmd = t.split('|').map(p => [...p.trim().matchAll(/"([^"]*)"|'([^']*)'|\S+/g)].map(m => m[1] ?? m[2] ?? m[0])).map(p => p[0] === 'sudo' && p.length > 1 ? p.slice(1) : p), n = c => ALIAS[c?.toLowerCase()] || c?.toLowerCase(); k = n(cmd[0][0]); if (cmd.some(p => !p.length)) throw 'Falta un comando junto a |';
      if (FILT[k]) { let r = null; for (const p of cmd) { const f = FILT[n(p[0])]; if (!f) throw `${p[0]} no admite | en este juego`; r = f(p.slice(1), r); } await pon(r || '(sin resultados)'); }
      else if (Object.hasOwn(C, k)) await C[k](cmd[0].slice(1)); else if (k === 'responder') await responde(cmd[0].slice(1)); else if (k === 'claves') await pon(lee('~/claves.txt')); else if (VIEJO[k]) throw `Ese comando ahora es el de Linux: ${VIEJO[k]}. Escribe: man ${VIEJO[k]}`; else { bien = false; son.mal(); linea(`bash: ${cmd[0][0]}: orden no encontrada. Escribe help`, 'warn'); }
    }
  } catch (e) { bien = false; if (typeof e !== 'string') { console.error(e); e = 'Algo ha fallado. Prueba otra vez.'; } son.mal(); linea(e, 'warn'); }
  // La primera vez que usas un comando, se explica qué ha pasado
  if (bien && MAN[k] && !S.vis.includes(k) && k !== 'man' && k !== 'clear') { S.vis.push(k); linea(`[${k}] ${k === 'msfconsole' ? 'Metasploit reúne pruebas de fallos conocidos. Lo usan los auditores para confirmar que un fallo es real.' : MAN[k][3].split('\n')[0]}`, 'dim'); }
  if (trasDuelo) { const e = trasDuelo; trasDuelo = null; await espera(900); await suceso(e); }
  if (bien) await guia(q ? '' : t.toLowerCase().replace(/^correo/, 'mail'));
  busy = false; guardar(); panel(); out.scrollTop = out.scrollHeight;
}

const usuarios = () => [...new Set(S.mail.filter(m => m.r && !m.ok).flatMap(m => [...caso(m.k).txt.matchAll(/(?:usuario es|usuario:|Usuario:|usuario|como) ([a-z]+)/g)].map(x => x[1])).filter(x => !['es', 'y', 'director'].includes(x)))];
// ---------- Botones: completan el comando sin teclado ----------
function sugiere(v) {
  const p = v.trimStart().split('|').pop().trimStart().split(/\s+/); if (p[0] === 'sudo') p.shift(); const k = ALIAS[p[0]] || p[0] || '', u = p.at(-1) ?? '', pre = v.slice(0, v.length - u.length), ini = l => [...new Set(l)].filter(x => x.toLowerCase().startsWith(u.toLowerCase()) && x !== u), R = (l, go = true, fin = '') => ini(l).map(x => ({ t: x, v: pre + x + fin, go })), eq = () => [...S.know].reverse(), tubo = v.includes('|');
  const arch = (soloDir, go = true, fin = '') => { const i = u.lastIndexOf('/') + 1, b = u.slice(0, i); let l = []; try { l = lista(ruta(b || '.')); } catch {} return ini(l.filter(x => (u.slice(i)[0] === '.' || x[0] !== '.' || hist.slice(-6).some(h => /^ls -\w*a/.test(h))) && (!soloDir || x.endsWith('/'))).map(x => b + x)).map(x => ({ t: x, v: pre + x + (x.endsWith('/') ? '' : fin), go: go && (soloDir || !x.endsWith('/')) })); };
  const dic = ['wordlists/basico.txt', ...(S.items.diccionario ? ['wordlists/grande.txt'] : [])], usu = usuarios();
  if (p.length < 2) {
    if (v) return R(tubo ? Object.keys(FILT) : [...Object.keys(MAN), ...Object.keys(EXTRA), 'help'], false).map(x => SOLO.includes(x.t) ? { ...x, go: true } : { ...x, v: x.v + ' ' });
    const g = S.guia < GUIA.length && !S.hechos ? [['whoami'], ['ls'], ['cat'], ['man'], ['mail 1'], ['nmap'], ['ssh'], ['ls'], ['cat'], ['exit'], ['mail -r 1 ']][S.guia] : [], c = actual(), nu = S.mail.findIndex(m => !m.r), G = g.map(x => x === 'ls' || x === 'mail 1' ? { t: x, v: x, go: true } : / $/.test(x) ? { t: x.trim(), v: x } : cm(x));
    if (!act() && (duelo || pendiente('m13'))) return [...(duelo ? [] : ['who']), 'ps aux', 'ss -tn', 'crontab -l', ...(duelo ? ['kill', 'sudo ufw deny from', 'rm'] : []), 'mail', 'pista', 'man', 'nmap', 'ssh', 'cat', 'casa', 'contratos', 'help'].map(cm);
    if (act()?.h === CEN) return ['ps aux', 'cat', 'kill', 'sha256sum -c sumas.txt', 'cp', 'ls', 'exit', 'pista', 'man'].map(cm);
    if (act()) { const h = hosts()[act().h]; return [...G, ...['ls', 'cat', 'cd', 'grep', 'exit', ...(h.lan ? ['nmap', 'ssh'] : []), 'scp', ...(h.block ? ['sudo ufw deny from'] : []), ...(h.vuln ? ['sudo apt upgrade ' + h.vuln.prog] : []), ...(act().h === 'camara.museo.nodo' ? ['passwd'] : []), 'tail', 'find', 'man', 'pista'].map(cm)]; }
    return [...G, ...(nu >= 0 ? [{ t: 'mail ' + (nu + 1), v: 'mail ' + (nu + 1), go: true }] : []), { t: 'mail', v: 'mail', go: true }, ...(c && c.ok ? [{ t: `mail -r ${c.i + 1}`, v: `mail -r ${c.i + 1} ` }] : []), ...['nmap', 'ssh', 'cat', 'curl', 'hydra', 'pista', 'man', 'whois', 'apt', ...(S.hechos > 2 ? ['contratos'] : []), 'casa', 'john', 'nc', 'gobuster', 'searchsploit', 'msfconsole', 'echo', 'ls', 'ping', 'dig', 'help'].map(cm)];
  }
  const a = p.slice(1), n = a.length; if (k === 'kill') return R(((act() ? virus?.vis && virus.ps : duelo?.vis.ps && duelo.ps) || []).map(x => '' + x[1])); if (k === 'rm') return R(((duelo?.vis.cron && duelo.cron) || []).map(x => x[1].split(' ')[0])); if (k === 'ps') return R(['aux']); if (k === 'ss') return R(['-tn']); if (k === 'crontab') return R(['-l']); if (k === 'casa') return n === 1 ? R(['mejorar'], false, ' ') : R(Object.keys(CASA));
  if (k === 'cp') return n === 1 ? R(['copia/*.mod', ...Object.keys(MODULOS).map(x => `copia/${x}.mod`)], false, ' ') : R(['.']); if (k === 'sha256sum') return [...R(['-c'], false, ' '), ...arch(false)]; if (k === 'man') return R(Object.keys(MAN)); if (k === 'mail') return n > 1 ? (a[0] === '-r' && n === 2 ? R(S.mail.map((m, i) => m.ok ? '' : '' + (i + 1)).filter(Boolean), false, ' ') : []) : [...R(S.mail.map((_, i) => '' + (i + 1)).reverse()), ...R(['-r'], false, ' ')];
  if (k === 'nmap') return [...(n === 1 ? R(['-sV'], false, ' ') : []), ...R(act() && hosts()[act().h].lan ? ['10.0.0.0/24', ...eq()] : eq())]; if (['curl', 'whois', 'ping', 'dig'].includes(k)) return R(eq());
  if (k === 'nc') return n === 1 ? R(eq(), false, ' ') : R(['4444']); if (k === 'ssh') return u.includes('@') ? R(eq().map(x => u.split('@')[0] + '@' + x)) : [...R(Object.keys(S.creds).reverse()), ...R(usu.map(x => x + '@'), false)];
  if (k === 'hydra') return n % 2 && n < 4 ? R([n === 1 ? '-l' : '-P'], false, ' ') : n === 2 ? R(usu, false, ' ') : n === 4 ? R(dic, false, ' ') : R(eq().map(x => 'ssh://' + x)); if (k === 'john') return n === 1 ? R(dic.map(x => '--wordlist=' + x), false, ' ') : arch(false);
  if (k === 'gobuster') return n === 1 ? R(['dir'], false, ' ') : n === 2 ? R(['-u'], false, ' ') : n === 3 ? R(eq(), false, ' ') : n === 4 ? R(['-w'], false, ' ') : R(dic); if (k === 'searchsploit') return R(Object.keys(VULNS)); if (k === 'apt') return n === 1 ? [...R(['list']), ...R(['install'], false, ' ')] : R(act() ? ['archivox'] : Object.keys(CARO)); if (k === 'ufw') return n > 2 ? R(((!act() && duelo?.vis.ss && duelo.ss) || []).map(x => x[0])) : R([['deny'], ['from']][n - 1] || [], false, ' '); if (k === 'color') return R(colores()); if (k === 'dificultad') return R(Object.keys(DIF));
  if (k === 'cd') return [...R(['..', '~']), ...arch(true)]; if (k === 'ls') return [...R(['-a']), ...arch(true)]; if (k === 'scp') return n === 1 ? arch(false, false, ' ') : R(['tu@nodo:']); if (k === 'find') return R([['/'], ['-name'], ['leeme', 'txt', 'log']][n - 1] || [], n === 3, n < 3 ? ' ' : '');
  const pipe = tubo ? [] : [{ t: '|', v: v.trimEnd() + ' | ' }]; if (k === 'grep') return n === 1 ? R(['FALLO', 'ENTRA'], false, tubo ? '' : ' ') : u ? [...arch(false), ...pipe] : [...R(Object.keys(fs()).filter(f => f.endsWith('.log'))), ...arch(false)]; if (k === 'wc') return R(['-l']); if (k === 'uniq') return R(['-c']); if (k === 'base64') return R(['-d'], tubo, tubo ? '' : ' '); if (k === 'caesar') return tubo ? R(Array.from({ length: 25 }, (_, i) => '' + (i + 1))) : arch(false); if (FILT[k]) return [...(k === 'echo' ? [] : arch(false)), ...(u ? pipe : [])]; return [];
}
const SOLO = ['casa', 'revancha', 'who', 'ps aux', 'ss -tn', 'crontab -l', 'sha256sum -c sumas.txt', 'whoami', 'pwd', 'exit', 'pista', 'llamar', 'contratos', 'tutorial', 'help', 'sonido', 'musica', 'clear', 'reiniciar', 'history', 'passwd', 'msfconsole', 'mail'], cm = x => ({ t: x, v: SOLO.includes(x) || /upgrade /.test(x) ? x : x + ' ', go: SOLO.includes(x) || /upgrade /.test(x) });
function chips() {
  const b = (t, f, c) => { const e = document.createElement('button'); e.type = 'button'; e.textContent = t; if (c) e.className = c; e.onclick = () => { audio(); f(); }; return e; }; $('ok').textContent = busy ? 'Parar' : 'Enviar';
  if (busy) return $('chips').replaceChildren(); const l = (ask ? ask.s?.(inp.value) || [] : sugiere(inp.value)).slice(0, 40).map(s => b(s.t, () => teclea(s.v, s.go), s.go ? 'go' : '')); if (inp.value) l.unshift(b('Borrar', () => { inp.value = ''; chips(); })); $('chips').replaceChildren(...l); $('chips').scrollLeft = 0;
}
// Los botones escriben letra a letra, con su sonido de teclado
let tecleando = 0;
async function teclea(v, go = true) { if (busy) return; const id = ++tecleando, a = inp.value; let b = 0; while (b < a.length && a[b] === v[b]) b++; for (let i = b + 1; i <= v.length && !rapido; i++) { inp.value = v.slice(0, i); v[i - 1] === ' ' ? tecla(true) : tecla(); await new Promise(r => setTimeout(r, v.length - b > 22 ? 16 : 34)); if (id !== tecleando || busy) return; } inp.value = v; if (go) { son.enter(); return meter(v); } chips(); }
const meter = t => { if (busy) return; inp.value = ''; return ejecuta(t); };
$('f').onsubmit = e => { e.preventDefault(); audio(); if (busy) { stop = saltar = true; return; } son.enter(); tecleando++; meter(inp.value); };
let largo = 0; inp.oninput = () => { tecleando++; inp.value.at(-1) === ' ' && inp.value.length > largo ? son.enter() : son.tecla(); largo = inp.value.length; chips(); };
inp.onkeydown = e => {
  if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); hi = Math.max(0, Math.min(hist.length, hi + (e.key === 'ArrowUp' ? -1 : 1))); inp.value = hist[hi] || ''; chips(); }
  else if (e.key === 'Tab') { const s = !ask && sugiere(inp.value)[0]; if (s && inp.value) { e.preventDefault(); inp.value = s.v; chips(); } } else if (e.key === 'c' && e.ctrlKey && busy) stop = saltar = true;
};
out.onclick = () => { audio(); if (busy) saltar = true; else if (matchMedia('(pointer:fine)').matches && !getSelection().toString()) inp.focus(); };
addEventListener('pointerdown', audio, true); const alto = () => { document.body.style.height = visualViewport.height + 'px'; out.scrollTop = out.scrollHeight; }; window.visualViewport?.addEventListener('resize', alto);

// ---------- Ventanas: cada herramienta compone un comando de verdad ----------
let vent = null, entrar = () => {};
const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; }, bt = (x, f) => { const b = el('button', 'bt', x); b.type = 'button'; b.onclick = () => { audio(); golpe(2200, .03, .3, 1); bip(700, .03, .03); f(); }; return b; };
function cierra() { const v = vent; vent = null; v?.remove(); v?.fin?.(); }
function ventana(t, ...hijos) {
  cierra(); const w = el('section', 'win'), b = el('div', 'bar'), x = el('button', '', 'X'), c = el('div', 'cuerpo'); w.setAttribute('role', 'dialog'); w.setAttribute('aria-label', t); x.type = 'button'; x.setAttribute('aria-label', 'Cerrar'); x.onclick = cierra; b.append(el('i'), el('i'), el('b', '', `=[ ${t} ]=`), el('i'), x); c.append(...hijos); w.append(b, c); document.body.append(w); vent = w;
  b.onpointerdown = e => { if (e.target === x) return; const q = w.getBoundingClientRect(), dx = e.clientX - q.left, dy = e.clientY - q.top; b.setPointerCapture(e.pointerId); b.onpointermove = m => { w.style.transform = 'none'; w.style.left = Math.max(0, Math.min(innerWidth - q.width, m.clientX - dx)) + 'px'; w.style.top = Math.max(0, Math.min(innerHeight - 40, m.clientY - dy)) + 'px'; }; b.onpointerup = b.onpointercancel = () => { b.onpointermove = null; }; };
  if (matchMedia('(pointer:fine)').matches) c.querySelector('input,select,.bt')?.focus(); return c;
}
function mensaje(t, x) { if (rapido) return; ventana('Mensaje', el('div', 'inv', ` ${t} `), el('pre', '', x), bt('Aceptar', cierra)); }
const manda = v => { cierra(); if (busy) return; if (ask) { ask = null; linea('^C', 'dim'); } if (matchMedia('(pointer:fine)').matches) inp.focus(); return teclea(v); };
// campos: [nombre, opciones o texto inicial]
function herramienta(t, campos, arma, ay) {
  const cs = campos.map(([, o]) => { if (!Array.isArray(o)) { const e = el('input'); e.value = o; e.autocapitalize = 'none'; e.autocomplete = 'off'; e.spellcheck = false; return e; } const e = el('select'); for (const v of o.length ? o : ['']) { const q = el('option', '', v || '(nada todavía)'); q.value = v; e.append(q); } return e; });
  const pre = el('pre', 'cmd'), go = bt('Ejecutar', () => manda(arma(...cs.map(c => c.value.trim())))), ver = () => { pre.textContent = '$ ' + arma(...cs.map(c => c.value.trim() || '…')); go.disabled = cs.some((c, i) => !c.value.trim() && campos[i][2] !== 0); go.style.opacity = go.disabled ? .45 : 1; };
  const ls = campos.map(([n], i) => { const l = el('label', '', n); cs[i].oninput = ver; cs[i].onkeydown = e => { if (e.key === 'Enter' && !go.disabled) go.click(); }; l.append(cs[i]); return l; }); ver(); ventana(t, el('pre', 'dim', ay), ...ls, pre, go);
}
function buzon(i) {
  if (i == null) { const l = el('div', 'lista caja'); S.mail.forEach((m, k) => { const b = el('button', m.r ? '' : 'n', `${m.ok ? '✓' : m.r ? '·' : 'N'} ${k + 1}  ${caso(m.k).as}`); b.type = 'button'; b.onclick = () => { golpe(2200, .03, .3, 1); buzon(k); }; l.prepend(b); }); return ventana('Correo', S.mail.length ? l : el('pre', '', 'No hay correo.')); }
  const m = S.mail[i], c = caso(m.k); marca(i); panel(); const caja = el('pre', 'caja', `De:     ${c.de}\nAsunto: ${c.as}\n${'─'.repeat(24)}\n${num(c.txt, i)}` + (c.files ? `\n\nAdjuntos: ${Object.keys(c.files).map(f => 'adjuntos/' + f).join('  ')}` : '')), f = el('div', 'fila'); f.append(bt('Todos', () => buzon()));
  if (!m.ok && c.ok) { const t = el('input'), v = () => t.value.trim() && manda(`mail -r ${i + 1} ${t.value.trim()}`); t.placeholder = 'Tu respuesta'; t.setAttribute('aria-label', 'Tu respuesta'); t.autocapitalize = 'none'; t.onkeydown = e => { if (e.key === 'Enter') v(); }; f.append(t, bt('Responder', v)); } else f.append(bt('Cerrar', cierra));
  ventana('Correo', caja, f); if (!busy) guia('mail ' + (i + 1)).then(panel);
}
function ajustes() {
  const f = (...b) => { const d = el('div', 'fila'); d.append(...b); return d; }, y = g => () => { g(); guardar(); musica(); panel(); ajustes(); };
  ventana('Ajustes', el('div', '', 'Color de la pantalla'), f(...colores().map(c => bt((S.color === c ? '● ' : '') + (c === 'ambar' ? 'ámbar' : c), y(() => { S.color = c; })))), el('div', '', 'Dificultad: ' + DIF[S.dif][3].toLowerCase()), f(...Object.entries(DIF).map(([k, d]) => bt((S.dif === k ? '● ' : '') + d[0], y(() => { S.dif = k; })))), el('div', '', 'Imagen del códec'), f(...Object.entries(IMG).map(([k, n]) => bt((S.img === k ? '● ' : '') + n, y(() => { S.img = k; })))), el('div', '', 'Audio'), f(bt('Sonido: ' + (S.snd ? 'sí' : 'no'), y(() => { S.snd = !S.snd; })), bt('Música: ' + (S.mus ? 'sí' : 'no'), y(() => { S.mus = !S.mus; }))), el('div', '', 'Escuchar'), f(bt('Módem', () => son.modemLargo()), bt('Miku', () => { [0, 2, 4, 3, 5, 7, 4, 5].forEach((c, i) => setTimeout(() => son.habla('', c), i * 96)); }), bt('Sirena', () => son.alarma(.3)), bt('Teléfono', () => son.timbre())), el('div', '', 'Partida'), f(bt('Empezar de cero…', () => { cierra(); if (!busy) { ask = null; meter('reiniciar'); } }))); vent.fin = () => ['modem', 'sirena', 'timbre'].forEach(k => (k === 'sirena' && rastro) || corta(k));
}
// ---------- Códec: las llamadas de Miku ----------
const pistaMiku = () => { const c = actual(); if (!c) return S.mail.some(m => !m.r) ? 'Tienes un correo sin leer. Ábrelo y te ayudo.' : 'Todo tranquilo por aquí. Si te aburres, escribe contratos.'; const n = S.pista[c.id] || 0; S.pista[c.id] = (n + 1) % c.pistas.length; guardar(); return `Sobre «${c.as}»: ${num(c.pistas[n], c.i)}`; };
const retrato = () => { const c = el('canvas'); c.width = MIKU.W; c.height = MIKU.H; c.setAttribute('aria-hidden', 'true'); return c; };
const IMG = { anon: 'Anónimo', cara: 'Avatares', audio: 'Solo audio' };
function suena() { // Teléfono sonando
  const k = S.llam; S.llam = ''; S.perdida = k; guardar(); let n = 0; const rin = () => { if (++n > 5) return cierra(); son.timbre(); }, a = bt('Contestar', () => { S.perdida = ''; guardar(); codec(LLAMADAS[k], k === 'm13'); }), f = el('div', 'fila'); f.append(a, bt('Ahora no', cierra));
  ventana('Llamada', el('div', 'inv', ' LLAMADA ENTRANTE '), el('pre', '', 'Frecuencia 128.56 · MIKU'), f); rin(); const id = setInterval(rin, 3400); vent.fin = () => { clearInterval(id); corta('timbre'); if (S.perdida) linea('Llamada perdida de Miku. Para hablar con ella: llamar', 'warn'); };
}
function codec(frases, mal) {
  const m = retrato(), t = retrato(), med = el('div', 'medidor'), tx = el('pre', 'dice'), sig = bt('Siguiente', () => avanza()), f = el('div', 'fila'), fila = el('div', 'codec'), lado = (c, n) => { const d = el('figure'); d.append(c, el('figcaption', '', n)); return d; }, onda = el('canvas', 'onda'), nom = () => fila.querySelector('figcaption'), ms = []; for (let i = 0; i < 8; i++) { const b = el('i'); b.style.width = 30 + i * 9 + '%'; ms.push(b); med.prepend(b); }
  const ce = el('div', 'centro'); ce.append(med, el('b', '', '128.56'), el('small', '', 'CÓDEC')); onda.width = 300; onda.height = 60; const im = bt('', () => { const l = Object.keys(IMG); S.img = l[(l.indexOf(S.img) + 1) % l.length]; guardar(); son.estatica(.06, .2); aplica(); }), aplica = () => { im.textContent = 'Imagen: ' + IMG[S.img].toLowerCase(); fila.classList.toggle('solo', S.img === 'audio'); }; aplica(); fila.append(lado(m, 'MIKU'), onda, ce, lado(t, S.alias || 'TÚ')); f.append(sig, im, bt('Colgar', cierra)); ventana('Códec', fila, tx, f); vent.classList.add('ancha'); S.fl.miku = 1; guardar(); son.codec(); son.estatica(.09, .8);
  let i = 0, k = 0, q = 0, ojo = 1, raf = 0, prox = 130; const quieto = matchMedia('(prefers-reduced-motion:reduce)').matches; const malo = () => frases[i]?.[0] === '#', txt = () => frases[i].replace(/^#/, '').replaceAll('{a}', S.alias || 'agente'), fin = () => k >= txt().length, avanza = () => { if (!fin()) { k = txt().length; return; } if (++i >= frases.length) return cierra(); k = 0; if (malo()) son.grazna(); };
  const id = setInterval(() => { if (document.hidden) return; q++; if (i >= frases.length) return; if (!fin() && q > 26) { k++; if (k % 3 === 0 && /[\p{L}\d]/u.test(txt()[k - 1])) son.habla(malo() ? 'cuervo' : mal ? 'mal' : '', txt().charCodeAt(k - 1)); } const hab = !fin() && q > 26; ojo = q % 110 < 4 ? 0 : 1; const b = hab && !/[.,:;¿?!¡ ]/.test(txt()[k - 1] || ' ') ? 1 + (q >> 2) % 2 : 0;
    // La señal entra con mucha interferencia, se aclara y sufre ráfagas de vez en cuando
    if (q > prox) { prox = q + 90 + Math.random() * 150; raf = 7 + Math.random() * 8 | 0; if (!quieto) son.estatica(.035, .18); } if (raf > 0) raf--; const lim = quieto ? .05 : mal ? .3 : .1, fz = quieto ? lim : Math.max(lim, 1 - q / 26, raf ? .3 + Math.random() * .3 : 0), seg = quieto ? 0 : q * .032;
    if (q % 2 === 0) { const an = S.img !== 'cara'; if (S.img === 'audio') { const g = onda.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, 300, 60); g.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--b'); for (let x = 0; x < 300; x += 4) { const h = 1 + (hab ? 26 : 2) * Math.abs(Math.sin(x * .05 + q * .21) * Math.sin(x * .017 - q * .13)) * (.6 + Math.random() * .6) + (mal ? Math.random() * 9 : 0); g.fillRect(x, 30 - h, 3, h * 2); } return pie(hab); } nom().textContent = malo() ? 'CUERVO' : mal ? 'M1KU' : 'MIKU'; MIKU.pinta(m, malo() ? 2 : ojo, malo() ? 0 : b, S.color, seg, fz, an, mal && !quieto); MIKU.pinta(t, -1, 0, S.color, seg + 1.7, Math.max(quieto ? .05 : .1, 1 - q / 20, raf ? .22 : 0), an); } pie(hab); }, 32), pie = hab => { if (i >= frases.length) return; if (q % 3 === 0) { const nv = hab ? 3 + Math.random() * 5 : 1 + Math.random() * 1.5; ms.forEach((e, j) => e.classList.toggle('on', j < nv)); } tx.textContent = txt().slice(0, k); sig.textContent = !fin() ? 'Saltar' : i === frases.length - 1 ? 'Terminar' : 'Siguiente'; }; vent.fin = () => { clearInterval(id); son.estatica(.07, .16); };
}
setInterval(() => { if (S.llam && !vent && !busy && !ask && !act() && !rapido && !document.hidden && !document.getElementById('intro')) suena(); }, 900);
function info() { const h = [el('pre', 'dim', 'Toca un comando para abrir su manual.')]; for (const g in GR) { const d = el('div', 'fila'); d.append(...GR[g].map(c => { const b = bt(c, () => manda('man ' + c)); b.style.flex = '0 0 auto'; b.style.padding = '2px 14px'; return b; })); h.push(el('div', 'hi', g), d); } ventana('Ayuda', ...h); }
function abre(k) {
  const eq = [...S.know].reverse(), dic = ['wordlists/basico.txt', ...(S.items.diccionario ? ['wordlists/grande.txt'] : [])], us = usuarios().at(-1) || '';
  if (k === 'Nmap') herramienta('Nmap', [['Equipo', act() && hosts()[act().h].lan ? ['10.0.0.0/24', ...eq] : eq], ['Versiones', ['sí', 'no']]], (h, v) => /^10\.0\.0\.0/.test(h) ? 'nmap -sn ' + h : `nmap ${v === 'sí' ? '-sV ' : ''}${h}`, 'Descubre los puertos abiertos de un equipo.');
  else if (k === 'Hydra') herramienta('Hydra', [['Usuario', us], ['Equipo', eq], ['Diccionario', dic]], (u, h, d) => `hydra -l ${u} -P ${d} ssh://${h}`, 'Prueba una lista de claves contra ssh.');
  else if (k === 'SSH') herramienta('SSH', [['Usuario', us], ['Equipo', eq]], (u, h) => `ssh ${u}@${h}`, 'Abre una terminal en otro equipo. Después te pedirá la clave.');
  else if (k === 'SCP') herramienta('SCP', [['Archivo', act() ? lista(cwd).filter(x => !x.endsWith('/')) : []]], f => `scp ${f} tu@nodo:`, act() ? 'Copia a tu equipo un archivo de esta carpeta.' : 'Conéctate antes a un equipo con SSH.');
  else if (k === 'Curl') herramienta('Curl', [['Equipo', eq], ['Ruta', '/', 0]], (h, r) => `curl ${h}${r === '/' || r === '…' ? '' : '/' + r.replace(/^\//, '')}`, 'Descarga una página web como texto.');
  else if (k === 'John') herramienta('John', [['Archivo', S.mail.filter(m => m.r).flatMap(m => caso(m.k).hash ? Object.keys(caso(m.k).files).map(f => '~/adjuntos/' + f) : []).reverse()], ['Diccionario', dic]], (f, d) => `john --wordlist=${d} ${f}`, 'Averigua la clave que hay detrás de un hash.');
}
for (const [t, f, id] of [['Correo 0', () => buzon(), 't-correo'], ['Casa', () => casa()], ['Nmap'], ['Hydra'], ['Colgar', () => manda('exit')], ['Ajustes', ajustes, 'a1'], ['SSH'], ['SCP'], ['Curl'], ['John'], ['Miku', () => manda('llamar')], ['Ayuda', info, 'a2']]) { const b = bt(t, f || (() => abre(t))); if (id) b.id = id; $('tools').append(b); }
addEventListener('keydown', e => { if (e.key === 'Escape') cierra(); });
// Portada: lluvia de letras y tu nombre de hacker
function portada() {
  if (rapido) return; return new Promise(ok => {
    const d = el('div'), cv = el('canvas'), f = el('form'), n = el('input'), b = el('button', 'bt', 'Entrar'), h = el('h1'); d.id = 'intro'; h.append('NODO', el('br'), 'CERO'); n.value = S.alias; n.maxLength = 10; n.placeholder = 'Tu nombre de hacker'; n.setAttribute('aria-label', 'Tu nombre de hacker'); n.autocomplete = 'off'; f.append(n, b); d.append(cv, h, el('p', 'dim', 'Un juego. Todas las redes son ficticias.'), f); document.body.append(d);
    const g = cv.getContext('2d'), L = 'NODOCERO01', col = getComputedStyle(document.documentElement).getPropertyValue('--g'); let y = []; const pinta = () => { if (!d.isConnected) return; if (cv.width !== innerWidth || cv.height !== innerHeight) { cv.width = innerWidth; cv.height = innerHeight; y = Array.from({ length: Math.ceil(innerWidth / 26) }, () => Math.random() * innerHeight / 26 | 0); } g.fillStyle = 'rgba(0,0,0,.12)'; g.fillRect(0, 0, cv.width, cv.height); g.fillStyle = col; g.globalAlpha = .5; g.font = '26px VT323,monospace'; y.forEach((v, i) => { g.fillText(L[(v + i) % L.length], i * 26, v * 26); y[i] = v * 26 > innerHeight && Math.random() < .06 ? 0 : v + 1; }); g.globalAlpha = 1; if (!matchMedia('(prefers-reduced-motion:reduce)').matches) setTimeout(pinta, 75); }; pinta();
    entrar = v => { S.alias = (v ?? n.value).trim().slice(0, 10) || 'anonimo'; guardar(); d.remove(); ok(); }; f.onsubmit = e => { e.preventDefault(); audio(); entrar(); }; if (matchMedia('(pointer:fine)').matches) n.focus();
  });
}
async function inicio() {
  busy = true; panel(); await portada(); panel(); son.arranque(); if (S.mail.some(m => m.k === 'm2' && m.ok) && !S.fl.miku) S.llam = 'm2'; await pon(' _  _  ___  ___   ___\n| \\| |/ _ \\|   \\ / _ \\\n| .` | (_) | |) | (_) |\n|_|\\_|\\___/|___/ \\___/  CERO', 'hi', 60); linea(); await pon('Memoria ........ correcta\nRed simulada ... correcta\nMódem .......... conectado', 'dim', 160); linea();
  if (!S.mail.length) { await pon('Trabajas en la agencia Faro: buscas fallos de seguridad con permiso de sus dueños. Todo lo que verás aquí es ficticio.'); linea('Escribe los comandos o toca los botones de abajo: escriben por ti.', 'dim'); await espera(500); await llega('m1'); await guia(); }
  else { linea(`Hola de nuevo, ${S.alias}. Casos resueltos: ${S.hechos}.`); const c = actual(); if (c) linea('Pendiente: ' + c.obj, 'dim'); const hay = (c, ok) => S.mail.some(m => m.k === c.id && (!ok || m.ok)), s = CASOS.find((c, i) => i && !hay(c) && hay(CASOS[i - 1], true)); if (s) await llega(s.id); }
  busy = false; panel(); if (matchMedia('(pointer:fine)').matches) inp.focus();
}
if (S.hechos) S.guia = GUIA.length;
window.juego = { son, audio, codec, get llam() { return S.llam; }, run: meter, teclea, get S() { return S; }, get busy() { return busy; }, get rastro() { return rastro; }, get duelo() { return duelo; }, get virus() { return virus; }, casa, get pines() { return pines; }, sugiere, reloj, rapido: v => { rapido = v; }, musica: () => mg?.gain.value, get ventana() { return vent; }, abre, buzon, entrar: v => entrar(v), back: () => { if (vent) { cierra(); return true; } if (busy) { stop = saltar = true; return true; } if (ask) { ask = null; panel(); return true; } if (inp.value) { inp.value = ''; chips(); return true; } if (act()) { meter('exit'); return true; } return false; } };
out.replaceChildren(); inicio();
// En la app el sonido puede empezar sin tocar la pantalla
if (location.host === 'appassets.androidplatform.net') audio();
}
