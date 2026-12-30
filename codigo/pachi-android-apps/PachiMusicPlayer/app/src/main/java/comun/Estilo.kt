package org.supersnufkin.pachi.comun

import android.content.ComponentName
import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.content.pm.PackageManager
import android.database.Cursor
import android.net.Uri
import android.os.Bundle
import org.json.JSONObject

/** Estilo visual que comparten las apps Pachi: Terminal (con 8 colores) o Punto. */
object Estilo {
    val FAMILIA = arrayOf(
        "org.supersnufkin.pachicalc", "org.supersnufkin.pachigrabadora", "org.supersnufkin.pachireloj",
        "org.supersnufkin.pachiarchivos", "org.supersnufkin.pachigaleria", "org.supersnufkin.pachiteclado",
        "org.supersnufkin.pachinotas", "org.supersnufkin.pachimusicplayer"
    )
    val COLORES = mapOf(
        "hacker" to 0xFF4DF08A.toInt(), "ámbar" to 0xFFFFB238.toInt(), "dos" to 0xFF8FB4FF.toInt(), "red" to 0xFFFF7A70.toInt(),
        "candy" to 0xFFFF8AD0.toInt(), "gold" to 0xFFF0D04A.toInt(), "lime" to 0xFFC4F04A.toInt(), "cyan" to 0xFF52E5F0.toInt()
    )

    // En el almacenamiento que se abre antes de desbloquear: la alarma lo necesita tras un reinicio.
    @Volatile private var movido = false
    private fun prefs(c: Context): android.content.SharedPreferences {
        val d = c.applicationContext?.createDeviceProtectedStorageContext() ?: c.createDeviceProtectedStorageContext()
        if (!movido && c.getSystemService(android.os.UserManager::class.java).isUserUnlocked) { d.moveSharedPreferencesFrom(c, "estilo"); movido = true }
        @Suppress("DEPRECATION") // PachiTeclado usa dos procesos: así cada uno ve lo que cambió el otro
        return d.getSharedPreferences("estilo", Context.MODE_MULTI_PROCESS)
    }

    fun leer(c: Context): JSONObject {
        val p = prefs(c)
        return JSONObject()
            .put("estilo", p.getString("estilo", "terminal")).put("color", p.getString("color", "hacker"))
            .put("todas", p.getBoolean("todas", true)).put("iconos", p.getBoolean("iconos", true))
            .put("cuando", p.getLong("cuando", 0L))
    }

    fun esTerminal(c: Context) = prefs(c).getString("estilo", "terminal") != "punto"
    fun acento(c: Context) = COLORES[prefs(c).getString("color", "hacker")] ?: COLORES.getValue("hacker")
    fun fondo(c: Context) = if (esTerminal(c)) 0xFF070B08.toInt() else 0xFFFFFFFF.toInt()

    fun guardar(c: Context, j: JSONObject, cuando: Long) {
        val estilo = if (j.optString("estilo") == "punto") "punto" else "terminal"
        val color = j.optString("color").let { if (COLORES.containsKey(it)) it else "hacker" }
        prefs(c).edit().putString("estilo", estilo).putString("color", color)
            .putBoolean("todas", j.optBoolean("todas", true)).putBoolean("iconos", j.optBoolean("iconos", true))
            .putLong("cuando", cuando).commit()
    }

    /** Lleva el estilo a las demás apps Pachi instaladas. No llamar en el hilo principal. */
    fun repartir(c: Context) {
        val j = leer(c)
        if (!j.getBoolean("todas")) return
        for (p in FAMILIA) if (p != c.packageName) try {
            c.contentResolver.call(Uri.parse("content://$p.estilo"), "poner", j.toString(), null)
        } catch (e: Exception) { /* no está instalada */ }
    }

    /** Toma el estilo más reciente de la familia. Devuelve true si algo cambió. */
    fun ponerseAlDia(c: Context): Boolean {
        val mio = leer(c)
        if (!mio.getBoolean("todas")) return false
        var mejor = mio
        for (p in FAMILIA) if (p != c.packageName) try {
            val s = c.contentResolver.call(Uri.parse("content://$p.estilo"), "leer", null, null)?.getString("j")
            if (s != null) {
                val o = JSONObject(s)
                if (o.optBoolean("todas") && o.optLong("cuando") > mejor.optLong("cuando")) mejor = o
            }
        } catch (e: Exception) { /* no está instalada */ }
        if (mejor === mio) return false
        guardar(c, mejor, mejor.getLong("cuando"))
        return true
    }

    /** Enciende el ícono que corresponde al estilo y apaga el otro. */
    fun ponerIcono(c: Context) {
        if (ocupado() || !prefs(c).getBoolean("iconos", true)) return
        val pm = c.packageManager
        val t = ComponentName(c.packageName, c.packageName + ".IconoTerminal")
        val p = ComponentName(c.packageName, c.packageName + ".IconoPunto")
        val si = if (esTerminal(c)) t else p
        val no = if (esTerminal(c)) p else t
        val actual = pm.getComponentEnabledSetting(p) == PackageManager.COMPONENT_ENABLED_STATE_ENABLED
        if (actual == !esTerminal(c)) return
        pm.setComponentEnabledSetting(si, PackageManager.COMPONENT_ENABLED_STATE_ENABLED, PackageManager.DONT_KILL_APP)
        pm.setComponentEnabledSetting(no, PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP)
    }

    /** Lo que cada app quiera refrescar (widgets) cuando otra app cambia el estilo. */
    var ocupado: () -> Boolean = { false } // cambiar el ícono puede cerrar la app: se evita a media grabación

    var alCambiar: ((Context) -> Unit)? = null
}

/** Solo responde a apps firmadas con la misma llave (permiso de tipo signature). */
class EstiloProvider : ContentProvider() {
    override fun onCreate() = true
    override fun call(method: String, arg: String?, extras: Bundle?): Bundle? {
        val c = context ?: return null
        when (method) {
            "leer" -> return Bundle().apply { putString("j", Estilo.leer(c).toString()) }
            "poner" -> {
                val n = JSONObject(arg ?: return null)
                val mio = Estilo.leer(c)
                if (mio.getBoolean("todas") && n.optLong("cuando") > mio.getLong("cuando")) {
                    Estilo.guardar(c, n, n.getLong("cuando"))
                    Estilo.ponerIcono(c)
                    Estilo.alCambiar?.invoke(c)
                }
            }
        }
        return null
    }
    override fun query(u: Uri, p: Array<out String>?, s: String?, a: Array<out String>?, o: String?): Cursor? = null
    override fun getType(u: Uri): String? = null
    override fun insert(u: Uri, v: ContentValues?): Uri? = null
    override fun delete(u: Uri, s: String?, a: Array<out String>?) = 0
    override fun update(u: Uri, v: ContentValues?, s: String?, a: Array<out String>?) = 0
}
