package org.supersnufkin.pachiarchivos

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.database.Cursor
import android.database.MatrixCursor
import android.media.MediaScannerConnection
import android.net.Uri
import android.os.IBinder
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import android.webkit.MimeTypeMap
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

/** Copias, movimientos y ZIP largos: siguen aunque salgas de la app. */
class Tareas : Service() {
    override fun onBind(i: Intent?): IBinder? = null
    override fun onStartCommand(i: Intent?, f: Int, s: Int): Int {
        if (i?.action == "alto") { alto = true; return START_NOT_STICKY }
        val nm = getSystemService(NotificationManager::class.java); nm.createNotificationChannel(NotificationChannel("t", "Trabajos con archivos", NotificationManager.IMPORTANCE_LOW))
        startForeground(1, aviso(this, titulo, 0, 0), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        if (vivas == 0) { stopForeground(STOP_FOREGROUND_REMOVE); stopSelf() } else yo = this
        return START_NOT_STICKY
    }
    override fun onDestroy() { yo = null; super.onDestroy() }

    companion object {
        private val hilo = Executors.newSingleThreadExecutor()
        @Volatile private var yo: Tareas? = null
        @Volatile var alto = false
        @Volatile var vivas = 0
        @Volatile var titulo = ""
        @Volatile var avisar: ((String, Any?) -> Unit)? = null

        fun aviso(c: Context, t: String, h: Int, n: Int): Notification = Notification.Builder(c, "t").setSmallIcon(R.drawable.ic_aviso).setContentTitle(t).setOngoing(true).setOnlyAlertOnce(true).setProgress(100, h, n == 0)
            .setContentIntent(PendingIntent.getActivity(c, 0, Intent(c, Principal::class.java), PendingIntent.FLAG_IMMUTABLE))
            .addAction(Notification.Action.Builder(null as android.graphics.drawable.Icon?, "Cancelar", PendingIntent.getService(c, 1, Intent(c, Tareas::class.java).setAction("alto"), PendingIntent.FLAG_IMMUTABLE)).build()).build()

        fun hacer(c: Context, t: String, fin: String, x: (Faena) -> Unit) {
            val app = c.applicationContext; vivas++; if (vivas == 1) { titulo = t; alto = false }
            try { app.startForegroundService(Intent(app, Tareas::class.java)) } catch (e: Exception) {}
            hilo.execute {
                titulo = t; alto = false; var ult = 0L; var ultN = 0L; val nm = app.getSystemService(NotificationManager::class.java)
                val f = Faena({ h, n, nom -> val a = System.currentTimeMillis(); if (a - ult > 120) { ult = a; avisar?.invoke("avance", JSONObject().put("t", t).put("h", h).put("n", n).put("a", nom)); if (a - ultN > 900 && yo != null) { ultN = a; nm.notify(1, aviso(app, t, if (n > 0) (h * 100 / n).toInt() else 0, 1)) } } }, { alto })
                val m = try { x(f); JSONObject().put("bien", true).put("m", fin) } catch (e: Alto) { JSONObject().put("bien", false).put("m", "Cancelado") } catch (e: Throwable) { JSONObject().put("bien", false).put("m", if (e is java.io.IOException && !e.message.isNullOrEmpty() && !e.message!!.contains("/")) e.message else if (e.message?.contains("ENOSPC") == true) "No hay espacio suficiente" else "No se pudo terminar. Revisa que la carpeta permita cambios.") }
                if (f.tocados.isNotEmpty()) MediaScannerConnection.scanFile(app, f.tocados.take(3000).toTypedArray(), null, null) // para que la galería se entere
                vivas--; avisar?.invoke("fin", m)
                if (vivas == 0) yo?.let { it.stopForeground(STOP_FOREGROUND_REMOVE); it.stopSelf() }
            }
        }
    }
}

object Tipo {
    private val EXTRA = mapOf("md" to "text/markdown", "kt" to "text/plain", "py" to "text/plain", "json" to "application/json", "log" to "text/plain", "ino" to "text/plain", "apk" to "application/vnd.android.package-archive", "zip" to "application/zip", "opus" to "audio/ogg", "mkv" to "video/x-matroska", "heic" to "image/heic", "avif" to "image/avif", "dng" to "image/x-adobe-dng")
    fun mime(n: String): String { val e = n.substringAfterLast('.', "").lowercase(); return EXTRA[e] ?: MimeTypeMap.getSingleton().getMimeTypeFromExtension(e) ?: "application/octet-stream" }
}

/** Presta un archivo a otra app solo cuando tú lo abres o lo compartes. */
class Prestar : ContentProvider() {
    override fun onCreate() = true
    private fun archivo(u: Uri): File { val f = File(u.getQueryParameter("r") ?: throw java.io.FileNotFoundException()); if (!f.canonicalPath.startsWith("/storage/")) throw java.io.FileNotFoundException(); return f }
    override fun openFile(u: Uri, m: String): ParcelFileDescriptor = ParcelFileDescriptor.open(archivo(u), ParcelFileDescriptor.MODE_READ_ONLY)
    override fun getType(u: Uri) = Tipo.mime(archivo(u).name)
    override fun query(u: Uri, p: Array<out String>?, s: String?, a: Array<out String>?, o: String?): Cursor { val f = archivo(u); val c = p ?: arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE); return MatrixCursor(c).apply { addRow(c.map { when (it) { OpenableColumns.DISPLAY_NAME -> f.name; OpenableColumns.SIZE -> f.length(); else -> null } }) } }
    override fun insert(u: Uri, v: ContentValues?): Uri? = null
    override fun delete(u: Uri, s: String?, a: Array<out String>?) = 0
    override fun update(u: Uri, v: ContentValues?, s: String?, a: Array<out String>?) = 0
    companion object { fun uri(c: Context, f: File): Uri = Uri.Builder().scheme("content").authority(c.packageName + ".prestar").appendPath(f.name).appendQueryParameter("r", f.path).build() }
}
