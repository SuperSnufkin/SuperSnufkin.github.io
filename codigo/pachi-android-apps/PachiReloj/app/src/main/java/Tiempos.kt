package org.supersnufkin.pachireloj

import java.time.Instant
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

/** Cálculo de fechas, sin nada de Android para poder probarlo. */
object Tiempos {
    /** Próxima vez que toca la alarma. dias es una máscara: bit 0 = lunes … bit 6 = domingo; 0 = una sola vez. */
    fun alarma(h: Int, m: Int, dias: Int, ahora: Long, z: ZoneId): Long {
        val a = Instant.ofEpochMilli(ahora).atZone(z)
        for (d in 0..7) {
            val f = a.toLocalDate().plusDays(d.toLong())
            if (dias != 0 && dias and (1 shl (f.dayOfWeek.value - 1)) == 0) continue
            val t = ZonedDateTime.of(f, LocalTime.of(h, m), z).toInstant().toEpochMilli()
            if (t > ahora) return t
        }
        return ahora + 86_400_000L
    }

    /** Próxima fecha de un recordatorio que empezó en t0, o null si ya pasó y no se repite. */
    fun aviso(t0: Long, rep: String, ahora: Long, z: ZoneId): Long? {
        if (t0 > ahora) return t0
        val b = Instant.ofEpochMilli(t0).atZone(z); val a = Instant.ofEpochMilli(ahora).atZone(z)
        val dias = java.time.temporal.ChronoUnit.DAYS.between(b.toLocalDate(), a.toLocalDate())
        var n = when (rep) { "dia" -> dias; "semana" -> dias / 7; "mes" -> dias / 31; "anio" -> dias / 366; else -> return null }
        while (true) { // se suma desde la fecha original para que el día 31 no se recorra
            val t = when (rep) { "dia" -> b.plusDays(n); "semana" -> b.plusWeeks(n); "mes" -> b.plusMonths(n); else -> b.plusYears(n) }.toInstant().toEpochMilli()
            if (t > ahora) return t
            n++
        }
    }
}
