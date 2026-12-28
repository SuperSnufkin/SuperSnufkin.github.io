// Guardabosques: FPS para tableta. Todo el mundo se genera por código.
const $ = id => document.getElementById(id);
let T;
try { T = await import('./three.module.min.js'); }
catch { $('levels').innerHTML = '<p>No se pudo cargar el motor 3D. Revisa la conexión y vuelve a abrir la página.</p>'; throw new Error('three'); }

// ---------- Niveles ----------
const LEVELS = [
  { name: 'Amanecer', n: 5, max: 2, gap: 6, throwers: 0, top: '#5f9fd0', low: '#ffd2a1', sun: '#ffd9a8', si: 2.6, hi: 1.5, far: 105, dir: [-40, 28, -30], tip: 'Busca las flechas rojas: marcan a los incendiarios' },
  { name: 'Mediodía', n: 8, max: 3, gap: 5, throwers: 0, top: '#2f8fdc', low: '#c5ecf5', sun: '#fff4da', si: 3, hi: 1.8, far: 120, dir: [25, 60, 20], tip: 'Mojar a un incendiario le apaga la antorcha' },
  { name: 'Niebla', n: 10, max: 4, gap: 5, throwers: .25, runners: .15, top: '#93aeb0', low: '#cfdcd6', sun: '#e9f0e6', si: 1.5, hi: 1.9, far: 48, dir: [10, 50, -20], tip: 'Los de rojo lanzan cócteles molotov. ¡Muévete!' },
  { name: 'Atardecer', n: 11, max: 4, gap: 6, throwers: .22, runners: .2, top: '#54407f', low: '#ff9a5c', sun: '#ffb070', si: 2.5, hi: 1.2, far: 100, dir: [45, 16, 20], tip: 'Moja los árboles sanos: tardan más en prender' },
  { name: 'Noche', n: 13, max: 5, gap: 5, throwers: .25, runners: .2, boss: [3], night: true, top: '#0b1738', low: '#2c4a70', sun: '#a9c4ff', si: 1.3, hi: 1.0, far: 85, dir: [-20, 45, 30], tip: 'El jefe lleva un lanzallamas. Aguanta muchos dardos' },
  { name: 'Otoño', n: 12, max: 4, gap: 5, throwers: .15, runners: .2, drones: .15, wind: 1.5, autumn: true, top: '#6f93b5', low: '#f3cf9a', sun: '#ffe0a8', si: 2.4, hi: 1.5, far: 100, dir: [-35, 30, 25], tip: 'Hay viento: el fuego salta más. ¡Y llegan drones!' },
  { name: 'Tormenta', n: 13, max: 4, gap: 5, throwers: .2, runners: .2, drones: .1, rain: true, top: '#3a4654', low: '#8697a3', sun: '#c8d6e4', si: 1.1, hi: 1.5, far: 70, dir: [20, 50, 20], tip: 'La lluvia frena el fuego, pero caen rayos' },
  { name: 'Nieve', n: 14, max: 5, gap: 5, throwers: .2, runners: .25, drones: .15, snow: true, top: '#8db4d6', low: '#e6eef5', sun: '#fff1dc', si: 2.2, hi: 1.35, far: 85, dir: [35, 26, -20], tip: 'La nieve te frena un poco. Sigue los colores' },
  { name: 'Luna roja', n: 15, max: 5, gap: 5, throwers: .3, runners: .2, drones: .15, night: true, boss: [4], top: '#25091c', low: '#6b2a33', sun: '#ff9a80', si: 1.6, hi: 1.25, far: 80, dir: [30, 34, -40], tip: 'La noche más peligrosa. Vuelve el jefe' },
  { name: 'Gran incendio', n: 18, max: 6, gap: 4, throwers: .22, runners: .2, drones: .15, boss: [9, 2], fires: 5, top: '#5a3a3a', low: '#e8935a', sun: '#ffb27a', si: 2, hi: 1.3, far: 75, dir: [-30, 22, 30], tip: 'El bosque ya arde y vienen dos jefes. ¡Es el final!' },
  { name: 'Supervivencia', n: Infinity, max: 2, gap: 6, throwers: .2, runners: .2, drones: .12, surv: true, top: '#3f7fb8', low: '#f7dcae', sun: '#ffe6bd', si: 2.6, hi: 1.5, far: 105, dir: [-30, 34, -30], tip: 'Aguanta todo lo que puedas. Cada vez vienen más' },
];
const CAMP = 10, SURV = 10;
const KEY = 'guardabosques.v1';
let save = { stars: [] };
try { save = JSON.parse(localStorage.getItem(KEY)) || save; } catch {}
save.up ||= []; save.best ||= []; save.diff ??= 1; save.sens ??= 1; save.snd ??= true; save.mus ??= true; save.vib ??= true; save.log ||= []; save.st ||= {};
const DIFF = [['Fácil', .6], ['Normal', 1], ['Difícil', 1.35]], SENS = [['Baja', .65], ['Media', 1], ['Alta', 1.5]], hard = () => DIFF[save.diff][1];
const UPS = { mag: ['Cargador grande', '12 dardos en vez de 8'], load: ['Manos rápidas', 'Recargas en la mitad de tiempo'], tank: ['Depósito doble', 'El agua dura casi el doble'], jet: ['Chorro potente', 'Apaga antes y llega más lejos'], run: ['Botas ligeras', 'Corres un 20 % más'], plane: ['Radio de emergencia', 'El avión se carga mucho antes'], hp: ['Traje ignífugo', 'Recibes un 40 % menos de daño'], pow: ['Dardos potentes', 'Un solo dardo duerme a casi todos'], kit: ['Mochila de suministros', 'Encuentras muchos más suministros'], aid: ['Aire fresco', 'Recuperas salud el triple de rápido'] };
const has = k => save.up.includes(k), MAG = () => has('mag') ? 12 : 8, LOAD = () => has('load') ? .6 : 1.2;
const store = () => { try { localStorage.setItem(KEY, JSON.stringify(save)); } catch {} };

// ---------- Utilidades ----------
const { sin, cos, PI, max, min, hypot, random, abs, atan2 } = Math;
const clamp = (v, a, b) => max(a, min(b, v)), lerp = (a, b, t) => a + (b - a) * t;
const rnd = (a, b) => a + random() * (b - a);
const still = matchMedia('(prefers-reduced-motion:reduce)').matches;
let seed = 7; const sr = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const V = (x, y, z) => new T.Vector3(x, y, z);

// ---------- Escena ----------
const renderer = new T.WebGLRenderer({ canvas: $('view'), antialias: true, powerPreference: 'high-performance' });
let ratio = min(devicePixelRatio || 1, 1.5);
renderer.setPixelRatio(ratio);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFSoftShadowMap;
renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.15;
const scene = new T.Scene(); scene.fog = new T.Fog('#fff', 15, 100);
const cam = new T.PerspectiveCamera(72, 1, .05, 400); cam.rotation.order = 'YXZ'; scene.add(cam);
const hemi = new T.HemisphereLight('#fff', '#5a7040', 1.5), sun = new T.DirectionalLight('#fff', 2.5);
sun.castShadow = true; sun.shadow.mapSize.set(1536, 1536); sun.shadow.bias = -.001; sun.shadow.normalBias = .06;
Object.assign(sun.shadow.camera, { left: -32, right: 32, top: 32, bottom: -32, near: 1, far: 160 });
scene.add(hemi, sun, sun.target);
const fireLights = [0, 1].map(() => { const l = new T.PointLight('#ff7a22', 0, 30, 1.5); scene.add(l); return l; });
let baseFov = 70;
const resize = () => { const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false); cam.aspect = w / h; baseFov = w < h ? 84 : 70; cam.fov = baseFov; cam.updateProjectionMatrix(); };
addEventListener('resize', resize); resize();

// Uniformes y ruido que comparten los shaders
const U = { time: { value: 0 }, top: { value: new T.Color() }, low: { value: new T.Color() }, sc: { value: new T.Color() }, sd: { value: V(0, 1, 0) }, night: { value: 0 }, far: { value: 100 }, snow: { value: 0 } };
const NOISE = `float h21(vec2 p){p=fract(p*vec2(123.34,345.45));p+=dot(p,p+34.35);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}
`;
const sky = new T.Mesh(new T.SphereGeometry(300, 32, 20), new T.ShaderMaterial({
  side: T.BackSide, depthWrite: false, fog: false, uniforms: U,
  vertexShader: 'varying vec3 p;void main(){p=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `varying vec3 p;uniform vec3 top,low,sc,sd;uniform float time,night;${NOISE}
  void main(){vec3 n=normalize(p);float d=max(dot(n,sd),0.);vec3 c=mix(low,top,smoothstep(-.02,.6,n.y));
    if(night>.5){vec2 g=vec2(atan(n.x,n.z)*42.,n.y*60.),i=floor(g);float s=h21(i);vec2 o=vec2(h21(i+3.),h21(i+7.))*.6+.2;c+=step(.9,s)*smoothstep(.13,.0,length(fract(g)-o))*(.6+.4*sin(time*2.+s*90.))*smoothstep(.05,.3,n.y);}
    c+=sc*(pow(d,6.)*.12+pow(d,40.)*.3+smoothstep(.9978,.9986,d)*.95);
    if(n.y>.02){vec2 q=n.xz/(n.y+.18)*1.5+vec2(time*.012,0.);float f=vn(q)*.55+vn(q*2.3+4.)*.29+vn(q*5.1)*.16;float a=smoothstep(.5,.78,f)*smoothstep(.02,.22,n.y);
      vec3 k=mix(low*.85,mix(vec3(1.),sc,.45),smoothstep(.45,.8,f+d*.2));if(night>.5)k=top*2.2+sc*.05;c=mix(c,k,a*.8);}
    gl_FragColor=vec4(c,1.);
    #include <colorspace_fragment>
  }` }));
scene.add(sky);

const mat = (c, o) => new T.MeshLambertMaterial({ color: c, flatShading: true, ...o });
const soft = o => new T.MeshPhongMaterial({ vertexColors: true, shininess: 22, specular: '#333', ...o });
// Une geometrías con color por vértice. smooth conserva las normales; grad oscurece la base.
function merge(parts, smooth, grad) {
  const pos = [], nor = [], col = [];
  for (let [g, c] of parts) {
    if (g.index) g = g.toNonIndexed(); if (!smooth) g.computeVertexNormals(); c = new T.Color(c); g.computeBoundingBox();
    const p = g.attributes.position, b = g.boundingBox;
    for (const v of p.array) pos.push(v); for (const v of g.attributes.normal.array) nor.push(v);
    for (let i = 0; i < p.count; i++) { const k = grad ? .55 + .65 * (p.getY(i) - b.min.y) / (b.max.y - b.min.y) : 1; col.push(c.r * k, c.g * k, c.b * k); }
  }
  const m = new T.BufferGeometry();
  m.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); m.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); m.setAttribute('color', new T.Float32BufferAttribute(col, 3));
  return m;
}
const box = (w, h, d, x = 0, y = 0, z = 0) => new T.BoxGeometry(w, h, d).translate(x, y, z);
const cone = (r, h, y, s = 7) => new T.ConeGeometry(r, h, s).translate(0, y, 0);
const cap = (r, l, x = 0, y = 0, z = 0, rx = 0, rz = 0) => new T.CapsuleGeometry(r, l, 4, 10).rotateX(rx).rotateZ(rz).translate(x, y, z);
const ball = (r, x, y, z, sx = 1, sy = 1, sz = 1) => new T.SphereGeometry(r, 14, 10).scale(sx, sy, sz).translate(x, y, z);
const tube = (a, b, l, x, y, z, n = 14) => new T.CylinderGeometry(a, b, l, n).rotateX(PI / 2).translate(x, y, z);
const rough = (g, k) => { const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i), n = sin(Math.round(x * 50) * 1.9 + Math.round(y * 50) * 7.8 + Math.round(z * 50) * 3.7) * 437.5, f = 1 + (n - Math.floor(n) - .5) * k; p.setXYZ(i, x * f, y * f, z * f); } return g; };
// Viento: mueve los vértices altos de cada instancia
function windy(m, amp) {
  m.onBeforeCompile = s => { s.uniforms.time = U.time; s.uniforms.snow = U.snow; s.vertexShader = 'uniform float time,snow;varying float sn;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
    sn=snow*smoothstep(.1,.6,normal.y);` + (amp ? `
    float ph=instanceMatrix[3].x*.35+instanceMatrix[3].z*.27,wk=${amp.toFixed(4)}*position.y*position.y;transformed.x+=(sin(time*1.6+ph)+.4*sin(time*3.7+ph*2.))*wk;transformed.z+=cos(time*1.3+ph)*wk*.6;` : ''));
    s.fragmentShader = 'varying float sn;\n' + s.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb=mix(diffuseColor.rgb,vec3(.86,.91,.97),sn*.88);'); };
  m.customProgramCacheKey = () => 'wind' + amp; return m;
}

// ---------- Terreno ----------
const R = 58, PONDS = [{ x: 22, z: -15, r: 7 }, { x: -25, z: 19, r: 8 }];
const raw = (x, z) => 2.1 * sin(x * .06) * cos(z * .05) + .7 * sin(x * .13 + z * .11);
for (const p of PONDS) p.y = raw(p.x, p.z) - .5;
function H(x, z) {
  let h = raw(x, z);
  for (const p of PONDS) { const d = hypot(x - p.x, z - p.z), k = clamp((p.r + 5 - d) / 7, 0, 1); if (k) h = lerp(h, p.y - 1.1, k * k * (3 - 2 * k)); }
  const e = hypot(x, z) - R; return e > 0 ? h + min(5, e * e * .012) : h;
}
// Distancia al sendero que une la cabaña con los estanques
const TRAIL = [[-17, 14], [-9, 9], [-3, 3], [3, 1], [9, -5], [15, -10]];
function trail(x, z) { let b = 99; for (let i = 1; i < TRAIL.length; i++) { const [ax, az] = TRAIL[i - 1], [bx, bz] = TRAIL[i], dx = bx - ax, dz = bz - az, t = clamp(((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz), 0, 1); b = min(b, hypot(x - ax - dx * t, z - az - dz * t)); } return b + sin(x * 1.3) * .25 + cos(z * 1.7) * .25; }
let groundMat;
const waterMat = new T.ShaderMaterial({ transparent: true, uniforms: { ...U, pr: { value: 1 } },
  vertexShader: 'varying vec3 w;varying vec2 l;void main(){l=position.xz;vec4 a=modelMatrix*vec4(position,1.);w=a.xyz;gl_Position=projectionMatrix*viewMatrix*a;}',
  fragmentShader: `varying vec3 w;varying vec2 l;uniform vec3 top,low,sc,sd;uniform float time,far,pr;${NOISE}
  float hh(vec2 p){return vn(p*1.1+time*.35)+.5*vn(p*2.6-time*.5);}
  void main(){vec3 v=normalize(cameraPosition-w);vec2 q=w.xz;float e=.12,h=hh(q);vec3 n=normalize(vec3((h-hh(q+vec2(e,0.)))*.9,1.,(h-hh(q+vec2(0.,e)))*.9));
    float f=.12+.88*pow(1.-max(dot(n,v),0.),3.);vec3 r=reflect(-v,n);vec3 sk=mix(low,top,smoothstep(0.,.6,r.y));
    vec3 deep=mix(vec3(.02,.2,.26),top*.35,.35);float d=length(l)/pr;vec3 c=mix(mix(deep,vec3(.1,.42,.4)*(.3+low),smoothstep(.5,1.,d)),sk,f);
    c+=sc*pow(max(dot(r,sd),0.),180.)*1.6;c=mix(c,vec3(.95)*(.25+low*.8),smoothstep(.1,0.,abs(d-.97+.05*vn(q*2.+time*.4)))*.55);
    float z=length(cameraPosition-w);c=mix(c,low,smoothstep(far*.2,far,z));gl_FragColor=vec4(c,.93);
    #include <colorspace_fragment>
  }` });
{
  const g = new T.PlaneGeometry(230, 230, 150, 150).rotateX(-PI / 2), a = g.attributes.position, col = [], c = new T.Color(), dirt = new T.Color('#a5814f'), sand = new T.Color('#d3bd84'), mud = new T.Color('#4c5a3a');
  for (let i = 0; i < a.count; i++) {
    const x = a.getX(i), z = a.getZ(i); a.setY(i, H(x, z));
    c.set('#6c9a3e').offsetHSL(sin(x * .11 + z * .07) * .018 + (sr() - .5) * .012, 0, sin(x * .19) * cos(z * .16) * .03);
    c.lerp(dirt, clamp(1.7 - trail(x, z), 0, 1) * .85);
    for (const p of PONDS) { const d = hypot(x - p.x, z - p.z) - p.r; c.lerp(sand, clamp(1.6 - abs(d - .4), 0, 1)); if (d < -1) c.copy(mud); }
    col.push(c.r, c.g, c.b);
  }
  g.setAttribute('color', new T.Float32BufferAttribute(col, 3)); g.computeVertexNormals();
  const gm = mat('#fff', { vertexColors: true, flatShading: false });
  groundMat = gm; gm.onBeforeCompile = s => { s.uniforms.snow = U.snow;
    s.vertexShader = 'varying vec3 wp;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nwp=position;');
    s.fragmentShader = 'uniform float snow;varying vec3 wp;\n' + NOISE + s.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\nfloat gn=vn(wp.xz*.7)*.4+vn(wp.xz*3.1)*.35+vn(wp.xz*13.)*.25;diffuseColor.rgb*=.66+gn*.68;diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.8,.86,.94)*(.86+gn*.25),snow*smoothstep(.22,.42,gn));');
  };
  const m = new T.Mesh(g, gm); m.receiveShadow = true; scene.add(m);
  for (const q of PONDS) { const wm = waterMat.clone(); wm.uniforms = { ...U, pr: { value: q.r } }; const w = new T.Mesh(new T.CircleGeometry(q.r + 1.5, 40).rotateX(-PI / 2), wm); w.position.set(q.x, q.y, q.z); scene.add(w); }
}
// Montañas nevadas
const peaks = new T.MeshLambertMaterial({ flatShading: true, fog: false, vertexColors: true });
for (let i = 0; i < 30; i++) {
  const an = i / 30 * PI * 2 + sr() * .1, h = 26 + sr() * 34, r = 24 + sr() * 14, g = rough(new T.ConeGeometry(r, h, 11, 6), .16).toNonIndexed(), p = g.attributes.position, col = [];
  for (let k = 0; k < p.count; k += 3) { const y = (p.getY(k) + p.getY(k + 1) + p.getY(k + 2)) / 3 / h + .5 + (sr() - .5) * .1, v = y > .66 ? 1.35 : .72 + y * .3; for (let j = 0; j < 3; j++) col.push(v, v, v * 1.03); }
  g.setAttribute('color', new T.Float32BufferAttribute(col, 3)); const m = new T.Mesh(g, peaks), D0 = 135 + sr() * 25; m.position.set(cos(an) * D0, h / 2 - 5, sin(an) * D0); scene.add(m);
}

// ---------- Árboles y detalles ----------
const D = new T.Object3D(), C = new T.Color(), trees = [], NT = 150;
while (trees.length < NT) {
  const a = sr() * PI * 2, d = 9 + Math.sqrt(sr()) * (R - 11), x = cos(a) * d, z = sin(a) * d;
  if (trail(x, z) < 2 || PONDS.some(p => hypot(x - p.x, z - p.z) < p.r + 3) || trees.some(t => hypot(x - t.x, z - t.z) < 3.6)) continue;
  const pine = sr() < .64, gold = !pine && sr() < .3;
  trees.push({ x, z, y: H(x, z), s: .85 + sr() * .65, rot: sr() * 6, pine, tint: new T.Color(gold ? 1.9 : .9 + sr() * .25, gold ? 1.02 : .88 + sr() * .22, gold ? .5 : .8 + sr() * .35) });
}
for (const t of trees) t.near = trees.filter(o => o !== t && hypot(o.x - t.x, o.z - t.z) < 7);
const inst = (g, m, n, sh) => { const i = new T.InstancedMesh(g, m, n); i.frustumCulled = false; i.castShadow = !!sh; scene.add(i); return i; };
const vm = windy(mat('#fff', { vertexColors: true }), 0);
// Capa de pino con ramas en punta
function bough(r, h, y, turn) {
  const g = new T.ConeGeometry(r, h, 14, 1), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i), q = hypot(x, z); if (q > .01 && p.getY(i) < 0) { const k = Math.round(atan2(x, z) / (PI / 7)), f = k % 2 ? .66 : 1.08; p.setXYZ(i, x * f, p.getY(i) - (k % 2 ? -.12 : .3), z * f); } }
  return g.rotateY(turn).translate(0, y, 0);
}
const pineG = merge([[bough(2.1, 2, 2.5, 0), '#2c6a3a'], [bough(1.8, 1.9, 3.5, .5), '#33753f'], [bough(1.45, 1.8, 4.5, 1), '#3b8145'], [bough(1.1, 1.7, 5.5, 1.6), '#458e4b'], [bough(.72, 1.7, 6.5, 2.1), '#529c54']], 0, 1);
const leafy = (r, x, y, z, c) => [rough(new T.IcosahedronGeometry(r, 1), .22).scale(1, .85, 1).translate(x, y, z), c];
const oakG = merge([leafy(1.7, 0, 4.7, 0, '#5f9c3b'), leafy(1.3, 1.3, 3.9, .4, '#548f37'), leafy(1.25, -1.2, 4, -.5, '#6aa844'), leafy(1.1, .2, 3.8, -1.3, '#4e8733'), leafy(1.1, -.3, 3.8, 1.2, '#5a9639')], 0, 1);
const trunkG = merge([[new T.CylinderGeometry(.16, .3, 3.8, 8, 3).translate(0, 1.8, 0), '#ffffff'], [new T.CylinderGeometry(.28, .52, .5, 8).translate(0, .15, 0), '#dddddd'], [new T.CylinderGeometry(.05, .1, 1.2, 5).rotateZ(-.9).translate(.5, 2.7, 0), '#eeeeee'], [new T.CylinderGeometry(.05, .1, 1.1, 5).rotateZ(.9).translate(-.45, 2.4, .1), '#eeeeee']], 1);
const nPine = trees.filter(t => t.pine).length;
const trunks = inst(trunkG, mat('#fff', { vertexColors: true, flatShading: false }), NT, 1), pines = inst(pineG, windy(mat('#fff', { vertexColors: true }), .0035), nPine, 1), oaks = inst(oakG, windy(mat('#fff', { vertexColors: true }), .004), NT - nPine, 1);
{ let a = 0, b = 0; for (const t of trees) { t.m = t.pine ? pines : oaks; t.mi = t.pine ? a++ : b++; } }
// Sombra de contacto que se convierte en suelo quemado
const blobTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'), g = x.createRadialGradient(32, 32, 2, 32, 32, 32); g.addColorStop(0, '#fff'); g.addColorStop(.45, '#fffa'); g.addColorStop(1, '#fff0'); x.fillStyle = g; x.fillRect(0, 0, 64, 64); return new T.CanvasTexture(c); })();
const scorch = inst(new T.PlaneGeometry(2, 2).rotateX(-PI / 2), new T.MeshBasicMaterial({ map: blobTex, transparent: true, opacity: .62, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }), NT);
const AUT = [new T.Color(3, .85, .35), new T.Color(2.6, 1.15, .4), new T.Color(2.4, .55, .35), new T.Color(1.15, .95, .7)];
const up3 = V(0, 1, 0), nrm = V(0, 1, 0), BURN = new T.Color('#3a1a0c'), CHAR = new T.Color('#14100e'), BARK = [new T.Color('#74492c'), new T.Color('#8a6a4a')];
function drawTree(i) {
  const t = trees[i], q = 1 - t.hp;
  D.position.set(t.x, t.y - .1, t.z); D.rotation.set(0, t.rot, 0); D.scale.setScalar(t.s); D.updateMatrix();
  trunks.setMatrixAt(i, D.matrix); trunks.setColorAt(i, C.copy(BARK[+!t.pine]).lerp(CHAR, min(1, q * 1.4)));
  D.scale.setScalar(t.hp <= 0 ? 0 : t.s * (.55 + .45 * t.hp)); D.updateMatrix(); t.m.setMatrixAt(t.mi, D.matrix); t.m.setColorAt(t.mi, (LEVELS[lv].autumn ? C.copy(t.tint).multiply(t.pine ? AUT[3] : AUT[i % 3]) : C.copy(t.tint)).lerp(BURN, min(1, q * 1.5)));
  nrm.set(H(t.x - 1, t.z) - H(t.x + 1, t.z), 2, H(t.x, t.z - 1) - H(t.x, t.z + 1)).normalize(); D.position.y = t.y + .08; D.quaternion.setFromUnitVectors(up3, nrm); D.scale.setScalar(t.s * (1.5 + q * 1.7)); D.updateMatrix(); scorch.setMatrixAt(i, D.matrix); scorch.setColorAt(i, C.set('#16200c').lerp(CHAR, q));
  for (const m of [trunks, t.m, scorch]) { m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true; }
}
{ // Bosque de fondo, solo decorado
  const n = 230, a = inst(pineG, vm, n), b = inst(trunkG, mat('#6b442a', { vertexColors: true }), n);
  for (let i = 0; i < n; i++) { const an = sr() * PI * 2, d = R + 5 + sr() * 42, x = cos(an) * d, z = sin(an) * d; D.position.set(x, H(x, z), z); D.rotation.set(0, sr() * 6, 0); D.scale.setScalar(1 + sr() * .9); D.updateMatrix(); a.setMatrixAt(i, D.matrix); b.setMatrixAt(i, D.matrix); }
}
const scatter = (mesh, n, f, w = 124) => { for (let i = 0; i < n; i++) { let x, z; do { x = (sr() - .5) * w; z = (sr() - .5) * w; } while (hypot(x, z) > w / 2 || trail(x, z) < 1.1 || PONDS.some(p => hypot(x - p.x, z - p.z) < p.r + .9)); D.position.set(x, H(x, z), z); D.rotation.set(0, sr() * 6, 0); f(i); D.updateMatrix(); mesh.setMatrixAt(i, D.matrix); } };
// Hierba: hojas planas iluminadas como el suelo
const bladeG = (() => {
  const p = [], n = [], c = [], a = new T.Color('#4f7d2e'), b = new T.Color('#a9d45f');
  for (let i = 0; i < 6; i++) { const an = i * 2.4, r = .05 + i * .035, x = cos(an) * r, z = sin(an) * r, h = .38 + (i * 7 % 5) * .07, w = .045, ux = cos(an + 1.2) * w, uz = sin(an + 1.2) * w, tx = x + cos(an) * .16, tz = z + sin(an) * .16;
    const A = [x - ux, -.05, z - uz], B = [x + ux, -.05, z + uz], E = [tx, h, tz]; for (const v of [A, B, E, B, A, E]) { p.push(...v); n.push(0, 1, 0); const k = v === E ? b : a; c.push(k.r, k.g, k.b); } }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(p, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(n, 3)); g.setAttribute('color', new T.Float32BufferAttribute(c, 3)); return g;
})();
const grass = inst(bladeG, windy(mat('#fff', { vertexColors: true, flatShading: false }), .28), 8500); grass.receiveShadow = true;
scatter(grass, 8500, i => { D.scale.setScalar(.7 + sr() * .85); const k = .8 + sr() * .35; grass.setColorAt(i, C.setRGB(k * (.9 + sr() * .3), k, k * .9)); });
const flowerG = merge([[new T.CylinderGeometry(.012, .012, .4, 4).translate(0, .2, 0), '#3d6b25'], ...[0, 1, 2, 3, 4].map(i => [ball(.055, cos(i * 1.257) * .075, .42, sin(i * 1.257) * .075, 1, .5, 1), '#ffffff']), [ball(.04, 0, .44, 0), '#ffd23f']], 1);
const flowers = inst(flowerG, windy(mat('#fff', { vertexColors: true, flatShading: false }), .2), 260);
scatter(flowers, 260, i => { D.scale.setScalar(1 + sr() * .6); flowers.setColorAt(i, C.set(['#ffd23f', '#ff8fab', '#f4f1ff', '#b99bff'][i % 4])); });
const fernG = merge(Array.from({ length: 8 }, (_, i) => [new T.ConeGeometry(.13, 1, 4).scale(1, 1, .2).translate(0, .5, 0).rotateX(.95).rotateY(i * .785), i % 2 ? '#3f7d36' : '#57964180'.slice(0, 7)]), 0, 1);
scatter(inst(fernG, vm, 230), 230, () => D.scale.setScalar(.6 + sr() * .7));
const rocks = inst(rough(new T.IcosahedronGeometry(.7, 1), .3), mat('#8f938d'), 50, 1); rocks.receiveShadow = true;
scatter(rocks, 50, () => D.scale.set(.5 + sr(), .4 + sr() * .7, .5 + sr()));
{ // Juncos en la orilla
  const g = merge([[new T.CylinderGeometry(.02, .03, 1.5, 4).translate(0, .75, 0), '#6f8f3a'], [cap(.05, .2, 0, 1.5, 0), '#6b3f1f'], [cone(.05, 1.1, .5, 3).rotateZ(.25), '#86a84a']], 1), m = inst(g, windy(mat('#fff', { vertexColors: true }), .03), 90);
  for (let i = 0; i < 90; i++) { const p = PONDS[i % 2], a = Math.floor(i / 10) * 1.1 + sr() * .5, r = p.r - .3 + sr() * 1.1, x = p.x + cos(a) * r, z = p.z + sin(a) * r; D.position.set(x, H(x, z) - .1, z); D.rotation.set(0, sr() * 6, 0); D.scale.setScalar(.7 + sr() * .5); D.updateMatrix(); m.setMatrixAt(i, D.matrix); }
}
const CAB = { x: 0, z: -5, y: H(0, -5) - .15 };
{ // Cabaña de troncos
  const p = [], log = (l, x, y, z, side) => p.push([new T.CylinderGeometry(.19, .19, l, 8).rotateZ(PI / 2).rotateY(side ? PI / 2 : 0).translate(x, y, z), y * 5 % 2 < 1 ? '#a06c3e' : '#8f5e34']);
  for (let i = 0; i < 7; i++) { const y = .2 + i * .36; log(5.3, 0, y, 2); log(5.3, 0, y, -2); log(4.3, 2.5, y, 0, 1); log(4.3, -2.5, y, 0, 1); }
  for (let i = 0; i < 4; i++) { const w = 3.6 - i * 1.05; log(w, 2.45, 2.7 + i * .36, 0, 1); log(w, -2.45, 2.7 + i * .36, 0, 1); }
  for (const s of [1, -1]) p.push([new T.BoxGeometry(6.2, .14, 3.2).rotateX(s * .66).translate(0, 3.35, s * 1.2), '#8c3426'], [new T.BoxGeometry(6.3, .1, .5).rotateX(s * .66).translate(0, 2.52, s * 2.4), '#6d261b']);
  p.push([box(1.05, 1.95, .2, 0, .98, 2.12), '#5a341b'], [ball(.05, .36, .95, 2.26), '#ffd45e'], [box(.75, 1.9, .75, 1.5, 3.7, -1), '#8b8780'], [box(.9, .16, .9, 1.5, 4.7, -1), '#6b6762'], [box(3, .16, 1.3, 0, .08, 2.8), '#9a6d43']);
  for (const x of [-1.6, 1.6]) p.push([box(1.1, .95, .12, x, 1.5, 2.17), '#5a341b']);
  const m = new T.Mesh(merge(p), vm), lit = new T.MeshBasicMaterial({ color: '#ffd98a' }); m.position.set(CAB.x, CAB.y, CAB.z); m.castShadow = m.receiveShadow = true; scene.add(m);
  for (const x of [-1.6, 1.6]) for (const [a, b] of [[-.23, .2], [.23, .2], [-.23, -.2], [.23, -.2]]) { const w = new T.Mesh(new T.PlaneGeometry(.4, .34), lit); w.position.set(x + a, 1.5 + b, 2.24); m.add(w); }
}
const solids = [{ x: -1.3, z: -5, r: 2.5 }, { x: 1.3, z: -5, r: 2.5 }];
function push(o, r) {
  for (const t of trees) { const dx = o.x - t.x, dz = o.z - t.z, m = r + .4 * t.s; if (abs(dx) < m && abs(dz) < m) { const d = hypot(dx, dz) || .01; if (d < m) { o.x += dx / d * (m - d); o.z += dz / d * (m - d); } } }
  for (const t of solids) { const dx = o.x - t.x, dz = o.z - t.z, d = hypot(dx, dz) || .01, m = r + t.r; if (d < m) { o.x += dx / d * (m - d); o.z += dz / d * (m - d); } }
}

// ---------- Partículas: láminas suaves que miran a la cámara ----------
class Pool {
  // kind 1: llama, 0: humo o agua. solid: cuánto tapa el fondo (0 = solo luz)
  constructor(n, kind, solid) {
    this.a = Array.from({ length: n }, () => ({ l: 0 })); this.i = 0;
    const g = this.g = new T.InstancedBufferGeometry(), dyn = (k, s) => { const b = new T.InstancedBufferAttribute(new Float32Array(n * s), s); b.setUsage(T.DynamicDrawUsage); g.setAttribute(k, b); return b.array; };
    g.setAttribute('position', new T.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); this.p = dyn('ap', 4); this.c = dyn('ac', 4); this.r = dyn('ar', 1); g.instanceCount = 0;
    const m = new T.Mesh(g, new T.ShaderMaterial({ depthWrite: false, transparent: true, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneMinusSrcAlphaFactor, uniforms: { time: U.time, far: U.far },
      vertexShader: `attribute vec4 ap,ac;attribute float ar;varying vec2 v;varying vec4 c;varying float s,vz;void main(){v=position.xy;c=ac;s=ar;vec4 m=viewMatrix*vec4(ap.xyz,1.);float a=${kind ? '(ar-.5)*.7' : 'ar*6.28'};m.xy+=mat2(cos(a),sin(a),-sin(a),cos(a))*position.xy*ap.w*${kind ? 'vec2(.75,1.15)' : 'vec2(1.)'};vz=-m.z;gl_Position=projectionMatrix*m;}`,
      fragmentShader: `varying vec2 v;varying vec4 c;varying float s,vz;uniform float time,far;${NOISE}
      void main(){float n=vn(v*1.8+vec2(s*57.,s*31.-time*${kind ? '2.5' : '.3'}));${kind ? 'vec2 u=vec2(v.x*(1.15+v.y*.75),v.y);float d=length(u)+(n-.5)*.75;float a=smoothstep(.95,.25,d)*c.a;vec3 k=mix(c.rgb,vec3(1.,.82,.38)*1.15,smoothstep(.55,.0,d)*.75);' : 'float d=length(v)+(n-.5)*.55;float a=smoothstep(.95,.1,d)*c.a;vec3 k=c.rgb*(.78+.4*n+.15*v.y);'}
      a*=smoothstep(.25,1.,vz)*smoothstep(far*1.15,far*.45,vz);if(a<.004)discard;gl_FragColor=vec4(k,1.);
      #include <colorspace_fragment>
      gl_FragColor=vec4(gl_FragColor.rgb*a,a*${solid.toFixed(2)});}` }));
    m.frustumCulled = false; m.renderOrder = 3; scene.add(m);
  }
  add(x, y, z, vx, vy, vz, life, size, g = 0, col = null, al = 1) { Object.assign(this.a[this.i], { x, y, z, vx, vy, vz, l: life, L: life, s: size, g, al, r: random(), col: col && new T.Color(col) }); this.i = (this.i + 1) % this.a.length; }
  step(dt, scale, color, alpha, each) {
    let n = 0;
    for (const p of this.a) {
      if (p.l <= 0) continue; p.l -= dt; if (p.l <= 0) continue;
      p.vy -= p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt; if (each?.(p)) { p.l = 0; continue; }
      const k = 1 - p.l / p.L, c = p.col || color(k); this.p.set([p.x, p.y, p.z, p.s * scale(k)], n * 4); this.c.set([c.r, c.g, c.b, alpha(k) * p.al], n * 4); this.r[n++] = p.r;
    }
    this.g.instanceCount = n; for (const k of ['ap', 'ac', 'ar']) this.g.attributes[k].needsUpdate = true;
  }
}
const octa = new T.OctahedronGeometry(.5), basic = o => new T.MeshBasicMaterial(o);
const smoke = new Pool(340, 0, 1), flames = new Pool(620, 1, .3), drops = new Pool(300, 0, .75);
const f0 = new T.Color('#ffc34d'), f1 = new T.Color('#ff7414'), f2 = new T.Color('#b51e05'), s0 = new T.Color('#2b2625'), s1 = new T.Color('#8b8785'), WET = new T.Color('#c9f1ff');
const fcol = k => k < .4 ? C.copy(f0).lerp(f1, k / .4) : C.copy(f1).lerp(f2, (k - .4) / .6), scol = k => C.copy(s0).lerp(s1, k);
const puff = (x, y, z, n, col, s = .16, pool = flames) => { for (let i = 0; i < n; i++) pool.add(x, y, z, rnd(-3, 3), rnd(0, 4), rnd(-3, 3), .55, s, 9, col); };

// ---------- Sonido ----------
let ac, out, noise, crack, hiss, rainG, windG;
function audio() {
  if (ac) { ac.resume?.(); return; }
  try {
    ac = new (window.AudioContext || window.webkitAudioContext)(); out = ac.createGain(); out.gain.value = save.snd ? 1 : 0; const lim = ac.createDynamicsCompressor(); out.connect(lim).connect(ac.destination);
    const n = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate), d = n.getChannelData(0); let pop = 0;
    for (let i = 0; i < d.length; i++) d[i] = random() * 2 - 1; noise = n;
    const c = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate), e = c.getChannelData(0);
    for (let i = 0; i < e.length; i++) { if (random() < .0006) pop = random(); pop *= .994; e[i] = (random() * 2 - 1) * (.08 + pop); }
    const loop = (b, f, type) => { const s = ac.createBufferSource(), g = ac.createGain(), q = ac.createBiquadFilter(); s.buffer = b; s.loop = true; q.type = type; q.frequency.value = f; g.gain.value = 0; s.connect(q).connect(g).connect(out); s.start(); return g; };
    crack = loop(c, 1800, 'lowpass'); hiss = loop(n, 1500, 'bandpass'); rainG = loop(n, 3800, 'lowpass'); windG = loop(n, 380, 'lowpass'); musicSetup();
  } catch { ac = null; }
}
function tone(f, to, t, v = .15, type = 'sine', at = 0) { if (!ac) return; const o = ac.createOscillator(), g = ac.createGain(), s = ac.currentTime + at; o.type = type; o.frequency.setValueAtTime(f, s); o.frequency.exponentialRampToValueAtTime(to, s + t); g.gain.setValueAtTime(v, s); g.gain.exponentialRampToValueAtTime(.001, s + t); o.connect(g).connect(out); o.start(s); o.stop(s + t); }
function burst(f, t, v) { if (!ac) return; const s = ac.createBufferSource(), g = ac.createGain(), q = ac.createBiquadFilter(), n = ac.currentTime; s.buffer = noise; q.type = 'lowpass'; q.frequency.value = f; g.gain.setValueAtTime(v, n); g.gain.exponentialRampToValueAtTime(.001, n + t); s.connect(q).connect(g).connect(out); s.start(n, random()); s.stop(n + t); }
const vol = (g, v) => g && g.gain.setTargetAtTime(v, ac.currentTime, .08);
// Único sitio que fija el volumen continuo: fuera de la partida siempre es cero
function mix() {
  if (!ac) return; const on = mode === 'play'; let n = 0; if (on) for (const t of fires) n += t.fire / (1 + hypot(t.x - P.x, t.z - P.z) * .16);
  vol(crack, min(.5, n * .3)); vol(hiss, on && P.spray ? .16 : 0); vol(rainG, on && LEVELS[lv].rain ? .09 : 0); vol(windG, on && LEVELS[lv].wind ? .16 + .08 * sin(clock * .7) : on && LEVELS[lv].snow ? .08 : 0);
}

// ---------- Música ----------
// Se compone sola: [tónica, pulsos por minuto, modo, acordes]. La percusión y el ritmo crecen con el peligro.
const MAJ = [0, 2, 4, 5, 7, 9, 11], MINOR = [0, 2, 3, 5, 7, 8, 10], DOR = [0, 2, 3, 5, 7, 9, 10];
const SONGS = { menu: [50, 74, MAJ, [0, 4, 5, 3]], 0: [48, 84, MAJ, [0, 5, 3, 4]], 1: [55, 92, MAJ, [0, 3, 5, 4]], 2: [45, 78, DOR, [0, 3, 0, 6]], 3: [50, 90, MINOR, [0, 5, 2, 6]], 4: [45, 98, MINOR, [0, 5, 3, 4]], 5: [52, 88, DOR, [0, 6, 3, 0]], 6: [47, 104, MINOR, [0, 6, 5, 4]], 7: [53, 82, MAJ, [0, 2, 3, 4]], 8: [44, 106, MINOR, [0, 3, 5, 4]], 9: [48, 114, MINOR, [0, 5, 6, 4]], 10: [46, 102, MINOR, [0, 2, 5, 6]] };
let mg, bus, song = null, lastSong = null, beat = 0, nextT = 0, heat = 0;
function musicSetup() {
  mg = ac.createGain(); mg.gain.value = 0; mg.connect(out); bus = ac.createGain(); bus.connect(mg);
  const len = ac.sampleRate * 1.8, ir = ac.createBuffer(2, len, ac.sampleRate); for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); for (let i = 0; i < len; i++) d[i] = (random() * 2 - 1) * (1 - i / len) ** 3; }
  const rev = ac.createConvolver(), wet = ac.createGain(); rev.buffer = ir; wet.gain.value = .32; bus.connect(rev).connect(wet).connect(mg);
}
function note(m, t, d, v, type, cut, att = .01) {
  const o = ac.createOscillator(), g = ac.createGain(), f = ac.createBiquadFilter(); o.type = type; o.frequency.value = 440 * 2 ** ((m - 69) / 12); f.type = 'lowpass'; f.frequency.value = cut;
  g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime(v, t + att); g.gain.setValueAtTime(v, t + max(att, d * .5)); g.gain.exponentialRampToValueAtTime(.0001, t + d); o.connect(f).connect(g).connect(bus); o.start(t); o.stop(t + d + .02); return o;
}
function drum(t, kind, v) {
  if (kind === 'k') { const o = ac.createOscillator(), g = ac.createGain(); o.frequency.setValueAtTime(130, t); o.frequency.exponentialRampToValueAtTime(42, t + .14); g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(.001, t + .24); o.connect(g).connect(bus); o.start(t); o.stop(t + .25); return; }
  const s = ac.createBufferSource(), g = ac.createGain(), f = ac.createBiquadFilter(), d = kind === 'h' ? .05 : .17; s.buffer = noise; f.type = kind === 'h' ? 'highpass' : 'bandpass'; f.frequency.value = kind === 'h' ? 7500 : 1500; g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(.001, t + d); s.connect(f).connect(g).connect(bus); s.start(t, random()); s.stop(t + d);
}
function music() {
  if (!ac || !mg) return; const now = ac.currentTime, key = !save.mus ? null : mode === 'menu' ? 'menu' : mode === 'play' ? lv : null;
  if (key !== song) { song = key; mg.gain.cancelScheduledValues(now); mg.gain.setTargetAtTime(key === null ? 0 : key === 'menu' ? .75 : .6, now, key === null ? .06 : .3); if (key !== null && key !== lastSong) { lastSong = key; beat = 0; heat = 0; } nextT = now + .1; }
  if (key === null || ac.state !== 'running') return; if (nextT < now - .2) nextT = now + .05;
  const boss = key !== 'menu' && foes.some(f => f.boss && !f.down), want = key === 'menu' ? 0 : clamp(.18 + fires.length * .07 + foes.filter(f => !f.down).length * .08 + (boss ? .4 : 0), 0, 1);
  const [root, bpm, sc, prog] = SONGS[key], n = (d, o = 0) => root + 12 * (o + Math.floor(d / 7)) + sc[((d % 7) + 7) % 7], len = 60 / bpm / 4, hash = (a, b) => { const x = sin(a * 91.7 + b * 47.3 + root * 3.1) * 4375.5; return x - Math.floor(x); };
  while (nextT < now + .3) {
    heat += (want - heat) * .06; const t = nextT, s = beat % 16, bar = Math.floor(beat / 16), c = prog[(bar % 8 > 5 ? bar + 1 : bar) % 4], h = heat;
    if (s === 0) for (const k of [0, 2, 4]) { note(n(c + k), t, len * 17, .03, 'sawtooth', 620 + h * 700, .35).detune.value = -6; note(n(c + k, k ? 0 : 1), t, len * 17, .025, 'triangle', 1200, .4).detune.value = 7; }
    if (h > .55 ? s % 2 === 0 : s === 0 || s === 8 || (s === 14 && bar % 2)) note(n(c, -1) - (root > 50 ? 12 : 0), t, len * (h > .55 ? 1.7 : 5), .15, h > .55 ? 'sawtooth' : 'triangle', 320 + h * 420);
    if (s % 2 === 0 || h > .7) note(n(c + [0, 2, 4, 7, 9, 7, 4, 2][(h > .7 ? s : s / 2) % 8], 1), t, len * 3, .035 + h * .012, 'triangle', 2600);
    // Melodía: el motivo de dos compases se repite para que se recuerde
    const ph = bar % 2, sec = Math.floor(bar / 8) % 2; if (bar % 8 > 1 && (s % 4 === 0 || (s % 4 === 2 && hash(s, ph + 9) > .6)) && hash(s, ph + sec * 5) > .34) { const d = c + [0, 2, 4, 5, 7, 9][Math.floor(hash(s + 3, ph + sec * 7) * 6)], o = note(n(d, 1), t, len * (s % 8 === 0 ? 6 : 3.4), .055, 'sine', 4000, .04); note(n(d, 2), t, len * 2.5, .01, 'triangle', 5000, .03); o.detune.setValueAtTime(0, t); o.detune.linearRampToValueAtTime(9, t + len * 2); }
    if (key !== 'menu') { if (h > .2 && (s === 0 || s === 8 || (h > .6 && s === 10))) drum(t, 'k', .2 + h * .16); if (h > .3 && s % (h > .65 ? 2 : 4) === 2 % (h > .65 ? 2 : 4)) drum(t, 'h', .05); if (h > .42 && (s === 4 || s === 12)) drum(t, 's', .11 + h * .05); if (h > .75 && bar % 4 === 3 && s > 11) drum(t, 's', .1); }
    nextT += len; beat++;
  }
}

// ---------- Arma ----------
const gun = new T.Group(); {
  const wood = '#8a5329', steel = '#3c454d', g = merge([
    [cap(.05, .34, 0, 0, .02, PI / 2), steel], [tube(.02, .022, .62, 0, .022, -.5), '#2b3238'], [tube(.034, .034, .12, 0, .022, -.8), '#222a30'], [tube(.036, .036, .02, 0, .022, -.74), '#ff4d8d'],
    [cap(.044, .26, 0, -.03, -.34, PI / 2), wood], [cap(.05, .22, 0, -.05, .33, PI / 2 + .2), wood], [cap(.034, .1, 0, -.12, .13, .35), wood],
    [cap(.047, .2, 0, -.115, -.3, PI / 2), '#22a7dc'], [tube(.05, .05, .02, 0, -.115, -.2), '#d8f3ff'], [tube(.05, .05, .02, 0, -.115, -.4), '#d8f3ff'], [tube(.014, .02, .22, 0, -.075, -.54), '#1b7ea8'],
    [tube(.026, .026, .24, 0, .092, -.02), '#262d33'], [tube(.034, .028, .06, 0, .092, -.16), '#262d33'], [tube(.033, .028, .05, 0, .092, .12), '#262d33'], [box(.015, .05, .02, 0, .055, .05), steel], [box(.015, .05, .02, 0, .055, -.09), steel],
    ...[0, 1, 2, 3].map(i => [cap(.011, .05, .052, .012, -.06 + i * .035, 0), '#ff4d8d']),
    [ball(.056, .012, -.12, .14, 1, 1.1, 1.1), '#d9995f'], [cap(.017, .06, -.036, -.09, .1, PI / 2), '#d9995f'], [cap(.055, .4, .06, -.21, .4, PI / 2 - .35, 0), '#4d7a40'], [tube(.066, .066, .05, .035, -.155, .235), '#3b6131'],
    [ball(.054, -.03, -.09, -.3, 1, .9, 1.2), '#d9995f'], ...[0, 1, 2].map(i => [cap(.015, .05, .042, -.045, -.34 + i * .036, 0, .35), '#d9995f']), [cap(.052, .42, -.12, -.24, -.08, PI / 2 - .5, 0), '#4d7a40']], 1);
  const m = new T.Mesh(g, soft({ shininess: 60, specular: '#667' })); m.renderOrder = 1; gun.add(m); gun.scale.setScalar(.66); cam.add(gun);
}
const dart = new T.Mesh(merge([[tube(.018, .018, .4, 0, 0, 0), '#eee'], [box(.1, .1, .1, 0, 0, .2), '#ff4d8d']]), basic({ vertexColors: true })); dart.visible = false; scene.add(dart);

// ---------- Avión cisterna ----------
const plane = new T.Mesh(merge([[cap(.9, 6, 0, 0, 0, PI / 2), '#ffcf33'], [ball(.75, 0, .55, -2.2, 1, .8, 1.5), '#2a4a5c'], [box(13, .2, 1.7, 0, .75, -.6), '#ffcf33'], [box(2, .22, 1.72, -5.5, .75, -.6), '#d8322a'], [box(2, .22, 1.72, 5.5, .75, -.6), '#d8322a'], [box(4.6, .16, 1, 0, 1.6, 3.6), '#d8322a'], [box(.16, 1.9, 1.2, 0, 1, 3.6), '#d8322a'], [cap(.36, 1.2, -2.4, .95, -1.2, PI / 2), '#e8e8e8'], [cap(.36, 1.2, 2.4, .95, -1.2, PI / 2), '#e8e8e8']], 1), soft()); plane.visible = false; plane.castShadow = true; scene.add(plane);
let run = null;
function callPlane() {
  if (mode !== 'play' || P.air2 < 100 || run) return; let s = 25; for (let i = 3; i < 45; i += 1.5) if (eye.y + dir.y * i < H(eye.x + dir.x * i, eye.z + dir.z * i)) { s = i; break; }
  P.air2 = 0; const l = hypot(dir.x, dir.z) || 1, h = min(s, 45); run = { t: 0, x: eye.x + dir.x * h, z: eye.z + dir.z * h, dx: dir.x / l, dz: dir.z / l }; toast('¡Avión cisterna en camino!', 1800); tone(70, 110, 2.2, .16, 'sawtooth'); tone(110, 55, 2.4, .16, 'sawtooth', 2.2);
}
function stepPlane(dt) {
  if (!run) return; const r = run; r.t += dt; const s = (r.t - 2.1) * 52, y = H(r.x, r.z) + 23; plane.visible = true; plane.position.set(r.x + r.dx * s, y, r.z + r.dz * s); plane.rotation.set(0, atan2(-r.dx, -r.dz), sin(r.t * 2) * .05);
  if (s > -26 && s < 8) for (let i = 0; i < 4; i++) smoke.add(plane.position.x + rnd(-4, 4), y - 1, plane.position.z + rnd(-4, 4), r.dx * 18, -13, r.dz * 18, 1.5, rnd(1.4, 2.8), 9, '#d9f3ff', .8);
  if (r.t > 2.75 && !r.hit) {
    r.hit = true; P.shake = .5; burst(900, 1.2, .5); let n = 0;
    for (const t of trees) if (hypot(t.x - r.x, t.z - r.z) < 18) { if (t.fire > 0) { t.fire = 0; n++; drawTree(trees.indexOf(t)); } t.wet = 25; }
    for (const e of foes) if (!e.down && hypot(e.x - r.x, e.z - r.z) < 15) { e.wet = 6; e.work = 0; e.aim = 0; e.stun = e.boss ? 2 : 4; }
    patches = patches.filter(q => hypot(q.x - r.x, q.z - r.z) > 18); if (n) { pts(n * 40); stat('fuego', n, 100, 'bombero'); if (n >= 4) logro('avion'); vib(90); toast(n === 1 ? '¡Un fuego apagado!' : `¡${n} fuegos apagados!`); }
    for (let i = 0; i < 50; i++) { const a = rnd(0, 6.3), d = Math.sqrt(random()) * 17, x = r.x + cos(a) * d, z = r.z + sin(a) * d; smoke.add(x, H(x, z) + .5, z, cos(a) * 2, rnd(.5, 2), sin(a) * 2, 1.8, rnd(1.2, 2.6), 0, '#e3f6fc', .55); }
  }
  if (r.t > 4.6) { run = null; plane.visible = false; }
}

// ---------- Suministros ----------
const KIT = { hp: ['Botiquín', '#ff5a5a', merge([[box(.6, .42, .34, 0, 0, 0), '#f6f2ea'], [box(.3, .1, .36, 0, 0, 0), '#e02f2f'], [box(.1, .3, .36, 0, 0, 0), '#e02f2f'], [box(.2, .08, .06, 0, .26, 0), '#888']])], tank: ['Agua', '#4cc9f0', merge([[ball(.26, 0, -.05, 0), '#3fc1ee'], [cone(.2, .4, .26, 14), '#8fe3ff']], 1)], tri: ['Dardos triples', '#ff6fae', merge([-.16, 0, .16].flatMap(x => [[cap(.04, .4, x, 0, 0), '#eeeeee'], [cone(.09, .16, -.24, 6).translate(x, 0, 0), '#ff4d8d']]), 1)] };
let kits = [];
function dropKit(x, z) { const k = P.hp < 45 ? 'hp' : P.tank < 30 ? 'tank' : ['hp', 'tank', 'tri', 'tri'][random() * 4 | 0], m = new T.Mesh(KIT[k][2], soft({ emissive: KIT[k][1], emissiveIntensity: .18 })); scene.add(m); kits.push({ k, m, x, z, l: 25 }); }
function stepKits(dt) {
  kits = kits.filter(q => { q.l -= dt; q.m.position.set(q.x, H(q.x, q.z) + .9 + sin(clock * 3) * .12, q.z); q.m.rotation.y += dt * 2; q.m.visible = q.l > 4 || q.l * 5 % 1 > .4; if (random() < dt * 5) flames.add(q.x + rnd(-.4, .4), q.m.position.y, q.z + rnd(-.4, .4), 0, 1, 0, .7, .12, 0, KIT[q.k][1]);
    const got = hypot(q.x - P.x, q.z - P.z) < 1.9; if (got) { if (q.k === 'hp') P.hp = min(100, P.hp + 45); if (q.k === 'tank') P.tank = 100; if (q.k === 'tri') P.tri = 12; toast(KIT[q.k][0] + (q.k === 'tri' ? ' durante 12 segundos' : ''), 1500); [660, 880, 1175].forEach((f, i) => tone(f, f, .15, .1, 'triangle', i * .07)); }
    if (got || q.l <= 0) { scene.remove(q.m); return false; } return true; });
}

// ---------- Incendiarios ----------
const EG = {}, em = soft();
const LOOK = { a: ['#5b5570', '#2f2b38'], b: ['#b32b30', '#33201f'], c: ['#2b2a33', '#17161c'], d: ['#e0912a', '#3a3128'] };
function bodyGeo(kind) {
  return EG[kind] ??= (() => { const [j, d] = LOOK[kind];
    return merge([[cap(.27, .38, 0, 1.22, 0).scale(1.08, 1, .8), j], [ball(.29, 0, .95, 0, 1, .7, .8), d], [tube(.275, .275, .07, 0, 0, 0).rotateX(PI / 2).scale(1.06, 1, .82).translate(0, .93, 0), '#15131a'], [box(.09, .07, .03, 0, .93, -.235), '#d9b44a'],
      [ball(.21, 0, 1.82, 0, .95, 1.1, 1), d], [ball(.24, 0, 1.83, .045, 1, 1.12, .95), j], [ball(.165, 0, 1.86, -.085, 1, .42, .8), '#e2ae82'], [ball(.03, -.068, 1.87, -.205), '#ffffff'], [ball(.03, .068, 1.87, -.205), '#ffffff'], [ball(.016, -.066, 1.87, -.232), '#111111'], [ball(.016, .066, 1.87, -.232), '#111111'], [cap(.014, .06, -.07, 1.925, -.215, 0, 1.25), '#2a1a10'], [cap(.014, .06, .07, 1.925, -.215, 0, -1.25), '#2a1a10'],
      [box(.34, .46, .17, 0, 1.24, .3), kind === 'c' ? '#c9442a' : '#d95b24'], [box(.24, .04, .19, 0, 1.36, .3), '#8f2f14'], [box(.24, .04, .19, 0, 1.12, .3), '#8f2f14'], [new T.CylinderGeometry(.045, .045, .1, 10).translate(.1, 1.52, .3), '#22242a'], [new T.TorusGeometry(.07, .016, 6, 12).translate(-.05, 1.5, .3), '#22242a'], [cap(.026, .5, -.17, 1.3, -.17, .2), '#15131a'], [cap(.026, .5, .17, 1.3, -.17, .2), '#15131a'],
      [cap(.09, .24, -.36, 1.36, 0, 0, -.25), j], [cap(.075, .22, -.42, 1.08, -.06, .4, 0), j], [ball(.085, -.42, .92, -.12), '#1b1920'], ...(kind === 'c' ? [[ball(.13, -.36, 1.56, 0, 1.2, .8, 1.2), '#c9442a'], [ball(.13, .36, 1.56, 0, 1.2, .8, 1.2), '#c9442a']] : [])], 1); })();
}
const legG = merge([[cap(.115, .26, 0, -.18, 0), '#3a3742'], [cap(.095, .24, 0, -.5, .01), '#312e38'], [ball(.12, 0, -.78, -.05, .95, .75, 1.5), '#17151c']], 1), armG = merge([[cap(.088, .2, 0, 0, -.1, PI / 2), '#3f3b4a'], [cap(.074, .18, 0, .01, -.34, PI / 2), '#3f3b4a'], [ball(.085, 0, .02, -.5), '#1b1920'], [new T.CylinderGeometry(.03, .025, .62, 8).translate(0, .17, -.5), '#7a5233'], [new T.CylinderGeometry(.055, .045, .14, 8).translate(0, .46, -.5), '#2b2320']], 1);
const arrowG = cone(.22, .45, 0, 4).rotateX(PI), arrowM = basic({ color: '#ff3b30', depthTest: false, transparent: true, fog: false }), arrowHot = basic({ color: '#ffd23f', depthTest: false, transparent: true, fog: false });
const zTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); x.font = '800 54px sans-serif'; x.fillStyle = '#fff'; x.textAlign = 'center'; x.fillText('z', 32, 46); return new T.CanvasTexture(c); })();
function spawn(kind) {
  const a = rnd(0, PI * 2), g = new T.Group(), fly = kind === 'e', body = new T.Mesh(fly ? droneG : bodyGeo(kind), em), L = new T.Mesh(legG, em), Q = new T.Mesh(legG, em), arm = new T.Mesh(armG, em), arrow = new T.Mesh(arrowG, arrowM);
  L.position.set(-.16, .85, 0); Q.position.set(.16, .85, 0); arm.position.set(.4, 1.4, 0); arrow.position.y = 2.7; arrow.renderOrder = 9; for (const m of [body, L, Q, arm]) m.castShadow = true;
  const z = new T.Sprite(new T.SpriteMaterial({ map: zTex, transparent: true })); z.visible = false; z.scale.setScalar(.6);
  g.add(body, L, Q, arm, arrow, z); if (fly) g.remove(L, Q, arm).add(new T.Mesh(rotorG, rotorM)); scene.add(g);
  const boss = kind === 'c', e = { kind, boss, x: cos(a) * (R - 1), z: sin(a) * (R - 1), g, L, Q, arm, arrow, zz: z, body, hp: boss ? 12 : kind === 'd' || fly ? 1 : 2, fly: 9, k: boss ? 1.5 : kind === 'd' ? .9 : 1, sp: (boss ? 2.6 : fly ? 4.2 : kind === 'd' ? 5.2 : rnd(2.9, 3.7)) * (.7 + .3 * hard()), stun: 0, scare: 0, side: random() < .5 ? 1 : -1, t: 0, work: 0, wet: 0, cd: rnd(2, 5), aim: 0, down: 0, yaw: 0, target: null };
  g.scale.setScalar(e.k); foes.push(e); return e;
}
function drop(e) { scene.remove(e.g); e.zz.material.dispose(); }

// ---------- Clima ----------
const RAINV = `uniform float time;uniform vec3 eye;vec3 wrap(vec3 b,float sp,vec2 dr){b.y=mod(b.y-time*sp-eye.y,16.)-6.;b.xz=mod(b.xz+dr*time-eye.xz,26.)-13.;return b+eye;}`, wU = { time: U.time, eye: { value: cam.position }, tint: { value: new T.Color('#cfe2f2') } };
const many = (n, k) => { const p = []; for (let i = 0; i < n; i++) { const v = [sr() * 26, sr() * 16, sr() * 26]; for (let j = 0; j < k; j++) p.push(...v); } return new T.Float32BufferAttribute(p, 3); };
const rainM = (() => { const g = new T.BufferGeometry(); g.setAttribute('position', many(900, 2)); g.setAttribute('e', new T.Float32BufferAttribute(Array.from({ length: 1800 }, (_, i) => i % 2), 1)); return new T.LineSegments(g, new T.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: wU, vertexShader: RAINV + 'attribute float e;varying float a;void main(){vec3 w=wrap(position,19.,vec2(2.,0.));w+=vec3(-.05,.5,0.)*e;a=e;gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);}', fragmentShader: 'uniform vec3 tint;varying float a;void main(){gl_FragColor=vec4(tint,.12+.3*(1.-a));}' })); })();
const snowM = (() => { const g = new T.BufferGeometry(); g.setAttribute('position', many(900, 1)); return new T.Points(g, new T.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: wU, vertexShader: RAINV + 'void main(){vec3 w=wrap(position,1.5,vec2(.6,.2));w.x+=sin(time+position.z*3.)*.3;vec4 m=viewMatrix*vec4(w,1.);gl_PointSize=min(14.,60./-m.z);gl_Position=projectionMatrix*m;}', fragmentShader: 'void main(){float d=length(gl_PointCoord-.5);if(d>.5)discard;gl_FragColor=vec4(1.,1.,1.,smoothstep(.5,.1,d)*.85);}' })); })();
for (const m of [rainM, snowM]) { m.frustumCulled = false; m.renderOrder = 4; m.visible = false; scene.add(m); }
let boltT = 9, flashT = 0;
const boltG = new T.BufferGeometry(), bolt = new T.Mesh(boltG, new T.MeshBasicMaterial({ color: '#eaf3ff', side: T.DoubleSide, fog: false, toneMapped: false })); bolt.visible = false; bolt.frustumCulled = false; scene.add(bolt);
function weather(dt) {
  const L = LEVELS[lv]; rainM.visible = !!L.rain; snowM.visible = !!L.snow; flashT = max(0, flashT - dt); hemi.intensity = L.hi * 1.55 * (1 + (flashT > .12 || (flashT > 0 && flashT < .06) ? 3.5 : 0)); bolt.visible = flashT > 0;
  if (!L.rain || mode !== 'play' || (boltT -= dt) > 0) return; boltT = rnd(9, 15); const c = trees.filter(t => t.hp > 0 && !t.fire && hypot(t.x - P.x, t.z - P.z) > 12), t = c[random() * c.length | 0]; if (!t) return;
  flashT = .3; const p = []; let x = t.x, z = t.z, y = t.y + 5; for (let i = 0; i < 9; i++) { const X = x + rnd(-2.5, 2.5), Z = z + rnd(-2.5, 2.5), Y = y + 6, w = .12 + i * .02; p.push(x - w, y, z, x + w, y, z, X, Y, Z, x, y, z - w, x, y, z + w, X, Y, Z); x = X; y = Y; z = Z; } boltG.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  t.wet = 0; ignite(t, .35); P.shake = max(P.shake, .3); vib(60); burst(500, 2.4, .7); burst(2500, .3, .4); toast('¡Un rayo ha prendido un árbol!', 1700);
}

// ---------- Drones ----------
const droneG = merge([[ball(.34, 0, 0, 0, 1, .55, 1.2), '#2b2f3a'], [ball(.12, 0, -.05, -.36), '#ff3b30'], [cap(.13, .3, 0, -.3, 0, PI / 2), '#d95b24'], ...[[-1, -1], [1, -1], [-1, 1], [1, 1]].flatMap(([x, z]) => [[new T.CylinderGeometry(.03, .03, .75, 6).rotateZ(PI / 2).rotateY(x * z > 0 ? -PI / 4 : PI / 4).translate(x * .32, .02, z * .32), '#4a5060'], [new T.CylinderGeometry(.06, .06, .14, 8).translate(x * .58, .07, z * .58), '#1b1e26']])], 1);
const rotorG = merge([[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([x, z]) => [new T.CylinderGeometry(.34, .34, .012, 16).translate(x * .58, .16, z * .58), '#aebccd']), 1), rotorM = new T.MeshBasicMaterial({ color: '#cfd8e6', transparent: true, opacity: .4 });
function stepDrone(e, dt) {
  const g = e.g, y = H(e.x, e.z); e.t += dt; e.flash = max(0, (e.flash || 0) - dt);
  if (e.down) { e.down += dt; e.vy = (e.vy || 0) + 14 * dt; e.fly = max(.25, e.fly - e.vy * dt); if (e.fly > .3) { g.rotation.x += dt * 6; g.rotation.z += dt * 4; smoke.add(e.x, y + e.fly, e.z, 0, 1, 0, 1, .5); } else if (!e.boom) { e.boom = true; burst(1500, .4, .35); puff(e.x, y + .4, e.z, 14, '#ff9a2e', .35); } g.position.set(e.x, y + e.fly, e.z); if (e.down > 5) { drop(e); e.gone = true; } return; }
  e.stun -= dt; let t = e.target; if (!t || t.hp <= 0 || t.fire > 0) { if (t) t.by = null; t = e.target = null; let b = 1e9; for (const q of trees) if (q.hp > 0 && !q.fire && !q.by) { const s = hypot(q.x - e.x, q.z - e.z) + random() * 14; if (s < b) { b = s; t = q; } } if ((e.target = t)) t.by = e; e.work = 0; }
  if (t && e.stun <= 0) { const dx = t.x - e.x, dz = t.z - e.z, d = hypot(dx, dz); if (d > .8) { e.x += dx / d * e.sp * dt; e.z += dz / d * e.sp * dt; e.yaw = atan2(-dx, -dz); } else { t.wet -= dt * 2; if (t.wet <= 0) e.work += dt; if (random() < dt * 30) flames.add(e.x, y + e.fly - .4, e.z, rnd(-.4, .4), -3, rnd(-.4, .4), .5, .35); if (e.work > 2.6 / hard()) { e.work = 0; if (ignite(t) && clock - warned > 5) { warned = clock; toast('¡Un dron ha prendido un árbol!', 1800); } } } }
  e.fly += ((t ? 8.2 * t.s : 7) - (e.stun > 0 ? 3 : 0) - e.fly) * min(1, dt * 1.5); g.position.set(e.x, y + e.fly + sin(e.t * 3) * .15, e.z); g.rotation.set(-.12, e.yaw, sin(e.t * 2) * .08); e.arrow.material = e.work > 0 ? arrowHot : arrowM; const dp = hypot(P.x - e.x, P.z - e.z); e.arrow.position.y = 1; e.arrow.scale.setScalar(clamp(dp / 16, .7, 2.6)); g.scale.setScalar(e.flash ? 1.15 : 1);
}

// ---------- Logros y tutorial ----------
const LOGROS = { primero: ['Buenas noches', 'Duerme a tu primer incendiario'], racha: ['En racha', 'Consigue una racha de 5'], ojo: ['Ojo de halcón', 'Acierta 25 tiros perfectos'], bombero: ['Bombero', 'Apaga 100 fuegos'], avion: ['Lluvia a medida', 'Apaga 4 fuegos con un solo avión'], ciervo: ['Amigo del bosque', 'Rescata 10 ciervos'], dron: ['Cielo despejado', 'Derriba 10 drones'], jefe: ['Jefe dormido', 'Vence a un jefe'], verde: ['Ni una hoja', 'Supera un nivel con el 100 % del bosque'], ileso: ['Intocable', 'Supera un nivel sin recibir daño'], duro: ['Guarda veterano', 'Supera un nivel en Difícil'], guardia: ['Guardia larga', 'Aguanta 5 minutos en Supervivencia'], final: ['Leyenda del bosque', 'Supera los 10 niveles'] };
const vib = ms => { if (save.vib) try { navigator.vibrate?.(ms); } catch {} };
function logro(k) { if (save.log.includes(k)) return; save.log.push(k); store(); $('ach').textContent = 'Logro: ' + LOGROS[k][0]; $('ach').classList.add('on'); setTimeout(() => $('ach').classList.remove('on'), 3500); [784, 988, 1319].forEach((f, i) => tone(f, f, .3, .09, 'triangle', i * .1)); }
const stat = (k, n, goal, id) => { save.st[k] = (save.st[k] || 0) + n; if (save.st[k] >= goal) logro(id); };
let tut = -1, tutA = 0;
const TUT = [
  [() => touch ? 'Arrastra el dedo por la izquierda para moverte' : 'Muévete con W, A, S y D', dt => (tutA += hypot(P.vx, P.vz) * dt) > 7],
  [() => touch ? 'Arrastra por la derecha para mirar alrededor' : 'Mueve el ratón para mirar', () => (tutA += abs(P.sway) * .5) > .6],
  [() => touch ? 'Mantén pulsado Agua para lanzar el chorro' : 'Mantén el clic derecho para lanzar agua', dt => (tutA += P.spray ? dt : 0) > 1],
  [() => 'Sigue la flecha roja y duerme al incendiario con dardos', () => caught > 0],
  [() => 'Si arde un árbol, apágalo. En los estanques recargas el agua', dt => (tutA += dt) > 7],
];
function tutorial(dt) { if (tut < 0) return; if (tut < 3) timer = max(timer, 1); if (TUT[tut][1](dt)) { tutA = 0; tone(700, 1000, .12, .09, 'triangle'); if (++tut >= TUT.length) { tut = -1; save.tut = true; store(); } } $('tip').hidden = tut < 0; if (tut >= 0) $('tip').textContent = TUT[tut][0](); }

// ---------- Ciervos ----------
const deerG = merge([[cap(.25, .62, 0, 1.02, 0, PI / 2).scale(.95, 1, 1), '#a9713f'], [ball(.27, 0, 1.06, -.36, .95, 1.05, 1), '#a9713f'], [ball(.27, 0, 1.05, .4, .95, 1, 1), '#9c6637'], [ball(.2, 0, .9, 0, .9, .7, 2), '#d9b88c'], [cap(.115, .46, 0, 1.4, -.6, -.45), '#a9713f'],
  [ball(.135, 0, 1.75, -.76, .85, .95, 1.15), '#b27a46'], [cap(.065, .16, 0, 1.7, -.93, PI / 2 + .2), '#c89864'], [ball(.035, 0, 1.71, -1.06), '#1d1512'], [ball(.024, -.1, 1.79, -.83), '#111111'], [ball(.024, .1, 1.79, -.83), '#111111'], [ball(.1, 0, 0, 0, .4, 1.1, .25).rotateZ(1).translate(-.17, 1.86, -.68), '#9c6637'], [ball(.1, 0, 0, 0, .4, 1.1, .25).rotateZ(-1).translate(.17, 1.86, -.68), '#9c6637'],
  ...[-1, 1].flatMap(q => [[cap(.02, .34, q * .13, 2.05, -.66, 0, -q * .45), '#dcc79c'], [cap(.017, .2, q * .26, 2.27, -.66, 0, q * .3), '#dcc79c'], [cap(.015, .16, q * .13, 2.12, -.74, -.7), '#dcc79c']]), [ball(.1, 0, 1.18, .66, .8, 1.2, .8), '#fff6e6'],
  ...[[-.14, -.36], [.14, -.36], [-.14, .42], [.14, .42]].flatMap(([x, z]) => [[cap(.07, .28, x, .74, z), '#9c6637'], [cap(.042, .42, x, .32, z), '#8a5a33'], [ball(.055, x, .05, z - .02, 1, .8, 1.2), '#2a1c14']])], 1);
const deer = Array.from({ length: 6 }, (_, i) => { const m = new T.Mesh(deerG, em); m.castShadow = true; scene.add(m); return { m, x: cos(i) * 22, z: sin(i) * 26, tx: 0, tz: 0, w: i, yaw: 0, p: 0, trap: null }; });
for (const d of deer) { d.a = new T.Mesh(arrowG, new T.MeshBasicMaterial({ color: '#7dff9a', depthTest: false, transparent: true, fog: false })); d.a.position.y = 2.9; d.a.renderOrder = 9; d.a.visible = false; d.m.add(d.a); }
let trapT = 15;

// ---------- Estado ----------
const P = { x: 0, z: 3, y: 0, vy: 0, air: 0, yaw: PI, pitch: 0, hp: 100, tank: 100, mag: 8, load: 0, cool: 0, kick: 0, bob: 0, vx: 0, vz: 0, air2: 0, tri: 0, shake: 0, sway: 0, score: 0, combo: 0, comboT: 0 };
const pts = n => { P.score += Math.round(n * hard()); }, charge = n => { const o = P.air2; P.air2 = min(100, P.air2 + n * (has('plane') ? 1.7 : 1)); if (o < 100 && P.air2 >= 100) { toast('¡Avión cisterna listo!'); tone(600, 1200, .3, .12, 'triangle'); } };
let foes = [], bottles = [], patches = [], mode = 'menu', lv = 0, left = 0, timer = 0, clock = 0, spread = 0, caught = 0, bosses = 0, saved = 0, warned = 0, endT = 0, fires = [], alive = NT;
const input = { k: {}, mx: 0, my: 0, fire: false, water: false };
let toastT; const toast = (s, t = 2600) => { $('toast').textContent = s; $('toast').style.opacity = 1; clearTimeout(toastT); toastT = setTimeout(() => $('toast').style.opacity = 0, t); };

function look(i) {
  const l = LEVELS[i];
  scene.fog.color.set(l.low); scene.fog.near = l.far * .2; scene.fog.far = l.far; U.top.value.set(l.top); U.low.value.set(l.low); U.sc.value.set(l.sun); U.sd.value.set(...l.dir).normalize(); U.far.value = l.far; U.night.value = l.night ? 1 : 0; U.snow.value = l.snow ? 1 : 0; groundMat.color.set(l.autumn ? '#ffe0a0' : '#fff'); grass.material.color.set(l.autumn ? '#ffd27a' : '#fff');
  peaks.color.set(l.low).lerp(new T.Color(l.top), .55); hemi.color.set(l.low).lerp(new T.Color('#fff'), .35); hemi.intensity = l.hi * 1.55; sun.color.set(l.sun); sun.intensity = l.si * 1.35;
}
function reset(i) {
  lv = i; look(i); foes.forEach(drop); foes = []; bottles.forEach(b => scene.remove(b.m)); bottles = []; patches = []; kits.forEach(k => scene.remove(k.m)); kits = []; run = null; plane.visible = false; flight = null; dart.visible = false;
  trapT = 15; for (const d of deer) { d.trap = null; d.a.visible = false; }
  trees.forEach((t, j) => { t.hp = 1; t.fire = 0; t.wet = 0; t.by = null; drawTree(j); });
  Object.assign(P, { x: 0, z: 3, vy: 0, air: 0, yaw: PI, pitch: 0, hp: 100, tank: 100, mag: MAG(), load: 0, cool: 0, vx: 0, vz: 0, air2: has('plane') ? 50 : 0, tri: 0, shake: 0, score: 0, combo: 0, comboT: 0, spray: false, red: 0 });
  left = LEVELS[i].n; timer = 1; clock = 0; caught = 0; bosses = 0; saved = 0; warned = 0; boltT = 7; flashT = 0; P.dmg = 0; endT = 0; input.fire = input.water = false; input.k = {}; input.mx = input.my = 0; knob(0, 0); fires = []; alive = NT;
}
function start(i) {
  audio(); reset(i); mode = 'play'; $('menu').hidden = $('over').hidden = true; $('hud').hidden = false; lock();
  for (let n = LEVELS[i].fires || 0; n > 0; n--) ignite(trees[random() * NT | 0], .3);
  tut = i === 0 && !save.tut ? 0 : -1; tutA = 0; $('tip').hidden = tut < 0; if (tut < 0) toast(`${LEVELS[i].name}. ${LEVELS[i].tip}`, 5000);
}
function menu() {
  mode = 'menu'; $('over').hidden = true; $('hud').hidden = true; $('menu').hidden = false; document.exitPointerLock?.(); reset(min(save.stars.length, CAMP - 1)); $('info').hidden = true; listLevels();
}
const OPT = { diff: () => 'Dificultad: ' + DIFF[save.diff][0], sens: () => 'Sensibilidad: ' + SENS[save.sens][0], snd: () => 'Sonido: ' + (save.snd ? 'sí' : 'no'), mus: () => 'Música: ' + (save.mus ? 'sí' : 'no'), vib: () => 'Vibración: ' + (save.vib ? 'sí' : 'no') };
const showOpts = () => { for (const k in OPT) $('o-' + k).textContent = OPT[k](); };
$('opts').onclick = e => { const k = e.target.id?.slice(2); if (!OPT[k]) return; save[k] = typeof save[k] === 'boolean' ? !save[k] : (save[k] + 1) % 3; if (out) out.gain.value = save.snd ? 1 : 0; store(); showOpts(); };
function listLevels() {
  $('slot').append($('opts')); $('opts').hidden = false; showOpts(); const open = i => i === 0 || save.stars[i - 1];
  $('levels').innerHTML = LEVELS.slice(0, CAMP).map((l, i) => { const s = save.stars[i] || 0; return `<button data-i="${i}" ${open(i) ? '' : 'disabled'}><b>${l.name}</b><span class="stars" aria-label="${s} de 3 estrellas">${open(i) ? '★'.repeat(s) + '☆'.repeat(3 - s) : 'Bloqueado'}</span></button>`; }).join('')
    + `<button data-i="${SURV}" class="wide" ${save.stars[2] ? '' : 'disabled'}><b>Supervivencia</b><span>${save.stars[2] ? (save.best[SURV] ? 'Récord: ' + save.best[SURV] : 'Sin límite') : 'Supera Niebla'}</span></button>`;
  $('blog').textContent = `Logros ${save.log.length}/${Object.keys(LOGROS).length}`;
}
$('blog').onclick = () => { $('it').textContent = 'Logros'; $('help').hidden = true; $('ib').innerHTML = Object.entries(LOGROS).map(([k, [a, b]]) => `<div class="${save.log.includes(k) ? 'got' : ''}"><b>${save.log.includes(k) ? '★' : '☆'} ${a}</b><span>${b}</span></div>`).join(''); $('menu').hidden = true; $('info').hidden = false; };
$('bhelp').onclick = () => { $('it').textContent = 'Cómo se juega'; $('help').hidden = false; $('ib').innerHTML = [['Dardos', 'Duermen a los incendiarios. A la cabeza basta uno.'], ['Agua', 'Apaga árboles, antorchas y drones. Recarga en los estanques, azules en el radar.'], ['Avión cisterna', 'Se carga al ayudar al bosque. Suelta agua donde apuntas.'], ['Ciervos atrapados', 'Apaga el árbol que tienen al lado para rescatarlos.'], ['Enemigos', 'Gris: normal. Rojo: lanza cócteles. Naranja: corre. Negro y grande: jefe.'], ['Estrellas', 'Salva el 90 % del bosque para lograr tres. Si pierdes más de la mitad, se acaba.']].map(([a, b]) => `<div class="got"><b>${a}</b><span>${b}</span></div>`).join(''); $('menu').hidden = true; $('info').hidden = false; };
$('iback').onclick = () => { $('info').hidden = true; $('menu').hidden = false; };
addEventListener('pointerdown', () => audio(), { capture: true });
$('levels').onclick = e => { const b = e.target.closest('button'); if (b && !b.disabled) start(+b.dataset.i); };
function panel(title, stars, text, ok, fn) {
  clearTimeout(toastT); $('toast').style.opacity = 0; document.exitPointerLock?.(); $('ot').textContent = title; $('os').textContent = stars; $('op').textContent = text; $('ok').textContent = ok; $('ok').onclick = fn; $('over').hidden = false; $('retry').hidden = ok === 'Reintentar'; $('ups').hidden = true; $('ok').disabled = false; $('opts').hidden = title !== 'Pausa'; if (title === 'Pausa') $('ok').parentElement.before($('opts'));
}
function pause() { if (mode !== 'play') return; mode = 'pause'; input.fire = input.water = P.spray = false; mix(); music(); panel('Pausa', '', 'El bosque te espera.', 'Continuar', () => { $('over').hidden = true; mode = 'play'; lock(); }); }
function end(win, why) {
  mode = 'end'; input.fire = input.water = P.spray = false; mix(); music(); $('tip').hidden = true; const pc = Math.round(alive / NT * 100);
  if (LEVELS[lv].surv) { const rec = P.score > (save.best[SURV] || 0); if (rec) save.best[SURV] = P.score; store(); tone(300, 90, .9, .18, 'triangle'); return panel('Fin de la guardia', '', `Has aguantado ${mmss(clock)}, detenido a ${caught} incendiarios y rescatado a ${saved} ciervos. ${P.score} puntos${rec ? ', ¡nuevo récord!' : '.'}`, 'Reintentar', () => start(lv)); }
  if (win) {
    const s = pc >= 90 ? 3 : pc >= 75 ? 2 : 1; pts(pc * 20); const rec = P.score > (save.best[lv] || 0); if (rec) save.best[lv] = P.score; save.stars[lv] = max(save.stars[lv] || 0, s); store(); [523, 659, 784, 1047].forEach((f, i) => tone(f, f, .35, .14, 'triangle', i * .13));
    const last = lv === CAMP - 1; if (pc === 100) logro('verde'); if (!P.dmg) logro('ileso'); if (save.diff === 2) logro('duro'); if (last) logro('final');
    panel(last ? '¡El bosque está a salvo!' : '¡Nivel superado!', '★'.repeat(s) + '☆'.repeat(3 - s), `${last ? 'Has vencido al Gran incendio y el bosque volverá a crecer. Gracias, guarda. ' : ''}Has salvado el ${pc} % del bosque y detenido a ${caught} incendiarios${saved ? `, y rescatado a ${saved} ${saved === 1 ? 'ciervo' : 'ciervos'}` : ''}. ${P.score} puntos${rec ? ', ¡nuevo récord!' : '.'}${s < 3 ? ' Salva el 90 % para lograr 3 estrellas.' : ''}`, last ? 'Volver al menú' : 'Siguiente nivel', last ? menu : () => start(lv + 1));
    if (!last && !save.up[lv] && Object.keys(UPS).some(k => !has(k))) offer();
  } else { tone(300, 90, .9, .18, 'triangle'); panel('El fuego ha ganado', '', why, 'Reintentar', () => start(lv)); }
}
// Mejora a elegir la primera vez que superas cada nivel
function offer() {
  const free = Object.keys(UPS).filter(k => !has(k)).sort(() => random() - .5).slice(0, 3); $('ups').hidden = false; $('ok').disabled = true;
  $('ups').innerHTML = '<p>Elige una mejora:</p>' + free.map(k => `<button data-k="${k}" aria-pressed="false"><b>${UPS[k][0]}</b><span>${UPS[k][1]}</span></button>`).join('');
}
$('ups').onclick = e => { const b = e.target.closest('button'); if (!b) return; save.up[lv] = b.dataset.k; store(); for (const x of $('ups').querySelectorAll('button')) x.setAttribute('aria-pressed', x === b); $('ok').disabled = false; tone(700, 1100, .15, .1, 'triangle'); };
$('retry').onclick = () => start(lv); $('quit').onclick = menu; $('pause').onclick = pause;

// ---------- Controles ----------
const view = $('view'); let locked = false, touch = matchMedia('(pointer:coarse)').matches;
const setTouch = v => { touch = v; document.body.classList.toggle('istouch', v); $('help').textContent = v ? 'Izquierda: moverte; empuja a fondo para correr. Derecha: arrastra para mirar, también desde los botones.' : 'WASD: moverte. Ratón: mirar. Clic: dardo. Clic derecho o E: agua. Q: avión. Mayús: correr. Espacio: saltar. R: recargar.'; };
setTouch(touch);
function lock() { if (touch) return; try { view.requestPointerLock?.()?.catch?.(() => {}); } catch {} }
document.addEventListener('pointerlockchange', () => { const was = locked; locked = document.pointerLockElement === view; if (was && !locked) pause(); });
const turn = (dx, dy, k) => { k *= SENS[save.sens][1] * (touch && P.near ? .6 : 1); P.sway = clamp(P.sway + dx * .0015, -.06, .06); P.yaw -= dx * k; P.pitch = clamp(P.pitch - dy * k, -1.35, 1.35); };
const knob = (x, y) => { $('knob').style.transform = `translate(${x * 40}px,${y * 40}px)`; };
let mouse = { x: 0, y: 0 }; const fingers = new Map();
view.addEventListener('pointerdown', e => {
  if (e.pointerType === 'mouse') { if (touch) setTouch(false); if (mode !== 'play') return; if (!locked) lock(); if (e.button === 0) input.fire = true; if (e.button === 2) input.water = true; return; }
  if (!touch) setTouch(true); if (mode !== 'play') return; e.preventDefault();
  try { view.setPointerCapture(e.pointerId); } catch {}
  const stick = e.clientX < innerWidth * .42 && ![...fingers.values()].some(f => f.stick);
  if (stick) { const s = $('stick'); s.style.left = clamp(e.clientX - 64, 4, innerWidth) + 'px'; s.style.bottom = max(4, innerHeight - e.clientY - 64) + 'px'; }
  fingers.set(e.pointerId, { stick, x: e.clientX, y: e.clientY });
});
addEventListener('pointermove', e => {
  if (e.pointerType === 'mouse') { if (mode === 'play') turn(e.movementX, e.movementY, .0023); mouse = { x: e.clientX / innerWidth, y: 0 }; return; }
  const f = fingers.get(e.pointerId); if (!f) return;
  if (f.stick) { let x = (e.clientX - f.x) / 50, y = (e.clientY - f.y) / 50; const l = hypot(x, y); if (l > 1) { x /= l; y /= l; } input.mx = x; input.my = y; knob(x, y); }
  else { turn(e.clientX - f.x, e.clientY - f.y, .0052 * (1 + min(.8, hypot(e.clientX - f.x, e.clientY - f.y) / 45))); f.x = e.clientX; f.y = e.clientY; }
});
const lift = e => {
  if (e.pointerType === 'mouse') { if (e.button === 0) input.fire = false; if (e.button === 2) input.water = false; return; }
  const f = fingers.get(e.pointerId); if (!f) return; fingers.delete(e.pointerId);
  if (f.stick) { input.mx = input.my = 0; knob(0, 0); $('stick').style.left = $('stick').style.bottom = ''; } if (f.act) input[f.act] = false;
};
addEventListener('pointerup', lift); addEventListener('pointercancel', lift); addEventListener('contextmenu', e => e.preventDefault());
for (const [id, act] of [['bfire', 'fire'], ['bwater', 'water']]) $(id).addEventListener('pointerdown', e => { e.preventDefault(); try { $(id).setPointerCapture(e.pointerId); } catch {} input[act] = true; fingers.set(e.pointerId, { act, x: e.clientX, y: e.clientY }); });
$('bjump').addEventListener('pointerdown', () => jump()); $('bplane').addEventListener('pointerdown', () => callPlane()); $('bload').addEventListener('pointerdown', () => reload());
addEventListener('keydown', e => { if (mode !== 'play') return; if (e.code === 'Escape' || e.code === 'KeyP') return pause(); input.k[e.code] = true; if (e.code === 'Space') { jump(); e.preventDefault(); } if (e.code === 'KeyR') reload(); if (e.code === 'KeyQ') callPlane(); if (e.code.startsWith('Arrow')) e.preventDefault(); });
addEventListener('keyup', e => { input.k[e.code] = false; }); addEventListener('blur', () => { input.k = {}; pause(); }); document.addEventListener('visibilitychange', () => { if (document.hidden) { pause(); ac?.suspend?.(); } else ac?.resume?.(); });
const jump = () => { if (P.air < .02) { P.vy = 6.2; P.air = .03; } };
const reload = () => { if (!P.load && P.mag < MAG()) { P.load = LOAD(); tone(300, 500, .12, .08, 'square'); } };

// ---------- Fuego ----------
function ignite(t, f = .25) { if (t.hp <= 0 || t.fire > 0 || t.wet > 0) return false; t.fire = f; burst(900, .6, .25); return true; }
function water(p) {
  for (const t of fires) { const dx = p.x - t.x, dz = p.z - t.z, r = 2.1 * t.s; if (dx * dx + dz * dz < r * r && p.y < t.y + 8 * t.s && p.y > t.y - .5) { t.fire -= has('jet') ? .075 : .048; if (random() < .4) smoke.add(p.x, p.y, p.z, rnd(-.5, .5), 2, rnd(-.5, .5), 1, 1, 0, '#e8f3f5', .5); if (t.fire <= 0) { t.fire = 0; t.wet = 14; pts(40); charge(6); stat('fuego', 1, 100, 'bombero'); tone(500, 900, .2, .1); drawTree(trees.indexOf(t)); } return true; } }
  for (const e of foes) if (e.kind === 'e' && !e.down && hypot(p.x - e.x, p.z - e.z) < 1 && abs(p.y - H(e.x, e.z) - e.fly) < 1) { hit(e, 0, p.x, p.y, p.z); return true; }
  for (const e of foes) if (e.kind !== 'e' && !e.down && hypot(p.x - e.x, p.z - e.z) < .7 * e.k && p.y - H(e.x, e.z) < 2.1 * e.k) { if (!e.boss) e.wet = 3.5; e.work = 0; e.aim = 0; return true; }
  for (const q of patches) if (hypot(p.x - q.x, p.z - q.z) < 2.6 && p.y < q.y + 1) { q.l -= .2; return true; }
  const g = H(p.x, p.z); if (p.y < g) { for (const t of trees) if (t.fire <= 0 && t.hp > 0 && hypot(p.x - t.x, p.z - t.z) < 1.8) t.wet = max(t.wet, 9); return true; }
  for (const t of trees) if (!t.fire && t.hp > 0 && abs(p.x - t.x) < 1 && abs(p.z - t.z) < 1 && p.y < t.y + 7) { t.wet = max(t.wet, 9); return true; }
}

const dir = V(0, 0, 0), eye = V(0, 0, 0), right = V(0, 0, 0);
// Rayo de apuntado: enemigo más cercano que no tape un tronco
function aimAt() {
  const pad = touch ? .3 : .08; let best = null, bd = 75;
  for (const e of foes) {
    if (e.down) continue; const by = H(e.x, e.z), k = e.k;
    for (const [h, r, head] of e.kind === 'e' ? [[e.fly, .6, 0]] : [[1.8, .24, 1], [1.2, .42, 0], [.5, .35, 0]]) {
      const vx = e.x - eye.x, vy = by + h * k - eye.y, vz = e.z - eye.z, t = vx * dir.x + vy * dir.y + vz * dir.z; if (t < 0 || t > bd) continue;
      if (hypot(vx - dir.x * t, vy - dir.y * t, vz - dir.z * t) < r * k + pad) { bd = t; best = { e, t, head }; break; }
    }
  }
  if (best) for (const t of trees) { const vx = t.x - eye.x, vz = t.z - eye.z, l = hypot(dir.x, dir.z) || .01, s = (vx * dir.x + vz * dir.z) / l; if (s > 0 && s / l < best.t - .8 && abs(vx * dir.z - vz * dir.x) / l < .24 * t.s && eye.y + dir.y * s / l < t.y + 3 * t.s) return { wall: s / l }; }
  if (best) for (let d = 1; d < best.t; d += .4) { const x = eye.x + dir.x * d - CAB.x, y = eye.y + dir.y * d - CAB.y, z = eye.z + dir.z * d - CAB.z; if (abs(x) < 2.7 && abs(z) < 2.2 && y < 2.7 + max(0, 1.5 - abs(z) * .7)) return { wall: d }; }
  return best;
}
let flight = null;
function hit(e, head, x, y, z) {
  e.hp -= head || (has('pow') && !e.boss) ? 2 : 1; vib(18); puff(x, y, z, 7, '#ff9cc4', .13); $('cross').classList.add('hit'); setTimeout(() => $('cross').classList.remove('hit'), 110); tone(head ? 1100 : 800, 1300, .08, .12);
  if (e.hp > 0) { e.flash = .12; e.work = 0; if (!e.boss) { e.scare = 1.3; e.side = -e.side; } return; }
  e.down = .01; caught++; e.arrow.visible = false; if (e.target) e.target.by = null; P.combo = P.comboT > 0 ? P.combo + 1 : 1; P.comboT = 7; logro('primero'); if (P.combo >= 5) logro('racha'); if (head) stat('ojo', 1, 25, 'ojo'); if (e.boss) logro('jefe'); if (e.kind === 'e') stat('dron', 1, 10, 'dron'); pts((e.boss ? 500 : head ? 150 : 100) * P.combo); charge(e.boss ? 100 : head ? 26 : 20); tone(500, 180, .5, .14, 'triangle');
  toast((e.kind === 'e' ? '¡Dron derribado!' : e.boss ? '¡El jefe está dormido!' : head ? '¡Tiro perfecto!' : '¡A dormir!') + (P.combo > 1 ? ` Racha x${P.combo}` : ''), 1300); if (random() < (has('kit') ? .75 : .4) || e.boss) dropKit(e.x, e.z);
}
function shoot() {
  if (P.load || P.cool > 0) return; if (!P.mag) return reload();
  P.mag--; P.cool = .28; P.kick = 1; for (let i = 0; i < 4; i++) smoke.add(eye.x + right.x * .15 + dir.x, eye.y - .12 + dir.y, eye.z + right.z * .15 + dir.z, dir.x * 4 + rnd(-.5, .5), rnd(0, .6), dir.z * 4 + rnd(-.5, .5), .35, .16, 0, '#ffffff', .5); burst(2600, .12, .3); tone(700, 160, .12, .12, 'square');
  const h = aimAt(), d = h?.t ?? h?.wall ?? 60; flight = { t: 0, d, o: eye.clone().addScaledVector(right, .15).add(V(0, -.12, 0)), e: eye.clone().addScaledVector(dir, d) };
  if (h?.e) hit(h.e, h.head, flight.e.x, flight.e.y, flight.e.z);
  if (P.tri > 0) { const [x, y, z] = [dir.x, dir.y, dir.z], first = h?.e; for (const a of [-.07, .07]) { dir.set(x * cos(a) - z * sin(a), y, x * sin(a) + z * cos(a)); const q = aimAt(); if (q?.e && (q.e !== first || q.e.boss)) hit(q.e, q.head, eye.x + dir.x * q.t, eye.y + dir.y * q.t, eye.z + dir.z * q.t); } dir.set(x, y, z); }
  if (!P.mag) reload();
}
function hurt(v) { v *= has('hp') ? .6 : 1; P.dmg += v; if (!(P.red > .5)) vib(35); P.hp -= v * (.4 + .6 * hard()); P.red = 1; if (P.hp <= 0) end(false, 'Te has acercado demasiado a las llamas. Mantén la distancia y usa el agua desde lejos.'); }

function stepFoe(e, dt) {
  if (e.kind === 'e') return stepDrone(e, dt);
  const y = H(e.x, e.z), g = e.g; e.t += dt; e.flash = max(0, (e.flash || 0) - dt);
  if (e.down) {
    e.down += dt; g.position.set(e.x, y + .22 * min(1, e.down * 2), e.z); g.rotation.x = min(1, e.down * 2.2) * PI / 2; e.zz.visible = true; e.zz.position.set(0, 1.9 + (e.down % 1.4) * .1, -.5 - (e.down % 1.4)); e.zz.material.opacity = 1 - (e.down % 1.4) / 1.4;
    if (e.down > 9) { puff(e.x, y + .5, e.z, 10, '#ffedb8'); drop(e); e.gone = true; } return;
  }
  const dp = hypot(P.x - e.x, P.z - e.z); let mv = 0, face = e.yaw; e.cd -= dt; e.wet -= dt; e.scare -= dt; e.stun -= dt;
  if (e.stun > 0) { if (random() < dt * 4) smoke.add(e.x, y + 2, e.z, 0, 1, 0, .6, .4, 0, '#d9f3ff', .6); e.aim = 0; }
  else
if (e.aim > 0) { e.aim -= dt; face = atan2(e.x - P.x, e.z - P.z); if (e.aim <= 0) { const m = new T.Mesh(octa, basic({ color: '#ffb02e' })), t = clamp(dp / 14, .6, 1.6); m.scale.setScalar(.5); scene.add(m); bottles.push({ m, x: e.x, y: y + 2, z: e.z, vx: (P.x - e.x) / t, vz: (P.z - e.z) / t, vy: (H(P.x, P.z) - y - 2) / t + 6 * t }); e.cd = rnd(5, 8) / hard(); burst(700, .3, .15); } }
  else if (e.scare > 0) { const dx = (e.x - P.x) / dp, dz = (e.z - P.z) / dp, z = sin(e.t * 5) * .7 + e.side, l = hypot(1, z); const vx = (dx - dz * z) / l, vz = (dz + dx * z) / l; e.x += vx * e.sp * 1.5 * dt; e.z += vz * e.sp * 1.5 * dt; const q = hypot(e.x, e.z); if (q > R) { e.x *= R / q; e.z *= R / q; } push(e, .3); face = atan2(-vx, -vz); mv = 1.4; }
  else if (e.kind === 'b' && e.cd < 0 && dp < 24 && dp > 5 && e.wet < 0) { e.aim = .9; tone(900, 600, .3, .08, 'sawtooth'); }
  else {
    if (!e.target || e.target.hp <= 0 || e.target.fire > 0) { if (e.target) e.target.by = null; e.target = null; let b = 1e9; for (const t of trees) if (t.hp > 0 && !t.fire && !t.by) { const s = hypot(t.x - e.x, t.z - e.z) + hypot(t.x, t.z) * .35 + random() * 9; if (s < b) { b = s; e.target = t; } } if (e.target) e.target.by = e; e.work = 0; }
    const t = e.target; if (t) {
      const dx = t.x - e.x, dz = t.z - e.z, d = hypot(dx, dz); face = atan2(-dx, -dz);
      if (d > 1.5 * e.k + .3) { const s = e.sp * (e.wet > 0 ? .5 : 1) * dt; e.x += dx / d * s; e.z += dz / d * s; const o = e.x, q = e.z; push(e, .3); if (hypot(e.x - o, e.z - q) > s * .5) { e.x += -dz / d * s * .8; e.z += dx / d * s * .8; } mv = 1; }
      else if (e.wet <= 0) { t.wet -= dt * 2; if (t.wet <= 0) e.work += dt; if (e.work > (e.boss ? 1.2 : e.kind === 'd' ? 2.2 : 3) / hard()) { e.work = 0; if (ignite(t, e.boss ? .6 : .25)) { if (clock - warned > 5) { warned = clock; toast('¡Han prendido un árbol!', 1800); } } } }
    }
    if (e.boss && dp < 7) { hurt(dt * 9); face = atan2(e.x - P.x, e.z - P.z); for (let i = 0; i < 2; i++) flames.add(e.x, y + 2, e.z, (P.x - e.x) * 1.6 + rnd(-1, 1), rnd(-.5, 1), (P.z - e.z) * 1.6 + rnd(-1, 1), .6, .8); }
  }
  let da = face - e.yaw; da = atan2(sin(da), cos(da)); e.yaw += da * min(1, dt * 9); const sw = mv ? sin(e.t * 2.9 * e.sp * (mv > 1 ? 1.4 : 1)) * .65 : 0;
  g.position.set(e.x, y + abs(sw) * .06, e.z); g.rotation.set(0, e.yaw, 0); e.L.rotation.x = sw; e.Q.rotation.x = -sw; e.arm.rotation.x = e.aim > 0 ? 1.9 : e.work > 0 ? .1 + sin(e.t * 12) * .2 : .5; e.arrow.material = e.work > 0 ? arrowHot : arrowM; e.arrow.position.y = 2.7 + sin(e.t * 4) * .12; e.arrow.scale.setScalar(clamp(dp / 16, .7, 2.6) / e.k); g.scale.setScalar(e.k * (e.flash ? 1.08 : 1));
  if (e.wet <= 0 && random() < dt * 24) { const c = cos(e.yaw), s = sin(e.yaw), k = e.k; flames.add(e.x + (.4 * c - .62 * s) * k, y + (e.aim > 0 ? 2.4 : 2.0) * k, e.z + (-.4 * s - .62 * c) * k, rnd(-.2, .2), 1.4, rnd(-.2, .2), .4, .26 * k); }
}

// ---------- Bucle ----------
function world(dt) {
  clock += dt; fires = trees.filter(t => t.fire > 0); alive = 0; for (const t of trees) { if (t.hp > 0) alive++; if (t.wet > 0) t.wet -= dt; }
  for (const t of fires) {
    t.fire = min(1, t.fire + dt * .06 * hard() * (LEVELS[lv].rain ? .5 : 1)); const o = t.hp; t.hp -= dt * t.fire * (.5 + .5 * hard()) / 28; if (Math.floor(o * 14) !== Math.floor(t.hp * 14) || t.hp <= 0) { if (t.hp <= 0) { t.hp = 0; t.fire = 0; puff(t.x, t.y + 3, t.z, 16, '#2a2320', 1.1, smoke); } drawTree(trees.indexOf(t)); }
    const near = hypot(t.x - P.x, t.z - P.z), q = near < 45 ? 1 : .5;
    if (random() < dt * 26 * q * (.4 + t.fire) * min(1, 16 / fires.length)) { const a = rnd(0, 6.3), h = random() * 6 * t.fire, r = (1.9 - h * .22) * t.s * random(); flames.add(t.x + cos(a) * r, t.y + .5 + h, t.z + sin(a) * r, 0, rnd(1.6, 3.4), 0, rnd(.6, 1.1), rnd(1, 1.9) * (.45 + t.fire * .6)); if (random() < .16) flames.add(t.x, t.y + 1 + h, t.z, rnd(-1.5, 1.5), rnd(3, 6), rnd(-1.5, 1.5), 1.6, .1, 1); if (random() < .12) flames.add(t.x, t.y + 3 * t.s, t.z, 0, 0, 0, .7, 6 * t.s * t.fire, 0, '#ff5a10', .16); }
    if (random() < dt * 3.5 * min(1, 14 / fires.length)) smoke.add(t.x, t.y + 6 * t.s, t.z, rnd(.3, 1.1), rnd(2, 3.4), rnd(-.3, .3), 4, rnd(1.6, 3), 0, null, .75);
    if (near < 3.2 && mode === 'play') hurt(dt * 11 * t.fire);
  }
  spread += dt; if (spread > 1) { spread = 0; for (const t of fires) if (t.fire > .65 && t.near.length && random() < (.045 + min(lv, 5) * .003) * hard() * (LEVELS[lv].wind || 1) * (LEVELS[lv].rain ? .5 : 1)) ignite(t.near[random() * t.near.length | 0], .15); }
}
function play(dt) {
  const k = input.k, L = LEVELS[lv];
  let mx = input.mx + !!(k.KeyD || k.ArrowRight) - !!(k.KeyA || k.ArrowLeft), my = input.my + !!(k.KeyS || k.ArrowDown) - !!(k.KeyW || k.ArrowUp); const l = hypot(mx, my); if (l > 1) { mx /= l; my /= l; }
  if (!locked && !touch) { if (mouse.x < .04) P.yaw += dt * 2; if (mouse.x > .96) P.yaw -= dt * 2; }
    // Ayuda de puntería táctil: frena el giro y corrige un poco hacia el objetivo
  P.near = false; if (touch) for (const f of foes) if (!f.down) { const dx = f.x - P.x, dz = f.z - P.z, d = hypot(dx, dz); if (d > 45 || d < 1.5) continue; const da = atan2(-dx, -dz) - P.yaw, a = atan2(sin(da), cos(da)); if (abs(a) < .05 + .5 / d) { P.near = true; if (fingers.size) P.yaw += a * min(1, dt * (input.fire ? 5 : 2)); break; } }
  const c = cos(P.yaw), s = sin(P.yaw), fast = my < -.75 && l > .96 && (touch ? !input.fire && !input.water : k.ShiftLeft || k.ShiftRight), v = (fast ? 9.6 : 6.8) * (has('run') ? 1.2 : 1) * (L.snow ? .9 : 1), ease = min(1, dt * 11);
  P.vx += ((mx * c + my * s) * v - P.vx) * ease; P.vz += ((-mx * s + my * c) * v - P.vz) * ease; P.x += P.vx * dt; P.z += P.vz * dt; push(P, .4); P.fast = fast;
  for (const p of PONDS) { const d = hypot(P.x - p.x, P.z - p.z), m = p.r - 1.5; if (d < m) { P.x = p.x + (P.x - p.x) / d * m; P.z = p.z + (P.z - p.z) / d * m; } }
  const e = hypot(P.x, P.z); if (e > R) { P.x *= R / e; P.z *= R / e; }
  if (P.air > 0) { P.vy -= 16 * dt; P.air = max(0, P.air + P.vy * dt); }
  P.y = H(P.x, P.z) + P.air; if (!still && P.air < .02) P.bob += min(1, l) * dt * (fast ? 13 : 10);
  P.shake = max(0, P.shake - dt); const sh = still ? 0 : P.shake * .12; cam.position.set(P.x, P.y + 1.7 + sin(P.bob) * (fast ? .07 : .045) + rnd(-sh, sh), P.z); cam.rotation.set(P.pitch + P.kick * .012 + rnd(-sh, sh) * .2, P.yaw, 0); const fv = baseFov + (fast && !still ? 7 : 0); if (abs(cam.fov - fv) > .05) { cam.fov += (fv - cam.fov) * min(1, dt * 7); cam.updateProjectionMatrix(); } cam.updateMatrixWorld(); cam.getWorldDirection(dir); eye.copy(cam.position); right.set(c, 0, -s);
  // agua y dardos
  P.cool -= dt; if (P.load) { P.load -= dt; if (P.load <= 0) { P.load = 0; P.mag = MAG(); tone(500, 800, .08, .08, 'square'); } }
  if (input.fire) shoot();
  const pond = PONDS.some(p => hypot(P.x - p.x, P.z - p.z) < p.r + 3.5), wet = (input.water || k.KeyE) && P.tank > 0;
  if (wet) { P.tank = max(0, P.tank - dt * (has('tank') ? 6 : 11)); P.acc = (P.acc || 0) + dt * 60; while (P.acc > 1) { P.acc--; const q = has('jet') ? 29 : 23; drops.add(eye.x + right.x * .16 + dir.x * .9, eye.y - .16 + dir.y * .9, eye.z + right.z * .16 + dir.z * .9, dir.x * q + rnd(-1, 1), dir.y * q + 2 + rnd(-1, 1), dir.z * q + rnd(-1, 1), 1.3, rnd(.12, .24), 11); } if (!P.tank) toast('Sin agua. Recarga en un estanque (azul en el radar)'); }
  P.spray = wet; P.tri = max(0, P.tri - dt); P.comboT -= dt; stepPlane(dt); stepKits(dt);
  if (pond && P.tank < 100) { P.tank = min(100, P.tank + dt * 45); if (random() < dt * 5) tone(rnd(300, 500), 700, .1, .05); }
  P.hp = min(100, P.hp + dt * (has('aid') ? 5 : 1.6)); P.red = max(0, (P.red || 0) - dt * 2); P.kick = max(0, P.kick - dt * 6);
  P.sway *= 1 - min(1, dt * 8); const lk = P.load / LOAD();
  gun.position.set(.19 - P.sway, -.185 + sin(P.bob) * .008 - (P.load ? sin(lk * PI) * .16 : 0) - (fast ? .03 : 0), -.5 + P.kick * .07 + (wet ? rnd(-.004, .004) : 0)); gun.rotation.set(P.kick * .12 + (P.load ? -.5 * sin(lk * PI) : 0) - (fast ? .12 : 0), .04 + P.sway * 1.5 + (fast ? .25 : 0), P.sway);
  // oleadas
  timer -= dt; const up = foes.filter(f => !f.down).length;
  const cap2 = L.surv ? min(7, 2 + Math.floor(clock / 40)) : L.max;
  if (left && up < cap2 && (timer <= 0 || !up)) {
    left--; timer = L.surv ? max(2.4, 6 - clock / 60) : L.gap; const big = L.boss?.includes(left) || (L.surv && clock > 90 * (bosses + 1)); if (big) bosses++;
    spawn(big ? 'c' : (q => q < L.throwers ? 'b' : (q -= L.throwers) < (L.runners || 0) ? 'd' : (q -= L.runners || 0) < (L.drones || 0) ? 'e' : 'a')(random())); if (big) { toast('¡Llega un jefe con lanzallamas!', 3000); tone(160, 70, 1.2, .2, 'sawtooth'); }
  }
  if (L.surv && clock > 300) logro('guardia'); tutorial(dt);
  for (const f of foes) { stepFoe(f, dt); if (mode !== 'play') return; } foes = foes.filter(f => !f.gone);
  bottles = bottles.filter(b => { b.vy -= 12 * dt; b.x += b.vx * dt; b.y += b.vy * dt; b.z += b.vz * dt; b.m.position.set(b.x, b.y, b.z); b.m.rotation.x += dt * 12; flames.add(b.x, b.y, b.z, 0, .5, 0, .3, .4); if (b.y > H(b.x, b.z)) return true; scene.remove(b.m); b.m.material.dispose(); P.shake = max(P.shake, .5 - hypot(b.x - P.x, b.z - P.z) * .03); burst(1200, .5, .4); puff(b.x, b.y + .4, b.z, 18, '#ff9a2e', .6); patches.push({ x: b.x, y: H(b.x, b.z), z: b.z, l: 6 }); trees.forEach(t => hypot(t.x - b.x, t.z - b.z) < 3 && ignite(t)); return false; });
  patches = patches.filter(q => { q.l -= dt; if (random() < dt * 40) flames.add(q.x + rnd(-1.8, 1.8), q.y + .2, q.z + rnd(-1.8, 1.8), 0, rnd(1, 2.4), 0, .7, rnd(.6, 1.2)); if (hypot(q.x - P.x, q.z - P.z) < 2.3 && P.air < .8) hurt(dt * 12); return q.l > 0; });
  if (mode !== 'play') return;
  if (alive / NT < .5) return end(false, 'Se ha perdido más de la mitad del bosque. Apaga los fuegos pronto: cada árbol que arde puede contagiar a los demás.');
  if (!left && !up && !fires.length && !bottles.length) { endT += dt; if (endT > 1.4) end(true); } else { endT = 0; if (!left && !up && clock - warned > 8) { warned = clock; toast('No quedan incendiarios. ¡Apaga los últimos fuegos!'); } }
}
const rc = $('radar').getContext('2d');
const mmss = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
let hudT = 0; const bar = (id, v) => $(id).querySelector('i').style.transform = `scaleX(${clamp(v, 0, 1)})`;
function hud(dt) {
  $('hurt').style.opacity = P.red * .7; if ((hudT -= dt) > 0) return; hudT = .06;
  const up = foes.filter(f => !f.down).length; bar('forest', alive / NT); $('fpc').textContent = Math.round(alive / NT * 100) + ' %'; bar('life', P.hp / 100); bar('tank', P.tank / 100);
  $('darts').textContent = P.load ? 'Recargando' : '●'.repeat(P.mag) + '○'.repeat(max(0, MAG() - P.mag)); $('goal').textContent = `${left === Infinity ? `Tiempo ${mmss(clock)}` : `Incendiarios: ${left + up}`} · Fuegos: ${fires.length}`; $('score').textContent = `${P.score} puntos${P.comboT > 0 && P.combo > 1 ? ` · Racha x${P.combo}` : ''}${P.tri > 0 ? ` · Triple ${Math.ceil(P.tri)} s` : ''}`; for (const b of [$('bplane'), $('plane')]) { b.style.setProperty('--c', P.air2 + '%'); b.classList.toggle('ready', P.air2 >= 100); } $('plane').textContent = P.air2 >= 100 ? 'Avión listo: pulsa Q' : `Avión ${Math.floor(P.air2)} %`; $('cross').classList.toggle('on', !!aimAt()?.e);
  const c = cos(P.yaw), s = sin(P.yaw), k = 2.6; rc.clearRect(0, 0, 232, 232); rc.save(); rc.beginPath(); rc.arc(116, 116, 112, 0, 7); rc.fillStyle = '#17301fcc'; rc.fill(); rc.lineWidth = 5; rc.strokeStyle = '#ffedb8'; rc.stroke(); rc.clip();
  const dot = (o, r, col, edge) => { const dx = o.x - P.x, dz = o.z - P.z; let x = (dx * c - dz * s) * k, y = (dx * s + dz * c) * k; const d = hypot(x, y); if (edge && d > 102) { x *= 102 / d; y *= 102 / d; } rc.fillStyle = col; rc.beginPath(); rc.arc(116 + x, 116 + y, r, 0, 7); rc.fill(); };
  for (const p of PONDS) dot(p, p.r * k, '#4cc9f0'); for (const t of trees) if (!t.fire) dot(t, 3, t.hp > 0 ? '#5f9b4c' : '#000'); for (const t of fires) dot(t, 8, '#ff8a1c', 1); for (const d of deer) if (d.trap) dot(d, 8, '#7dff9a', 1); for (const q of kits) dot(q, 6, KIT[q.k][1]); for (const f of foes) if (!f.down) dot(f, 8, f.work > 0 ? '#ffd23f' : '#ff3b30', 1);
  rc.fillStyle = '#fff'; rc.beginPath(); rc.moveTo(116, 104); rc.lineTo(125, 126); rc.lineTo(107, 126); rc.fill(); rc.restore();
}
function animals(dt) {
  // De vez en cuando un ciervo queda paralizado junto a un fuego y hay que apagarlo
  if (mode === 'play' && (trapT -= dt) < 0) { trapT = 3; if (!deer.some(d => d.trap)) for (const t of fires) { if (t.hp < .55) continue; const d = deer.find(d => hypot(d.x - t.x, d.z - t.z) < 16); if (d) { d.trap = t; trapT = 22; toast('¡Un ciervo está atrapado! Apaga el fuego (flecha verde)', 2600); break; } } }
  for (const d of deer) {
    if (d.trap) { const t = d.trap; d.a.visible = mode === 'play'; d.a.scale.setScalar(clamp(hypot(d.x - P.x, d.z - P.z) / 16, .7, 2.6)); d.m.position.x = d.x + sin(clock * 40) * .02;
      if (t.fire <= 0) { d.trap = null; d.a.visible = false; d.w = 0; if (t.hp > 0 && mode === 'play') { saved++; pts(250); charge(15); stat('ciervo', 1, 10, 'ciervo'); toast('¡Ciervo rescatado!', 1800); [523, 659, 880].forEach((f, i) => tone(f, f, .25, .1, 'sine', i * .1)); for (let i = 0; i < 14; i++) flames.add(d.x + rnd(-.6, .6), d.m.position.y + 1.5, d.z + rnd(-.6, .6), rnd(-.5, .5), rnd(1, 2.5), rnd(-.5, .5), 1.2, .16, 0, '#7dff9a'); } } continue; }
    const f = fires.find(t => hypot(t.x - d.x, t.z - d.z) < 11); if (f && d.w > .5) { const a = atan2(d.z - f.z, d.x - f.x); d.tx = clamp(d.x + cos(a) * 20, -45, 45); d.tz = clamp(d.z + sin(a) * 20, -45, 45); d.w = 0; d.run = 1; }
    const dx = d.tx - d.x, dz = d.tz - d.z, r = hypot(dx, dz);
    if ((d.w -= dt) > 0 || r < 1) { if (r < 1 && d.w <= 0) d.w = rnd(2, 6); if (d.w < .1 && d.w > 0) { d.tx = rnd(-38, 38); d.tz = rnd(-38, 38); d.w = 0; d.run = 0; } }
    else { const v = (d.run ? 8 : 2) * dt; d.x += dx / r * v; d.z += dz / r * v; push(d, .6); let a = atan2(-dx, -dz) - d.yaw; d.yaw += atan2(sin(a), cos(a)) * min(1, dt * 5); d.p += v * 2; }
    const y = H(d.x, d.z); d.m.position.set(d.x, PONDS.some(p => hypot(d.x - p.x, d.z - p.z) < p.r) ? y + .4 : y + abs(sin(d.p)) * (d.run ? .35 : .06), d.z); d.m.rotation.y = d.yaw;
  }
}
let last = 0, orbit = .6, slow = 0, frames = 0;
function step(dt) {
  if (mode === 'pause') return; U.time.value += dt; mix();
  if (mode === 'play') { world(dt); play(dt); if (mode === 'play') hud(dt); }
  else if (mode === 'menu') { if (!still) orbit += dt * .04; cam.position.set(sin(orbit) * 24, 8.5, cos(orbit) * 24); const n = innerWidth > 760 ? .32 : 0; cam.rotation.set(-.12, orbit + n, 0); }
  gun.visible = mode !== 'menu'; animals(dt); weather(dt);
  // Ambiente: polen de día, luciérnagas de noche, humo de la chimenea
  const q = mode === 'menu' ? { x: 0, z: 6 } : P, night = LEVELS[lv].night; if (random() < dt * 9) { const a = rnd(0, 6.3), d = rnd(3, 16), x = q.x + cos(a) * d, z = q.z + sin(a) * d; flames.add(x, H(x, z) + rnd(.4, 3), z, rnd(-.4, .4), rnd(-.1, .3), rnd(-.4, .4), 4, night ? .13 : .05, 0, night ? '#c8ff5a' : '#fff2c0', night ? 1 : .6); }
  if (random() < dt * 2.5) smoke.add(CAB.x + 1.5, CAB.y + 4.9, CAB.z - 1, .5, 1.2, .1, 4, .7, 0, '#c9c4c0', .4);
  if (ac && mode === 'play' && !night && fires.length < 3 && random() < dt * .35) { const f = rnd(2200, 3400); for (let i = 0; i < 3; i++) tone(f, f * rnd(1.1, 1.4), .09, .018, 'sine', i * .13); }
  smoke.step(dt, k => .45 + k * 1.2, scol, k => .6 * min(1, k * 8) * (1 - k)); flames.step(dt, k => k < .15 ? .4 + k * 4 : 1.1 - k * .55, fcol, k => min(1, k * 8) * (1 - k * k)); drops.step(dt, k => .5 + k * 2.6, () => WET, k => .75 * (1 - k * .7), p => { if (!water(p)) return false; if (random() < .35) smoke.add(p.x, p.y, p.z, rnd(-1, 1), rnd(.5, 2), rnd(-1, 1), .45, .35, 3, '#e6f8ff', .7); return true; });
  if (flight) { flight.t += dt * 110 / max(4, flight.d); dart.visible = flight.t < 1; dart.position.lerpVectors(flight.o, flight.e, min(1, flight.t)); dart.lookAt(flight.o); if (flight.t >= 1) flight = null; }
  const nf = [...fires].sort((a, b) => hypot(a.x - P.x, a.z - P.z) - hypot(b.x - P.x, b.z - P.z)); fireLights.forEach((l, i) => { const t = nf[i]; l.intensity = t ? 75 * t.fire * rnd(.8, 1.1) : 0; if (t) l.position.set(t.x, t.y + 4, t.z); });
  const f = mode === 'menu' ? { x: 0, z: 0 } : P; sun.target.position.set(Math.round(f.x / 2) * 2, 0, Math.round(f.z / 2) * 2); sun.position.set(...LEVELS[lv].dir).normalize().multiplyScalar(80).add(sun.target.position); sky.position.copy(cam.position);
}
function loop(t) {
  requestAnimationFrame(loop); const d = (t - last) / 1000; last = t; step(clamp(d, 0, .05)); music(); renderer.render(scene, cam);
  // Si la tableta va justa, baja la calidad sola
  if (d < .5 && mode === 'play') { slow += d; if (++frames === 90) { const a = slow / 90; if (a > .026) { if (ratio > 1) { ratio = max(1, ratio - .25); renderer.setPixelRatio(ratio); resize(); } else if (grass.count > 4500) grass.count = 4200; else if (sun.castShadow) sun.castShadow = false; else if (ratio > .7) { ratio -= .15; renderer.setPixelRatio(ratio); resize(); } } frames = slow = 0; } }
}
menu();
// Botón Atrás de Android: devuelve false cuando ya no queda nada que cerrar
const back = () => { if (mode === 'play') pause(); else if (mode !== 'menu') menu(); else if (!$('info').hidden) $('iback').click(); else return false; return true; };
window.juego = { save, music: () => ({ gain: mg?.gain.value, song, beat, heat }), tap: () => { const a = ac.createAnalyser(); a.fftSize = 8192; out.connect(a); return () => { const d = new Float32Array(8192); a.getFloatTimeDomainData(d); return Math.sqrt(d.reduce((x, y) => x + y * y, 0) / 8192); }; }, back, audio: () => ac && { fuego: crack.gain.value, agua: hiss.gain.value }, callPlane, dropKit, P, input, trees, start, step, spawn, get foes() { return foes; }, get mode() { return mode; }, get fires() { return fires; }, get left() { return left; }, get alive() { return alive; }, render: () => renderer.render(scene, cam) };
requestAnimationFrame(loop);

// En la app el sonido puede empezar sin tocar la pantalla
if (location.host === 'appassets.androidplatform.net') audio();
