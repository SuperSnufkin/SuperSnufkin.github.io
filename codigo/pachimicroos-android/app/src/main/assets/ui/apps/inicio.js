// Inicio, Apps, Buscar en todo, Abiertas y Ajustes.
const ICN={galeria:'img'};
const icA=id=>APPS[id]?.ic||ICN[id]||id;
const cel=(id,gde)=>h('button.ap'+(gde?'.gde':''),{type:'button',onclick:()=>abre(id)},ic(icA(id),gde?25:23),APPS[id].n);
const ORDEN=[['haiku','editor','codigo','calendario','pomodoro','calculadora','ahora','reloj','escanear','dictar'],['camara','galeria','darkroom','watermark','paint','pachicut','video','lector'],['musica','pachiband','grabadora','radio'],['navegador','mastodon','rss','traductor','clima','juegos','mando','archivos','contrasenas','terminal','co2','widget']];
const abreRec=x=>x.que=='puente'?abre('puente'):abre(x.a,x.args);

app('inicio',{n:'Inicio',base:1,abre(e){
  const hora=h('b',{style:'font-size:36px;font-weight:800;line-height:1.1'}),hb=h('b.al',{style:'font-size:16px'}),fe=d(''),cl=d(''),seguir=h('div'),favs=h('div.g4'),suena=h('div.p',{style:'padding:10px 12px'}),fotos=h('div.g3');
  const pinta=()=>{const x=new Date;hora.textContent=hm(x);hb.textContent=horaB(x);fe.textContent=May(fecha(x))};
  const clima=()=>{const k=D.lee('clima_ahora');cl.textContent=k&&Date.now()-k.t<108e5?Math.round(k.temp)+'° '+k.txt.toLowerCase():AJ.ciudad.nombre};
  const lista=()=>{const l=D.lee('recientes',[]).filter(x=>APPS[x.a]).slice(0,3);limpia(seguir,l.length?pl(l.map(x=>fila(icA(x.a),x.n,(x.donde=='compu'?'En la computadora, ':'')+hace(x.t),ic(x.donde=='compu'?'compu':'tel',18,x.donde=='compu'?'al':'d'),()=>abreRec(x)))):pl(fila('haiku','Escribe un haikú','Lo que dejes a medias aparece aquí',ic('der',18,'d'),()=>abre('haiku'))))};
  const apps=()=>limpia(favs,AJ.fav.filter(x=>APPS[x]).map(x=>cel(x,1)));
  const son=s=>{s=s||Suena;if(!s||!s.titulo){const u=D.lee('ultima_musica');limpia(suena,h('div.r',{onclick:()=>abre('musica')},h('div.mini',ic('musica',22)),h('div.c.f',{style:'gap:2px'},T(u?u.t:'Música',"e"),d(u?u.ar||'La última que oíste':'Elige una canción','e')),ib('play','Reproducir',ev=>{ev.stopPropagation();u?abre('musica').sigue():abre('musica')},'pri')));return}
    limpia(suena,h('div.r',{onclick:()=>abre(s.que=='radio'?'radio':'musica')},mini(s.arte,s.que=='radio'?'radio':'musica'),h('div.c.f',{style:'gap:2px'},T(s.titulo,'e'),d(s.artista||'','e')),ib(s.toca?'pausa':'play',s.toca?'Pausa':'Seguir',ev=>{ev.stopPropagation();N('suena_pausa')},'pri')))};
  e.append(h('header.cab.raiz',h('img',{src:'logo.svg',width:36,height:36,alt:''}),h('div.c.f',{style:'gap:1px;padding-left:8px'},T('PachiMicroOS','gr'),d('v4.0 · Android')),ib('luna','Mesa de noche',()=>abre('mesa')),ib('tema','Cambiar tema',()=>eligeTema()),ib('ajustes','Ajustes',()=>abre('ajustes'))),
    cu(h('div.p.c',{style:'gap:10px'},h('div.solo-alto',{style:'height:116px;overflow:hidden;display:flex;justify-content:center'},h('pre.pachi',{'aria-hidden':'true'},PACHI)),h('div.r',h('div.c',{style:'gap:0'},hora,fe),h('button.c.fi',{style:'gap:2px;text-align:right;align-items:flex-end',onclick:()=>abre('clima')},hb,cl))),
      h('div.ancho',sec('Seguir donde te quedaste',seguir),h('section.c',h('div.r',h('h2.h.f','Tus apps'),h('button.ac',{style:'min-height:32px;padding:0 4px',onclick:eligeFavs},'Cambiar')),favs)),suena));
  const eligeFavs0=()=>apps();oye('fav',eligeFavs0);
  pinta();let t=setInterval(pinta,1000);oye('suena',son);oye('sinc',lista);oye('clima',clima);
  refrescaClima();
  return{entra(){clearInterval(t);t=setInterval(pinta,1000);pinta();lista();apps();son();clima();if(Date.now()-(D.lee('clima_ahora')?.t||0)>18e5)refrescaClima()},sale(){clearInterval(t)}}}});
let Suena=null;oye('suena',s=>Suena=s);
const mini=(src,i)=>src?h('img.mini',{src,alt:'',loading:'lazy',onerror(){this.replaceWith(h('div.mini',ic(i,22)))}}):h('div.mini',ic(i,22));
async function refrescaClima(){try{const c=AJ.ciudad,x=await redJ(`https://api.open-meteo.com/v1/forecast?latitude=${c.lat}&longitude=${c.lon}&timezone=${encodeURIComponent(c.tz||'auto')}&current=temperature_2m,weather_code,is_day&daily=temperature_2m_max,temperature_2m_min,sunrise,sunset&forecast_days=2`);
  D.pon('clima_ahora',{t:Date.now(),temp:x.current.temperature_2m,cod:x.current.weather_code,txt:(WMO[x.current.weather_code]||['—'])[0],ciudad:c.nombre,max:x.daily.temperature_2m_max[0],min:x.daily.temperature_2m_min[0],sale:x.daily.sunrise,pone:x.daily.sunset});evento('clima');Nat.widgets()}catch(e){}}
function eligeTema(){const m=hoja('Tema',h('div.g2',Object.entries(TEMAS).map(([k,n])=>h('button.b'+(k==AJ.tema?'.on':''),{'data-tema':k,style:'background:var(--pan);color:var(--ink);box-shadow:inset 0 0 0 '+(k==AJ.tema?3:1)+'px var(--ac);justify-content:flex-start;min-height:54px',onclick(){ajusta('tema',k);tema(k);m.cierra()}},h('span',{style:'width:18px;height:18px;border-radius:50%;background:var(--ac)'}),n))))}
function eligeFavs(){const m=hoja('Tus apps',d('Toca las que quieras tener en Inicio. Hasta 12.'),h('div.g4.fijo',ORDEN.flat().filter(x=>APPS[x]).map(x=>{const b=cel(x);const z=()=>{b.style.boxShadow=AJ.fav.includes(x)?'inset 0 0 0 2px var(--ac)':''};b.onclick=()=>{const f=AJ.fav.includes(x)?AJ.fav.filter(y=>y!=x):AJ.fav.length<12?[...AJ.fav,x]:AJ.fav;ajusta('fav',f);z();evento('fav')};z();return b})),btn('Listo',null,()=>m.cierra(),'pri'))}

app('apps',{n:'Apps',ic:'cuad',base:1,abre(e){
  const cu0=cu();const pinta=()=>{const l=D.lee('apps_lista',false);limpia(cu0,ORDEN.map((ids,k)=>{ids=ids.filter(x=>APPS[x]);return l?sec(CATS[k],pl(ids.map(x=>fila(icA(x),APPS[x].n,APPS[x].d,null,()=>abre(x))))):h('div.p',{style:'padding:10px 6px 6px'},h('h2.h',{style:'padding:2px 8px 4px'},CATS[k]),h('div.g4',{style:'gap:2px'},ids.map(x=>cel(x))))}))};
  e.append(h('header.cab.raiz',h('h1',h('i','~/'),'apps'),ib('lista','Cambiar entre cuadrícula y lista',()=>{D.pon('apps_lista',!D.lee('apps_lista',false));pinta()})),cu0);pinta()}});

app('buscar',{n:'Buscar',ic:'buscar',base:1,abre(e){
  const res=cu(),q=inp('Apps, textos, fotos, canciones…',{i:'buscar',f:()=>busca(),ok:()=>busca.ya(),der:ib('x','Borrar',()=>{q.e.value='';pinta('');q.e.focus()},'',18)});q.style.minHeight='52px';
  let vez=0;const grupo=(t,l)=>l.length?sec(t,pl(l)):null;
  async function pinta(t){const v=++vez,k=plano(t).trim();
    if(!k){const b=D.lee('busquedas',[]);limpia(res,b.length?sec('Lo último que buscaste',pl(b.map(x=>fila('reloj',x,null,null,()=>{q.e.value=x;pinta(x)})))):vacio('buscar','Busca en todo PachiMicroOS y también en tu computadora, si está unida.'));return}
    const va=s=>k.split(/\s+/).every(w=>plano(s).includes(w));
    const apps=Object.values(APPS).filter(a=>!a.base&&va(a.n+' '+(a.d||''))&&!a.oculta).slice(0,6).map(a=>fila(icA(a.id),a.n,a.d,null,()=>abre(a.id)));
    const gs=[grupo('Apps',apps)];
    const zonas=await Promise.all(Object.values(APPS).filter(a=>a.busca).map(async a=>{try{return[a,await a.busca(va,k)]}catch(x){return[a,[]]}}));if(v!=vez)return;
    for(const[a,l]of zonas)if(l.length)gs.push(a.id=='galeria'?sec('Fotos',h('div.g4.fijo',l.slice(0,8).map(x=>h('button',{onclick:x.f,style:'height:84px;border-radius:8px;overflow:hidden'},h('img',{src:x.src,alt:x.a,style:'width:100%;height:100%;object-fit:cover'}))))):grupo(a.grupo||a.n,l.slice(0,6).map(x=>fila(x.i||icA(a.id),x.a,x.b,x.der,()=>{guardaB(t);x.f()}))));
    const compu=h('div');gs.push(compu);
    gs.push(pl(fila('navegador','Buscar «'+t.trim()+'» en la web',null,null,()=>{guardaB(t);abre('navegador',{busca:t.trim()})})));
    limpia(res,gs);
    try{const l=await N('puente_busca',{q:t.trim()});if(v==vez&&l.length)compu.append(sec('En tu computadora',pl(l.slice(0,12).map(x=>fila(x.i||'archivos',x.n,x.d,btn('Traer',null,async()=>{aviso('Trayendo '+x.n+'…');await N('puente_trae',{id:x.id,n:x.n});aviso('Está en Descargas','Abrir',()=>N('abre_bajada',{n:x.n}))},'out ch'))))))}catch(x){}}
  const guardaB=t=>{const b=[t.trim(),...D.lee('busquedas',[]).filter(x=>x!=t.trim())].slice(0,8);D.pon('busquedas',b)};
  const busca=espera(180,()=>pinta(q.e.value));
  e.append(h('div',{style:'padding:16px 16px 8px'},q),res);pinta('');
  return{entra(){setTimeout(()=>q.e.focus(),80)},recibe(a){if(a&&a.q){q.e.value=a.q;pinta(a.q)}}}}});

app('abiertas',{n:'Abiertas',ic:'abiertas',base:1,abre(e){const l=cu();
  const pinta=()=>{const a=[...abiertas.values()].filter(x=>!APPS[x.id].base).sort((a,b)=>b.t-a.t);limpia(l,a.length?[pl(a.map(x=>fila(icA(x.id),APPS[x.id].n,x.m.que?.()||'Abierta '+hace(x.t),ib('x','Cerrar',ev=>{ev.stopPropagation();cierra(x.id);pinta()},'',18),()=>abre(x.id)))),btn('Cerrar todas','x',()=>{a.forEach(x=>cierra(x.id));pinta()})]:vacio('abiertas','No hay apps abiertas.',btn('Ver todas las apps','cuad',()=>abre('apps'))))};
  e.append(h('header.cab.raiz',h('h1',h('i','~/'),'abiertas')),l);return{entra:pinta}}});

app('ajustes',{n:'Ajustes',ic:'ajustes',oculta:1,abre(e){const c0=cu();
  const pinta=async()=>{const s=await N('permisos');
    limpia(c0,sec('Aspecto',pl(fila('tema','Tema',TEMAS[AJ.tema],ic('der',18,'d'),()=>eligeTema()),fila('widget','Widgets','Pon PachiMicroOS en tu pantalla de inicio',ic('der',18,'d'),()=>abre('widget')))),
      sec('Lugar',pl(fila('mapa','Ciudad',AJ.ciudad.nombre,ic('der',18,'d'),()=>eligeCiudad(c=>{ajusta('ciudad',c);refrescaClima();pinta()})))),
      sec('Permisos',pl(s.map(x=>fila(x.i,x.n,x.ok?'Listo':x.d,x.ok?ic('ok',18,'ac'):btn('Permitir',null,async()=>{await N('permite',{k:x.k});pinta()},'out ch'))))),
      sec('Acerca de',h('div.p.c',T('PachiMicroOS 4.0 para Android','gr'),d('Software libre, GPL v3. Hecho por Israel G. Bistrain y Pachi.'),d('Sin anuncios, sin rastreo y sin cuenta. Tus cosas se quedan en tu teléfono y, si quieres, en tu computadora.'),h('div.r.w',btn('Blog','casa',()=>abre('navegador',{ir:'https://supersnufkin.github.io/'}),'ch'),btn('Licencias','acerca',async()=>hoja('Licencias',h('p.d',{style:'white-space:pre-wrap;user-select:text'},(await N('recurso',{r:'LICENCIAS.txt'})))),'ch')))))};
  e.append(cab('ajustes'),c0);oye('vuelve',()=>{if(cual=='ajustes')pinta()});return{entra:pinta}}});

/** Busca una ciudad en Open-Meteo. */
function eligeCiudad(f){const l=h('div'),q=inp('Nombre de la ciudad',{i:'buscar',f:()=>b(),ok:()=>b.ya()});const m=hoja('Ciudad',q,l);
  const b=espera(350,async()=>{if(q.e.value.trim().length<2)return;const r=await redJ('https://geocoding-api.open-meteo.com/v1/search?count=8&language=es&name='+encodeURIComponent(q.e.value.trim()));
    limpia(l,(r.results||[]).map(x=>fila('mapa',x.name,[x.admin1,x.country].filter(Boolean).join(', '),null,()=>{m.cierra();f({nombre:x.name,lat:x.latitude,lon:x.longitude,tz:x.timezone,region:x.country})})),r.results?null:d('No encontré esa ciudad.'))});setTimeout(()=>q.e.focus(),60)}
const WMO={0:['Despejado','sol'],1:['Casi despejado','sol'],2:['Parcialmente nublado','clima'],3:['Nublado','nube'],45:['Niebla','nube'],48:['Niebla con escarcha','nube'],51:['Llovizna ligera','gota'],53:['Llovizna','gota'],55:['Llovizna densa','gota'],56:['Llovizna helada','gota'],57:['Llovizna helada','gota'],61:['Lluvia ligera','gota'],63:['Lluvia','gota'],65:['Lluvia fuerte','gota'],66:['Lluvia helada','gota'],67:['Lluvia helada','gota'],71:['Nieve ligera','hielo'],73:['Nieve','hielo'],75:['Nieve fuerte','hielo'],77:['Granos de nieve','hielo'],80:['Chubascos ligeros','gota'],81:['Chubascos','gota'],82:['Chubascos fuertes','gota'],85:['Chubascos de nieve','hielo'],86:['Chubascos de nieve','hielo'],95:['Tormenta','rayo'],96:['Tormenta con granizo','rayo'],99:['Tormenta con granizo','rayo']};
