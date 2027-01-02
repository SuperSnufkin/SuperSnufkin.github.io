'use strict';
/* Vistas de PachiBand: pistas, editor de notas, mezcla y hojas. */
const ICO={mas:'M12 5v14M5 12h14',ciclo:'M17 2l4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 0 1-3 3H3',abajo:'M6 9l6 6 6-6',mic:'M12 2a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v4',midi:'M4 5h16v14H4zM9 5v9M15 5v9M4 14h16',puntos:'M5 12h.01M12 12h.01M19 12h.01',lapiz:'M12 20h9M16.500 3.500a2.100 2.100 0 0 1 3 3L7 19l-4 1 1-4z',copia:'M9 9h12v12H9zM5 15H3V3h12v2',tijera:'M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM20 4 8.100 15.900M14.500 14.500 20 20M8.100 8.100 12 12',basura:'M3 6h18M8 6V4h8v2M19 6l-1 15H6L5 6M10 11v6M14 11v6',
  sube:'M12 19V5M5 12l7-7 7 7',baja:'M12 5v14M5 12l7 7 7-7',ajuste:'M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6',nota:'M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM21 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z',tecla:'M2 6h20v12H2zM6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10',carpeta:'M3 6h6l2 2h10v11H3z',entra:'M12 3v12M7 10l5 5 5-5M4 21h16'};
const ico=(n,z=16)=>H_(`<svg viewBox="0 0 24 24" style="width:${z}px;height:${z}px"><path d="${ICO[n]}"/></svg>`);
const H_=html=>{const d=document.createElement('div');d.innerHTML=html;return d.firstElementChild};
/* botón: texto, icono, acción y clases */
const B=(l,f,c='',i)=>h('button',{className:'b '+c,onclick:f,...(l?{}:{title:c})},i?ico(i):null,l||null);
const Ib=(i,t,f,on)=>h('button',{className:'b ib'+(on?' on':''),title:t,'aria-label':t,onclick:f},ico(i));
const Seg=(L,cur,f)=>h('div',{className:'seg',role:'tablist'},...L.map(([k,n])=>h('button',{role:'tab','aria-selected':k===cur,className:k===cur?'on':'',onclick:()=>f(k)},n)));
const kc=t=>h('kbd',{className:'kc'},t);
let TK={};
window.tema=t=>{TK=t;const r=document.documentElement.style;for(const k in t)r.setProperty('--'+k,t[k]);dirty=true;if(S)render()};

/* ---------- perilla: arrastra, rueda del ratón, flechas; doble clic la regresa ---------- */
function perilla(n,v,f,{min=0,max=1,def=min,txt=x=>Math.round(x*100)+' %'}={}){
  const d=h('div',{className:'dial',role:'slider','aria-label':n,'aria-valuemin':min,'aria-valuemax':max,tabIndex:0}),o=h('span',{},n),C=2*Math.PI*19*.75;let a=null,T;
  d.innerHTML=`<svg viewBox="0 0 48 48"><circle class="ar" cx="24" cy="24" r="19" stroke-dasharray="${C} 200"/><circle class="av" cx="24" cy="24" r="19"/><path d="M24 24V11"/></svg>`;const av=d.querySelector('.av'),pa=d.querySelector('path');
  const pinta=()=>{const q=(v-min)/(max-min),z=(def-min)/(max-min),i=Math.min(q,z),l=Math.abs(q-z);av.setAttribute('stroke-dasharray',`${l*C} 200`);av.setAttribute('stroke-dashoffset',-i*C);av.style.opacity=l<.005?0:1;pa.setAttribute('transform',`rotate(${-135+270*q} 24 24)`);d.setAttribute('aria-valuenow',v.toFixed(2));d.title=n+': '+txt(v)};
  const pon=x=>{x=clamp(x,min,max);if(Math.abs(x-def)<(max-min)*.012)x=def;v=x;pinta();f(v);o.textContent=txt(v);clearTimeout(T);T=setTimeout(()=>o.textContent=n,900)};pinta();
  d.addEventListener('pointerdown',e=>{a={y:e.clientY,x:e.clientX,v};snap();d.setPointerCapture(e.pointerId);e.preventDefault();d.focus({preventScroll:true})});
  d.addEventListener('pointermove',e=>{if(a)pon(a.v+(a.y-e.clientY+e.clientX-a.x)/(e.shiftKey?600:160)*(max-min))});for(const x of['pointerup','pointercancel'])d.addEventListener(x,()=>a=null);
  d.addEventListener('dblclick',()=>pon(def));d.addEventListener('wheel',e=>{e.preventDefault();pon(v-Math.sign(e.deltaY)*(max-min)*.03)},{passive:false});
  d.addEventListener('keydown',e=>{const q={ArrowUp:1,ArrowRight:1,ArrowDown:-1,ArrowLeft:-1}[e.key];if(q){e.preventDefault();e.stopPropagation();pon(v+q*(max-min)*.03)}});
  return h('div',{className:'knob'},d,o);
}
const MED={min:-1,max:1,def:0},dB=k=>({...MED,txt:x=>(x>0?'+':'')+(x*k).toFixed(1)+' dB'});
/* las perillas de un canal: cuáles se muestran depende del lugar */
function perillas(t,cu){
  const c=canal(t),up=()=>{save();syncGraphs()},P=(k,n,o)=>perilla(n,c[k],v=>{(t.can=t.can||{})[k]=v;up()},o),
    D={gan:()=>P('gan','Ganancia',dB(12)),g:()=>P('g','Graves',dB(15)),m:()=>P('m','Medios',dB(12)),a:()=>P('a','Agudos',dB(15)),comp:()=>P('comp','Compresor'),eco:()=>P('eco','Eco'),coro:()=>P('coro','Coro'),
      rev:()=>perilla('Reverb',t.rev,v=>{t.rev=v;up()}),pan:()=>perilla('Panorama',t.pan,v=>{t.pan=v;up()},{...MED,txt:v=>Math.abs(v)<.03?'Centro':Math.round(Math.abs(v)*100)+(v<0?' izq':' der')})};
  return cu.map(k=>D[k]());
}
/* ---------- menú del botón derecho ---------- */
function menuEn(e,...L){
  e.preventDefault();cierraMenu();const m=h('div',{id:'menu',role:'menu'},...L.filter(x=>x!==false&&x!=null).map(x=>x==='-'?h('hr'):h('button',{role:'menuitem',className:x[3]||'',onclick:()=>{cierraMenu();x[2]()}},ico(x[1]),x[0])));document.body.append(m);
  m.style.left=Math.min(e.clientX,innerWidth-m.offsetWidth-8)+'px';m.style.top=Math.min(e.clientY,innerHeight-m.offsetHeight-8)+'px';
}
const cierraMenu=()=>{const m=$('#menu');if(m)m.remove()};
addEventListener('pointerdown',e=>{if(!e.target.closest('#menu'))cierraMenu()},true);

/* ---------- vista: pistas ---------- */
let ppb=22,dirty=true;const ROW=56; // píxeles por pulso
const hdW=()=>{const e=$('.ruler .hd');return e?e.offsetWidth:274};
const barsShown=()=>Math.max(16,Math.ceil(songEnd(S)/4)+8,Math.ceil(($('#tl').clientWidth-274)/ppb/4)+1);
function render(){
  $('#meta').textContent='';$('#meta').append(h('b',{},S.bpm+' ppm'),NOTE[S.key]+(S.minor?' menor':' mayor'));
  document.querySelectorAll('#tabs button').forEach(b=>{const on=b.dataset.v===view;b.classList.toggle('on',on);b.setAttribute('aria-selected',on)});
  const V={vTracks:view==='tracks',toma:view==='play',dock:view==='tracks'||view==='play',vEdit:view==='edit',vMix:view==='mix',parte:view==='tracks'};for(const k in V)$('#'+k).hidden=!V[k];
  document.body.dataset.v=view;$('#dock').style.height=view==='tracks'?clamp(prefs.dock||innerHeight*.53,230,Math.max(240,innerHeight-230))+'px':'';
  $('#bUndo').disabled=!undo.length;$('#bRedo').disabled=!redo.length;
  if(view==='tracks'){renderTracks();const k=sel+'/'+reg;if(k!==render.k){render.k=k;reveal()}}
  if(V.dock)renderDock();if(view==='edit')renderEdit();if(view==='mix')renderMix();updateMon();dirty=true;transUI();drawPos();
}
const MSR=t=>[['m','M','Silenciar',t.mute,()=>{t.mute=!t.mute;changed()}],['s','S','Solo: se oye sólo esta pista',t.solo,()=>{t.solo=!t.solo;changed()}],
  ['r','R','Grabar en esta pista',pistaRec()===t&&(arm===t.id||isAudio(t)),()=>{if(rec)return;arm=arm===t.id?null:t.id;if(arm&&isAudio(t))openMic().then(render,()=>toast(NOMIC));render()}]].map(([c,l,n,on,f])=>h('button',{className:'ms '+c+(on?' on':''),title:n,'aria-label':n,'aria-pressed':!!on,onclick:f},l));
const menuPista=(e,t)=>menuEn(e,['Ajustes de la pista','ajuste',()=>trackSheet(t)],['Duplicar pista','copia',()=>{mut(()=>{const c=JSON.parse(JSON.stringify(t));c.id=uid();c.name=t.name+' (copia)';c.regions.forEach(r=>r.id=uid());S.tracks.splice(S.tracks.indexOf(t)+1,0,c);sel=c.id});reschedule()}],'-',
  S.tracks[0]!==t&&['Subir','sube',()=>mueve(t,-1)],S.tracks[S.tracks.length-1]!==t&&['Bajar','baja',()=>mueve(t,1)],['Eliminar pista','basura',()=>quitaPista(t),'del']);
const mueve=(t,d)=>mut(()=>{const i=S.tracks.indexOf(t);S.tracks.splice(i,1);S.tracks.splice(i+d,0,t)});
function quitaPista(t){if(rec)return;mut(()=>{S.tracks=S.tracks.filter(x=>x!==t);if(sel===t.id)sel=S.tracks[0]&&S.tracks[0].id;if(arm===t.id)arm=null;reg=null});reschedule();toast('Pista eliminada. Deshacer la devuelve.')}
function renderTracks(){
  const W=barsShown()*4*ppb,box=$('#tlIn'),sx=$('#tl').scrollLeft,sy=$('#tl').scrollTop;box.textContent='';box.style.setProperty('--bar',4*ppb+'px');box.style.setProperty('--beat',ppb+'px');
  const cada=ppb<9?4:ppb<14?2:1,rl=h('div',{id:'rl',style:`width:${W}px`});for(let b=0;b<barsShown();b+=cada)rl.append(h('span',{style:`left:${b*4*ppb}px`},b+1));
  if(cyc){const[a,b]=cycRange();rl.append(h('i',{className:'cy',style:`left:${a*ppb}px;width:${(b-a)*ppb}px`}))}
  const seek=e=>{const b=Math.max(0,Math.round((e.clientX-rl.getBoundingClientRect().left)/ppb*2)/2);if(b!==rl.b){rl.b=b;setPos(b)}};let sk=false;
  rl.addEventListener('pointerdown',e=>{if(e.button)return;sk=true;rl.b=null;rl.setPointerCapture(e.pointerId);seek(e)});rl.addEventListener('pointermove',e=>sk&&seek(e));for(const x of['pointerup','pointercancel'])rl.addEventListener(x,()=>sk=false);
  box.append(h('div',{className:'ruler'},h('div',{className:'hd'},B('Pista',addSheet,'pla','mas'),B('Bucles',loopSheet,'pla','ciclo'),B('Audio',()=>$('#fEnt').click(),'pla','entra')),rl));
  for(const t of S.tracks){
    const lane=h('div',{className:'lane',style:`width:${W}px`});
    lane.addEventListener('pointerdown',e=>{if(e.target===lane&&!rec){sel=t.id;reg=null;if(!e.button)setPos(Math.max(0,Math.round((e.clientX-lane.getBoundingClientRect().left)/ppb)));render()}});
    lane.addEventListener('dblclick',e=>{if(e.target!==lane||isAudio(t)||rec)return;const b=Math.floor((e.clientX-lane.getBoundingClientRect().left)/ppb/4)*4;mut(()=>{const n={id:uid(),name:t.name,start:b,len:4,clen:4,notes:[]};t.regions.push(n);reg=n.id;sel=t.id});setView('edit')});
    for(const r of t.regions)lane.append(regEl(t,r));
    if(rec&&rec.t===t.id)lane.append(h('div',{id:'recR',className:'rg recd',style:`left:${rec.start*ppb}px;width:0`},h('canvas'),h('b',{},'Grabando')));
    const hd=h('div',{className:'hd'+(t.id===sel?' sel':'')},h('button',{className:'ar',title:'Tocar '+INST[t.inst].n,onclick:()=>{if(rec)return;sel=t.id;setView('play')}},H_(art(t.inst))),
      h('div',{className:'nm'},h('span',{title:t.name},t.name),...MSR(t)),h('input',{type:'range',min:0,max:1,step:.01,value:t.vol,'aria-label':'Volumen de '+t.name,title:'Volumen',style:`--v:${t.vol*100}%`,onpointerdown:snap,oninput:e=>{t.vol=+e.target.value;e.target.style.setProperty('--v',t.vol*100+'%');save();syncGraphs()}}));
    hd.addEventListener('click',e=>{if(!rec&&sel!==t.id&&!e.target.closest('button,input')){allOff();sel=t.id;reg=null;render()}});hd.addEventListener('dblclick',e=>{if(!e.target.closest('button,input'))trackSheet(t)});hd.addEventListener('contextmenu',e=>menuPista(e,t));
    box.append(h('div',{className:'row'+(t.mute?' off':''),style:`--c:${famC(t.inst)}`},hd,lane));
  }
  if(!S.tracks.length)box.append(h('div',{className:'none'},'Añade una pista para tocar un instrumento o grabar tu voz. También puedes empezar con un bucle ya hecho, o soltar aquí un archivo de audio.'));
  box.append(h('div',{id:'ph'}));$('#tl').scrollTo(sx,sy);regBar();
}
/* deja a la vista la región o pista elegida */
function reveal(){
  const tl=$('#tl'),i=S.tracks.findIndex(t=>t.id===sel);if(i<0)return;const y=30+i*ROW,H=tl.clientHeight;
  if(y-30<tl.scrollTop)tl.scrollTop=y-30;else if(y+ROW>tl.scrollTop+H)tl.scrollTop=y+ROW-H;
  const[,r]=findReg(reg);if(r){const x=r.start*ppb,w=tl.clientWidth-hdW();if(x+60>tl.scrollLeft+w||x+r.len*ppb<tl.scrollLeft+40)tl.scrollLeft=Math.max(0,x-20)}
}
function drawReg(c,t,r){
  const w=Math.max(8,r.len*ppb),k=Math.min(devicePixelRatio||1,4000/w),H=30;c.width=w*k;c.height=H*k;const g=c.getContext('2d');g.scale(k,k);g.fillStyle='#0009';
  if(r.audio){const b=audio.get(r.audio);if(!b){g.font='11px JB';g.fillText('falta el audio',6,18);return}const d=b.i16,s=spb()*b.sampleRate/ppb,o=(r.off||0)*b.sampleRate;let mx=1638;for(let i=0;i<d.length;i+=37)mx=Math.max(mx,Math.abs(d[i]));
    for(let x=0;x<w;x+=3){let m=0;const e=Math.min(d.length,o+(x+3)*s);for(let i=o+x*s|0;i<e;i+=Math.max(1,s/60|0))m=Math.max(m,Math.abs(d[i]));const y=Math.max(.7,m/mx*14);g.fillRect(x,H/2-y,2,2*y)}return}
  if(!r.notes.length)return;let lo=127,hi=0;for(const n of r.notes){lo=Math.min(lo,n.p);hi=Math.max(hi,n.p)}const sp=Math.max(8,hi-lo);
  for(let q=0;q*r.clen<r.len;q++){if(q){g.fillStyle='#fff8';g.fillRect(q*r.clen*ppb,0,1,H);g.fillStyle='#0009'}
    for(const n of r.notes)if(n.t<r.clen)g.fillRect((q*r.clen+n.t)*ppb,H-5-(n.p-lo)/sp*(H-8),Math.max(2,n.d*ppb-1),3)}
}
function regEl(t,r){
  const c=h('canvas'),hn=h('div',{className:'hnd'}),e=h('div',{className:'rg'+(r.id===reg?' sel':''),style:`left:${r.start*ppb}px;width:${Math.max(8,r.len*ppb)}px`},c,h('b',{},r.name),hn);
  drawReg(c,t,r);let d=null;const marca=()=>{if(reg!==r.id){reg=r.id;sel=t.id;document.querySelectorAll('.rg.sel').forEach(x=>x.classList.remove('sel'));e.classList.add('sel')}};
  e.addEventListener('dblclick',()=>{if(rec)return;marca();r.audio?render():setView('edit')});
  e.addEventListener('contextmenu',ev=>{if(rec)return;marca();render();menuEn(ev,!r.audio&&['Editar notas','lapiz',()=>setView('edit')],['Cambiar nombre','nota',()=>renombra(r)],['Duplicar','copia',duplica],['Dividir en el cursor','tijera',divide],'-',['Eliminar','basura',quitaReg,'del'])});
  e.addEventListener('pointerdown',ev=>{if(rec||ev.button)return;ev.stopPropagation();marca();d={x:ev.clientX,y:ev.clientY,rs:ev.target===hn,s:r.start,l:r.len,m:false};e.setPointerCapture(ev.pointerId)});
  e.addEventListener('pointermove',ev=>{if(!d)return;const dx=ev.clientX-d.x,q=ev.shiftKey?.05:ppb>40?.25:1,s=v=>Math.round(v/q)*q;if(!d.m&&Math.hypot(dx,ev.clientY-d.y)<5)return;d.m=true;e.classList.add('mv');
    if(d.rs){d.l=Math.max(q,s(r.len+dx/ppb));if(r.audio)d.l=Math.min(d.l,r.clen);e.style.width=d.l*ppb+'px'}
    else{d.s=Math.max(0,s(r.start+dx/ppb));e.style.left=d.s*ppb+'px';e.style.transform=`translateY(${ev.clientY-d.y}px)`;d.y1=ev.clientY}});
  e.addEventListener('pointerup',ev=>{const q=d;d=null;if(!q)return;if(!q.m)return render();
    mut(()=>{let o=r;if(!q.rs&&(ev.altKey||ev.ctrlKey)){o=JSON.parse(JSON.stringify(r));o.id=uid();t.regions.push(o);reg=o.id}o.start=q.s;o.len=q.l;
      if(!q.rs&&q.y1!=null){const row=[...document.querySelectorAll('.row')].findIndex(x=>{const b=x.getBoundingClientRect();return q.y1>=b.top&&q.y1<b.bottom}),to=S.tracks[row];
        if(to&&to!==t){if(isAudio(to)===!!o.audio&&!!INST[to.inst].drum===!!INST[t.inst].drum){t.regions=t.regions.filter(x=>x!==o);to.regions.push(o);sel=to.id}else toast('Esa pista es de otro tipo')}}});reschedule()});
  e.addEventListener('pointercancel',()=>{d=null;render()});
  return e;
}
const cursor=()=>Math.round(nowBeat()*4)/4;
function duplica(){const[t,r]=findReg(reg);if(!r||rec)return;mut(()=>{const c=JSON.parse(JSON.stringify(r));c.id=uid();c.start=Math.ceil(r.start+r.len-1e-6);t.regions.push(c);reg=c.id});reschedule()}
function quitaReg(){const[t,r]=findReg(reg);if(!r||rec)return;mut(()=>{t.regions=t.regions.filter(x=>x!==r);reg=null});reschedule()}
function divide(){
  const[t,r]=findReg(reg),p=cursor();if(!r||rec)return;if(p<=r.start||p>=r.start+r.len)return toast('Pon el cursor dentro de la región');
  mut(()=>{const c=JSON.parse(JSON.stringify(r)),off=p-r.start;c.id=uid();c.start=p;c.len=r.len-off;
    if(r.audio){const s=audio.get(r.audio);if(s){const sr=s.sampleRate,d=s.i16.slice(Math.floor(off*spb()*sr));c.audio=uid();audio.set(c.audio,toBuf(d,sr));guardaAudio(c.audio,d,sr).catch(e=>toast('No se pudo guardar: '+e.message))}c.clen=r.clen-off}
    else{const o=off%r.clen,L=r.clen;c.notes=r.notes.filter(n=>n.t<L).map(n=>({...n,t:(n.t-o+L)%L}))}
    r.len=off;t.regions.push(c);reg=c.id});reschedule();
}
function renombra(r){const i=h('input',{value:r.name,maxLength:40});const ok=()=>{mut(()=>r.name=i.value.trim()||r.name);dlg.close()};i.addEventListener('keydown',e=>e.key==='Enter'&&ok());sheet('Nombre de la región',i,h('div',{className:'btns fin'},B('Guardar',ok,'pri')));i.select()}
function regBar(){
  const[t,r]=findReg(reg),b=$('#regBar');b.textContent='';
  if(r)b.append(h('span',{className:'lbl'},h('b',{},r.name)),r.audio?'':B('Editar notas',()=>setView('edit'),'','lapiz'),B('Duplicar',duplica,'','copia'),B('Dividir',divide,'','tijera'),B('Eliminar',quitaReg,'del','basura'));
  else b.append(h('span',{className:'lbl'},S.tracks.length?'Arrastra una región para moverla, su orilla para repetirla, dos toques para editarla.':''));
  const z=h('input',{type:'range',min:0,max:1,step:.01,value:Math.log(ppb/5)/Math.log(20),title:'Acercar','aria-label':'Acercar',style:`--v:${Math.log(ppb/5)/Math.log(20)*100}%`,oninput:e=>{e.target.style.setProperty('--v',e.target.value*100+'%');acerca(5*Math.pow(20,+e.target.value))}});
  b.append(h('span',{className:'sp'}),h('span',{className:'lbl'},'Acercar'),z);
}
function acerca(n,x){const tl=$('#tl'),w=tl.clientWidth-hdW();if(x==null){x=nowBeat()*ppb-tl.scrollLeft;if(x<0||x>w)x=w/2}const b=(tl.scrollLeft+x)/ppb;ppb=clamp(n,5,100);renderTracks();tl.scrollLeft=b*ppb-x;drawPos()}
$('#tl').addEventListener('wheel',e=>{if(e.ctrlKey){e.preventDefault();acerca(ppb*(e.deltaY<0?1.18:.85),e.clientX-$('#tl').getBoundingClientRect().left-hdW())}else if(e.shiftKey){e.preventDefault();$('#tl').scrollLeft+=e.deltaY||e.deltaX}},{passive:false});
function drawRec(){
  const e=$('#recR');if(!e||!rec)return;const w=Math.max(0,nowBeat()-rec.start)*ppb;e.style.width=w+'px';const c=e.firstChild,W=Math.min(4000,Math.ceil(w));if(W<2)return;if(c.width<W||c.width>W*3){c.width=W+400;c.height=30;c.style.width=c.width+'px'}
  const g=c.getContext('2d');g.clearRect(0,0,c.width,30);g.fillStyle='#000a';
  if(rec.chunks){const s=2048/ctx.sampleRate/spb()*ppb,sk=saltoRec();let u=-9;for(let i=Math.max(0,sk);i<rec.pk.length;i++){const x=(i-sk)*s;if(x<u+3)continue;u=x;const y=Math.max(.7,Math.sqrt(rec.pk[i])*14);g.fillRect(x,15-y,2,2*y)}}
  else for(const n of rec.notes)g.fillRect((n.t-rec.start)*ppb,25-clamp((n.p-30)/60,0,1)*22,Math.max(2,(n.d||.2)*ppb),3);
}
const saltoRec=()=>Math.round((timeOf(rec.start)-(rec.chunks[0]?rec.chunks[0].f/ctx.sampleRate:0))/(2048/ctx.sampleRate));
function drawPos(){
  const b=Math.max(0,nowBeat());$('#pos').textContent=`${Math.floor(b/4+1e-6)+1}.${Math.floor(b%4+1e-6)+1}`;
  if(view==='tracks'){const p=$('#ph');if(p)p.style.transform=`translateX(${hdW()+b*ppb}px)`;
    if(playing){const tl=$('#tl'),x=b*ppb,w=tl.clientWidth-hdW();if(x>tl.scrollLeft+w*.9||x<tl.scrollLeft)tl.scrollLeft=Math.max(0,x-w*.1)}}
}
function setView(v){if(view!==v)allOff();if(v==='edit'){const[t]=findReg(reg);if(t)sel=t.id;else{const T=track(),r=T&&!isAudio(T)&&T.regions.find(r=>pos>=r.start&&pos<r.start+r.len)||T&&T.regions[0];if(r&&!r.audio)reg=r.id}roll.y=null}view=v;render()}
/* la línea que reparte el alto entre pistas e instrumento */
{const p=$('#parte');let d=null;p.addEventListener('pointerdown',e=>{d={y:e.clientY,h:$('#dock').offsetHeight};p.setPointerCapture(e.pointerId)});p.addEventListener('pointermove',e=>{if(!d)return;prefs.dock=clamp(d.h+d.y-e.clientY,230,Math.max(240,innerHeight-230));$('#dock').style.height=prefs.dock+'px'});p.addEventListener('pointerup',()=>{d=null;savePrefs();render()});p.addEventListener('dblclick',()=>{delete prefs.dock;savePrefs();render()})}

/* ---------- la toma: lo que vas tocando, a la vista ---------- */
function renderToma(){
  const t=pistaRec(),b=$('#tomaBar');b.textContent='';if(!t)return;const[rt,r0]=findReg(reg),r=rt===t?r0:null;
  b.append(h('b',{},t.name),h('span',{className:'lbl'},rec?'grabando lo que tocas':r?r.name:'el botón rojo graba lo que toques'),h('span',{className:'sp'}));
  if(r&&!r.audio&&!rec){for(const[l,q]of[['1/8',.5],['1/16',.25]])b.append(B('Cuantizar '+l,()=>mut(()=>r.notes.forEach(n=>n.t=Math.min(r.clen-.01,Math.round(n.t/q)*q)))));b.append(B('Editar',()=>setView('edit'),'','lapiz'))}
  if(r&&!rec&&toma===r.id)b.append(B('Repetir toma',()=>{doUndo();setPos(r.start);record()},'','ciclo'));
}
let toma=null;
function drawToma(){
  const cv=$('#tomaC'),W=cv.clientWidth,H=cv.clientHeight,k=devicePixelRatio||1;if(!W||H<30)return;if(cv.width!==Math.round(W*k)||cv.height!==Math.round(H*k)){cv.width=Math.round(W*k);cv.height=Math.round(H*k)}
  const g=cv.getContext('2d'),t=pistaRec();g.setTransform(k,0,0,k,0,0);g.fillStyle=TK.bg||'#000';g.fillRect(0,0,W,H);if(!t)return;
  const b=nowBeat(),N=48,pb=W/N,b0=rec?Math.max(rec.start,Math.floor((b-N*.75)/4)*4):Math.max(0,Math.floor(Math.max(0,b-N*.75+.01)/16)*16),X=x=>(x-b0)*pb;
  const dr=INST[t.inst].drum,au=isAudio(t);let lo=127,hi=0;const ns=[];
  if(!au){for(const r of t.regions)for(let q=0;q*r.clen<r.len;q++)for(const n of r.notes){const x=r.start+q*r.clen+n.t;if(n.t<r.clen&&x<r.start+r.len&&x<b0+N&&x+n.d>b0)ns.push([x,Math.min(n.d,r.start+r.len-x),n.p,0])}
    if(rec&&!rec.chunks)for(const n of rec.notes)ns.push([n.t,n.d||Math.max(.1,b-n.t),n.p,1])}
  for(const n of ns){lo=Math.min(lo,n[2]);hi=Math.max(hi,n[2])}if(lo>hi){lo=54;hi=66}const fa=Math.max(0,16-(hi-lo));lo-=Math.ceil(fa/2)+1;hi+=Math.floor(fa/2)+1;const rh=H/(hi-lo+1);
  g.fillStyle=TK.pan;if(!au)for(let p=lo;p<=hi;p++)if(isB(p))g.fillRect(0,(hi-p)*rh,W,rh-1);
  for(let c=Math.ceil(b0/4);c*4<b0+N;c++){g.fillStyle=TK.line;g.fillRect(X(c*4),0,1,H);g.fillStyle=TK.dim;g.font='10px JB,monospace';g.textBaseline='top';g.fillText(c+1,X(c*4)+4,3)}
  for(const[x,d,p,n]of ns){g.fillStyle=n?TK.ac:cssC(t.inst);g.globalAlpha=n?1:.8;g.beginPath();g.roundRect(X(x)+1,(hi-p)*rh+1,Math.max(3,(dr?.25:d)*pb-2),Math.max(3,rh-2),2);g.fill()}g.globalAlpha=1;
  if(au){g.fillStyle=cssC(t.inst);for(const r of t.regions){const B=audio.get(r.audio);if(!B)continue;const s=spb()*B.sampleRate;for(let x=Math.max(0,X(r.start));x<Math.min(W,X(r.start+r.len));x+=4){let m=0;const i0=Math.max(0,(x/pb+b0-r.start)*s|0),e=Math.min(B.i16.length,i0+4/pb*s);for(let i=i0;i<e;i+=Math.max(1,s/pb/20|0))m=Math.max(m,Math.abs(B.i16[i]));const y=Math.max(1,Math.sqrt(m/32768)*H*.46);g.fillRect(x,H/2-y,2.5,2*y)}}
    if(rec&&rec.chunks&&tr){g.fillStyle=TK.ac;const s=2048/ctx.sampleRate/spb(),sk=saltoRec();let u=-9;for(let i=Math.max(0,sk);i<rec.pk.length;i++){const x=X(rec.start+(i-sk)*s);if(x<u+4)continue;u=x;const y=Math.max(1,Math.sqrt(rec.pk[i])*H*.46);g.fillRect(x,H/2-y,2.5,2*y)}}}
  g.fillStyle=TK.warm;g.fillRect(X(b),0,2,H);
}
$('#tomaC').addEventListener('pointerdown',e=>{const r=e.target.getBoundingClientRect(),b=nowBeat(),b0=Math.max(0,Math.floor(Math.max(0,b-36+.01)/16)*16);setPos(Math.round((e.clientX-r.left)/r.width*48+b0));dirty=true});

/* ---------- mezcla ---------- */
const nivel=an=>{const b=nivel.b||(nivel.b=new Float32Array(1024));an.getFloatTimeDomainData(b);let m=0;for(const x of b)m=Math.max(m,Math.abs(x));return m};
const medidor=()=>h('div',{className:'med'},h('i'),h('u'));
function pinta(m,v){const d=v>1e-5?clamp(1+20*Math.log10(v)/54,0,1):0;m.v=Math.max(d,(m.v||0)-.022);m.p=m.v>=(m.p||0)?m.v:m.p-.004;const z=m.classList.contains('hz');m.firstChild.style.clipPath=z?`inset(0 ${(1-m.v)*100}% 0 0)`:`inset(${(1-m.v)*100}% 0 0 0)`;m.lastChild.style[z?'left':'bottom']=`calc(${m.p*100}% - 2px)`}
function renderMix(){
  const M_=$('#vMix'),x=M_.scrollLeft;M_.textContent='';
  const fader=(v,f,n)=>{const e=h('div',{className:'fad',role:'slider','aria-label':'Volumen de '+n,'aria-valuemin':0,'aria-valuemax':100,tabIndex:0},h('i'));let a=null;
    const pon=(x,c=1)=>{v=clamp(x,0,1);e.style.setProperty('--v',v);e.setAttribute('aria-valuenow',Math.round(v*100));e.title='Volumen: '+Math.round(v*100)+' %';if(c){f(v);save();syncGraphs()}};pon(v,0);
    e.addEventListener('pointerdown',ev=>{if(ev.button)return;snap();const H=e.clientHeight-22;if(ev.target===e)pon(1-(ev.clientY-e.getBoundingClientRect().top-11)/H);a={y:ev.clientY,v,H};e.setPointerCapture(ev.pointerId)});
    e.addEventListener('pointermove',ev=>{if(a)pon(a.v+(a.y-ev.clientY)/a.H*(ev.shiftKey?.25:1))});for(const x of['pointerup','pointercancel'])e.addEventListener(x,()=>a=null);
    e.addEventListener('dblclick',()=>pon(.75));e.addEventListener('wheel',ev=>{ev.preventDefault();pon(v-Math.sign(ev.deltaY)*.02)},{passive:false});
    e.addEventListener('keydown',ev=>{const q={ArrowUp:.02,ArrowDown:-.02}[ev.key];if(q){ev.preventDefault();ev.stopPropagation();pon(v+q)}});return e};
  for(const t of S.tracks){const m=medidor();m.dataset.t=t.id;const s=h('div',{className:'tira'+(t.id===sel?' sel':'')+(t.mute?' off':''),style:`--c:${famC(t.inst)}`},h('div',{className:'ti'},H_(art(t.inst)),h('span',{title:t.name},t.name)),
      isAudio(t)&&t.inst==='mic'?h('select',{'aria-label':'Efecto de voz',onchange:e=>{t.fx=e.target.value;changed()}},...Object.entries(FX).map(([k,n])=>h('option',{value:k,selected:k===(t.fx||'limpio')},n))):INST[t.inst].amp?B('Amplificador',()=>ampSheet(t),'mini'):h('div',{className:'hueco'},INST[t.inst].n),
      h('div',{className:'ks'},...perillas(t,['g','m','a','comp','coro','eco','rev','pan'])),h('div',{className:'fa'},fader(t.vol,v=>t.vol=v,t.name),m),h('div',{className:'mm'},...MSR(t)));
    s.addEventListener('pointerdown',e=>{if(sel!==t.id&&!rec&&!e.target.closest('button,select,.dial')){sel=t.id;document.querySelectorAll('.tira.sel').forEach(x=>x.classList.remove('sel'));s.classList.add('sel')}});s.addEventListener('contextmenu',e=>menuPista(e,t));M_.append(s)}
  const m=medidor();m.dataset.t='*';M_.append(h('div',{className:'tira maes'},h('div',{className:'ti'},h('b',{},'Mezcla final')),h('div',{className:'hueco'},'Todo junto'),h('p',{className:'hint'},'Dos toques en una perilla o en un volumen lo regresa a su lugar.'),h('div',{className:'fa'},fader(S.vol==null?.75:S.vol,v=>S.vol=v,'la mezcla'),m),h('div',{className:'mm'},B('Exportar',exporta,'pri','baja'))));M_.scrollLeft=x;
}

/* ---------- vista: editor de notas ---------- */
const roll={x:0,y:null,pb:70,rh:22,sel:null,g:.25,ult:null},cv=$('#roll'),GUT=84;
function lanes(){const t=track();if(t&&INST[t.inst].drum)return drumList(t.inst).map(d=>d[0]);const a=[];for(let p=100;p>=24;p--)a.push(p);return a}
function renderEdit(){
  const bar=$('#editBar'),[t,r]=findReg(reg);bar.textContent='';
  if(!r||r.audio){cv.hidden=true;const T=track();
    bar.append(h('span',{className:'lbl'},r?'El audio grabado no tiene notas.':'Elige una región en Pistas, o crea una vacía.'),
      T&&!isAudio(T)?B('Crear región vacía',()=>{mut(()=>{const n={id:uid(),name:T.name,start:Math.floor(pos/4+1e-6)*4,len:4,clen:4,notes:[]};T.regions.push(n);reg=n.id});roll.y=null;render()},'pri'):'');return}
  cv.hidden=false;const n=r.notes[roll.sel];
  bar.append(h('b',{},t.name),h('span',{className:'lbl'},r.name),h('span',{className:'sp'}),h('span',{className:'lbl'},'Rejilla'),Seg([[1,'1/4'],[.5,'1/8'],[.25,'1/16'],[.125,'1/32'],[1/3,'Tresillo']],roll.g,g=>{roll.g=g;render()}),B('Cuantizar',()=>{mut(()=>r.notes.forEach(n=>n.t=Math.min(r.clen-.01,Math.round(n.t/roll.g)*roll.g)))},'','ajuste'));
  const fz=h('input',{type:'range',min:.1,max:1,step:.01,value:n?n.v:.8,disabled:!n,title:'Fuerza de la nota','aria-label':'Fuerza',style:`--v:${((n?n.v:.8)-.1)/.9*100}%;width:110px;flex:none`,onpointerdown:snap,oninput:e=>{e.target.style.setProperty('--v',(e.target.value-.1)/.9*100+'%');n.v=+e.target.value;save();dirty=true},onchange:()=>n&&blip(n.p,n.v)});
  bar.append(h('span',{className:'lbl'},'Fuerza'),fz,Ib('basura','Borrar nota (Supr)',borraNota),h('span',{className:'lbl'},`${r.clen/4} ${r.clen===4?'compás':'compases'}`),B('−',()=>{if(r.clen>4)mut(()=>{const s=r.len===r.clen;r.clen-=4;if(s)r.len=r.clen})},'sq'),B('+',()=>mut(()=>{const s=r.len===r.clen;r.clen+=4;if(s||r.len<r.clen)r.len=r.clen}),'sq'));
  if(roll.y==null){const L=lanes(),ps=r.notes.map(n=>n.p),mid=ps.length?(Math.min(...ps)+Math.max(...ps))/2:INST[t.inst].fam==='bass'?38:62;roll.x=0;roll.sel=null;roll.y=INST[t.inst].drum?0:(100-mid)*roll.rh-cv.clientHeight/2+roll.rh/2}
  dirty=true;
}
function borraNota(){const[,r]=findReg(reg);if(!r||!r.notes||r.notes[roll.sel]==null)return;mut(()=>r.notes.splice(roll.sel,1));roll.sel=null;render()}
function drawRoll(){
  const[t,r]=findReg(reg);if(!r||r.audio)return;const k=devicePixelRatio||1,W=cv.clientWidth,H=cv.clientHeight;if(!W)return;
  if(cv.width!==Math.round(W*k)||cv.height!==Math.round(H*k)){cv.width=Math.round(W*k);cv.height=Math.round(H*k)}
  const g=cv.getContext('2d'),L=lanes(),drum=!!INST[t.inst].drum;roll.rh=drum?Math.max(22,H/L.length):22;const{rh,pb}=roll;
  roll.x=clamp(roll.x,0,Math.max(0,r.clen*pb-(W-GUT)+40));roll.y=clamp(roll.y,0,Math.max(0,L.length*rh-H));
  g.setTransform(k,0,0,k,0,0);g.fillStyle=TK.bg;g.fillRect(0,0,W,H);const X=b=>GUT+b*pb-roll.x,sc=scale(S).map(x=>(x+S.key)%12);
  L.forEach((p,i)=>{const y=i*rh-roll.y;if(y>H||y<-rh)return;g.fillStyle=drum?(i%2?TK.bg:TK.pan):sc.includes(p%12)?TK.pan:TK.bg;g.fillRect(GUT,y,W,rh-1)});
  for(let b=0;b<=r.clen+1e-6;b+=roll.g){const m=Math.abs(b/4-Math.round(b/4))<.001,q=Math.abs(b-Math.round(b))<.001;g.globalAlpha=m?1:q?.75:.3;g.fillStyle=m?TK.hair:TK.line;g.fillRect(X(b),0,1,H);g.globalAlpha=1}
  g.fillStyle='#0008';g.fillRect(X(r.clen),0,W,H);const col=cssC(t.inst);
  r.notes.forEach((n,i)=>{const y=L.indexOf(n.p)*rh-roll.y;if(n.t>=r.clen||y<-rh||y>H)return;const x=X(n.t),w=Math.max(6,(drum?.25:n.d)*pb-1);
    g.globalAlpha=.35+.65*n.v;g.fillStyle=col;g.beginPath();g.roundRect?g.roundRect(x,y+1,w,rh-3,3):g.rect(x,y+1,w,rh-3);g.fill();g.globalAlpha=1;
    if(i===roll.sel){g.strokeStyle='#fff';g.lineWidth=2;g.stroke();if(!drum){g.fillStyle='#fff';g.fillRect(x+w-4,y+5,2,rh-11)}}});
  if(playing){const b=nowBeat()-r.start;if(b>=0&&b<r.len){g.fillStyle=TK.warm;g.fillRect(X(b%r.clen),0,2,H)}}
  g.fillStyle=drum?TK.up:'#f4f3ef';g.fillRect(0,0,GUT,H);g.font='11px JB,monospace';g.textBaseline='middle';
  L.forEach((p,i)=>{const y=i*rh-roll.y;if(y>H||y<-rh)return;const blk=!drum&&[1,3,6,8,10].includes(p%12);if(blk){g.fillStyle='#15191e';g.fillRect(0,y,GUT-22,rh-1)}else{g.fillStyle='#0003';g.fillRect(0,y+rh-1,GUT,1)}
    g.fillStyle=drum?TK.ink:'#3a3f46';if(drum)g.fillText(drumList(t.inst)[i][1],8,y+rh/2,GUT-12);else if(p%12===0)g.fillText('Do'+(p/12-1),GUT-30,y+rh/2)});
}
let rd=null;
const rollAt=e=>{const b=cv.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top;return{x,y,b:(x-GUT+roll.x)/roll.pb,p:lanes()[Math.floor((y+roll.y)/roll.rh)]}};
cv.addEventListener('pointerdown',e=>{
  if(rec||rd)return;const[t,r]=findReg(reg),a=rollAt(e);if(!r||r.audio)return;cv.setPointerCapture(e.pointerId);const drum=INST[t.inst].drum;
  if(a.x<GUT){if(a.p==null||e.button)return;toca(a.p,.8,'key');rd={id:e.pointerId,key:a.p};return}
  let i=-1;r.notes.forEach((n,j)=>{const w=Math.max(20/roll.pb,drum?.25:n.d);if(n.p===a.p&&a.b>=n.t-6/roll.pb&&a.b<=n.t+w&&(i<0||j===roll.sel||i!==roll.sel))i=j});
  const n=r.notes[i];if(e.button===2){if(n){roll.sel=i;borraNota()}return}if(e.button===1)i=-1;
  rd={id:e.pointerId,a,i,x0:roll.x,y0:roll.y,m:false,o:n&&{...n},rs:n&&!drum&&a.b>n.t+n.d-Math.min(9/roll.pb,n.d*.35)};
});
cv.addEventListener('pointermove',e=>{
  if(!rd){const[t,r]=findReg(reg);if(!r||r.audio)return;const a=rollAt(e),n=r.notes.find(n=>n.p===a.p&&a.b>=n.t&&a.b<=n.t+Math.max(n.d,6/roll.pb));cv.style.cursor=a.x<GUT?'pointer':n?(!INST[t.inst].drum&&a.b>n.t+n.d-Math.min(9/roll.pb,n.d*.35)?'ew-resize':'move'):'crosshair';return}
  if(rd.id!==e.pointerId||rd.key!=null)return;const[,r]=findReg(reg),a=rollAt(e),dx=a.x-rd.a.x,dy=a.y-rd.a.y;if(!rd.m&&Math.hypot(dx,dy)<4)return;
  if(rd.i<0){rd.m=true;roll.x=rd.x0-dx;roll.y=rd.y0-dy}
  else{if(!rd.m){snap();rd.m=true;roll.sel=rd.i}const n=r.notes[rd.i],q=roll.g,s=v=>Math.round(v/q)*q;
    if(rd.rs)n.d=Math.max(q,s(rd.o.t+rd.o.d+dx/roll.pb)-n.t);else{n.t=clamp(s(rd.o.t+dx/roll.pb),0,r.clen-q);if(a.p!=null&&a.p!==n.p){n.p=a.p;blip(n.p)}}}
  dirty=true;
});
const blip=(p,v=.7)=>{wake();const t=track();playNote(graphs.get(t.id),p,v,ctx.currentTime,.25)};
const rollUp=e=>{
  if(!rd||rd.id!==e.pointerId)return;const d=rd;rd=null;if(d.key!=null)return suelta('key');const[,r]=findReg(reg);
  if(d.m){if(d.i>=0){roll.ult=r.notes[d.i].d;changed()}return}if(e.type==='pointercancel')return;
  if(d.i>=0){roll.sel=roll.sel===d.i?null:d.i;blip(r.notes[d.i].p);render();return}
  if(d.a.p==null||d.a.b<0||d.a.b>=r.clen)return;
  if(roll.sel!=null){roll.sel=null;render();return}
  mut(()=>r.notes.push({t:Math.floor(d.a.b/roll.g+1e-6)*roll.g,d:roll.ult||roll.g,p:d.a.p,v:prefs.fuerza/127}));blip(d.a.p);
};
cv.addEventListener('wheel',e=>{e.preventDefault();const[,r]=findReg(reg);if(!r||r.audio)return;if(e.ctrlKey){const a=rollAt(e);roll.pb=clamp(roll.pb*(e.deltaY<0?1.18:.85),18,300);roll.x=a.b*roll.pb-(a.x-GUT)}else if(e.shiftKey)roll.x+=e.deltaY;else{roll.y+=e.deltaY*.6;roll.x+=e.deltaX}dirty=true},{passive:false});
cv.addEventListener('pointerup',rollUp);cv.addEventListener('pointercancel',rollUp);

