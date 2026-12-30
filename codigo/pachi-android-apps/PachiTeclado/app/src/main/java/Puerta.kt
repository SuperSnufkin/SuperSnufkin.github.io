package org.supersnufkin.pachiteclado

import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.database.Cursor
import android.net.Uri
import android.os.Bundle
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * Los ajustes viven en otro proceso que el teclado. Si compartieran proceso, al escribir en el cuadro
 * de prueba el teclado esperaría al cuadro y el cuadro al teclado, y los dos se trabarían.
 * Esta puerta deja que los ajustes lean y cambien lo que guarda el teclado. Es privada de la app.
 */
class Puerta : ContentProvider() {
    override fun onCreate() = true
    private fun esperarLexico(c: Context) { if (Memoria.lex != null) return; val l = CountDownLatch(1); Memoria.cargar(c) { l.countDown() }; l.await(5, TimeUnit.SECONDS) }
    override fun call(m: String, a: String?, e: Bundle?): Bundle? {
        val c = context ?: return null; val p = Memoria.p(c); var r = ""
        when (m) {
            "ajustes" -> { val j = JSONObject(); for (k in CLAVES) j.put(k, p.getBoolean(k, true)); r = j.put("altura", p.getInt("altura", 1)).put("mias", Memoria.lex?.aprendidas()?.size ?: 0).toString() }
            "poner" -> if (a in CLAVES) p.edit().putBoolean(a, e?.getBoolean("v") ?: true).commit()
            "altura" -> p.edit().putInt("altura", (a?.toIntOrNull() ?: 1).coerceIn(0, 3)).commit()
            "cargar" -> esperarLexico(c)
            "palabras" -> { esperarLexico(c); r = JSONArray(Memoria.lex?.aprendidas() ?: emptyList<String>()).toString() }
            "olvidar" -> { esperarLexico(c); Memoria.lex?.olvidar(a?.ifEmpty { null }); if (a.isNullOrEmpty()) p.edit().remove("recientes").commit(); Memoria.guardar(c) }
        }
        return Bundle().apply { putString("r", r) }
    }
    override fun query(u: Uri, p: Array<out String>?, s: String?, a: Array<out String>?, o: String?): Cursor? = null
    override fun getType(u: Uri): String? = null
    override fun insert(u: Uri, v: ContentValues?): Uri? = null
    override fun delete(u: Uri, s: String?, a: Array<out String>?) = 0
    override fun update(u: Uri, v: ContentValues?, s: String?, a: Array<out String>?) = 0
    companion object {
        val CLAVES = listOf("corregir", "sugerencias", "aprender", "numeros", "emojis", "mayus", "vibrar", "globos")
        fun pedir(c: Context, m: String, a: String? = null, v: Boolean? = null): String = try { c.contentResolver.call(Uri.parse("content://${c.packageName}.puerta"), m, a, v?.let { Bundle().apply { putBoolean("v", it) } })?.getString("r") ?: "" } catch (e: Exception) { "" }
    }
}
