package org.supersnufkin.pachimicroos

import android.annotation.SuppressLint
import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.provider.MediaStore
import android.view.Surface
import android.view.View
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.FocusMeteringAction
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.video.FallbackStrategy
import androidx.camera.video.MediaStoreOutputOptions
import androidx.camera.video.Quality
import androidx.camera.video.QualitySelector
import androidx.camera.video.Recorder
import androidx.camera.video.Recording
import androidx.camera.video.VideoCapture
import androidx.camera.video.VideoRecordEvent
import androidx.camera.view.PreviewView
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeReader
import org.json.JSONObject
import java.util.Date
import java.util.concurrent.Executors

/** Foto, video y lectura de códigos. La vista va debajo de la interfaz. */
object Camara {
    private val c get() = Pachi.app
    private var prov: ProcessCameraProvider? = null; private var v: PreviewView? = null; private var cam: Camera? = null
    private var foto: ImageCapture? = null; private var video: VideoCapture<Recorder>? = null; private var graba: Recording? = null
    private var modo = "foto"; private var cara = 0; private var flash = 0; private var abierta = false
    private val hilo by lazy { Executors.newSingleThreadExecutor() }

    fun vista(x: Context): View = PreviewView(x).also { it.implementationMode = PreviewView.ImplementationMode.COMPATIBLE; it.scaleType = PreviewView.ScaleType.FILL_CENTER; v = it; if (abierta) Pachi.pantalla?.let(::arma) }

    fun haz(p: Principal, a: JSONObject, bien: (Any?) -> Unit, mal: (Throwable) -> Unit) {
        when (a.getString("o")) {
            "abre" -> { modo = a.optString("modo", "foto"); cara = a.optInt("cara"); abierta = true; val f = ProcessCameraProvider.getInstance(c); f.addListener({ try { prov = f.get(); arma(p); bien(1) } catch (e: Exception) { mal(Aviso("No se pudo abrir la cámara")) } }, c.mainExecutor); return }
            "modo" -> { val m = a.getString("m"); if (m != modo) { modo = m; arma(p) } }
            "voltea" -> { cara = a.optInt("v"); arma(p) }
            "flash" -> { flash = a.optInt("v"); ponFlash() }
            "zoom" -> cam?.let { z -> val s = z.cameraInfo.zoomState.value; z.cameraControl.setZoomRatio(a.getDouble("v").toFloat().coerceIn(s?.minZoomRatio ?: 1f, s?.maxZoomRatio ?: 1f)) }
            "foco" -> { val w = v; if (w != null) cam?.cameraControl?.startFocusAndMetering(FocusMeteringAction.Builder(w.meteringPointFactory.createPoint((a.getDouble("x") * w.width).toFloat(), (a.getDouble("y") * w.height).toFloat())).build()) }
            "foto" -> return toma(a.optBoolean("tmp"), bien, mal)
            "graba" -> return empieza(p, bien, mal)
            "para" -> graba?.stop()
            "cierra" -> cierra()
        }
        bien(1)
    }
    private fun ponFlash() { foto?.flashMode = intArrayOf(ImageCapture.FLASH_MODE_AUTO, ImageCapture.FLASH_MODE_ON, ImageCapture.FLASH_MODE_OFF)[flash]; if (modo == "video") cam?.cameraControl?.enableTorch(flash == 1) }
    private fun arma(p: Principal) {
        val q = prov ?: return; val w = v ?: return; if (!abierta) return
        q.unbindAll(); foto = null; video = null
        val giro = @Suppress("DEPRECATION") p.windowManager.defaultDisplay?.rotation ?: Surface.ROTATION_0
        val s = (if (cara == 1) CameraSelector.DEFAULT_FRONT_CAMERA else CameraSelector.DEFAULT_BACK_CAMERA).let { if (q.hasCamera(it)) it else q.availableCameraInfos.firstOrNull()?.cameraSelector ?: falla("Este teléfono no tiene cámara") }
        val vista = Preview.Builder().setTargetRotation(giro).build().also { it.surfaceProvider = w.surfaceProvider }
        if (modo == "video") {
            val r = Recorder.Builder().setQualitySelector(QualitySelector.fromOrderedList(listOf(Quality.FHD, Quality.HD, Quality.SD), FallbackStrategy.lowerQualityOrHigherThan(Quality.SD))).build()
            video = VideoCapture.Builder(r).setTargetRotation(giro).setVideoStabilizationEnabled(true).build(); cam = try { q.bindToLifecycle(p, s, vista, video) } catch (e: Exception) { video = VideoCapture.withOutput(r); q.bindToLifecycle(p, s, vista, video) }
        } else {
            foto = ImageCapture.Builder().setTargetRotation(giro).setCaptureMode(ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY).setJpegQuality(95).build()
            val an = ImageAnalysis.Builder().setTargetRotation(giro).setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).build().also { it.setAnalyzer(hilo, ::busca) }
            cam = try { q.bindToLifecycle(p, s, vista, foto, an) } catch (e: Exception) { q.bindToLifecycle(p, s, vista, foto) }
        }
        ponFlash()
        cam?.cameraInfo?.zoomState?.let { z -> z.value?.let { val m = it.minZoomRatio; Pachi.evento("camara", jo("zs" to ja(buildList { if (m < .95f) add(Math.round(m * 10) / 10.0); add(1); if (it.maxZoomRatio >= 2) add(2); if (it.maxZoomRatio >= 5) add(5) }))) } }
    }

    private var ult = ""; private var cuando = 0L; private var miro = 0L
    private fun busca(i: ImageProxy) { i.use { val ya = System.currentTimeMillis(); if (ya - miro < 350) return; miro = ya
        val b = it.planes[0]; val n = ByteArray(b.buffer.remaining()); b.buffer.get(n); val l = b.rowStride; if (n.size < l * (it.height - 1) + it.width) return
        val t = try { QRCodeReader().decode(BinaryBitmap(HybridBinarizer(PlanarYUVLuminanceSource(n.copyOf(l * it.height), l, it.height, 0, 0, it.width, it.height, false))), mapOf(DecodeHintType.POSSIBLE_FORMATS to listOf(BarcodeFormat.QR_CODE))).text } catch (e: Exception) { return }
        if (!t.isNullOrBlank() && (t != ult || ya - cuando > 8000)) { ult = t; Pachi.evento("camara", jo("qr" to t)) }; cuando = ya } }

    private fun nombre(x: String) = x + java.text.SimpleDateFormat("yyyyMMdd_HHmmss", java.util.Locale.US).format(Date())
    private fun toma(tmp: Boolean, bien: (Any?) -> Unit, mal: (Throwable) -> Unit) {
        val f = foto ?: return mal(Aviso("La cámara no está lista")); val t = if (tmp) Datos.nuevoTmp("hoja.jpg") else null
        val o = if (t != null) ImageCapture.OutputFileOptions.Builder(t).build() else ImageCapture.OutputFileOptions.Builder(c.contentResolver, MediaStore.Images.Media.EXTERNAL_CONTENT_URI, ContentValues().apply { put("_display_name", nombre("IMG_") + ".jpg"); put("mime_type", "image/jpeg"); put("relative_path", "DCIM/Camera") }).setMetadata(ImageCapture.Metadata().apply { isReversedHorizontal = false }).build()
        f.takePicture(o, c.mainExecutor, object : ImageCapture.OnImageSavedCallback {
            override fun onImageSaved(r: ImageCapture.OutputFileResults) { if (t != null) bien(jo("src" to "/tmp/" + android.net.Uri.encode(t.name), "n" to t.name)) else { r.savedUri?.let { Pachi.evento("camara", jo("ultima" to ContentUris.parseId(it))) }; bien(1); Puente.cambio() } }
            override fun onError(e: ImageCaptureException) = mal(Aviso("No se pudo tomar la foto")) })
    }
    @SuppressLint("MissingPermission")
    private fun empieza(p: Principal, bien: (Any?) -> Unit, mal: (Throwable) -> Unit) {
        val x = video ?: return mal(Aviso("La cámara no está lista")); if (graba != null) return bien(1)
        p.permisos(listOf(android.Manifest.permission.RECORD_AUDIO)) { ok ->
            val o = MediaStoreOutputOptions.Builder(c.contentResolver, MediaStore.Video.Media.EXTERNAL_CONTENT_URI).setContentValues(ContentValues().apply { put("_display_name", nombre("VID_") + ".mp4"); put("mime_type", "video/mp4"); put("relative_path", "DCIM/Camera") }).build()
            graba = x.output.prepareRecording(c, o).apply { if (ok) withAudioEnabled() }.start(c.mainExecutor) { e -> if (e is VideoRecordEvent.Finalize) { graba = null; val u = e.outputResults.outputUri
                Pachi.evento("camara", if (u != android.net.Uri.EMPTY && (!e.hasError() || e.error == VideoRecordEvent.Finalize.ERROR_SOURCE_INACTIVE)) jo("fin" to true, "ultima" to ContentUris.parseId(u)) else jo("fin" to true, "mal" to "No se pudo guardar el video")); Puente.cambio() } }
            bien(1) }
    }
    fun cierra() { abierta = false; graba?.stop(); prov?.unbindAll(); cam = null; foto = null; video = null; v = null }
}
