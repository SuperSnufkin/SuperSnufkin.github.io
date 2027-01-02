// Base de PachiMicroOS para Android: dibujar, guardar, hablar con el teléfono y cambiar de app.
'use strict';
const $=(q,r=document)=>r.querySelector(q),$$=(q,r=document)=>[...r.querySelectorAll(q)];
/** h('button.b.pri',{onclick:f},'Texto',otro) */
function h(q,a,...hs){
  const [t,...cs]=q.split('.'),e=document.createElement(t||'div');if(cs.length)e.className=cs.join(' ');
  if(a!=null&&(typeof a!='object'||a instanceof Node||Array.isArray(a))){hs.unshift(a);a=null}
  for(const k in a||{}){const v=a[k];if(v==null||v===false)continue;
    if(k.startsWith('on'))e[k]=v;else if(k=='html')e.innerHTML=v;else if(k=='style')e.style.cssText=v;else if(k in e&&k!='list'&&typeof v!='string')e[k]=v;else e.setAttribute(k,v===true?'':v)}
  pon(e,hs);return e}
function pon(e,hs){for(const x of hs.flat(9))if(x!=null&&x!==false)e.append(x);return e}
const limpia=(e,...hs)=>{e.replaceChildren();return pon(e,hs)};
const NS='http://www.w3.org/2000/svg';
function ic(n,z=20,c){const s=document.createElementNS(NS,'svg');s.setAttribute('class','i'+(c?' '+c:''));s.setAttribute('width',z);s.setAttribute('height',z);s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');
  const p=document.createElementNS(NS,'path');p.setAttribute('d',IC[n]||IC.archivos);if(['play','pausa','stop'].includes(n)&&n!='pausa')s.style.fill='currentColor';if(n=='puntos')s.style.strokeWidth=3.2;s.append(p);return s}
const btn=(t,i,f,k='')=>h('button.b'+k.split(' ').filter(Boolean).map(x=>'.'+x).join(''),{type:'button',onclick:f},i&&ic(i,18),t&&h('span',t));
const ib=(i,t,f,k='',z=21)=>h('button.ib'+(k?'.'+k:''),{type:'button','aria-label':t,title:t,onclick:f},ic(i,z));
const cambiaIc=(b,i,t)=>{b.querySelector('path').setAttribute('d',IC[i]);b.querySelector('svg').style.fill=i=='play'||i=='stop'?'currentColor':'';if(t){b.title=t;b.setAttribute('aria-label',t);const s=$('span',b);if(s)s.textContent=t}};
const cab=(t,...a)=>h('header.cab',ib('izq','Volver',()=>atras()),h('h1',h('i','~/'),t),a);
const cu=(...x)=>h('div.cu',x),p=(...x)=>h('div.p',x),pl=(...x)=>h('div.p.l',x),r=(...x)=>h('div.r',x),c=(...x)=>h('div.c',x);
const T=(t,k='')=>h('span'+(k?'.'+k.split(' ').join('.'):''),t),d=(t,k='')=>T(t,('d '+k).trim());
const sec=(t,...x)=>h('section.c',h('h2.h',t),x);
function fila(i,a,b,der,f,k=''){return h((f?'button':'div')+'.fila'+(f?'.t':'')+(k?'.'+k:''),f?{type:'button',onclick:f}:null,i&&(typeof i=='string'?ic(i,20,'ac'):i),h('span.x',h('b.e',a),b&&h('span.d.e',b)),der)}
function sw(v,f,t){const b=h('button.sw'+(v?'.on':''),{type:'button',role:'switch','aria-checked':String(!!v),'aria-label':t||'Encender o apagar'});b.onclick=e=>{e.stopPropagation();v=!v;b.classList.toggle('on',v);b.setAttribute('aria-checked',String(v));f(v)};b.pon=x=>{v=x;b.classList.toggle('on',!!x);b.setAttribute('aria-checked',String(!!x))};return b}
const filaSw=(i,a,b,v,f)=>{const s=sw(v,f,a),x=fila(i,a,b,s,()=>s.click());x.sw=s;return x};
function seg(ls,i,f){const s=h('div.seg',{role:'tablist'});ls.forEach((t,k)=>s.append(h('button'+(k==i?'.on':''),{type:'button',role:'tab',onclick(){s.va(k);f(k)}},t)));s.va=k=>{i=k;$$('button',s).forEach((b,j)=>b.classList.toggle('on',j==k))};return s}
function inp(ph,o={}){const e=h(o.area?'textarea':'input',{placeholder:ph,'aria-label':ph,type:o.area?null:o.tipo||'text',autocomplete:'off',spellcheck:o.orto?'true':'false',inputmode:o.modo});e.value=o.v??'';if(o.f)e.oninput=()=>o.f(e.value);if(o.ok)e.onkeydown=k=>{if(k.key=='Enter'&&!o.area){k.preventDefault();o.ok(e.value);e.blur()}};const l=h('label.in',o.i&&ic(o.i,18),e,o.der);l.e=e;return l}
function des(t,v,a,b,f,o={}){const i=h('input',{type:'range',min:a,max:b,step:o.paso||1,'aria-label':t}),s=h('output');i.value=v;const m=()=>{i.style.setProperty('--v',(i.value-a)/(b-a)*100+'%');s.textContent=o.txt?o.txt(+i.value):i.value+(o.u||'')};i.oninput=()=>{m();f(+i.value,false)};i.onchange=()=>f(+i.value,true);m();const x=h('label.de',T(t,'e'),i,s);x.pon=v=>{i.value=v;m()};x.e=i;return x}
const vacio=(i,t,...x)=>h('div.va',ic(i,52),h('div',t),x);
// ---- hojas y avisos
const hojas=[];
function hoja(t,...x){const ca=h('div',{role:'dialog','aria-label':t||'Opciones'},t&&h('h2',t),x),e=h('div.hoja',ca);e.ca=ca;
  e.cierra=()=>{const i=hojas.indexOf(e);if(i<0)return;hojas.splice(i,1);e.remove();e.alCerrar&&e.alCerrar()};e.onclick=k=>{if(k.target==e)e.cierra()};hojas.push(e);document.body.append(e);return e}
function menu(t,...ops){const m=hoja(t,h('div',ops.flatMap(o=>!o?[]:Array.isArray(o[0])?o.filter(Boolean):[o]).map(([a,i,f,b,k])=>fila(i||'der',a,b,k===true?ic('ok',18,'ac'):null,()=>{m.cierra();f()}))));return m}
const pregunta=(t,v='',o={})=>new Promise(z=>{let dada=false;const ya=x=>{if(!dada){dada=true;z(x);m.cierra()}},i=inp(o.ph||t,{v,tipo:o.tipo,area:o.area,orto:o.orto,ok:ya,modo:o.modo}),m=hoja(t,o.txt&&d(o.txt),i,h('div.g2',btn('Cancelar',null,()=>ya(null)),btn(o.si||'Aceptar',null,()=>ya(i.e.value),'pri')));m.alCerrar=()=>ya(null);setTimeout(()=>{i.e.focus();i.e.select&&i.e.select()},60)});
const confirma=(t,txt,si='Borrar')=>new Promise(z=>{let dada=false;const ya=x=>{if(!dada){dada=true;z(x);m.cierra()}},m=hoja(t,txt&&h('p.d',{style:'font-size:14px'},txt),h('div.g2',btn('Cancelar',null,()=>ya(false)),btn(si,null,()=>ya(true),'pri')));m.alCerrar=()=>ya(false)});
let _av;function aviso(t,que,f){$('#aviso')?.remove();clearTimeout(_av);const e=h('div',{id:'aviso',role:'status'},h('span',String(t)),que&&h('button',{onclick(){e.remove();f()}},que));document.body.append(e);_av=setTimeout(()=>e.remove(),que?6000:3200)}
const mal=e=>{console.error(e);aviso(e&&e.message||String(e))};
window.addEventListener('unhandledrejection',e=>mal(e.reason));
// ---- el teléfono
const esperan={},oyen={};let _n=0;
/** Pide algo al teléfono: await N('fotos',{...}) */
const N=(que,a={})=>new Promise((z,x)=>{const i=++_n;esperan[i]=[z,x];Nat.pide(i,que,JSON.stringify(a))});
window.responde=(i,ok,v)=>{const q=esperan[i];delete esperan[i];if(q)ok?q[0](v):q[1](new Error(v))};
window.evento=(n,v)=>(n=='fondo'&&guardaTodo(),oyen[n]||[]).slice().forEach(f=>f(v));
const oye=(n,f)=>{(oyen[n]??=[]).push(f);return()=>{oyen[n]=oyen[n].filter(x=>x!=f)}};
const D={lee(n,x){try{const t=Nat.lee(n);return t?JSON.parse(t):x}catch(e){return x}},pon(n,v){Nat.guarda(n,JSON.stringify(v))}};
/** Internet por el teléfono, sin los límites de una página. */
const red=(url,o={})=>N('red',{url,...o}),redJ=async(url,o)=>{const r=await red(url,o);if(r.cod>=400)throw new Error('El servidor respondió '+r.cod);return JSON.parse(r.txt)};
// ---- utilidades
const MESES='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split(' '),DIAS='domingo lunes martes miércoles jueves viernes sábado'.split(' ');
const z2=n=>String(n).padStart(2,'0'),iso=(x=new Date)=>x.getFullYear()+'-'+z2(x.getMonth()+1)+'-'+z2(x.getDate()),deIso=s=>{const [a,b,c]=s.split('-');return new Date(+a,b-1,+c)};
const hm=(x=new Date)=>z2(x.getHours())+':'+z2(x.getMinutes());
const fecha=(x=new Date,a)=>DIAS[x.getDay()]+' '+x.getDate()+' de '+MESES[x.getMonth()]+(a?' de '+x.getFullYear():'');
const May=s=>s.charAt(0).toUpperCase()+s.slice(1);
/** Hora Bistrain: 3000 segundos cada una. */
const horaB=(x=new Date,s)=>{const t=x.getHours()*3600+x.getMinutes()*60+x.getSeconds();return 'B '+Math.floor(t/3000)+':'+z2(Math.floor(t%3000/60))+(s?':'+z2(t%60):'')};
const dur=s=>{s=Math.max(0,Math.floor(s));const a=Math.floor(s/3600);return (a?a+':'+z2(Math.floor(s%3600/60)):Math.floor(s/60))+':'+z2(s%60)};
const tam=n=>n<1e3?n+' B':n<1e6?Math.round(n/1e3)+' KB':n<1e9?(n/1e6).toFixed(1)+' MB':(n/1e9).toFixed(1)+' GB';
const hace=t=>{const s=(Date.now()-t)/1000,x=new Date(t);if(s<60)return 'ahora';if(s<3600)return 'hace '+Math.floor(s/60)+' min';const h0=new Date;h0.setHours(0,0,0,0);if(t>=h0)return 'hoy, '+hm(x);if(t>=h0-864e5)return 'ayer, '+hm(x);return x.getDate()+' '+MESES[x.getMonth()].slice(0,3)+(x.getFullYear()!=h0.getFullYear()?' '+x.getFullYear():'')};
const plano=s=>String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const nid=()=>Date.now().toString(36)+Math.random().toString(36).slice(2,7);
const porGuardar=new Set;const espera=(ms,f)=>{let t,u=[];const g=(...a)=>{clearTimeout(t);u=a;porGuardar.add(g);t=setTimeout(()=>{t=0;porGuardar.delete(g);f(...a)},ms)};g.ya=()=>{if(t){clearTimeout(t);t=0;porGuardar.delete(g);f(...u)}};return g};
/** Al salir de la app no se queda nada sin guardar. */
const guardaTodo=()=>{for(const g of [...porGuardar])try{g.ya()}catch(e){console.error(e)}};
const duerme=ms=>new Promise(z=>setTimeout(z,ms));
const a64=async b=>{const f=new FileReader;return new Promise(z=>{f.onload=()=>z(f.result.split(',')[1]||'');f.readAsDataURL(b)})};
const de64=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
const escH=s=>String(s).replace(/[&<>"']/g,x=>'&#'+x.charCodeAt(0)+';');
const carga=u=>carga[u]??=new Promise((z,x)=>{const s=h('script',{src:u});s.onload=z;s.onerror=()=>x(new Error('No se pudo cargar '+u));document.head.append(s)});
const copia=t=>{Nat.copia(String(t));aviso('Copiado')};
/** Mantiene una vista nativa (página, video, juego, cámara) justo encima de este hueco. */
function hueco(e,que,a={}){let v='',fin=false;const pone=()=>{if(fin||!e.isConnected)return;const q=e.getBoundingClientRect(),tapa=hojas.length||!e.offsetParent||e.closest('.app').hidden,x=tapa?'0,0,0,0':[q.left,q.top,q.width,q.height].map(n=>Math.round(n*devicePixelRatio)).join();if(x!=v){v=x;if(a.detras)document.documentElement.classList.toggle('claro',x!='0,0,0,0'||!!hojas.length&&!!e.offsetParent);N('hueco',{que,caja:a.detras&&hojas.length&&e.offsetParent?[q.left,q.top,q.width,q.height].map(n=>Math.round(n*devicePixelRatio)).join():x,...a})}};const t=setInterval(pone,120),ro=new ResizeObserver(pone);ro.observe(e);requestAnimationFrame(pone);return()=>{fin=true;ro.disconnect();clearInterval(t);if(a.detras)document.documentElement.classList.remove('claro');N('hueco',{que,caja:'',...a})}}
// ---- apps
const APPS={},abiertas=new Map();let cual=null;
const CATS=['Escribir y organizar','Fotos, video y dibujo','Música','Internet y más'];
function app(id,o){APPS[id]={id,i:id,...o}}
function abre(id,a){
  const o=APPS[id];if(!o)return;
  if(o.fuera)return o.fuera(a);
  let x=abiertas.get(id);
  if(!x){const e=h('div.app',{'data-app':id});$('#pila').append(e);x={id,e,t:Date.now()};abiertas.set(id,x);
    try{x.m=o.abre(e,a)||{}}catch(er){abiertas.delete(id);e.remove();return mal(er)}}
  else if(a!=null&&x.m.recibe)x.m.recibe(a);
  muestra(id);if(!o.base){const u=D.lee('usadas',{});u[id]=(u[id]||0)+1;D.pon('usadas',u)}return x.m}
function muestra(id){const de=cual&&abiertas.get(cual);if(de&&cual!=id){de.m.sale&&de.m.sale()}
  for(const x of abiertas.values())x.e.hidden=x.id!=id;cual=id;const x=abiertas.get(id);x.t=Date.now();x.m.entra&&x.m.entra();
  const o=APPS[id];if(o.base)vuelve=id;Nat.pantalla(JSON.stringify({giro:o.giro||'',llena:!!o.llena,viva:!!o.viva}));
  $('#barra').hidden=!o.base;$$('#barra button,#lado>button').forEach(b=>b.classList.toggle('on',b.dataset.a==(o.base?id:b.closest('#lado')?id:'')))}
function cierra(id){const x=abiertas.get(id);if(!x)return;if(x.m.sale&&cual==id)x.m.sale();x.m.cierra&&x.m.cierra();x.e.remove();abiertas.delete(id);if(cual==id){cual=null;abre('inicio')}}
/** Botón atrás: hoja, pantalla interior de la app, Inicio y fuera. */
window.atras=function(){if(hojas.length){hojas.at(-1).cierra();return true}const x=abiertas.get(cual);if(x&&x.m.atras&&x.m.atras())return true;if(cual!='inicio'){abre(APPS[cual].base?'inicio':vuelve);return true}return false};
let vuelve='inicio';
/** Lo último en lo que se trabajó, para «Seguir donde te quedaste». */
function reciente(a,clave,n,args,donde='tel'){const l=D.lee('recientes',[]).filter(x=>x.a!=a||x.k!=clave);l.unshift({a,k:clave,n,args,t:Date.now(),donde});D.pon('recientes',l.slice(0,30))}
const olvida=(a,clave)=>D.pon('recientes',D.lee('recientes',[]).filter(x=>x.a!=a||x.k!=clave));
// ---- ajustes y temas
const AJ={tema:'hacker',fav:['editor','musica','galeria','reloj','navegador','pachiband','camara','paint'],ciudad:{nombre:'Ciudad de México',lat:19.4285,lon:-99.1277,tz:'America/Mexico_City'},...D.lee('ajustes',{})};
const ajusta=(k,v)=>{AJ[k]=v;D.pon('ajustes',AJ)};
const TEMAS={hacker:'Hacker',ambar:'Ámbar',dos:'DOS',red:'Red',candy:'Candy',gold:'Gold',lime:'Lime',cyan:'Cyan'};
function tema(t){document.documentElement.dataset.tema=t;const s=getComputedStyle(document.documentElement),o={};for(const k of 'bg pan up up2 line hair ac on ink dim alt warm onw danger'.split(' '))o[k]=s.getPropertyValue('--'+k).trim();Nat.tema(JSON.stringify(o));window.COL=o;evento('tema',t)}

/** Centra un elemento en su tira sin mover la página. */
const centra=e=>{const q=e&&e.parentNode;if(q)q.scrollLeft=e.offsetLeft-q.offsetLeft-(q.clientWidth-e.offsetWidth)/2};
