'use strict';
/* Dock «Tocar»: cada instrumento con su superficie. Se toca con el ratón, con el teclado de la computadora y por MIDI. */
let oct=null,mode={},auto=0,autoOn=null,neck=null,surfK='';const touches=new Map();
const isB=p=>[1,3,6,8,10].includes(p%12),WH=[0,2,4,5,7,9,11];
const notaN=p=>NOTE[p%12]+(Math.floor(p/12)-1);
function allOff(){for(const t of touches.values())release(t);touches.clear();if(neck)neck.off();stopAuto();arp.n.clear();arpPara();pend.clear();for(const k of[...held.keys()])noteOff(k);tecl.clear()}
function modo(){const t=track();if(!t||isAudio(t))return'';const I=INST[t.inst];return mode[t.id]||(I.drum?(t.inst==='ekit'?'pads':'kit'):I.fam==='guitar'?'acordes':I.fam==='bass'?'mastil':'teclado')}
/* tamaño de teclas y trastes, en pixeles: lo elige quien toca y se recuerda */
const TAM=[30,36,44,54,66,80,96,116,140],ancho=k=>clamp(prefs[k]||54,30,160);
function tam(d){const k=modo()==='mastil'?'fw':'kw',a=prefs[k]||(k==='fw'?innerWidth/15:54),i=d>0?TAM.find(x=>x>a+1):[...TAM].reverse().find(x=>x<a-1);if(!i)return;prefs[k]=i;savePrefs();render()}
/* nota más grave que alcanza el teclado de la computadora */
const base=t=>t.kb||(INST[t.inst].fam==='bass'?36:['glock','xylo'].includes(t.inst)?72:60);
function octava(d){const t=track();if(!t||isAudio(t)||INST[t.inst].drum)return;allOff();t.kb=clamp(base(t)+12*d,24,96);save();render()}
function fuerza(d){prefs.fuerza=clamp(prefs.fuerza+d*8,8,127);savePrefs();const e=$('#vF');if(e)e.textContent=prefs.fuerza}

function renderDock(){renderBarra();renderLado();renderTeclas();if(view==='play')renderToma();
  const t=track(),sf=$('#surface'),K=JSON.stringify([view,t&&[t.id,t.inst,t.kb,t.fx,t.mon],modo(),auto,sf.clientWidth,sf.clientHeight,S.key,S.minor,prefs.caps,prefs.teclado,prefs.map,prefs.kw,prefs.fw,!!mic,TK.ac]);
  if(K===surfK)return;surfK=K;allOff();neck=null;sf.textContent='';sf.className='';
  if(!t){sf.append(h('div',{className:'mic'},'Aún no hay pistas.',B('Elegir instrumento',addSheet,'pri','mas')));return}
  const I=INST[t.inst],md=modo();if(isAudio(t))return t.inst==='amp'?renderAmp(t,sf):renderMic(t,sf);
  if(!isReady(t.inst)){const n=h('div',{className:'loading'},'Preparando sonidos…');sf.append(n);loadInst(t.inst).then(()=>n.remove(),()=>{n.textContent='No se pudieron cargar los sonidos'})}
  if(I.drum){if(md==='kit'){sf.classList.add('stage');sf.append(H_(t.inst==='kit'?kitSvg():latinSvg()))}else pads(sf,t);gorras(sf,t)}
  else if(md==='teclado'||md==='arpegio')keys(sf,t);else if(md==='escala')escala(sf,t);else if(md==='mastil')neck=new Neck(sf,t,'fret');else if(I.fam==='guitar'||I.fam==='bass'){neck=new Neck(sf,t,'chords');if(caps())letras(sf,neck.cw,neck.top)}else chordPads(sf,t);
}
function renderBarra(){
  const b=$('#playBar'),t=track();b.textContent='';if(!t)return;const I=INST[t.inst],md=modo(),pon=k=>{allOff();mode[t.id]=k;render()};
  b.append(h('button',{className:'b pick',title:'Cambiar de instrumento',onclick:()=>!rec&&cambiaInst(t)},H_(art(t.inst)),I.n,ico('abajo',14)));
  if(isAudio(t)){const e=h('span',{className:'lbl'},'Entrada');b.append(monBtn(t),h('span',{className:'sp'}));if(mic)inputSel().then(s=>{if(track()===t&&!b.querySelector('select'))b.append(e,s)});else b.append(B('Activar entrada',micBtn,'','mic'));return}
  if(I.drum){if(t.inst!=='ekit')b.append(Seg([['kit',t.inst==='kit'?'Batería':'Percusión'],['pads','Pads']],md,pon))}
  else b.append(Seg([...(I.fam==='guitar'||I.fam==='bass'?[['mastil','Mástil']]:[]),['acordes','Acordes'],['teclado','Teclado'],['escala','Escala'],['arpegio','Arpegio']],md,pon));
  if(I.amp)b.append(B('Amplificador',()=>ampSheet(t),'','ajuste'));
  if(md==='acordes')b.append(h('span',{className:'lbl'},'Auto'),Seg([[0,'No'],[1,'1'],[2,'2'],[3,'3'],[4,'4']],auto,v=>{auto=v;stopAuto();render()}));
  if(md==='arpegio'){const s=(k,d,L)=>h('select',{'aria-label':k,onchange:e=>{prefs[k]=isNaN(+e.target.value)?e.target.value:+e.target.value;savePrefs();e.target.blur()}},...L.map(([v,n])=>h('option',{value:v,selected:String(prefs[k]||d)===String(v)},n)));
    b.append(s('arpD','sube',[['sube','Sube'],['baja','Baja'],['vaiven','Sube y baja'],['azar','Al azar']]),s('arpP',.25,[[.5,'1/8'],[1/3,'Tresillo'],[.25,'1/16'],[.125,'1/32']]),s('arpO',2,[[1,'1 octava'],[2,'2 octavas'],[3,'3 octavas']]))}
  b.append(h('span',{className:'sp'}));const par=(n,a,v,z,fa,fz)=>h('span',{className:'par'},h('span',{className:'lbl'},n),h('button',{className:'kc',onclick:fa},a),v,h('button',{className:'kc',onclick:fz},z));
  if(['teclado','arpegio','mastil'].includes(md))b.append(h('span',{className:'par'},h('span',{className:'lbl'},md==='mastil'?'Trastes':'Teclas'),B('−',()=>tam(-1),'sq chi'),B('+',()=>tam(1),'sq chi')));
  if(!I.drum&&!(md==='acordes'))b.append(par('Octava',tecla(C_('baja')),h('b',{},notaN(base(t))),tecla(C_('sube')),()=>octava(-1),()=>octava(1)));
  prefs.teclado&&b.append(par('Fuerza',tecla(C_('suave')),h('b',{id:'vF'},prefs.fuerza),tecla(C_('fuerte')),()=>fuerza(-1),()=>fuerza(1)));
  if(!I.drum)b.append(h('button',{id:'bSus',className:'b'+(sus?' on':''),title:'Deja sonando las notas',onclick:()=>setSus(!sus)},'Sostener ',kc(tecla(C_('sostiene')))));
}
function renderLado(){
  const t=pistaMic()&&arm?pistaRec():track(),l=$('#lado');l.textContent='';if(!t)return;const m=medidor();m.id='mLado';m.classList.add('hz');
  l.append(h('div',{className:'lt'},ico(isAudio(t)?'mic':'nota'),h('b',{title:t.name},t.name),h('span',{},isAudio(t)?mic?'Entrada abierta':'Entrada cerrada':INST[t.inst].n)),m);
  if(t.inst==='mic')l.append(h('div',{className:'chips'},...Object.entries(FX).map(([k,n])=>B(n,()=>{t.fx=k;changed()},(t.fx||'limpio')===k?'on':''))));
  l.append(h('div',{className:'ks'},...perillas(t,t.inst==='mic'||INST[t.inst].amp?['gan','g','m','a','comp','coro','eco','rev']:['g','m','a','comp','coro','eco','rev','pan'])));
  const n=midis.length;l.append(h('button',{className:'midi'+(n?' on':''),onclick:midiSheet},ico('midi',20),h('span',{},h('b',{},n?'Teclado MIDI conectado':'Teclado MIDI'),h('small',{},n?midis.join(', ')+' · toca la pista activa':'Conéctalo por USB o Bluetooth: se detecta solo'))));
}
function renderTeclas(){
  const b=$('#teclas'),t=track();b.textContent='';const sw=h('button',{className:'sw'+(prefs.teclado?' on':''),role:'switch','aria-checked':prefs.teclado,'aria-label':'Tocar con el teclado',onclick:()=>{allOff();prefs.teclado=!prefs.teclado;savePrefs();render()}},h('i'));
  const P=(n,...k)=>h('span',{className:'par'},h('span',{className:'lbl'},n),...k.map(x=>x.length>1&&x===x.toLowerCase()?x:kc(x))),dr=t&&INST[t.inst].drum;
  b.append(sw,h('b',{},'Tocar con el teclado'),h('span',{className:'sp'}));
  if(prefs.teclado&&t&&!isAudio(t))dr?b.append(P('Redoble','Mayús')):b.append(P('Bajar y subir tono',tecla(C_('tono-')),tecla(C_('tono+'))),h('span',{className:'par'},h('span',{className:'lbl'},'Vibrato'),kc('3'),'a',kc('8')));
  b.append(P('Grabar',tecla(C_('graba'))),P('Reproducir',tecla(C_('toca'))),B('Cambiar teclas',teclasSheet,'','tecla'));
}
const cambiaInst=t=>sheet('Elige un instrumento',isAudio(t)?h('div',{className:'hint'},'Esta pista es de audio grabado. Elige otro para abrir una pista nueva.'):null,instGrid(k=>{dlg.close();if(isAudio(t)||INST[k].fam==='audio'||!!INST[k].drum!==!!INST[t.inst].drum&&t.regions.length)return nuevaPista(k);
  mut(()=>{if(t.name.startsWith(INST[t.inst].n))t.name=INST[k].n;t.inst=k;delete t.amp;delete t.kb;delete mode[t.id];loadQ(k)});reschedule()},t.inst));

/* ---------- letras sobre las teclas ---------- */
const caps=()=>prefs.teclado&&prefs.caps!==false;
function pads(sf,t){const L=drumList(t.inst),n=L.length>12?5:4,g=h('div',{className:'pads',style:`--n:${n}`});for(const[p,l]of L)g.append(h('div',{className:'pad','data-p':p},l));sf.append(g)}
/* dónde cae cada letra en el dibujo de la batería (coordenadas del dibujo) */
const GOR={44:[108,326],42:[76,160],46:[184,160],49:[205,54],57:[800,48],53:[874,112],51:[928,140],48:[412,68],45:[588,68],38:[290,206],37:[290,250],41:[722,204],36:[500,300]};
function gorras(sf,t){
  if(!caps())return;const m=Object.fromEntries(Object.entries(tamb(t)).map(([c,p])=>[p,c])),R=sf.getBoundingClientRect(),sv=sf.querySelector('svg.kit');
  for(const p in m){const el=sf.querySelector(`[data-p="${p}"]`);if(!el)continue;const k=kc(tecla(m[p]));k.classList.add('so');
    if(el.classList.contains('pad')){el.append(k);continue}
    let x,y;if(t.inst==='kit'&&GOR[p]){const q=sv.createSVGPoint();[q.x,q.y]=GOR[p];const z=q.matrixTransform(sv.getScreenCTM());x=z.x;y=z.y}else{const b=(el.querySelector('.head')||el).getBoundingClientRect();x=b.left+b.width/2;y=b.top+b.height*(t.inst==='kit'?.5:.28)}
    k.style.left=x-R.left+'px';k.style.top=y-R.top+'px';sf.append(k)}
}
function letras(sf,w,y){MAPA().n.filter(c=>FILA.includes(c)).slice(0,8).forEach((c,i)=>{const k=kc(tecla(c));k.classList.add('so');k.style.left=(i+.5)*w+'px';k.style.top=y+18+'px';sf.append(k)})}

/* ---------- teclado ---------- */
function keys(sf,t){
  const W=sf.clientWidth-20,all=[];for(let p=24;p<=108;p++)if(!isB(p))all.push(p);const n=clamp(Math.round(W/ancho('kw')),5,all.length),w=W/n,b0=base(t);
  const MP=Object.fromEntries(MAPA().n.map((c,i)=>[b0+i,c])),fin=b0+MAPA().n.length-1;let i0=oct==null?-99:all.indexOf(oct);
  {const a=all.indexOf(b0),z=all.findIndex(p=>p>=fin);if(i0<0||a<i0||z>i0+n-1)i0=n<z-a+1?a:Math.round((a+z)/2-n/2)}i0=clamp(i0,0,Math.max(0,all.length-n));oct=all[i0];
  const bar=h('div',{className:'octs',title:'Arrastra para ver otras octavas'}),win=h('i'),al=h('u'),bed=h('div',{className:'bed'});
  for(let o=1;o<7;o++)bar.append(h('s',{style:`left:${o*7/all.length*100}%`}));
  const place=()=>{win.style.left=i0/all.length*100+'%';win.style.width=Math.min(1,n/all.length)*100+'%'};al.style.left=all.indexOf(b0)/all.length*100+'%';al.style.width=(all.findIndex(p=>p>=fin)-all.indexOf(b0)+1)/all.length*100+'%';place();bar.append(win,al);
  const cap=p=>caps()&&MP[p]?kc(tecla(MP[p])):null,fuera=p=>prefs.teclado&&(p<b0||p>fin)?' fu':'',fill=()=>{bed.textContent='';for(let i=0;i<n;i++){const p=all[i0+i];if(p==null)break;
    bed.append(h('div',{className:'wk'+fuera(p),'data-p':p,style:`left:${i*w}px;width:${w}px`},cap(p),h('span',{},p%12===0?'Do'+(p/12-1):!fuera(p)&&w>30?NOTE[p%12]:'')));
    if(isB(p+1)&&i<n-1)bed.append(h('div',{className:'bk'+fuera(p+1),'data-p':p+1,style:`left:${(i+1)*w-w*.31}px;width:${w*.62}px`},cap(p+1)))}};fill();
  const mv=e=>{const b=bar.getBoundingClientRect(),j=clamp(Math.round((e.clientX-b.left)/b.width*all.length-n/2),0,Math.max(0,all.length-n));if(j!==i0){i0=j;oct=all[i0];place();fill()}};
  let on=false;bar.addEventListener('pointerdown',e=>{on=true;bar.setPointerCapture(e.pointerId);mv(e)});bar.addEventListener('pointermove',e=>on&&mv(e));for(const x of['pointerup','pointercancel'])bar.addEventListener(x,()=>on=false);
  sf.append(bar,bed);
}
const gradoP=(t,i)=>{const s=scale(S);let b=base(t);b+=((S.key-b)%12+12)%12;if(b-base(t)>6)b-=12;return b+s[i%7]+12*Math.floor(i/7)};
function escala(sf,t){const F=MAPA().n.filter(c=>FILA.includes(c)),g=h('div',{className:'esc'});for(let i=-4;i<15;i++){const p=gradoP(t,i+7)-12,c=F[i];g.append(h('div',{className:'gr'+((i+7)%7===0?' to':''),'data-p':p},caps()&&c?kc(tecla(c)):null,h('span',{},notaN(p))))}sf.append(g)}
function chordPads(sf,t){
  const F=MAPA().n.filter(c=>FILA.includes(c)),g=h('div',{className:'chs'});
  chordsOf(S).forEach((c,ci)=>{const v=voicing(c,t.inst),col=h('div',{className:'ch'},h('div',{className:'top','data-ch':v.join(),'data-c':ci},caps()?kc(tecla(F[ci])):null,h('span',{},c.name)));
    [...v].reverse().forEach((p,i)=>col.append(h('div',{className:'st','data-p':p},h('span',{},i===v.length-1?'bajo':notaN(p)))));g.append(col)});sf.append(g);
}
/* ---------- ratón sobre teclas, pads y tambores ---------- */
const hitEl=(x,y)=>{const e=document.elementFromPoint(x,y);return e&&e.closest('#surface [data-p],#surface [data-ch]')};
function velAt(el,e,I){
  const b=(I.drum&&el.querySelector('.head')||el).getBoundingClientRect(),fx=(e.clientX-b.left)/b.width-.5,fy=(e.clientY-b.top)/b.height;
  if(I.drum)return clamp(1.02-.75*Math.hypot(fx,fy-.5),.5,1);return .42+.55*clamp(fy,0,1);
}
function shake(el){
  const c=el.closest('.hit')||el;if(!c.animate)return;
  if(c.classList.contains('cy'))c.animate([{transform:'rotate(0)'},{transform:'rotate(-5deg) translateY(3px)'},{transform:'rotate(4deg)'},{transform:'rotate(-2.500deg)'},{transform:'rotate(1deg)'},{transform:'rotate(0)'}],{duration:620,easing:'ease-out'});
  else if(c.classList.contains('dr')){c.animate([{transform:'translateY(3px) scale(.985)'},{transform:'none'}],{duration:130});const hd=c.querySelector('.head');if(hd)hd.animate([{filter:'brightness(1.250) saturate(1.400)',opacity:.75},{filter:'none',opacity:1}],{duration:200})}
}
let nT=0;
function press(T,el,e){
  T.el=el;if(!el)return;const t=track(),I=INST[t.inst];T.I=I;T.ids=[];
  if(el.dataset.ch){if(auto){toggleAuto(+el.dataset.c);T.el=null;return}el.classList.add('on');el.dataset.ch.split(',').map(Number).forEach((p,i)=>{const id='c'+ ++nT;T.ids.push(id);noteOn(p,(e.v||prefs.fuerza/127)*.9,id)});return}
  if(!el.closest('.hit'))el.classList.add('on');const id='t'+ ++nT;T.ids=[id];toca(+el.dataset.p,velAt(el,e,I),id);if(I.drum&&el.classList.contains('pad'))setTimeout(()=>el.classList.remove('on'),110);
}
function release(T){if(!T.el)return;T.el.classList.remove('on');T.ids.forEach(i=>suelta(i));T.el=null}
$('#surface').addEventListener('pointerdown',e=>{
  if(e.button)return;if(neck&&e.target===neck.cv)return neck.down(e);const el=hitEl(e.clientX,e.clientY);if(!el||e.target.closest('button'))return;e.preventDefault();try{e.target.releasePointerCapture(e.pointerId)}catch(_){}
  const T={};touches.set(e.pointerId,T);press(T,el,e)});
addEventListener('pointermove',e=>{
  if(neck&&neck.t.has(e.pointerId))return neck.move(e);const T=touches.get(e.pointerId);if(!T||T.I&&T.I.drum)return;
  for(const c of(e.getCoalescedEvents&&e.getCoalescedEvents().length?e.getCoalescedEvents():[e])){const el=hitEl(c.clientX,c.clientY);if(el!==T.el&&!(el&&el.dataset.ch&&auto)){release(T);press(T,el,c)}}});
for(const n of['pointerup','pointercancel'])addEventListener(n,e=>{if(neck&&neck.t.has(e.pointerId))return neck.up(e);const T=touches.get(e.pointerId);if(T){release(T);touches.delete(e.pointerId)}});
/* rueda sobre el instrumento: más o menos teclas a la vista */
$('#surface').addEventListener('wheel',e=>{const m=modo(),k=m==='mastil'?'fw':m==='teclado'||m==='arpegio'?'kw':'';if(!k||!e.ctrlKey)return;e.preventDefault();tam(e.deltaY<0?1:-1)},{passive:false});

/* ---------- mástil: cuerdas que vibran, rasgueo y estirado ---------- */
const fw=()=>clamp(prefs.fw||innerWidth/15,40,160);
class Neck{
  constructor(sf,t,kind){
    this.track=t;this.kind=kind;this.I=INST[t.inst];this.cv=h('canvas',{className:'neck'});sf.append(this.cv);this.W=sf.clientWidth;this.H=sf.clientHeight;this.t=new Map();
    this.open=this.I.fam==='bass'?[28,33,38,43]:[40,45,50,55,59,64];this.n=kind==='chords'?(this.I.fam==='bass'?4:6):this.open.length;this.amp=Array(this.n).fill(0);this.live=Array(this.n).fill(null);
    if(kind==='chords'){this.ch=chordsOf(S);this.vo=this.ch.map(c=>voicing(c,t.inst));this.top=Math.min(64,this.H*.2)}else{this.top=0;this.pos=prefs.pos||0}
    this.layout();this.bg();this.draw();
  }
  layout(){
    this.sh=(this.H-this.top)/this.n;
    if(this.kind==='fret'){const N=20,w=fw(),nut=Math.max(40,w*.55);this.X=[0,nut];let x=nut;for(let f=1;f<=N;f++){x+=w*Math.pow(.972,f-1);this.X.push(x)}this.max=Math.max(0,x-this.W);this.pos=clamp(this.pos,0,this.max);this.bar=26;this.sh=(this.H-this.bar)/this.n;this.top=this.bar}
    else{this.cw=this.W/this.ch.length;this.bar=0}
  }
  sy(i){return this.top+(this.n-1-i+.5)*this.sh} // la cuerda grave, abajo
  bg(){
    const k=Math.min(2,devicePixelRatio||1),L=this.kind==='fret'?Math.max(this.W,this.X[this.X.length-1]):this.W,c=this.b=document.createElement('canvas');c.width=L*k;c.height=this.H*k;this.k=k;const g=c.getContext('2d');g.scale(k,k);
    const maple=this.track.inst==='cguitar',G=g.createLinearGradient(0,this.top,0,this.H);(maple?[[0,'#b98548'],[.5,'#e2b878'],[1,'#a87238']]:[[0,'#2a160c'],[.45,'#5a341d'],[1,'#26130a']]).forEach(a=>G.addColorStop(...a));g.fillStyle=G;g.fillRect(0,this.top,L,this.H);
    let sd=3;const R=()=>(sd=sd*16807%2147483647)/2147483647;for(let i=0;i<this.H*1.3;i++){g.strokeStyle=maple?`rgba(110,65,20,${R()*.13})`:`rgba(${R()>.5?'0,0,0':'190,120,70'},${R()*.17})`;g.lineWidth=.5+R()*1.4;const y=this.top+R()*this.H,x=R()*L*.7,l=L*(.2+R()*.6);g.beginPath();g.moveTo(x,y);g.bezierCurveTo(x+l*.3,y+R()*5-2,x+l*.6,y+R()*5-2,x+l,y+R()*3);g.stroke()}
    const fret=x=>{const f=g.createLinearGradient(x-4,0,x+4,0);[[0,'#4b4f54'],[.35,'#fbfcfd'],[.6,'#a5acb3'],[1,'#33373b']].forEach(a=>f.addColorStop(...a));g.fillStyle='#0006';g.fillRect(x+3,this.top,4,this.H);g.fillStyle=f;g.fillRect(x-3,this.top,6,this.H)};
    const dot=(x,y)=>{const r=Math.min(20,this.sh*.27),q=g.createRadialGradient(x-r*.3,y-r*.3,1,x,y,r);q.addColorStop(0,'#fff');q.addColorStop(.6,maple?'#333':'#dcd8ea');q.addColorStop(1,maple?'#111':'#a9b9b6');g.fillStyle=q;g.beginPath();g.arc(x,y,r,0,7);g.fill()};
    const mid=this.top+(this.H-this.top)/2;
    if(this.kind==='fret'){
      for(let f=1;f<=20;f++){const x=(this.X[f]+this.X[f+1])/2;if([3,5,7,9,15,17,19].includes(f))dot(x,mid);if(f===12){dot(x,mid-this.sh*(this.n>4?1:1));dot(x,mid+this.sh)}}
      g.fillStyle='#17191c';g.fillRect(0,0,L,this.bar);g.fillStyle='#a3adb9';g.font='12px JB,monospace';g.textAlign='center';g.textBaseline='middle';
      for(let f=1;f<=20;f++){g.fillStyle='#c3cbd4';g.fillText(f,(this.X[f]+this.X[f+1])/2,this.bar/2-2);fret(this.X[f+1])}
      g.fillStyle='#17110c';g.fillRect(0,this.top,this.X[1]-5,this.H);g.fillStyle='#efe9d8';g.fillRect(this.X[1]-7,this.top,8,this.H);
    }else{
      for(let i=0;i<this.ch.length;i++){if(i)fret(i*this.cw);if([1,3,5].includes(i))dot((i+.5)*this.cw,mid)}
      this.ch.forEach((c,i)=>{const G=g.createLinearGradient(0,0,0,this.top);G.addColorStop(0,'#eceff2');G.addColorStop(1,'#aab1b9');g.fillStyle=G;g.fillRect(i*this.cw+1,0,this.cw-2,this.top-2);g.fillStyle='#1b2128';g.textAlign='center';g.textBaseline='middle';g.font=`600 ${Math.min(22,this.cw*.2)}px JB,monospace`;g.fillText(c.name,(i+.5)*this.cw,this.top/2)});
    }
  }
  draw(){
    if(this.cv.width!==Math.round(this.W*this.k)){this.cv.width=Math.round(this.W*this.k);this.cv.height=Math.round(this.H*this.k)}
    const g=this.cv.getContext('2d'),k=this.k,ox=this.kind==='fret'?this.pos:0;g.setTransform(1,0,0,1,0,0);g.drawImage(this.b,-ox*k,0);g.setTransform(k,0,0,k,0,0);
    if(this.kind==='chords'&&(this.lit!=null||autoOn)){const i=autoOn?autoOn.c:this.lit;g.fillStyle=TK.ac+'99';g.fillRect(i*this.cw+1,0,this.cw-2,this.top-2)}
    const bass=this.I.fam==='bass',ny=this.track.inst==='nylon',now=performance.now();let act=false;
    for(let i=0;i<this.n;i++){
      const y0=this.sy(i),th=clamp(this.sh/42,1,1.8)*(bass?6.5-i*1.1:ny?(i<3?3.6-i*.4:2.8-(i-3)*.3):4.6-i*.62),b=this.live[i]&&this.live[i].dy||0,x1=this.live[i]&&this.live[i].x;
      const wound=bass||i<(ny?3:4),A=this.amp[i]*Math.min(7,this.sh*.2);this.amp[i]*=.955;if(A>.12)act=true;else this.amp[i]=0;
      const line=(d,al,w,c)=>{g.globalAlpha=al;g.strokeStyle=c;g.lineWidth=w;g.beginPath();g.moveTo(0,y0+(d<900?0:0));if(b&&x1!=null){g.lineTo(x1,y0+b);g.quadraticCurveTo((x1+this.W)/2,y0+b*.5+d*2,this.W,y0)}else g.quadraticCurveTo(this.W/2,y0+d*2,this.W,y0);g.stroke();g.globalAlpha=1};
      line(0,.4,th+1,'#000');const ph=Math.sin(now*(.09+i*.012))*A;
      const c=ny&&!wound?'#efe6cf':wound?'#c79f5e':'#e3e8ec';if(A){line(A,.3,th,c);line(-A,.3,th,c)}
      line(ph,1,th,c);line(ph-th*.05,.75,Math.max(.8,th*.3),'#fffbe8');if(wound&&th>2){g.setLineDash([1.2,2]);line(ph,.4,th,'#4a2f10');g.setLineDash([])}
    }
    for(const T of this.t.values())if(T.f!=null&&T.s!=null&&this.kind==='fret'){const x=T.f?(this.X[T.f]+this.X[T.f+1])/2-ox:this.X[1]/2;g.fillStyle=TK.ac;g.beginPath();g.arc(x,this.sy(T.s)+(T.dy||0),Math.min(19,this.sh*.4),0,7);g.fill();g.fillStyle=TK.on;g.font='700 12px JB,monospace';g.textAlign='center';g.textBaseline='middle';g.fillText(NOTE[(this.open[T.s]+T.f)%12],x,this.sy(T.s)+(T.dy||0))}
    if(this.kind==='fret'&&this.max>0){g.fillStyle='#fff3';g.fillRect(ox/(this.W+this.max)*this.W,this.bar-4,this.W/(this.W+this.max)*this.W,3)}
    if((act||this.t.size||autoOn)&&!this.raf&&neck===this||act&&!this.raf&&!neck)this.raf=requestAnimationFrame(()=>{this.raf=0;this.draw()});
  }
  pluck(i,p,v,tail){const id='s'+i;noteOn(p,v,id);this.amp[i]=Math.min(1,.45+v*.6);this.live[i]=null;if(tail!=null)noteOff(id,tail);if(!this.raf)this.draw()}
  xy(e){const b=this.cv.getBoundingClientRect();return[e.clientX-b.left,e.clientY-b.top]}
  strAt(y){return clamp(this.n-1-Math.floor((y-this.top)/this.sh),0,this.n-1)}
  fretAt(x){x+=this.pos;let f=0;while(f<20&&x>=this.X[f+1])f++;return f}
  down(e){
    e.preventDefault();this.cv.setPointerCapture(e.pointerId);const[x,y]=this.xy(e),T={x,y,x0:x,y0:y,tm:e.timeStamp};this.t.set(e.pointerId,T);
    if(this.kind==='chords'){
      const c=clamp(Math.floor(x/this.cw),0,this.ch.length-1);T.c=c;
      if(y<this.top){T.head=true;if(auto)return toggleAuto(c);this.lit=c;this.strum(c,0,this.n-1,.8,14)}
      else{const s=this.strAt(y),p=this.vo[c][s];if(p!=null){this.pluck(s,p,.72);buzz()}}
    }else{
      if(y<this.bar){T.scroll=this.pos;return}
      const s=this.strAt(y),f=this.fretAt(x);T.s=s;T.f=T.f0=f;for(const o of this.t.values())if(o!==T&&o.s===s){o.s=null}
      this.pluck(s,this.open[s]+f,.78);this.live[s]={dy:0,x:f?(this.X[f]+this.X[f+1])/2-this.pos:null};buzz();
    }
    this.draw();
  }
  /* nota que llega del teclado o del MIDI: se pone en el traste más cómodo */
  toca(p,v,id){let b=null;for(let i=0;i<this.n;i++){const f=p-this.open[i];if(f<0||f>20||[...this.t.values()].some(T=>T.s===i))continue;const k=Math.abs(f-3)+(f?0:1);if(!b||k<b.k)b={s:i,f,k}}
    noteOn(p,v,id);if(b){this.t.set(id,{s:b.s,f:b.f,x:0,y:0});this.amp[b.s]=.45+v*.55}this.draw()}
  suelta(id){const T=this.t.get(id);this.t.delete(id);if(T){this.amp[T.s]*=.5;this.draw()}}
  strum(c,a,b,v,gap){ // pasa por las cuerdas a→b, como una púa
    const d=a<=b?1:-1;let j=0;for(let i=a;d>0?i<=b:i>=b;i+=d){const p=this.vo[c][i];if(p==null)continue;const q=i;setTimeout(()=>neck===this&&this.pluck(q,p,v),j++*gap)}buzz();
  }
  move(e){
    const T=this.t.get(e.pointerId),[x,y]=this.xy(e);if(T.scroll!=null){this.pos=prefs.pos=clamp(T.scroll+T.x0-x,0,this.max);this.draw();return}
    if(this.kind==='chords'){
      if(T.head&&y<this.top){T.y=y;T.x=x;return}
      const c=clamp(Math.floor(x/this.cw),0,this.ch.length-1),a=T.y<this.top?this.n:this.strAt(T.y),b=this.strAt(Math.max(y,this.top)),sp=Math.abs(y-T.y)/Math.max(4,e.timeStamp-T.tm); // px/ms
      T.tm=e.timeStamp;
      if(a!==b){const v=clamp(.5+sp*.2,.5,1);T.head=false; // todas las cuerdas cruzadas suenan, aunque el dedo vaya rápido
        this.strum(c,a>b?a-1:a+1,b,v,Math.min(16,8/(sp+.3)))}
      T.x=x;T.y=y;T.c=c;
    }else if(T.s!=null){
      const f=T.f0===0?0:Math.max(1,this.fretAt(x)),dy=y-T.y0,L=this.live[T.s],bend=Math.abs(dy)<8?0:clamp((Math.abs(dy)-8)/(this.sh*.8)*2,0,2.5);
      T.dy=clamp(dy,-this.sh*1.1,this.sh*1.1)*(bend?1:.3);if(f!==T.f){T.f=f;this.amp[T.s]=Math.max(this.amp[T.s],.4)}
      if(L){L.dy=T.dy;L.x=f?(this.X[f]+this.X[f+1])/2-this.pos:null}bendNote('s'+T.s,f-T.f0+bend);
    }
    if(!this.raf)this.draw();
  }
  up(e){
    const T=this.t.get(e.pointerId);this.t.delete(e.pointerId);const bass=this.I.fam==='bass';
    if(this.kind==='chords'){if(!this.t.size){this.lit=null;for(let i=0;i<this.n;i++)noteOff('s'+i,bass?.15:1.8)}}
    else if(T.s!=null){noteOff('s'+T.s,T.f0?.04:bass?.4:1.5);if(T.f0)this.amp[T.s]*=.4;this.live[T.s]=null}
    this.draw();
  }
  off(){this.t.clear();for(let i=0;i<this.n;i++)noteOff('s'+i)}
}

/* ---------- acompañamiento automático (al tempo de la canción) ---------- */
/* D/U rasgueo abajo/arriba · B bajo · C acorde sin bajo · cifras: nota del acorde · mayúsculas = 1/16 */
const AUTO={guitar:['D.......D.......','D...D.U...U.D.U.','B...C...B...C.U.','0.3.4.5.4.3.4.3.'],bass:['0.......0.....0.','0.0.0.0.0.0.0.0.','0.2.0.2.0.2.1.2.','0..0..2.0..0.12.'],
  keys:['A...............','B...C...C...C...','B.C.C.B.C.C.B.C.','0.2.3.4.3.2.4.3.'],orch:['A...............','A.......A.......','C...C...C...C...','1.2.3.4.3.2.3.2.']};
AUTO.synth=AUTO.keys;AUTO.wind=AUTO.orch;AUTO.mallet=['A.......A.......','2.3.4.3.2.3.4.3.','0.2.3.2.4.2.3.2.','2434253424342534'];
function toggleAuto(c){if(autoOn&&autoOn.c===c)return stopAuto();if(autoOn){autoOn.c=c;return paintAuto()}
  wake();autoOn={c,i:0,at:playing?null:ctx.currentTime+.03,b:playing?Math.ceil(nowBeat()*2+.3)/2:0};if(playing)autoOn.i=Math.round(autoOn.b*4)%16;autoOn.tm=setInterval(stepAuto,20);stepAuto();paintAuto()}
function stopAuto(){if(!autoOn)return;clearInterval(autoOn.tm);autoOn=null;paintAuto()}
function paintAuto(){document.querySelectorAll('#surface .top').forEach(e=>e.classList.toggle('on',!!autoOn&&+e.dataset.c===autoOn.c));if(neck)neck.draw()}
function stepAuto(){
  const a=autoOn,t=track();if(!a||!t)return;const inst=t.inst,I=INST[inst],v=voicing(chordsOf(S)[a.c],inst),s=spb()/4,pat=(AUTO[I.fam]||AUTO.keys)[auto-1];if(!pat)return stopAuto();
  if(playing&&a.at!=null){a.at=null;a.b=Math.ceil(nowBeat()*4+.5)/4;a.i=Math.round(a.b*4)%16}else if(!playing&&a.at==null)a.at=ctx.currentTime+.03;
  for(let g=0;g<8;g++){
    const at=playing?timeOf(a.b):a.at;if(at>ctx.currentTime+.06)break;const c=pat[a.i];let len=1;while(len<16&&pat[(a.i+len)%16]==='.')len++;
    const ok=v.map((p,i)=>[p,i]).filter(x=>x[0]!=null),down=a.i%4===0,play=(L,vel,gap,d)=>L.forEach(([p,i],k)=>{noteAt(p,vel*(.93+Math.random()*.1),at+k*gap,d);if(neck)setTimeout(()=>{if(neck){neck.amp[i]=.8;if(!neck.raf)neck.draw()}},Math.max(0,(at-ctx.currentTime)*1000))});
    const D=Math.max(.2,len*s*(I.ring?1.6:.96)),str=I.fam==='guitar';
    if(at>ctx.currentTime-.1){if(c==='D'||c==='A')play(ok,down?.85:.68,str?.013:0,D);else if(c==='U')play([...ok].reverse().slice(0,4),.58,.01,D);else if(c==='C')play(ok.slice(1).slice(-4),.62,str?.01:0,D);else if(c==='B')play(ok.slice(0,1),.82,0,D);
    else if(c>='0'&&c<='9'){const q=v[+c]!=null?[v[+c],+c]:ok[0];play([q],down?.8:.66,0,D)}}
    a.i=(a.i+1)%16;if(playing)a.b+=.25;else a.at+=s;
  }
}

/* ---------- micrófono, amplificador y afinador ---------- */
const NOMIC='No se encontró ningún micrófono. Conéctalo y vuelve a intentar.';
async function micBtn(){try{await openMic();render()}catch(e){toast(NOMIC)}}
async function inputSel(){
  let L=[];try{L=(await navigator.mediaDevices.enumerateDevices()).filter(d=>d.kind==='audioinput'&&d.deviceId!=='communications')}catch(e){}
  return inSel(L);
}
function inSel(L){
  return h('select',{'aria-label':'Entrada de audio',onchange:async e=>{prefs.dev=e.target.value;savePrefs();closeMic();micBtn()}},h('option',{value:''},'Entrada automática'),...L.filter(d=>d.deviceId&&d.deviceId!=='default').map((d,i)=>h('option',{value:d.deviceId,selected:d.deviceId===prefs.dev},d.label||'Entrada '+(i+1))));
}
const monBtn=t=>B(t.mon?'Escuchándome':'Escucharme',()=>{t.mon=!t.mon;if(t.mon)toast('Usa audífonos: con las bocinas el sonido se acopla');save();updateMon();render()},t.mon?'on':'');
function renderMic(t,sf){
  sf.classList.add('stage');sf.append(h('div',{className:'mic row2'},H_(art('mic')),h('div',{className:'side'},H_(vuSvg()),mic?h('div',{className:'hint'},'Pulsa grabar. Con audífonos, la música no se cuela en la toma.'):B('Activar micrófono',micBtn,'pri','mic'))));
}
const vuSvg=()=>`<svg class="vu" viewBox="0 0 200 110"><rect width="200" height="110" rx="8" fill="#14171a"/><rect x="7" y="7" width="186" height="96" rx="4" fill="#f3e7c2"/><path d="M28 62A104 104 0 0 1 134 36" fill="none" stroke="#222" stroke-width="2.500"/><path d="M134 36A104 104 0 0 1 172 62" fill="none" stroke="#d8342b" stroke-width="5"/>${[-20,-10,-7,-5,-3,0,3].map((d,i)=>{const a=(-46+i*14.5)*Math.PI/180;return `<text x="${100+Math.sin(a)*102}" y="${122-Math.cos(a)*102}" font-size="9" text-anchor="middle" fill="${d>=0?'#b3211a':'#222'}">${d}</text>`}).join('')}<text x="100" y="82" text-anchor="middle" font-size="13" font-weight="700" fill="#222">VU</text><g class="ndl"><path d="M100 118V30" stroke="#111" stroke-width="2"/></g><circle cx="100" cy="106" r="9" fill="#14171a"/></svg>`;
const KN=[['g','Ganancia',.5],['b','Graves',.5],['m','Medios',.5],['t','Agudos',.5],['e','Eco',0],['v','Volumen',.6]];
function ampPanel(t,after){
  const a=t.amp||(t.amp={...ampOf(t)}),live=()=>{save();const G=graphs.get(t.id);if(G&&G.amp)G.amp.set(t.amp)},is=k=>KN.every(([q])=>Math.abs(AMPS[k][q]-a[q])<.005);
  return[h('div',{className:'chips'},...Object.keys(AMPS).map(k=>B(AMPS[k].n,()=>{snap();t.amp={...AMPS[k]};delete t.amp.n;live();after()},is(k)?'on':''))),
    h('div',{className:'cabeza'},...KN.map(([k,n,d])=>perilla(n,a[k],v=>{t.amp[k]=v;live()},{def:d,txt:v=>(v*10).toFixed(1)})))];
}
function ampSheet(t){sheet('Amplificador',...ampPanel(t,()=>ampSheet(t)),h('div',{className:'hint'},'Arrastra cada perilla hacia arriba o hacia abajo. Doble clic la regresa.'))}
function renderAmp(t,sf){
  const[pre,head]=ampPanel(t,()=>{surfK='';render()});sf.classList.add('stage');
  sf.append(h('div',{className:'cab'},pre,head,h('div',{className:'grill'},h('div',{className:'tuner'},h('b',{id:'tn'},'–'),h('div',{className:'tbar'},h('i',{id:'tm'})),h('span',{id:'tc'},'Afinador')),H_(vuSvg()),
    mic?h('div',{className:'tip'},'Conecta tu guitarra o bajo con una interfaz USB, o acerca el instrumento al micrófono.'):B('Activar entrada',micBtn,'pri','mic'))));
}
const tun={b:new Float32Array(8192),n:0};
function tunerFeed(d){tun.b.copyWithin(0,d.length);tun.b.set(d,tun.b.length-d.length);if(++tun.n%3===0&&$('#tn'))tunerShow(pitchOf(tun.b,ctx.sampleRate))}
function pitchOf(x,sr){ // autocorrelación normalizada, de 38 a 1100 Hz
  const n=x.length>>1;let e=0;for(let i=0;i<n;i++)e+=x[i]*x[i];if(e/n<2e-5)return 0;
  const lo=Math.floor(sr/1100),hi=Math.min(n-2,Math.ceil(sr/38)),c=new Float32Array(hi+2);
  for(let L=lo;L<=hi+1;L++){let a=0,q=0;for(let i=0;i<n;i+=2){a+=x[i]*x[i+L];q+=x[i+L]*x[i+L]}c[L]=a/Math.sqrt(e/2*q+1e-9)}
  let m=0;for(let L=lo;L<=hi;L++)m=Math.max(m,c[L]);if(m<.8)return 0;
  for(let L=lo+1;L<=hi;L++)if(c[L]>.93*m&&c[L]>=c[L-1]&&c[L]>=c[L+1]){const d=(c[L-1]-c[L+1])/(2*(c[L-1]-2*c[L]+c[L+1])||1);return sr/(L+d)}return 0;
}
function tunerShow(f){const b=$('#tn'),m=$('#tm'),c=$('#tc');if(!f){b.textContent='–';b.className='';c.textContent='Afinador';m.style.left='50%';return}
  const p=69+12*Math.log2(f/440),r=Math.round(p),q=Math.round((p-r)*100);b.textContent=NOTE[(r+120)%12];b.className=Math.abs(q)<5?'ok':'';m.style.left=50+q+'%';c.textContent=Math.abs(q)<5?'Afinada':q<0?'Baja '+-q:'Alta '+q}

