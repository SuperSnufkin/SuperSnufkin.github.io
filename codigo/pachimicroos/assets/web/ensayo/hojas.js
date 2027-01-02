'use strict';
/* ---------- hojas ---------- */
const dlg=$('#dlg');function sheet(title,...k){dlg.classList.toggle('wide',title==='Elige un instrumento'||title==='Bucles');$('#dlgHead h2').textContent=title;const b=$('#dlgBody');b.textContent='';b.append(...k.filter(Boolean));b.scrollTop=0;if(!dlg.open)dlg.showModal()}
$('#dlgX').onclick=()=>dlg.close();dlg.addEventListener('pointerdown',e=>{if(e.target===dlg)dlg.close()});
let prev=null;dlg.addEventListener('close',()=>{if(prev){prev.forEach(x=>x.stop(ctx.currentTime));prev=null}if(S)render()});
const F=(l,...k)=>h('div',{className:'f'},h('span',{},l),h('div',{},...k));
function slide(l,min,max,step,val,fmt,f){const o=h('output',{},fmt(val)),q=v=>`--v:${(v-min)/(max-min)*100}%`;return F(l,h('input',{type:'range',min,max,step,value:val,'aria-label':l,style:q(val),onpointerdown:snap,oninput:e=>{e.target.style=q(+e.target.value);o.textContent=fmt(+e.target.value);f(+e.target.value)}}),o)}
const FAM={keys:'Teclados',mallet:'Láminas',drums:'Percusión',guitar:'Guitarras',bass:'Bajos',orch:'Cuerdas',wind:'Vientos',synth:'Sintetizadores',audio:'Grabar'};
function instGrid(f,cur){const c=h('div',{className:'fams'});for(const k in FAM){const L=Object.entries(INST).filter(([,i])=>i.fam===k);c.append(h('h3',{},FAM[k]),h('div',{className:'gal'},...L.map(([i,x])=>h('button',{className:'card'+(i===cur?' on':''),onclick:()=>f(i)},H_(art(i)),h('span',{},x.n)))))}return c}
function nuevaPista(i){mut(()=>{const t=newTrack(i);S.tracks.push(t);sel=t.id;reg=null});if(view==='edit'||view==='mix')setView('tracks')}
function addSheet(){if(rec)return;sheet('Elige un instrumento',instGrid(i=>{dlg.close();nuevaPista(i)}))}
function trackSheet(t){
  if(rec)return;
  sheet('Ajustes de la pista',F('Nombre',h('input',{value:t.name,maxLength:30,'aria-label':'Nombre',onchange:e=>{snap();t.name=e.target.value.trim()||INST[t.inst].n;changed()}})),
    slide('Volumen',0,1,.01,t.vol,v=>Math.round(v*100)+' %',v=>{t.vol=v;save();syncGraphs()}),h('div',{className:'ks'},...perillas(t,[...(t.inst==='mic'||INST[t.inst].amp?['gan']:[]),'g','m','a','comp','coro','eco','rev','pan'])),
    t.inst==='mic'?F('Efecto de voz',h('select',{'aria-label':'Efecto',onchange:e=>{t.fx=e.target.value;changed()}},...Object.entries(FX).map(([k,n])=>h('option',{value:k,selected:k===t.fx},n)))):null,
    h('div',{className:'btns'},INST[t.inst].amp?B('Amplificador',()=>ampSheet(t),'','ajuste'):null,isAudio(t)?null:B('Cambiar instrumento',()=>cambiaInst(t),'','nota'),h('span',{className:'sp'}),B('Eliminar pista',()=>{dlg.close();quitaPista(t)},'del','basura')));
}
function loopSheet(){
  if(rec)return;
  sheet('Bucles',h('div',{className:'hint'},'Suenan en la tonalidad y al tempo de tu canción. Todos comparten los mismos acordes, así que puedes combinarlos. Clic para oír; + para añadirlo donde está el cursor.'),
    h('div',{className:'grid2'},...LOOPS.map(L=>h('div',{className:'li'},
      h('button',{className:'it',style:`--c:${famC(L.i)}`,onclick:async e=>{const b=e.currentTarget,era=b.classList.contains('on');document.querySelectorAll('.it.on').forEach(x=>x.classList.remove('on'));stop();wake();if(prev)prev.forEach(x=>x.stop(ctx.currentTime));prev=null;if(era)return;b.classList.add('on');
        try{await loadInst(L.i)}catch(x){return toast('No se pudo cargar el sonido')}if(!b.classList.contains('on')||!dlg.open)return;
        const t={...newTrack(L.i),id:'prev'},G=makeTrack(M,t);setTrack(G,t,{tracks:[]});const t0=ctx.currentTime+.05,N=[];for(let k=0;k<(L.b<16?2:1);k++)for(const n of L.f(S))N.push(playNote(G,n.p,n.v,t0+(n.t+k*L.b)*spb(),n.d*spb()));prev=N}},H_(art(L.i)),h('span',{},L.n,h('small',{},INST[L.i].n))),
      h('button',{className:'b pri ib',title:'Añadir '+L.n,'aria-label':'Añadir '+L.n,onclick:()=>{
        mut(()=>{const at=Math.floor(pos/4+1e-6)*4,len=16;let t=S.tracks.find(t=>t.inst===L.i&&!t.regions.some(r=>r.start<at+len&&r.start+r.len>at));if(!t){t=newTrack(L.i);S.tracks.push(t)}
          const r={id:uid(),name:L.n,start:at,len,clen:L.b,notes:L.f(S)};t.regions.push(r);reg=r.id;sel=t.id});toast(L.n+' añadido')}},ico('mas'))))));
}
function songSheet(){
  if(rec)return;let taps=[];const bpm=h('output',{},S.bpm+' ppm'),rng=h('input',{type:'range',min:40,max:220,step:1,value:S.bpm,'aria-label':'Tempo',style:`--v:${(S.bpm-40)/1.8}%`,onpointerdown:snap,oninput:e=>setBpm(+e.target.value)});
  const setBpm=v=>{v=clamp(Math.round(v),40,220);const k=v/S.bpm;for(const t of S.tracks)for(const r of t.regions)if(r.audio){r.len*=k;r.clen*=k}
    const p=nowBeat(),was=playing;if(was){clearInterval(timer);silence();playing=false;pos=Math.max(0,p)}S.bpm=v;if(was)start(.03);bpm.textContent=v+' ppm';rng.value=v;rng.style.setProperty('--v',(v-40)/1.8+'%');save()};
  const semis=v=>mut(()=>{const d=((v-S.key+18)%12+12)%12-6;S.key=v;for(const t of S.tracks)if(!INST[t.inst].drum)for(const r of t.regions)if(r.notes)for(const n of r.notes)n.p=clamp(n.p+d,24,108)});
  const chk=(l,v,f)=>F(l,h('input',{type:'checkbox',checked:v,'aria-label':l,onchange:e=>f(e.target.checked)}));
  sheet('Ajustes de la canción',F('Nombre',h('input',{value:S.name,maxLength:40,'aria-label':'Nombre',onchange:e=>{snap();S.name=e.target.value.trim()||'Canción nueva';save()}})),
    F('Tempo',rng,bpm,B('Marcar a mano',()=>{const n=performance.now();taps=taps.filter(x=>n-x<2500);if(!taps.length)snap();taps.push(n);if(taps.length>2)setBpm(60000*(taps.length-1)/(n-taps[0]))})),
    F('Tonalidad',h('select',{'aria-label':'Tonalidad',style:'flex:1;width:auto',onchange:e=>{semis(+e.target.value);reschedule()}},...NOTE.map((n,i)=>h('option',{value:i,selected:i===S.key},n))),
      h('select',{'aria-label':'Modo',style:'flex:1;width:auto',onchange:e=>mut(()=>S.minor=e.target.value==='1')},h('option',{value:0,selected:!S.minor},'mayor'),h('option',{value:1,selected:S.minor},'menor'))),
    F('Ajustar al grabar',h('select',{'aria-label':'Ajustar al grabar',onchange:e=>{S.quant=+e.target.value;save()}},...[[0,'No, tal como lo toco'],[.5,'A corcheas (1/8)'],[.25,'A semicorcheas (1/16)'],[1/3,'A tresillos']].map(([v,l])=>h('option',{value:v,selected:Math.abs(v-S.quant)<.01},l)))),
    chk('Cuenta previa',prefs.countin,v=>{prefs.countin=v;savePrefs()}),chk('Metrónomo al grabar',prefs.clickRec!==false,v=>{prefs.clickRec=v;savePrefs()}),
    slide('Retardo del micro',-100,400,5,prefs.lat,v=>v+' ms',v=>{prefs.lat=v;savePrefs()}),
    h('div',{className:'hint'},'Si tus grabaciones suenan tarde respecto a la música, sube el retardo. Vale para las próximas tomas.'),h('div',{className:'btns'},B('Créditos de los sonidos',creditSheet)));
}
function creditSheet(){sheet('Créditos',...[
  ['Piano de cola','Salamander Grand Piano, de Alexander Holm. Licencia CC BY 3.0 (creativecommons.org/licenses/by/3.0).'],['Piano eléctrico','jRhodes3d, de Jeffrey Learman (github.com/sfzinstruments/jlearman.jRhodes3d). Licencia CC BY 4.0 (creativecommons.org/licenses/by/4.0).'],
  ['Batería y percusión','Virtuosity Drums y Versilian Community Sample Library, de Versilian Studios. CC0.'],['Orquesta y vientos','VSCO 2 Community Edition, de Versilian Studios. CC0.'],['Láminas, arpa, saxo, armónica, clavecín, piano vertical, órgano de iglesia y cajón','Versilian Community Sample Library, de Versilian Studios. CC0.'],
  ['Guitarras y bajo','Shinyguitar, Black and Green Guitars y Black and Blue Basses, de Karoryfer Samples. CC0.'],['Guitarra española','Spanish Classical Guitar, de FreePats. CC0.']
  ].map(([a,b])=>h('div',{},h('b',{},a),h('div',{className:'hint'},b))),h('div',{className:'hint'},'Las grabaciones se recortaron, afinaron y comprimieron para esta app.'))}
async function songsSheet(){
  if(rec)return;await saveNow();let L=[];try{L=(await canciones()).sort((a,b)=>b.mod-a.mod)}catch(e){toast('No se pudieron leer las canciones: '+e.message)}
  sheet('Canciones',h('div',{className:'btns'},B('Nueva canción',()=>{load(null).then(()=>setView('tracks'));dlg.close()},'pri','mas'),B('Importar audio',()=>{dlg.close();$('#fEnt').click()},'','entra'),B('Demostración',()=>{dlg.close();saveNow().then(()=>{stop();reg=null;undo=[];redo=[];audio.clear();demo();S.tracks.forEach(t=>loadQ(t.inst));setPos(0);setView('tracks')})},'','nota')),
    L.length?null:h('div',{className:'hint'},'Aquí aparecen tus canciones. Se guardan solas mientras trabajas.'),
    ...L.map(s=>h('div',{className:'li'},h('button',{className:'it'+(s.id===S.id?' on':''),onclick:async()=>{if(s.id!==S.id)await load(s.id);dlg.close()}},h('span',{},s.name,h('small',{},`${s.tracks.length} pistas · ${mmss(songEnd(s)*60/s.bpm)} · ${new Date(s.mod).toLocaleDateString('es',{day:'numeric',month:'short',year:'numeric'})}`))),
      Ib('copia','Duplicar',async()=>{const c={...JSON.parse(JSON.stringify(s)),id:uid(),name:s.name+' (copia)',mod:Date.now()};await api('PUT','cancion/'+c.id,JSON.stringify(c));songsSheet()}),
      Ib('basura','Eliminar',()=>sheet('¿Eliminar «'+s.name+'»?',h('div',{},'Se borra la canción de tu computadora. No se puede deshacer.'),h('div',{className:'btns fin'},B('Conservar',songsSheet),B('Eliminar',async()=>{
          if(s.id===S.id){clearTimeout(saveT);sucia=false;await load(null)}await api('DELETE','cancion/'+s.id);songsSheet()},'del','basura')))))));
}
const mmss=s=>`${Math.floor(s/60)}:${String(Math.floor(s%60)).padStart(2,'0')}`;
/* ---------- exportar ---------- */
function exporta(){
  if(rec)stop();if(!songEnd(S))return toast('La canción está vacía');stop();let fo=prefs.forma||'mp3';const nom=h('input',{value:S.name,maxLength:60,'aria-label':'Nombre'});
  const di_={wav:'Sin pérdida, para seguir trabajando',mp3:'Se abre en cualquier parte',flac:'Sin pérdida y pesa la mitad que WAV',ogg:'Libre, ligero y de buena calidad',mid:'Sólo las notas, para otro programa'},ex=h('div',{className:'hint'});
  const se=()=>{const s=Seg([['mp3','MP3'],['wav','WAV'],['flac','FLAC'],['ogg','OGG'],['mid','MIDI']],fo,f=>{fo=f;const n=se();s.replaceWith(n)});ex.textContent=di_[fo];return s};
  sheet('Exportar la canción',F('Nombre',nom),F('Formato',se()),ex,h('div',{className:'hint'},'Duración: '+mmss(songEnd(S)*spb())+'. Se guarda en tu carpeta de Música, en PachiBand.'),h('div',{className:'btns fin'},B('Exportar',()=>{prefs.forma=fo;savePrefs();exportaYa(nom.value.trim()||S.name,fo)},'pri','baja')));
}
async function exportaYa(nombre,fo){
  const ba=h('i'),tx=h('div',{},'Mezclando la canción…');sheet('Exportar la canción',tx,h('div',{className:'prog'},ba));
  try{const d=fo==='mid'?aMidi(S):toWav(await renderSong(S,audio,v=>ba.style.width=v*92+'%'));ba.style.width='96%';const r=await(await api('POST',`exporta/${fo}/${encodeURIComponent(nombre)}`,d)).text();
    sheet('Canción exportada',h('div',{className:'ruta'},r),h('div',{className:'btns fin'},B('Mostrar en Archivos',()=>{dlg.close();di('muestra',r)},'','carpeta'),fo==='mid'?null:B('Oír en Música',()=>{dlg.close();di('oye',r)},'pri','nota')))
  }catch(e){sheet('No se pudo exportar',h('div',{},e.message))}
}
/* archivo MIDI estándar: una pista por instrumento */
const GM={piano:0,epiano:4,upright:1,organ:16,pipe:19,harpsi:6,vibes:11,marimba:12,xylo:13,glock:9,kalimba:108,bells:14,aguitar:25,nylon:24,cguitar:27,eguitar:30,bass:33,cbass:32,sbass:38,strings:48,violin:40,pizz:45,harp:46,sax:66,trumpet:56,trombone:57,horn:60,clarinet:71,oboe:68,bassoon:70,flute:73,recorder:74,harmonica:22,lead:81,pad:89};
function aMidi(s){
  const vl=n=>{const b=[n&127];while(n>>=7)b.unshift(n&127|128);return b},tx=t=>[...new TextEncoder().encode(t)],b4=n=>[n>>>24,n>>16&255,n>>8&255,n&255],trk=E=>{E.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);let u=0;const d=[];for(const[t,,m]of E){d.push(...vl(t-u),...m);u=t}d.push(0,255,47,0);return[...tx('MTrk'),...b4(d.length),...d]};
  const us=Math.round(6e7/s.bpm),n0=tx(s.name),T=[trk([[0,0,[255,3,...vl(n0.length),...n0]],[0,0,[255,81,3,us>>16&255,us>>8&255,us&255]],[0,0,[255,88,4,4,2,24,8]]])];let ch=0;
  for(const t of s.tracks){if(isAudio(t))continue;const dr=INST[t.inst].drum,c=dr?9:ch===9?++ch:ch;if(!dr)ch=(ch+1)%16;const nm=tx(t.name),E=[[0,0,[255,3,...vl(nm.length),...nm]],[0,0,[176|c,7,Math.round(t.vol*127)]]];if(!dr)E.push([0,0,[192|c,GM[t.inst]||0]]);
    for(const r of t.regions)for(let k=0;k*r.clen<r.len;k++)for(const n of r.notes){const x=k*r.clen+n.t;if(n.t>=r.clen||x>=r.len)continue;const a=Math.round((r.start+x)*480),z=Math.max(a+10,Math.round((r.start+Math.min(r.len,x+(dr?.25:n.d)))*480));E.push([a,2,[144|c,n.p,Math.round(clamp(n.v,.01,1)*127)]],[z,1,[128|c,n.p,0]])}T.push(trk(E))}
  return new Uint8Array([...tx('MThd'),0,0,0,6,0,1,0,T.length,1,224,...T.flat()]).buffer;
}
