package org.supersnufkin.pachinotas

import android.app.Activity
import android.content.Context
import android.hardware.biometrics.BiometricManager
import android.hardware.biometrics.BiometricPrompt
import android.os.Build
import android.os.CancellationSignal
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import org.json.JSONObject
import java.io.File
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Abrir con huella. La llave del candado se guarda cifrada con otra que vive en el chip seguro del
 * teléfono y que solo se puede usar justo después de reconocer la huella. Si se registra una huella
 * nueva en el teléfono, Android destruye esa llave y hay que volver a entrar con la contraseña.
 */
class Huella(private val c: Context) {
    private val f = File(c.filesDir, "huella.json"); private val nombre = "candado-huella"
    val puesta get() = f.exists()

    fun hay(): Boolean {
        val m = c.getSystemService(BiometricManager::class.java) ?: return false
        return (if (Build.VERSION.SDK_INT >= 30) m.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG) else @Suppress("DEPRECATION") m.canAuthenticate()) == BiometricManager.BIOMETRIC_SUCCESS
    }
    fun quitar() { f.delete(); try { KeyStore.getInstance("AndroidKeyStore").apply { load(null) }.deleteEntry(nombre) } catch (e: Exception) {} }

    /** listo recibe un mensaje de error, o null si quedó puesta. */
    fun poner(a: Activity, maestra: ByteArray, listo: (String?) -> Unit) {
        val q = try {
            quitar()
            val k = KeyGenerator.getInstance("AES", "AndroidKeyStore").apply {
                init(KeyGenParameterSpec.Builder(nombre, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT).setBlockModes("GCM").setEncryptionPaddings("NoPadding").setKeySize(256).setUserAuthenticationRequired(true).setInvalidatedByBiometricEnrollment(true).build())
            }.generateKey()
            Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, k) }
        } catch (e: Exception) { listo("Este teléfono no permite usar la huella aquí"); return }
        pedir(a, "Usar tu huella", "Para abrir el candado y el diario", q) { r ->
            if (r == null) { quitar(); listo("No se activó la huella") }
            else try { val d = r.doFinal(maestra); escribirBien(f) { it.write(JSONObject().put("iv", Boveda.hex(r.iv)).put("d", Boveda.hex(d)).toString().toByteArray()) }; listo(null) } catch (e: Exception) { quitar(); listo("No se pudo activar la huella") }
        }
    }

    /** listo recibe la llave, o null si se canceló; el segundo valor es un mensaje para mostrar. */
    fun abrir(a: Activity, listo: (ByteArray?, String?) -> Unit) {
        val j: JSONObject; val q: Cipher
        try {
            j = JSONObject(f.readText()); val k = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }.getKey(nombre, null) as SecretKey
            q = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.DECRYPT_MODE, k, GCMParameterSpec(128, Boveda.deHex(j.getString("iv")))) }
        } catch (e: Exception) { quitar(); listo(null, "Las huellas del teléfono cambiaron. Entra con tu contraseña y vuelve a activarla en Opciones."); return }
        pedir(a, "PachiNotas", "Abre el candado y el diario", q) { r -> listo(try { r?.doFinal(Boveda.deHex(j.getString("d"))) } catch (e: Exception) { null }, null) }
    }

    private fun pedir(a: Activity, t: String, s: String, q: Cipher, fin: (Cipher?) -> Unit) {
        val b = BiometricPrompt.Builder(a).setTitle(t).setSubtitle(s).setConfirmationRequired(false).setNegativeButton("Usar contraseña", a.mainExecutor) { _, _ -> fin(null) }
        if (Build.VERSION.SDK_INT >= 30) b.setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
        try {
            b.build().authenticate(BiometricPrompt.CryptoObject(q), CancellationSignal(), a.mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationSucceeded(r: BiometricPrompt.AuthenticationResult) = fin(r.cryptoObject.cipher)
                override fun onAuthenticationError(c: Int, m: CharSequence?) = fin(null)
            })
        } catch (e: Exception) { fin(null) }
    }
}
