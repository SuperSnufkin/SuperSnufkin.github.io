package org.supersnufkin.pachireloj

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.ZoneId

/**
 * Alarmas, recordatorios y temporizador. Viven en el almacenamiento que Android abre antes
 * de desbloquear, para que la alarma suene aunque el teléfono se haya reiniciado en la noche.
 */
object Datos {
    private fun dp(c: Context): Context = c.applicationContext.createDeviceProtectedStorageContext()
    private fun prefs(c: Context) = dp(c).getSharedPreferences("reloj", Context.MODE_PRIVATE)
    fun musica(c: Context) = File(dp(c).filesDir, "musica").apply { mkdirs() }

    @Synchronized fun leer(c: Context): JSONObject {
        val j = try { JSONObject(prefs(c).getString("d", "{}")!!) } catch (e: Exception) { JSONObject() }
        for (k in arrayOf("alarmas", "avisos")) if (j.optJSONArray(k) == null) j.put(k, JSONArray())
        return j
    }

    /** Cambia los datos y vuelve a programar todo. */
    @Synchronized fun cambiar(c: Context, f: (JSONObject) -> Unit): JSONObject {
        val j = leer(c); f(j); prefs(c).edit().putString("d", j.toString()).commit(); programar(c, j); return j
    }

    fun de(a: JSONArray, id: Int): JSONObject? { for (i in 0 until a.length()) if (a.getJSONObject(i).getInt("id") == id) return a.getJSONObject(i); return null }
    fun sin(a: JSONArray, id: Int): JSONArray { val r = JSONArray(); for (i in 0 until a.length()) if (a.getJSONObject(i).getInt("id") != id) r.put(a.getJSONObject(i)); return r }
    fun poner(j: JSONObject, k: String, o: JSONObject): Int {
        val a = j.getJSONArray(k); var id = o.optInt("id", 0)
        if (id == 0) { id = j.optInt("serie", 0) + 1; j.put("serie", id); o.put("id", id) }
        j.put(k, sin(a, id).put(o)); return id
    }

    /** Cuándo suena una alarma, contando si está pospuesta. 0 si no va a sonar. */
    fun proxima(a: JSONObject, ahora: Long): Long {
        val s = a.optLong("sz")
        if (s > ahora) return s
        return if (a.optBoolean("on")) Tiempos.alarma(a.getInt("h"), a.getInt("m"), a.optInt("dias"), ahora, ZoneId.systemDefault()) else 0
    }
    fun proximaDeTodas(c: Context, j: JSONObject = leer(c)): Long {
        val n = System.currentTimeMillis(); val a = j.getJSONArray("alarmas")
        return (0 until a.length()).map { proxima(a.getJSONObject(it), n) }.filter { it > 0 }.minOrNull() ?: 0
    }

    private fun pi(c: Context, tipo: String, id: Int, crear: Boolean): PendingIntent? =
        PendingIntent.getBroadcast(c, id, Intent(c, Receptor::class.java).setAction("$tipo.$id").putExtra("tipo", tipo).putExtra("id", id),
            PendingIntent.FLAG_IMMUTABLE or if (crear) PendingIntent.FLAG_UPDATE_CURRENT else PendingIntent.FLAG_NO_CREATE)

    private fun exacta(c: Context, am: AlarmManager, t: Long, p: PendingIntent) {
        try { am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, p) } catch (e: SecurityException) { am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, p) }
    }

    fun programar(c: Context, j: JSONObject = leer(c)) {
        val am = c.getSystemService(AlarmManager::class.java); val ahora = System.currentTimeMillis()
        val vivos = HashSet<String>()
        val abrir = PendingIntent.getActivity(c, 0, Intent(c, Principal::class.java), PendingIntent.FLAG_IMMUTABLE)
        val a = j.getJSONArray("alarmas")
        for (i in 0 until a.length()) {
            val o = a.getJSONObject(i); val t = proxima(o, ahora); if (t == 0L) continue
            val p = pi(c, "alarma", o.getInt("id"), true)!!; vivos.add("alarma.${o.getInt("id")}")
            try { am.setAlarmClock(AlarmManager.AlarmClockInfo(t, abrir), p) } catch (e: SecurityException) { exacta(c, am, t, p) }
        }
        val v = j.getJSONArray("avisos")
        for (i in 0 until v.length()) {
            val o = v.getJSONObject(i); if (!o.optBoolean("on")) continue
            val t = maxOf(o.optLong("sig"), ahora + 500) // si pasó con el teléfono apagado, se avisa ahora
            vivos.add("aviso.${o.getInt("id")}"); exacta(c, am, t, pi(c, "aviso", o.getInt("id"), true)!!)
        }
        val fin = j.optJSONObject("timer")?.optLong("fin") ?: 0
        if (fin > 0) { vivos.add("timer.0"); exacta(c, am, maxOf(fin, ahora + 200), pi(c, "timer", 0, true)!!) }
        // Se cancela lo que estaba programado y ya no existe.
        val antes = prefs(c).getStringSet("vivos", emptySet())!!
        for (k in antes) if (k !in vivos) { val (t, n) = k.split('.'); pi(c, t, n.toInt(), false)?.let { am.cancel(it); it.cancel() } }
        prefs(c).edit().putStringSet("vivos", vivos).commit()
        Widget.pintar(c)
    }

    fun formato12(c: Context) = prefs(c).getBoolean("f12", false)
    fun ponerFormato12(c: Context, s: Boolean) { prefs(c).edit().putBoolean("f12", s).commit(); Widget.pintar(c) }

    fun hora(c: Context, ms: Long): String = java.text.SimpleDateFormat(if (formato12(c)) "h:mm a" else "H:mm", ES).format(java.util.Date(ms))
    val ES: java.util.Locale = java.util.Locale("es", "MX")
}
