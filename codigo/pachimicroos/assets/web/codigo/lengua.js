/* Lo que PachiCode sabe de cada lenguaje: colores, completar, símbolos y el puente con los servidores (LSP). */
const $=(s,e=document)=>e.querySelector(s),$$=(s,e=document)=>[...e.querySelectorAll(s)];
const CLAVE=location.hash.slice(1);
async function api(r,d,m='POST'){const x=await fetch('/_/codigo/'+r,{method:m,headers:{'X-Pachi':CLAVE},body:d===undefined?undefined:typeof d==='string'?d:JSON.stringify(d)});const t=await x.text();if(!x.ok)throw Error(t);return t?JSON.parse(t):null}
const di=(q,d=null)=>api('di/'+q,d).catch(()=>{});
let TIPOS={},M,PROV={comp:{},hov:{},sig:{},def:{},sim:{},ref:{},ren:{},fmt:{},acc:{}},LSP={},PHP=null;
const WEB=['html','vue','svelte','php','handlebars','twig'];

/* ---- registro: se recuerda quién ayuda con cada lenguaje para poder pedírselo también dentro de un HTML */
function escucha(){
  for(const[f,k]of Object.entries({registerCompletionItemProvider:'comp',registerHoverProvider:'hov',registerSignatureHelpProvider:'sig',registerDefinitionProvider:'def',registerDocumentSymbolProvider:'sim',registerReferenceProvider:'ref',registerRenameProvider:'ren',registerDocumentFormattingEditProvider:'fmt',registerCodeActionProvider:'acc'})){
    const o=M.languages[f];M.languages[f]=(s,p,...r)=>{for(const l of[s].flat()){const i=typeof l==='string'?l:l.language;(PROV[k][i]=PROV[k][i]||[]).push(p)}if(k==='sim')setTimeout(()=>self.pideSimbolos&&pideSimbolos(),50);return o.call(M.languages,s,p,...r)}}
}
/* ---- qué lenguaje es un archivo */
function lengDe(nom,txt=''){
  const h=txt.slice(0,200).split('\n')[0];let g='',gl=0;
  for(const[i,t]of Object.entries(TIPOS))for(const p of t.p){
    const q=p.slice(1),ok=p.startsWith('*')?nom.endsWith(q)?1:p[1]==='.'&&nom.toLowerCase().endsWith(q.toLowerCase())?.5:0:p.endsWith('*')?nom.startsWith(p.slice(0,-1)):nom===p; // .C es C++ y .c es C
    if(ok&&p.length+ +ok>gl){g=i;gl=p.length+ +ok}}
  if(nom.endsWith('.h')&&/\b(class|namespace|template|public:|std::)\b/.test(txt)===false)g='c';
  if(!g||gl<2||g==='ini'&&h.startsWith('#!')){const m=h.match(/^#!.*?\b(python|node|deno|bash|sh|zsh|dash|perl|ruby|php|lua|Rscript|tclsh|fish)\d*(\.\d+)?\b/);if(m)return{node:'javascript',deno:'typescript',sh:'shell',bash:'shell',zsh:'shell',dash:'shell',fish:'shell',Rscript:'r',tclsh:'tcl'}[m[1]]||m[1];if(/^<\?xml/.test(h))return'xml';if(/^<!doctype html|^<html/i.test(h))return'html'}
  return g||'plaintext'}
const extDe=l=>({html:'.html',markdown:'.md',ini:'.conf',ruby:'.rb',perl:'.pl',yaml:'.yaml',latex:'.tex',asm:'.asm',vb:'.bas',raku:'.raku',r:'.R',erlang:'.erl',fortran:'.f90'})[l]||((TIPOS[l]?.p||[]).find(p=>p.startsWith('*.'))||{makefile:'Makefile',dockerfile:'Dockerfile'}[l]||'*.txt').replace('*','');

/* ---- lenguajes que Monaco no conoce: colores con las palabras de Geany */
function registraLenguajes(){
  const hay=new Set(M.languages.getLanguages().map(x=>x.id));
  for(const[i,t]of Object.entries(TIPOS)){
    if(hay.has(i))continue;
    M.languages.register({id:i,extensions:t.p.filter(p=>p.startsWith('*.')).map(p=>p.slice(1)),aliases:[t.n]});
    if(i==='vue'||i==='svelte'){M.languages.onLanguage(i,async()=>{const h=await cargaHtml();if(h)M.languages.setMonarchTokensProvider(i,{...h.language,tokenPostfix:'.html'});M.languages.setLanguageConfiguration(i,{...(h?.conf||{}),comments:{blockComment:['<!--','-->']}})});continue}
    const c=t.c.trim(),e=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),b=t.b,ci=['fortran','cobol','nsis','cmake','pascal','vhdl','ada','autoit'].includes(i);
    const raiz=[];
    if(b)raiz.push([new RegExp(e(b[0])),'comment','@com']);
    if(c)raiz.push([new RegExp(e(c)+'.*$'),'comment']);
    if(i==='diff')raiz.push([/^\+.*$/,'string'],[/^-.*$/,'invalid'],[/^@@.*$/,'number'],[/^(diff|index|Index).*$/,'keyword']);
    if(i==='makefile')raiz.push([/^[\w.\/%$(){}-]+(?=\s*:(?!=))/,'type'],[/\$[({][^)}]*[)}]|\$[@<^*?]/,'variable'],[/^\s*[\w.-]+(?=\s*[:+?]?=)/,'keyword'],[/^-?(include|ifeq|ifneq|ifdef|ifndef|else|endif|define|endef|export)\b/,'keyword']);
    if(i==='toml'||i==='meson')raiz.push([/^\s*\[\[?[^\]]*\]\]?/,'type'],[/[\w.-]+(?=\s*=)/,'variable']);
    if(i==='latex')raiz.push([/\\[A-Za-z@]+\*?/,'keyword'],[/\$[^$]*\$/,'number']);
    if(i==='bibtex')raiz.push([/@\w+/,'keyword'],[/\w+(?=\s*=)/,'variable']);
    if(i==='asciidoc')raiz.push([/^=+ .*$/,'keyword'],[/\*[^*\n]+\*/,'strong'],[/`[^`]*`/,'string']);
    if(i==='haskell'||i==='caml'||i==='zig'||i==='haxe'||i==='vala'||i==='groovy'||i==='d'||i==='nim')raiz.push([/\b[A-Z]\w*/,'type']);
    if(i==='erlang'||i==='prolog')raiz.push([/\b[A-Z_]\w*/,'variable']);
    raiz.push([/@[\w$]+/,t.k.includes('@import')?{cases:{'@k':'keyword','@default':'annotation'}}:'annotation'],[/#\s*(include|define|ifdef|ifndef|if|endif|else|elif|pragma|undef)\b.*/,'keyword.directive'],
      [/[A-Za-z_$][\w$]*(?=\s*\()/,{cases:{'@k':'keyword','@default':'function'}}],[/[A-Za-z_$.][\w$-]*/,{cases:{'@k':'keyword','@default':''}}],[/\b0[xX][\da-fA-F_]+|\b\d[\d_]*(\.\d+)?([eE][+-]?\d+)?\w*/,'number'],[/"""/,'string','@tres'],[/"/,'string','@dob'],[/[{}()[\]]/,'@brackets']);
    if(!['lisp','vhdl','haskell','matlab','latex','asciidoc','ada'].includes(i))raiz.push([/'([^'\\\n]|\\.)*'/,'string']);else if(i!=='lisp'&&i!=='latex')raiz.push([/'([^'\\\n]|\\.)'/,'string']);
    M.languages.setMonarchTokensProvider(i,{ignoreCase:ci,k:t.k,defaultToken:'',tokenizer:{root:raiz,com:b?[[new RegExp(e(b[1])),'comment','@pop'],[/./,'comment']]:[[/./,'comment','@pop']],dob:[[/[^\\"]+/,'string'],[/\\./,'string.escape'],[/"/,'string','@pop'],[/$/,'string','@pop']],tres:[[/"""/,'string','@pop'],[/./,'string']]}});
    M.languages.setLanguageConfiguration(i,{comments:{...(c?{lineComment:c}:{}),...(b?{blockComment:b}:{})},brackets:[['{','}'],['[',']'],['(',')']],autoClosingPairs:[['{','}'],['[',']'],['(',')'],['"','"'],...(['lisp','vhdl','haskell'].includes(i)?[]:[["'","'"]])].map(([open,close])=>({open,close,notIn:['string','comment']})),surroundingPairs:[['{','}'],['[',']'],['(',')'],['"','"'],["'","'"],['`','`']].map(([open,close])=>({open,close})),
      onEnterRules:/^(haskell|nim|coffeescript)$/.test(i)?[{beforeText:/(:|=|->|\bof|\bdo|\bwhere|\bthen|\belse)\s*$/,action:{indentAction:1}}]:undefined})}
}
const cargaHtml=()=>{const d=M.languages.getLanguages().find(x=>x.id==='html'&&x.loader);return d?d.loader():null};

/* ---- palabras propias del lenguaje (las de Monaco, sin repetir las de Geany) */
const PAL={};
async function palabras(l){
  if(PAL[l])return PAL[l];const s=new Map((TIPOS[l]?.k||[]).map(k=>[k,'k']));PAL[l]=s;
  try{const d=M.languages.getLanguages().find(x=>x.id===l&&x.loader),x=d&&(await d.loader()).language;
    for(const[k,v]of Object.entries(x||{}))if(Array.isArray(v)&&typeof v[0]==='string'&&!/operator|bracket|symbol/i.test(k))for(const w of v)if(/^[\w@#$.-]{2,}$/.test(w)&&!s.has(w))s.set(w,/builtin|function|command/i.test(k)?'f':/type/i.test(k)?'t':'k')}catch{}
  return s}
/* ---- símbolos por forma, para los lenguajes sin servidor */
const SK={f:11,m:5,c:4,s:22,e:9,i:10,v:12,k:13,t:14,n:2,p:6};
const SIMB={
 go:[[/^func\s+(?:\([^)]*\)\s*)?(\w+)/,'f'],[/^type\s+(\w+)\s+struct/,'s'],[/^type\s+(\w+)\s+interface/,'i'],[/^type\s+(\w+)/,'t'],[/^(?:var|const)\s+(\w+)/,'v']],
 rust:[[/^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+|unsafe\s+|const\s+)*fn\s+(\w+)/,'f'],[/^\s*(?:pub\s+)?struct\s+(\w+)/,'s'],[/^\s*(?:pub\s+)?enum\s+(\w+)/,'e'],[/^\s*(?:pub\s+)?trait\s+(\w+)/,'i'],[/^\s*impl(?:<[^>]*>)?\s+(.+?)\s*\{/,'c'],[/^\s*macro_rules!\s*(\w+)/,'f'],[/^\s*(?:pub\s+)?(?:static|const)\s+(\w+)\s*:/,'k'],[/^\s*(?:pub\s+)?mod\s+(\w+)/,'n']],
 ruby:[[/^\s*def\s+([\w.?!=]+)/,'f'],[/^\s*class\s+([\w:]+)/,'c'],[/^\s*module\s+([\w:]+)/,'n']],php:[[/^\s*(?:(?:public|private|protected|static|final|abstract)\s+)*function\s+&?(\w+)/,'f'],[/^\s*(?:final\s+|abstract\s+|readonly\s+)*class\s+(\w+)/,'c'],[/^\s*interface\s+(\w+)/,'i'],[/^\s*trait\s+(\w+)/,'c'],[/^\s*enum\s+(\w+)/,'e'],[/^(\$\w+)\s*=/,'v']],
 lua:[[/^\s*(?:local\s+)?function\s+([\w.:]+)/,'f'],[/^\s*(?:local\s+)?([\w.]+)\s*=\s*function/,'f'],[/^local\s+(\w+)\s*=/,'v']],shell:[[/^\s*(?:function\s+)?([\w-]+)\s*\(\)/,'f'],[/^\s*function\s+([\w-]+)/,'f'],[/^(?:export\s+|readonly\s+)?([A-Z_][A-Z0-9_]*)=/,'v']],
 sql:[[/^\s*create\s+(?:or\s+replace\s+)?(?:temp(?:orary)?\s+)?table\s+(?:if\s+not\s+exists\s+)?([\w."`]+)/i,'s'],[/^\s*create\s+(?:or\s+replace\s+)?(?:view|index|trigger|function|procedure)\s+(?:if\s+not\s+exists\s+)?([\w."`]+)/i,'f']],
 markdown:[[/^(#{1,6})\s+(.+)/,'h']],makefile:[[/^([\w.\/%-]+)\s*:(?!=)/,'f'],[/^([\w.]+)\s*[:?+]?=/,'v']],latex:[[/^\s*\\(?:sub)*section\*?\{([^}]*)/,'t'],[/^\s*\\chapter\*?\{([^}]*)/,'c']],ini:[[/^\s*\[([^\]]+)\]/,'n']],toml:[[/^\s*\[+([^\]]+)\]/,'n']],yaml:[[/^([\w.-]+):/,'p']],
 perl:[[/^\s*sub\s+(\w+)/,'f'],[/^\s*package\s+([\w:]+)/,'n']],r:[[/^\s*([\w.]+)\s*(?:<-|=)\s*function/,'f']],pascal:[[/^\s*(?:procedure|function|constructor|destructor)\s+([\w.]+)/i,'f'],[/^\s*(\w+)\s*=\s*(?:class|record|object)/i,'c']],haskell:[[/^(\w+)\s*::/,'f'],[/^(?:data|newtype|type|class)\s+(\w+)/,'t']],nim:[[/^\s*(?:proc|func|method|iterator|template|macro)\s+(\w+)/,'f']],zig:[[/^\s*(?:pub\s+)?(?:export\s+|inline\s+)?fn\s+(\w+)/,'f'],[/^\s*(?:pub\s+)?const\s+(\w+)\s*=\s*(?:struct|enum|union)/,'s']],elixir:[[/^\s*defp?\s+(\w+[?!]?)/,'f'],[/^\s*defmodule\s+([\w.]+)/,'n']],erlang:[[/^([a-z]\w*)\(.*->/,'f']],julia:[[/^\s*(?:function|macro)\s+([\w.!]+)/,'f'],[/^\s*(?:mutable\s+)?struct\s+(\w+)/,'s']],tcl:[[/^\s*proc\s+(\S+)/,'f']],gdscript:[[/^\s*(?:static\s+)?func\s+(\w+)/,'f'],[/^class(?:_name)?\s+(\w+)/,'c'],[/^(?:@\w+\s+)?var\s+(\w+)/,'v'],[/^signal\s+(\w+)/,'e']],fortran:[[/^\s*(?:\w+\s+)*(?:subroutine|function|program|module)\s+(\w+)/i,'f']],lisp:[[/^\s*\(def\w*\s+([^\s()]+)/,'f']],clojure:[[/^\s*\(def\w*-?\s+([^\s()]+)/,'f']],powershell:[[/^\s*function\s+([\w-]+)/i,'f']],bat:[[/^:(\w+)/,'f']],
};
const C_SIM=[[/^\s*(?:(?:public|private|protected|internal|static|final|abstract|sealed|data|open|export|partial|inner|case|implicit)\s+)*(?:class|object|record)\s+(\w+)/,'c'],[/^\s*(?:(?:public|private|protected|internal|static|export|sealed|fun)\s+)*(?:interface|trait|protocol|mixin)\s+(\w+)/,'i'],[/^\s*(?:(?:public|private|protected|internal|static|export)\s+)*enum\s+(?:class\s+)?(\w+)/,'e'],[/^\s*(?:(?:public|private|internal)\s+)*(?:struct|extension)\s+(\w+)/,'s'],
 [/^\s*(?:(?:public|private|protected|internal|static|final|override|open|suspend|inline|mutating|abstract|class|def|async)\s+)*(?:fun|func|def)\s+(?:<[^>]*>\s*)?(?:[\w<>]+\.)?(\w+)/,'f'],[/^\s*(?!(?:return|new|else|throw|await|case|if|for|while|switch|using)\b)(?:(?:public|private|protected|internal|static|final|override|virtual|abstract|async|synchronized|unsafe|extern|inline|native)\s+)*[\w<>[\],.?&*]+\s+\*?(\w+)\s*\([^;]*$/,'f']];
function simbolos(l,t){
  const R=SIMB[l]||(TIPOS[l]&&/^(java|csharp|kotlin|swift|dart|scala|groovy|vala|d|haxe|actionscript|glsl|typespec|fsharp|systemverilog|sol)$/.test(l)?C_SIM:null),r=[];if(!R)return r;
  const L=t.split('\n');if(L.length>40000)return r;
  L.forEach((x,i)=>{for(const[e,k]of R){const m=x.match(e);if(m){const n=(k==='h'?m[2]:m[1]).trim();if(!n||PAL[l]?.get(n)==='k'&&k==='f')break;const c=Math.max(0,x.indexOf(n));r.push({n,k:k==='h'?'t':k,i,c,s:x.search(/\S/),nivel:k==='h'?m[1].length:0});break}}});
  return r}
function aArbol(l,L,mod){ // la sangría (o los # de Markdown) dice qué va dentro de qué
  const raiz=[],pila=[],tot=mod.getLineCount();
  L.forEach((x,j)=>{const nv=x.nivel||x.s,cont=x.nivel||/[csine]/.test(x.k);while(pila.length&&pila.at(-1).nv>=nv)pila.pop();
    let fin=tot;if(x.nivel){const q=L.slice(j+1).find(y=>y.nivel<=x.nivel);if(q)fin=q.i}else{fin=x.i+1;for(let k=x.i+2;k<=Math.min(tot,x.i+4000);k++){const t=mod.getLineContent(k);if(!t.trim())continue;const g=t.search(/\S/);if(g<x.s||g===x.s&&!/^\s*[{})\]]/.test(t))break;fin=k;if(g===x.s&&/^\s*(}|end\b)/.test(t))break}}
    const o={name:x.n,detail:'',kind:x.k==='f'&&pila.some(p=>p.o.kind===4||p.o.kind===22)?5:SK[x.k],tags:[],range:new M.Range(x.i+1,1,Math.max(x.i+1,fin),mod.getLineMaxColumn(Math.max(x.i+1,Math.min(tot,fin)))),selectionRange:new M.Range(x.i+1,x.c+1,x.i+1,x.c+1+x.n.length),children:[]};
    (pila.length?pila.at(-1).o.children:raiz).push(o);if(cont)pila.push({nv,o})});return raiz}

/* ---- completar en los lenguajes sin servidor */
const VEC={};// palabras y símbolos del resto del proyecto
function vecinos(d){const l=d.leng,k=l+d.ruta.replace(/[^/]*$/,'');if(VEC[k])return VEC[k];VEC[k]={s:new Map,w:new Set};if(!d.real||l==='plaintext')return VEC[k];
  api('vecinos',{ruta:d.ruta,ext:(TIPOS[l]?.p||[]).filter(p=>p.startsWith('*.')).map(p=>p.slice(1))}).then(x=>{for(const[r,t]of Object.entries(x)){for(const s of simbolos(l,t))VEC[k].s.set(s.n,{k:s.k,r,t:t.split('\n')[s.i].trim(),i:s.i,c:s.c});for(const w of t.match(/[A-Za-z_]\w{3,40}/g)||[])if(VEC[k].w.size<8000)VEC[k].w.add(w)}}).catch(()=>{});return VEC[k]}
function enComentario(mod,pos){try{const t=M.editor.tokenize(mod.getLineContent(pos.lineNumber).slice(0,pos.column-1)+'x',mod.getLanguageId())[0];const k=t.at(-1)?.type||'';return/comment/.test(k)?'c':/string/.test(k)?'s':''}catch{return''}}
const rPal=(mod,pos,e=/[\w$]/)=>{const t=mod.getLineContent(pos.lineNumber);let a=pos.column-1,b=a;while(a>0&&e.test(t[a-1]))a--;while(b<t.length&&e.test(t[b]))b++;return{insert:new M.Range(pos.lineNumber,a+1,pos.lineNumber,pos.column),replace:new M.Range(pos.lineNumber,a+1,pos.lineNumber,b+1),w:t.slice(a,pos.column-1),antes:t.slice(0,a)}};
function general(l){
  M.languages.registerCompletionItemProvider(l,{triggerCharacters:l==='php'?['$','>',':']:['.'],async provideCompletionItems(mod,pos){
    const d=self.docDe&&docDe(mod);if(LSP[l]?.vivo&&l!=='php')return;const en=enComentario(mod,pos);if(en==='c'&&l!=='markdown')return;
    const r=rPal(mod,pos,l==='lisp'||l==='clojure'||l==='css'?/[\w$-]/:/[\w$@]/),I=[],v=new Set,K=M.languages.CompletionItemKind,pon=(n,k,det,ins,ord)=>{if(v.has(n))return;v.add(n);I.push({label:det&&det.startsWith('(')?{label:n,detail:det.length>60?det.slice(0,58)+'…)':det}:n,kind:k,insertText:ins||n,insertTextRules:ins?4:0,detail:det&&!det.startsWith('(')?det:undefined,range:r,sortText:ord+n})};
    if(/^\d/.test(r.w)||l==='plaintext'&&r.w.length<4)return;
    const punto=/(\.|->|::)$/.test(r.antes),KI={f:K.Function,m:K.Method,c:K.Class,s:K.Struct,e:K.Enum,i:K.Interface,v:K.Variable,k:K.Constant,t:K.Class,n:K.Module,p:K.Property};
    const fn=n=>mod.getLineContent(pos.lineNumber)[r.replace.endColumn-1]==='('||/^(ruby|lua|shell|haskell|makefile|tcl|powershell|perl|elixir|nim)$/.test(l)?null:n.replace(/\$/g,'\\$')+'($0)';
    const t=mod.getValueLength()<1.5e6?mod.getValue():'';
    for(const s of simbolos(l,t))if(s.i+1!==pos.lineNumber)pon(s.n,KI[s.k],t.split('\n')[s.i].trim().slice(0,90),s.k==='f'?fn(s.n):null,'1');
    const q=d?vecinos(d):{s:new Map,w:new Set};
    for(const[n,s]of q.s)pon(n,KI[s.k],s.r.split('/').pop(),s.k==='f'?fn(n):null,'2');
    if(!punto&&!en){for(const[w,k]of await palabras(l))pon(w,k==='f'?K.Function:k==='t'?K.Class:K.Keyword,k==='f'?'función de '+TIPOS[l].n:undefined,null,'3');
      if(l==='php'){PHP=PHP||await(await fetch('php.json')).json();if(r.w.length>1)for(const[n,f,dev,k]of PHP)if(k!=='v'&&n.toLowerCase().startsWith(r.w.toLowerCase().slice(0,2)))pon(n,k==='c'?K.Class:k==='f'?K.Function:K.Constant,(f||'')+(dev?' → '+dev:''),f?fn(n):null,'3')}}
    for(const w of t.match(/[A-Za-z_$\u00c0-\u024f][\w$\u00c0-\u024f]{2,60}/g)||[])if(w!==r.w)pon(w,K.Text,undefined,null,'4');
    if(r.w.length>2)for(const w of q.w)pon(w,K.Text,undefined,null,'5');
    return{suggestions:I}}});
  if(l==='php')M.languages.registerSignatureHelpProvider('php',{signatureHelpTriggerCharacters:['(',','],async provideSignatureHelp(mod,pos){const t=mod.getLineContent(pos.lineNumber).slice(0,pos.column-1);let n=0,c=0,i=t.length-1;for(;i>=0;i--){if(t[i]===')')n++;else if(t[i]==='('){if(!n)break;n--}else if(t[i]===','&&!n)c++}const f=t.slice(0,i).match(/(\w+)$/);if(i<0||!f)return;PHP=PHP||await(await fetch('php.json')).json();const x=PHP.find(y=>y[0]===f[1]&&y[1]);if(!x)return;const ps=x[1].slice(1,-1).split(/,\s*/).filter(Boolean);return{value:{signatures:[{label:x[0]+x[1]+(x[2]?' : '+x[2]:''),parameters:ps.map(p=>({label:p}))}],activeSignature:0,activeParameter:c},dispose(){}}}});
  if(SIMB[l]||simbolos(l,'class A {').length)M.languages.registerDocumentSymbolProvider(l,{displayName:'PachiCode',provideDocumentSymbols:async m=>{await palabras(l);return LSP[l]?.vivo&&l!=='php'?[]:aArbol(l,simbolos(l,m.getValue()),m)}});
  M.languages.registerDefinitionProvider(l,{async provideDefinition(mod,pos){if(LSP[l]?.vivo)return;const w=mod.getWordAtPosition(pos)?.word;if(!w)return;const s=simbolos(l,mod.getValue()).find(x=>x.n.split(/[.:]/).pop()===w);if(s)return{uri:mod.uri,range:new M.Range(s.i+1,s.c+1,s.i+1,s.c+1+w.length)};const d=docDe(mod),q=d&&vecinos(d).s.get(w);if(q){await modeloDe(q.r);return{uri:M.Uri.file(q.r),range:new M.Range(q.i+1,q.c+1,q.i+1,q.c+1+w.length)}}}});
}
/* ---- recortes: en todos los lenguajes, también con la tecla Tab */
function ponRecortes(l){const R=recortes(l);if(!R.length)return;
  M.languages.registerCompletionItemProvider(l,{provideCompletionItems(mod,pos){const r=rPal(mod,pos,/[a-z5]/i);if(enComentario(mod,pos)||/[.$>:\w'"-]$/.test(r.antes)&&l!=='html'||WEB.includes(l)&&/<[^>]*$/.test(r.antes))return;
    return{suggestions:R.map(x=>({label:{label:x.n,description:x.d},kind:M.languages.CompletionItemKind.Snippet,insertText:x.t,insertTextRules:4,documentation:{value:'```'+l+'\n'+x.t.replace(/\$\{\d+:([^{}]*)\}/g,'$1').replace(/\\(.)/g,'$1').replace(/\$\d+/g,'')+'\n```'},range:r,sortText:r.w===x.n?'0':'3'+x.n,preselect:r.w===x.n}))}}})}

/* ---- CSS y JavaScript dentro de HTML, y clases del proyecto */
function zona(mod,pos){const t=mod.getValue(),o=mod.getOffsetAt(pos),a=t.lastIndexOf('<',o);let m,e=/<(script|style)\b([^>]*)>([^]*?)(?:<\/\1>|$)/gi;
  while((m=e.exec(t))&&m[0]){const i=m.index+m[0].indexOf('>')+1,f=i+m[3].length;if(o>=i&&o<=f)return{l:m[1].toLowerCase()==='style'?(/scss/.test(m[2])?'scss':'css'):/lang=["']ts|typescript/.test(m[2])?'typescript':/json/.test(m[2])?'json':'javascript',i,f}}
  const s=t.slice(0,o).match(/<[^<>]*\sstyle="([^"]*)$/);if(s)return{l:'css',i:o-s[1].length,f:t.indexOf('"',o)<0?o:t.indexOf('"',o),en:1};return null}
function oculto(mod,z){const t=mod.getValue(),b=s=>s.replace(/[^\n]/g,' ');let x=b(t.slice(0,z.i))+t.slice(z.i,z.f)+b(t.slice(z.f));if(z.en){x=x.slice(0,z.i-2)+'a{'+x.slice(z.i,z.f)+'}'+x.slice(z.f+1)}
  const u=M.Uri.parse('file:///embebido/'+mod.id+'.'+{javascript:'js',typescript:'ts',css:'css',scss:'scss',json:'json',html:'html'}[z.l]);let m=M.editor.getModel(u);if(!m)m=M.editor.createModel(x,z.l,u);else if(m.getValue()!==x)m.setValue(x);return m}
function embebido(l){
  M.languages.registerCompletionItemProvider(l,{triggerCharacters:['.',':','-','"',"'",'/','@'],async provideCompletionItems(mod,pos,c,tk){let z=zona(mod,pos);if(!z&&(l==='vue'||l==='svelte')&&!/class="[^"]*$/.test(mod.getLineContent(pos.lineNumber).slice(0,pos.column-1)))z={l:'html',i:0,f:mod.getValueLength()};if(!z){return l==='html'||l==='vue'||l==='svelte'||l==='php'?clases(mod,pos):undefined}const m=oculto(mod,z),r=[];M.languages.getLanguages();for(const p of PROV.comp[z.l]||[])if(!c.triggerCharacter||p.triggerCharacters?.includes(c.triggerCharacter)){try{const x=await p.provideCompletionItems(m,pos,c,tk);if(x)for(const s of x.suggestions){s.pr=p;s.om=m;r.push(s)}}catch{}}return{suggestions:r}},
    async resolveCompletionItem(s,tk){return s.pr?.resolveCompletionItem?s.pr.resolveCompletionItem(s,tk):s}});
  for(const[k,f,g]of[['hov','registerHoverProvider','provideHover'],['sig','registerSignatureHelpProvider','provideSignatureHelp']])M.languages[f](l,{signatureHelpTriggerCharacters:['(',','],async[g](mod,pos,...a){const z=zona(mod,pos);if(!z)return;const m=oculto(mod,z);for(const p of PROV[k][z.l]||[]){const x=await(k==='sig'?p[g](m,pos,...a):p[g](m,pos,...a));if(x)return x}}})}
let CLA={};
async function clases(mod,pos){const t=mod.getLineContent(pos.lineNumber).slice(0,pos.column-1),m=t.match(/\b(class|className|id)="([^"]*)$/);if(!m)return;const d=docDe(mod),k=d?.ruta||'';
  if(!CLA[k]||Date.now()-CLA[k].t>15000){let x='';if(d?.real)x=Object.values(await api('vecinos',{ruta:d.ruta,ext:['.css','.scss','.less']}).catch(()=>({}))).join('\n');CLA[k]={t:Date.now(),x}}
  const abiertos=M.editor.getModels().filter(q=>/css|less/.test(q.getLanguageId())).map(q=>q.getValue()).join('\n'),css=CLA[k].x+abiertos+[...mod.getValue().matchAll(/<style[^>]*>([^]*?)<\/style>/g)].map(q=>q[1]).join('\n'),r=rPal(mod,pos,/[\w-]/),S=new Set([...css.matchAll(m[1]==='id'?/#(-?[_a-zA-Z][\w-]*)(?=[^;{}]*\{)/g:/\.(-?[_a-zA-Z][\w-]*)(?=[^;{}]*\{)/g)].map(q=>q[1]));
  return{suggestions:[...S].map(n=>({label:n,kind:M.languages.CompletionItemKind.Color,detail:m[1]==='id'?'id del CSS':'clase del CSS',insertText:n,range:r,sortText:'0'+n}))}}

/* ---- JavaScript y TypeScript: paquetes y archivos del proyecto */
const YA=new Set,INT='assert async_hooks buffer child_process cluster console crypto dns events fs http http2 https net os path perf_hooks process readline repl stream string_decoder timers tls tty url util v8 vm worker_threads zlib'.split(' ');
async function tiposJs(d){
  const t=d.model.getValue().slice(0,2e5),P=new Set,js=M.languages.typescript;
  for(const m of t.matchAll(/(?:from\s*|require\(\s*|import\s*\(?\s*)['"]([^'"./][^'"]*)['"]/g)){const n=m[1];if(n.startsWith('node:')||INT.includes(n.split('/')[0])){P.add('@types/node');continue}P.add(n.startsWith('@')?n.split('/').slice(0,2).join('/'):n.split('/')[0])}
  if(/\b(require\(|module\.exports|process\.(env|argv)|__dirname)/.test(t))P.add('@types/node');if(/\.[jt]sx$/.test(d.nom)||P.has('react'))for(const x of['react','react-dom','csstype'])P.add(x);if(P.has('@types/node'))P.add('undici-types');
  const f=[...P].filter(x=>!YA.has(x));
  const pon=L=>{for(const[r,c]of Object.entries(L)){const u=r.startsWith('/node_modules/')?'file://'+r:M.Uri.file(r).toString();js.javascriptDefaults.addExtraLib(c,u);js.typescriptDefaults.addExtraLib(c,u)}};
  if(f.length){f.forEach(x=>YA.add(x));pon(await api('paquetes',{ruta:d.ruta,paquetes:f}).catch(()=>({})))}
  const c='vec:'+d.ruta.replace(/[^/]*$/,'');if(d.real&&!YA.has(c)){YA.add(c);const L=await api('vecinos',{ruta:d.ruta,ext:['.js','.ts','.jsx','.tsx','.mjs','.json']}).catch(()=>({}));for(const r in L)if(M.editor.getModel(M.Uri.file(r))||/package-lock|\.min\./.test(r))delete L[r];pon(L)}}
function ajustaJs(){
  const T=M.languages.typescript,c={target:T.ScriptTarget.ESNext,module:T.ModuleKind.ESNext,moduleResolution:T.ModuleResolutionKind.NodeJs,allowNonTsExtensions:true,allowJs:true,checkJs:false,jsx:T.JsxEmit.React,esModuleInterop:true,allowSyntheticDefaultImports:true,resolveJsonModule:true,lib:['esnext','dom','dom.iterable','scripthost'],experimentalDecorators:true,noEmit:false};
  for(const d of[T.javascriptDefaults,T.typescriptDefaults]){d.setCompilerOptions({...c,strict:d===T.typescriptDefaults});d.setEagerModelSync(true);d.setDiagnosticsOptions({noSemanticValidation:false,noSyntaxValidation:false,noSuggestionDiagnostics:false,diagnosticCodesToIgnore:[2307,2792,7016,2691,1375,1378,2580,2686,80001,80002,80004,80005,80006,80007,7044,7043,7045,7047,7050,7006,7031,7034,7005]});d.setInlayHintsOptions?.({})}
  M.languages.json.jsonDefaults.setDiagnosticsOptions({validate:true,allowComments:true,trailingCommas:'ignore',enableSchemaRequest:false})}

/* ---- servidores de lenguaje */
const K_LSP=[18,18,0,1,2,3,4,5,7,8,9,12,13,15,17,27,19,20,21,23,16,14,6,10,11,24];
const aR=r=>new M.Range(r.start.line+1,r.start.character+1,r.end.line+1,r.end.character+1),deP=p=>({line:p.lineNumber-1,character:p.column-1}),deR=r=>({start:{line:r.startLineNumber-1,character:r.startColumn-1},end:{line:r.endLineNumber-1,character:r.endColumn-1}});
const uriDe=r=>'file://'+r.split('/').map(encodeURIComponent).join('/'),rutaDe=u=>decodeURIComponent(u.replace('file://',''));
const md=x=>x?typeof x==='string'?{value:x}:x.kind==='plaintext'?{value:'```text\n'+x.value+'\n```'}:{value:x.value}:undefined;
function sinc(d){ // el servidor recibe el texto antes que cualquier pregunta
  const v=d.model.getVersionId();if(d.sv===v&&d.sp)return d.sp;const q=d.sp||Promise.resolve();d.sv=v;const t=d.model.getValue();
  return d.sp=q.then(()=>api('lsp/doc',{leng:d.leng,ruta:d.ruta,v,texto:t})).then(x=>{const s=LSP[d.leng]=LSP[d.leng]||{};s.vivo=!x.no;if(x.cap)s.cap=x.cap;return x}).catch(()=>({no:1}))}
async function lsp(mod,met,p,pos){const d=docDe(mod);if(!d||LSP[d.leng]?.vivo===false)return;const s=await sinc(d);if(!s||s.no)return;const x=await api('lsp/'+met,{leng:d.leng,ruta:d.ruta,v:d.sv,p:{textDocument:{uri:uriDe(d.ruta)},...(pos?{position:deP(pos)}:{}),...p}});if(x.error){const e=Error(x.error);e.lsp=1;throw e}return x.r}
const calla=f=>f.catch(e=>{if(!e.lsp)console.log(e.message)});
async function lugares(L){const r=[];for(const x of[L||[]].flat().slice(0,300)){const u=rutaDe(x.targetUri||x.uri);if(r.length<60||M.editor.getModel(M.Uri.file(u)))if(await modeloDe(u))r.push({uri:uriModelo(u),range:aR(x.targetSelectionRange||x.range)})}return r}
async function aEdicion(w){const C={...(w.changes||{})};for(const d of w.documentChanges||[])if(d.textDocument)C[d.textDocument.uri]=[...(C[d.textDocument.uri]||[]),...d.edits];const E=[];for(const[u,es]of Object.entries(C)){const r=rutaDe(u);if(!await abreFondo(r))continue;for(const e of es)E.push({resource:uriModelo(r),versionId:undefined,textEdit:{range:aR(e.range),text:e.newText}})}return{edits:E}}
function servidor(l){
  const N=M.languages,disp={python:['.'],c:['.','>',':','<','"','/','#'],cpp:['.','>',':','<','"','/','#'],rust:['.',':','>'],php:['$','>',':']}[l]||['.',':','>'];
  N.registerCompletionItemProvider(l,{triggerCharacters:disp,async provideCompletionItems(mod,pos,c){
    const ant=mod.getLineContent(pos.lineNumber).slice(0,pos.column-1);if(c.triggerCharacter==='>'&&!ant.endsWith('->')||c.triggerCharacter===':'&&!ant.endsWith('::')||/[<"\/]/.test(c.triggerCharacter||'')&&!/^\s*#\s*include/.test(ant))return;
    const x=await calla(lsp(mod,'textDocument/completion',{context:c.triggerCharacter?{triggerKind:2,triggerCharacter:c.triggerCharacter}:{triggerKind:1}},pos));if(!x)return;const r=rPal(mod,pos);
    return{incomplete:x.isIncomplete,suggestions:(x.items||x).map(i=>{const e=i.textEdit,ra=e?e.range?aR(e.range):{insert:aR(e.insert),replace:aR(e.replace)}:r;
      return{label:i.labelDetails?{label:i.label,detail:i.labelDetails.detail,description:i.labelDetails.description}:i.label,kind:K_LSP[i.kind]??18,detail:i.detail,documentation:md(i.documentation),sortText:i.sortText,filterText:i.filterText&&i.filterText!==i.label?i.filterText:undefined,insertText:e?e.newText:i.insertText||i.label,insertTextRules:i.insertTextFormat===2?4:0,range:ra,additionalTextEdits:i.additionalTextEdits?.map(t=>({range:aR(t.range),text:t.newText})),command:i.insertTextFormat===2&&/\(/.test(e?.newText||i.insertText||'')?{id:'editor.action.triggerParameterHints',title:''}:undefined,commitCharacters:undefined,_i:i,_m:mod}})}},
    async resolveCompletionItem(s){if(!s._i||s._i.documentation||!LSP[l]?.cap?.completionProvider||l==='c'||l==='cpp')return s;const x=await calla(lsp(s._m,'completionItem/resolve',s._i));if(x){s.detail=x.detail||s.detail;s.documentation=md(x.documentation);if(x.additionalTextEdits)s.additionalTextEdits=x.additionalTextEdits.map(t=>({range:aR(t.range),text:t.newText}))}return s}});
  N.registerHoverProvider(l,{async provideHover(m,p){const x=await calla(lsp(m,'textDocument/hover',{},p));if(!x?.contents)return;const c=[x.contents].flat().map(y=>y.language?{value:'```'+y.language+'\n'+y.value+'\n```'}:md(y));return{contents:c,range:x.range?aR(x.range):undefined}}});
  N.registerSignatureHelpProvider(l,{signatureHelpTriggerCharacters:['(',','],async provideSignatureHelp(m,p){const x=await calla(lsp(m,'textDocument/signatureHelp',{},p));if(!x?.signatures?.length)return;return{value:{signatures:x.signatures.map(s=>({...s,documentation:md(s.documentation),parameters:(s.parameters||[]).map(q=>({...q,documentation:md(q.documentation)}))})),activeSignature:x.activeSignature||0,activeParameter:x.activeParameter||0},dispose(){}}}});
  N.registerDefinitionProvider(l,{provideDefinition:async(m,p)=>lugares(await calla(lsp(m,'textDocument/definition',{},p)))});
  N.registerReferenceProvider(l,{provideReferences:async(m,p)=>lugares(await calla(lsp(m,'textDocument/references',{context:{includeDeclaration:true}},p)))});
  N.registerRenameProvider(l,{async provideRenameEdits(m,p,n){if(LSP[l]&&!LSP[l].vivo)return;try{const x=await lsp(m,'textDocument/rename',{newName:n},p);return x?aEdicion(x):{edits:[]}}catch(e){return{edits:[],rejectReason:e.message}}}});
  N.registerDocumentSymbolProvider(l,{displayName:'Servidor',async provideDocumentSymbols(m){const x=await calla(lsp(m,'textDocument/documentSymbol',{}));const c=s=>({name:s.name||'(sin nombre)',detail:s.detail||'',kind:s.kind-1,tags:[],range:aR(s.range||s.location.range),selectionRange:aR(s.selectionRange||s.location.range),children:(s.children||[]).map(c)});return(x||[]).map(c)}});
  N.registerDocumentFormattingEditProvider(l,{displayName:'PachiCode',async provideDocumentFormattingEdits(m,o){if(LSP[l]&&!LSP[l].vivo)return;try{return(await lsp(m,'textDocument/formatting',{options:{tabSize:o.tabSize,insertSpaces:o.insertSpaces}})||[]).map(e=>({range:aR(e.range),text:e.newText}))}catch(e){dice(e.message)}}});
  N.registerCodeActionProvider(l,{async provideCodeActions(m,r,c){const d=docDe(m);if(!d)return;const D=(d.diag||[]).filter(x=>{const q=aR(x.range);return M.Range.areIntersectingOrTouching(q,r)});if(!D.length)return{actions:[],dispose(){}};const x=await calla(lsp(m,'textDocument/codeAction',{range:deR(r),context:{diagnostics:D}}))||[];const A=[];for(const a of x)if(a.edit)A.push({title:a.title.replace(/^(change|insert|remove|fix)/i,w=>({change:'Cambiar',insert:'Agregar',remove:'Quitar',fix:'Arreglar'}[w.toLowerCase()])),kind:a.kind||'quickfix',isPreferred:A.length===0,diagnostics:[],edit:await aEdicion(a.edit)});return{actions:A,dispose(){}}}},{providedCodeActionKinds:['quickfix']})}
const CON_LSP=['python','c','cpp','objective-c','go','rust','java','lua','shell','ruby','php','kotlin','csharp','dart','haskell','zig','nim','swift','elixir','scala','r','latex','d','vala','caml','clojure','erlang','perl','toml','cmake'];
const PROPIOS=['javascript','typescript','css','scss','less','json','html'];// Monaco ya los entiende a fondo
function preparaLenguajes(){
  for(const l of Object.keys(TIPOS)){if(CON_LSP.includes(l))servidor(l);if(!PROPIOS.includes(l)&&!['python','c','cpp','objective-c'].includes(l))general(l);ponRecortes(l);if(['html','vue','svelte','php'].includes(l))embebido(l)}
  for(const[l,s]of[['scss','$'],['less','@']])M.languages.registerCompletionItemProvider(l,{triggerCharacters:[s],provideCompletionItems(mod,pos){const r=rPal(mod,pos,/[\w$@-]/);if(r.w[0]!==s)return;const t=M.editor.getModels().filter(m=>m.getLanguageId()===l).map(m=>m.getValue()).join('\n'),v=new Map([...t.matchAll(s==='$'?/(\$[\w-]+)\s*:\s*([^;\n]+)/g:/(@[\w-]+)\s*:\s*([^;\n]+)/g)].map(x=>[x[1],x[2]]));return{suggestions:[...v].map(([n,d])=>({label:n,kind:M.languages.CompletionItemKind.Variable,detail:d,insertText:n,range:r,sortText:'0'+n}))}}});
  M.languages.registerDocumentSymbolProvider('vue',{provideDocumentSymbols:()=>[]})}
