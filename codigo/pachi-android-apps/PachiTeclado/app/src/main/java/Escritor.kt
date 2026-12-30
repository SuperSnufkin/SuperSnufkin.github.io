package org.supersnufkin.pachiteclado

/** El campo de texto donde se escribe. */
interface Campo { fun componer(s: String); fun confirmar(s: String); fun borrar(n: Int); fun antes(n: Int): String; fun terminar() }

/** Reglas al escribir: palabra en curso, corrección, espacios y deshacer. Sin nada de Android para poder probarlo. */
class Escritor(private val campo: () -> Campo?, private val lex: () -> Lexico?) {
    var libre = true      // false en contraseñas, correos y direcciones: se escribe tal cual
    var aprende = true    // false en contraseñas y modo incógnito
    var corrige = true
    val palabra = StringBuilder(); private var anterior = ""
    private var original: String? = null; private var puesta = ""  // para deshacer la última corrección
    private var ultimoEspacio = 0L; private var trasSug = false

    fun reiniciar() { palabra.setLength(0); original = null; trasSug = false; anterior = if (libre) previa(campo()?.antes(60) ?: "") else "" }
    private fun previa(s: String): String { val t = s.trimEnd(' '); if (t.isEmpty() || !t.last().isLetter()) return ""; return t.takeLastWhile { it.isLetter() } }
    private fun esLetra(s: String) = s.length == 1 && (s[0].isLetter() || s[0] == '\'' && palabra.isNotEmpty())

    fun letra(s: String, ahora: Long) {
        val c = campo() ?: return; val eraSug = trasSug; trasSug = false; original = null
        if (!libre) { c.confirmar(s); return }
        if (esLetra(s)) { if (palabra.isEmpty() && c.antes(1).lastOrNull()?.isLetter() == true) { c.confirmar(s); return }; palabra.append(s); c.componer(palabra.toString()); return }
        if (s == " ") { espacio(c, ahora); return }
        val signo = s.length == 1 && s[0] in ".,;:!?)…"
        if (palabra.isNotEmpty()) cerrar(c, signo && s != ")", s) else { if (eraSug && signo && c.antes(1) == " ") { c.borrar(1); c.confirmar("$s "); if (s[0] in ".!?…:;") anterior = ""; return }; c.confirmar(s) }
        if (s != "'") anterior = ""
    }
    private fun espacio(c: Campo, ahora: Long) {
        if (palabra.isNotEmpty()) { cerrar(c, true, " "); ultimoEspacio = ahora; return }
        val a = c.antes(2)
        if (a.length == 2 && a[1] == ' ' && (a[0].isLetterOrDigit() || a[0] in ")\"»") && ahora - ultimoEspacio < 900) { c.borrar(1); c.confirmar(". "); anterior = ""; ultimoEspacio = 0; return }
        c.confirmar(" "); ultimoEspacio = ahora
    }
    /** Termina la palabra en curso; si toca, la corrige. */
    private fun cerrar(c: Campo, puedeCorregir: Boolean, luego: String) {
        val w = palabra.toString(); val x = if (puedeCorregir && corrige) lex()?.corregir(w, anterior) else null; val f = x ?: w
        if (x != null) c.componer(x); c.terminar(); c.confirmar(luego); palabra.setLength(0)
        if (x != null) { original = w; puesta = x + luego }
        if (aprende) lex()?.aprender(f, anterior); anterior = f
    }

    /** Devuelve true si deshizo una corrección. */
    fun atras(): Boolean {
        val c = campo() ?: return false; val o = original; original = null; trasSug = false
        if (o != null && c.antes(puesta.length) == puesta) { c.borrar(puesta.length); c.confirmar(o + puesta.last()); if (aprende) lex()?.aprender(o, "", true); anterior = o; return true }
        if (palabra.isNotEmpty()) { palabra.setLength(palabra.length - 1); c.componer(palabra.toString()); if (palabra.isEmpty()) c.terminar(); return false }
        val a = c.antes(20); if (a.isEmpty()) { c.borrar(1); return false }
        c.borrar(largoFinal(a)); if (libre) anterior = previa(c.antes(60)); return false
    }
    /** Un emoji puede ocupar varias unidades: se borra completo. */
    private fun largoFinal(s: String): Int { val b = java.text.BreakIterator.getCharacterInstance(); b.setText(s); val f = b.last(); var p = b.previous(); if (p < 0) p = 0
        while (p > 0 && (s[p - 1] == '\u200d' || s[p] == '\u200d' || s[p] == '\ufe0f' || s[p].isLowSurrogate() && s[p - 1].isHighSurrogate() || s[p] == '\ud83c' && p + 1 < s.length && s[p + 1] in '\udffb'..'\udfff')) p--
        if (p > 0 && p < s.length && s[p].isHighSurrogate() && p + 1 < s.length && s.codePointAt(p) in 0x1F1E6..0x1F1FF && f - p == 2 && p >= 2 && s.codePointAt(p - 2) in 0x1F1E6..0x1F1FF) p -= 2
        return maxOf(1, f - p) }
    fun borrarPalabra() { val c = campo() ?: return; original = null; if (palabra.isNotEmpty()) { palabra.setLength(0); c.componer(""); c.terminar(); return }; val a = c.antes(80); if (a.isEmpty()) return; val t = a.trimEnd().let { x -> val y = x.trimEnd { it.isLetterOrDigit() }; if (y.length == x.length) x.dropLast(1) else y }; c.borrar(a.length - t.length); if (libre) anterior = previa(c.antes(60)) }

    fun elegir(s: String) { // tocar una sugerencia
        val c = campo() ?: return; val w = palabra.toString(); c.componer(s); c.terminar(); c.confirmar(" "); palabra.setLength(0); original = null
        if (aprende) lex()?.aprender(s, anterior, s == w); anterior = s; trasSug = true
    }
    fun emoji(s: String) { val c = campo() ?: return; if (palabra.isNotEmpty()) cerrar(c, true, " "); c.confirmar(s); original = null; trasSug = false; anterior = "" }
    /** El cursor se movió: la palabra en curso queda como está. */
    fun soltar() { if (palabra.isNotEmpty()) campo()?.terminar(); reiniciar() }
    /** Al salir del campo. */
    fun acabar() { if (palabra.isNotEmpty()) { campo()?.terminar(); palabra.setLength(0) }; original = null }

    fun sugerencias() = calcular(palabra.toString(), anterior)()
    /** Deja listo el cálculo con lo escrito hasta ahora, para hacerlo en otro hilo. Da texto y si es la que se pondrá. */
    fun calcular() = calcular(palabra.toString(), anterior)
    private fun calcular(w: String, anterior: String): () -> List<Pair<String, Boolean>> = { if (!libre) emptyList() else lex()?.let { armar(it, w, anterior) } ?: emptyList() }
    private fun armar(l: Lexico, w: String, anterior: String): List<Pair<String, Boolean>> {
        if (w.isEmpty()) return l.sugerir("", anterior).map { it.t to false }
        val x = if (corrige) l.corregir(w, anterior) else null; val s = l.sugerir(w, anterior, 5).map { Lexico.mayus(w, it.t) }.distinct()
        val r = ArrayList<Pair<String, Boolean>>()
        if (x != null) { r.add(w to false); r.add(x to true); s.firstOrNull { it != x && it != w }?.let { r.add(it to false) } } else { r.add(w to l.conocida(w)); s.filter { it != w }.take(2).forEach { r.add(it to false) }; if (r.size == 3) { val a = r[0]; r[0] = r[2]; r[2] = r[1]; r[1] = a } }
        return r
    }
}
