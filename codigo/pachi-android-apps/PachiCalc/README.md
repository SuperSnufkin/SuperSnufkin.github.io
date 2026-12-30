# PachiCalc

Calculadora básica y científica con finanzas personales sencillas. De Israel G. Bistrain y Pachi. Software libre, GNU GPL v3. Android 8.0 o superior.

- **Básica y científica:** paréntesis, porcentajes, potencias, raíces, logaritmos, trigonometría en grados o radianes, factorial e historial.
- **Finanzas:** dices cuánto tienes y anotas lo que gastas o ganas, con nota, fecha y cuenta. Resumen del mes, corrección de saldo, ocultar cantidades, respaldo en JSON y exportación a CSV.
- **Permisos:** ninguno del sistema. No usa internet.

Es parte de la familia de apps Pachi. En Opciones se elige el estilo (Terminal, con 8 colores, o Punto) y puede aplicarse a todas a la vez.

## Compilar

Abre la carpeta en Android Studio, espera a que sincronice y pulsa Run. No usa bibliotecas externas. El APK publicado se armó sin Gradle; el proyecto Gradle no se ha probado.

Para que las apps compartan el estilo deben estar firmadas con la misma llave.

## Código

- `app/src/main/java`: parte nativa en Kotlin. La carpeta `comun` es igual en todas las apps de la familia.
- `app/src/main/assets`: interfaz.

## Créditos

Tipografías Figtree y JetBrains Mono (SIL OFL 1.1; las licencias están en `assets`). Fossify sirvió de referencia de funciones; el código es propio.
