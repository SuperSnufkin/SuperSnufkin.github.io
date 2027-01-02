package org.supersnufkin.pachimicroos

import android.app.Activity
import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.Icon
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.MediaPlayer
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.UserManager
import android.os.VibrationEffect
import android.os.Vibrator
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

/** Alarmas, temporizador, pomodoro y notas con hora. Todo se copia a un lugar legible antes de desbloquear, para que nada falle tras un reinicio. */
object Reloj {
    private val c get() = Pachi.app
    private val pr by lazy { c.createDeviceProtectedStorageContext().getSharedPreferences("reloj", Context.MODE_PRIVATE) }
    fun abierto() = c.getSystemService(UserManager::class.java).isUserUnlocked
    fun crudo(s: String) = when (s) { "campanas" -> R.raw.campanas; "terminal" -> R.raw.terminal; else -> R.raw.amanecer }
    private fun o(k: String) = try { JSONObject(pr.getString(k, "{}")!!) } catch (e: Exception) { JSONObject() }
    private fun l(k: String) = try { JSONArray(pr.getString(k, "[]")!!) } catch (e: Exception) { JSONArray() }
    private fun pon(k: String, v: Any) = pr.edit().putString(k, v.toString()).commit()

    /** Próxima vez que toca. Días: bit 0 = lunes … bit 6 = domingo; 0 = una sola vez. */
    fun proxima(h: Int, m: Int, dias: Int, ahora: Long, z: ZoneId = ZoneId.systemDefault()): Long {
        val a = Instant.ofEpochMilli(ahora).atZone(z)
        for (d in 0..7) { val f = a.toLocalDate().plusDays(d.toLong()); if (dias != 0 && dias and (1 shl (f.dayOfWeek.value - 1)) == 0) continue; val t = ZonedDateTime.of(f, LocalTime.of(h, m), z).toInstant().toEpochMilli(); if (t > ahora) return t }
        return ahora + 86_400_000L
    }
    fun hora(t: Long) = java.text.SimpleDateFormat("H:mm", Pachi.ES).format(java.util.Date(t))

    /** Se llama cuando algo cambió en la app. */
    @Synchronized fun programa() {
        if (abierto()) { pon("alarmas", Datos.lista("alarmas")); pon("timer", Datos.obj("timer")); pon("pomodoro", Datos.obj("pomodoro").apply { remove("tareas"); remove("hechos") }); pon("colores", Datos.obj("colores")); pon("notas", notas()) }
        agenda(); val t = o("timer").optLong("fin"); Avisos.timer(c, t)
    }
    private fun notas(): JSONArray { val k = Datos.obj("calendario"); val r = JSONArray(); val hoy = LocalDate.now(); for (d in 0..13L) { val dia = hoy.plusDays(d).toString(); k.optJSONArray(dia)?.objs()?.forEach { n -> val h = n.optString("h"); if (!n.optBoolean("ok") && Regex("\\d\\d:\\d\\d").matches(h)) r.put(jo("k" to "$dia $h ${n.optString("t")}", "dia" to dia, "h" to h, "t" to n.optString("t"), "en" to LocalDate.parse(dia).atTime(LocalTime.parse(h)).atZone(ZoneId.systemDefault()).toInstant().toEpochMilli())) } }; return r }

    /** Todo lo que viene: {k, id, t, …}. */
    private fun viene(ahora: Long): List<JSONObject> = buildList {
        val po = o("pospuestas")
        for (a in l("alarmas").objs()) { val id = a.optInt("id"); val s = po.optLong("$id"); if (s > 0) add(JSONObject(a.toString()).put("k", "alarma").put("t", s).put("pos1", true)); if (a.optBoolean("on")) add(JSONObject(a.toString()).put("k", "alarma").put("t", proxima(a.optInt("h"), a.optInt("m"), a.optInt("dias"), ahora))) }
        o("timer").optLong("fin").let { if (it > 0) add(jo("k" to "timer", "t" to it)) }
        o("pomodoro").let { if (it.optLong("fin") > 0) add(jo("k" to "pomo", "t" to it.getLong("fin"), "fase" to it.optInt("fase"), "n" to it.optInt("n"))) }
        val ya = o("avisadas"); for (n in l("notas").objs()) { val en = n.getLong("en"); if (en <= ahora || ya.has(n.getString("k"))) continue; add(jo("k" to "nota", "t" to (if (en - 600_000 > ahora) en - 600_000 else en), "nota" to n)) }
    }
    private fun pi(k: String, n: Int) = PendingIntent.getBroadcast(c, n, Intent(c, Receptor::class.java).setAction("toca.$k"), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    @Synchronized fun agenda(ahora: Long = System.currentTimeMillis()) {
        val am = c.getSystemService(AlarmManager::class.java); val v = viene(ahora).sortedBy { it.getLong("t") }; pon("toca", ja(v))
        val a = v.firstOrNull { it.getString("k") == "alarma" }; val b = v.firstOrNull { it.getString("k") != "alarma" }
        val puede = Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms()
        if (a == null) am.cancel(pi("alarma", 1)) else if (puede) am.setAlarmClock(AlarmManager.AlarmClockInfo(a.getLong("t"), Avisos.abre(c, "reloj", 33)), pi("alarma", 1)) else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, a.getLong("t"), pi("alarma", 1))
        if (b == null) am.cancel(pi("otro", 2)) else if (puede) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, b.getLong("t"), pi("otro", 2)) else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, b.getLong("t"), pi("otro", 2))
    }
    /** Llegó una hora: suena lo que toca y se prepara lo que sigue. */
    @Synchronized fun toca() {
        val ya = System.currentTimeMillis(); val (v, resto) = l("toca").objs().partition { it.getLong("t") <= ya + 900 }
        if (v.isNotEmpty()) pon("toca", ja(resto))
        for (x in v) { val tarde = ya - x.getLong("t") > 15 * 60_000
            when (x.getString("k")) {
                "alarma" -> { val id = x.optInt("id"); val po = o("pospuestas"); po.remove("$id"); pon("pospuestas", po)
                    if (x.optInt("dias") == 0 && !x.optBoolean("pos1")) apaga(id)
                    if (tarde) Avisos.perdida(c, x.optString("nombre").ifEmpty { "Alarma" }, x.getLong("t")) else Sonando.empieza(c, x.put("tipo", "alarma")) }
                "timer" -> { pon("timer", o("timer").put("fin", 0).put("resta", 0)); if (abierto()) Datos.cambia("timer") { it.put("fin", 0).put("resta", 0) }; Avisos.timer(c, 0); if (tarde) Avisos.perdida(c, "Temporizador", x.getLong("t")) else Sonando.empieza(c, jo("tipo" to "timer", "nombre" to "Terminó el tiempo", "son" to "campanas", "vib" to true, "sube" to false, "pos" to 1)); Pachi.evento("alarmas", null) }
                "pomo" -> { val f = x.optInt("fase"); val n = x.optInt("n") + if (f == 0) 1 else 0; if (!tarde) Avisos.pomo(c, if (f == 0) "Terminó el trabajo" else "Terminó el descanso", if (f == 0) (if (n % 4 == 0) "Toca un descanso largo." else "Toca un descanso corto.") else "De vuelta al trabajo.")
                    if (Pachi.pantalla == null && abierto()) { avanza(); pon("pomodoro", Datos.obj("pomodoro").apply { remove("tareas"); remove("hechos") }); Widgets.pinta() } else pon("pomodoro", o("pomodoro").put("fin", 0)) }
                "nota" -> { val n = x.getJSONObject("nota"); val d = o("avisadas"); d.put(n.getString("k"), ya); d.llaves().forEach { if (ya - d.optLong(it) > 3 * 86400_000L) d.remove(it) }; pon("avisadas", d); if (ya < n.getLong("en") + 15 * 60_000) Avisos.nota(c, n) }
            } }
        agenda(ya + 900)
    }
    private fun apaga(id: Int) { fun f(l: JSONArray) = l.also { for (a in it.objs()) if (a.optInt("id") == id) a.put("on", false) }
        pon("alarmas", f(l("alarmas"))); if (abierto()) Datos.cambiaLista("alarmas", ::f); Pachi.evento("alarmas", null); if (abierto()) Widgets.pinta() }
    /** Lo mismo que hace la pantalla del pomodoro cuando termina un rato. */
    fun avanza() = Datos.cambia("pomodoro") { x -> val m = jo("trabajo" to x.optInt("trabajo", 25), "corto" to x.optInt("corto", 5), "largo" to x.optInt("largo", 15))
        if (x.optInt("fase") == 0) { x.put("hechos", (x.optJSONArray("hechos") ?: JSONArray()).put(System.currentTimeMillis())); val n = x.optInt("n") + 1; x.put("n", n); x.optJSONArray("tareas")?.objs()?.firstOrNull { !it.optBoolean("ok") }?.let { it.put("p", it.optInt("p") + 1) }; x.put("fase", if (n % 4 != 0) 1 else 2) } else x.put("fase", 0)
        x.put("resta", 0); x.put("fin", if (x.optBoolean("auto")) System.currentTimeMillis() + m.getInt(listOf("trabajo", "corto", "largo")[x.getInt("fase")]) * 60_000L else 0) }
    /** Empezar o pausar desde el widget. */
    fun pomo() { Datos.cambia("pomodoro") { x -> val t = x.optInt(listOf("trabajo", "corto", "largo")[x.optInt("fase")], listOf(25, 5, 15)[x.optInt("fase")]) * 60_000L; val ya = System.currentTimeMillis(); if (x.optLong("fin") > ya) { x.put("resta", x.getLong("fin") - ya); x.put("fin", 0) } else { x.put("fin", ya + (x.optLong("resta").takeIf { it > 0 } ?: t)); x.put("resta", 0) } }; programa(); Widgets.pinta(); Pachi.pantalla?.js("evento('vuelve');abiertas.get('pomodoro')?.m.entra?.()") }
    @Synchronized fun pospone(a: JSONObject) { val t = System.currentTimeMillis() + a.optInt("pos", 9) * 60_000L
        if (a.optString("tipo") == "timer") { pon("timer", o("timer").put("fin", t).put("total", 60_000L)); if (abierto()) Datos.cambia("timer") { it.put("fin", t).put("total", 60_000L) }; Avisos.timer(c, t); Pachi.evento("alarmas", null) } else { val p = o("pospuestas"); p.put("${a.optInt("id")}", t); pon("pospuestas", p); if (l("alarmas").objs().none { it.optInt("id") == a.optInt("id") }) return }
        agenda() }
    fun color(k: String, x: String) = try { Color.parseColor(o("colores").optString(k, x)) } catch (e: Exception) { Color.parseColor(x) }
    /** La próxima alarma encendida, para el widget. */
    fun siguiente(): Long? { val ya = System.currentTimeMillis(); return Datos.lista("alarmas").objs().filter { it.optBoolean("on") }.minOfOrNull { proxima(it.optInt("h"), it.optInt("m"), it.optInt("dias"), ya) } }
}

object Avisos {
    private fun nm(c: Context) = c.getSystemService(NotificationManager::class.java)!!
    fun canales(c: Context) {
        fun k(id: String, n: String, i: Int, f: NotificationChannel.() -> Unit = {}) = nm(c).createNotificationChannel(NotificationChannel(id, n, i).apply(f))
        k("suena", "Alarma sonando", NotificationManager.IMPORTANCE_HIGH) { setSound(null, null); lockscreenVisibility = Notification.VISIBILITY_PUBLIC; setBypassDnd(true) }
        k("notas", "Notas del calendario", NotificationManager.IMPORTANCE_HIGH) { enableVibration(true) }
        k("pomo", "Pomodoro", NotificationManager.IMPORTANCE_HIGH) { setSound(Uri.parse("android.resource://${c.packageName}/${R.raw.terminal}"), AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION_EVENT).build()); enableVibration(true) }
        k("timer", "Temporizador en marcha", NotificationManager.IMPORTANCE_LOW); k("graba", "Grabando", NotificationManager.IMPORTANCE_LOW); k("puente", "Copias y envíos", NotificationManager.IMPORTANCE_LOW); k("llega", "Llegó de la computadora", NotificationManager.IMPORTANCE_DEFAULT)
    }
    fun abre(c: Context, app: String, n: Int, args: JSONObject? = null): PendingIntent = PendingIntent.getActivity(c, n, Intent(c, Principal::class.java).setAction("${Principal.ABRE}.$app").putExtra("app", app).apply { args?.let { putExtra("args", it.toString()) } }.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    fun pi(c: Context, o: String): PendingIntent = PendingIntent.getBroadcast(c, 0, Intent(c, Ordenes::class.java).setAction(o), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    fun orden(c: Context, o: String, t: String): Notification.Action = Notification.Action.Builder(null as Icon?, t, pi(c, o)).build()
    private fun n(c: Context, canal: String) = canales(c).let { Notification.Builder(c, canal).setSmallIcon(R.drawable.ic_aviso).setColor(0xFF3DFF7A.toInt()) }
    fun perdida(c: Context, t: String, cuando: Long) = nm(c).notify(3, n(c, "notas").setContentTitle("No apagaste: $t").setContentText("Tocaba a las ${Reloj.hora(cuando)}").setAutoCancel(true).setContentIntent(abre(c, "reloj", 33)).build())
    fun pomo(c: Context, t: String, s: String) = nm(c).notify(4, n(c, "pomo").setContentTitle(t).setContentText(s).setAutoCancel(true).setContentIntent(abre(c, "pomodoro", 34)).build())
    fun nota(c: Context, x: JSONObject) = nm(c).notify("nota", x.getString("k").hashCode(), n(c, "notas").setContentTitle(x.getString("t")).setContentText("A las ${x.getString("h").removePrefix("0")}").setCategory(Notification.CATEGORY_REMINDER).setVisibility(Notification.VISIBILITY_PRIVATE).setAutoCancel(true).setContentIntent(abre(c, "calendario", x.getString("k").hashCode(), jo("dia" to x.getString("dia")))).build())
    fun timer(c: Context, fin: Long) { if (fin <= System.currentTimeMillis()) return nm(c).cancel(2); nm(c).notify(2, n(c, "timer").setContentTitle("Temporizador").setOngoing(true).setOnlyAlertOnce(true).setUsesChronometer(true).setChronometerCountDown(true).setWhen(fin).setShowWhen(true).setTimeoutAfter(maxOf(1L, fin - System.currentTimeMillis())).setContentIntent(abre(c, "reloj", 35, jo("v" to 3))).build()) }
    fun llega(c: Context, t: String, s: String) = nm(c).notify(5, n(c, "llega").setContentTitle(t).setContentText(s).setAutoCancel(true).setContentIntent(abre(c, "puente", 36)).build())
}

/** Reinicios, cambios de hora y las horas que tocan. */
class Receptor : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) { val a = i.action.orEmpty(); val p = goAsync()
        Pachi.fondo.execute { try { if (a == "widgets.minuto") Widgets.pinta() else { Reloj.toca(); if (!a.startsWith("toca.")) { Reloj.programa(); if (Reloj.abierto()) Widgets.pinta() } } } catch (e: Exception) { android.util.Log.w("pachi", "reloj", e) } finally { p.finish() } } }
}
/** Lo que se toca en avisos y widgets. */
class Ordenes : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) { when (i.action) {
        "parar" -> c.stopService(Intent(c, Sonando::class.java)); "posponer" -> Sonando.pospone(c)
        "graba_para" -> Graba.para()
        "suena_pausa" -> Musica.pausa(); "suena_sig" -> Musica.haz(jo("o" to "sig")) {}; "suena_ant" -> Musica.haz(jo("o" to "ant")) {}
        "pomo" -> { val p = goAsync(); Pachi.fondo.execute { try { Reloj.pomo() } finally { p.finish() } } }
        "puente_ya" -> Puente.trabajo(c, true)
    } }
}

/** Toca la alarma. Sigue aunque la pantalla esté apagada o la app cerrada. */
class Sonando : Service() {
    private var mp: MediaPlayer? = null; private val h = Handler(Looper.getMainLooper()); private var luz: PowerManager.WakeLock? = null; private var vol = 1f
    override fun onBind(i: Intent?): IBinder? = null
    override fun onStartCommand(i: Intent?, f: Int, s: Int): Int {
        if (i == null) { stopSelf(); return START_NOT_STICKY }
        if (actual != null) { Avisos.perdida(this, titulo(actual!!), actual!!.optLong("sono")); calla() }
        val a = JSONObject(i.getStringExtra("j") ?: "{}").put("sono", System.currentTimeMillis()); actual = a; Avisos.canales(this)
        val lleno = PendingIntent.getActivity(this, 7, Intent(this, Despierta::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_USER_ACTION), PendingIntent.FLAG_IMMUTABLE)
        val b = Notification.Builder(this, "suena").setSmallIcon(R.drawable.ic_aviso).setContentTitle(titulo(a)).setContentText(Reloj.hora(System.currentTimeMillis())).setCategory(Notification.CATEGORY_ALARM).setOngoing(true).setVisibility(Notification.VISIBILITY_PUBLIC).setContentIntent(lleno).setFullScreenIntent(lleno, true).addAction(Avisos.orden(this, "posponer", luego(a))).addAction(Avisos.orden(this, "parar", "Apagar"))
        if (Build.VERSION.SDK_INT >= 31) b.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE)
        startForeground(1, b.build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)
        luz = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "pachi:suena").apply { acquire(12 * 60_000L) }
        val llamada = getSystemService(AudioManager::class.java).mode.let { it == AudioManager.MODE_IN_CALL || it == AudioManager.MODE_IN_COMMUNICATION }; val sube = a.optBoolean("sube") && !llamada
        vol = if (llamada) .1f else if (sube) .08f else 1f; Musica.p?.pause(); suena(a.optString("son"))
        if (sube) h.postDelayed(mas, 1000)
        if (a.optBoolean("vib", true)) try { getSystemService(Vibrator::class.java).vibrate(VibrationEffect.createWaveform(longArrayOf(0, 500, 700), 0), AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build()) } catch (e: Exception) {}
        h.postDelayed({ actual?.let { Avisos.perdida(this, titulo(it), it.optLong("sono")) }; stopSelf() }, 10 * 60_000L)
        return START_NOT_STICKY
    }
    /** Una estación o una canción pueden fallar: si en 8 segundos no suena, entra un sonido de la app. */
    private fun suena(s: String) {
        mp?.release(); val p = MediaPlayer(); mp = p; p.setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build()); p.setVolume(vol, vol)
        val fuera = s.startsWith("r:") || s.startsWith("c:"); val respaldo = Runnable { if (mp === p && actual != null) suena("amanecer") }
        try {
            when { s.startsWith("r:") -> p.setDataSource(this, Uri.parse(s.drop(2))); s.startsWith("c:") -> p.setDataSource(this, Musica.uri(s.drop(2).toLong())); else -> p.setDataSource(this, Uri.parse("android.resource://$packageName/${Reloj.crudo(s)}")) }
            p.isLooping = !s.startsWith("r:"); p.setOnPreparedListener { h.removeCallbacks(respaldo); if (mp === p) p.start() }; p.setOnErrorListener { _, _, _ -> if (fuera) { h.removeCallbacks(respaldo); h.post(respaldo) }; true }; p.setOnCompletionListener { if (fuera) h.post(respaldo) }
            p.prepareAsync(); if (fuera) h.postDelayed(respaldo, 8000)
        } catch (e: Exception) { if (fuera) suena("amanecer") }
    }
    private val mas = object : Runnable { override fun run() { vol = minOf(1f, vol + .031f); try { mp?.setVolume(vol, vol) } catch (e: Exception) {}; if (vol < 1f) h.postDelayed(this, 1000) } }
    private fun calla() { h.removeCallbacksAndMessages(null); try { mp?.release() } catch (e: Exception) {}; mp = null; try { getSystemService(Vibrator::class.java).cancel() } catch (e: Exception) {}; luz?.let { if (it.isHeld) it.release() }; luz = null }
    override fun onDestroy() { calla(); actual = null; alTerminar?.invoke(); stopForeground(STOP_FOREGROUND_REMOVE); super.onDestroy() }
    companion object {
        @Volatile var actual: JSONObject? = null; var alTerminar: (() -> Unit)? = null
        fun titulo(a: JSONObject) = a.optString("nombre").ifEmpty { "Alarma" }
        fun luego(a: JSONObject) = if (a.optString("tipo") == "timer") "1 minuto más" else "Dormir ${a.optInt("pos", 9)} min más"
        fun empieza(c: Context, a: JSONObject) { c.startForegroundService(Intent(c, Sonando::class.java).putExtra("j", a.toString())) }
        fun pospone(c: Context) { actual?.let { Reloj.pospone(it) }; c.stopService(Intent(c, Sonando::class.java)) }
    }
}

/** La pantalla que aparece con la alarma, también con el teléfono bloqueado. */
class Despierta : Activity() {
    private val h = Handler(Looper.getMainLooper()); private lateinit var hora: TextView; private lateinit var texto: TextView; private lateinit var luego: Button
    override fun onCreate(b: Bundle?) {
        super.onCreate(b); setShowWhenLocked(true); setTurnScreenOn(true); window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val d = resources.displayMetrics.density; val ac = Reloj.color("ac", "#3dff7a"); val on = Reloj.color("on", "#03140a"); val ink = Reloj.color("ink", "#e4f7ea"); val L = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD)
        val k = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER_HORIZONTAL; setBackgroundColor(Reloj.color("bg", "#040a06")); fitsSystemWindows = true }
        k.setOnApplyWindowInsetsListener { v, i -> val p = (24 * d).toInt(); @Suppress("DEPRECATION") v.setPadding(p, p + i.systemWindowInsetTop, p, p + i.systemWindowInsetBottom); i }
        fun hueco(n: Float) = k.addView(View(this), LinearLayout.LayoutParams(1, 0, n))
        fun t(z: Float, x: Int) = TextView(this).apply { textSize = z; typeface = L; setTextColor(x); gravity = Gravity.CENTER }
        hora = t(84f, ac).apply { maxLines = 1; setAutoSizeTextTypeUniformWithConfiguration(40, 104, 2, 2) }; texto = t(23f, ink).apply { maxLines = 4 }
        fun boton(f: Int, x: Int, borde: Int) = Button(this).apply { textSize = 19f; typeface = L; isAllCaps = false; setTextColor(x); stateListAnimator = null; background = GradientDrawable().apply { setColor(f); cornerRadius = 20 * d; setStroke((1.5f * d).toInt(), borde) } }
        luego = boton(Reloj.color("up", "#10241a"), ink, Reloj.color("line", "#2b6a42")); val apaga = boton(ac, on, ac).apply { text = "Apagar" }; val alto = (88 * d).toInt()
        hueco(1f); k.addView(hora, LinearLayout.LayoutParams(-1, (140 * d).toInt())); k.addView(texto, LinearLayout.LayoutParams(-1, -2)); hueco(1.4f); k.addView(luego, LinearLayout.LayoutParams(-1, alto)); k.addView(View(this), LinearLayout.LayoutParams(1, (16 * d).toInt())); k.addView(apaga, LinearLayout.LayoutParams(-1, alto)); setContentView(k)
        luego.setOnClickListener { Sonando.pospone(this); finish() }; apaga.setOnClickListener { stopService(Intent(this, Sonando::class.java)); finish() }
        Sonando.alTerminar = { if (!isFinishing) finish() }
        if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.registerOnBackInvokedCallback(0) {} // no se apaga por accidente
    }
    override fun onResume() { super.onResume(); if (Sonando.actual == null) finish() else tic.run() }
    override fun onPause() { super.onPause(); h.removeCallbacks(tic) }
    private val tic = object : Runnable { override fun run() { Sonando.actual?.let { hora.text = Reloj.hora(System.currentTimeMillis()); texto.text = Sonando.titulo(it); luego.text = Sonando.luego(it) }; h.postDelayed(this, 1000) } }
    @Deprecated("") override fun onBackPressed() {}
    override fun onDestroy() { Sonando.alTerminar = null; super.onDestroy() }
}
