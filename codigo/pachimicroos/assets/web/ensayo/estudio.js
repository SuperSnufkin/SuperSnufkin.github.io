'use strict';
const $=s=>document.querySelector(s),uid=()=>Math.random().toString(36).slice(2,10);
const h=(tag,a={},...k)=>{const e=document.createElement(tag);for(const[n,v]of Object.entries(a)){if(n.startsWith('on'))e.addEventListener(n.slice(2),v);else if(n==='style')e.style.cssText=v;else if(n in e&&n!=='list')e[n]=v;else e.setAttribute(n,v)}e.append(...k.filter(x=>x!=null));return e};
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v)),famC=i=>`var(--${INST[i].fam})`;
const cssC=i=>getComputedStyle(document.documentElement).getPropertyValue('--'+INST[i].fam).trim();
addEventListener('error',e=>toast('Error: '+e.message));addEventListener('unhandledrejection',e=>toast('Error: '+(e.reason&&e.reason.message||e.reason)));
const loadQ=i=>loadInst(i).catch(e=>toast('No se pudo cargar un sonido: '+e.message));
let toastT;function toast(m){const t=$('#toast');t.textContent=m;t.hidden=false;clearTimeout(toastT);toastT=setTimeout(()=>t.hidden=true,3200)}

/* ---------- guardado: cada canción es un archivo de tu carpeta de datos ---------- */
const CLAVE=location.hash.slice(1),api=async(m,p,b,x={})=>{const r=await fetch('/_/banda/'+p,{method:m,headers:{'X-Pachi':CLAVE},body:b,...x});if(!r.ok)throw Error(await r.text());return r};
const di=(q,d)=>api('POST','di/'+q,JSON.stringify(d??null)).catch(()=>0);
const canciones=async()=>(await(await api('GET','cancion')).json()),leeCancion=id=>api('GET','cancion/'+id).then(r=>r.json()).catch(()=>null);
const guardaAudio=(id,d,sr)=>api('PUT','audio/'+id,wavMono(d,sr)),leeAudio=id=>api('GET','audio/'+id).then(r=>r.arrayBuffer()).then(deWav).catch(()=>null);
function wavMono(d,sr){const v=new DataView(new ArrayBuffer(44+d.length*2)),S=(o,s)=>[...s].forEach((c,i)=>v.setUint8(o+i,c.charCodeAt(0))),n=d.length*2;
  S(0,'RIFF');v.setUint32(4,36+n,true);S(8,'WAVEfmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,sr,true);v.setUint32(28,sr*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);S(36,'data');v.setUint32(40,n,true);new Int16Array(v.buffer,44).set(d);return v.buffer}
function deWav(b){const v=new DataView(b);let o=12,sr=44100;while(o+8<=b.byteLength){const t=v.getUint32(o),n=v.getUint32(o+4,true);if(t===0x666d7420)sr=v.getUint32(o+12,true);if(t===0x64617461)return{d:new Int16Array(b.slice(o+8,o+8+(Math.min(n,b.byteLength-o-8)&~1))),sr};o+=8+n+(n&1)}return null}
let saveT,sucia=false;const save=()=>{sucia=true;clearTimeout(saveT);saveT=setTimeout(saveNow,500)};
async function saveNow(){clearTimeout(saveT);if(!S||!sucia)return;sucia=false;S.mod=Date.now();
  try{await api('PUT','cancion/'+S.id,JSON.stringify(S));estado()}catch(e){sucia=true;toast('No se pudo guardar la canción: '+e.message)}}
const estado=()=>di('estado',`«${S.name}» guardada · ${S.tracks.length} ${S.tracks.length===1?'pista':'pistas'}`);

/* ---------- estado ---------- */
let S=null,sel=null,reg=null,view='tracks',undo=[],redo=[],arm=null;const audio=new Map();
const prefs={lat:0,countin:true,teclado:true,fuerza:96,caps:true};let prefT;
const savePrefs=()=>{clearTimeout(prefT);prefT=setTimeout(()=>api('PUT','gustos',JSON.stringify(prefs)).catch(()=>0),250)};
const track=()=>S.tracks.find(t=>t.id===sel)||S.tracks[0];
const findReg=id=>{for(const t of S.tracks){const r=t.regions.find(r=>r.id===id);if(r)return[t,r]}return[null,null]};
const newTrack=i=>{const n=S.tracks.filter(t=>t.inst===i).length;return{id:uid(),name:INST[i].n+(n?' '+(n+1):''),inst:i,vol:.75,pan:0,rev:INST[i].drum?.08:INST[i].fam==='bass'?0:.2,mute:false,solo:false,fx:'limpio',regions:[]}};
const blank=()=>({id:uid(),name:'Canción nueva',bpm:110,key:0,minor:false,quant:0,vol:.75,tracks:[],mod:0});
function snap(){undo.push(JSON.stringify(S));redo=[];if(undo.length>80)undo.shift()}
function mut(f){snap();const r=f();changed();return r}
function changed(){save();syncGraphs();render()}
function doUndo(otra){if(rec)return;const[a,b]=otra?[redo,undo]:[undo,redo],u=a.pop();if(!u)return toast(otra?'Nada que rehacer':'Nada que deshacer');b.push(JSON.stringify(S));S=JSON.parse(u);if(!S.tracks.some(t=>t.id===sel))sel=S.tracks[0]&&S.tracks[0].id;if(!findReg(reg)[1])reg=null;reschedule();changed()}
function demo(){
  S=blank();S.name='Demostración';S.bpm=104;
  const put=(n,at,bars,vol,pan=0)=>{const L=LOOPS.find(l=>l.n===n);let t=S.tracks.find(t=>t.inst===L.i);if(!t){t=newTrack(L.i);t.vol=vol;t.pan=pan;S.tracks.push(t)}t.regions.push({id:uid(),name:n,start:at*4,len:bars*4,clen:L.b,notes:L.f(S)})};
  put('Rock directo',4,12,.75);put('Bajo a corcheas',4,12,.75);put('Arpegio de guitarra',0,8,.75,-.3);put('Rasgueo acústico',8,8,.6,-.3);
  put('Acordes de piano',8,8,.62,.25);put('Melodía eléctrica',4,8,.6,.15);put('Cuerdas largas',8,8,.5,0);
  sel=S.tracks[0].id;
}
async function load(id){
  stop();await saveNow();reg=null;arm=null;undo=[];redo=[];S=id&&await leeCancion(id);if(!S){S=blank()}
  sel=S.tracks[0]&&S.tracks[0].id;audio.clear();
  for(const r of S.tracks.flatMap(t=>t.regions))if(r.audio){const a=await leeAudio(r.audio);if(a)audio.set(r.audio,toBuf(a.d,a.sr))}
  prefs.ultima=S.id;savePrefs();S.tracks.forEach(t=>loadQ(t.inst));setPos(0);syncGraphs();render();estado();if(S.mod)di('cancion',{n:S.name,id:S.id});$('#tl').scrollTo(0,0);
}
function toBuf(i16,sr){const b=new AudioBuffer({length:Math.max(1,i16.length),sampleRate:sr,numberOfChannels:1}),f=new Float32Array(i16.length);for(let i=0;i<f.length;i++)f[i]=i16[i]/32768;b.copyToChannel(f,0);b.i16=i16;return b}

/* ---------- audio en vivo ---------- */
let ctx=null,M=null;const graphs=new Map();
function wake(){
  if(!ctx){ctx=new AudioContext({latencyHint:'interactive'});M=makeMaster(ctx);syncGraphs()}
  if(ctx.state!=='running')ctx.resume();return ctx;
}
function syncGraphs(){
  if(!ctx||!S)return;const ids=new Set();M.sum.gain.setTargetAtTime(volM(S),ctx.currentTime,.015);
  for(const t of S.tracks){ids.add(t.id);let G=graphs.get(t.id);
    if(G&&G.inst===t.inst&&G.amp)G.amp.set(ampOf(t));
    if(!G||G.k!==forma(t)){if(G)G.pan.disconnect();G=makeTrack(M,t);;graphs.set(t.id,G);loadQ(t.inst)}
    setTrack(G,t,S)}
  for(const[id,G]of graphs)if(!ids.has(id)){G.pan.disconnect();graphs.delete(id)}
  updateMon();
}
/* escucharse en directo a través de los efectos de la pista */
let monG=null;
function updateMon(){
  const t=mic&&pistaMic(),G=t&&t.mon?graphs.get(t.id):null;if(G===monG&&(!G||monG.src===mic.src))return;
  if(monG){try{monG.src.disconnect(monG.inp)}catch(e){}monG=null}if(G){mic.src.connect(G.inp);G.src=mic.src;monG=G}
}
const outLat=()=>(ctx.outputLatency||0)+(ctx.baseLatency||0);

/* ---------- transporte ---------- */
let playing=false,rec=null,pos=0,tr=null,timer=null,live=[],cyc=false,met=false,clicks=[];
const spb=()=>60/S.bpm,timeOf=b=>tr.t0+(b-tr.p0)*spb(),beatAt=t=>tr.p0+(t-tr.t0)/spb();
function nowBeat(){if(!playing)return pos;const t=ctx.currentTime-outLat();if(tr.old&&t<tr.t0)return tr.old.p0+(t-tr.old.t0)/spb();return beatAt(t)}
function cycRange(){const[,r]=findReg(reg);return r?[r.start,r.start+r.len]:[0,Math.max(4,Math.ceil(songEnd(S)/4)*4)]}
function click(t,hi){const o=ctx.createOscillator(),g=ctx.createGain();o.frequency.value=hi?1600:1050;g.gain.setValueAtTime(.35,t);g.gain.exponentialRampToValueAtTime(.001,t+.05);o.connect(g);g.connect(ctx.destination);o.start(t);o.stop(t+.06);clicks.push(o)}
function start(delay=.06){
  wake();const end=songEnd(S);if(!rec&&cyc){const[a,b]=cycRange();if(pos<a||pos>=b-.01)pos=a}else if(!rec&&end&&pos>=end-.01)pos=0;
  playing=true;suenaYa();tr={p0:pos,t0:ctx.currentTime+delay,next:pos,first:true};tick();timer=setInterval(tick,30);transUI();
}
function tick(){
  if(!playing)return;const hor=ctx.currentTime+(document.hidden?2.6:.22),end=songEnd(S);
  let guard=0;while(timeOf(tr.next)<hor&&guard++<20){
    const c=cyc&&!rec?cycRange():null,lim=c?c[1]:Infinity,b1=Math.min(beatAt(hor),lim);
    if(b1>tr.next){
      live.push(...schedule(graphs,S,audio,tr.next,b1,timeOf,lim,tr.first));tr.first=false;
      if(met||rec&&prefs.clickRec!==false)for(let b=Math.ceil(tr.next-1e-6);b<b1;b++)click(Math.max(timeOf(b),ctx.currentTime),b%4===0);
      tr.next=b1}
    if(b1>=lim-1e-9){tr={p0:c[0],t0:timeOf(lim),next:c[0],first:true,old:{p0:tr.p0,t0:tr.t0}}}
  }
  if(live.length>300)live=live.filter(x=>!x.done);
  if(!rec&&!cyc&&end&&nowBeat()>=end+.05){stop();setPos(0)}
}
function silence(){if(ctx){for(const x of live)x.stop(ctx.currentTime);for(const c of clicks)try{c.stop()}catch(e){}}live=[];clicks=[]}
function stop(){
  if(!playing)return;const p=Math.max(0,nowBeat());if(rec)endRec();clearInterval(timer);playing=false;silence();pos=p;suenaYa();transUI();drawPos();
}
function reschedule(){if(!playing||rec)return;const p=Math.max(0,nowBeat());clearInterval(timer);silence();playing=false;pos=p;start(.03)}
function setPos(b){if(rec)return;const was=playing;if(was){clearInterval(timer);silence();playing=false}pos=Math.max(0,b);if(was)start();drawPos();dirty=true}
function transUI(){
  $('#bPlay').classList.toggle('on',playing);$('#bRec').classList.toggle('on',!!rec);
  $('#icPlay').setAttribute('d',playing?'M6 6h12v12H6z':'M7 4.5v15l12.5-7.5z');$('#bPlay').setAttribute('aria-label',playing?'Detener':'Reproducir');
  $('#bCyc').classList.toggle('on',cyc);$('#bMet').classList.toggle('on',met);
}

/* ---------- grabación ---------- */
const REC=`class Rec extends AudioWorkletProcessor{
  constructor(){super();this.b=new Float32Array(2048);this.n=0;this.f=0}
  process(inp){const c=inp[0][0];if(!c)return true;
    if(this.n===0)this.f=currentFrame;
    this.b.set(c,this.n);this.n+=c.length;
    if(this.n>=2048){this.port.postMessage({f:this.f,d:this.b});this.b=new Float32Array(2048);this.n=0}
    return true}
}
registerProcessor('rec',Rec);
`;
let mic=null;
async function openMic(){
  if(mic)return mic;wake();
  if(!navigator.mediaDevices||!ctx.audioWorklet)throw Error('sin micrófono');
  const st=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false,...(prefs.dev?{deviceId:{ideal:prefs.dev}}:{})}});
  if(!openMic.mod){await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([REC],{type:'text/javascript'})));openMic.mod=true}
  const src=ctx.createMediaStreamSource(st),n=new AudioWorkletNode(ctx,'rec',{numberOfOutputs:1}),z=ctx.createGain();z.gain.value=0;
  src.connect(n);n.connect(z);z.connect(ctx.destination);
  mic={st,src,n,z,lv:0,lat:(st.getAudioTracks()[0].getSettings().latency)||0};
  n.port.onmessage=e=>{let m=0;for(const x of e.data.d)m=Math.max(m,Math.abs(x));mic&&(mic.lv=Math.max(m,mic.lv*.8));if(rec&&rec.chunks){rec.chunks.push(e.data);rec.pk.push(m)}tunerFeed(e.data.d)};
  updateMon();
  return mic;
}
function closeMic(){if(!mic)return;if(monG){try{monG.src.disconnect(monG.inp)}catch(e){}monG=null}mic.st.getTracks().forEach(t=>t.stop());mic.src.disconnect();mic.n.disconnect();mic.z.disconnect();mic=null}
let starting=false;
async function record(){
  if(rec)return stop();if(starting)return;const t=pistaRec();if(!t)return addSheet();
  starting=true;stop();wake();
  try{if(isAudio(t))await openMic();else await loadInst(t.inst)}catch(e){starting=false;return toast(isAudio(t)?NOMIC:'No se pudieron cargar los sonidos')}
  starting=false;pos=Math.floor(pos/4+1e-6)*4;
  rec={t:t.id,start:pos,notes:[],open:new Map(),chunks:isAudio(t)?[]:null,pk:[]};
  const lead=prefs.countin?4*spb():0;
  start(.08+lead);render();
  if(prefs.countin)for(let i=0;i<4;i++)click(tr.t0-(4-i)*spb(),i===0);
}
function endRec(){
  const R=rec,t=S.tracks.find(x=>x.id===R.t),endB=nowBeat();rec=null;if(!t)return;
  if(R.chunks)return endAudio(R,t,endB);
  for(const n of R.notes)if(n.d==null)n.d=Math.max(.1,endB-n.t);
  const q=S.quant,ns=R.notes.filter(n=>n.t>R.start-.3).map(n=>({...n,t:Math.max(R.start,q?Math.round(n.t/q)*q:n.t),d:Math.max(.05,n.d)}));
  if(!ns.length)return;
  mut(()=>{
    let a=R.start,b=Math.max(a+4,Math.ceil((Math.max(...ns.map(n=>n.t))+.01)/4)*4);
    // lo que ya había debajo se une a la toma nueva
    const hit=t.regions.filter(r=>r.start<b&&r.start+r.len>a);
    for(const r of hit){a=Math.min(a,r.start);b=Math.max(b,r.start+r.len);
      for(let k=0;k*r.clen<r.len;k++)for(const n of r.notes){const x=k*r.clen+n.t;if(n.t<r.clen&&x<r.len)ns.push({...n,t:r.start+x,d:Math.min(n.d,r.len-x)})}}
    t.regions=t.regions.filter(r=>!hit.includes(r));
    const r={id:uid(),name:t.name,start:a,len:b-a,clen:b-a,notes:ns.map(n=>({...n,t:n.t-a}))};t.regions.push(r);reg=toma=r.id;
  });
}
const tomas=new Set(); // tomas que aún se están guardando
function endAudio(...a){const p=guardaToma(...a).finally(()=>tomas.delete(p));tomas.add(p);return p}
async function guardaToma(R,t,endB){
  const sr=ctx.sampleRate,lat=outLat()+(mic?mic.lat:0)+prefs.lat/1000;
  const f0=Math.round((timeOf(R.start)+lat)*sr),n=Math.floor((endB-R.start)*spb()*sr);
  if(n<sr*.2||!R.chunks.length)return;
  const d=new Int16Array(n);
  for(const c of R.chunks)for(let i=0;i<c.d.length;i++){const j=c.f+i-f0;if(j>=0&&j<n)d[j]=clamp(c.d[i],-1,1)*32767}
  return addTake(R,t,d,sr,toBuf(d,sr));
}
async function addTake(R,t,d,sr,buf){
  const id=uid(),len=d.length/sr/spb();audio.set(id,buf);
  mut(()=>{
    // si la pista ya tiene audio ahí, la toma va a una pista nueva: no se pierde nada
    if(t.regions.some(r=>r.start<R.start+len&&r.start+r.len>R.start)){const nt=newTrack(t.inst);nt.fx=t.fx;nt.rev=t.rev;if(t.amp)nt.amp={...t.amp};if(t.can)nt.can={...t.can};nt.mon=t.mon;t.mon=false;if(arm===t.id)arm=nt.id;S.tracks.splice(S.tracks.indexOf(t)+1,0,nt);t=nt;sel=nt.id;toast('Toma guardada en una pista nueva')}
    const r={id:uid(),name:'Toma',start:R.start,len,clen:len,audio:id};t.regions.push(r);reg=r.id;
  });
  try{await guardaAudio(id,d,sr)}catch(e){toast('La toma no se pudo guardar: '+e.message)}
}
const held=new Map();
function noteOn(p,v=.8,id='k'+p){
  wake();const t=track();if(!t||isAudio(t))return;if(held.has(id))noteOff(id);
  const x=playNote(graphs.get(t.id),p,v,ctx.currentTime,null),e={x,p,n:null,drum:INST[t.inst].drum};held.set(id,e);if(!e.drum)vibra(e);luz(p,1);
  if(rec&&rec.t===t.id){e.n={t:beatAt(ctx.currentTime-outLat()),d:e.drum?.25:null,p,v};rec.notes.push(e.n)}
}
function noteOff(id,tail=0){
  const e=held.get(id);if(!e)return;held.delete(id);pend.delete(id);luz(e.p,0);const t=ctx.currentTime+tail;if(!e.drum)e.x.stop(t);
  if(e.n&&e.n.d==null&&tr)e.n.d=Math.max(.05,beatAt(t-outLat())-e.n.t);
}
function bendNote(id,semi){
  const e=held.get(id);if(!e||!e.x.bend||Math.abs((e.b||0)-semi)<.04)return;e.b=semi;e.x.bend(semi);
  if(e.n&&tr)(e.n.b=e.n.b||[]).push([Math.max(0,beatAt(ctx.currentTime-outLat())-e.n.t),+semi.toFixed(2)]);
}
/* nota con hora exacta (acompañamiento automático) */
function noteAt(p,v,at,d){const t=track(),h=playNote(graphs.get(t.id),p,v,at,d);if(rec&&rec.t===t.id)rec.notes.push({t:beatAt(at),d:d/spb(),p,v});return h}

/* ---------- tocar: ratón, teclado de la computadora y MIDI pasan por aquí ---------- */
const pistaRec=()=>S.tracks.find(t=>t.id===arm)||track(),pistaMic=()=>{const t=pistaRec();if(t&&isAudio(t))return t;const u=track();return u&&isAudio(u)?u:null};
const pend=new Set();let sus=false,bend=0,mod=0,lfo=null;
/* vibrato: una sola onda lenta que mueve las notas que tienes pulsadas */
function vibra(e){
  if(!lfo||lfo.ctx!==ctx){const o=ctx.createOscillator(),g=ctx.createGain();o.frequency.value=5.5;g.gain.value=mod*45;o.connect(g);o.start();lfo={ctx,g}}
  for(const s of e.x.src||[])lfo.g.connect(s.detune);if(bend)e.x.bend&&e.x.bend(bend);
}
function setMod(v){mod=v;if(lfo)lfo.g.gain.setTargetAtTime(v*45,ctx.currentTime,.04)}
function setBend(v){bend=v;for(const[id,e]of held)if(!e.drum)bendNote(id,v)}
function setSus(v){if(sus===v)return;sus=v;if(!v){for(const id of[...pend])suelta(id,true);pend.clear()}const b=document.querySelector('#bSus');if(b)b.classList.toggle('on',v)}
function toca(p,v,id){pend.delete(id);if(modo()==='arpegio'&&!INST[track().inst].drum){arp.n.set(id,{p,v});luz(p,1);arpVa();return}noteOn(p,v,id)}
function suelta(id,ya){if(sus&&!ya){pend.add(id);return}const a=arp.n.get(id);if(a){arp.n.delete(id);luz(a.p,0);if(!arp.n.size)arpPara();return}noteOff(id)}
/* arpegiador: reparte las notas pulsadas al tempo de la canción */
const arp={n:new Map(),tm:null,i:0,at:null,b:0};
function arpVa(){if(arp.tm)return;wake();arp.i=0;arp.at=playing?null:ctx.currentTime+.01;arp.b=playing?Math.ceil(nowBeat()/paso()-.2)*paso():0;arp.tm=setInterval(arpPaso,18);arpPaso()}
function arpPara(){clearInterval(arp.tm);arp.tm=null}
const paso=()=>prefs.arpP||.25;
function arpPaso(){
  const L=[...new Map([...arp.n.values()].map(x=>[x.p,x])).values()].sort((a,b)=>a.p-b.p);if(!L.length)return arpPara();
  if(playing&&arp.at!=null){arp.at=null;arp.b=Math.ceil(nowBeat()/paso()+.2)*paso()}else if(!playing&&arp.at==null)arp.at=ctx.currentTime+.03;
  for(let g=0;g<8;g++){const at=playing?timeOf(arp.b):arp.at;if(at>ctx.currentTime+.05)break;
    const k=prefs.arpO||2,all=[];for(let o=0;o<k;o++)for(const x of L)if(x.p+12*o<=108)all.push({p:x.p+12*o,v:x.v});
    const m=all.length,d=prefs.arpD||'sube',q=d==='sube'?arp.i%m:d==='baja'?m-1-arp.i%m:d==='azar'?Math.random()*m|0:(x=>x<m?x:2*m-2-x)(arp.i%Math.max(1,2*m-2)),n=all[q];
    if(at>ctx.currentTime-.1)noteAt(n.p,n.v*(arp.i%4?.85:1),at,paso()*spb()*.92);arp.i++;if(playing)arp.b+=paso();else arp.at+=paso()*spb()}
}
/* enciende la tecla, el tambor o la cuerda que suena */
function luz(p,on){const e=document.querySelector(`#surface [data-p="${p}"]`);if(!e)return;if(e.closest('.hit')){if(on)shake(e)}else if(!e.closest('.ch'))e.classList.toggle('on',!!on)}
function suenaYa(){if(!S)return;di('suena',playing&&!rec?{n:S.name,p:Math.round(pos*spb()*1000),t:Math.round(songEnd(S)*spb()*1000)}:null)}
window.pausa=si=>{if(si===false?playing:true)playing?stop():start()};
