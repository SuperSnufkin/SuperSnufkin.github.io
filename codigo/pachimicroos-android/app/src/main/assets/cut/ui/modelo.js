'use strict';
/* Datos del proyecto y operaciones de edición. Tiempos en milisegundos. */
let P=null,_id=0;
const nid=()=>Date.now().toString(36)+(_id++).toString(36),cl=o=>JSON.parse(JSON.stringify(o)),lim=(v,a,b)=>Math.max(a,Math.min(b,v));
const durC=c=>(c.out-c.in)/(c.speed||1);
const LISTAS={clip:'clips',over:'over',text:'texts',fx:'fx',audio:'audio'};
function nuevoP(asp,n){return{v:1,id:nid(),name:n||'Sin título',aspect:asp,res:1080,fps:30,bg:'#000000',link:true,clips:[],over:[],texts:[],fx:[],audio:[],subs:null,tr:{},media:{},dur:0}}
/** Inicio de cada clip principal; igual que en Proyecto.kt. */
function inicios(p=P){const r=[];let t=0;p.clips.forEach((c,i)=>{const a=p.clips[i-1];if(a&&a.tr&&a.tr.t>0)t-=Math.min(a.tr.d,durC(a)/2,durC(c)/2);r.push(t);t+=durC(c)});r.fin=t;return r}
function total(p=P){let t=inicios(p).fin;for(const o of p.over)t=Math.max(t,o.start+durC(o));if(!p.clips.length)for(const o of p.audio)t=Math.max(t,o.start+durC(o));return t}
const lista=k=>k=='sub'?(P.subs?P.subs.items:[]):P[LISTAS[k]];
const busca=s=>s&&lista(s.k).find(x=>x.id==s.id);
const conSrc=k=>k=='clip'||k=='over'||k=='audio';
const largo=(k,o)=>conSrc(k)?durC(o):o.end-o.start;
const inicio=(k,o)=>k=='clip'?inicios()[P.clips.indexOf(o)]:o.start;
function clipEn(t){const s=inicios();for(let i=P.clips.length-1;i>=0;i--)if(t>=s[i]-.5&&t<=s[i]+durC(P.clips[i])+.5)return i;return -1}
function mueveInicio(k,o,t){const d=o.end-o.start;o.start=Math.round(t);if(!conSrc(k))o.end=o.start+d}
/** Hace una edición de la pista principal y deja lo demás pegado al mismo momento de cada clip. */
function conAncla(fn,deja){
  if(P.link===false){fn();return}
  const s=inicios(),an=[];
  const pon=(k,o)=>{const i=clipEn(o.start);if(i<0)return;const c=P.clips[i];an.push({k,o,id:c.id,src:c.src,img:c.kind=='image',f:c.in+(o.start-s[i])*(c.speed||1),sig:P.clips.slice(i+1).map(x=>x.id)})};
  for(const k of['text','fx','over'])lista(k).forEach(o=>pon(k,o));lista('sub').forEach(o=>pon('sub',o));P.audio.filter(o=>o.voz).forEach(o=>pon('audio',o));
  fn();
  const n=inicios(),cab=(c,a)=>a.f>=c.in-1&&a.f<=c.out+1;
  for(const a of an){
    let i=P.clips.findIndex(c=>c.id==a.id&&cab(c,a));if(i<0)i=P.clips.findIndex(c=>c.src==a.src&&cab(c,a)&&c.de==a.id);
    if(i>=0){const c=P.clips[i];mueveInicio(a.k,a.o,n[i]+(a.f-c.in)/(c.speed||1));continue}
    if(a.k=='sub'&&deja)continue;if(a.k=='sub'){P.subs.items=P.subs.items.filter(x=>x!==a.o);continue}
    i=P.clips.findIndex(c=>c.id==a.id);
    if(i>=0){const c=P.clips[i];mueveInicio(a.k,a.o,a.f<c.in?n[i]:Math.max(n[i],n[i]+durC(c)-largo(a.k,a.o)));continue}
    const q=a.sig.map(x=>P.clips.findIndex(c=>c.id==x)).find(x=>x>=0);mueveInicio(a.k,a.o,q!=null?n[q]:Math.max(0,n.fin-largo(a.k,a.o)));
  }
}
function parte(k,o,t){ // corta el elemento en el tiempo t de la línea; devuelve la segunda mitad
  const s=inicio(k,o),d=t-s;if(d<60||d>largo(k,o)-60)return null;
  const b=cl(o);b.id=nid();
  if(conSrc(k)){
    const f=o.in+d*(o.speed||1);b.in=f;o.out=f;b.de=o.id;
    if(o.keys&&o.keys.length){const m=poseEn(o,d);b.keys=[{t:0,...m},...o.keys.filter(q=>q.t>d).map(q=>({...q,t:q.t-d}))];o.keys=[...o.keys.filter(q=>q.t<d),{t:d,...m}]}
    if(o.vk&&o.vk.length){const v=volEn(o,d);b.vk=[{t:0,v},...o.vk.filter(q=>q.t>d).map(q=>({t:q.t-d,v:q.v}))];o.vk=[...o.vk.filter(q=>q.t<d),{t:d,v}]}
    o.fout=0;b.fin=0;o.fo=0;b.fi=0;
  }
  if(k=='clip'){delete o.tr;P.clips.splice(P.clips.indexOf(o)+1,0,b)}
  else{if(k!='over'&&k!='audio'){o.end=t}if(k=='text'){b.ai=0;o.ao=0}b.start=t;const l=lista(k);
    if(k=='sub'){const w=o.text.split(' '),n=Math.max(1,Math.round(w.length*d/(b.end-s)));o.text=w.slice(0,n).join(' ');b.text=w.slice(n).join(' ')||'…';const e=(o.en||'').split(' '),m=Math.max(1,Math.round(e.length*d/(b.end-s)));o.en=e.slice(0,m).join(' ');b.en=e.slice(m).join(' ')}
    l.splice(l.indexOf(o)+1,0,b)}
  return b}
function poseEn(c,d){const k=c.keys||[],q=x=>({s:x.s,x:x.x,y:x.y,r:x.r,o:x.o});if(!k.length)return{s:c.s??1,x:c.x||0,y:c.y||0,r:c.r||0,o:c.o??1};if(d<=k[0].t)return q(k[0]);for(let i=1;i<k.length;i++)if(d<k[i].t){const a=k[i-1],b=k[i];let z=(d-a.t)/Math.max(1,b.t-a.t);z=z*z*(3-2*z);const r={};for(const n of['s','x','y','r','o'])r[n]=a[n]+(b[n]-a[n])*z;return r}return q(k[k.length-1])}
function volEn(c,d){const k=c.vk||[];if(!k.length)return 100;if(d<=k[0].t)return k[0].v;for(let i=1;i<k.length;i++)if(d<k[i].t){const a=k[i-1],b=k[i];return a.v+(b.v-a.v)*(d-a.t)/Math.max(1,b.t-a.t)}return k[k.length-1].v}
function carril(k,s,d,no){ // primer carril libre
  for(let n=0;;n++)if(!lista(k).some(o=>o!==no&&(o.lane||0)==n&&s<o.start+largo(k,o)-1&&s+d>o.start+1))return n}
function quita(k,o){if(k=='clip')conAncla(()=>{const i=P.clips.indexOf(o);P.clips.splice(i,1);if(i>0&&i==P.clips.length)delete P.clips[i-1].tr});else if(k=='sub')P.subs.items=P.subs.items.filter(x=>x!==o);else P[LISTAS[k]]=lista(k).filter(x=>x!==o)}
function clipDe(m){return{id:nid(),src:m.src,kind:m.kind,name:m.name,in:0,out:m.kind=='image'?3000:m.dur,speed:1,vol:100,fit:m.w&&m.h&&(m.w>m.h)!=esAncho()?'blur':'fit'}}
const esAncho=()=>{const[a,b]=P.aspect.split(':').map(Number);return a>=b};
const fmt=(t,f)=>{t=Math.max(0,t);const m=Math.floor(t/60000),s=Math.floor(t/1000)%60;return m+':'+String(s).padStart(2,'0')+(f===0?'':'.'+Math.floor(t%1000/100))};
function srtDe(en){const h=t=>{t=Math.round(t);return[t/3600000,t/60000%60,t/1000%60].map(v=>String(Math.floor(v)).padStart(2,'0')).join(':')+','+String(t%1000).padStart(3,'0')};return P.subs.items.slice().sort((a,b)=>a.start-b.start).map((o,i)=>`${i+1}\n${h(o.start)} --> ${h(o.end)}\n${en?o.en||o.text:o.text}\n`).join('\n')}
