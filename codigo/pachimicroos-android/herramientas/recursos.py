"""Genera iconos, widgets y el icono de la app con los mismos trazos que la interfaz."""
import json, os
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "src", "main")
R = os.path.join(B, "res")
s = open(os.path.join(B, "assets/ui/iconos.js"), encoding="utf-8").read()
IC = json.loads(s[s.index("{"):s.rindex("}") + 1])
A = 'xmlns:android="http://schemas.android.com/apk/res/android"'
CAB = '<?xml version="1.0" encoding="utf-8"?>\n'

def pon(r, t):
    r = os.path.join(R, r); os.makedirs(os.path.dirname(r), exist_ok=True); open(r, "w", encoding="utf-8").write(CAB + t + "\n")

def trazo(d, c="#FFFFFFFF", g=2): return f'<path android:pathData="{d}" android:strokeColor="{c}" android:strokeWidth="{g}" android:strokeLineCap="round" android:strokeLineJoin="round"/>'
for k in "reloj clima calendario musica haiku lapiz puente cuad play pausa sig ant editor grabadora camara buscar pomodoro campana sol nube gota rayo luna hielo radio ok recargar sube inicio".split():
    if k not in IC: print("falta", k); continue
    pon(f"drawable/i_{k}.xml", f'<vector {A} android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">{trazo(IC[k])}</vector>')
pon("drawable/ic_aviso.xml", f'<vector {A} android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">{trazo("M4 6l6 6-6 6", g=2.6)}{trazo("M12 18h8", g=2.6)}</vector>')
for k in ("editor", "grabadora", "camara"):
    pon(f"drawable/a_{k}.xml", f'<vector {A} android:width="48dp" android:height="48dp" android:viewportWidth="48" android:viewportHeight="48"><path android:fillColor="#08130c" android:pathData="M24 2a22 22 0 1 0 0 44a22 22 0 1 0 0 -44z"/><group android:translateX="12" android:translateY="12">{trazo(IC[k], "#3DFF7A")}</group></vector>')
# Icono: la terminal verde de siempre, centrada en la zona segura.
def icono(a, g): t = f'android:fillColor="#00000000" android:strokeLineCap="round" android:strokeLineJoin="round"'; return f'<vector {A} android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108"><path android:fillColor="#00000000" android:pathData="M32,32 L76,32 L76,76 L32,76 Z" android:strokeColor="{a}" android:strokeWidth="2.5"/><path {t} android:pathData="M40,44 L52,54 L40,64" android:strokeColor="{g}" android:strokeWidth="5"/><path {t} android:pathData="M56,64 L68,64" android:strokeColor="{g}" android:strokeWidth="5"/></vector>'
pon("drawable/icono_frente.xml", icono("#ff00aa00", "#ff00ff00"))
pon("drawable/icono_mono.xml", icono("#ffffffff", "#ffffffff"))
pon("mipmap-anydpi-v26/icono.xml", f'<adaptive-icon {A}><background android:drawable="@color/icono"/><foreground android:drawable="@drawable/icono_frente"/><monochrome android:drawable="@drawable/icono_mono"/></adaptive-icon>')
pon("values/icono.xml", '<resources><color name="icono">#000000</color></resources>')
# Widgets
pon("drawable/w_fondo.xml", f'<shape {A}><solid android:color="#FFFFFF"/><corners android:radius="22dp"/></shape>')
pon("drawable/w_boton.xml", f'<ripple {A} android:color="#40FFFFFF"><item android:id="@android:id/mask"><shape><solid android:color="#FFF"/><corners android:radius="24dp"/></shape></item></ripple>')
GR = 'android:layout_gravity="center"'; W = 'android:layout_width'; H = 'android:layout_height'
MO = 'android:fontFamily="monospace" android:textColor="#FFF" android:includeFontPadding="false"'; UNA = 'android:maxLines="1" android:ellipsize="end"'
def ico(i, z=18, x=""): return f'<ImageView android:id="@+id/{i}" {W}="{z}dp" {H}="{z}dp" android:importantForAccessibility="no" {x}/>'
def bot(i, d, src, z=44, x=""): return f'<ImageView android:id="@+id/{i}" {W}="{z}dp" {H}="48dp" android:background="@drawable/w_boton" android:scaleType="center" android:src="@drawable/i_{src}" android:contentDescription="{d}" {x}/>'
pon("layout/w_caja.xml", f'''<FrameLayout {A} android:id="@android:id/background" {W}="match_parent" {H}="match_parent" android:clipToOutline="true" android:background="@android:color/transparent">
<ImageView android:id="@+id/fondo" {W}="match_parent" {H}="match_parent" android:scaleType="fitXY" android:src="@drawable/w_fondo" android:importantForAccessibility="no"/>
<LinearLayout android:id="@+id/filas" {W}="match_parent" {H}="match_parent" android:orientation="vertical" android:gravity="center_vertical" android:paddingLeft="16dp" android:paddingRight="16dp" android:paddingTop="10dp" android:paddingBottom="10dp"/></FrameLayout>''')
def fila(n, c, x="", p=5): pon(f"layout/w_{n}.xml", f'<LinearLayout {A} android:id="@+id/fila" {W}="match_parent" {H}="wrap_content" android:orientation="horizontal" android:gravity="center_vertical" android:paddingTop="{p}dp" android:paddingBottom="{p}dp" {x}>{c}</LinearLayout>')
fila("f_hora", f'''<LinearLayout {W}="0dp" {H}="wrap_content" android:layout_weight="1" android:orientation="vertical">
<TextClock android:id="@+id/hora" {W}="wrap_content" {H}="wrap_content" android:format12Hour="H:mm" android:format24Hour="H:mm" android:textSize="42sp" android:textStyle="bold" {MO}/>
<TextClock android:id="@+id/dia" {W}="wrap_content" {H}="wrap_content" android:format12Hour="EEEE, d 'de' MMMM" android:format24Hour="EEEE, d 'de' MMMM" android:textSize="13sp" android:layout_marginTop="3dp" {UNA} {MO}/></LinearLayout>
<LinearLayout {W}="wrap_content" {H}="wrap_content" android:orientation="vertical" android:gravity="end">
<TextView android:id="@+id/bistrain" {W}="wrap_content" {H}="wrap_content" android:textSize="17sp" android:textStyle="bold" {UNA} {MO}/>
<LinearLayout android:id="@+id/clima" {W}="wrap_content" {H}="wrap_content" android:orientation="horizontal" android:gravity="center_vertical" android:layout_marginTop="6dp">{ico("clima_i", 17, 'android:layout_marginEnd="5dp"')}<TextView android:id="@+id/clima_t" {W}="wrap_content" {H}="wrap_content" android:textSize="15sp" android:textStyle="bold" {MO}/></LinearLayout></LinearLayout>''')
fila("f_linea", ico("i") + f'''<LinearLayout {W}="0dp" {H}="wrap_content" android:layout_weight="1" android:layout_marginStart="10dp" android:orientation="vertical"><TextView android:id="@+id/t" {W}="match_parent" {H}="wrap_content" android:textSize="14sp" android:textStyle="bold" {UNA} {MO}/><TextView android:id="@+id/s" {W}="match_parent" {H}="wrap_content" android:textSize="12sp" android:layout_marginTop="3dp" android:visibility="gone" {UNA} {MO}/></LinearLayout>''')
fila("f_musica", f'''<ImageView android:id="@+id/arte" {W}="48dp" {H}="48dp" android:scaleType="centerCrop" android:importantForAccessibility="no"/><LinearLayout {W}="0dp" {H}="wrap_content" android:layout_weight="1" android:layout_marginStart="10dp" android:orientation="vertical"><TextView android:id="@+id/t" {W}="match_parent" {H}="wrap_content" android:textSize="14sp" android:textStyle="bold" {UNA} {MO}/><TextView android:id="@+id/s" {W}="match_parent" {H}="wrap_content" android:textSize="12sp" android:layout_marginTop="3dp" {UNA} {MO}/></LinearLayout>{bot("ant", "Anterior", "ant", 40)}{bot("play", "Tocar o pausar", "play", 44)}{bot("sig", "Siguiente", "sig", 40)}''', p=2)
fila("f_haiku", f'<TextView android:id="@+id/t" {W}="match_parent" {H}="wrap_content" android:fontFamily="serif" android:textSize="16sp" android:lineSpacingMultiplier="1.25" android:gravity="center" android:textColor="#FFF"/>')
fila("f_nota", f'<TextView android:id="@+id/t" {W}="match_parent" {H}="wrap_content" android:textSize="14sp" android:maxLines="5" android:ellipsize="end" {MO}/>')
fila("f_botones", "".join(f'<FrameLayout {W}="0dp" {H}="wrap_content" android:layout_weight="1">{bot("b" + str(i), n, k, 48, GR)}</FrameLayout>' for i, (k, n) in enumerate([("editor", "Escribir"), ("grabadora", "Dictar"), ("camara", "Cámara"), ("puente", "Puente"), ("buscar", "Buscar")])), p=0)
fila("f_pomo", f'''<LinearLayout {W}="0dp" {H}="wrap_content" android:layout_weight="1" android:orientation="vertical"><TextView android:id="@+id/s" {W}="match_parent" {H}="wrap_content" android:textSize="12sp" {UNA} {MO}/><Chronometer android:id="@+id/cuenta" {W}="wrap_content" {H}="wrap_content" android:textSize="30sp" android:textStyle="bold" android:countDown="true" {MO}/><TextView android:id="@+id/quieto" {W}="wrap_content" {H}="wrap_content" android:textSize="30sp" android:textStyle="bold" {MO}/></LinearLayout>{bot("play", "Empezar o pausar", "play", 52)}''', p=2)
fila("f_puente", ico("i", 22) + f'''<LinearLayout {W}="0dp" {H}="wrap_content" android:layout_weight="1" android:layout_marginStart="10dp" android:orientation="vertical"><TextView android:id="@+id/t" {W}="match_parent" {H}="wrap_content" android:textSize="14sp" android:textStyle="bold" {UNA} {MO}/><TextView android:id="@+id/s" {W}="match_parent" {H}="wrap_content" android:textSize="12sp" android:layout_marginTop="3dp" {UNA} {MO}/></LinearLayout>{bot("ya", "Poner al día", "recargar", 48)}''', p=2)
T = {"mio": (4, 2, 250, 110), "hora": (4, 1, 250, 56), "musica": (4, 1, 250, 56), "haiku": (4, 2, 180, 100), "agenda": (4, 2, 180, 100), "botones": (4, 1, 250, 50), "pomo": (3, 1, 160, 56), "puente": (3, 1, 180, 56)}
D = {"mio": "Tú eliges qué lleva: hora, clima, agenda, música, haikú, nota y botones", "hora": "Hora, hora Bistrain, fecha y clima", "musica": "Lo que suena, con sus botones", "haiku": "Uno de tus haikús cada día", "agenda": "Tus notas de hoy y la próxima alarma", "botones": "Escribir, dictar, cámara, puente y buscar", "pomo": "Empieza y pausa tu pomodoro", "puente": "Cómo va tu computadora"}
pon("values/widgets.xml", "<resources>" + "".join(f'<string name="wd_{k}">{v}</string>' for k, v in D.items()) + "</resources>")
for k, (cw, ch, w, h) in T.items():
    c = f' android:configure="org.supersnufkin.pachimicroos.Principal"' if 0 else ""
    pon(f"xml/w_{k}.xml", f'<appwidget-provider {A} android:minWidth="{w}dp" android:minHeight="{h}dp" android:minResizeWidth="120dp" android:minResizeHeight="40dp" android:targetCellWidth="{cw}" android:targetCellHeight="{ch}" android:updatePeriodMillis="1800000" android:initialLayout="@layout/w_caja" android:previewImage="@drawable/p_{k}" android:resizeMode="horizontal|vertical" android:widgetCategory="home_screen" android:description="@string/wd_{k}"{c}/>')
    pon(f"drawable/p_{k}.xml", f'<layer-list {A}><item><shape><solid android:color="#08130c"/><corners android:radius="22dp"/><size android:width="220dp" android:height="{110 if ch > 1 else 60}dp"/></shape></item><item android:gravity="center" android:width="34dp" android:height="34dp" android:drawable="@drawable/v_{k}"/></layer-list>')
    i = {"mio": "inicio", "hora": "reloj", "agenda": "calendario", "botones": "cuad", "pomo": "pomodoro"}.get(k, k)
    pon(f"drawable/v_{k}.xml", f'<vector {A} android:width="34dp" android:height="34dp" android:viewportWidth="24" android:viewportHeight="24">{trazo(IC[i], "#3DFF7A")}</vector>')
