// Barra de abajo, menú lateral en tableta y primera pantalla.
for(const k of ['inicio','apps','buscar','abiertas','puente'])$('#barra').append(h('button',{type:'button','data-a':k,onclick:()=>abre(k)},ic(icA(k),21),APPS[k].n));
$('#lado').append(h('div.r',{style:'padding:4px 8px 12px'},h('img',{src:'logo.svg',width:36,height:36,alt:''}),h('div.c',{style:'gap:1px'},T('PachiMicroOS','gr'),d('v4.0 · Android'))),
  ...['inicio','buscar','editor','codigo','galeria','paint','pachicut','pachiband','musica','navegador','calendario','puente','apps','abiertas','ajustes'].filter(x=>APPS[x]).map(k=>h('button',{type:'button','data-a':k,onclick:()=>abre(k)},ic(icA(k),19),APPS[k].n)));
tema(AJ.tema);abre('inicio');
/** Android llega aquí desde un widget, un aviso o el botón Compartir. */
window.llega=a=>{if(a.comparte)compartido(a.comparte);else if(a.app)abre(a.app,a.args)};
Nat.listo();
