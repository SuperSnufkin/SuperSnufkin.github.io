package org.supersnufkin.pachimicroos

import android.app.AlarmManager
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.os.SystemClock
import android.view.View
import android.widget.RemoteViews
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequest
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import org.json.JSONObject
import java.time.LocalDate
import java.util.concurrent.TimeUnit

/** Los widgets comparten una caja y sus filas; el principal las pone en el orden que elegiste. */
object Widgets {
    private val c get() = Pachi.app
    val CLASES: Map<String, Class<out AppWidgetProvider>> = mapOf("mio" to WMio::class.java, "hora" to WHora::class.java, "musica" to WMusica::class.java, "haiku" to WHaiku::class.java, "agenda" to WAgenda::class.java, "botones" to WBotones::class.java, "pomo" to WPomo::class.java, "puente" to WPuente::class.java)
    private val TEMAS: Map<String, Map<String, String>> by lazy { val s = c.assets.open("ui/base.css").bufferedReader().readText(); Regex("\\[data-tema=(\\w+)\\]\\{([^}]*)\\}").findAll(s).associate { m -> m.groupValues[1] to Regex("--(\\w+):(#\\w+)").findAll(m.groupValues[2]).associate { it.groupValues[1] to it.groupValues[2] } } }
    private class Col(private val o: (String) -> String?) { private fun k(n: String, x: String) = try { Color.parseColor(o(n) ?: x) } catch (e: Exception) { Color.parseColor(x) }; val bg = k("bg", "#040a06"); val ac = k("ac", "#3dff7a"); val ink = k("ink", "#e4f7ea"); val dim = k("dim", "#86c49c"); val alt = k("alt", "#4fdcf0"); val warm = k("warm", "#ffb238") }

    private val pinta = Runnable { Pachi.fondo.execute { try { todos() } catch (e: Exception) { android.util.Log.w("pachi", "widgets", e) } } }
    /** Junta los avisos seguidos en un solo repaso. */
    fun pinta() { Pachi.ui.removeCallbacks(pinta); Pachi.ui.postDelayed(pinta, 250) }
    private fun ids(k: String) = AppWidgetManager.getInstance(c).getAppWidgetIds(ComponentName(c, CLASES[k]!!))

    private var muestra: ((String, RemoteViews) -> Unit)? = null
    /** Solo en la versión de ensayo: dibuja cada widget en una imagen, como lo haría el inicio del teléfono. */
    @Synchronized fun retrata(p: android.app.Activity, dir: java.io.File) { dir.mkdirs(); muestra = { k, r -> val b = java.util.concurrent.FutureTask { val d = c.resources.displayMetrics.density; val info = AppWidgetManager.getInstance(c).installedProviders.first { it.provider.className == CLASES[k]!!.name }
            val an = (360 * d).toInt(); val al = (info.minHeight * 1.25f).toInt().coerceAtLeast((70 * d).toInt()); val v = r.apply(c, android.widget.FrameLayout(c)); p.addContentView(v, android.view.ViewGroup.LayoutParams(an, al)); v.measure(View.MeasureSpec.makeMeasureSpec(an, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(al, View.MeasureSpec.EXACTLY)); v.layout(0, 0, an, al)
            Bitmap.createBitmap(an, al, Bitmap.Config.ARGB_8888).also { v.draw(android.graphics.Canvas(it)); (v.parent as android.view.ViewGroup).removeView(v) } }; Pachi.ui.post(b); java.io.File(dir, "$k.png").outputStream().use { b.get().compress(Bitmap.CompressFormat.PNG, 90, it) } }
        try { todos() } finally { muestra = null } }
    @Synchronized private fun todos() {
        if (!Reloj.abierto()) return
        val m = AppWidgetManager.getInstance(c); val w = Datos.obj("widget_mio"); var hora = false; var clima = false
        for ((k, _) in CLASES) { val l = ids(k); if (l.isEmpty() && muestra == null) continue
            val mio = k == "mio"; val t = if (mio) w.optString("tema") else ""; val o = Datos.obj("colores"); val col = Col { n -> if (t.isNotEmpty()) TEMAS[t]?.get(n) else o.txt(n) }
            val on = w.optJSONObject("on") ?: jo("hora" to 1, "clima" to 1, "agenda" to 1)
            val fs = if (mio) (w.optJSONArray("orden")?.txts() ?: listOf("hora", "clima", "agenda")).filter { on.optInt(it) != 0 || on.optBoolean(it) } else listOf(k)
            if ("hora" in fs) hora = true; if ("hora" in fs || "clima" in fs) clima = true
            val r = RemoteViews(c.packageName, R.layout.w_caja); r.setInt(R.id.fondo, "setColorFilter", col.bg); r.setInt(R.id.fondo, "setImageAlpha", if (mio) w.optInt("fondo", 85) * 255 / 100 else 235); r.removeAllViews(R.id.filas)
            r.setOnClickPendingIntent(android.R.id.background, Avisos.abre(c, when (k) { "mio" -> "inicio"; "hora" -> "reloj"; "agenda" -> "calendario"; "botones" -> "inicio"; "pomo" -> "pomodoro"; else -> k }, 50 + k.hashCode() % 40))
            for (f in fs) if (f == "clima" && "hora" in fs) continue else fila(f, col, mio, "clima" in fs || k == "hora", w).forEach { r.addView(R.id.filas, it) }
            for (i in l) m.updateAppWidget(i, r)
            muestra?.invoke(k, r)
        }
        minuto(hora); Clima.cada(clima)
    }
    private fun v(l: Int) = RemoteViews(c.packageName, l)
    private fun RemoteViews.ico(id: Int, d: Int, col: Int) { setImageViewResource(id, d); setInt(id, "setColorFilter", col) }
    private fun linea(i: Int, t: String, col: Col, ci: Int = col.ac, s: String? = null, app: PendingIntent? = null) = v(R.layout.w_f_linea).apply { ico(R.id.i, i, ci); setTextViewText(R.id.t, t); setTextColor(R.id.t, col.ink); if (s != null) { setViewVisibility(R.id.s, View.VISIBLE); setTextViewText(R.id.s, s); setTextColor(R.id.s, col.dim) }; app?.let { setOnClickPendingIntent(R.id.fila, it) } }
    private fun icClima(cod: Int, noche: Boolean = false) = when { cod <= 1 -> if (noche) R.drawable.i_luna else R.drawable.i_sol; cod == 2 -> R.drawable.i_clima; cod in 3..48 -> R.drawable.i_nube; cod in 71..77 || cod in 85..86 -> R.drawable.i_hielo; cod >= 95 -> R.drawable.i_rayo; else -> R.drawable.i_gota }

    private fun fila(k: String, col: Col, mio: Boolean, clima: Boolean, w: JSONObject): List<RemoteViews> = when (k) {
        "hora" -> listOf(v(R.layout.w_f_hora).apply { setTextColor(R.id.hora, if (mio) col.ink else col.ac); setTextColor(R.id.dia, col.dim); if (java.util.Locale.getDefault().language != "es") { val f = "'" + LocalDate.now().format(java.time.format.DateTimeFormatter.ofPattern("EEEE, d 'de' MMMM", Pachi.ES)).replaceFirstChar { it.uppercase() } + "'"; setCharSequence(R.id.dia, "setFormat12Hour", f); setCharSequence(R.id.dia, "setFormat24Hour", f) }; setTextColor(R.id.bistrain, col.alt); val t = java.time.LocalTime.now().toSecondOfDay(); setTextViewText(R.id.bistrain, "B ${t / 3000}:${"%02d".format(t % 3000 / 60)}")
            val q = Datos.obj("clima_ahora"); if (clima && q.has("temp")) { setViewVisibility(R.id.clima, View.VISIBLE); ico(R.id.clima_i, icClima(q.optInt("cod"), java.time.LocalTime.now().hour !in 6..18), col.warm); setTextViewText(R.id.clima_t, "${Math.round(q.getDouble("temp"))}°"); setTextColor(R.id.clima_t, col.ink); setOnClickPendingIntent(R.id.clima, Avisos.abre(c, "clima", 41)) } else setViewVisibility(R.id.clima, View.GONE)
            setOnClickPendingIntent(R.id.fila, Avisos.abre(c, "reloj", 42)) })
        "clima" -> Datos.obj("clima_ahora").let { q -> listOf(if (q.has("temp")) linea(icClima(q.optInt("cod")), "${Math.round(q.getDouble("temp"))}° ${q.optString("txt").lowercase()}", col, col.warm, q.txt("ciudad"), Avisos.abre(c, "clima", 41)) else linea(R.drawable.i_clima, "Clima", col, col.warm, "Abre la app para traerlo", Avisos.abre(c, "clima", 41))) }
        "agenda" -> agenda(col, mio)
        "musica" -> { val s = Musica.estadoYa(); val u = s ?: Datos.obj("ultima_musica").takeIf { it.has("t") }?.let { jo("titulo" to it.optString("t"), "artista" to it.optString("ar"), "id" to it.optString("id")) }; listOf(v(R.layout.w_f_musica).apply { val b = (s?.txt("id") ?: u?.txt("id"))?.let { Musica.arte(it, 160) }?.let { BitmapFactory.decodeByteArray(it, 0, it.size) }?.let(::redondo)
            if (b != null) { setImageViewBitmap(R.id.arte, b); setInt(R.id.arte, "setColorFilter", 0) } else ico(R.id.arte, if (s?.optString("que") == "radio") R.drawable.i_radio else R.drawable.i_musica, col.ac)
            setTextViewText(R.id.t, u?.txt("titulo") ?: "Música"); setTextViewText(R.id.s, u?.txt("artista") ?: if (u == null) "Toca para elegir" else ""); setTextColor(R.id.t, col.ink); setTextColor(R.id.s, col.dim)
            for ((i, o) in listOf(R.id.ant to "suena_ant", R.id.play to "suena_pausa", R.id.sig to "suena_sig")) { setInt(i, "setColorFilter", if (i == R.id.play) col.ac else col.ink); setOnClickPendingIntent(i, Avisos.pi(c, o)) }; setImageViewResource(R.id.play, if (s?.optBoolean("toca") == true) R.drawable.i_pausa else R.drawable.i_play); setOnClickPendingIntent(R.id.fila, Avisos.abre(c, if (s?.optString("que") == "radio") "radio" else "musica", 43)) }) }
        "haiku" -> { val d = LocalDate.now().toEpochDay(); val l = Datos.lista("haikus").objs().filter { x -> (x.optJSONArray("lineas")?.txts() ?: emptyList()).any { it.isNotBlank() } }; val x = if (l.isEmpty()) SUGE[(d % SUGE.size).toInt()] else l[(d % l.size).toInt()].getJSONArray("lineas").txts(); listOf(v(R.layout.w_f_haiku).apply { setTextViewText(R.id.t, x.joinToString("\n")); setTextColor(R.id.t, col.ink); setOnClickPendingIntent(R.id.fila, Avisos.abre(c, "haiku", 44)) }) }
        "nota" -> listOf(v(R.layout.w_f_nota).apply { setTextViewText(R.id.t, w.optString("nota").ifEmpty { "Tu nota" }); setTextColor(R.id.t, col.ink); setOnClickPendingIntent(R.id.fila, Avisos.abre(c, "widget", 45)) })
        "botones" -> listOf(v(R.layout.w_f_botones).apply { for ((i, a) in listOf(R.id.b0 to "editor", R.id.b1 to "dictar", R.id.b2 to "camara", R.id.b3 to "puente", R.id.b4 to "buscar")) { setInt(i, "setColorFilter", col.ac); setOnClickPendingIntent(i, Avisos.abre(c, a, 46)) } })
        "pomo" -> { val x = Datos.obj("pomodoro"); val f = x.optInt("fase"); val tot = x.optInt(listOf("trabajo", "corto", "largo")[f], listOf(25, 5, 15)[f]) * 60_000L; val ya = System.currentTimeMillis(); val va = x.optLong("fin") > ya; listOf(v(R.layout.w_f_pomo).apply { setTextViewText(R.id.s, x.optJSONArray("tareas")?.objs()?.firstOrNull { !it.optBoolean("ok") }?.optString("t")?.takeIf { f == 0 } ?: listOf("Trabajo", "Descanso corto", "Descanso largo")[f]); setTextColor(R.id.s, col.dim); setTextColor(R.id.cuenta, col.ac); setTextColor(R.id.quieto, col.ink)
            setViewVisibility(R.id.cuenta, if (va) View.VISIBLE else View.GONE); setViewVisibility(R.id.quieto, if (va) View.GONE else View.VISIBLE); if (va) setChronometer(R.id.cuenta, SystemClock.elapsedRealtime() + x.getLong("fin") - ya, null, true); val q = (x.optLong("resta").takeIf { it > 0 } ?: tot) / 1000; setTextViewText(R.id.quieto, "%02d:%02d".format(q / 60, q % 60)); setImageViewResource(R.id.play, if (va) R.drawable.i_pausa else R.drawable.i_play); setInt(R.id.play, "setColorFilter", col.ac); setOnClickPendingIntent(R.id.play, Avisos.pi(c, "pomo")); setOnClickPendingIntent(R.id.fila, Avisos.abre(c, "pomodoro", 47)) }) }
        "puente" -> { val (t, s, bien) = Puente.resumen(); listOf(v(R.layout.w_f_puente).apply { ico(R.id.i, R.drawable.i_puente, if (bien) col.ac else col.dim); setTextViewText(R.id.t, t); setTextColor(R.id.t, col.ink); setTextViewText(R.id.s, s); setTextColor(R.id.s, col.dim); setInt(R.id.ya, "setColorFilter", col.ac); setOnClickPendingIntent(R.id.ya, Avisos.pi(c, "puente_ya")); setOnClickPendingIntent(R.id.fila, Avisos.abre(c, "puente", 48)) }) }
        else -> emptyList()
    }
    private fun agenda(col: Col, corta: Boolean): List<RemoteViews> { val hoy = LocalDate.now(); val h = Reloj.hora(System.currentTimeMillis()).padStart(5, '0'); val k = Datos.obj("calendario"); val n = (k.optJSONArray(hoy.toString())?.objs() ?: emptyList()).filter { !it.optBoolean("ok") && (it.optString("h").isEmpty() || it.optString("h") >= h) }; val a = Reloj.siguiente(); val o = ArrayList<RemoteViews>(); val cal = Avisos.abre(c, "calendario", 49)
        fun t(x: JSONObject) = (x.txt("h")?.let { "${it.removePrefix("0")} " } ?: "") + x.optString("t")
        fun al(x: Long): String { val z = java.time.Instant.ofEpochMilli(x).atZone(java.time.ZoneId.systemDefault()); return "Alarma ${when (z.toLocalDate()) { hoy -> ""; hoy.plusDays(1) -> "mañana "; else -> z.format(java.time.format.DateTimeFormatter.ofPattern("EEEE ", Pachi.ES)) }}${Reloj.hora(x)}" }
        if (corta) return listOf(if (n.isNotEmpty()) linea(R.drawable.i_calendario, t(n[0]), col, app = cal) else if (a != null) linea(R.drawable.i_campana, al(a), col, app = Avisos.abre(c, "reloj", 42)) else linea(R.drawable.i_calendario, "Nada pendiente hoy", col, app = cal))
        n.take(3).forEach { o += linea(R.drawable.i_calendario, t(it), col, app = cal) }
        if (n.isEmpty()) { val m = (1..14L).firstNotNullOfOrNull { d -> k.optJSONArray(hoy.plusDays(d).toString())?.objs()?.firstOrNull { !it.optBoolean("ok") }?.let { hoy.plusDays(d) to it } }; o += linea(R.drawable.i_calendario, "Nada pendiente hoy", col, s = m?.let { (d, x) -> d.format(java.time.format.DateTimeFormatter.ofPattern("EEEE d: ", Pachi.ES)) + t(x) }, app = cal) }
        if (a != null) o += linea(R.drawable.i_campana, al(a), col, col.warm, app = Avisos.abre(c, "reloj", 42)); return o }
    private fun redondo(b: Bitmap): Bitmap { val z = minOf(b.width, b.height); val o = Bitmap.createBitmap(z, z, Bitmap.Config.ARGB_8888); val p = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply { shader = android.graphics.BitmapShader(b, android.graphics.Shader.TileMode.CLAMP, android.graphics.Shader.TileMode.CLAMP).apply { setLocalMatrix(android.graphics.Matrix().apply { setTranslate((z - b.width) / 2f, (z - b.height) / 2f) }) } }; android.graphics.Canvas(o).drawRoundRect(0f, 0f, z.toFloat(), z.toFloat(), z * .18f, z * .18f, p); return o }
    val SUGE = listOf(listOf("Luna sin prisa", "el perro mira el agua", "nadie lo llama"), listOf("Cae la lluvia", "sobre la bicicleta", "que nadie guarda"), listOf("Café temprano", "el vapor dibuja un pez", "y se deshace"), listOf("Radio encendida", "la voz de un marinero", "cruza la sala"), listOf("Niebla en el monte", "la tetera murmura", "sin decir nada"))

    /** La hora Bistrain cambia cada minuto. Con la pantalla apagada no despierta al teléfono. */
    private fun minuto(v: Boolean) { val am = c.getSystemService(AlarmManager::class.java); val p = PendingIntent.getBroadcast(c, 9, Intent(c, Receptor::class.java).setAction("widgets.minuto"), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT); if (!v) return am.cancel(p); val t = (System.currentTimeMillis() / 60_000 + 1) * 60_000 + 200; if (android.os.Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms()) am.setExact(AlarmManager.RTC, t, p) else am.set(AlarmManager.RTC, t, p) }
}
abstract class WBase : AppWidgetProvider() {
    override fun onUpdate(c: Context, m: AppWidgetManager, i: IntArray) = Widgets.pinta()
    override fun onAppWidgetOptionsChanged(c: Context, m: AppWidgetManager, i: Int, o: android.os.Bundle) = Widgets.pinta()
    override fun onDisabled(c: Context) = Widgets.pinta()
}
class WMio : WBase(); class WHora : WBase(); class WMusica : WBase(); class WHaiku : WBase(); class WAgenda : WBase(); class WBotones : WBase(); class WPomo : WBase(); class WPuente : WBase()

/** El clima del widget se renueva cada hora, solo si hay un widget que lo muestre. */
class Clima(c: Context, p: WorkerParameters) : Worker(c, p) {
    override fun doWork(): Result = try {
        val a = Datos.obj("ajustes").optJSONObject("ciudad") ?: jo("nombre" to "Ciudad de México", "lat" to 19.4285, "lon" to -99.1277)
        val x = JSONObject(java.net.URL("https://api.open-meteo.com/v1/forecast?latitude=${a.getDouble("lat")}&longitude=${a.getDouble("lon")}&timezone=auto&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min,sunrise,sunset&forecast_days=1").openConnection().apply { connectTimeout = 15000; readTimeout = 15000 }.getInputStream().bufferedReader().use { it.readText() })
        val n = x.getJSONObject("current"); val d = x.getJSONObject("daily"); val q = n.getInt("weather_code"); fun t(k: String) = d.getJSONArray(k).get(0)
        Datos.guarda("clima_ahora", jo("t" to System.currentTimeMillis(), "temp" to n.getDouble("temperature_2m"), "cod" to q, "txt" to (TXT.entries.lastOrNull { it.key <= q }?.value ?: ""), "ciudad" to a.optString("nombre"), "max" to t("temperature_2m_max"), "min" to t("temperature_2m_min"), "sale" to t("sunrise"), "pone" to t("sunset")).toString()); Pachi.evento("clima", null); Widgets.pinta(); Result.success()
    } catch (e: Exception) { Result.retry() }
    companion object {
        private val TXT = sortedMapOf(0 to "Despejado", 1 to "Casi despejado", 2 to "Parcialmente nublado", 3 to "Nublado", 45 to "Niebla", 51 to "Llovizna", 61 to "Lluvia ligera", 63 to "Lluvia", 65 to "Lluvia fuerte", 66 to "Lluvia helada", 71 to "Nieve", 77 to "Granos de nieve", 80 to "Chubascos", 85 to "Chubascos de nieve", 95 to "Tormenta", 96 to "Tormenta con granizo")
        private var puesto: Boolean? = null
        fun cada(v: Boolean) { if (puesto == v) return; puesto = v; val w = WorkManager.getInstance(Pachi.app); if (v) w.enqueueUniquePeriodicWork("clima", ExistingPeriodicWorkPolicy.KEEP, PeriodicWorkRequest.Builder(Clima::class.java, 1, TimeUnit.HOURS).setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).build()) else w.cancelUniqueWork("clima") }
    }
}
