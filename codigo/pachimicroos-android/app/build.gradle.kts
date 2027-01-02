import java.util.Properties
plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
// La firma vive fuera del proyecto: -Pfirma=/ruta/firma.properties (archivo, clave, alias)
val firma = (findProperty("firma") as String?)?.let { f -> Properties().apply { file(f).inputStream().use(::load) } }
// -Pabi=x86_64 arma la versión para el emulador de pruebas
val abi = (findProperty("abi") as String?) ?: "arm64-v8a"
android {
    namespace = "org.supersnufkin.pachimicroos"
    compileSdk = 35; buildToolsVersion = "35.0.0"
    ndkVersion = "27.3.13750724"
    defaultConfig {
        applicationId = "org.supersnufkin.pachimicroos"
        minSdk = 29; targetSdk = 35
        versionCode = 41; versionName = "4.0"
        ndk { abiFilters += abi }
        externalNativeBuild { cmake { arguments += listOf("-DANDROID_STL=c++_static", "-DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON") } }
    }
    externalNativeBuild { cmake { path = file("src/main/cpp/CMakeLists.txt"); version = "3.31.6" } }
    // -Pensayo=1 deja mirar la interfaz desde la computadora; nunca en lo que se entrega
    defaultConfig { buildConfigField("boolean", "ENSAYO", (findProperty("ensayo") == "1").toString()) }
    signingConfigs { if (firma != null) create("pachi") { storeFile = file(firma.getProperty("archivo")); storePassword = firma.getProperty("clave"); keyAlias = firma.getProperty("alias"); keyPassword = firma.getProperty("clave") } }
    buildTypes { release { isMinifyEnabled = true; isShrinkResources = true; proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard.pro"); signingConfig = signingConfigs.findByName("pachi") } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { buildConfig = true }
    // Los modelos van sin comprimir para leerlos directo del APK; nada se descarta por su nombre.
    androidResources { noCompress += listOf("onnx", "woff2", "ogg"); ignoreAssetsPattern = "!.git" }
    packaging { jniLibs { useLegacyPackaging = true }; resources { excludes += listOf("META-INF/*.version", "META-INF/*.kotlin_module", "kotlin/**", "DebugProbesKt.bin") } }
    lint { checkReleaseBuilds = false; abortOnError = false }
}
dependencies {
    implementation(files("libs/sherpa-onnx.aar"))
    implementation("androidx.activity:activity:1.9.3")
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.webkit:webkit:1.12.1")
    implementation("com.google.zxing:core:3.5.3")
    implementation("androidx.work:work-runtime:2.10.0")
    implementation("androidx.biometric:biometric:1.1.0")
    val m = "1.5.1"
    implementation("androidx.media3:media3-exoplayer:$m")
    implementation("androidx.media3:media3-exoplayer-hls:$m")
    implementation("androidx.media3:media3-session:$m")
    val c = "1.4.1"
    implementation("androidx.camera:camera-camera2:$c")
    implementation("androidx.camera:camera-lifecycle:$c")
    implementation("androidx.camera:camera-video:$c")
    implementation("androidx.camera:camera-view:$c")
}
