package org.supersnufkin.pachiteclado

import android.content.Context
import android.content.res.Configuration
import android.inputmethodservice.InputMethodService
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.text.InputType
import android.view.KeyEvent
import android.view.View
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputConnection
import android.view.inputmethod.InputMethodManager
import org.json.JSONArray
import org.supersnufkin.pachi.comun.Estilo
import java.io.File
import java.util.concurrent.Executors

/** Ajustes y palabras aprendidas. Nada de esto sale del teléfono: la app no tiene permiso de internet. */
object Memoria {
    @Volatile var lex: Lexico? = null; private val hilo = Executors.newSingleThreadExecutor(); private var emo: Map<String, String> = emptyMap()
    fun p(c: Context) = c.getSharedPreferences("teclado", Context.MODE_PRIVATE)
    fun si(c: Context, k: String, def: Boolean = true) = p(c).getBoolean(k, def)
    private fun f(c: Context) = File(c.filesDir, "palabras.txt")
    fun cargar(c: Context, listo: () -> Unit = {}) { val a = c.applicationContext; hilo.execute { if (lex == null) try { val l = Lexico(a.assets.open("palabras.txt").bufferedReader()); try { if (f(a).exists()) l.cargar(f(a).readText()) } catch (e: Exception) {}; emo = a.assets.open("emoji-palabras.txt").bufferedReader().useLines { s -> s.mapNotNull { x -> x.indexOf(' ').let { i -> if (i > 0) x.substring(0, i) to x.substring(i + 1) else null } }.toMap() }; lex = l } catch (e: Exception) {}; listo() } }
    fun emojiDe(w: String) = emo[w.lowercase()]
    fun enFondo(x: () -> Unit) = hilo.execute { try { x() } catch (e: Throwable) {} }
    fun guardar(c: Context) { val a = c.applicationContext; enFondo { lex?.let { l -> val t = File(a.filesDir, "palabras.tmp"); t.writeText(l.guardar()); t.renameTo(f(a)) } } }
}

class Teclado : InputMethodService() {
    private var v: Vista? = null; private val h = Handler(Looper.getMainLooper()); @Volatile private var serie = 0; private val calculo = Executors.newSingleThreadExecutor(); private var ult = 0L; private var sinTexto = false; private var incognito = false; private var clave = false; private var cambios = false
    var globos = true
    private val campo = object : Campo {
        val ic: InputConnection? get() = currentInputConnection
        override fun componer(s: String) { ic?.setComposingText(s, 1) }
        override fun confirmar(s: String) { ic?.commitText(s, 1) }
        override fun borrar(n: Int) { val c = ic ?: return; if (sinTexto) { for (i in 0 until n) sendDownUpKeyEvents(KeyEvent.KEYCODE_DEL) } else c.deleteSurroundingText(n, 0) }
        override fun antes(n: Int) = ic?.getTextBeforeCursor(n, 0)?.toString() ?: ""
        override fun terminar() { ic?.finishComposingText() }
    }
    private val e = Escritor({ if (currentInputConnection == null) null else campo }, { Memoria.lex })

    override fun onCreate() { super.onCreate(); Memoria.cargar(this) { h.post { sugerir() } } }
    override fun onCreateInputView(): View { val x = Vista(this, this); v = x; Memoria.enFondo { val a = JSONArray(assets.open("emojis.json").bufferedReader().readText()); val p = android.graphics.Paint(); val l = ArrayList<Pair<String, List<String>>>(); l.add("🕘" to emptyList()); l.add(":)" to Panel.EMOTICONES)
        for (i in 0 until a.length()) { val q = a.getJSONArray(i).getJSONArray(1); l.add(a.getJSONArray(i).getString(0) to (0 until q.length()).map { q.getString(it) }.filter { p.hasGlyph(it) }) }; h.post { x.panel.secciones = l; x.panel.sec = 2; x.invalidate() } }; return x }
    override fun onEvaluateFullscreenMode() = false

    override fun onStartInputView(i: EditorInfo, r: Boolean) {
        super.onStartInputView(i, r); val x = v ?: return; val c = i.inputType and InputType.TYPE_MASK_CLASS; val va = i.inputType and InputType.TYPE_MASK_VARIATION
        clave = c == InputType.TYPE_CLASS_TEXT && va in intArrayOf(InputType.TYPE_TEXT_VARIATION_PASSWORD, InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD, InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD) || c == InputType.TYPE_CLASS_NUMBER && va == InputType.TYPE_NUMBER_VARIATION_PASSWORD
        incognito = clave || i.imeOptions and EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING != 0; sinTexto = i.inputType == InputType.TYPE_NULL
        val correo = va == InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS || va == InputType.TYPE_TEXT_VARIATION_WEB_EMAIL_ADDRESS; val web = va == InputType.TYPE_TEXT_VARIATION_URI
        e.libre = c == InputType.TYPE_CLASS_TEXT && !clave && !correo && !web && i.inputType and InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS == 0 && Memoria.si(this, "sugerencias")
        e.aprende = e.libre && !incognito && Memoria.si(this, "aprender"); e.corrige = Memoria.si(this, "corregir") && i.inputType and InputType.TYPE_TEXT_FLAG_AUTO_COMPLETE == 0
        x.tipo = if (c == InputType.TYPE_CLASS_PHONE) "tel" else if (correo) "correo" else if (web) "web" else ""
        x.accion = if (i.imeOptions and EditorInfo.IME_FLAG_NO_ENTER_ACTION != 0) "enter" else when (i.imeOptions and EditorInfo.IME_MASK_ACTION) { EditorInfo.IME_ACTION_SEARCH, EditorInfo.IME_ACTION_GO -> "buscar"; EditorInfo.IME_ACTION_SEND -> "enviar"; EditorInfo.IME_ACTION_NEXT -> "siguiente"; EditorInfo.IME_ACTION_DONE -> "listo"; else -> "enter" }
        x.numeros = Memoria.si(this, "numeros"); x.filaEmoji = Memoria.si(this, "emojis") && !clave; x.barra = !clave; x.vibra = Memoria.si(this, "vibrar"); x.altura = Memoria.p(this).getInt("altura", 1); globos = Memoria.si(this, "globos") && !clave
        Memoria.p(this).getString("recientes", null)?.let { s -> x.panel.recientes = s.split(' ').filter { it.isNotEmpty() } }
        vestir(); Memoria.enFondo { if (Estilo.ponerseAlDia(this)) h.post { vestir() } }
        x.limpiar(); x.modo = ""; x.poner(if (c == InputType.TYPE_CLASS_NUMBER || c == InputType.TYPE_CLASS_PHONE || c == InputType.TYPE_CLASS_DATETIME) "num" else "letras"); x.shift = 0; x.requestLayout(); x.requestApplyInsets()
        e.reiniciar(); mayuscula(); sugerir()
    }
    private fun vestir() { v?.vestir(Estilo.esTerminal(this), Estilo.acento(this), if (Estilo.leer(this).getString("color") == "ámbar") 0xFF4DF08A.toInt() else 0xFFFFB238.toInt()); window?.window?.navigationBarColor = if (Estilo.esTerminal(this)) 0xFF121814.toInt() else 0xFFE4E8EF.toInt() }
    override fun onFinishInputView(f: Boolean) { super.onFinishInputView(f); e.acabar(); v?.limpiar(); guardar() }
    override fun onFinishInput() { super.onFinishInput(); e.acabar() }
    private fun guardar() { if (cambios) { cambios = false; Memoria.guardar(this) } }

    override fun onUpdateSelection(a: Int, b: Int, c: Int, d: Int, ci: Int, cf: Int) {
        super.onUpdateSelection(a, b, c, d, ci, cf)
        if (e.palabra.isNotEmpty() && (c != d || ci >= 0 && (c < ci || c > cf) || ci >= 0 && c != cf)) { e.soltar(); sugerir() } // tocaste en otro lugar
        else if (e.palabra.isEmpty() && SystemClock.uptimeMillis() - ult > 400) { e.reiniciar(); sugerir() }
        mayuscula()
    }
    private fun mayuscula() { val x = v ?: return; if (x.shift == 2) return; val i = currentInputEditorInfo ?: return; val s = if (i.inputType != 0 && !clave && x.tipo.isEmpty() && Memoria.si(this, "mayus")) (if ((currentInputConnection?.getCursorCapsMode(if (i.inputType and 0x7000 != 0) i.inputType else i.inputType or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES) ?: 0) != 0 && e.palabra.isEmpty()) 1 else 0) else 0; if (s != x.shift) { x.shift = s; x.invalidate() } }
    /** Las sugerencias se calculan aparte para que teclear nunca se trabe. */
    private fun sugerir() {
        val x = v ?: return; val n = ++serie; if (!e.libre) { x.sug = emptyList(); x.emo = null; x.invalidate(); return }
        val f = e.calcular(); val w = e.palabra.toString()
        calculo.execute { if (n == serie) { val s = try { f() } catch (t: Throwable) { emptyList() }; h.post { if (n == serie) { x.sug = s; x.emo = if (w.length > 2) Memoria.emojiDe(s.firstOrNull { it.second }?.first ?: w) else null; x.invalidate() } } } }
    }
    private val calcula = Runnable { sugerir() }
    private fun luego() { cambios = cambios || e.aprende; h.removeCallbacks(calcula); h.post(calcula); mayuscula() }

    // ---------- lo que pide la vista ----------
    fun escribir(s: String) {
        ult = SystemClock.uptimeMillis(); val x = v ?: return
        if (sinTexto && s.length == 1) { currentInputConnection?.commitText(s, 1) } else { currentInputConnection?.beginBatchEdit(); e.letra(s, ult); currentInputConnection?.endBatchEdit() }
        if (x.shift == 1) { x.shift = 0; x.invalidate() }; if (x.modo.startsWith("sim") && s == " ") x.poner("letras"); luego()
    }
    fun borrar(palabra: Boolean) { ult = SystemClock.uptimeMillis(); val c = currentInputConnection ?: return; val sel = c.getSelectedText(0); if (!sel.isNullOrEmpty()) { e.acabar(); c.commitText("", 1); e.reiniciar() } else if (sinTexto) sendDownUpKeyEvents(KeyEvent.KEYCODE_DEL) else { c.beginBatchEdit(); if (palabra) e.borrarPalabra() else e.atras(); c.endBatchEdit() }; luego() }
    private var toqueShift = 0L
    fun shift() { val x = v ?: return; val a = SystemClock.uptimeMillis(); x.shift = if (x.shift == 2) 0 else if (a - toqueShift < 320) 2 else if (x.shift == 1) 0 else 1; toqueShift = a; x.invalidate() }
    fun modo(m: String) { val x = v ?: return; if (m == "emojis" && x.panel.secciones.isNotEmpty() && x.panel.sec == 0 && x.panel.recientes.isEmpty()) x.panel.sec = 2; x.poner(m) }
    fun enter() {
        ult = SystemClock.uptimeMillis(); e.acabar(); val i = currentInputEditorInfo; val a = (i?.imeOptions ?: 0) and EditorInfo.IME_MASK_ACTION
        if (i != null && i.actionLabel != null && i.actionId != 0) currentInputConnection?.performEditorAction(i.actionId)
        else if (i != null && i.imeOptions and EditorInfo.IME_FLAG_NO_ENTER_ACTION == 0 && a != EditorInfo.IME_ACTION_NONE && a != EditorInfo.IME_ACTION_UNSPECIFIED) currentInputConnection?.performEditorAction(a)
        else if (sinTexto) sendDownUpKeyEvents(KeyEvent.KEYCODE_ENTER) else currentInputConnection?.commitText("\n", 1)
        e.reiniciar(); luego()
    }
    fun elegir(s: String) { ult = SystemClock.uptimeMillis(); currentInputConnection?.beginBatchEdit(); e.elegir(s); currentInputConnection?.endBatchEdit(); luego() }
    fun emoji(s: String, texto: Boolean) { ult = SystemClock.uptimeMillis(); e.emoji(s); val x = v; if (!texto && !incognito && x != null && s !in x.panel.recientes.take(8)) { x.panel.recientes = (listOf(s) + x.panel.recientes.filter { it != s }).take(40); Memoria.p(this).edit().putString("recientes", x.panel.recientes.joinToString(" ")).apply() }; luego() }
    fun cursor(n: Int) { e.soltar(); sendDownUpKeyEvents(if (n > 0) KeyEvent.KEYCODE_DPAD_RIGHT else KeyEvent.KEYCODE_DPAD_LEFT) }
    fun otrosTeclados() { getSystemService(InputMethodManager::class.java).showInputMethodPicker() }
    override fun onConfigurationChanged(c: Configuration) { super.onConfigurationChanged(c); v?.requestLayout() }
}
