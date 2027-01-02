'use strict';
/* El teclado de la computadora como instrumento (al estilo «Musical Typing»), el MIDI y el arranque. */
const FILA=['KeyA','KeyS','KeyD','KeyF','KeyG','KeyH','KeyJ','KeyK','KeyL','Semicolon','Quote','Backslash'];
const MAPA0={n:['KeyA','KeyW','KeyS','KeyE','KeyD','KeyF','KeyT','KeyG','KeyY','KeyH','KeyU','KeyJ','KeyK','KeyO','KeyL','KeyP','Semicolon','Quote'],
  k:{KeyA:44,KeyS:42,KeyD:46,KeyF:36,KeyG:38,KeyH:37,KeyJ:48,KeyK:45,KeyL:41,KeyE:49,KeyU:57,KeyI:51,KeyO:53,KeyN:39,KeyM:70},
  l:{KeyS:60,KeyD:61,KeyF:63,KeyG:62,KeyH:64,KeyJ:65,KeyK:66,KeyL:67,Semicolon:68,KeyW:56,KeyE:75,KeyT:73,KeyY:70,KeyU:54},
  c:{baja:'KeyZ',sube:'KeyX',suave:'KeyC',fuerte:'KeyV',sostiene:'Tab','tono-':'Digit1','tono+':'Digit2',graba:'KeyR',toca:'Space'}};
const MAPA=()=>prefs.map||MAPA0,C_=k=>MAPA().c[k],tamb=t=>t.inst==='latin'?MAPA().l:MAPA().k;
const ES={Semicolon:'Ñ',Quote:'´',Backslash:'Ç',Space:'Espacio',Tab:'Tab',BracketLeft:'`',BracketRight:'+',Comma:',',Period:'.',Slash:'-',Minus:"'",Equal:'¡',Backquote:'º',IntlBackslash:'<',Enter:'Intro'};let dist=null;
/* lo que dice la tecla de verdad, según la distribución de quien toca */
function tecla(c){if(!c)return'—';if(c==='Space'||c==='Tab'||c==='Enter')return ES[c];const x=dist&&dist.get(c);if(x&&x.trim())return x.toUpperCase();return ES[c]||c.replace(/^Key|^Digit/,'').replace(/^Numpad/,'Num ')}
if(navigator.keyboard&&navigator.keyboard.getLayoutMap)navigator.keyboard.getLayoutMap().then(m=>{dist=m;surfK='';if(S)render()},()=>0);

const tecl=new Map(); // teclas pulsadas → lo que hay que soltar
const escribe=e=>e&&(e.tagName==='TEXTAREA'||e.tagName==='SELECT'||e.tagName==='INPUT'&&!['range','checkbox'].includes(e.type));
function acorde(i,v){
  if(auto){toggleAuto(i);return null}if(neck){neck.lit=i;neck.uc=i;neck.strum(i,0,neck.n-1,v,12);return()=>{neck&&(neck.lit=null);for(let s=0;s<6;s++)noteOff('s'+s,sus?3:INST[track().inst].fam==='bass'?.15:.9);neck&&neck.draw()}}
  const el=$(`#surface .top[data-c="${i}"]`);if(!el)return null;acorde.u=i;const T={};press(T,el,{v});return()=>release(T);
}
function cuerda(i,v){
  if(neck){const p=neck.vo[neck.uc||0][i];if(p==null)return null;neck.pluck(i,p,v);return()=>noteOff('s'+i,sus?3:.6)}
  const w=voicing(chordsOf(S)[acorde.u||0],track().inst)[i];if(w==null)return null;const id='q'+ ++nT;noteOn(w,v,id);return()=>suelta(id);
}
/* devuelve la función que suelta la nota, o undefined si la tecla no toca nada */
function baja(c,e){
  const t=track(),m=MAPA(),v=prefs.fuerza/127;if(!t||isAudio(t)||!['tracks','play','edit','mix'].includes(view))return;const dr=INST[t.inst].drum,md=view==='edit'||view==='mix'?'teclado':modo();
  if(dr){const p=tamb(t)[c];if(p==null||!drumList(t.inst).some(x=>x[0]===p))return;const da=f=>{noteOn(p,clamp(f*(.94+Math.random()*.08),.08,1),'t'+ ++nT);const el=$(`#surface .pad[data-p="${p}"]`);if(el){el.classList.add('on');setTimeout(()=>el.classList.remove('on'),100)}};da(v);
    if(!e.shiftKey)return()=>0;const k=setInterval(()=>da(v*.8),spb()/8*1000);return()=>clearInterval(k)}
  const i=m.n.indexOf(c);if(i<0)return;const id='k'+c;
  if(md==='acordes'){const F=m.n.filter(c=>FILA.includes(c)),N=m.n.filter(c=>!FILA.includes(c)),a=F.indexOf(c);return(a>=0?a<8?acorde(a,v):null:cuerda(N.indexOf(c),v))||(()=>0)}
  if(md==='escala'){const a=m.n.filter(c=>FILA.includes(c)).indexOf(c);if(a<0)return()=>0;toca(gradoP(t,a),v,id);return()=>suelta(id)}
  const p=base(t)+i;if(md==='mastil'&&neck){neck.toca(p,v,id);return()=>{neck&&neck.suelta(id);suelta(id)}}
  toca(p,v,id);return()=>suelta(id);
}
addEventListener('keydown',e=>{
  if(!S||oyeTecla)return;if(escribe(e.target)||dlg.open)return;const c=e.code,K=MAPA().c,ctl=e.ctrlKey||e.metaKey;let ok=true;
  if(e.key==='Escape'&&$('#menu'))return cierraMenu();
  if(ctl){if(c==='KeyZ')doUndo(e.shiftKey);else if(c==='KeyY')doUndo(true);else if(c==='KeyS')saveNow().then(()=>toast('Canción guardada'));else if(c==='KeyD')duplica();else if(c==='KeyE')divide();else if(c==='KeyO')songsSheet();else ok=false;if(ok)e.preventDefault();return}
  if(e.altKey)return;
  if(c===K.toca){e.preventDefault();if(!e.repeat)$('#bPlay').click();return}
  if(c===K.graba){e.preventDefault();if(!e.repeat)record();return}
  if(c==='Delete'||c==='Backspace'){e.preventDefault();view==='edit'?borraNota():quitaReg();return}
  if(c==='Home')return setPos(0);if(c==='End')return setPos(songEnd(S));
  if(e.target.closest&&e.target.closest('input'))return;
  if(c.startsWith('Arrow')&&!e.target.closest('.seg')){e.preventDefault();const L=S.tracks,i=L.indexOf(track());
    if(view==='edit'&&roll.sel!=null){const[,r]=findReg(reg),n=r&&r.notes&&r.notes[roll.sel];if(n){mut(()=>{if(c==='ArrowUp')n.p=Math.min(108,n.p+(e.shiftKey?12:1));if(c==='ArrowDown')n.p=Math.max(21,n.p-(e.shiftKey?12:1));if(c==='ArrowLeft')n.t=Math.max(0,n.t-roll.g);if(c==='ArrowRight')n.t=Math.min(r.clen-.05,n.t+roll.g)});blip(n.p)}return}
    if(c==='ArrowLeft')setPos(Math.max(0,Math.ceil(nowBeat()-1.001)));else if(c==='ArrowRight')setPos(Math.floor(nowBeat()+1.001));else if(!rec){const t=L[i+(c==='ArrowUp'?-1:1)];if(t){allOff();sel=t.id;reg=null;render()}}return}
  if(!prefs.teclado)return;
  if(c===K.sostiene){e.preventDefault();if(!e.repeat)setSus(true);return}
  if(c===K['tono-']||c===K['tono+']){e.preventDefault();if(!e.repeat)setBend(c===K['tono-']?-2:2);return}
  const d=/^Digit([3-8])$/.exec(c);if(d){if(!e.repeat&&ctx)setMod((d[1]-3)/5);return}
  if(c===K.baja)return octava(-1);if(c===K.sube)return octava(1);if(c===K.suave)return fuerza(-1);if(c===K.fuerte)return fuerza(1);
  if(e.repeat){if(tecl.has(c))e.preventDefault();return}
  const f=baja(c,e);if(f){e.preventDefault();if(document.activeElement&&document.activeElement!==document.body)document.activeElement.blur();const a=tecl.get(c);if(a)a();tecl.set(c,f)}
});
addEventListener('keyup',e=>{const c=e.code,K=MAPA().c,f=tecl.get(c);if(f){tecl.delete(c);f()}if(c===K.sostiene)setSus(false);if(c===K['tono-']||c===K['tono+'])setBend(0)});
addEventListener('blur',()=>{for(const f of tecl.values())f();tecl.clear();if(held.size)allOff();setBend(0);setSus(false)});

/* ---------- cambiar teclas ---------- */
let oyeTecla=null;
function teclasSheet(){
  const m=JSON.parse(JSON.stringify(MAPA())),t=track(),dr=t&&INST[t.inst].drum,g=dr?t.inst==='latin'?'l':'k':'n',L=dr?drumList(t.inst):null;
  const CN={baja:'Octava abajo',sube:'Octava arriba',suave:'Menos fuerza',fuerte:'Más fuerza',sostiene:'Sostener','tono-':'Bajar tono','tono+':'Subir tono',graba:'Grabar',toca:'Reproducir'};
  const fin=()=>{prefs.map=m;savePrefs();render();teclasSheet()},bot=(c,pon)=>{const b=h('button',{className:'kc gr',onclick:()=>{if(oyeTecla)oyeTecla.b.classList.remove('oye');b.textContent='…';b.classList.add('oye');oyeTecla={b,f:pon}}},tecla(c));return b};
  /* si la tecla ya se usaba, las dos se intercambian */
  const libre=(c,v)=>{const i=m.n.indexOf(c);for(const k in m.c)if(m.c[k]===c)m.c[k]=v;if(g==='n'){if(i>=0)m.n[i]=v}else if(m[g][c]!=null){const p=m[g][c];delete m[g][c];if(v)m[g][v]=p}};
  const filas=dr?L.map(([p,n])=>{const c=Object.keys(m[g]).find(k=>m[g][k]===p);return[n,bot(c,x=>{if(x===c)return fin();libre(x,c);if(c&&m[g][c]===p)delete m[g][c];m[g][x]=p;fin()})]}):m.n.map((c,i)=>[NOTE[i%12]+(i>11?' alto':''),bot(c,x=>{if(x===c)return fin();libre(x,c);m.n[i]=x;fin()})]);
  const co=Object.entries(CN).map(([k,n])=>[n,bot(m.c[k],x=>{const c=m.c[k];if(x===c)return fin();libre(x,c);m.c[k]=x;fin()})]),G=F=>h('div',{className:'teclas'},...F.map(([n,b])=>h('label',{},h('span',{},n),b)));
  sheet('Cambiar teclas',h('div',{className:'hint'},'Haz clic en una tecla y pulsa la nueva. Si ya se usaba, se intercambian.'),h('h3',{},dr?INST[t.inst].n:'Notas'),G(filas),h('h3',{},'Mandos'),G(co),
    h('div',{className:'f'},h('span',{},'Letras a la vista'),h('div',{},h('input',{type:'checkbox',checked:prefs.caps!==false,'aria-label':'Letras a la vista',onchange:e=>{prefs.caps=e.target.checked;savePrefs();render()}}))),
    h('div',{className:'btns fin'},B('Como venían',()=>{delete prefs.map;savePrefs();render();teclasSheet()})));
  dlg.addEventListener('close',()=>oyeTecla=null,{once:true});
}
addEventListener('keydown',e=>{if(!oyeTecla)return;e.preventDefault();e.stopImmediatePropagation();const o=oyeTecla;if(['ShiftLeft','ShiftRight','ControlLeft','ControlRight','AltLeft','AltRight','MetaLeft'].includes(e.code))return;oyeTecla=null;if(e.code==='Escape')return teclasSheet();o.f(e.code)},true);

/* ---------- MIDI ---------- */
let midis=[];const ALT={35:36,40:38,43:41,47:45,50:48,52:49,55:57,59:51,22:42,26:46,69:70,82:70,76:75,77:75,74:73};
window.midiHay=L=>{const n=L.filter(x=>!midis.includes(x));midis=L;if(n.length&&S)toast('Teclado conectado: '+n.join(', '));if(S)render()};
window.midiLlega=(q,a,b)=>{
  const t=S&&track();if(!t||isAudio(t))return;
  if(q==='nota'){let p=a;const dr=INST[t.inst].drum;if(dr){if(!drumList(t.inst).some(x=>x[0]===p))p=ALT[p]}else p=clamp(p+12*(prefs.mOct||0),12,120);if(p==null)return;
    if(!b){if(neck&&neck.kind==='fret'&&!dr)neck.suelta('m'+a);return suelta('m'+a)}const v=clamp(Math.pow(b/127,{suave:.6,fuerte:1.6}[prefs.mSen]||1),.05,1);
    if(neck&&neck.kind==='fret'&&!dr)neck.toca(p,v,'m'+a);else toca(p,v,'m'+a)}
  else if(q==='mando'){if(a===64)setSus(b>63);else if(a===1){wake();setMod(b/127)}else if(a===7){t.vol=b/127;save();syncGraphs();const e=$('.hd.sel input');if(e){e.value=t.vol;e.style.setProperty('--v',t.vol*100+'%')}}else if((a===120||a===123))allOff()}
  else if(q==='tono')setBend(a*2);
};
function midiSheet(){sheet('Teclado MIDI',h('div',{},midis.length?'Conectado: '+midis.join(', '):'No hay ningún teclado conectado. Conéctalo por USB, o empareja el Bluetooth desde tu sistema, y aparece solo.'),
  F('Octava',h('select',{'aria-label':'Octava',onchange:e=>{prefs.mOct=+e.target.value;savePrefs()}},...[-3,-2,-1,0,1,2,3].map(v=>h('option',{value:v,selected:v===(prefs.mOct||0)},v>0?'+'+v:v||'Tal cual')))),
  F('Sensibilidad',h('select',{'aria-label':'Sensibilidad',onchange:e=>{prefs.mSen=e.target.value;savePrefs()}},...[['suave','Toco suave'],['normal','Normal'],['fuerte','Toco fuerte']].map(([v,n])=>h('option',{value:v,selected:v===(prefs.mSen||'normal')},n)))),
  h('div',{className:'hint'},'Funcionan las teclas con su fuerza, el pedal, la rueda de tono, la de modulación (vibrato) y el volumen. Las baterías electrónicas también.'))}

/* ---------- arranque ---------- */
$('#tabs').onclick=e=>{const v=e.target.dataset.v;if(v)setView(v)};
$('#bPlay').onclick=async()=>{if(playing)return stop();wake();if(!S.tracks.every(t=>isReady(t.inst))){toast('Preparando sonidos…');await Promise.all(S.tracks.map(t=>loadQ(t.inst)));if(playing)return}start()};
$('#bRec').onclick=record;$('#bRew').onclick=()=>setPos(0);$('#bUndo').onclick=()=>doUndo();$('#bRedo').onclick=()=>doUndo(true);$('#lcd').onclick=songSheet;$('#bSongs').onclick=songsSheet;$('#bExp').onclick=exporta;
$('#bCyc').onclick=()=>{cyc=!cyc;render();toast(cyc?'Repite la región elegida, o toda la canción':'Repetición apagada')};$('#bMet').onclick=()=>{met=!met;transUI()};
document.addEventListener('click',e=>{const b=e.detail&&e.target.closest&&e.target.closest('button');if(b&&!dlg.open)b.blur()}); // tras un clic, el teclado vuelve a ser instrumento
document.addEventListener('visibilitychange',()=>{if(document.hidden){allOff();if(playing)tick();saveNow()}});
addEventListener('resize',()=>{if(S)render()});addEventListener('contextmenu',e=>{if(!escribe(e.target))e.preventDefault()});
window.cierra=async()=>{try{stopAuto();stop();allOff();closeMic();await Promise.all(tomas);await saveNow();await api('PUT','gustos',JSON.stringify(prefs))}finally{di('fin')}};
window.abreCancion=async id=>{if(!S||S.id!==id)await load(id);setView('tracks')};
/* audio de fuera: una pista nueva con el archivo */
async function metaAudio(p,nombre){
  toast('Abriendo '+nombre+'…');try{const a=deWav(await(await p).arrayBuffer());if(!a||!a.d.length)throw Error('está vacío');const id=uid(),len=a.d.length/a.sr/spb();audio.set(id,toBuf(a.d,a.sr));await guardaAudio(id,a.d,a.sr);
    mut(()=>{const at=Math.floor(pos/4+1e-6)*4,t=newTrack('mic');t.name=nombre.slice(0,30);t.rev=0;t.regions.push({id:uid(),name:nombre.slice(0,40),start:at,len,clen:len,audio:id});S.tracks.push(t);sel=t.id;reg=t.regions[0].id});setView('tracks');toast(nombre+' ya es una pista')}catch(e){toast('No se pudo abrir: '+e.message)}
}
window.traeAudio=(k,n)=>metaAudio(api('GET','trae/'+k),n);
const deArchivo=async L=>{for(const f of L)await metaAudio(api('POST','importa/'+encodeURIComponent(f.name),f),f.name.replace(/\.[^.]+$/,''))};
$('#fEnt').onchange=e=>{deArchivo([...e.target.files]);e.target.value=''};
addEventListener('dragover',e=>{e.preventDefault();document.body.classList.add('cae')});addEventListener('dragleave',e=>{if(!e.relatedTarget)document.body.classList.remove('cae')});
addEventListener('drop',e=>{e.preventDefault();document.body.classList.remove('cae');if(e.dataTransfer.files.length)deArchivo([...e.dataTransfer.files])});
let vibT=0;
function frame(){
  requestAnimationFrame(frame);if(!S)return;
  const left=rec&&ctx&&tr?Math.ceil((tr.t0-ctx.currentTime)/spb()-.05):0,c=$('#count');c.hidden=left<1||left>4;if(!c.hidden)c.textContent=5-left;
  if(playing)drawPos();if(view==='edit'&&(dirty||playing))drawRoll();if(view==='play'&&(dirty||playing))drawToma();dirty=false;
  if(rec&&view==='tracks')drawRec();
  if(rec&&mod>0&&performance.now()>vibT){vibT=performance.now()+30;const s=bend+Math.sin(2*Math.PI*5.5*ctx.currentTime)*mod*.45;for(const e of held.values())if(e.n&&e.n.d==null)(e.n.b=e.n.b||[]).push([Math.max(0,beatAt(ctx.currentTime-outLat())-e.n.t),+s.toFixed(2)])}
  if(mic){const m=$('#surface .ndl');if(m)m.style.transform=`rotate(${-50+Math.min(1,Math.pow(mic.lv,.45))*96}deg)`}
  if(ctx){if(view==='mix')for(const m of document.querySelectorAll('.med')){const G=m.dataset.t==='*'?M:graphs.get(m.dataset.t);if(G)pinta(m,nivel(G.an))}
    else{const m=$('#mLado'),t=arm&&pistaMic()?pistaRec():track(),G=t&&graphs.get(t.id);if(m&&G)pinta(m,Math.max(nivel(G.an),mic&&isAudio(t)?mic.lv:0))}}
}
(async()=>{
  document.body.prepend(H_(DEFS));
  try{Object.assign(prefs,await(await api('GET','gustos')).json())}catch(e){toast('No se pudo leer tu carpeta de datos: '+e.message)}
  const L=prefs.ultima&&await leeCancion(prefs.ultima);if(L)await load(L.id);else if(prefs.ultima)await load(null);else{demo();S.tracks.forEach(t=>loadQ(t.inst));render();estado()}
  frame();di('hola');
})();
