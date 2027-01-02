// Los emuladores: carga un núcleo libretro, lo hace correr en su propio hilo y pinta en la superficie de Android.
#include <jni.h>
#include <android/log.h>
#include <android/native_window_jni.h>
#include <aaudio/AAudio.h>
#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <dlfcn.h>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <deque>
#include <functional>
#include <future>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#include "libretro.h"
#define F(r, n) extern "C" JNIEXPORT r JNICALL Java_org_supersnufkin_pachimicroos_Nativo_##n
#define DI(...) __android_log_print(ANDROID_LOG_INFO, "pachi-juego", __VA_ARGS__)
using Reloj = std::chrono::steady_clock;

namespace {
std::atomic<uint32_t> bot{0}; std::atomic<int> ex{0}, ey{0}, cx{0}, cy{0};
std::atomic<bool> son{true};

struct Nucleo {
    void *h = nullptr;
#define S(n) decltype(&retro_##n) n = nullptr;
    S(set_environment) S(set_video_refresh) S(set_audio_sample) S(set_audio_sample_batch) S(set_input_poll) S(set_input_state) S(init) S(deinit) S(load_game) S(unload_game) S(run) S(reset) S(get_system_av_info) S(serialize_size) S(serialize) S(unserialize) S(get_memory_data) S(get_memory_size) S(set_controller_port_device)
#undef S
    bool abre(const std::string &r) {
        h = dlopen(r.c_str(), RTLD_NOW | RTLD_LOCAL); if (!h) { DI("dlopen: %s", dlerror()); return false; }
        bool ok = true;
#define S(n) ok = ok && (n = (decltype(n)) dlsym(h, "retro_" #n));
        S(set_environment) S(set_video_refresh) S(set_audio_sample) S(set_audio_sample_batch) S(set_input_poll) S(set_input_state) S(init) S(deinit) S(load_game) S(unload_game) S(run) S(reset) S(get_system_av_info) S(serialize_size) S(serialize) S(unserialize) S(get_memory_data) S(get_memory_size) S(set_controller_port_device)
#undef S
        return ok;
    }
};

/** Sonido: el núcleo llena el anillo y Android lo vacía. */
struct Sonido {
    AAudioStream *s = nullptr; std::vector<int16_t> a; std::atomic<size_t> w{0}, r{0}; int hz = 48000; int16_t ui = 0, ud = 0;
    static constexpr size_t N = 1 << 16; // cuadros
    size_t hay() { return w.load(std::memory_order_acquire) - r.load(std::memory_order_acquire); }
    static aaudio_data_callback_result_t cb(AAudioStream *, void *u, void *d, int32_t n) {
        auto &q = *(Sonido *) u; auto *o = (int16_t *) d; size_t k = q.hay(), R = q.r.load(); bool on = son.load();
        for (int i = 0; i < n; i++) { if ((size_t) i < k) { size_t j = ((R + i) % N) * 2; q.ui = q.a[j]; q.ud = q.a[j + 1]; } else { q.ui = q.ui * 31 / 32; q.ud = q.ud * 31 / 32; } o[i * 2] = on ? q.ui : 0; o[i * 2 + 1] = on ? q.ud : 0; }
        q.r.store(R + std::min(k, (size_t) n), std::memory_order_release); return AAUDIO_CALLBACK_RESULT_CONTINUE;
    }
    void abre(int z) {
        cierra(); hz = z; a.assign(N * 2, 0); w = r = 0; AAudioStreamBuilder *b; if (AAudio_createStreamBuilder(&b) != AAUDIO_OK) return;
        AAudioStreamBuilder_setFormat(b, AAUDIO_FORMAT_PCM_I16); AAudioStreamBuilder_setChannelCount(b, 2); AAudioStreamBuilder_setSampleRate(b, hz); AAudioStreamBuilder_setUsage(b, AAUDIO_USAGE_GAME);
        AAudioStreamBuilder_setPerformanceMode(b, AAUDIO_PERFORMANCE_MODE_LOW_LATENCY); AAudioStreamBuilder_setDataCallback(b, cb, this);
        if (AAudioStreamBuilder_openStream(b, &s) != AAUDIO_OK) s = nullptr; AAudioStreamBuilder_delete(b); if (s) AAudioStream_requestStart(s);
    }
    void pon(const int16_t *d, size_t n) { if (hay() + n > N) return; size_t W = w.load(); for (size_t i = 0; i < n; i++) { size_t j = ((W + i) % N) * 2; a[j] = d[i * 2]; a[j + 1] = d[i * 2 + 1]; } w.store(W + n, std::memory_order_release); }
    void pausa(bool p) { if (s) { if (p) AAudioStream_requestPause(s); else AAudioStream_requestStart(s); } }
    void cierra() { if (s) { AAudioStream_requestStop(s); AAudioStream_close(s); s = nullptr; } }
};

struct Maquina {
    Nucleo k; Sonido so; std::thread hilo; std::mutex m; std::condition_variable cv; std::deque<std::function<void()>> or_; bool fin = false, pausa = false; int rapido = 1;
    std::string rom, dir, sram, est, mal; bool listo = false; std::map<std::string, std::string> vars; std::vector<uint8_t> datos, sr;
    // gráfica
    EGLDisplay d = EGL_NO_DISPLAY; EGLContext c = EGL_NO_CONTEXT; EGLConfig cf{}; EGLSurface pb = EGL_NO_SURFACE, ws = EGL_NO_SURFACE; ANativeWindow *nw = nullptr;
    GLuint pr = 0, tx = 0, fb = 0, ftx = 0, rb = 0, va = 0; GLint uE = -1, uB = -1, uV = -1, uT = -1; int fw = 0, fh = 0, w = 0, h = 0, fmt = 0, tw = 0, th = 0; float asp = 0; double fps = 60; bool hw = false, hay = false, turbo = false; retro_hw_render_callback cb{};
    std::vector<uint8_t> cuadro; size_t paso = 0;

    void orden(std::function<void()> f) { auto p = std::make_shared<std::promise<void>>(); auto y = p->get_future(); { std::lock_guard<std::mutex> l(m); if (fin) return; or_.push_back([p, f = std::move(f)] { f(); p->set_value(); }); cv.notify_all(); } y.wait(); }
    bool egl() {
        d = eglGetDisplay(EGL_DEFAULT_DISPLAY); if (!eglInitialize(d, nullptr, nullptr)) return false;
        EGLint at[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_SURFACE_TYPE, EGL_WINDOW_BIT | EGL_PBUFFER_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_NONE}, n;
        if (!eglChooseConfig(d, at, &cf, 1, &n) || !n) return false;
        EGLint ca[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE}, pa[] = {EGL_WIDTH, 4, EGL_HEIGHT, 4, EGL_NONE};
        c = eglCreateContext(d, cf, EGL_NO_CONTEXT, ca); pb = eglCreatePbufferSurface(d, cf, pa); return c != EGL_NO_CONTEXT && eglMakeCurrent(d, pb, pb, c);
    }
    GLuint som(GLenum t, const char *s) { GLuint o = glCreateShader(t); glShaderSource(o, 1, &s, nullptr); glCompileShader(o); GLint ok; glGetShaderiv(o, GL_COMPILE_STATUS, &ok); if (!ok) { char l[500]; glGetShaderInfoLog(o, 500, nullptr, l); DI("%s", l); } return o; }
    void prepara() {
        pr = glCreateProgram(); GLuint a, b;
        glAttachShader(pr, a = som(GL_VERTEX_SHADER, "#version 300 es\nuniform vec2 e;uniform vec2 v;uniform float b;out vec2 t;void main(){vec2 p=vec2(gl_VertexID&1,gl_VertexID>>1);t=vec2(p.x,b>.5?p.y:1.-p.y)*v;gl_Position=vec4((p*2.-1.)*e,0,1);}"));
        // Aumento nítido: cada punto conserva su forma y solo el borde se suaviza.
        glAttachShader(pr, b = som(GL_FRAGMENT_SHADER, "#version 300 es\nprecision highp float;uniform sampler2D s;uniform int k;in vec2 t;out vec4 o;void main(){vec2 z=vec2(textureSize(s,0)),p=t*z;if(k<2){vec2 f=max(fwidth(p),vec2(1e-4)),q=floor(p-.5)+.5;p=q+clamp((p-q-.5)/f+.5,0.,1.);}vec4 c=texture(s,p/z);o=vec4(k==1?c.bgr:c.rgb,1);}"));
        glLinkProgram(pr); glDeleteShader(a); glDeleteShader(b); uE = glGetUniformLocation(pr, "e"); uV = glGetUniformLocation(pr, "v"); uB = glGetUniformLocation(pr, "b"); uT = glGetUniformLocation(pr, "k"); glGenVertexArrays(1, &va); glGenTextures(1, &tx);
    }
    void lienzo(int W, int H) { fw = W; fh = H; glGenTextures(1, &ftx); glBindTexture(GL_TEXTURE_2D, ftx); glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, W, H); for (GLenum p : {GL_TEXTURE_MIN_FILTER, GL_TEXTURE_MAG_FILTER}) glTexParameteri(GL_TEXTURE_2D, p, GL_LINEAR);
        glGenRenderbuffers(1, &rb); glBindRenderbuffer(GL_RENDERBUFFER, rb); glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH24_STENCIL8, W, H); glGenFramebuffers(1, &fb); glBindFramebuffer(GL_FRAMEBUFFER, fb); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, ftx, 0); glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_STENCIL_ATTACHMENT, GL_RENDERBUFFER, rb); glClearColor(0, 0, 0, 1); glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT); glBindFramebuffer(GL_FRAMEBUFFER, 0); glBindTexture(GL_TEXTURE_2D, 0); }
    void superficie(ANativeWindow *n) { eglMakeCurrent(d, pb, pb, c); if (ws != EGL_NO_SURFACE) { eglDestroySurface(d, ws); ws = EGL_NO_SURFACE; } if (nw) ANativeWindow_release(nw); nw = n; if (nw) { ws = eglCreateWindowSurface(d, cf, nw, nullptr); if (ws != EGL_NO_SURFACE) { eglMakeCurrent(d, ws, ws, c); eglSwapInterval(d, 0); pinta(); } } }
    void pinta() {
        if (ws == EGL_NO_SURFACE || !hay) return;
        // El núcleo deja el contexto a su gusto: se guarda lo que se toca y se le devuelve igual.
        GLint vp[4], p0, v0, t0, a0, f0, s0; GLboolean b0 = glIsEnabled(GL_BLEND), d0 = glIsEnabled(GL_DEPTH_TEST), c0 = glIsEnabled(GL_SCISSOR_TEST), u0 = glIsEnabled(GL_CULL_FACE), cm[4]; glGetIntegerv(GL_VIEWPORT, vp); glGetIntegerv(GL_CURRENT_PROGRAM, &p0); glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &v0); glGetIntegerv(GL_ACTIVE_TEXTURE, &a0); glGetIntegerv(GL_FRAMEBUFFER_BINDING, &f0); glGetBooleanv(GL_COLOR_WRITEMASK, cm);
        glActiveTexture(GL_TEXTURE0); glGetIntegerv(GL_TEXTURE_BINDING_2D, &t0); glGetIntegerv(GL_SAMPLER_BINDING, &s0); glBindSampler(0, 0);
        glDisable(GL_BLEND); glDisable(GL_DEPTH_TEST); glDisable(GL_SCISSOR_TEST); glDisable(GL_CULL_FACE); glColorMask(1, 1, 1, 1); glBindFramebuffer(GL_FRAMEBUFFER, 0);
        EGLint W, H; eglQuerySurface(d, ws, EGL_WIDTH, &W); eglQuerySurface(d, ws, EGL_HEIGHT, &H); glViewport(0, 0, W, H); glClearColor(0, 0, 0, 1); glClear(GL_COLOR_BUFFER_BIT);
        float a = asp > 0 ? asp : (float) w / h, v = (float) W / H, x = v > a ? a / v : 1, y = v > a ? 1 : v / a; glUseProgram(pr); glUniform2f(uE, x, y); glBindVertexArray(va);
        if (hw) { glBindTexture(GL_TEXTURE_2D, ftx); glUniform2f(uV, (float) w / fw, (float) h / fh); glUniform1f(uB, cb.bottom_left_origin ? 1 : 0); glUniform1i(uT, 2); } else { glBindTexture(GL_TEXTURE_2D, tx); glUniform2f(uV, 1, 1); glUniform1f(uB, 0); glUniform1i(uT, fmt == RETRO_PIXEL_FORMAT_XRGB8888 ? 1 : 0); }
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4); eglSwapBuffers(d, ws);
        glBindTexture(GL_TEXTURE_2D, t0); glBindSampler(0, s0); glActiveTexture(a0); glBindVertexArray(v0); glUseProgram(p0); glViewport(vp[0], vp[1], vp[2], vp[3]); glBindFramebuffer(GL_FRAMEBUFFER, f0); glColorMask(cm[0], cm[1], cm[2], cm[3]); auto pon = [](GLenum q, GLboolean b) { if (b) glEnable(q); else glDisable(q); }; pon(GL_BLEND, b0); pon(GL_DEPTH_TEST, d0); pon(GL_SCISSOR_TEST, c0); pon(GL_CULL_FACE, u0);
    }
    void sube() { glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, tx); bool x = fmt == RETRO_PIXEL_FORMAT_XRGB8888; glPixelStorei(GL_UNPACK_ALIGNMENT, x ? 4 : 2); glPixelStorei(GL_UNPACK_ROW_LENGTH, paso / (x ? 4 : 2)); if (tw != w || th != h) { tw = w; th = h; for (GLenum p : {GL_TEXTURE_MIN_FILTER, GL_TEXTURE_MAG_FILTER}) glTexParameteri(GL_TEXTURE_2D, p, GL_LINEAR); for (GLenum p : {GL_TEXTURE_WRAP_S, GL_TEXTURE_WRAP_T}) glTexParameteri(GL_TEXTURE_2D, p, GL_CLAMP_TO_EDGE); }
        glTexImage2D(GL_TEXTURE_2D, 0, x ? GL_RGBA : GL_RGB, w, h, 0, x ? GL_RGBA : GL_RGB, x ? GL_UNSIGNED_BYTE : GL_UNSIGNED_SHORT_5_6_5, cuadro.data()); glPixelStorei(GL_UNPACK_ROW_LENGTH, 0); }
    void guardaSram() { void *p = k.get_memory_data(RETRO_MEMORY_SAVE_RAM); size_t n = k.get_memory_size(RETRO_MEMORY_SAVE_RAM); if (!p || !n || (sr.size() == n && !memcmp(sr.data(), p, n))) return; sr.assign((uint8_t *) p, (uint8_t *) p + n); std::string t = sram + ".parte"; if (FILE *f = fopen(t.c_str(), "wb")) { bool ok = fwrite(sr.data(), 1, n, f) == n; ok = !fclose(f) && ok; if (ok) rename(t.c_str(), sram.c_str()); } }
    static std::vector<uint8_t> lee(const std::string &r) { std::vector<uint8_t> v; if (FILE *f = fopen(r.c_str(), "rb")) { fseek(f, 0, SEEK_END); v.resize(ftell(f)); rewind(f); if (fread(v.data(), 1, v.size(), f) != v.size()) v.clear(); fclose(f); } return v; }
    bool guarda(const std::string &r) { size_t n = k.serialize_size(); if (!n) return false; std::vector<uint8_t> v(n); if (!k.serialize(v.data(), n)) return false; std::string t = r + ".parte"; FILE *f = fopen(t.c_str(), "wb"); if (!f) return false; bool ok = fwrite(v.data(), 1, n, f) == n; ok = !fclose(f) && ok; return ok && !rename(t.c_str(), r.c_str()); }
    bool carga(const std::string &r) { auto v = lee(r); return !v.empty() && k.unserialize(v.data(), v.size()); }
    void corre();
};
std::unique_ptr<Maquina> M; Maquina *yo = nullptr; std::mutex mM; ANativeWindow *espera = nullptr;

void regLog(enum retro_log_level n, const char *f, ...) { if (n < RETRO_LOG_WARN) return; va_list a; va_start(a, f); __android_log_vprint(ANDROID_LOG_WARN, "pachi-nucleo", f, a); va_end(a); }
uintptr_t elFbo() { return yo->fb; }
retro_proc_address_t elProc(const char *n) { return (retro_proc_address_t) eglGetProcAddress(n); }
bool entorno(unsigned q, void *d) {
    switch (q & 0xffff) {
        case RETRO_ENVIRONMENT_GET_CAN_DUPE: *(bool *) d = true; return true;
        case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT: yo->fmt = *(int *) d; return yo->fmt != RETRO_PIXEL_FORMAT_0RGB1555;
        case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY: case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY: case RETRO_ENVIRONMENT_GET_CORE_ASSETS_DIRECTORY: *(const char **) d = yo->dir.c_str(); return true;
        case RETRO_ENVIRONMENT_GET_VARIABLE: { auto *v = (retro_variable *) d; auto i = yo->vars.find(v->key); v->value = i == yo->vars.end() ? nullptr : i->second.c_str(); return v->value != nullptr; }
        // El núcleo anuncia sus opciones («texto; recomendado|otro…»): lo que no pusimos nosotros queda en lo recomendado.
        case RETRO_ENVIRONMENT_SET_VARIABLES: for (auto *v = (const retro_variable *) d; v && v->key; v++) if (v->value) { std::string t = v->value; auto i = t.find(';'); if (i == std::string::npos) continue; i = t.find_first_not_of(' ', i + 1); if (i != std::string::npos) yo->vars.emplace(v->key, t.substr(i, t.find('|', i) - i)); } return true;
        case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE: *(bool *) d = false; return true;
        case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION: *(unsigned *) d = 0; return true;
        case RETRO_ENVIRONMENT_GET_LANGUAGE: *(unsigned *) d = RETRO_LANGUAGE_SPANISH; return true;
        case RETRO_ENVIRONMENT_GET_PREFERRED_HW_RENDER: *(unsigned *) d = RETRO_HW_CONTEXT_OPENGLES3; return true;
        case RETRO_ENVIRONMENT_GET_LOG_INTERFACE: ((retro_log_callback *) d)->log = regLog; return true;
        case RETRO_ENVIRONMENT_SET_GEOMETRY: yo->asp = ((retro_game_geometry *) d)->aspect_ratio; return true;
        case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO: { auto *a = (retro_system_av_info *) d; yo->asp = a->geometry.aspect_ratio; if (a->timing.fps > 1) yo->fps = a->timing.fps; if (a->timing.sample_rate > 1000 && (int) a->timing.sample_rate != yo->so.hz) yo->so.abre((int) a->timing.sample_rate); return true; }
        case RETRO_ENVIRONMENT_SET_HW_RENDER: { auto *h = (retro_hw_render_callback *) d; DI("gráfica pedida %d %u.%u", h->context_type, h->version_major, h->version_minor); if (h->context_type != RETRO_HW_CONTEXT_OPENGLES3 && h->context_type != RETRO_HW_CONTEXT_OPENGLES2 && h->context_type != RETRO_HW_CONTEXT_OPENGLES_VERSION) return false; h->get_current_framebuffer = elFbo; h->get_proc_address = elProc; yo->cb = *h; yo->hw = true; return true; }
        case RETRO_ENVIRONMENT_SET_ROTATION: case RETRO_ENVIRONMENT_SET_PERFORMANCE_LEVEL: case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS: case RETRO_ENVIRONMENT_SET_SUBSYSTEM_INFO: case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO: case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS: case RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME: return true;
        default: return false;
    }
}
void video(const void *p, unsigned w, unsigned h, size_t paso) { if (!p || !w || !h) return; yo->w = w; yo->h = h; yo->hay = true; if (p == RETRO_HW_FRAME_BUFFER_VALID) return; yo->paso = paso; yo->cuadro.assign((const uint8_t *) p, (const uint8_t *) p + paso * h); }
size_t audioB(const int16_t *d, size_t n) { if (!yo->turbo) yo->so.pon(d, n); return n; }
void audio1(int16_t a, int16_t b) { int16_t x[2] = {a, b}; audioB(x, 1); }
void sondea() {}
int16_t entrada(unsigned p, unsigned t, unsigned i, unsigned id) { if (p) return 0; t &= RETRO_DEVICE_MASK; if (t == RETRO_DEVICE_JOYPAD) return id == RETRO_DEVICE_ID_JOYPAD_MASK ? (int16_t) bot.load() : (bot.load() >> id) & 1; if (t == RETRO_DEVICE_ANALOG) return i == 0 ? (id ? ey : ex).load() : i == 1 ? (id ? cy : cx).load() : 0; return 0; }

void Maquina::corre() {
    auto avisa = [&](const std::string &x) { std::lock_guard<std::mutex> l(m); mal = x; listo = true; cv.notify_all(); };
    if (!egl()) return avisa("Este teléfono no tiene la gráfica necesaria");
    prepara(); k.set_environment(entorno); k.set_video_refresh(video); k.set_audio_sample(audio1); k.set_audio_sample_batch(audioB); k.set_input_poll(sondea); k.set_input_state(entrada); k.init();
    datos = lee(rom); retro_game_info g{rom.c_str(), datos.data(), datos.size(), nullptr};
    if (datos.empty() || !k.load_game(&g)) { k.deinit(); return avisa("No se pudo abrir ese juego"); }
    retro_system_av_info av{}; k.get_system_av_info(&av); asp = av.geometry.aspect_ratio; fps = av.timing.fps > 1 ? av.timing.fps : 60;
    if (hw) { lienzo(std::max(av.geometry.max_width, av.geometry.base_width), std::max(av.geometry.max_height, av.geometry.base_height)); if (cb.context_reset) cb.context_reset(); }
    { auto v = lee(sram); void *p = k.get_memory_data(RETRO_MEMORY_SAVE_RAM); size_t n = k.get_memory_size(RETRO_MEMORY_SAVE_RAM); if (p && !v.empty()) memcpy(p, v.data(), std::min(n, v.size())); if (p) sr.assign((uint8_t *) p, (uint8_t *) p + n); }
    so.abre(av.timing.sample_rate > 1000 ? (int) av.timing.sample_rate : 48000); avisa("");
    DI("corre: %ux%u %.2f c/s %.0f Hz %s", av.geometry.base_width, av.geometry.base_height, fps, av.timing.sample_rate, hw ? "3D" : "2D");
    auto sig = Reloj::now(), ult = sig, med = sig; int n = 0, faltan = est.empty() ? 0 : 200; int nc = 0;
    while (true) {
        { std::unique_lock<std::mutex> l(m); bool p = pausa; if (p) { so.pausa(true); l.unlock(); guardaSram(); l.lock(); } while (true) { while (!or_.empty()) { auto f = std::move(or_.front()); or_.pop_front(); l.unlock(); f(); l.lock(); } if (fin || !pausa) break; cv.wait(l); } if (fin) break; if (p) { so.pausa(false); sig = Reloj::now(); } turbo = rapido > 1; }
        k.run(); n++; nc++; if (!hw && hay) sube();
        if (faltan && n > 2) { if (carga(est)) faltan = 0; else faltan--; } // el estado guardado entra en cuanto el juego ya arrancó
        if (!turbo || n % rapido == 0) pinta();
        auto ya = Reloj::now(); if (ya - ult > std::chrono::seconds(8)) { DI("%.1f c/s, sonido %zu", nc / std::chrono::duration<double>(ya - med).count(), so.hay()); nc = 0; med = ya; ult = ya; guardaSram(); }
        // El paso lo da el reloj; el sonido lo corrige un poco para que nunca falte ni se atrase.
        double paso = 1 / fps / (turbo ? rapido : 1); if (!turbo && so.s) { double b = (double) so.hay() / so.hz; paso *= b > .09 ? 1.03 : b > .07 ? 1.006 : b < .03 ? .97 : b < .045 ? .994 : 1; }
        sig += std::chrono::duration_cast<Reloj::duration>(std::chrono::duration<double>(paso)); if (sig > ya) std::this_thread::sleep_until(sig); else if (ya - sig > std::chrono::milliseconds(120)) sig = ya;
    }
    guardaSram(); so.cierra(); if (hw && cb.context_destroy) cb.context_destroy(); k.unload_game(); k.deinit(); superficie(nullptr); eglMakeCurrent(d, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT); eglDestroySurface(d, pb); eglDestroyContext(d, c);
}
std::string txt(JNIEnv *e, jstring s) { if (!s) return ""; const char *c = e->GetStringUTFChars(s, nullptr); std::string r(c); e->ReleaseStringUTFChars(s, c); return r; }
void cierra() { if (!M) return; { std::lock_guard<std::mutex> l(M->m); M->fin = true; M->cv.notify_all(); } if (M->hilo.joinable()) M->hilo.join(); if (M->k.h) dlclose(M->k.h); M.reset(); yo = nullptr; }
}

F(jstring, juegoAbre)(JNIEnv *e, jobject, jstring nu, jstring rom, jstring dir, jstring sr, jstring es) {
    std::lock_guard<std::mutex> l(mM); cierra(); bot = 0; ex = ey = cx = cy = 0; M = std::make_unique<Maquina>(); yo = M.get(); M->rom = txt(e, rom); M->dir = txt(e, dir); M->sram = txt(e, sr); M->est = txt(e, es); std::string n = txt(e, nu);
    std::string p = "mupen64plus-"; M->vars = {{"nestopia_overscan_v_top", "8"}, {"nestopia_overscan_v_bottom", "8"}, {"nestopia_nospritelimit", "disabled"}, {"nestopia_aspect", "auto"}, {"nestopia_palette", "cxa2025as"}, {p + "rdp-plugin", "gliden64"}, {p + "rsp-plugin", "hle"}, {p + "cpucore", "dynamic_recompiler"}, {p + "43screensize", "960x720"}, {p + "aspect", "4:3"}, {p + "EnableFBEmulation", "True"}, {p + "pak1", "memory"}, {p + "pak2", "memory"}, {p + "ThreadedRenderer", "False"}, {p + "FrameDuping", "True"}};
    if (!M->k.abre(n)) { M.reset(); yo = nullptr; return e->NewStringUTF("No se pudo iniciar el emulador"); }
    M->hilo = std::thread([] { yo->corre(); });
    { std::unique_lock<std::mutex> x(M->m); M->cv.wait(x, [] { return M->listo; }); }
    if (!M->mal.empty()) { std::string s = M->mal; cierra(); return e->NewStringUTF(s.c_str()); }
    if (espera) { ANativeWindow *w = espera; espera = nullptr; M->orden([w] { M->superficie(w); }); }
    return nullptr;
}
F(void, juegoCierra)(JNIEnv *, jobject) { std::lock_guard<std::mutex> l(mM); cierra(); }
F(void, juegoSuperficie)(JNIEnv *e, jobject, jobject s) { std::lock_guard<std::mutex> l(mM); ANativeWindow *w = s ? ANativeWindow_fromSurface(e, s) : nullptr; if (M) M->orden([w] { M->superficie(w); }); else { if (espera) ANativeWindow_release(espera); espera = w; } }
F(void, juegoPausa)(JNIEnv *, jobject, jboolean v) { std::lock_guard<std::mutex> l(mM); if (!M) return; bot = 0; ex = ey = cx = cy = 0; std::lock_guard<std::mutex> x(M->m); M->pausa = v; M->cv.notify_all(); }
F(void, juegoRapido)(JNIEnv *, jobject, jint v) { std::lock_guard<std::mutex> l(mM); if (M) M->orden([v] { M->rapido = v; }); }
F(void, juegoSonido)(JNIEnv *, jobject, jboolean v) { son = v; }
F(void, juegoReinicia)(JNIEnv *, jobject) { std::lock_guard<std::mutex> l(mM); if (M) M->orden([] { M->k.reset(); }); }
F(jboolean, juegoGuarda)(JNIEnv *e, jobject, jstring r) { std::lock_guard<std::mutex> l(mM); bool ok = false; if (M) { std::string s = txt(e, r); M->orden([&] { ok = M->guarda(s); }); } return ok; }
F(jboolean, juegoCarga)(JNIEnv *e, jobject, jstring r) { std::lock_guard<std::mutex> l(mM); bool ok = false; if (M) { std::string s = txt(e, r); M->orden([&] { ok = M->carga(s); }); } return ok; }
F(jintArray, juegoFoto)(JNIEnv *e, jobject) {
    std::lock_guard<std::mutex> l(mM); std::vector<jint> o; if (!M) return nullptr;
    M->orden([&] { auto &m = *M; if (!m.hay) return; int w = m.w, h = m.h; o.resize(2 + w * h); o[0] = w; o[1] = h;
        if (m.hw) { std::vector<uint32_t> t(w * h); GLint f0; glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &f0); glBindFramebuffer(GL_READ_FRAMEBUFFER, m.fb); glPixelStorei(GL_PACK_ALIGNMENT, 4); glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, t.data()); glBindFramebuffer(GL_READ_FRAMEBUFFER, f0); for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { uint32_t c = t[(m.cb.bottom_left_origin ? h - 1 - y : y) * w + x]; o[2 + y * w + x] = (jint) (0xff000000u | (c & 255) << 16 | (c & 0xff00) | (c >> 16 & 255)); } }
        else for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { const uint8_t *q = m.cuadro.data() + y * m.paso; if (m.fmt == RETRO_PIXEL_FORMAT_XRGB8888) o[2 + y * w + x] = (jint) (((const uint32_t *) q)[x] | 0xff000000u); else { uint32_t c = ((const uint16_t *) q)[x]; o[2 + y * w + x] = (jint) (0xff000000u | ((c >> 11) * 255 / 31) << 16 | ((c >> 5 & 63) * 255 / 63) << 8 | ((c & 31) * 255 / 31)); } } });
    if (o.empty()) return nullptr; jintArray a = e->NewIntArray(o.size()); e->SetIntArrayRegion(a, 0, o.size(), o.data()); return a;
}
F(void, boton)(JNIEnv *, jobject, jint i, jboolean v) { if (v) bot |= 1u << i; else bot &= ~(1u << i); }
F(void, eje)(JNIEnv *, jobject, jint x, jint y) { ex = x; ey = y; }
F(void, ejeC)(JNIEnv *, jobject, jint x, jint y) { cx = x; cy = y; }
