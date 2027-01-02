'use strict';
/* Motor de sonido: instrumentos grabados (bank.js + samples/) y sintetizadores. */
const SR=44100, mtof=p=>440*Math.pow(2,(p-69)/12);
const INST={
  piano:{n:'Piano de cola',fam:'keys',bank:'piano',rel:.22},
  epiano:{n:'Piano eléctrico',fam:'keys',bank:'epiano',rel:.12},
  upright:{n:'Piano vertical',fam:'keys',bank:'upright',rel:.2},
  organ:{n:'Órgano',fam:'keys'},
  pipe:{n:'Órgano de iglesia',fam:'keys',bank:'pipe',rel:.3},
  harpsi:{n:'Clavecín',fam:'keys',bank:'harpsi',rel:.12},
  vibes:{n:'Vibráfono',fam:'mallet',bank:'vibes',rel:.5},
  marimba:{n:'Marimba',fam:'mallet',bank:'marimba',rel:.4,ring:1},
  xylo:{n:'Xilófono',fam:'mallet',bank:'xylo',rel:.4,ring:1},
  glock:{n:'Glockenspiel',fam:'mallet',bank:'glock',rel:.8,ring:1},
  kalimba:{n:'Kalimba',fam:'mallet',bank:'kalimba',rel:.5,ring:1},
  bells:{n:'Campanas tubulares',fam:'mallet',bank:'bells',rel:1.2,ring:1},
  kit:{n:'Batería acústica',fam:'drums',bank:'kit',drum:1},
  latin:{n:'Percusión latina',fam:'drums',bank:'latin',drum:1},
  ekit:{n:'Caja de ritmos',fam:'drums',drum:1},
  aguitar:{n:'Guitarra acústica',fam:'guitar',bank:'aguitar',rel:.12,ring:1},
  nylon:{n:'Guitarra española',fam:'guitar',bank:'nylon',rel:.12,ring:1},
  cguitar:{n:'Guitarra eléctrica limpia',fam:'guitar',bank:'eguitar',rel:.1,ring:1,amp:'limpio'},
  eguitar:{n:'Guitarra eléctrica',fam:'guitar',bank:'eguitar',rel:.1,ring:1,amp:'rock'},
  bass:{n:'Bajo eléctrico',fam:'bass',bank:'bass',rel:.08},
  cbass:{n:'Contrabajo',fam:'bass',bank:'cbass',rel:.12},
  sbass:{n:'Bajo sintetizado',fam:'bass'},
  strings:{n:'Orquesta de cuerda',fam:'orch',bank:'strings',rel:.35},
  violin:{n:'Violín',fam:'orch',bank:'violin',rel:.2},
  pizz:{n:'Cuerda pellizcada',fam:'orch',bank:'pizz',rel:.4,ring:1},
  harp:{n:'Arpa',fam:'orch',bank:'harp',rel:.7,ring:1},
  sax:{n:'Saxo tenor',fam:'wind',bank:'sax',rel:.12},
  trumpet:{n:'Trompeta',fam:'wind',bank:'trumpet',rel:.12},
  trombone:{n:'Trombón',fam:'wind',bank:'trombone',rel:.13},
  horn:{n:'Trompa',fam:'wind',bank:'horn',rel:.16},
  clarinet:{n:'Clarinete',fam:'wind',bank:'clarinet',rel:.12},
  oboe:{n:'Oboe',fam:'wind',bank:'oboe',rel:.12},
  bassoon:{n:'Fagot',fam:'wind',bank:'bassoon',rel:.12},
  flute:{n:'Flauta',fam:'wind',bank:'flute',rel:.14},
  recorder:{n:'Flauta dulce',fam:'wind',bank:'recorder',rel:.1},
  harmonica:{n:'Armónica',fam:'wind',bank:'harmonica',rel:.1},
  lead:{n:'Sinte solista',fam:'synth'},
  pad:{n:'Colchón',fam:'synth'},
  mic:{n:'Micrófono',fam:'audio'},
  amp:{n:'Guitarra o bajo real',fam:'audio',amp:'crunch'}
};
/* ajustes de canal: ganancia, graves, medios, agudos (−1…1), compresor, eco y coro (0…1) */
const CAN={gan:0,g:0,m:0,a:0,comp:0,eco:0,coro:0},canal=t=>Object.assign({},CAN,t.can);
/* las piezas que no se usan no se montan: así no gastan */
const forma=t=>{const c=canal(t);return[t.inst,t.fx,c.g||c.m||c.a?1:0,c.comp>0?1:0,c.eco>0?1:0,c.coro>0?1:0].join()};
/* equilibrio de volumen entre instrumentos */
const VOL={strings:1.7,nylon:1.6,piano:1.2,epiano:1.4,violin:1.25,bass:.75,lead:1.5,pad:1.4,eguitar:1.15,trumpet:.9};
const isAudio=t=>INST[t.inst].fam==='audio';
const DRUMS=[[49,'Crash'],[51,'Ride'],[46,'Charles abierto'],[42,'Charles cerrado'],
  [48,'Tom agudo'],[45,'Tom medio'],[41,'Tom base'],[70,'Maraca'],
  [36,'Bombo'],[38,'Caja'],[37,'Aro'],[39,'Palmas']];
const KIT=[[57,'Crash 2'],[49,'Crash'],[53,'Campana'],[51,'Ride'],[46,'Charles abierto'],[42,'Charles cerrado'],[44,'Charles pie'],
  [48,'Tom agudo'],[45,'Tom medio'],[41,'Tom base'],[37,'Aro'],[38,'Caja'],[36,'Bombo'],[39,'Palmas'],[70,'Maraca']];
const LATIN=[[60,'Bongó agudo'],[61,'Bongó grave'],[62,'Conga tapada'],[63,'Conga'],[64,'Tumba'],[65,'Timbal agudo'],[66,'Timbal grave'],
  [67,'Cajón grave'],[68,'Cajón agudo'],[56,'Cencerro'],[75,'Claves'],[73,'Güiro'],[70,'Maraca'],[54,'Pandereta']];
const drumList=i=>i==='kit'?KIT:i==='latin'?LATIN:DRUMS;
const DGAIN={36:1,38:.85,37:.5,42:.36,44:.34,46:.45,49:.55,57:.55,51:.45,53:.45,48:.8,45:.8,41:.85,39:.5,70:.32,56:.45,75:.5,73:.4,54:.4,67:.85,68:.6};

/* sinusoide amortiguada por recurrencia: muy barata */
function damp(o,f,a,tau,ph=0){
  const w=2*Math.PI*f/SR,r=Math.exp(-1/(tau*SR)),k=2*r*Math.cos(w),r2=r*r;
  let y1=a*Math.sin(ph-w)/r,y2=a*Math.sin(ph-2*w)/r2;
  const n=Math.min(o.length,Math.ceil(tau*SR*8));
  for(let i=0;i<n;i++){const y=k*y1-r2*y2;o[i]+=y;y2=y1;y1=y}
}
function finish(o,peak,att=.001,fade=.04){
  let m=0;for(const x of o)m=Math.max(m,Math.abs(x));
  const g=m?peak/m:0,A=att*SR,F=fade*SR,L=o.length;
  for(let i=0;i<L;i++)o[i]*=g*Math.min(1,(i+1)/A,(L-i)/F);
  return o;
}
let seed=7;const rnd=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/2147483648-1};
function noise(o,a,tau,hp,lp=1,at=0){
  let l=0,h=0;const s=at*SR|0;
  for(let i=s;i<o.length;i++){const x=rnd();l+=lp*(x-l);h+=hp*(l-h);o[i]+=(l-h)*a*Math.exp(-(i-s)/(tau*SR))}
}
function sweep(o,f0,f1,tf,a,tau){
  let ph=0;for(let i=0;i<o.length;i++){const t=i/SR;ph+=2*Math.PI*(f1+(f0-f1)*Math.exp(-t/tf))/SR;o[i]+=a*Math.sin(ph)*Math.exp(-t/tau)}
}
function metal(o,a,tau,base){for(const m of [1,1.34,1.79,2.23,2.71,3.37])damp(o,base*m,a,tau,m)}
function renderDrum(p,e){
  const B=s=>new Float32Array(s*SR|0);let o;
  switch(p){
    case 36:o=B(e?.9:.5);e?sweep(o,170,46,.035,1,.32):(sweep(o,150,54,.022,1,.14),noise(o,.25,.006,.05,.4));return finish(o,.98,.0008);
    case 38:o=B(.4);if(e){sweep(o,260,180,.02,.6,.07);noise(o,.7,.11,.12)}else{damp(o,186,.5,.07);damp(o,331,.28,.05);noise(o,.75,.085,.07,.75)}return finish(o,.8,.0005);
    case 37:o=B(.12);damp(o,e?1700:820,.7,.012);damp(o,e?2300:1650,.5,.009);noise(o,.3,.004,.2);return finish(o,.55,.0003,.02);
    case 39:o=B(.4);for(const t of [0,.011,.023])noise(o,.6,.007,.14,.5,t);noise(o,.55,.08,.14,.5,.032);return finish(o,.65,.0005);
    case 42:o=B(.12);noise(o,.8,e?.018:.026,.62);metal(o,.05,.02,3100);return finish(o,.36,.0004,.03);
    case 46:o=B(.7);noise(o,.8,.19,.62);metal(o,.05,.2,3100);return finish(o,.36,.0005,.1);
    case 49:o=B(2.2);noise(o,.8,.5,.45);metal(o,.05,.5,2350);return finish(o,.5,.001,.5);
    case 51:o=B(1.6);noise(o,.22,.35,.6);metal(o,.09,.4,2890);damp(o,5200,.2,.08);return finish(o,.36,.0005,.4);
    case 48:case 45:case 41:{o=B(.7);const f={48:190,45:138,41:96}[p];sweep(o,f*(e?2:1.35),f,.04,1,.2);if(!e)noise(o,.12,.02,.05,.4);return finish(o,.8,.001)}
    default:o=B(.1);noise(o,.8,.022,.5);return finish(o,.32,.012,.02);
  }
}
/* ---- banco de sonidos grabados ---- */
const smp=new Map(),loads=new Map(),lastV={};
let decCtx=null;
function loadInst(i){
  const k=INST[i].bank;
  if(!k){if(i==='ekit'&&!loads.has(i))loads.set(i,new Promise(ok=>{const q=[...DRUMS];const go=()=>{const d=q.shift();if(!d)return ok();synthDrum(d[0]);setTimeout(go,2)};go()}));return loads.get(i)||Promise.resolve()}
  if(loads.has(k))return loads.get(k);
  decCtx=decCtx||new OfflineAudioContext(1,1,SR);
  const q=BANK[k].map(e=>e[0]),one=async()=>{for(let f;f=q.shift();){const r=await fetch('samples/'+f);if(!r.ok)throw Error('falta el sonido '+f);smp.set(f,await decCtx.decodeAudioData(await r.arrayBuffer()))}};
  const p=Promise.all([one(),one(),one(),one()]).catch(e=>{loads.delete(k);throw e});loads.set(k,p);return p;
}
const isReady=i=>{const k=INST[i].bank;return !k||BANK[k].every(e=>smp.has(e[0]))};
function synthDrum(p){const k='e'+p;let b=smp.get(k);if(!b){const d=renderDrum(p,true);b=new AudioBuffer({length:d.length,sampleRate:SR,numberOfChannels:1});b.copyToChannel(d,0);smp.set(k,b)}return b}
/* elige la grabación: nota más cercana, capa según la fuerza, y variante distinta de la anterior */
function sample(inst,p,v){
  if(inst==='ekit')return{b:synthDrum(p),r:1};
  const B=BANK[INST[inst].bank];
  if(INST[inst].drum){
    let r=1,q=p;if(p===45){q=48;r=.84}
    const L=B.filter(e=>e[1]===q&&smp.has(e[0]));if(!L.length)return null;
    const ls=[...new Set(L.map(e=>e[2]))].sort((a,b)=>a-b),l=ls[Math.min(ls.length-1,Math.floor(v*ls.length))],vs=L.filter(e=>e[2]===l);
    let c=vs[Math.floor(Math.random()*vs.length)];if(vs.length>1&&c===lastV[p])c=vs[(vs.indexOf(c)+1)%vs.length];lastV[p]=c;
    return{b:smp.get(c[0]),r}}
  let best=null,bd=1e9;const two=B.some(e=>e[2]===1),want=two&&v>.62?1:0;
  for(const e of B){if(!smp.has(e[0]))continue;const d=Math.abs(e[1]-p)+(e[2]===want?0:50);if(d<bd){bd=d;best=e}}
  return best&&{b:smp.get(best[0]),r:Math.pow(2,(p-best[1])/12),loop:best.length>3?best.slice(3):null,two};
}

/* ---- amplificador ---- */
const AMPS={limpio:{n:'Limpio',g:.1,b:.5,m:.45,t:.6,e:0,v:.6},crunch:{n:'Crunch',g:.42,b:.5,m:.6,t:.55,e:0,v:.6},rock:{n:'Rock',g:.62,b:.55,m:.6,t:.55,e:.08,v:.6},
  metal:{n:'Metal',g:.95,b:.7,m:.3,t:.65,e:0,v:.55},solo:{n:'Solista',g:.75,b:.45,m:.75,t:.5,e:.45,v:.6},bajo:{n:'Bajo',g:.2,b:.75,m:.5,t:.3,e:0,v:.65}};
const ampOf=t=>t.amp||AMPS[INST[t.inst].amp];
function makeAmp(ctx,a){
  const G=v=>{const g=ctx.createGain();g.gain.value=v;return g},hp=bq(ctx,'highpass',70),tight=bq(ctx,'peaking',750,4,.6),pre=G(1),sh=ctx.createWaveShaper(),c=new Float32Array(2049);
  for(let i=0;i<2049;i++){const x=(i/1024-1)*6;c[i]=Math.tanh(x+.18)-Math.tanh(.18)}sh.curve=c;sh.oversample='2x';
  const div=G(1/6),dc=bq(ctx,'highpass',35),B=bq(ctx,'lowshelf',180),Mi=bq(ctx,'peaking',700,0,.7),Tr=bq(ctx,'highshelf',2600),l1=bq(ctx,'lowpass',5200,0,.9),l2=bq(ctx,'lowpass',6200),out=G(1),
    dl=ctx.createDelay(1),fb=G(.35),wet=G(0);dl.delayTime.value=.36;
  chain(hp,tight,pre,div,sh,dc,B,Mi,Tr,l1,l2,out);l2.connect(dl);dl.connect(fb);fb.connect(dl);dl.connect(wet);wet.connect(out);
  const set=(a,now)=>{const s=(p,v)=>now?p.value=v:p.setTargetAtTime(v,ctx.currentTime,.02),d=1+a.g*a.g*90;
    s(pre.gain,d);s(B.gain,(a.b-.5)*22);s(Mi.gain,(a.m-.5)*20);s(Tr.gain,(a.t-.5)*22);s(wet.gain,a.e*.7);s(out.gain,a.v*a.v*2.8*.2/Math.tanh(.2*d))};
  set(a,true);return{inp:hp,out,set};
}

const FX={limpio:'Limpio',calido:'Cálido',estudio:'Estudio',eco:'Eco',telefono:'Teléfono'};
function shaper(ctx,k){const s=ctx.createWaveShaper(),c=new Float32Array(1025);for(let i=0;i<1025;i++){const x=i/512-1;c[i]=Math.tanh(x*k)/Math.tanh(k)}s.curve=c;s.oversample='2x';return s}
function bq(ctx,type,f,g=0,q=.7){const b=ctx.createBiquadFilter();b.type=type;b.frequency.value=f;b.gain.value=g;b.Q.value=q;return b}
function chain(...n){for(let i=1;i<n.length;i++)n[i-1].connect(n[i]);return n[n.length-1]}
const irs=new Map();
function makeMaster(ctx){
  const sum=ctx.createGain(),comp=ctx.createDynamicsCompressor(),rev=ctx.createConvolver();
  sum.gain.value=1;comp.threshold.value=-10;comp.ratio.value=6;comp.attack.value=.004;comp.release.value=.18;
  // la reverberación debe ir a la frecuencia del dispositivo (48 kHz en casi todos los teléfonos)
  const sr=ctx.sampleRate;let ir=irs.get(sr);
  if(!ir){ir=[0,1].map(()=>{const d=new Float32Array(sr*1.9);let l=0;for(let i=0;i<d.length;i++){const t=i/sr;l+=(.6*Math.exp(-t*1.6)+.05)*(rnd()-l);d[i]=l*Math.exp(-t*3.2)*Math.min(1,i/400)}return d});irs.set(sr,ir)}
  const b=ctx.createBuffer(2,ir[0].length,sr);ir.forEach((d,i)=>b.copyToChannel(d,i));rev.buffer=b;
  rev.connect(sum);sum.connect(comp);
  const lim=ctx.createWaveShaper(),c=new Float32Array(4097);for(let i=0;i<4097;i++){const x=(i/2048-1)*2,a=Math.abs(x);c[i]=Math.sign(x)*(a<.75?a:.75+.24*Math.tanh((a-.75)/.24))}
  lim.curve=c;const pre=ctx.createGain();pre.gain.value=.5;comp.connect(pre);pre.connect(lim);lim.connect(ctx.destination);
  const an=ctx.createAnalyser();an.fftSize=1024;lim.connect(an);
  return {ctx,sum,rev,out:comp,an};
}
function makeTrack(M,t){
  const {ctx}=M,inp=ctx.createGain(),out=ctx.createGain(),pan=ctx.createStereoPanner(),send=ctx.createGain();
  let end=inp;const fx=t.fx||'limpio';
  let amp=null;if(INST[t.inst].amp){amp=makeAmp(ctx,ampOf(t));inp.connect(amp.inp);end=amp.out}
  if(t.inst==='mic'){
    if(fx==='calido')end=chain(inp,bq(ctx,'highpass',70),bq(ctx,'lowshelf',220,4),bq(ctx,'highshelf',5000,-4));
    if(fx==='estudio'){const c=ctx.createDynamicsCompressor();c.threshold.value=-28;c.ratio.value=4;const g=ctx.createGain();g.gain.value=1.5;
      end=chain(inp,bq(ctx,'highpass',90),bq(ctx,'peaking',300,-3),bq(ctx,'highshelf',6000,4),c,g)}
    if(fx==='telefono')end=chain(inp,bq(ctx,'highpass',500),bq(ctx,'lowpass',2800),shaper(ctx,3));
    if(fx==='eco'){const d=ctx.createDelay(1.5),fb=ctx.createGain(),o=ctx.createGain();d.delayTime.value=.34;fb.gain.value=.38;inp.connect(o);inp.connect(d);d.connect(fb);fb.connect(d);fb.connect(o);end=o}
  }
  const c=canal(t),G={},k=forma(t).split(',');
  if(t.inst==='mic'||INST[t.inst].amp){G.gan=ctx.createGain();end.connect(G.gan);end=G.gan}
  if(k[2]==='1'){G.g=bq(ctx,'lowshelf',200);G.m=bq(ctx,'peaking',1000,0,.8);G.a=bq(ctx,'highshelf',4500);end=chain(end,G.g,G.m,G.a)}
  if(k[3]==='1'){G.comp=ctx.createDynamicsCompressor();G.comp.attack.value=.006;G.comp.release.value=.16;G.sube=ctx.createGain();end=chain(end,G.comp,G.sube)}
  if(k[5]==='1'){const s=ctx.createGain();end.connect(s);G.cw=[];for(const[d,f]of[[.016,.7],[.023,1.1]]){const r=ctx.createDelay(.06),o=ctx.createOscillator(),q=ctx.createGain(),w=ctx.createGain();r.delayTime.value=d;o.frequency.value=f;q.gain.value=.0032;o.connect(q);q.connect(r.delayTime);o.start();end.connect(r);r.connect(w);w.connect(s);G.cw.push(w)}end=s}
  if(k[4]==='1'){const s=ctx.createGain(),d=ctx.createDelay(2),f=ctx.createGain(),l=bq(ctx,'lowpass',4200);G.ed=d;G.ew=ctx.createGain();f.gain.value=.38;end.connect(s);end.connect(d);chain(d,l,f,d);l.connect(G.ew);G.ew.connect(s);end=s}
  const an=ctx.createAnalyser();an.fftSize=1024;pan.connect(an);
  end.connect(out);out.connect(pan);pan.connect(M.sum);pan.connect(send);send.connect(M.rev);
  return {ctx,inp,out,pan,send,amp,an,can:G,k:forma(t),inst:t.inst,oh:null};
}
function setTrack(G,t,song,now){
  const solo=song.tracks.some(x=>x.solo),on=!t.mute&&(!solo||t.solo),T=G.ctx;
  const s=(p,v)=>now?p.setValueAtTime(v,0):p.setTargetAtTime(v,T.currentTime,.015);
  s(G.out.gain,on?t.vol*t.vol*1.5:0);s(G.pan.pan,t.pan);s(G.send.gain,t.rev*.9);
  const c=canal(t),g=G.can;if(g.gan)s(g.gan.gain,Math.pow(4,c.gan));if(g.g){s(g.g.gain,c.g*15);s(g.m.gain,c.m*12);s(g.a.gain,c.a*15)}
  if(g.comp){s(g.comp.threshold,-6-c.comp*34);s(g.comp.ratio,1.5+c.comp*6.5);s(g.sube.gain,1+c.comp*.5)}
  if(g.cw)for(const w of g.cw)s(w.gain,c.coro*.75);if(g.ed){s(g.ew.gain,c.eco*.8);s(g.ed.delayTime,Math.min(1.9,(song.bpm?60/song.bpm:.5)*.75))}
}
/* toca una nota; d=null la deja sonando hasta stop(); bends=[[segundos,semitonos]…] */
function playNote(G,p,v,t,d,bends){
  const {ctx,inst}=G,I=INST[inst],g=ctx.createGain(),A=g.gain,vol=VOL[inst]||1;let src=[],rel=I.rel||.1,peak=1;
  t=Math.max(t,ctx.currentTime);
  if(I.drum||I.bank){
    const q=sample(inst,p,v);if(!q)return{done:true,stop(){},bend(){}};
    g.connect(G.inp);const s=ctx.createBufferSource();s.buffer=q.b;s.playbackRate.value=q.r;
    if(q.loop){s.loop=true;s.loopStart=q.loop[0];s.loopEnd=q.loop[1]}
    peak=I.drum?(DGAIN[p]||.7)*(.12+.88*v*v)*(inst==='ekit'?1.1:1):vol*(.18+.82*Math.pow(v,1.4));A.setValueAtTime(peak,t);
    if(I.drum||q.two)s.connect(g);
    else{const f=bq(ctx,'lowpass',Math.min(18000,1500+mtof(p)*2+v*v*14000));s.connect(f);f.connect(g)}
    src=[s];
    if(I.drum){if((p===42||p===44||p===46)&&G.oh){try{G.oh.setTargetAtTime(0,t,.018)}catch(e){}G.oh=null}if(p===46)G.oh=A}
  }else{
    g.connect(G.inp);const f=mtof(p),osc=(type,mul,det)=>{const o=ctx.createOscillator();if(typeof type==='string')o.type=type;else o.setPeriodicWave(type);o.frequency.value=f*mul;o.detune.value=det;src.push(o);return o};
    if(inst==='organ'){
      if(!ctx._org)ctx._org=ctx.createPeriodicWave(new Float32Array(17),new Float32Array([0,.8,.7,.5,.5,0,.25,0,.35,0,.1,0,.1,0,0,0,.12]));
      osc(ctx._org,.5,0).connect(g);osc(ctx._org,.5,5).connect(g);A.setValueAtTime(0,t);A.linearRampToValueAtTime(.16,t+.008);rel=.06;
    }else{
      const cfg={pad:[['triangle',1,-7],['sawtooth',1,7],['sine',.5,0]],lead:[['sawtooth',1,-5],['square',1,6]],sbass:[['sawtooth',1,0],['square',.5,4]]}[inst];
      const lp=bq(ctx,'lowpass',1000,0,inst==='sbass'?4:inst==='lead'?2:.6),F=lp.frequency;
      cfg.forEach(c=>osc(...c).connect(lp));lp.connect(g);
      const lv={pad:.16,lead:.15,sbass:.3}[inst]*vol*(.4+.6*v),at={pad:.3,lead:.008,sbass:.004}[inst];
      A.setValueAtTime(0,t);A.linearRampToValueAtTime(lv,t+at);
      if(inst==='pad'){F.setValueAtTime(400,t);F.linearRampToValueAtTime(1500+v*1000,t+.8)}
      else{F.setValueAtTime(Math.min(12000,f*2+v*6000),t);F.setTargetAtTime(Math.min(9000,f*2+500),t+.01,inst==='lead'?.25:.12)}
      rel={pad:.6,lead:.09,sbass:.05}[inst];
    }
  }
  const det=src.map(s=>s.detune.value);
  if(bends)for(const[dt,semi]of bends)src.forEach((s,i)=>s.detune.setTargetAtTime(det[i]+semi*100,t+dt,.012));
  src.forEach(s=>s.start(t));
  const h={src,end:Infinity,bend(semi){src.forEach((s,i)=>s.detune.setTargetAtTime(det[i]+semi*100,ctx.currentTime,.012))},stop(at){
    at=Math.max(at,t+.01);if(at>=h.end)return;h.end=at;
    try{if(A.cancelAndHoldAtTime)A.cancelAndHoldAtTime(at);else A.cancelScheduledValues(at);A.setTargetAtTime(0,at,rel/3);src.forEach(s=>s.stop(at+rel*2.2))}catch(e){}
  }};
  src[0].onended=()=>{h.done=true;g.disconnect()};
  if(d!=null&&!I.drum)h.stop(t+d);
  return h;
}
function playAudio(G,buf,t,off,dur){
  const s=G.ctx.createBufferSource(),g=G.ctx.createGain();s.buffer=buf;s.connect(g);g.connect(G.inp);
  t=Math.max(t,G.ctx.currentTime);g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(1,t+.005);
  s.start(t,off,dur);const h={stop(at){try{g.gain.setTargetAtTime(0,at,.01);s.stop(at+.06)}catch(e){}}};s.onended=()=>{h.done=true;g.disconnect()};return h;
}
/* programa todo lo que empieza en [b0,b1) pulsos */
function schedule(graphs,song,audio,b0,b1,timeOf,limit,first){
  const hs=[],ev=[],spb=60/song.bpm;
  for(const t of song.tracks){const G=graphs.get(t.id);if(!G)continue;
    for(const r of t.regions){const end=Math.min(r.start+r.len,limit);
      if(r.audio){const b=audio.get(r.audio);if(!b)continue;
        const at=r.start>=b0&&r.start<b1?r.start:first&&r.start<b0&&end>b0?b0:null;
        if(at!=null&&end>at)hs.push(playAudio(G,b,timeOf(at),(at-r.start)*spb,(end-at)*spb));continue}
      for(let k=Math.max(0,Math.floor((b0-r.start)/r.clen));r.start+k*r.clen<Math.min(b1,end);k++)
        for(const n of r.notes){const x=r.start+k*r.clen+n.t;
          if(n.t<r.clen&&x>=b0&&x<b1&&x<end-1e-6)ev.push([x,G,n,Math.min(n.d,end-x)*spb])}
    }}
  ev.sort((a,b)=>a[0]-b[0]);for(const[x,G,n,d]of ev)hs.push(playNote(G,n.p,n.v,timeOf(x),d,n.b&&n.b.map(([a,c])=>[a*spb,c])));
  return hs;
}
const volM=s=>{const v=s.vol==null?.75:s.vol;return v*v/.5625};
const songEnd=s=>Math.max(0,...s.tracks.flatMap(t=>t.regions.map(r=>r.start+r.len)));
async function renderSong(song,audio,va=()=>0){
  await Promise.all(song.tracks.map(t=>loadInst(t.inst)));
  const spb=60/song.bpm,end=songEnd(song),ctx=new OfflineAudioContext(2,Math.ceil((end*spb+2.2)*SR),SR);
  const M=makeMaster(ctx),gs=new Map();M.sum.gain.value=volM(song);
  for(const t of song.tracks){const G=makeTrack(M,t);setTrack(G,t,song,true);gs.set(t.id,G)}
  // se programa por compases: cargar todas las notas de golpe hace lentas las canciones largas
  const put=b=>schedule(gs,song,audio,b,Math.min(b+4,end),x=>x*spb,end,b===0);
  put(0);for(let b=4;b<end;b+=4)ctx.suspend(b*spb-.05).then(()=>{put(b);va(b/end);ctx.resume()});
  return ctx.startRendering();
}
function toWav(b){
  const L=b.getChannelData(0),R=b.getChannelData(1),n=L.length,v=new DataView(new ArrayBuffer(44+n*4));let m=0;
  for(let i=0;i<n;i++)m=Math.max(m,Math.abs(L[i]),Math.abs(R[i]));
  const g=m>.98?.98/m:1,S=(o,s)=>[...s].forEach((c,i)=>v.setUint8(o+i,c.charCodeAt(0)));
  S(0,'RIFF');v.setUint32(4,36+n*4,true);S(8,'WAVEfmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,2,true);
  v.setUint32(24,b.sampleRate,true);v.setUint32(28,b.sampleRate*4,true);v.setUint16(32,4,true);v.setUint16(34,16,true);S(36,'data');v.setUint32(40,n*4,true);
  for(let i=0,o=44;i<n;i++,o+=4){v.setInt16(o,L[i]*g*32767,true);v.setInt16(o+2,R[i]*g*32767,true)}
  return v.buffer;
}

/* ---------- teoría y bucles ---------- */
const NOTE=['Do','Do♯','Re','Mi♭','Mi','Fa','Fa♯','Sol','La♭','La','Si♭','Si'];
const scale=s=>s.minor?[0,2,3,5,7,8,10]:[0,2,4,5,7,9,11];
function chordsOf(s){
  const sc=scale(s),deg=i=>sc[i%7]+12*Math.floor(i/7),L=[];
  for(let i=0;i<7;i++)L.push([deg(i),deg(i+2)-deg(i),deg(i+4)-deg(i)]);
  L.push(s.minor?[7,4,7]:[10,4,7]);
  return L.map(([r,a,b])=>{const root=(s.key+r)%12;return{root,iv:[0,a,b],name:NOTE[root]+(b===6?' dim':a===3?' m':'')}});
}
function voicing(ch,inst){
  const pcs=ch.iv.map(i=>(ch.root+i)%12),fam=INST[inst].fam;
  if(fam==='guitar'){let seen=false;return[40,45,50,55,59,64].map((o,i)=>{let p=o;while(!pcs.includes(p%12))p++;if(p%12===ch.root)seen=true;return seen||i>2?p:null})}
  if(fam==='bass'){const r=28+((ch.root-28)%12+12)%12;return[r,r+ch.iv[2],r+12,r+12+ch.iv[1]]}
  const r=48+ch.root;return[r-12,r,r+ch.iv[1],r+ch.iv[2],r+12,r+12+ch.iv[1]];
}
const grid=o=>Object.entries(o).flatMap(([p,s])=>[...s.replace(/ /g,'')].flatMap((c,i)=>c==='.'?[]:[{t:i/4,d:.25,p:+p,v:c==='X'?1:c==='x'?.8:.5}]));
const prog=s=>{const c=chordsOf(s);return(s.minor?[0,5,2,6]:[0,4,5,3]).map(i=>c[i])};
const perBar=(s,f)=>prog(s).flatMap((c,b)=>f(c,b).map(n=>({...n,t:n.t+b*4})));
const LOOPS=[
 {n:'Rock directo',i:'kit',b:4,f:()=>grid({36:'X.......X.x.....',38:'....X.......X...',42:'x.o.x.o.x.o.x.o.'})},
 {n:'Pop con palmas',i:'kit',b:4,f:()=>grid({36:'X.....x.X.......',39:'....x.......x...',42:'x.x.x.x.x.x.x...',46:'..............x.'})},
 {n:'Funk',i:'kit',b:4,f:()=>grid({36:'X..x......x..x..',38:'....X..o.o..X..o',42:'xoxoxoxoxoxoxoxo'})},
 {n:'Balada',i:'kit',b:4,f:()=>grid({36:'x.........x.....',37:'....x.......x...',51:'x.o.x.o.x.o.x.o.'})},
 {n:'Hip hop',i:'ekit',b:4,f:()=>grid({36:'X.....x...X..x..',38:'....X.......X...',42:'x.x.x.xox.x.x.xx'})},
 {n:'House',i:'ekit',b:4,f:()=>grid({36:'X...X...X...X...',39:'....x.......x...',46:'..x...x...x...x.',70:'oooooooooooooooo'})},
 {n:'Reguetón',i:'ekit',b:4,f:()=>grid({36:'X...X...X...X...',38:'...x..x....x..x.',42:'x.o.x.o.x.o.x.o.'})},
 {n:'Cumbia',i:'latin',b:4,f:()=>grid({56:'x...x...x...x...',73:'x.oox.oox.oox.oo',63:'......xx......xx',64:'....x.......x...'})},
 {n:'Salsa',i:'latin',b:8,f:()=>grid({75:'x..x..x...x.x...|x..x..x...x.x...'.replace('|',''),62:'..o.x.....o.x...'.repeat(2),63:'......xX......xX'.repeat(2),64:'..............x.'.repeat(2),56:'x...x...x...x...'.repeat(2)})},
 {n:'Bongó',i:'latin',b:4,f:()=>grid({60:'Xoo.xoo.Xoo.xoo.',61:'...x...o...x...X',70:'o.o.o.o.o.o.o.o.'})},
 {n:'Rumba con cajón',i:'latin',b:4,f:()=>grid({67:'X.....x...X.....',68:'...x..o.X..o..x.',54:'....o.......o...'})},
 {n:'Rock con ride',i:'kit',b:4,f:()=>grid({36:'X..x....X.x.....',38:'....X..o....X...',51:'x.x.x.x.x.x.x.x.',44:'....x.......x...'})},
 {n:'Bajo a corcheas',i:'bass',b:16,f:s=>perBar(s,c=>{const r=voicing(c,'bass')[0];return[0,1,2,3,4,5,6,7].map(i=>({t:i/2,d:.45,p:r,v:i%2?.65:.85}))})},
 {n:'Bajo con octavas',i:'sbass',b:16,f:s=>perBar(s,c=>{const v=voicing(c,'bass');return[0,2,0,2,0,2,1,2].map((k,i)=>({t:i/2,d:.35,p:v[k],v:.75}))})},
 {n:'Rasgueo acústico',i:'aguitar',b:16,f:s=>perBar(s,c=>{const v=voicing(c,'aguitar').filter(x=>x);return[[0,1,.85],[1,.5,.7],[1.5,.5,.55],[2.5,.5,.6],[3,.5,.75],[3.5,.5,.55]].flatMap(([t,d,a],j)=>v.map((p,i)=>({t:t+.02*(j%2?v.length-1-i:i),d,p,v:a})))})},
 {n:'Arpegio de guitarra',i:'aguitar',b:16,f:s=>perBar(s,c=>{const v=voicing(c,'aguitar').filter(x=>x),k=v.length;return[0,k-3,k-2,k-1,k-2,k-3,k-2,k-1].map((q,i)=>({t:i/2,d:1.5,p:v[q],v:i?.6:.8}))})},
 {n:'Funk limpio',i:'cguitar',b:16,f:s=>perBar(s,c=>{const v=voicing(c,'cguitar').filter(x=>x).slice(-4);return[[0,.4,.8],[.75,.15,.5],[1.5,.2,.7],[2.25,.15,.5],[2.5,.4,.8],[3.5,.2,.6]].flatMap(([t,d,a])=>v.map((p,i)=>({t:t+.01*i,d,p,v:a})))})},
 {n:'Quintas eléctricas',i:'eguitar',b:16,f:s=>perBar(s,c=>{const r=40+((c.root-40)%12+12)%12;return[[0,1.4],[1.5,.4],[2,1.4],[3.5,.4]].flatMap(([t,d])=>[r,r+7,r+12].map(p=>({t,d,p,v:.8})))})},
 {n:'Acordes de piano',i:'piano',b:16,f:s=>perBar(s,c=>{const v=voicing(c,'piano');return[{t:0,d:3.8,p:v[0],v:.7},...[0,1,2,3].flatMap(t=>v.slice(1,4).map(p=>({t,d:.9,p,v:t?.5:.62})))]})},
 {n:'Melodía eléctrica',i:'epiano',b:16,f:s=>perBar(s,(c,b)=>{const v=voicing(c,'epiano');return(b%2?[[0,4,1],[1,3,.5],[1.5,4,1.5],[3,5,1]]:[[0,5,1.5],[1.5,4,.5],[2,3,2]]).map(([t,k,d])=>({t,d,p:v[k]+12,v:.7}))})},
 {n:'Bajo de jazz',i:'cbass',b:16,f:s=>perBar(s,(c,b)=>{const r=voicing(c,'bass')[0],[,a,q]=c.iv;return[r,r+a,r+q,r+(b%2?q-1:q+2)].map((p,t)=>({t,d:.9,p,v:t?.7:.85}))})},
 {n:'Marimba en semicorcheas',i:'marimba',b:16,f:s=>perBar(s,c=>{const v=voicing(c,'marimba');return[...'2434253424342534'].map((k,i)=>({t:i/4,d:.24,p:v[k]+12,v:i%4?.55:.8}))})},
 {n:'Arpa ascendente',i:'harp',b:16,f:s=>perBar(s,c=>{const v=voicing(c,'harp');return[...v,v[2]+12,v[3]+12].map((p,i)=>({t:i/2,d:2,p,v:.7-.03*i}))})},
 {n:'Vientos a golpes',i:'trombone',b:16,f:s=>perBar(s,c=>voicing(c,'trombone').slice(1,4).flatMap(p=>[[0,.4,.9],[1.5,.4,.8],[3,.8,.85]].map(([t,d,v])=>({t,d,p,v}))))},
 {n:'Pizzicato',i:'pizz',b:16,f:s=>perBar(s,c=>{const v=voicing(c,'pizz');return[1,3,2,4,3,4,2,3].map((k,i)=>({t:i/2,d:.3,p:v[k]+12,v:i%2?.55:.75}))})},
 {n:'Cuerdas largas',i:'strings',b:16,f:s=>perBar(s,c=>voicing(c,'strings').slice(1,5).map(p=>({t:0,d:3.95,p,v:.6})))},
];
