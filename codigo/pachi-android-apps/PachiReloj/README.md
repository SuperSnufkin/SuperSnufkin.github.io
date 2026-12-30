# PachiReloj

Reloj con alarmas, recordatorios, cronómetro, temporizador y widget. De Israel G. Bistrain y Pachi. Software libre, GNU GPL v3. Android 10 o superior.

- **Alarmas:** repetición por días, nombre, tu propia música, volumen gradual, vibración y posponer. Se reprograman solas al reiniciar.
- **Recordatorios:** una vez, cada día, semana, mes o año.
- **Cronómetro y temporizador:** siguen aunque cierres la app.
- **Widget:** hora, fecha y próxima alarma.
- **Permisos:** alarmas exactas, avisos, pantalla completa, inicio con el teléfono y vibración. No usa internet.

Es parte de la familia de apps Pachi. En Opciones se elige el estilo (Terminal, con 8 colores, o Punto) y puede aplicarse a todas a la vez.

## Compilar

Abre la carpeta en Android Studio, espera a que sincronice y pulsa Run. No usa bibliotecas externas. El APK publicado se armó sin Gradle; el proyecto Gradle no se ha probado.

Para que las apps compartan el estilo deben estar firmadas con la misma llave.

## Código

- `app/src/main/java`: parte nativa en Kotlin. La carpeta `comun` es igual en todas las apps de la familia.
- `app/src/main/assets`: interfaz.

## Créditos

Tipografías Figtree y JetBrains Mono (SIL OFL 1.1; las licencias están en `assets`). Fossify sirvió de referencia de funciones; el código es propio.
