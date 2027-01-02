/* Arranque de PachiMicroOS.
   Un AppImage normal necesita FUSE y fusermount; donde faltan, no abre. Este arranque va delante:
   con FUSE usa el arranque oficial de AppImage (incluido tal cual); sin FUSE desempaqueta la suite
   una sola vez en ~/.cache y desde ahí la abre siempre. Nadie tiene que instalar nada. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

extern const unsigned char oficial[], oficial_fin[];
__asm__(".section .rodata\n.global oficial\noficial:\n.incbin \"" OFICIAL "\"\n.global oficial_fin\noficial_fin:\n.byte 0\n.previous\n");

static int hay(const char *n) {
    char p[PATH_MAX], *c = strdup(getenv("PATH") ? getenv("PATH") : "/usr/bin:/bin"), *s = c, *d;
    while ((d = strsep(&s, ":")))
        if (*d && snprintf(p, sizeof p, "%s/%s", d, n) < (int)sizeof p && !access(p, X_OK)) { free(c); return 1; }
    free(c);
    return 0;
}

static int hay_fuse(void) {
    if (getenv("PACHI_SIN_FUSE")) return 0;
    int f = open("/dev/fuse", O_RDWR | O_CLOEXEC);
    if (f < 0) return 0;
    close(f);
    return geteuid() == 0 || hay("fusermount3") || hay("fusermount");
}

static int escribe(int f) {
    const unsigned char *p = oficial;
    while (p < oficial_fin) {
        ssize_t n = write(f, p, (size_t)(oficial_fin - p));
        if (n <= 0) return -1;
        p += n;
    }
    return 0;
}

/* Ejecuta el arranque oficial, que lee este archivo por TARGET_APPIMAGE. */
static void corre(char **argv, char **env) {
    int f = memfd_create("pachimicroos", MFD_CLOEXEC);
    if (f >= 0 && !escribe(f)) fexecve(f, argv, env);
    char t[] = "/tmp/pachi-arranque-XXXXXX", r[64];
    f = mkostemp(t, O_CLOEXEC);
    if (f >= 0 && !escribe(f) && !fchmod(f, 0700)) {
        int l = open(t, O_RDONLY | O_CLOEXEC);
        close(f);
        unlink(t);
        snprintf(r, sizeof r, "/proc/self/fd/%d", l);
        execve(r, argv, env);
    }
    perror("PachiMicroOS no pudo arrancar");
    _exit(127);
}

static int borra(const char *d) {
    pid_t p = fork();
    if (!p) { execlp("rm", "rm", "-rf", "--", d, (char *)0); _exit(1); }
    return waitpid(p, 0, 0);
}

static void avisa(const char *t) {
    fprintf(stderr, "%s\n", t);
    if (!fork()) { execlp("notify-send", "notify-send", "-i", "system-run", "PachiMicroOS", t, (char *)0); _exit(1); }
}

int main(int argc, char **argv) {
    extern char **environ;
    char yo[PATH_MAX], base[PATH_MAX], casa[PATH_MAX + 64], tmp[PATH_MAX + 96], app[PATH_MAX + 128];
    ssize_t n = readlink("/proc/self/exe", yo, sizeof yo - 1);
    if (n < 0) return perror("/proc/self/exe"), 127;
    yo[n] = 0;
    setenv("TARGET_APPIMAGE", yo, 1);
    if ((argc > 1 && !strncmp(argv[1], "--appimage-", 11)) || getenv("APPIMAGE_EXTRACT_AND_RUN") || hay_fuse()) corre(argv, environ);

    struct stat s;
    const char *x = getenv("XDG_CACHE_HOME"), *h = getenv("HOME");
    if (x && *x == '/') snprintf(base, sizeof base, "%s", x);
    else if (h && *h == '/') snprintf(base, sizeof base, "%s/.cache", h);
    else { setenv("APPIMAGE_EXTRACT_AND_RUN", "1", 1); corre(argv, environ); }
    mkdir(base, 0700);
    stat(yo, &s);
    /* otra versión del archivo = otra carpeta */
    snprintf(casa, sizeof casa, "%s/PachiMicroOS-app/%llx-%llx", base, (unsigned long long)s.st_size, (unsigned long long)s.st_mtime);
    snprintf(app, sizeof app, "%s/AppRun", casa);
    if (access(app, X_OK)) {
        snprintf(tmp, sizeof tmp, "%s/PachiMicroOS-app", base);
        borra(tmp); /* versiones anteriores */
        mkdir(tmp, 0700);
        snprintf(tmp, sizeof tmp, "%s.%d", casa, (int)getpid());
        if (mkdir(tmp, 0700)) return perror(tmp), 127;
        avisa("Preparando PachiMicroOS. Solo pasa la primera vez y tarda unos segundos…");
        int est = 1;
        pid_t p = fork();
        if (!p) {
            char *a[] = {argv[0], "--appimage-extract", 0};
            int z = open("/dev/null", O_WRONLY);
            if (chdir(tmp)) _exit(1);
            dup2(z, 1);
            corre(a, environ);
        }
        waitpid(p, &est, 0);
        char raiz[PATH_MAX + 128];
        snprintf(raiz, sizeof raiz, "%s/squashfs-root", tmp);
        if (est || (rename(raiz, casa) && access(app, X_OK))) {
            borra(tmp);
            avisa("No se pudo preparar PachiMicroOS: se necesitan unos 2 GB libres en tu carpeta personal.");
            return 1;
        }
        borra(tmp);
    }
    setenv("APPIMAGE", yo, 1);
    setenv("APPDIR", casa, 1);
    setenv("ARGV0", argv[0], 1);
    argv[0] = app;
    execv(app, argv);
    perror(app);
    return 127;
}
