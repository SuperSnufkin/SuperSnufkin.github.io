package org.supersnufkin.pachiteclado

import android.content.Intent
import android.provider.Settings
import android.view.inputmethod.InputMethodManager
import android.webkit.JavascriptInterface
import org.json.JSONObject
import org.supersnufkin.pachi.comun.Base

class Principal : Base() {
    override fun puente() = Mio()
    private fun avisarEstado(cargar: Boolean = false) = hilo.execute { if (cargar) Puerta.pedir(this, "cargar"); avisar("estado", estado()) }
    override fun alCargar() { avisarEstado(true) }
    override fun onResume() { super.onResume(); if (lista) avisarEstado() }
    override fun onWindowFocusChanged(f: Boolean) { super.onWindowFocusChanged(f); if (f && lista) avisarEstado() } // al cerrar el selector de teclados
    private fun estado(): JSONObject {
        val m = getSystemService(InputMethodManager::class.java); val j = JSONObject(Puerta.pedir(this, "ajustes").ifEmpty { "{}" })
        return j.put("activo", m.enabledInputMethodList.any { it.packageName == packageName }).put("elegido", (Settings.Secure.getString(contentResolver, Settings.Secure.DEFAULT_INPUT_METHOD) ?: "").startsWith("$packageName/"))
    }
    inner class Mio : Puente() {
        @JavascriptInterface fun estado() = this@Principal.estado().toString()
        @JavascriptInterface fun activar() = runOnUiThread { startActivity(Intent(Settings.ACTION_INPUT_METHOD_SETTINGS)) }
        @JavascriptInterface fun elegir() = runOnUiThread { getSystemService(InputMethodManager::class.java).showInputMethodPicker() }
        @JavascriptInterface fun poner(k: String, v: Boolean) { Puerta.pedir(this@Principal, "poner", k, v) }
        @JavascriptInterface fun altura(n: Int) { Puerta.pedir(this@Principal, "altura", n.toString()) }
        @JavascriptInterface fun palabras() = Puerta.pedir(this@Principal, "palabras").ifEmpty { "[]" }
        @JavascriptInterface fun olvidar(w: String) { Puerta.pedir(this@Principal, "olvidar", w); avisarEstado() }
    }
}
