'use strict';
/* Dibujos de los instrumentos (SVG propio). */
const DEFS=`<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<radialGradient id="gCym" cx=".38" cy=".3" r=".8"><stop offset="0" stop-color="#fff3bf"/><stop offset=".35" stop-color="#e2bd5c"/><stop offset=".7" stop-color="#b98a2f"/><stop offset="1" stop-color="#7d5a1c"/></radialGradient>
<linearGradient id="gShine" x1="0" x2="1" y1="0" y2=".35"><stop offset=".2" stop-color="#fff" stop-opacity="0"/><stop offset=".36" stop-color="#fff" stop-opacity=".55"/><stop offset=".48" stop-color="#fff" stop-opacity="0"/><stop offset=".66" stop-color="#fff" stop-opacity=".3"/><stop offset=".8" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="gRed" x1="0" x2="1"><stop offset="0" stop-color="#3d0808"/><stop offset=".22" stop-color="#b3201c"/><stop offset=".34" stop-color="#ec6a57"/><stop offset=".5" stop-color="#a81a18"/><stop offset=".85" stop-color="#5c0d0d"/><stop offset="1" stop-color="#2a0505"/></linearGradient>
<linearGradient id="gSteel" x1="0" x2="1"><stop offset="0" stop-color="#4d555d"/><stop offset=".25" stop-color="#f4f6f8"/><stop offset=".45" stop-color="#9aa3ac"/><stop offset=".7" stop-color="#dfe4e8"/><stop offset="1" stop-color="#4a5158"/></linearGradient>
<linearGradient id="gWood" x1="0" x2="1"><stop offset="0" stop-color="#4a230c"/><stop offset=".28" stop-color="#c47a3a"/><stop offset=".4" stop-color="#e0a060"/><stop offset=".6" stop-color="#a55f28"/><stop offset="1" stop-color="#3b1b09"/></linearGradient>
<radialGradient id="gHead" cx=".42" cy=".35" r=".8"><stop offset="0" stop-color="#fffefa"/><stop offset=".6" stop-color="#ebe8df"/><stop offset="1" stop-color="#b9b4a6"/></radialGradient>
<radialGradient id="gSkin" cx=".42" cy=".35" r=".8"><stop offset="0" stop-color="#f6e3bd"/><stop offset=".7" stop-color="#dcbd87"/><stop offset="1" stop-color="#a5834e"/></radialGradient>
<radialGradient id="gKick" cx=".4" cy=".32" r=".85"><stop offset="0" stop-color="#fbfaf5"/><stop offset=".7" stop-color="#d9d5ca"/><stop offset="1" stop-color="#9c978a"/></radialGradient>
<radialGradient id="gSun" cx=".45" cy=".5" r=".65"><stop offset=".2" stop-color="#f0a63f"/><stop offset=".6" stop-color="#b9471b"/><stop offset="1" stop-color="#2a0d06"/></radialGradient>
<radialGradient id="gSpruce" cx=".4" cy=".35" r=".8"><stop offset="0" stop-color="#f6d592"/><stop offset=".7" stop-color="#dca355"/><stop offset="1" stop-color="#a5662a"/></radialGradient>
</defs></svg>`;
const E=(x,y,a,b,at)=>`<ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}" ${at}/>`;
/* platillo inclinado: el grupo interior es el que se balancea */
function cym(x,y,rx,ry,rot,p,opt={}){
  let r='';for(let k=.92;k>.3;k-=.1)r+=E(x,y,rx*k,ry*k,'fill="none" stroke="#6b4a14" stroke-opacity=".32" stroke-width="1"');
  return `<g transform="rotate(${rot} ${x} ${y})"><g class="hit cy" data-p="${p}">${E(x,y+4,rx,ry,'fill="#5a3f10"')}${E(x,y,rx,ry,'fill="url(#gCym)"')}${r}${E(x,y,rx,ry,'fill="url(#gShine)"')}${opt.over||''}
  <g ${opt.bell?`data-p="${opt.bell}"`:''}>${E(x,y-ry*.12,rx*.23,ry*.36,'fill="url(#gCym)" stroke="#7d5a1c"')}${E(x-rx*.05,y-ry*.26,rx*.1,ry*.12,'fill="#fff8d8" opacity=".8"')}</g><rect x="${x-3}" y="${y-ry*.12-16}" width="6" height="14" rx="2" fill="url(#gSteel)"/></g></g>`;
}
/* tambor visto desde el asiento del batería */
function drum(x,y,rx,ry,h,p,o={}){
  const sh=o.shell||'gRed',hd=o.head||'gHead',n=o.lugs||5;let l='';
  for(let i=0;i<n;i++){const a=Math.PI*(i+.5)/n,X=x-Math.cos(a)*rx,Y=y+Math.sin(a)*ry;l+=`<rect x="${X-3}" y="${Y+4}" width="6" height="${h*.92}" rx="2" fill="url(#gSteel)"/><rect x="${X-5}" y="${Y+h*.32}" width="10" height="${h*.3}" rx="3" fill="url(#gSteel)" stroke="#333" stroke-opacity=".4"/>`}
  const tp=o.taper||1,b=rx*tp;
  return `<g class="hit dr" data-p="${p}"><path d="M${x-rx} ${y} L${x-b} ${y+h} A${b} ${ry*tp} 0 0 0 ${x+b} ${y+h} L${x+rx} ${y} Z" fill="url(#${sh})"/>
  <path d="M${x-b} ${y+h} A${b} ${ry*tp} 0 0 0 ${x+b} ${y+h}" fill="none" stroke="url(#gSteel)" stroke-width="6"/>${l}
  <g ${o.rim?`data-p="${o.rim}"`:''}>${E(x,y+5,rx+4,ry+3,'fill="#3a4046"')}${E(x,y,rx+4,ry+3,'fill="url(#gSteel)"')}</g>
  <g class="head">${E(x,y,rx-5,ry-3.5,`fill="url(#${hd})"`)}${o.coat?E(x,y,rx*.55,ry*.55,'fill="none" stroke="#9a9484" stroke-opacity=".35" stroke-width="1.500"'):''}</g></g>`;
}
const lbl=(x,y,t)=>`<text x="${x}" y="${y}" class="lb">${t}</text>`;
const stand=(x,y,y2,w=5)=>`<rect x="${x-w/2}" y="${y}" width="${w}" height="${y2-y}" fill="url(#gSteel)"/><path d="M${x} ${y2-34} L${x-36} ${y2} M${x} ${y2-34} L${x+36} ${y2}" stroke="#8b949c" stroke-width="4" fill="none"/>`;
function kitSvg(){
  return `<svg class="kit" viewBox="0 0 1000 372" preserveAspectRatio="xMidYMid meet">
  ${E(500,350,440,20,'fill="#000" opacity=".35"')}
  ${stand(232,62,350)}${stand(772,58,350)}${stand(884,138,352)}${stand(116,150,352)}
  <g class="hit dr" data-p="36"><circle cx="500" cy="232" r="122" fill="#3d0808"/><circle cx="500" cy="232" r="122" fill="none" stroke="url(#gRed)" stroke-width="13"/><circle cx="500" cy="232" r="113" fill="none" stroke="url(#gSteel)" stroke-width="5"/>
   ${[...Array(10)].map((_,i)=>{const a=i*36*Math.PI/180;return `<rect x="-5" y="-12" width="10" height="22" rx="3" fill="url(#gSteel)" transform="translate(${500+Math.sin(a)*120} ${232-Math.cos(a)*120}) rotate(${i*36})"/>`}).join('')}
   <g class="head"><circle cx="500" cy="232" r="110" fill="url(#gKick)"/><circle cx="500" cy="232" r="84" fill="none" stroke="#8f897a" stroke-opacity=".4" stroke-width="2"/><text x="500" y="250" text-anchor="middle" class="brand">PachiBand</text></g></g>
  <path d="M470 128v-34M530 128v-34" stroke="url(#gSteel)" stroke-width="9"/><rect x="480" y="98" width="40" height="22" rx="4" fill="#79828a"/>
  ${drum(412,70,78,36,62,48,{coat:1})}${drum(588,70,82,38,68,45,{coat:1})}
  ${stand(290,250,356,7)}${drum(290,212,98,44,46,38,{rim:37,shell:'gSteel',coat:1,lugs:6})}
  ${drum(722,210,106,48,104,41,{coat:1})}<path d="M636 250v106M808 250v106" stroke="url(#gSteel)" stroke-width="6"/>
  <g><g>${E(116,166,98,25,'fill="#6b4c17"')}${E(116,163,98,25,'fill="url(#gCym)"')}</g>
  ${cym(116,150,98,25,0,42,{over:`<path data-p="46" d="M150 126.500 A98 25 0 0 1 150 173.500 L138 150 Z" fill="#fff" fill-opacity=".26" stroke="#5a3f10" stroke-opacity=".6"/>`})}</g>
  <g class="hit dr" data-p="44"><path d="M78 352 L92 300 h48 l14 52 z" fill="url(#gSteel)" stroke="#333"/><path d="M96 342h40M99 331h34M102 320h28" stroke="#5b646c" stroke-width="3"/></g>
  ${cym(232,50,112,27,-9,49)}${cym(772,46,116,28,8,57)}${cym(884,130,112,33,9,51,{bell:53})}
  ${lbl(76,122,'cerrado')}${lbl(188,136,'abierto')}${lbl(116,368,'pie')}
  </svg>`;
}
function latinSvg(){
  const o={shell:'gWood',head:'gSkin',taper:.8,lugs:4},m={shell:'gSteel',head:'gHead',lugs:5};
  const hand=(p,x,w,t,d)=>`<g class="hit dr" data-p="${p}"><rect x="${x}" y="266" width="${w}" height="98" rx="10" fill="#323b46" stroke="#12161b" stroke-width="2"/><g transform="translate(${x+w/2} 306)">${d}</g>${lbl(x+w/2,356,t)}</g>`;
  return `<svg class="kit" viewBox="0 0 1000 372" preserveAspectRatio="xMidYMid meet">${E(500,254,470,16,'fill="#000" opacity=".35"')}
  ${drum(82,78,60,26,62,60,o)}${drum(212,82,70,31,62,61,o)}<rect x="138" y="106" width="14" height="22" fill="#5a3517"/>
  ${drum(376,66,84,36,170,62,{...o,taper:.62})}${drum(560,66,88,38,172,63,{...o,taper:.62})}${lbl(376,70,'tapada')}${lbl(560,70,'abierta')}
  ${drum(742,72,82,36,70,65,m)}${drum(916,78,80,38,74,66,m)}${lbl(82,80,'agudo')}${lbl(212,85,'grave')}${lbl(742,75,'agudo')}${lbl(916,81,'grave')}
  <path d="M829 100v150M800 250h58" stroke="url(#gSteel)" stroke-width="7"/>
  ${hand(64,8,130,'Tumba',E(0,-6,62,24,'fill="url(#gWood)"')+E(0,-9,56,20,'fill="url(#gSkin)"'))}
  ${hand(56,144,112,'Cencerro','<path d="M-34 14 L-22 -26 h44 l12 40 z" fill="url(#gSteel)" stroke="#222"/>')}
  ${hand(75,262,112,'Claves','<rect x="-44" y="-20" width="88" height="13" rx="6" fill="url(#gWood)" transform="rotate(12)"/><rect x="-44" y="-4" width="88" height="13" rx="6" fill="url(#gWood)" transform="rotate(-10)"/>')}
  ${hand(73,380,150,'Güiro',`<rect x="-66" y="-24" width="132" height="34" rx="17" fill="url(#gWood)"/>${[...Array(12)].map((_,i)=>`<path d="M${-46+i*8} -20v26" stroke="#3b1b09" stroke-width="2.500"/>`).join('')}`)}
  ${hand(70,536,146,'Maraca','<ellipse cx="-26" cy="-8" rx="32" ry="22" fill="url(#gRed)"/><rect x="2" y="-13" width="58" height="10" rx="5" fill="url(#gWood)"/>')}
  ${hand(54,688,142,'Pandereta',`<ellipse cx="0" cy="-8" rx="58" ry="24" fill="none" stroke="url(#gWood)" stroke-width="11"/>${[-44,-16,16,44].map(x=>E(x,-8+Math.sqrt(1-(x/58)**2)*24,8,5,'fill="url(#gCym)"')).join('')}`)}
  <g class="hit dr"><path d="M846 262h140v104h-140z" fill="#5a3012"/><rect data-p="67" x="850" y="294" width="132" height="69" fill="url(#gSpruce)"/><rect data-p="68" x="850" y="265" width="132" height="29" fill="#e9b566"/><path d="M850 294h132" stroke="#7a4a1c" stroke-dasharray="4 4"/></g>${lbl(916,286,'Cajón agudo')}${lbl(916,336,'Cajón grave')}
  </svg>`;
}
/* miniaturas para el selector y las pistas */
const kb=(x,y,w,h,n)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#f7f6f2"/>`+[...Array(n-1)].map((_,i)=>`<path d="M${x+(i+1)*w/n} ${y}v${h}" stroke="#888" stroke-width=".7"/>`+([2,6].includes(i%7)?'':`<rect x="${x+(i+1)*w/n-w/n*.3}" y="${y}" width="${w/n*.6}" height="${h*.6}" fill="#15181c"/>`)).join('');
const gtr=(body,neck,extra)=>`<g transform="rotate(-32 60 50)"><rect x="58" y="44" width="66" height="8" fill="${neck}"/><path d="M122 41h16l4 3v8l-4 3h-16z" fill="${neck}"/>${[128,133,138].map(x=>`<circle cx="${x}" cy="39" r="1.800" fill="#ddd"/><circle cx="${x}" cy="57" r="1.800" fill="#ddd"/>`).join('')}${body}${extra}<path d="M22 45.500h102M22 48h102M22 50.500h102" stroke="#eee" stroke-width=".6"/></g>`;
const acBody=f=>`<path d="M4 48c0-22 16-27 28-23 8 3 12 3 18-1 12-7 25 5 25 24s-13 31-25 24c-6-4-10-4-18-1-12 4-28-1-28-23z" fill="${f}" stroke="#4a230c" stroke-width="2"/><circle cx="54" cy="48" r="9.500" fill="#1d0f06" stroke="#7a4a1c" stroke-width="2"/><rect x="20" y="39" width="5" height="18" rx="1.500" fill="#3b1b09"/>`;
const elBody=(f,pg)=>`<path d="M6 50c-2-16 10-27 24-25 10 1 16 6 26 2 9-4 19-7 22-3 2 4-6 9-9 14v20c5 4 14 8 11 13-4 5-18 1-28-2-9-2-14 5-24 4C15 72 8 63 6 50z" fill="${f}" stroke="#1a0b06" stroke-width="1.500"/><path d="M30 34h34l2 12v14l-20 8-14-6z" fill="${pg}"/>${[34,44,54].map(x=>`<rect x="${x}" y="41" width="4" height="14" rx="1.500" fill="#222"/>`).join('')}<rect x="20" y="41" width="7" height="14" rx="1" fill="#ccd2d8"/>`;
const ART={
  piano:()=>`<path d="M14 62V40C14 18 46 12 62 20c18 8 24-4 40 8 8 6 6 18 6 34z" fill="#14171b"/><path d="M18 40C20 22 46 16 60 23c16 8 26-2 40 8" fill="none" stroke="#59636e" stroke-width="2"/><rect x="12" y="60" width="98" height="8" fill="#23282e"/>${kb(16,64,90,12,14)}<path d="M22 76v14M100 76v14M60 76v14" stroke="#14171b" stroke-width="5"/>`,
  epiano:()=>`<rect x="8" y="30" width="104" height="26" rx="5" fill="#23272c"/><rect x="12" y="33" width="96" height="10" rx="2" fill="#aab1b8"/>${[18,26,34].map(x=>`<circle cx="${x}" cy="38" r="2.500" fill="#222"/>`).join('')}${kb(14,46,92,14,16)}<path d="M20 60l-6 30M100 60l6 30" stroke="url(#gSteel)" stroke-width="4"/>`,
  organ:()=>`<rect x="12" y="18" width="96" height="62" rx="3" fill="url(#gWood)"/>${kb(20,34,80,11,14)}${kb(20,50,80,11,14)}<g fill="#7a1f1a">${[24,30,36,42,48,54,60].map((x,i)=>`<rect x="${x}" y="22" width="4" height="${4+i%4*2}"/>`).join('')}</g><path d="M18 80v12M102 80v12" stroke="#4a230c" stroke-width="6"/>`,
  kit:()=>`<g transform="translate(6 14) scale(.108)">${kitSvg().replace(/<\/?svg[^>]*>/g,'').replace(/<text[\s\S]*?<\/text>/g,'').replace(/data-p="\d+"/g,'')}</g>`.replace('scale(.108)','scale(.108 .17)'),
  latin:()=>`${drum(34,28,20,8,50,0,{shell:'gWood',head:'gSkin',taper:.65,lugs:3})}${drum(82,26,24,10,54,0,{shell:'gWood',head:'gSkin',taper:.65,lugs:3})}`.replace(/data-p="0"/g,''),
  ekit:()=>`<rect x="18" y="12" width="84" height="76" rx="6" fill="#2a2f35" stroke="#0d1013"/><rect x="24" y="17" width="34" height="10" fill="#b9d7a8"/>${[0,1,2,3].flatMap(i=>[0,1,2].map(j=>`<rect x="${24+i*19}" y="${32+j*18}" width="15" height="14" rx="2" fill="${(i*3+j*5)%7===2?'#e8643c':'#6f7983'}"/>`)).join('')}`,
  aguitar:()=>gtr(acBody('url(#gSun)'),'#4a2a14',''),
  nylon:()=>gtr(acBody('url(#gSpruce)'),'#5a3517',''),
  cguitar:()=>gtr(elBody('#5fa7b5','#f2efe6'),'#d9b27a',''),
  eguitar:()=>gtr(elBody('#a81a18','#17191c'),'#4a2a14',''),
  bass:()=>gtr(elBody('url(#gSun)','#17191c'),'#3b2010',`<rect x="138" y="44" width="14" height="8" fill="#3b2010"/>`).replace('rotate(-32 60 50)','translate(0 6) scale(.9) rotate(-32 60 50)'),
  sbass:()=>`<rect x="14" y="26" width="92" height="50" rx="4" fill="#c9ced3"/><rect x="14" y="26" width="92" height="20" fill="#363d45"/>${[24,37,50,63,76,89].map(x=>`<circle cx="${x}" cy="36" r="4.500" fill="#e8a13c"/><path d="M${x} 36v-4" stroke="#222" stroke-width="1.500"/>`).join('')}${kb(20,52,80,20,10)}`,
  violin:()=>`<g transform="rotate(-38 60 50)"><rect x="66" y="47" width="58" height="6" fill="#17110c"/><path d="M8 50c0-15 14-20 24-15 4 2 5 7 9 7s5-5 10-7c10-4 20 3 20 15s-10 19-20 15c-5-2-6-7-10-7s-5 5-9 7C22 70 8 65 8 50z" fill="url(#gSun)" stroke="#3b1b09" stroke-width="1.500"/><path d="M36 40q4 3 2 6M36 60q4-3 2-6" stroke="#160a05" stroke-width="2" fill="none"/><rect x="28" y="43" width="3" height="14" fill="#e3c184"/><circle cx="127" cy="50" r="5" fill="none" stroke="#5a2f12" stroke-width="3"/></g><path d="M20 92L108 26" stroke="#d9b27a" stroke-width="2.500"/>`,
  strings:()=>`<g transform="translate(-14 4) scale(.8)">${'V'}</g>`,
  trumpet:()=>`<rect x="12" y="39" width="70" height="6" fill="url(#gCym)"/><g fill="none" stroke="url(#gCym)" stroke-width="6"><path d="M34 42c-14 0-14 24 0 24h38c14 0 14-24 0-24"/></g><path d="M80 42c16-1 22-8 32-18v36c-10-10-16-17-32-18z" fill="url(#gCym)"/>${[44,54,64].map(x=>`<rect x="${x-4}" y="32" width="8" height="38" rx="2" fill="url(#gCym)" stroke="#7d5a1c" stroke-width=".8"/><rect x="${x-3}" y="24" width="6" height="8" rx="2" fill="#f4f1e4"/>`).join('')}<rect x="6" y="38" width="8" height="8" rx="2" fill="url(#gSteel)"/>`,
  flute:()=>`<g transform="rotate(-24 60 50)"><rect x="4" y="45" width="114" height="9" rx="4" fill="url(#gSteel)"/><rect x="4" y="47" width="114" height="2" fill="#fff" opacity=".8"/><ellipse cx="20" cy="46" rx="6" ry="3" fill="#626b74"/>${[44,53,62,71,80,89,98].map(x=>`<ellipse cx="${x}" cy="45.500" rx="3.800" ry="2.600" fill="#eef1f4" stroke="#59626b"/>`).join('')}</g>`,
  lead:()=>`<rect x="8" y="22" width="104" height="58" rx="5" fill="#20242a"/><rect x="8" y="22" width="5" height="58" fill="url(#gWood)"/><rect x="107" y="22" width="5" height="58" fill="url(#gWood)"/>${[22,34,46,58,70,82,94].map((x,i)=>`<circle cx="${x}" cy="33" r="4" fill="#737d87"/><path d="M${x} 33l${i%3-1}-4" stroke="#fff" stroke-width="1.300"/>`).join('')}${kb(18,46,84,30,12)}`,
  pad:()=>`<rect x="8" y="26" width="104" height="50" rx="5" fill="#e4e2da"/><rect x="16" y="32" width="30" height="10" fill="#2b4a63"/>${[56,64,72,80,88,96].map((x,i)=>`<path d="M${x} 31v12" stroke="#999"/><rect x="${x-2.5}" y="${32+i%3*3}" width="5" height="4" fill="#8b5cc0"/>`).join('')}${kb(16,48,88,25,13)}`,
  mic:()=>`<rect x="57" y="58" width="6" height="28" fill="url(#gSteel)"/><ellipse cx="60" cy="90" rx="26" ry="5" fill="#2a2f35"/><rect x="42" y="8" width="36" height="52" rx="18" fill="url(#gSteel)"/><rect x="42" y="30" width="36" height="6" fill="#23282e"/><path d="M50 14v14M55 11v17M60 10v18M65 11v17M70 14v14" stroke="#4d555d" stroke-width="1.500"/><path d="M36 34v6a24 24 0 0 0 48 0v-6" fill="none" stroke="#59636e" stroke-width="3"/>`,
  amp:()=>`<rect x="16" y="10" width="88" height="80" rx="5" fill="#17191c" stroke="#000"/><rect x="21" y="15" width="78" height="14" fill="#c8a45c"/>${[28,40,52,64,76,88].map(x=>`<circle cx="${x+2}" cy="22" r="3.500" fill="#1b1d20"/>`).join('')}<rect x="21" y="33" width="78" height="52" fill="#4d4436"/><circle cx="60" cy="59" r="22" fill="#39332a"/><circle cx="60" cy="59" r="8" fill="#2a251e"/><path d="M21 39h78M21 45h78M21 51h78M21 57h78M21 63h78M21 69h78M21 75h78M21 81h78" stroke="#6d6350" stroke-width="1" opacity=".6"/>`
};
ART.strings=()=>`<g transform="translate(-10 -2) scale(.72)">${ART.violin()}</g><g transform="translate(34 26) scale(.8)">${ART.violin()}</g>`;
/* instrumentos añadidos en la versión 3 */
const bars=(n,x0,y,w,h0,h1,f,st)=>[...Array(n)].map((_,i)=>{const h=h0+(h1-h0)*i/(n-1);return `<rect x="${x0+i*w}" y="${y-h/2}" width="${w-1.6}" height="${h}" rx="1.500" fill="${f}" stroke="${st}" stroke-width=".7"/><circle cx="${x0+i*w+w/2-.8}" cy="${y-h*.3}" r=".9" fill="#222"/><circle cx="${x0+i*w+w/2-.8}" cy="${y+h*.3}" r=".9" fill="#222"/>`}).join('');
const mallets=c=>`<path d="M30 6L58 40M92 6L70 40" stroke="#d9b27a" stroke-width="2.200"/><circle cx="58" cy="40" r="5" fill="${c}"/><circle cx="70" cy="40" r="5" fill="${c}"/>`;
const pipes=(n,x0,y,w,h0,h1)=>[...Array(n)].map((_,i)=>`<rect x="${x0+i*w}" y="${y}" width="${w-2.5}" height="${h0+(h1-h0)*i/(n-1)}" rx="1.500" fill="url(#gCym)"/>`).join('');
const keysOn=(L,y=46)=>L.map(x=>`<circle cx="${x}" cy="${y}" r="3.200" fill="url(#gSteel)" stroke="#444" stroke-width=".7"/>`).join('');
const wood=(col,bell,extra)=>`<g transform="rotate(-28 60 50)"><rect x="14" y="42" width="84" height="10" rx="3" fill="${col}"/><path d="M96 42c8 0 12-3 20-7v24c-8-4-12-7-20-7z" fill="${bell}"/>${[34,58,80].map(x=>`<rect x="${x}" y="41" width="3" height="12" fill="url(#gSteel)"/>`).join('')}${keysOn([42,49,56,66,73,86],45)}<rect x="40" y="39" width="48" height="2" fill="#dfe4e8"/>${extra}</g>`;
Object.assign(ART,{
  upright:()=>`<rect x="16" y="10" width="88" height="42" rx="2" fill="url(#gWood)"/><rect x="24" y="16" width="32" height="26" fill="#3b1b09" opacity=".45"/><rect x="64" y="16" width="32" height="26" fill="#3b1b09" opacity=".45"/><rect x="12" y="50" width="96" height="7" fill="#7a4319"/>${kb(17,57,86,9,14)}<rect x="16" y="66" width="88" height="24" fill="#6b3a15"/><path d="M56 88v5M64 88v5" stroke="#d9b13c" stroke-width="3"/>`,
  pipe:()=>`${[0,1,2,3,4,5,6,7,8].map(i=>{const h=66-Math.abs(4-i)*9;return `<rect x="${14+i*10.400}" y="${76-h}" width="8" height="${h}" rx="2" fill="url(#gSteel)"/><path d="M${15.5+i*10.400} 64h5l-2.500-6z" fill="#222"/>`}).join('')}<rect x="8" y="74" width="104" height="18" fill="url(#gWood)"/>${kb(34,78,52,8,12)}`,
  harpsi:()=>`<path d="M14 60V34C14 20 36 16 50 22c22 10 40 18 58 38z" fill="#2f5a4a"/><path d="M20 58V36c2-12 20-13 28-9 20 9 34 16 48 31z" fill="#e2bd7a"/>${[26,34,42,50,58,66,74].map((x,i)=>`<path d="M${x} 58V${30+i*3}" stroke="#7a5a2a" stroke-width=".8"/>`).join('')}<rect x="12" y="58" width="98" height="8" fill="#23443a"/>${kb(16,62,90,10,14).replace(/#f7f6f2/g,'#2a1a10').replace(/#15181c/g,'#f2ead8')}<path d="M20 72v18M102 72v18" stroke="#23443a" stroke-width="5"/>`,
  vibes:()=>`${pipes(11,12,52,9,38,16)}${bars(11,11,48,9,34,18,'url(#gSteel)','#555')}${mallets('#3f6fb5')}`,
  marimba:()=>`${pipes(10,10,54,10.200,40,12)}${bars(10,9,50,10.200,44,20,'#a5502a','#4a1f0c')}${mallets('#c9474a')}`,
  xylo:()=>`<path d="M8 34L112 42M8 74L112 62" stroke="#3b1b09" stroke-width="5"/>${bars(12,9,53,8.600,48,22,'#c98a4b','#5a3012')}${mallets('#f2efe6')}`,
  glock:()=>`<path d="M8 78L22 26h76l14 52z" fill="#23272c"/>${bars(12,18,54,7.200,42,24,'url(#gSteel)','#666')}${mallets('#d9b13c')}`,
  kalimba:()=>`<path d="M30 14h60l8 70q-38 14-76 0z" fill="url(#gWood)" stroke="#3b1b09"/><circle cx="60" cy="70" r="8" fill="#1d0f06"/><rect x="32" y="24" width="56" height="5" rx="2" fill="url(#gSteel)"/>${[0,1,2,3,4,5,6,7,8].map(i=>`<rect x="${34+i*6}" y="18" width="3.600" height="${42-Math.abs(4-i)*4}" rx="1.500" fill="#e6eaee" stroke="#666" stroke-width=".5"/>`).join('')}`,
  bells:()=>`<path d="M14 14v78M106 14v78" stroke="#59636e" stroke-width="5"/><rect x="10" y="10" width="100" height="7" rx="2" fill="#59636e"/>${pipes(9,20,18,9,68,40)}`,
  harp:()=>`<path d="M28 88L84 80C92 60 92 40 88 22" fill="none" stroke="#8a5a1c" stroke-width="7"/><path d="M28 88C24 60 22 40 26 16c10-8 18 6 30 8s20-10 32-2" fill="none" stroke="url(#gCym)" stroke-width="7"/>${[0,1,2,3,4,5,6,7,8].map(i=>`<path d="M${34+i*6} ${22+(i>3?1:i)}L${36+i*5.400} ${86-i*.8}" stroke="${i%7===0?'#d8342b':'#f3efe2'}" stroke-width=".9"/>`).join('')}<rect x="20" y="86" width="22" height="6" rx="2" fill="#8a5a1c"/>`,
  pizz:()=>`<g transform="translate(2 0)">${ART.violin().replace(/<path d="M20 92L108 26"[^>]*>/,'')}</g><path d="M30 22q8-12 16 0M44 12q8-12 16 0" stroke="#f0a63f" stroke-width="3" fill="none"/>`,
  cbass:()=>`<g transform="translate(56 50) scale(.86) rotate(-78) translate(-60 -50)"><g>${ART.violin().replace(/<path d="M20 92L108 26"[^>]*>/,'').replace('rotate(-38 60 50)','')}</g></g>`,
  sax:()=>`<path d="M30 16c10-6 16-2 18 8l10 44c3 14 20 14 22 0l4-22" fill="none" stroke="#7d5a1c" stroke-width="13"/><path d="M30 16c10-6 16-2 18 8l10 44c3 14 20 14 22 0l4-22" fill="none" stroke="url(#gCym)" stroke-width="10"/><path d="M74 50L70 30q18-10 34 0L90 54z" fill="url(#gCym)" stroke="#7d5a1c"/><rect x="16" y="12" width="16" height="7" rx="3" fill="#17191c" transform="rotate(-12 24 16)"/>${[[50,32],[52,41],[54,50],[56,59],[61,70],[71,74]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="4" fill="#f6edd0" stroke="#7d5a1c"/>`).join('')}`,
  trombone:()=>`<g fill="none" stroke="url(#gCym)" stroke-width="5"><path d="M10 40h92c12 0 12 18 0 18H34"/></g><rect x="30" y="69.500" width="42" height="5" fill="url(#gCym)"/><path d="M34 58c-14 0-14 14 0 14" fill="none" stroke="#b98a2f" stroke-width="5"/><path d="M70 72c14-1 22-6 32-14v30c-10-9-18-14-32-15z" fill="url(#gCym)" stroke="#7d5a1c"/><rect x="4" y="36" width="9" height="8" rx="2" fill="url(#gSteel)"/>`,
  horn:()=>`<g fill="none" stroke="url(#gCym)" stroke-width="6"><circle cx="52" cy="46" r="28"/><circle cx="52" cy="46" r="18"/><path d="M52 18C36 10 22 12 12 8"/></g><path d="M70 64c10 2 18 0 30-6-2 14-10 28-24 34-2-12-6-18-14-22z" fill="url(#gCym)" stroke="#7d5a1c"/>${[44,52,60].map(x=>`<rect x="${x-3}" y="38" width="6" height="16" rx="2" fill="url(#gSteel)"/>`).join('')}`,
  clarinet:()=>wood('#17191c','#17191c','<path d="M2 44l14-2v10l-14-3z" fill="#2c3036"/>'),
  oboe:()=>wood('#2a1712','#2a1712','<path d="M0 46.500h16" stroke="#d9b27a" stroke-width="2.500"/>'),
  bassoon:()=>`<path d="M48 8v76q0 8 8 8t8-8V18" fill="none" stroke="#5c1f12" stroke-width="10"/><path d="M48 8v76" stroke="#8c3a22" stroke-width="3"/><path d="M64 24c10-2 14-12 26-8" fill="none" stroke="url(#gSteel)" stroke-width="2.500"/><path d="M90 16l8 3" stroke="#d9b27a" stroke-width="3"/><rect x="42" y="4" width="12" height="6" rx="2" fill="#f2efe6"/>${[24,36,48,60,72].map(y=>`<circle cx="50" cy="${y}" r="3" fill="url(#gSteel)"/><circle cx="66" cy="${y+4}" r="3" fill="url(#gSteel)"/>`).join('')}`,
  recorder:()=>`<g transform="rotate(-28 60 50)"><path d="M6 44h12v12H8z" fill="#f0e2c0"/><rect x="16" y="42" width="84" height="15" rx="5" fill="#d9a55c"/><rect x="34" y="40" width="7" height="19" rx="2" fill="#f0e2c0"/><rect x="92" y="40" width="7" height="19" rx="2" fill="#f0e2c0"/><rect x="99" y="43" width="14" height="13" rx="4" fill="#d9a55c"/><rect x="24" y="46" width="6" height="4" fill="#4a230c"/>${[48,55,62,69,76,83].map(x=>`<circle cx="${x}" cy="48" r="2" fill="#3b1b09"/>`).join('')}</g>`,
  harmonica:()=>`<rect x="10" y="32" width="100" height="36" rx="7" fill="url(#gSteel)" stroke="#444"/><rect x="8" y="44" width="104" height="12" fill="#1b1d20"/>${[...Array(10)].map((_,i)=>`<rect x="${14+i*9.400}" y="46" width="6.500" height="8" fill="#b5803f"/>`).join('')}<text x="60" y="41" text-anchor="middle" font-size="7" font-weight="700" fill="#333">Ensayo</text>`
});
const artC={};const art=i=>artC[i]=artC[i]||`<svg class="art" viewBox="0 0 120 100" aria-hidden="true">${ART[i]()}</svg>`;
