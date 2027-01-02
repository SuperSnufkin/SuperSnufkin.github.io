// Consola: un proceso hijo con su propia terminal.
#include <jni.h>
#include <pty.h>
#include <unistd.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <cstdlib>
#include <string>
#include <vector>
#include <dirent.h>
#include <cerrno>
#define F(r, n) extern "C" JNIEXPORT r JNICALL Java_org_supersnufkin_pachimicroos_Nativo_##n

static std::string txt(JNIEnv *e, jstring s) { const char *c = e->GetStringUTFChars(s, nullptr); std::string r(c); e->ReleaseStringUTFChars(s, c); return r; }

F(jintArray, ptyAbre)(JNIEnv *e, jobject, jstring cmd, jstring dir, jobjectArray env, jint cols, jint filas) {
    std::string c = txt(e, cmd), d = txt(e, dir); std::vector<std::string> v;
    for (int i = 0; i < e->GetArrayLength(env); i++) { auto s = (jstring) e->GetObjectArrayElement(env, i); v.push_back(txt(e, s)); e->DeleteLocalRef(s); }
    std::vector<char *> ev; for (auto &s : v) ev.push_back(s.data()); ev.push_back(nullptr);
    struct winsize w = {(unsigned short) filas, (unsigned short) cols, 0, 0}; int fd; 
    pid_t p = forkpty(&fd, nullptr, nullptr, &w);
    if (p < 0) return nullptr;
    if (p == 0) { // en el hijo: cerrar lo heredado y empezar limpio
        for (int i = 3; i < 1024; i++) close(i);
        sigset_t s; sigemptyset(&s); sigprocmask(SIG_SETMASK, &s, nullptr); for (int i = 1; i < 32; i++) signal(i, SIG_DFL);
        if (chdir(d.c_str())) { if (chdir("/")) {} }
        char *a[] = {(char *) "-sh", nullptr}; execve(c.c_str(), a, ev.data()); _exit(127);
    }
    jint r[2] = {fd, p}; jintArray o = e->NewIntArray(2); e->SetIntArrayRegion(o, 0, 2, r); return o;
}
F(jint, ptyLee)(JNIEnv *e, jobject, jint fd, jbyteArray b) { char t[32768]; ssize_t n; do n = read(fd, t, sizeof t); while (n < 0 && errno == EINTR); if (n > 0) e->SetByteArrayRegion(b, 0, n, (jbyte *) t); return n; }
F(void, ptyEscribe)(JNIEnv *e, jobject, jint fd, jbyteArray b) { jsize n = e->GetArrayLength(b); std::vector<char> t(n); e->GetByteArrayRegion(b, 0, n, (jbyte *) t.data()); for (jsize i = 0; i < n;) { ssize_t k = write(fd, t.data() + i, n - i); if (k <= 0) { if (errno == EINTR) continue; break; } i += k; } }
F(void, ptyTam)(JNIEnv *, jobject, jint fd, jint c, jint f) { struct winsize w = {(unsigned short) f, (unsigned short) c, 0, 0}; ioctl(fd, TIOCSWINSZ, &w); }
F(void, ptyCierra)(JNIEnv *, jobject, jint fd, jint pid) { if (pid > 0) { kill(-pid, SIGHUP); kill(pid, SIGHUP); usleep(20000); if (waitpid(pid, nullptr, WNOHANG) == 0) { kill(-pid, SIGKILL); kill(pid, SIGKILL); waitpid(pid, nullptr, 0); } } if (fd >= 0) close(fd); }
