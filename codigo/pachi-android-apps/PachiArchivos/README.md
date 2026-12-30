# PachiArchivos

Administrador de archivos con miniaturas y visor. De Israel G. Bistrain y Pachi. Software libre, GNU GPL v3. Android 11 o superior.

- **Ver:** miniaturas de fotos, videos, RAW, PDF, música y APK. Fotos con zoom y videos dentro de la app.
- **Organizar:** copiar, mover, cambiar nombre, crear carpetas, buscar, ordenar y papelera.
- **ZIP:** ver el contenido, extraer y comprimir. Todavía no abre ZIP con contraseña.
- **Seguridad:** nunca encima archivos, y al mover entre discos borra el original solo con la copia completa.
- **Permisos:** acceso a todos los archivos, avisos e instalar APK. No usa internet.

Es parte de la familia de apps Pachi. En Opciones se elige el estilo (Terminal, con 8 colores, o Punto) y puede aplicarse a todas a la vez.

## Compilar

Abre la carpeta en Android Studio, espera a que sincronice y pulsa Run. No usa bibliotecas externas. El APK publicado se armó sin Gradle; el proyecto Gradle no se ha probado.

Para que las apps compartan el estilo deben estar firmadas con la misma llave.

## Código

- `app/src/main/java`: parte nativa en Kotlin. La carpeta `comun` es igual en todas las apps de la familia.
- `app/src/main/assets`: interfaz.

## Créditos

Tipografías Figtree y JetBrains Mono (SIL OFL 1.1; las licencias están en `assets`). Material Files sirvió de referencia de funciones; el código es propio.
