/*
 * mia_faultfs.c — 운영체제 수준 장애 주입 (Linux, LD_PRELOAD)
 *
 * 파이썬 시험은 함수를 바꿔치기해 고장을 "흉내" 낸다. 이 라이브러리는 그보다 한 층 아래,
 * libc 의 시스템 호출 자체를 실패시킨다. 파이썬 인터프리터·Ren'Py 코드는 고치지 않고 그대로 돈다.
 *   - 디스크가 꽉 참(ENOSPC) · 쓰기 금지 폴더(EACCES/EROFS) · 디스크 오류(EIO)
 *   - 반만 써짐(short write) — write() 가 요청보다 적게 썼다고 돌려준다
 *   - 쓰는 도중 / 바꿔치기 직전·직후에 프로세스가 죽음(SIGKILL) — 정전·강제 종료
 *
 * 만들기:  cc -shared -fPIC -O2 -o mia_faultfs.so mia_faultfs.c -ldl
 * 쓰기:    MIA_FAULT='write:ENOSPC:match=.tmp' LD_PRELOAD=./mia_faultfs.so python3 ...
 *
 * MIA_FAULT 규칙 — 세미콜론(;)으로 여러 개:
 *     <호출>:<동작>[:match=<경로 일부>][:after=<N>][:count=<M>]
 *   호출  open · write · fsync · rename · close
 *   동작  ENOSPC · EACCES · EROFS · EIO · EXDEV · EINTR   (그 errno 로 실패)
 *         short      write 만: 요청의 절반만 쓰고 그 수를 돌려준다(최소 1바이트)
 *         kill       호출하기 전에 SIGKILL — 아무것도 정리하지 못하고 죽는다
 *         killafter  호출한 뒤에 SIGKILL
 *   match 경로(open·rename 은 경로, write·fsync·close 는 그 fd 를 연 경로)에 이 글자가 들어 있을 때만
 *   after 처음 N 번은 그냥 통과(기본 0)   count 최대 M 번만 터짐(기본 무제한)
 *   open 은 쓰기로 여는 것(O_WRONLY·O_RDWR·O_CREAT)에만 — 파이썬이 모듈을 읽는 것은 건드리지 않는다
 *
 * 무엇이 터졌는지는 MIA_FAULT_LOG 파일(있으면)에 한 줄씩 남긴다: "<호출> <동작> <경로>".
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#define MAX_RULES 16
#define MAX_FD 4096
#define PATH_LEN 512

enum op { OP_OPEN, OP_WRITE, OP_FSYNC, OP_RENAME, OP_CLOSE, OP_NONE };
enum act { ACT_ERRNO, ACT_SHORT, ACT_KILL, ACT_KILLAFTER };

struct rule {
    enum op op;
    enum act act;
    int err;
    char match[PATH_LEN];
    long after, count, seen, fired;
};

static struct rule rules[MAX_RULES];
static int nrules = -1;
static char fd_path[MAX_FD][PATH_LEN];

static int (*real_open)(const char *, int, ...);
static int (*real_open64)(const char *, int, ...);
static int (*real_openat)(int, const char *, int, ...);
static int (*real_openat64)(int, const char *, int, ...);
static ssize_t (*real_write)(int, const void *, size_t);
static int (*real_fsync)(int);
static int (*real_fdatasync)(int);
static int (*real_rename)(const char *, const char *);
static int (*real_renameat)(int, const char *, int, const char *);
static int (*real_renameat2)(int, const char *, int, const char *, unsigned int);
static int (*real_close)(int);

static enum op parse_op(const char *s) {
    if (!strcmp(s, "open")) return OP_OPEN;
    if (!strcmp(s, "write")) return OP_WRITE;
    if (!strcmp(s, "fsync")) return OP_FSYNC;
    if (!strcmp(s, "rename")) return OP_RENAME;
    if (!strcmp(s, "close")) return OP_CLOSE;
    return OP_NONE;
}

static int parse_errno(const char *s) {
    static const struct { const char *n; int e; } t[] = {
        {"ENOSPC", ENOSPC}, {"EACCES", EACCES}, {"EROFS", EROFS}, {"EIO", EIO},
        {"EXDEV", EXDEV}, {"EINTR", EINTR}, {"EPERM", EPERM}, {"EDQUOT", EDQUOT}};
    for (size_t i = 0; i < sizeof t / sizeof t[0]; i++)
        if (!strcmp(s, t[i].n)) return t[i].e;
    return 0;
}

static void load_rules(void) {
    if (nrules >= 0) return;
    nrules = 0;
    const char *env = getenv("MIA_FAULT");
    if (!env || !*env) return;
    char buf[2048];
    strncpy(buf, env, sizeof buf - 1);
    buf[sizeof buf - 1] = 0;
    char *save_rule = NULL;
    for (char *r = strtok_r(buf, ";", &save_rule); r && nrules < MAX_RULES; r = strtok_r(NULL, ";", &save_rule)) {
        struct rule *x = &rules[nrules];
        memset(x, 0, sizeof *x);
        x->count = -1;
        char *save_part = NULL;
        char *op = strtok_r(r, ":", &save_part);
        char *act = strtok_r(NULL, ":", &save_part);
        if (!op || !act || (x->op = parse_op(op)) == OP_NONE) continue;
        if (!strcmp(act, "short")) x->act = ACT_SHORT;
        else if (!strcmp(act, "kill")) x->act = ACT_KILL;
        else if (!strcmp(act, "killafter")) x->act = ACT_KILLAFTER;
        else if ((x->err = parse_errno(act))) x->act = ACT_ERRNO;
        else continue;
        for (char *kv = strtok_r(NULL, ":", &save_part); kv; kv = strtok_r(NULL, ":", &save_part)) {
            if (!strncmp(kv, "match=", 6)) strncpy(x->match, kv + 6, PATH_LEN - 1);
            else if (!strncmp(kv, "after=", 6)) x->after = atol(kv + 6);
            else if (!strncmp(kv, "count=", 6)) x->count = atol(kv + 6);
        }
        nrules++;
    }
}

static void note(const char *op, const struct rule *x, const char *path) {
    const char *logp = getenv("MIA_FAULT_LOG");
    if (!logp) return;
    int fd = real_open ? real_open(logp, O_WRONLY | O_CREAT | O_APPEND, 0644) : -1;
    if (fd < 0) return;
    char line[PATH_LEN + 64];
    const char *what = x->act == ACT_SHORT ? "short" : x->act == ACT_KILL ? "kill"
                     : x->act == ACT_KILLAFTER ? "killafter" : strerror(x->err);
    int n = snprintf(line, sizeof line, "%s %s %s\n", op, what, path ? path : "?");
    if (n > 0) real_write(fd, line, (size_t)n);
    real_close(fd);
}

/* 이 호출에 맞는 규칙(없으면 NULL). 맞으면 seen 을 세고, after·count 를 따진다. */
static struct rule *hit(enum op op, const char *path) {
    load_rules();
    for (int i = 0; i < nrules; i++) {
        struct rule *x = &rules[i];
        if (x->op != op) continue;
        if (x->match[0] && (!path || !strstr(path, x->match))) continue;
        x->seen++;
        if (x->seen <= x->after) continue;
        if (x->count >= 0 && x->fired >= x->count) continue;
        x->fired++;
        return x;
    }
    return NULL;
}

static void die_now(void) {
    raise(SIGKILL);
    _exit(137);
}

__attribute__((constructor)) static void init(void) {
    real_open = dlsym(RTLD_NEXT, "open");
    real_open64 = dlsym(RTLD_NEXT, "open64");
    real_openat = dlsym(RTLD_NEXT, "openat");
    real_openat64 = dlsym(RTLD_NEXT, "openat64");
    real_write = dlsym(RTLD_NEXT, "write");
    real_fsync = dlsym(RTLD_NEXT, "fsync");
    real_fdatasync = dlsym(RTLD_NEXT, "fdatasync");
    real_rename = dlsym(RTLD_NEXT, "rename");
    real_renameat = dlsym(RTLD_NEXT, "renameat");
    real_renameat2 = dlsym(RTLD_NEXT, "renameat2");
    real_close = dlsym(RTLD_NEXT, "close");
}

static void remember(int fd, const char *path) {
    if (fd >= 0 && fd < MAX_FD) {
        strncpy(fd_path[fd], path ? path : "", PATH_LEN - 1);
        fd_path[fd][PATH_LEN - 1] = 0;
    }
}

static const char *path_of(int fd) {
    return (fd >= 0 && fd < MAX_FD) ? fd_path[fd] : "";
}

/* ---- open 계열: 쓰기로 여는 것만 ---- */
static int open_common(int dirfd, const char *path, int flags, mode_t mode, int at, int (*fn_open)(const char *, int, ...),
                       int (*fn_openat)(int, const char *, int, ...)) {
    if (flags & (O_WRONLY | O_RDWR | O_CREAT)) {
        struct rule *x = hit(OP_OPEN, path);
        if (x) {
            note("open", x, path);
            if (x->act == ACT_KILL) die_now();
            if (x->act == ACT_ERRNO) { errno = x->err; return -1; }
        }
    }
    int fd = at ? fn_openat(dirfd, path, flags, mode) : fn_open(path, flags, mode);
    remember(fd, path);
    return fd;
}

#define MODE_ARG(flags, mode) \
    mode_t mode = 0; \
    if ((flags) & (O_CREAT | O_TMPFILE)) { va_list ap; va_start(ap, flags); mode = (mode_t)va_arg(ap, int); va_end(ap); }

int open(const char *path, int flags, ...) { MODE_ARG(flags, mode); return open_common(AT_FDCWD, path, flags, mode, 0, real_open, NULL); }
int open64(const char *path, int flags, ...) { MODE_ARG(flags, mode); return open_common(AT_FDCWD, path, flags, mode, 0, real_open64 ? real_open64 : real_open, NULL); }
int openat(int d, const char *path, int flags, ...) { MODE_ARG(flags, mode); return open_common(d, path, flags, mode, 1, NULL, real_openat); }
int openat64(int d, const char *path, int flags, ...) { MODE_ARG(flags, mode); return open_common(d, path, flags, mode, 1, NULL, real_openat64 ? real_openat64 : real_openat); }

/* ---- write ---- */
ssize_t write(int fd, const void *buf, size_t n) {
    struct rule *x = hit(OP_WRITE, path_of(fd));
    if (x) {
        note("write", x, path_of(fd));
        switch (x->act) {
        case ACT_KILL: die_now(); break;
        case ACT_ERRNO: errno = x->err; return -1;
        case ACT_SHORT: {
            size_t half = n > 1 ? n / 2 : n;
            return real_write(fd, buf, half);
        }
        case ACT_KILLAFTER: { ssize_t r = real_write(fd, buf, n); die_now(); return r; }
        }
    }
    return real_write(fd, buf, n);
}

/* ---- fsync ---- */
static int sync_common(int fd, int (*fn)(int), const char *name) {
    struct rule *x = hit(OP_FSYNC, path_of(fd));
    if (x) {
        note(name, x, path_of(fd));
        if (x->act == ACT_KILL) die_now();
        if (x->act == ACT_ERRNO) { errno = x->err; return -1; }
        if (x->act == ACT_KILLAFTER) { fn(fd); die_now(); }
    }
    return fn(fd);
}
int fsync(int fd) { return sync_common(fd, real_fsync, "fsync"); }
int fdatasync(int fd) { return sync_common(fd, real_fdatasync ? real_fdatasync : real_fsync, "fdatasync"); }

/* ---- rename (os.replace) ---- */
static int rename_hit(const char *a, const char *b) {
    struct rule *x = hit(OP_RENAME, a);
    if (!x) x = hit(OP_RENAME, b);
    if (!x) return 0;
    note("rename", x, a);
    if (x->act == ACT_KILL) die_now();
    if (x->act == ACT_ERRNO) { errno = x->err; return -1; }
    if (x->act == ACT_KILLAFTER) return 2;
    return 0;
}
int rename(const char *a, const char *b) {
    int h = rename_hit(a, b);
    if (h < 0) return -1;
    int r = real_rename(a, b);
    if (h == 2) die_now();
    return r;
}
int renameat(int da, const char *a, int db, const char *b) {
    int h = rename_hit(a, b);
    if (h < 0) return -1;
    int r = real_renameat(da, a, db, b);
    if (h == 2) die_now();
    return r;
}
int renameat2(int da, const char *a, int db, const char *b, unsigned int flags) {
    int h = rename_hit(a, b);
    if (h < 0) return -1;
    int r = real_renameat2 ? real_renameat2(da, a, db, b, flags) : real_renameat(da, a, db, b);
    if (h == 2) die_now();
    return r;
}

/* ---- close: fd 표를 비운다 (규칙이 있으면 실패도) ---- */
int close(int fd) {
    struct rule *x = hit(OP_CLOSE, path_of(fd));
    if (x) {
        note("close", x, path_of(fd));
        if (x->act == ACT_KILL) die_now();
        if (x->act == ACT_ERRNO) { remember(fd, ""); real_close(fd); errno = x->err; return -1; }
    }
    remember(fd, "");
    return real_close(fd);
}
