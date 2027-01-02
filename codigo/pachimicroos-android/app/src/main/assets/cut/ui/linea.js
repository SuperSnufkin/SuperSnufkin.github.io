'use strict';
/* Línea de tiempo: dibujo, zoom, recorte con el dedo, mover e imanes. */
const $=s=>document.querySelector(s);
let T=0,Z=.045,sel=null,toca=false,A=0,filas=[],arr=null,espera=0;
const tl=$('#tl'),cont=$('#cont'),PK={};
const X=t=>A/2+t*Z;
function nivelPicos(src){if(PK[src])return PK[src];if(PK[src]===undefined){const s=N.picos(src);if(s){const b=atob(s),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);PK[src]=u;return u}PK[src]=null}return null}
function pintaTL(){
  if(!P)return;A=tl.clientWidth;const s=inicios(),fin=Math.max(total(),1000);cont.style.width=A+fin*Z+'px';
  let h='<div id="regla"><canvas></canvas></div>';filas=[];
  const it=(k,o,x,w,al,cls,tx,ex='')=>{const e=sel&&sel.k==k&&sel.id==o.id;return `<div class="it ${cls}${e?' sel':''}${conSrc(k)&&P.media[o.src]&&P.media[o.src].falta?' falta':''}" data-k="${k}" data-id="${o.id}" style="left:${x}px;width:${Math.max(4,w)}px"><span>${tx}</span>${ex}${e?'<div class="as l"><i></i></div><div class="as r"><i></i></div>':''}</div>`};
  const esc=t=>String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;');
  const kf=o=>(o.keys||[]).map(k=>`<b class="kf" style="left:${k.t*Z}px"></b>`).join('')+(o.vk||[]).map(k=>`<b class="kf" style="left:${k.t*Z}px;bottom:${lim(k.v,0,150)/150*34}px;background:#ffd27a"></b>`).join('');
  const fila=(id,al,cb,ic0,on,cuerpo)=>{h+=`<div class="fila" data-f="${id}" style="height:${al}px">${cb?`<button class="cb${on?' no':''}" data-p="${cb}" aria-label="Encender o apagar esta pista">${ic(on&&ic0=='vol'?'mudo':ic0,17)}</button>`:''}${cuerpo}</div>`};
  const q=P.tr;
  fila('clip',66,'main','vol',q.main,P.clips.map((c,i)=>it('clip',c,X(s[i]),durC(c)*Z-2,66,'clip',(c.speed&&c.speed!=1?c.speed+'× ':'')+(c.mute?'Mudo ':'')+fmt(durC(c)),kf(c))+(i<P.clips.length-1&&!(sel&&(sel.id==c.id||sel.id==P.clips[i+1].id))?`<button class="tr${c.tr&&c.tr.t?' on':''}" data-i="${i}" aria-label="Transición" style="left:${X(s[i+1]+(c.tr&&c.tr.t?Math.min(c.tr.d,durC(c)/2,durC(P.clips[i+1])/2)/2:0))-15}px">${ic(c.tr&&c.tr.t?'trans':'mas',c.tr&&c.tr.t?17:15,'currentColor',2.6)}</button>`:'')).join(''));
  const grupo=(k,al,cls,cb,i0,tx,ex)=>{const l=lista(k);if(!l.length)return;const m=Math.max(...l.map(o=>o.lane||0));for(let n=0;n<=m;n++){const r=l.filter(o=>(o.lane||0)==n);if(!r.length&&n<m)continue;const c=typeof cb=='function'?cb(n):cb;fila(k+n,al,c,i0,q[c],r.map(o=>it(k,o,X(o.start),largo(k,o)*Z-1,al,cls+(o.voz?' voz':''),esc(tx(o)),ex?ex(o):'')).join(''))}};
  grupo('over',46,'clip','over','ojo',o=>o.name||'Capa',kf);
  grupo('text',32,'text','text','ojo',o=>o.text);
  if(P.subs&&P.subs.items.length)grupo('sub',32,'sub','subs','ojo',o=>P.subs.show=='en'?o.en||o.text:o.text);
  grupo('fx',32,'fx','fx','ojo',o=>(FX.find(f=>f[0]==o.t)||[])[1]);
  grupo('audio',46,'audio',n=>'a'+n,'vol',o=>(o.mute?'Mudo · ':'')+o.name,o=>kf(o)+(o.beats?o.beats.filter(b=>b>=o.in&&b<=o.out).map(b=>`<b class="gol" style="left:${(b-o.in)/(o.speed||1)*Z}px"></b>`).join(''):''));
  cont.innerHTML=h;ponScroll();llena();
}
function ponScroll(){const x=T*Z;if(Math.abs(tl.scrollLeft-x)>.6){espera=x;tl.scrollLeft=x}}
/** Miniaturas y ondas sólo en lo que se ve. */
function llena(){
  if(!P)return;const x0=tl.scrollLeft-60,x1=x0+A+120,dpr=Math.min(2,devicePixelRatio||1);
  const c=cont.querySelector('#regla canvas');if(c){const w=A+240,l=Math.max(0,tl.scrollLeft-120);if(c.width!=w*dpr){c.width=w*dpr;c.height=28*dpr;c.style.width=w+'px';c.style.height='28px'}c.style.left=l+'px';const g=c.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,w,28);
    const pasos=[100,200,500,1000,2000,5000,10000,15000,30000,60000,120000,300000],p=pasos.find(v=>v*Z>=64)||600000,sub=p/(p%3==0?3:5);g.fillStyle='#b3bac0';g.font='500 12px Barlow';g.textAlign='center';g.strokeStyle='#4a5157';g.beginPath();
    for(let t=Math.max(0,Math.floor((l-A/2)/Z/sub)*sub);X(t)<l+w;t+=sub){const x=X(t)-l;const m=Math.abs(t/p-Math.round(t/p))<1e-6;g.moveTo(x,m?21:24);g.lineTo(x,28);if(m)g.fillText(fmt(t,p<1000?1:0),x,15)}g.stroke()}
  for(const e of cont.querySelectorAll('.it')){
    const k=e.dataset.k;if(!conSrc(k))continue;const a=parseFloat(e.style.left),w=parseFloat(e.style.width);if(a+w<x0||a>x1)continue;const o=busca({k,id:e.dataset.id});if(!o)continue;const m=P.media[o.src]||{};
    const v0=Math.max(0,x0-a),v1=Math.min(w,x1-a);
    if(k!='audio'){const h=k=='clip'?66:46,tw=Math.max(24,Math.round(h*lim((m.w||16)/(m.h||9),.5,1.9))),ya=new Map([...e.querySelectorAll('img')].map(i=>[+i.dataset.n,i]));
      for(let n=Math.floor(v0/tw);n*tw<v1;n++){if(ya.has(n)){ya.delete(n);continue}const q=o.kind=='image'?0:Math.round(lim(o.in+(n+.5)*tw/Z*(o.speed||1),0,(m.dur||1e12)-200)/500)*500;const i=new Image;i.dataset.n=n;i.style.left=n*tw+'px';i.style.width=tw+'px';i.onerror=()=>i.style.visibility='hidden';i.src=`/mini?s=${encodeURIComponent(o.src)}&t=${q}&i=${o.kind=='image'?1:0}`;e.insertBefore(i,e.firstChild)}
      ya.forEach(i=>i.remove())}
    if(o.kind!='image'&&m.sound!==false&&!o.mute){const u=nivelPicos(o.src);if(u){const h=k=='audio'?46:k=='clip'?18:14,ww=Math.ceil(v1-v0);let c=e.querySelector('canvas');if(!c){c=document.createElement('canvas');e.appendChild(c)}c.width=ww*dpr;c.height=h*dpr;c.style.width=ww+'px';c.style.height=h+'px';c.style.left=v0+'px';const g=c.getContext('2d');g.scale(dpr,dpr);if(k!='audio'){g.fillStyle='#0008';g.fillRect(0,0,ww,h)}g.fillStyle=k=='audio'?(o.voz?'#ffb3c0':'#7fe0c4'):'#cfe0ff';
      const z=(o.speed||1)/Z/10,vv=Math.min(1.6,(o.vol??100)/100);for(let x=0;x<ww;x+=3){const i0=Math.floor(o.in/10+(v0+x)*z),i1=Math.max(i0+1,Math.floor(i0+3*z));let p=0;const st=Math.max(1,Math.floor((i1-i0)/12));for(let i=i0;i<i1&&i<u.length;i+=st)if(u[i]>p)p=u[i];const d=(v0+x)/Z;let r=p/255*vv*(o.vk&&o.vk.length?volEn(o,d)/100:1);if(o.fin&&d<o.fin)r*=d/o.fin;const L=durC(o);if(o.fout&&d>L-o.fout)r*=(L-d)/o.fout;const y=Math.max(1,Math.min(h,Math.sqrt(Math.max(0,r))*h*(k=='audio'?.74:.95)));if(k=='audio')g.fillRect(x,h-y,2,y);else g.fillRect(x,h-y,2,y)}}}
  }
}
let rafL=0;tl.addEventListener('scroll',()=>{
  if(!P)return;if(!rafL)rafL=requestAnimationFrame(()=>{rafL=0;llena()});
  if(toca||arr&&arr.on)return;if(Math.abs(tl.scrollLeft-espera)<1.2){espera=-9;return}
  espera=-9;T=lim(tl.scrollLeft/Z,0,total());const f=1000/P.fps;T=Math.min(Math.round(T/f)*f,total());N.ve(T);relojes();guia();
},{passive:true});
tl.addEventListener('pointerdown',()=>{if(toca)pausa()},true);
// ---- gestos
function imanes(no){const r=[0,T],s=inicios();P.clips.forEach((c,i)=>{if(c!==no)r.push(s[i],s[i]+durC(c))});for(const k of['over','text','fx','audio'])lista(k).forEach(o=>{if(o!==no){r.push(o.start,o.start+largo(k,o))}});P.audio.forEach(o=>{if(o.beats&&o!==no)o.beats.forEach(b=>{if(b>=o.in&&b<=o.out)r.push(o.start+(b-o.in)/(o.speed||1))})});return r}
let ultIman=null;
function pega(t,l){const m=9/Z;let b=null,d=m;for(const x of l){const y=Math.abs(x-t);if(y<d){d=y;b=x}}cont.querySelectorAll('.iman').forEach(e=>e.remove());if(b!=null){const e=document.createElement('div');e.className='iman';e.style.left=X(b)+'px';cont.appendChild(e);if(b!==ultIman)N.vibra()}ultIman=b;return b==null?t:b}
let dedos=new Map,pz=null;
tl.addEventListener('touchstart',e=>{if(e.touches.length==2){clearTimeout(arr&&arr.tm);arr=null;const[a,b]=e.touches;pz={d:Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY),z:Z};e.preventDefault()}},{passive:false});
tl.addEventListener('touchmove',e=>{if(pz&&e.touches.length==2){e.preventDefault();const[a,b]=e.touches;const d=Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY);ponZoom(pz.z*d/pz.d)}else if(arr&&arr.on)e.preventDefault()},{passive:false});
tl.addEventListener('touchend',e=>{if(e.touches.length<2)pz=null});
let rz=0;function ponZoom(z){Z=lim(z,.003,.6);if(!rz)rz=requestAnimationFrame(()=>{rz=0;pintaTL()})}
cont.addEventListener('pointerdown',e=>{
  if(e.target.closest('.cb,.tr'))return;const as=e.target.closest('.as'),el=e.target.closest('.it');if(!el){arr={x:e.clientX,y:e.clientY,nada:1};return}
  const k=el.dataset.k,o=busca({k,id:el.dataset.id});if(!o)return;
  arr={k,o,el,x:e.clientX,y:e.clientY,sx:tl.scrollLeft,id:e.pointerId,orig:cl(o)};
  if(as){arr.on='rec';arr.lado=as.classList.contains('l')?'l':'r';arr.ini=inicio(k,o);arr.dur=largo(k,o);arr.im=imanes(o).filter(t=>k!='clip'||1);antes();cont.setPointerCapture(e.pointerId);e.preventDefault()}
  else arr.tm=setTimeout(()=>{if(!arr)return;if(!sel||sel.id!=o.id){sel={k,id:o.id}}arr.on='mov';arr.ini=inicio(k,o);arr.dur=largo(k,o);arr.im=imanes(o);antes();N.vibra();pintaTL();acciones();arr.el=cont.querySelector(`[data-id="${o.id}"]`);arr.el&&arr.el.classList.add('mv');try{cont.setPointerCapture(e.pointerId)}catch(x){}},330);
});
let auto=0;
cont.addEventListener('pointermove',e=>{
  if(!arr||arr.nada)return;if(!arr.on){if(Math.hypot(e.clientX-arr.x,e.clientY-arr.y)>9)clearTimeout(arr.tm);return}
  arr.mx=e.clientX;arr.my=e.clientY;aplicaArrastre();
  const b=tl.getBoundingClientRect(),v=e.clientX<b.left+44?-1:e.clientX>b.right-44?1:0;clearInterval(auto);if(v&&(arr.on=='mov'||arr.k!='clip'))auto=setInterval(()=>{tl.scrollLeft+=v*7;aplicaArrastre()},16);
});
function aplicaArrastre(){
  const a=arr;if(!a||!a.on)return;const o=a.o,k=a.k,d=(a.mx-a.x+tl.scrollLeft-a.sx)/Z,v=o.speed||1,m=conSrc(k)?P.media[o.src]:null,max=o.kind=='image'||!m||!m.dur?6e5*v:m.dur;
  if(a.on=='rec'){
    if(a.lado=='r'){let f=pega(a.ini+a.dur+d,a.im);let L=Math.max(100,f-a.ini);if(conSrc(k)){o.out=Math.min(max,a.orig.in+L*v);if(o.out<=o.in+60*v)o.out=o.in+60*v}else o.end=a.ini+L}
    else{let s=pega(a.ini+d,a.im);s=Math.min(s,a.ini+a.dur-100);if(conSrc(k)){let q=a.orig.in+(s-a.ini)*v;if(o.kind=='image')q=0,o.out=a.orig.out-(s-a.ini)*v;else{q=lim(q,0,a.orig.out-60*v);o.in=q}if(k!='clip')o.start=Math.max(0,o.kind=='image'?s:a.ini+(q-a.orig.in)/v)}else o.start=Math.max(0,s)}
    if(o.kind=='image'&&o.out>6e5)o.out=6e5;
    const x=k=='clip'?a.ini:o.start,el=cont.querySelector(`[data-id="${o.id}"]`);if(el){el.style.width=largo(k,o)*Z-2+'px';el.style.left=(k=='clip'&&a.lado=='l'?X(a.ini+a.dur-largo(k,o)):X(x))+'px';const sp=el.querySelector('span');if(k=='clip')sp.textContent=fmt(largo(k,o));el.querySelectorAll('img').forEach(i=>i.remove())}llena();
    // Muestra el cuadro del borde que se recorta.
    if(k=='clip'&&o.kind!='image'&&performance.now()-(a.pv||0)>90){a.pv=performance.now();manda();N.ve(Math.max(0,a.lado=='l'?a.ini+1:a.ini+largo(k,o)-40))}
  }else{
    if(k=='clip'){const el=a.el;if(!el)return;el.style.transform=`translate(${a.mx-a.x+tl.scrollLeft-a.sx}px,-6px)`;const c=(a.mx-tl.getBoundingClientRect().left+tl.scrollLeft-A/2)/Z,s=inicios();let i=P.clips.findIndex((q,n)=>c<s[n]+durC(q)/2);if(i<0)i=P.clips.length;a.dest=i;cont.querySelectorAll('.iman').forEach(e=>e.remove());const e=document.createElement('div');e.className='iman';e.style.width='4px';e.style.left=X(i<P.clips.length?s[i]:s.fin)-2+'px';cont.appendChild(e)}
    else{let s=a.ini+d;const p1=pega(s,a.im);if(p1!=s)s=p1;else{const p2=pega(s+a.dur,a.im);if(p2!=s+a.dur)s=p2-a.dur}s=Math.max(0,s);mueveInicio(k,o,s);
      const r=a.el&&a.el.parentElement,dy=a.my-a.y,al=r?r.offsetHeight+6:50;a.car=Math.max(0,(a.orig.lane||0)+Math.round(dy/al));if(a.el){a.el.style.left=X(o.start)+'px';a.el.style.transform=`translateY(${Math.round(dy/al)*al}px)`}}
  }
}
function sueltaArrastre(e){
  clearInterval(auto);if(!arr)return;const a=arr;arr=null;clearTimeout(a.tm);cont.querySelectorAll('.iman').forEach(x=>x.remove());
  if(a.nada){if(e.type=='pointerup'&&Math.hypot(e.clientX-a.x,e.clientY-a.y)<8&&sel){sel=null;pintaTL();acciones();guia()}return}
  if(!a.on){if(e.type=='pointerup'&&Math.hypot(e.clientX-a.x,e.clientY-a.y)<9){elige(a.k,a.o)}return}
  const o=a.o,k=a.k;
  if(a.on=='rec'&&k=='clip'){const fin=cl(o);Object.assign(o,{in:a.orig.in,out:a.orig.out});conAncla(()=>{o.in=fin.in;o.out=fin.out})}
  if(a.on=='mov'){if(k=='clip'){const i=P.clips.indexOf(o),j=a.dest;if(j!=null&&j!=i&&j!=i+1)conAncla(()=>{P.clips.splice(i,1);P.clips.splice(j>i?j-1:j,0,o);const u=P.clips[P.clips.length-1];if(u)delete u.tr})}
    else if(k!='sub'){const n=a.car??(o.lane||0),l=lista(k);const ch=l.some(q=>q!==o&&(q.lane||0)==n&&o.start<q.start+largo(k,q)-1&&o.start+largo(k,o)>q.start+1);o.lane=ch?carril(k,o.start,largo(k,o),o):n;compacta(k)}}
  T=lim(T,0,total());hecho();N.ve(T)}
function compacta(k){const u=[...new Set(lista(k).map(o=>o.lane||0))].sort((a,b)=>a-b);lista(k).forEach(o=>o.lane=u.indexOf(o.lane||0))}
cont.addEventListener('pointerup',sueltaArrastre);cont.addEventListener('pointercancel',e=>{if(arr&&arr.on)sueltaArrastre(e);else{if(arr)clearTimeout(arr.tm);arr=null}});
cont.addEventListener('click',e=>{const t=e.target.closest('.tr'),c=e.target.closest('.cb');if(t)hojaTrans(+t.dataset.i);else if(c){const p=c.dataset.p;cambia(()=>P.tr[p]=!P.tr[p])}});
function elige(k,o){if(sel&&sel.id==o.id){sel=null}else{sel={k,id:o.id};const s=inicio(k,o),f=s+largo(k,o);if(T<s||T>f)irA(T<s?s:Math.max(s,f-40))}cierra();pintaTL();acciones();guia()}
