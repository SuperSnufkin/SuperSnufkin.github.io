/* Recortes: se escriben con la primera palabra y Tab, como en Geany. ¦ separa el nombre, la descripción y el texto. */
const C_BASE=`if¦si se cumple¦if (\${1:condición}) {\n\t$0\n}
ife¦si / si no¦if (\${1:condición}) {\n\t$2\n} else {\n\t$0\n}
else¦si no¦else {\n\t$0\n}
while¦mientras¦while (\${1:condición}) {\n\t$0\n}
do¦hacer mientras¦do {\n\t$0\n} while (\${1:condición});
switch¦según el valor¦switch (\${1:valor}) {\n\tcase \${2:1}:\n\t\t$0\n\t\tbreak;\n\tdefault:\n\t\tbreak;\n}`;
const C_FOR="\nfor¦repetir contando¦for (int ${1:i} = 0; $1 < ${2:n}; $1++) {\n\t$0\n}",TRY="\ntry¦intentar y atrapar error¦try {\n\t$1\n} catch (${2:e}) {\n\t$0\n}";
const JSR=C_BASE+`
for¦repetir contando¦for (let \${1:i} = 0; $1 < \${2:lista}.length; $1++) {\n\t$0\n}
forof¦recorrer una lista¦for (const \${1:x} of \${2:lista}) {\n\t$0\n}
forin¦recorrer claves¦for (const \${1:clave} in \${2:objeto}) {\n\t$0\n}
try¦intentar y atrapar error¦try {\n\t$1\n} catch (\${2:error}) {\n\t$0\n}
fun¦función¦function \${1:nombre}(\${2}) {\n\t$0\n}
afun¦función asíncrona¦async function \${1:nombre}(\${2}) {\n\t$0\n}
fl¦función flecha¦const \${1:nombre} = (\${2}) => {\n\t$0\n};
class¦clase¦class \${1:Nombre} {\n\tconstructor(\${2}) {\n\t\t$0\n\t}\n}
log¦mostrar en consola¦console.log($0);
imp¦importar¦import { $2 } from '\${1:módulo}';$0
exp¦exportar¦export default $0;
prom¦promesa¦new Promise((resolve, reject) => {\n\t$0\n});
fet¦pedir datos¦const r = await fetch('\${1:https://}');\nconst \${2:datos} = await r.json();$0
esp¦esperar un tiempo¦setTimeout(() => {\n\t$0\n}, \${1:1000});
even¦escuchar un evento¦\${1:elemento}.addEventListener('\${2:click}', (e) => {\n\t$0\n});
qs¦elegir elemento¦document.querySelector('$1')$0`;
const RECORTES={
python:`if¦si se cumple¦if \${1:condición}:\n\t$0
ife¦si / si no¦if \${1:condición}:\n\t$2\nelse:\n\t$0
elif¦si no, si¦elif \${1:condición}:\n\t$0
else¦si no¦else:\n\t$0
for¦recorrer¦for \${1:x} in \${2:lista}:\n\t$0
forr¦repetir contando¦for \${1:i} in range(\${2:10}):\n\t$0
fore¦recorrer con índice¦for \${1:i}, \${2:x} in enumerate(\${3:lista}):\n\t$0
while¦mientras¦while \${1:condición}:\n\t$0
def¦función¦def \${1:nombre}(\${2}):\n\t$0
defd¦función documentada¦def \${1:nombre}(\${2}) -> \${3:None}:\n\t"""\${4:Qué hace.}"""\n\t$0
adef¦función asíncrona¦async def \${1:nombre}(\${2}):\n\t$0
class¦clase¦class \${1:Nombre}:\n\tdef __init__(self\${2}):\n\t\t$0
data¦clase de datos¦from dataclasses import dataclass\n\n\n@dataclass\nclass \${1:Nombre}:\n\t\${2:campo}: \${3:str}$0
try¦intentar y atrapar error¦try:\n\t$1\nexcept \${2:Exception} as \${3:e}:\n\t$0
with¦abrir y cerrar¦with \${1:open(\${2:ruta})} as \${3:f}:\n\t$0
main¦programa principal¦def main():\n\t$0\n\n\nif __name__ == "__main__":\n\tmain()
prop¦propiedad¦@property\ndef \${1:nombre}(self):\n\treturn self._$1$0
match¦según el valor¦match \${1:valor}:\n\tcase \${2:1}:\n\t\t$0\n\tcase _:\n\t\tpass
lc¦lista por comprensión¦[\${1:x} for $1 in \${2:lista}]$0
pr¦mostrar¦print(f"\${1:{valor}}")$0`,
javascript:JSR,
typescript:JSR+`
int¦interfaz¦interface \${1:Nombre} {\n\t\${2:campo}: \${3:string};$0\n}
type¦tipo¦type \${1:Nombre} = $0;
enum¦enumeración¦enum \${1:Nombre} {\n\t$0\n}`,
c:C_BASE+C_FOR+`
main¦programa principal¦#include <stdio.h>\n\nint main(void)\n{\n\t$0\n\treturn 0;\n}
inc¦incluir¦#include <\${1:stdio.h}>$0
struct¦estructura¦typedef struct {\n\t$0\n} \${1:Nombre};
fun¦función¦\${1:void} \${2:nombre}(\${3:void})\n{\n\t$0\n}
guard¦proteger encabezado¦#ifndef \${1:ARCHIVO_H}\n#define $1\n\n$0\n\n#endif
pf¦mostrar¦printf("\${1:%d}\\\\n", \${2:x});$0
mal¦pedir memoria¦\${1:int} *\${2:p} = malloc(\${3:n} * sizeof *$2);\nif (!$2) {\n\t$0\n}`,
cpp:C_BASE+C_FOR+`
main¦programa principal¦#include <iostream>\n\nint main()\n{\n\t$0\n\treturn 0;\n}
inc¦incluir¦#include <\${1:iostream}>$0
forr¦recorrer¦for (const auto& \${1:x} : \${2:lista}) {\n\t$0\n}
class¦clase¦class \${1:Nombre} {\npublic:\n\t$1();\n\nprivate:\n\t$0\n};
struct¦estructura¦struct \${1:Nombre} {\n\t$0\n};
try¦intentar y atrapar error¦try {\n\t$1\n} catch (const std::exception& \${2:e}) {\n\t$0\n}
co¦mostrar¦std::cout << \${1:x} << '\\\\n';$0
fun¦función¦\${1:void} \${2:nombre}(\${3})\n{\n\t$0\n}
tem¦plantilla¦template <typename \${1:T}>\n$0
lam¦función anónima¦[\${1:&}](\${2}) { $0 }`,
java:C_BASE+C_FOR+TRY.replace('${2:e}','Exception ${2:e}')+`
main¦programa principal¦public static void main(String[] args) {\n\t$0\n}
class¦clase¦public class \${1:Nombre} {\n\t$0\n}
fore¦recorrer¦for (\${1:String} \${2:x} : \${3:lista}) {\n\t$0\n}
sout¦mostrar¦System.out.println($0);
met¦método¦public \${1:void} \${2:nombre}(\${3}) {\n\t$0\n}
rec¦registro¦public record \${1:Nombre}(\${2}) {}$0`,
csharp:C_BASE+C_FOR+TRY.replace('${2:e}','Exception ${2:e}')+`
fore¦recorrer¦foreach (var \${1:x} in \${2:lista})\n{\n\t$0\n}
class¦clase¦public class \${1:Nombre}\n{\n\t$0\n}
prop¦propiedad¦public \${1:string} \${2:Nombre} { get; set; }$0
cw¦mostrar¦Console.WriteLine($0);
main¦programa principal¦static void Main(string[] args)\n{\n\t$0\n}`,
php:C_BASE.replace(/\$\{1:(condición|valor)\}/g,'\\$$$${1:x}')+`
for¦repetir contando¦for (\\$\${1:i} = 0; \\$$1 < \${2:n}; \\$$1++) {\n\t$0\n}
fore¦recorrer¦foreach (\\$\${1:lista} as \\$\${2:x}) {\n\t$0\n}
forek¦recorrer con clave¦foreach (\\$\${1:lista} as \\$\${2:k} => \\$\${3:v}) {\n\t$0\n}
fun¦función¦function \${1:nombre}(\${2}) {\n\t$0\n}
class¦clase¦class \${1:Nombre}\n{\n\tpublic function __construct(\${2})\n\t{\n\t\t$0\n\t}\n}
try¦intentar y atrapar error¦try {\n\t$1\n} catch (\${2:Exception} \\$e) {\n\t$0\n}
php¦abrir PHP¦<?php\n$0
ec¦mostrar¦echo $0;`,
go:`if¦si se cumple¦if \${1:condición} {\n\t$0\n}
ife¦si / si no¦if \${1:condición} {\n\t$2\n} else {\n\t$0\n}
iferr¦si hubo error¦if err != nil {\n\t\${1:return err}\n}$0
for¦repetir contando¦for \${1:i} := 0; $1 < \${2:n}; $1++ {\n\t$0\n}
forr¦recorrer¦for \${1:_}, \${2:x} := range \${3:lista} {\n\t$0\n}
func¦función¦func \${1:nombre}(\${2}) \${3:error} {\n\t$0\n}
main¦programa principal¦package main\n\nimport "fmt"\n\nfunc main() {\n\tfmt.Println($0)\n}
struct¦estructura¦type \${1:Nombre} struct {\n\t$0\n}
inter¦interfaz¦type \${1:Nombre} interface {\n\t$0\n}
switch¦según el valor¦switch \${1:x} {\ncase \${2:1}:\n\t$0\ndefault:\n}
go¦en paralelo¦go func() {\n\t$0\n}()
pl¦mostrar¦fmt.Println($0)`,
rust:`if¦si se cumple¦if \${1:condición} {\n\t$0\n}
ife¦si / si no¦if \${1:condición} {\n\t$2\n} else {\n\t$0\n}
iflet¦si coincide¦if let \${1:Some(x)} = \${2:valor} {\n\t$0\n}
for¦recorrer¦for \${1:x} in \${2:0..10} {\n\t$0\n}
while¦mientras¦while \${1:condición} {\n\t$0\n}
loop¦sin fin¦loop {\n\t$0\n}
match¦según el valor¦match \${1:x} {\n\t\${2:_} => $0,\n}
fn¦función¦fn \${1:nombre}(\${2}) -> \${3:()} {\n\t$0\n}
main¦programa principal¦fn main() {\n\t$0\n}
struct¦estructura¦#[derive(Debug, Clone)]\nstruct \${1:Nombre} {\n\t$0\n}
enum¦enumeración¦enum \${1:Nombre} {\n\t$0\n}
impl¦métodos¦impl \${1:Nombre} {\n\t$0\n}
pl¦mostrar¦println!("\${1:{\\}}", \${2:x});$0
test¦prueba¦#[test]\nfn \${1:nombre}() {\n\tassert_eq!($0);\n}`,
ruby:`if¦si se cumple¦if \${1:condición}\n\t$0\nend
ife¦si / si no¦if \${1:condición}\n\t$2\nelse\n\t$0\nend
unless¦a menos que¦unless \${1:condición}\n\t$0\nend
while¦mientras¦while \${1:condición}\n\t$0\nend
each¦recorrer¦\${1:lista}.each do |\${2:x}|\n\t$0\nend
def¦método¦def \${1:nombre}(\${2})\n\t$0\nend
class¦clase¦class \${1:Nombre}\n\tdef initialize(\${2})\n\t\t$0\n\tend\nend
begin¦intentar y atrapar error¦begin\n\t$1\nrescue \${2:StandardError} => e\n\t$0\nend
case¦según el valor¦case \${1:x}\nwhen \${2:1}\n\t$0\nend`,
lua:`if¦si se cumple¦if \${1:condición} then\n\t$0\nend
ife¦si / si no¦if \${1:condición} then\n\t$2\nelse\n\t$0\nend
for¦repetir contando¦for \${1:i} = 1, \${2:10} do\n\t$0\nend
forp¦recorrer¦for \${1:k}, \${2:v} in pairs(\${3:t}) do\n\t$0\nend
while¦mientras¦while \${1:condición} do\n\t$0\nend
fun¦función¦local function \${1:nombre}(\${2})\n\t$0\nend
repeat¦repetir hasta¦repeat\n\t$0\nuntil \${1:condición}`,
shell:`if¦si se cumple¦if [[ \${1:condición} ]]; then\n\t$0\nfi
ife¦si / si no¦if [[ \${1:condición} ]]; then\n\t$2\nelse\n\t$0\nfi
for¦recorrer¦for \${1:x} in \${2:*}; do\n\t$0\ndone
fori¦repetir contando¦for ((\${1:i} = 0; $1 < \${2:10}; $1++)); do\n\t$0\ndone
while¦mientras¦while \${1:true}; do\n\t$0\ndone
leer¦leer líneas¦while IFS= read -r \${1:linea}; do\n\t$0\ndone < "\${2:archivo}"
case¦según el valor¦case "\${1:\\$1}" in\n\t\${2:a}) $0 ;;\n\t*) ;;\nesac
fun¦función¦\${1:nombre}() {\n\t$0\n}
bash¦inicio de script¦#!/usr/bin/env bash\nset -euo pipefail\n\n$0`,
sql:`sel¦consultar¦SELECT \${1:*} FROM \${2:tabla} WHERE \${3:condición};$0
ins¦agregar¦INSERT INTO \${1:tabla} (\${2:columnas}) VALUES (\${3:valores});$0
upd¦cambiar¦UPDATE \${1:tabla} SET \${2:columna} = \${3:valor} WHERE \${4:condición};$0
del¦borrar¦DELETE FROM \${1:tabla} WHERE \${2:condición};$0
crear¦crear tabla¦CREATE TABLE \${1:tabla} (\n\tid INTEGER PRIMARY KEY,\n\t\${2:nombre} TEXT NOT NULL$0\n);
join¦unir tablas¦JOIN \${1:tabla} ON \${2:a.id} = \${3:b.id}$0`,
html:`html5¦página completa¦<!doctype html>\n<html lang="\${1:es}">\n<head>\n\t<meta charset="utf-8">\n\t<meta name="viewport" content="width=device-width, initial-scale=1">\n\t<title>\${2:Mi página}</title>\n\t<link rel="stylesheet" href="\${3:estilo.css}">\n</head>\n<body>\n\t$0\n</body>\n</html>
tabla¦tabla¦<table>\n\t<tr><th>\${1:Nombre}</th></tr>\n\t<tr><td>$0</td></tr>\n</table>
forma¦formulario¦<form action="$1" method="post">\n\t<label>\${2:Nombre} <input name="\${3:nombre}"></label>\n\t<button>\${4:Enviar}</button>\n</form>$0`,
css:`flex¦fila flexible¦display: flex;\nalign-items: \${1:center};\njustify-content: \${2:space-between};\ngap: \${3:1rem};$0
rejilla¦cuadrícula¦display: grid;\ngrid-template-columns: repeat(auto-fit, minmax(\${1:220px}, 1fr));\ngap: \${2:1rem};$0
media¦según el ancho¦@media (max-width: \${1:700px}) {\n\t$0\n}
anim¦animación¦@keyframes \${1:nombre} {\n\tfrom { $2 }\n\tto { $0 }\n}`,
kotlin:C_BASE.replace(/switch[^]*$/,'')+`for¦recorrer¦for (\${1:x} in \${2:lista}) {\n\t$0\n}
when¦según el valor¦when (\${1:x}) {\n\t\${2:1} -> $0\n\telse -> {}\n}
fun¦función¦fun \${1:nombre}(\${2}): \${3:Unit} {\n\t$0\n}
main¦programa principal¦fun main() {\n\t$0\n}
data¦clase de datos¦data class \${1:Nombre}(val \${2:campo}: \${3:String})$0`,
swift:`if¦si se cumple¦if \${1:condición} {\n\t$0\n}
iflet¦si existe¦if let \${1:x} = \${2:valor} {\n\t$0\n}
guard¦salir si falta¦guard let \${1:x} = \${2:valor} else { return }$0
for¦recorrer¦for \${1:x} in \${2:lista} {\n\t$0\n}
func¦función¦func \${1:nombre}(\${2}) -> \${3:Void} {\n\t$0\n}
struct¦estructura¦struct \${1:Nombre} {\n\t$0\n}`,
dart:C_BASE+C_FOR+`
main¦programa principal¦void main() {\n\t$0\n}
class¦clase¦class \${1:Nombre} {\n\t$1(\${2});\n\n\t$0\n}`,
markdown:`tabla¦tabla¦| \${1:Uno} | \${2:Dos} |\n| --- | --- |\n| $0 |  |
cod¦bloque de código¦\`\`\`\${1:python}\n$0\n\`\`\`
enl¦enlace¦[\${1:texto}](\${2:https://})$0
img¦imagen¦![\${1:descripción}](\${2:imagen.png})$0
tarea¦lista de tareas¦- [ ] $0`,
pascal:`if¦si se cumple¦if \${1:condición} then\nbegin\n\t$0\nend;
for¦repetir contando¦for \${1:i} := 1 to \${2:10} do\nbegin\n\t$0\nend;
main¦programa principal¦program \${1:Nombre};\nbegin\n\t$0\nend.`,
r:`fun¦función¦\${1:nombre} <- function(\${2}) {\n\t$0\n}
if¦si se cumple¦if (\${1:condición}) {\n\t$0\n}
for¦recorrer¦for (\${1:x} in \${2:lista}) {\n\t$0\n}`,
latex:`doc¦documento completo¦\\\\documentclass{\${1:article}}\n\\\\usepackage[spanish]{babel}\n\\\\title{\${2:Título}}\n\\\\begin{document}\n\\\\maketitle\n$0\n\\\\end{document}
beg¦entorno¦\\\\begin{\${1:itemize}}\n\t$0\n\\\\end{$1}
sec¦sección¦\\\\section{$1}\n$0`,
dockerfile:`py¦imagen de Python¦FROM python:3.13-slim\nWORKDIR /app\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\nCOPY . .\nCMD ["python", "\${1:main.py}"]$0`,
};
for(const l of['scss','less'])RECORTES[l]=RECORTES.css;RECORTES['objective-c']=RECORTES.c;RECORTES.scala=RECORTES.groovy=RECORTES.java;for(const l of['vue','svelte'])RECORTES[l]=RECORTES.html;
/* con qué empieza un archivo nuevo */
const PLANTILLA={c:'main',cpp:'main',html:'html5',go:'main',rust:'main',shell:'bash',php:'php',kotlin:'main',dart:'main',pascal:'main',latex:'doc',java:'@public class ${1:Main} {\n\tpublic static void main(String[] args) {\n\t\t$0\n\t}\n}'};
function recortes(l){return(RECORTES[l]||'').split(/\n(?=[a-z5]+¦)/).filter(Boolean).map(x=>{const[n,d,...t]=x.split('¦');return{n,d,t:t.join('¦')}})}
