/* MOUSE — MIA Observable User Simulation Engine (엔진)
 * 설명은 mouse.h. 이 파일은 네 부분으로 나뉜다.
 *   1. 읽기    game 폴더의 .rpy → 논리적 줄
 *   2. 번역    대본 → 명령 배열, 화면 → 버튼 목록
 *   3. 플레이  가상 플레이어가 판마다 게임을 부수려고 한다
 *   4. 보고    부서짐·위험·안 가 본 곳
 */
#include "mouse.h"
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <time.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <dirent.h>
#endif

/* ================================================================ 작은 도구 */
static void *xmalloc(size_t n) { void *p = malloc(n ? n : 1); if (!p) { fputs("mouse: 메모리 부족\n", stderr); exit(3); } return p; }
static void *xrealloc(void *p, size_t n) { p = realloc(p, n ? n : 1); if (!p) { fputs("mouse: 메모리 부족\n", stderr); exit(3); } return p; }
static char *xstrndup(const char *s, size_t n) { char *p = xmalloc(n + 1); memcpy(p, s, n); p[n] = 0; return p; }
static char *xstrdup(const char *s) { return xstrndup(s, strlen(s)); }
#define GROW(arr, n, cap) do { if ((n) >= (cap)) { (cap) = (cap) ? (cap) * 2 : 16; (arr) = xrealloc((arr), sizeof(*(arr)) * (cap)); } } while (0)

typedef struct { char *s; size_t n, cap; } SB;
static void sb_putc(SB *b, char c) { if (b->n + 2 > b->cap) { b->cap = b->cap ? b->cap * 2 : 128; b->s = xrealloc(b->s, b->cap); } b->s[b->n++] = c; b->s[b->n] = 0; }
static void sb_puts(SB *b, const char *s) { while (*s) sb_putc(b, *s++); }
static int is_id0(int c) { return isalpha(c) || c == '_'; }
static int is_id(int c) { return isalnum(c) || c == '_'; }
static const char *skipws(const char *s) { while (*s == ' ' || *s == '\t') s++; return s; }
/* s 가 단어 w 로 시작하고 그 뒤가 식별자 글자가 아니면 그 뒤를, 아니면 NULL */
static const char *word(const char *s, const char *w) {
    size_t n = strlen(w);
    if (strncmp(s, w, n) != 0) return NULL;
    if (is_id((unsigned char)s[n])) return NULL;
    return s + n;
}
/* 점이 들어간 이름 하나를 읽는다 */
static const char *read_name(const char *s, char *out, size_t cap) {
    size_t n = 0;
    if (!is_id0((unsigned char)*s)) { out[0] = 0; return s; }
    while (is_id((unsigned char)*s) || (*s == '.' && is_id0((unsigned char)s[1]))) { if (n + 1 < cap) out[n++] = *s; s++; }
    out[n] = 0;
    return s;
}
/* 따옴표 문자열 하나를 건너뛴다 (s 는 여는 따옴표) */
static const char *skip_str(const char *s) {
    char q = *s++;
    int triple = (s[0] == q && s[1] == q);
    if (triple) s += 2;
    while (*s) {
        if (*s == '\\' && s[1]) { s += 2; continue; }
        if (*s == q) { if (!triple) return s + 1; if (s[1] == q && s[2] == q) return s + 3; }
        s++;
    }
    return s;
}
/* 여는 괄호에서 짝이 맞는 닫는 괄호 바로 뒤까지 */
static const char *skip_group(const char *s) {
    int d = 0;
    while (*s) {
        if (*s == '"' || *s == '\'') { s = skip_str(s); continue; }
        if (*s == '(' || *s == '[' || *s == '{') d++;
        else if (*s == ')' || *s == ']' || *s == '}') { d--; if (d == 0) return s + 1; }
        s++;
    }
    return s;
}
/* 문자열 리터럴의 내용을 꺼낸다 ("x" 'x' _("x") 모두) */
static char *str_lit(const char *s) {
    s = skipws(s);
    if (s[0] == '_' && s[1] == '(') s = skipws(s + 2);
    if (*s == 'r' || *s == 'u') { if (s[1] == '"' || s[1] == '\'') s++; }
    if (*s != '"' && *s != '\'') return NULL;
    const char *e = skip_str(s);
    if (e - s < 2) return NULL;
    return xstrndup(s + 1, (size_t)(e - s - 2));
}
static void rtrim(char *s) { size_t n = strlen(s); while (n && (s[n - 1] == ' ' || s[n - 1] == '\t' || s[n - 1] == '\r')) s[--n] = 0; }

/* 최상위 쉼표로 나눈 인자 (괄호 안은 그대로). 결과는 새로 할당한 문자열들 */
static int split_args(const char *s, const char *end, char **out, int cap) {
    int n = 0, d = 0;
    const char *st = s;
    while (s < end) {
        if (*s == '"' || *s == '\'') { s = skip_str(s); continue; }
        if (*s == '(' || *s == '[' || *s == '{') d++;
        else if (*s == ')' || *s == ']' || *s == '}') d--;
        else if (*s == ',' && d == 0) {
            if (n < cap) { char *a = xstrndup(st, (size_t)(s - st)); rtrim(a); out[n++] = xstrdup(skipws(a)); free(a); }
            st = s + 1;
        }
        s++;
    }
    const char *t = skipws(st);
    if (t < end && n < cap) { char *a = xstrndup(t, (size_t)(end - t)); rtrim(a); if (*a) out[n++] = a; else free(a); }
    return n;
}
static void free_args(char **a, int n) { for (int i = 0; i < n; i++) free(a[i]); }

/* ================================================================ 자료 구조 */
#define MAXSCR 2048
typedef struct { int file, line, ind; char *t; } Line;

enum { OP_NOP, OP_LABEL, OP_SAY, OP_EXEC, OP_SETUNK, OP_JUMP, OP_CALL, OP_CALLSCREEN, OP_SHOWSCREEN,
       OP_RETURN, OP_IF, OP_GOTO, OP_MENU, OP_END, OP_DYN, OP_REFLABEL, OP_HIDESCREEN };
static const char *OPNAME[] = { "nop", "label", "say", "$", "python", "jump", "call", "call screen", "show screen",
                                "return", "if", "goto", "menu", "end", "dynamic", "ref", "hide screen" };

typedef struct {
    unsigned char op;
    unsigned char flag;    /* EXEC: 1 = 되풀이되면 안 되는 persistent 변경. CALLSCREEN: 1 = timeout */
    int a, b;              /* 해석된 대상 (라벨 pc·화면 번호), 선택지 수 등 */
    int file, line;
    char *s;               /* 이름·조건·파이썬 */
    int *cov;              /* IF: [거짓, 참] / CALLSCREEN: 선택지별 */
    int aop, ntv, *tv;     /* EXEC 미리 분석: 대입 연산, 대상 변수들 */
    const char *rhs;       /* EXEC: 오른쪽 식 (s 안을 가리킴) */
} Ins;

typedef struct { char *name; int pc; int file, line; long hits; int refs; } Label;
typedef struct { char *text; char *cond; int pc; long hits; } Choice;
typedef struct { int nc; Choice *c; } Menu;

enum { A_NONE, A_RETURN, A_JUMP, A_CALL, A_SHOW, A_SHOWMENU, A_HIDE, A_START, A_MAINMENU, A_QUIT,
       A_SAVE, A_LOAD, A_FILE, A_ROLLBACK, A_SKIP, A_FUNC, A_INPUT };
static const char *ANAME[] = { "-", "Return", "Jump", "Call", "Show", "ShowMenu", "Hide", "Start", "MainMenu", "Quit",
                               "Save", "Load", "FileAction", "Rollback", "Skip", "Function", "input" };
typedef struct { unsigned char kind, lit; long long ival; char *target; int tidx; } Act;
enum { B_BUTTON, B_KEY, B_TIMER, B_ON, B_INPUT };
static const char *BNAME[] = { "버튼", "키", "타이머", "on", "입력" };
#define MAXACT 6
typedef struct { int scr, file, line, kind, nact; Act act[MAXACT]; char *label; long hits; } Button;

typedef struct { int file, line, kind; char *label; char *action; } RawBtn;
typedef struct { char *name; char *args; } Use;
typedef struct {
    char *name, *variant;
    int file, line, modal;
    char *params[16]; int nparams;
    RawBtn *raw; int nraw, craw;
    Use *use; int nuse, cuse;
    int eff0, neff;        /* g->btn 안의 실제 버튼 범위 (use 펼친 뒤) */
    int iter0;             /* for ... in (enumerate)(첫 인자): 첫 인자 목록 하나하나가 버튼 */
    long shown;
} Screen;

typedef struct { signed char k; long long i; } Val;   /* k: 0 모름 1 정수 2 None 3 문자열(i=비었나?0:1) */
enum { K_UNK, K_INT, K_NONE, K_STR };

typedef struct { char *name; char *init; } Var;

/* 부서짐 기록 */
enum { F_MISSING_LABEL, F_MISSING_SCREEN, F_STUCK, F_INF_LOOP, F_STACK, F_DUP_LABEL, F_DUP_SCREEN, F_EMPTY_CHOICE,
       F_FELL_OFF, F_FALLTHROUGH, F_REPLAY, F_DYNAMIC, F_NO_END, F_FUNC_ONLY, F_NO_CLOSE, F_DEAD_BRANCH, F_ROLLBACK_LEAK };
static const struct { const char *id, *ko; int sev; } FT[] = {
    { "missing_label", "없는 라벨로 간다", 2 },
    { "missing_screen", "없는 화면을 부른다", 2 },
    { "stuck", "빠져나갈 수 없는 화면", 2 },
    { "infinite_loop", "입력 없이 영원히 돈다", 2 },
    { "stack_overflow", "call 이 끝없이 쌓인다", 2 },
    { "duplicate_label", "같은 이름의 라벨이 둘", 2 },
    { "duplicate_screen", "같은 이름의 화면이 둘", 2 },
    { "empty_choice", "고를 것이 없는 선택지", 2 },
    { "fell_off", "대본 파일 끝으로 떨어진다", 1 },
    { "fallthrough", "라벨 끝에서 다음 라벨로 흘러간다", 1 },
    { "replay_side_effect", "불러오기 뒤 같은 기록이 또 쌓인다", 1 },
    { "dynamic_target", "어디로 갈지 대본만 보고는 모른다", 1 },
    { "no_end", "끝나지 않는다", 1 },
    { "function_only_exit", "Function 으로만 나갈 수 있는 화면 (확인 불가)", 1 },
    { "no_close", "열면 닫는 버튼이 없는 화면", 1 },
    { "dead_branch", "선택지에 없는 번호를 검사한다", 1 },
    { "rollback_leak", "되감기가 꺼져 있는데 되감기 버튼이 있다", 1 },
};

typedef struct {
    int type; char *where; char *msg; long count; uint64_t seed; long episode; char *trace;
} Finding;

struct mouse_game {
    char *dir;
    char **files; int nfiles;
    Line *L; int nl, cl;
    Ins *ins; int ni, ci;
    Label *lab; int nlab, clab;
    Menu *menu; int nmenu, cmenu;
    Screen *scr; int nscr, cscr;
    Button *btn; int nbtn, cbtn;
    Var *var; int nvar, cvar;
    int *vhash; int vhcap;
    char **overlay; int nover, cover;
    char **reflabel; int nref, cref;   /* 파이썬 속 call_in_new_context 등 */
    int rollback_enabled;
    int unknown_stmts;
    int start_label, ret_var;
    int game_menu_screen, main_menu_screen;
};

struct mouse_report {
    Finding *f; int nf, cf;
    long episodes, endings, abandoned, crashed, limited;
    long inter_total, ops_total;
    long saves, loads, rollbacks_blocked, rollbacks, skips, menus, ignored;
    double seconds;
    uint64_t seed;
};

/* ================================================================ 1. 읽기 */
static int cmp_str(const void *a, const void *b) { return strcmp(*(char *const *)a, *(char *const *)b); }

static int list_rpy(const char *dir, char ***out) {
    char **v = NULL; int n = 0, cap = 0;
#ifdef _WIN32
    char pat[4096]; snprintf(pat, sizeof pat, "%s\\*.rpy", dir);
    WIN32_FIND_DATAA fd; HANDLE h = FindFirstFileA(pat, &fd);
    if (h == INVALID_HANDLE_VALUE) { *out = NULL; return 0; }
    do { if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) { GROW(v, n, cap); v[n++] = xstrdup(fd.cFileName); } } while (FindNextFileA(h, &fd));
    FindClose(h);
#else
    DIR *d = opendir(dir);
    if (!d) { *out = NULL; return -1; }
    struct dirent *e;
    while ((e = readdir(d))) {
        size_t k = strlen(e->d_name);
        if (k > 4 && strcmp(e->d_name + k - 4, ".rpy") == 0) { GROW(v, n, cap); v[n++] = xstrdup(e->d_name); }
    }
    closedir(d);
#endif
    if (n) qsort(v, (size_t)n, sizeof *v, cmp_str);   /* Ren'Py 처럼 이름 순 */
    *out = v; return n;
}

static char *read_file(const char *path, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    if (n < 0) { fclose(f); return NULL; }
    char *b = xmalloc((size_t)n + 1);
    size_t r = fread(b, 1, (size_t)n, f); fclose(f);
    b[r] = 0; *len = r; return b;
}

/* 물리적 줄을 논리적 줄로: 주석 제거, 괄호·여러 줄 문자열·역슬래시 이어 붙이기 */
static void split_lines(mouse_game *g, int file, const char *src, size_t n) {
    size_t i = 0; int lineno = 1;
    if (n >= 3 && (unsigned char)src[0] == 0xEF && (unsigned char)src[1] == 0xBB && (unsigned char)src[2] == 0xBF) i = 3;
    SB b = { 0 };
    while (i < n) {
        int ind = 0, start = lineno;
        while (i < n && (src[i] == ' ' || src[i] == '\t')) { ind += src[i] == '\t' ? 4 : 1; i++; }
        b.n = 0; if (b.s) b.s[0] = 0;
        int depth = 0; char q = 0; int triple = 0;
        while (i < n) {
            char c = src[i];
            if (q) {
                if (c == '\\' && i + 1 < n) { sb_putc(&b, c); if (src[i + 1] == '\n') { lineno++; sb_putc(&b, 'n'); } else sb_putc(&b, src[i + 1]); i += 2; continue; }
                if (c == '\r') { i++; continue; }
                if (c == '\n') { lineno++; sb_putc(&b, ' '); i++; while (i < n && (src[i] == ' ' || src[i] == '\t')) i++; continue; }
                if (c == q) {
                    if (!triple) { q = 0; sb_putc(&b, c); i++; continue; }
                    if (i + 2 < n && src[i + 1] == q && src[i + 2] == q) { q = 0; sb_puts(&b, triple == 1 ? "\"\"\"" : "'''"); i += 3; continue; }
                }
                sb_putc(&b, c); i++; continue;
            }
            if (c == '#') { while (i < n && src[i] != '\n') i++; continue; }
            if (c == '"' || c == '\'') {
                if (i + 2 < n && src[i + 1] == c && src[i + 2] == c) { q = c; triple = c == '"' ? 1 : 2; sb_putc(&b, c); sb_putc(&b, c); sb_putc(&b, c); i += 3; continue; }
                q = c; triple = 0; sb_putc(&b, c); i++; continue;
            }
            if (c == '(' || c == '[' || c == '{') depth++;
            else if ((c == ')' || c == ']' || c == '}') && depth > 0) depth--;
            if (c == '\\' && i + 1 < n && (src[i + 1] == '\n' || src[i + 1] == '\r')) { i++; if (src[i] == '\r') i++; if (i < n && src[i] == '\n') i++; lineno++; sb_putc(&b, ' '); continue; }
            if (c == '\r') { i++; continue; }
            if (c == '\n') {
                i++; lineno++;
                if (depth > 0) { sb_putc(&b, ' '); while (i < n && (src[i] == ' ' || src[i] == '\t')) i++; continue; }
                break;
            }
            sb_putc(&b, c); i++;
        }
        if (b.n) {
            rtrim(b.s);
            if (b.s[0]) { GROW(g->L, g->nl, g->cl); g->L[g->nl++] = (Line){ file, start, ind, xstrdup(b.s) }; }
        }
    }
    free(b.s);
}

/* ================================================================ 2. 번역 */
static int blockend(mouse_game *g, int i, int lim) {
    int j = i + 1;
    while (j < lim && g->L[j].file == g->L[i].file && g->L[j].ind > g->L[i].ind) j++;
    return j;
}
static int emit(mouse_game *g, int op, int file, int line, const char *s) {
    GROW(g->ins, g->ni, g->ci);
    Ins *I = &g->ins[g->ni];
    memset(I, 0, sizeof *I);
    I->op = (unsigned char)op; I->file = file; I->line = line; I->s = s ? xstrdup(s) : NULL; I->a = -1; I->b = -1;
    return g->ni++;
}

/* 변수 이름표 */
static unsigned hash_str(const char *s) { unsigned h = 2166136261u; while (*s) { h ^= (unsigned char)*s++; h *= 16777619u; } return h; }
static int var_find(const mouse_game *g, const char *name) {
    if (!g->vhcap) return -1;
    unsigned h = hash_str(name) & (unsigned)(g->vhcap - 1);
    while (g->vhash[h] >= 0) { if (strcmp(g->var[g->vhash[h]].name, name) == 0) return g->vhash[h]; h = (h + 1) & (unsigned)(g->vhcap - 1); }
    return -1;
}
static void var_rehash(mouse_game *g) {
    int cap = 64; while (cap < g->nvar * 2 + 2) cap *= 2;
    free(g->vhash); g->vhash = xmalloc(sizeof(int) * (size_t)cap); g->vhcap = cap;
    for (int i = 0; i < cap; i++) g->vhash[i] = -1;
    for (int i = 0; i < g->nvar; i++) {
        unsigned h = hash_str(g->var[i].name) & (unsigned)(cap - 1);
        while (g->vhash[h] >= 0) h = (h + 1) & (unsigned)(cap - 1);
        g->vhash[h] = i;
    }
}
static const char *norm_name(const char *n) { return strncmp(n, "store.", 6) == 0 ? n + 6 : n; }
static int var_add(mouse_game *g, const char *name, const char *init) {
    name = norm_name(name);
    int k = var_find(g, name);
    if (k >= 0) { if (init && !g->var[k].init) g->var[k].init = xstrdup(init); return k; }
    GROW(g->var, g->nvar, g->cvar);
    g->var[g->nvar].name = xstrdup(name); g->var[g->nvar].init = init ? xstrdup(init) : NULL;
    g->nvar++;
    if (g->nvar * 2 >= g->vhcap) var_rehash(g);
    else {
        unsigned h = hash_str(name) & (unsigned)(g->vhcap - 1);
        while (g->vhash[h] >= 0) h = (h + 1) & (unsigned)(g->vhcap - 1);
        g->vhash[h] = g->nvar - 1;
    }
    return g->nvar - 1;
}

/* 파이썬 한 줄의 대입을 찾는다. 돌아오는 값: 0 대입 아님, '=' 대입, '+' '-' 등 복합 대입. lhs/rhs 위치 */
static int find_assign(const char *s, const char **rhs, size_t *lhs_len) {
    int d = 0; const char *p = s;
    while (*p) {
        if (*p == '"' || *p == '\'') { p = skip_str(p); continue; }
        if (*p == '(' || *p == '[' || *p == '{') d++;
        else if (*p == ')' || *p == ']' || *p == '}') d--;
        else if (*p == '=' && d == 0) {
            if (p[1] == '=') { p += 2; continue; }
            char pr = p > s ? p[-1] : 0;
            if (pr == '!' || pr == '<' || pr == '>' || pr == '=') { p++; continue; }
            int op = '=';
            const char *l = p;
            if (pr && strchr("+-*/%|&", pr)) { op = pr; l = p - 1; if (pr == '/' && l > s && l[-1] == '/') l--; if (pr == '*' && l > s && l[-1] == '*') l--; }
            *rhs = p + 1; *lhs_len = (size_t)(l - s);
            return op;
        }
        p++;
    }
    return 0;
}
static int simple_name(const char *s) {
    if (!is_id0((unsigned char)*s)) return 0;
    while (*s) { if (!is_id((unsigned char)*s) && *s != '.') return 0; s++; }
    return 1;
}
/* 대입 대상 이름들을 등록 (튜플이면 하나씩) */
static void register_targets(mouse_game *g, const char *py) {
    const char *rhs; size_t ll;
    int op = find_assign(py, &rhs, &ll);
    if (!op) return;
    char *lhs = xstrndup(py, ll); rtrim(lhs);
    char *args[32]; int n = split_args(lhs, lhs + strlen(lhs), args, 32);
    for (int i = 0; i < n; i++) {
        char *a = args[i]; while (*a == '(' || *a == '[') a++;
        rtrim(a); size_t k = strlen(a); while (k && (a[k - 1] == ')' || a[k - 1] == ']')) a[--k] = 0;
        if (simple_name(a)) var_add(g, a, NULL);
    }
    free_args(args, n); free(lhs);
}

static int label_find(const mouse_game *g, const char *name) {
    for (int i = 0; i < g->nlab; i++) if (strcmp(g->lab[i].name, name) == 0) return i;
    return -1;
}
static int label_def(mouse_game *g, const char *name, int pc, int file, int line) {
    GROW(g->lab, g->nlab, g->clab);
    g->lab[g->nlab] = (Label){ xstrdup(name), pc, file, line, 0, 0 };
    return g->nlab++;
}

/* `$ ...` 한 줄의 파이썬에서 Ren'Py 흐름을 바꾸는 호출을 찾아 명령으로 만든다 */
static void compile_python(mouse_game *g, const Line *ln, const char *py, int uncertain) {
    const char *p;
    register_targets(g, py);
    int at = emit(g, uncertain ? OP_SETUNK : OP_EXEC, ln->file, ln->line, py);
    /* 되풀이되면 안 되는 persistent 변경: persistent.x += 1 / persistent.x = persistent.x + ... */
    {
        const char *rhs; size_t ll; int op = find_assign(py, &rhs, &ll);
        if (op && ll > 11 && strncmp(skipws(py), "persistent.", 11) == 0) {
            char *lhs = xstrndup(skipws(py), ll - (size_t)(skipws(py) - py)); rtrim(lhs);
            if (op != '=' || strstr(rhs, lhs)) g->ins[at].flag = 1;
            free(lhs);
        }
    }
    if ((p = strstr(py, "renpy.jump("))) { char *t = str_lit(p + 11); emit(g, t ? OP_JUMP : OP_DYN, ln->file, ln->line, t ? t : py); free(t); }
    else if ((p = strstr(py, "renpy.call("))) { char *t = str_lit(p + 11); emit(g, t ? OP_CALL : OP_DYN, ln->file, ln->line, t ? t : py); free(t); }
    else if ((p = strstr(py, "renpy.call_screen("))) {
        char *t = str_lit(p + 18);
        if (t) { int k = emit(g, OP_CALLSCREEN, ln->file, ln->line, t); g->ins[k].b = -1; free(t); }
    }
    else if ((p = strstr(py, "renpy.pause(")) || strstr(py, "renpy.input(") || strstr(py, "renpy.say(")) {
        if (!(p && strstr(p, "hard=True"))) emit(g, OP_SAY, ln->file, ln->line, "pause");
    }
    const char *q = py;
    while ((q = strstr(q, "renpy.show_screen("))) { char *t = str_lit(q + 18); if (t) { emit(g, OP_SHOWSCREEN, ln->file, ln->line, t); free(t); } q += 18; }
    q = py;
    while ((q = strstr(q, "renpy.hide_screen("))) { char *t = str_lit(q + 18); if (t) { emit(g, OP_HIDESCREEN, ln->file, ln->line, t); free(t); } q += 18; }
    q = py;
    while ((q = strstr(q, "renpy.call_in_new_context("))) { char *t = str_lit(q + 26); if (t) { emit(g, OP_REFLABEL, ln->file, ln->line, t); free(t); } q += 26; }
}

/* `call screen name(args)` 의 인자: 첫 인자가 리스트면 그 길이, timeout 이 있는지 */
static void screen_call_args(const char *after, char *name, size_t cap, int *count, int *timeout) {
    const char *p = read_name(skipws(after), name, cap);
    *count = -1; *timeout = 0;
    p = skipws(p);
    if (*p != '(') return;
    const char *e = skip_group(p);
    char *args[16]; int n = split_args(p + 1, e - 1, args, 16);
    for (int i = 0; i < n; i++) {
        if (i == 0 && args[0][0] == '[') {
            const char *le = skip_group(args[0]);
            char *items[256]; int m = split_args(args[0] + 1, le - 1, items, 256);
            *count = m; free_args(items, m);
        }
        if (strncmp(args[i], "timeout", 7) == 0) {
            const char *v = skipws(args[i] + 7);
            if (*v == '=') { v = skipws(v + 1); if (!word(v, "None")) *timeout = 1; }
        }
    }
    free_args(args, n);
}

static const char *SKIPWORDS[] = { "show", "scene", "hide", "with", "window", "play", "queue", "stop", "voice", "nvl",
                                   "camera", "image", "define", "default", "init", "transform", "style", "pass", "layeredimage", NULL };

static void compile_block(mouse_game *g, int a, int b);

static void compile_stmt_if(mouse_game *g, int *pi, int b) {
    int i = *pi, ind = g->L[i].ind;
    int ends[256]; int ne = 0;
    for (;;) {
        Line *ln = &g->L[i];
        const char *c = word(ln->t, "if"); if (!c) c = word(ln->t, "elif");
        char *cond = xstrdup(skipws(c)); size_t k = strlen(cond); if (k && cond[k - 1] == ':') cond[--k] = 0; rtrim(cond);
        int e = blockend(g, i, b);
        int ip = emit(g, OP_IF, ln->file, ln->line, cond); free(cond);
        g->ins[ip].cov = xmalloc(sizeof(int) * 2); g->ins[ip].cov[0] = g->ins[ip].cov[1] = 0;
        compile_block(g, i + 1, e);
        if (ne < 256) ends[ne++] = emit(g, OP_GOTO, ln->file, ln->line, NULL);
        g->ins[ip].a = g->ni;
        i = e;
        if (i < b && g->L[i].ind == ind && g->L[i].file == ln->file && word(g->L[i].t, "elif")) continue;
        if (i < b && g->L[i].ind == ind && g->L[i].file == ln->file && word(g->L[i].t, "else")) {
            int e2 = blockend(g, i, b); compile_block(g, i + 1, e2); i = e2;
        }
        break;
    }
    for (int k = 0; k < ne; k++) g->ins[ends[k]].a = g->ni;
    *pi = i;
}

static void compile_menu(mouse_game *g, int i, int e) {
    Line *ln = &g->L[i];
    GROW(g->menu, g->nmenu, g->cmenu);
    int mi = g->nmenu++;
    g->menu[mi].nc = 0; g->menu[mi].c = NULL;
    int ip = emit(g, OP_MENU, ln->file, ln->line, NULL); g->ins[ip].a = mi;
    int ends[128], ne = 0, cc = 0, nc = 0;
    Choice *ch = NULL;
    for (int j = i + 1; j < e;) {
        Line *c = &g->L[j];
        int ce = blockend(g, j, e);
        size_t k = strlen(c->t);
        if ((c->t[0] == '"' || c->t[0] == '\'' || (c->t[0] == '_' && c->t[1] == '(')) && c->t[k - 1] == ':') {
            GROW(ch, nc, cc);
            Choice *x = &ch[nc++];
            x->text = str_lit(c->t); if (!x->text) x->text = xstrdup(c->t);
            const char *after = c->t[0] == '_' ? skip_group(c->t + 1) : skip_str(c->t);
            after = skipws(after);
            x->cond = NULL; x->hits = 0;
            if (word(after, "if")) { char *cd = xstrdup(skipws(after + 2)); size_t n = strlen(cd); if (n && cd[n - 1] == ':') cd[n - 1] = 0; rtrim(cd); x->cond = cd; }
            x->pc = g->ni;
            g->menu[mi].c = ch; g->menu[mi].nc = nc;
            compile_block(g, j + 1, ce);
            if (ne < 128) ends[ne++] = emit(g, OP_GOTO, c->file, c->line, NULL);
        }
        j = ce;
    }
    g->menu[mi].c = ch; g->menu[mi].nc = nc;
    for (int k = 0; k < ne; k++) g->ins[ends[k]].a = g->ni;
}

static void compile_block(mouse_game *g, int a, int b) {
    if (a >= b) return;
    int ind = g->L[a].ind;
    int i = a;
    while (i < b) {
        Line *ln = &g->L[i];
        int e = blockend(g, i, b);
        if (ln->ind != ind) { i = e; continue; }
        const char *t = ln->t, *p;
        if (word(t, "if")) { compile_stmt_if(g, &i, b); continue; }
        if ((p = word(t, "while"))) {
            char *cond = xstrdup(skipws(p)); size_t k = strlen(cond); if (k && cond[k - 1] == ':') cond[--k] = 0; rtrim(cond);
            int top = g->ni;
            int ip = emit(g, OP_IF, ln->file, ln->line, cond); free(cond);
            g->ins[ip].cov = xmalloc(sizeof(int) * 2); g->ins[ip].cov[0] = g->ins[ip].cov[1] = 0;
            compile_block(g, i + 1, e);
            int gt = emit(g, OP_GOTO, ln->file, ln->line, NULL); g->ins[gt].a = top;
            g->ins[ip].a = g->ni;
            i = e; continue;
        }
        if (word(t, "menu")) { compile_menu(g, i, e); i = e; continue; }
        if ((p = word(t, "label"))) {
            char name[256]; read_name(skipws(p), name, sizeof name);
            int pc = emit(g, OP_LABEL, ln->file, ln->line, name);
            g->ins[pc].a = label_def(g, name, pc, ln->file, ln->line);
            compile_block(g, i + 1, e); i = e; continue;
        }
        if (t[0] == '$') { compile_python(g, ln, skipws(t + 1), 0); i = e; continue; }
        if ((p = word(t, "python"))) {
            for (int j = i + 1; j < e; j++) compile_python(g, &g->L[j], g->L[j].t, 1);
            i = e; continue;
        }
        if ((p = word(t, "jump"))) {
            p = skipws(p);
            if (word(p, "expression")) emit(g, OP_DYN, ln->file, ln->line, t);
            else { char name[256]; read_name(p, name, sizeof name); emit(g, OP_JUMP, ln->file, ln->line, name); }
            i = e; continue;
        }
        if ((p = word(t, "call"))) {
            p = skipws(p);
            const char *sc = word(p, "screen");
            if (sc) {
                char name[256]; int cnt, to;
                screen_call_args(sc, name, sizeof name, &cnt, &to);
                int k = emit(g, OP_CALLSCREEN, ln->file, ln->line, name);
                g->ins[k].b = cnt; g->ins[k].flag = (unsigned char)to;
                if (cnt > 0) { g->ins[k].cov = xmalloc(sizeof(int) * (size_t)cnt); memset(g->ins[k].cov, 0, sizeof(int) * (size_t)cnt); }
            } else if (word(p, "expression")) emit(g, OP_DYN, ln->file, ln->line, t);
            else { char name[256]; read_name(p, name, sizeof name); emit(g, OP_CALL, ln->file, ln->line, name); }
            i = e; continue;
        }
        if ((p = word(t, "return"))) { p = skipws(p); emit(g, OP_RETURN, ln->file, ln->line, *p ? p : NULL); i = e; continue; }
        if ((p = word(t, "pause"))) { emit(g, OP_SAY, ln->file, ln->line, "pause"); i = e; continue; }
        if ((p = word(t, "show")) && (p = word(skipws(p), "screen"))) {
            char name[256]; read_name(skipws(p), name, sizeof name); emit(g, OP_SHOWSCREEN, ln->file, ln->line, name); i = e; continue;
        }
        if ((p = word(t, "hide")) && (p = word(skipws(p), "screen"))) {
            char name[256]; read_name(skipws(p), name, sizeof name); emit(g, OP_HIDESCREEN, ln->file, ln->line, name); i = e; continue;
        }
        {
            int skip = 0;
            for (int k = 0; SKIPWORDS[k]; k++) if (word(t, SKIPWORDS[k])) { skip = 1; break; }
            if (skip) { i = e; continue; }
        }
        /* 대사: "..." 또는 화자 [속성...] "..." */
        if (t[0] == '"' || t[0] == '\'') { emit(g, OP_SAY, ln->file, ln->line, "say"); i = e; continue; }
        if (is_id0((unsigned char)t[0]) && strchr(t, '"')) {
            const char *q = t; int ok = 1;
            while (*q && *q != '"') { if (!(is_id((unsigned char)*q) || *q == ' ' || *q == '.' || *q == '-' || *q == '@')) { ok = 0; break; } q++; }
            if (ok) { emit(g, OP_SAY, ln->file, ln->line, "say"); i = e; continue; }
        }
        g->unknown_stmts++;
        i = e;
    }
}

/* ---- 화면 */
static char *extract_action(const char *t) {
    const char *p = t; int d = 0;
    while (*p) {
        if (*p == '"' || *p == '\'') { p = skip_str(p); continue; }
        if (*p == '(' || *p == '[' || *p == '{') d++;
        else if (*p == ')' || *p == ']' || *p == '}') d--;
        else if (d == 0 && (p == t || p[-1] == ' ') && word(p, "action")) {
            const char *s = skipws(p + 6), *q = s; int dd = 0;
            while (*q) {
                if (*q == '"' || *q == '\'') { q = skip_str(q); continue; }
                if (*q == '(' || *q == '[' || *q == '{') dd++;
                else if (*q == ')' || *q == ']' || *q == '}') dd--;
                else if (dd == 0 && (*q == ' ' || *q == ':')) break;
                q++;
            }
            return xstrndup(s, (size_t)(q - s));
        }
        p++;
    }
    return NULL;
}
static void screen_add_raw(Screen *s, int file, int line, int kind, const char *label, char *action) {
    GROW(s->raw, s->nraw, s->craw);
    RawBtn *r = &s->raw[s->nraw++];
    r->file = file; r->line = line; r->kind = kind;
    r->label = xstrndup(label, strlen(label) > 60 ? 60 : strlen(label));
    r->action = action;
}
static void parse_screen(mouse_game *g, int i, int e) {
    Line *ln = &g->L[i];
    GROW(g->scr, g->nscr, g->cscr);
    Screen *s = &g->scr[g->nscr++];
    memset(s, 0, sizeof *s);
    char name[256];
    const char *p = read_name(skipws(word(ln->t, "screen")), name, sizeof name);
    s->name = xstrdup(name); s->file = ln->file; s->line = ln->line; s->eff0 = -1;
    p = skipws(p);
    if (*p == '(') {
        const char *pe = skip_group(p);
        char *args[16]; int n = split_args(p + 1, pe - 1, args, 16);
        for (int k = 0; k < n && k < 16; k++) { char nm[128]; read_name(args[k][0] == '*' ? args[k] + (args[k][1] == '*' ? 2 : 1) : args[k], nm, sizeof nm); s->params[s->nparams++] = xstrdup(nm); }
        free_args(args, n);
    }
    for (int j = i + 1; j < e; j++) {
        Line *c = &g->L[j];
        const char *t = c->t, *q;
        if ((q = word(t, "for")) && s->nparams) {
            const char *in = strstr(q, " in ");
            if (in && strstr(in, s->params[0])) { const char *x = strstr(in, s->params[0]); if (!is_id((unsigned char)x[strlen(s->params[0])]) && !is_id((unsigned char)x[-1])) s->iter0 = 1; }
        }
        if ((q = word(t, "variant"))) { free(s->variant); s->variant = str_lit(q); continue; }
        if ((q = word(t, "modal"))) { if (word(skipws(q), "True")) s->modal = 1; continue; }
        if ((q = word(t, "use"))) {
            GROW(s->use, s->nuse, s->cuse);
            char nm[256]; const char *r = read_name(skipws(q), nm, sizeof nm);
            r = skipws(r);
            char *args = NULL;
            if (*r == '(') { const char *re = skip_group(r); args = xstrndup(r + 1, (size_t)(re - r - 2)); }
            s->use[s->nuse].name = xstrdup(nm); s->use[s->nuse].args = args; s->nuse++;
            continue;
        }
        if ((q = word(t, "input"))) {
            if (!strstr(t, "value ") || strstr(t, "returnable=True") || strstr(t, "returnable = True"))
                screen_add_raw(s, c->file, c->line, B_INPUT, "input", NULL);
            continue;
        }
        char *act = extract_action(t);
        if (!act) continue;
        int kind = B_BUTTON;
        if (word(t, "key")) kind = B_KEY;
        else if (word(t, "timer")) kind = B_TIMER;
        else if (word(t, "on")) kind = B_ON;
        const char *label = t;
        if (word(t, "action") && j > i + 1) label = g->L[j - 1].t;   /* button: 블록 안의 action 줄 */
        char *lit = NULL;
        if ((q = word(t, "textbutton"))) lit = str_lit(q);
        else if ((q = word(t, "key"))) lit = str_lit(q);
        screen_add_raw(s, c->file, c->line, kind, lit ? lit : label, act);
        free(lit);
    }
}

static int screen_find(const mouse_game *g, const char *name) {
    int best = -1;
    for (int i = 0; i < g->nscr; i++) {
        if (strcmp(g->scr[i].name, name) != 0) continue;
        const char *v = g->scr[i].variant;
        if (!v || strcmp(v, "pc") == 0 || strcmp(v, "large") == 0) return i;
        if (best < 0) best = i;
    }
    return best;
}

/* 행동 식 하나 → Act */
static void parse_act(mouse_game *g, const char *s, Act *a) {
    memset(a, 0, sizeof *a); a->tidx = -1;
    s = skipws(s);
    char nm[128]; const char *p = read_name(s, nm, sizeof nm);
    p = skipws(p);
    char *arg0 = NULL;
    int has_paren = *p == '(';
    if (has_paren) {
        const char *e = skip_group(p);
        char *args[8]; int n = split_args(p + 1, e - 1, args, 8);
        if (n) { arg0 = xstrdup(args[0]); }
        free_args(args, n);
    }
    if (!nm[0] || strcmp(nm, "None") == 0 || strcmp(nm, "NullAction") == 0) { a->kind = A_NONE; }
    else if (strcmp(nm, "Return") == 0) {
        a->kind = A_RETURN; a->lit = 2;   /* 2 = 값 없음(None) */
        if (arg0) {
            char *end; long long v = strtoll(arg0, &end, 10);
            if (end != arg0 && *skipws(end) == 0) { a->lit = 1; a->ival = v; }
            else if (strcmp(arg0, "True") == 0) { a->lit = 1; a->ival = 1; }
            else if (strcmp(arg0, "False") == 0) { a->lit = 1; a->ival = 0; }
            else if (strcmp(arg0, "None") == 0) a->lit = 2;
            else a->lit = 0;              /* 값을 대본만 보고는 모름 */
        }
    }
    else if (strcmp(nm, "Jump") == 0 || strcmp(nm, "Call") == 0) { a->kind = nm[0] == 'J' ? A_JUMP : A_CALL; a->target = arg0 ? str_lit(arg0) : NULL; }
    else if (strcmp(nm, "Show") == 0 || strcmp(nm, "ToggleScreen") == 0) { a->kind = A_SHOW; a->target = arg0 ? str_lit(arg0) : NULL; }
    else if (strcmp(nm, "ShowMenu") == 0) { a->kind = A_SHOWMENU; a->target = arg0 ? str_lit(arg0) : NULL; if (!arg0) a->target = xstrdup("save"); }
    else if (strcmp(nm, "Hide") == 0) { a->kind = A_HIDE; a->target = arg0 ? str_lit(arg0) : NULL; }
    else if (strcmp(nm, "Start") == 0) { a->kind = A_START; a->target = arg0 ? str_lit(arg0) : xstrdup("start"); }
    else if (strcmp(nm, "MainMenu") == 0) a->kind = A_MAINMENU;
    else if (strcmp(nm, "Quit") == 0) a->kind = A_QUIT;
    else if (strcmp(nm, "FileSave") == 0 || strcmp(nm, "QuickSave") == 0) a->kind = A_SAVE;
    else if (strcmp(nm, "FileLoad") == 0 || strcmp(nm, "QuickLoad") == 0) a->kind = A_LOAD;
    else if (strcmp(nm, "FileAction") == 0) a->kind = A_FILE;
    else if (strcmp(nm, "Rollback") == 0 || strcmp(nm, "RollForward") == 0) a->kind = A_ROLLBACK;
    else if (strcmp(nm, "Skip") == 0) a->kind = A_SKIP;
    else a->kind = A_FUNC;
    if (a->target && (a->kind == A_JUMP || a->kind == A_CALL || a->kind == A_START)) {
        a->tidx = label_find(g, a->target);
        if (a->tidx >= 0) g->lab[a->tidx].refs++;
    }
    if (a->target && (a->kind == A_SHOW || a->kind == A_SHOWMENU || a->kind == A_HIDE)) a->tidx = screen_find(g, a->target);
    free(arg0);
}

static void flatten(mouse_game *g, int si, int owner, char **pn, char **pv, int np, int depth) {
    Screen *s = &g->scr[si];
    for (int k = 0; k < s->nraw; k++) {
        RawBtn *r = &s->raw[k];
        GROW(g->btn, g->nbtn, g->cbtn);
        Button *b = &g->btn[g->nbtn++];
        memset(b, 0, sizeof *b);
        b->scr = owner; b->file = r->file; b->line = r->line; b->kind = r->kind; b->label = xstrdup(r->label);
        if (r->kind == B_INPUT) { b->nact = 1; b->act[0].kind = A_INPUT; b->act[0].tidx = -1; continue; }
        const char *expr = r->action;
        for (int q = 0; q < np; q++) if (strcmp(expr, pn[q]) == 0 && pv[q]) { expr = pv[q]; break; }
        expr = skipws(expr);
        if (*expr == '[') {
            const char *e = skip_group(expr);
            char *items[MAXACT]; int n = split_args(expr + 1, e - 1, items, MAXACT);
            for (int q = 0; q < n; q++) parse_act(g, items[q], &b->act[q]);
            b->nact = n; free_args(items, n);
        } else { parse_act(g, expr, &b->act[0]); b->nact = 1; }
    }
    if (depth > 8) return;
    for (int k = 0; k < s->nuse; k++) {
        int ui = screen_find(g, s->use[k].name);
        if (ui < 0) continue;
        Screen *u = &g->scr[ui];
        char *vals[16] = { 0 }; char *args[16]; int n = 0;
        if (s->use[k].args) n = split_args(s->use[k].args, s->use[k].args + strlen(s->use[k].args), args, 16);
        int pos = 0;
        for (int q = 0; q < n; q++) {
            const char *rhs; size_t ll;
            if (is_id0((unsigned char)args[q][0]) && find_assign(args[q], &rhs, &ll) == '=') {
                char *kn = xstrndup(args[q], ll); rtrim(kn);
                for (int z = 0; z < u->nparams; z++) if (strcmp(u->params[z], kn) == 0) vals[z] = xstrdup(skipws(rhs));
                free(kn);
            } else if (pos < u->nparams) vals[pos++] = xstrdup(args[q]);
        }
        free_args(args, n);
        flatten(g, ui, owner, u->params, vals, u->nparams, depth + 1);
        for (int z = 0; z < 16; z++) free(vals[z]);
    }
}

/* ---- 부서짐 기록 */
static Finding *finding(mouse_report *r, int type, const char *where, const char *msg, uint64_t seed, long ep, const char *trace) {
    for (int i = 0; i < r->nf; i++)
        if (r->f[i].type == type && strcmp(r->f[i].where, where) == 0) {
            Finding *f = &r->f[i];
            if (f->episode < 0 && ep >= 0) { f->episode = ep; f->seed = seed; f->count = 0; free(f->trace); f->trace = trace ? xstrdup(trace) : NULL; }
            if (ep >= 0) f->count++;
            return f;
        }
    GROW(r->f, r->nf, r->cf);
    Finding *f = &r->f[r->nf++];
    f->type = type; f->where = xstrdup(where); f->msg = xstrdup(msg); f->count = ep >= 0; f->seed = seed; f->episode = ep;
    f->trace = trace ? xstrdup(trace) : NULL;
    return f;
}
static void where_of(const mouse_game *g, int file, int line, char *out, size_t cap) {
    if (file < 0) snprintf(out, cap, "?"); else snprintf(out, cap, "%s:%d", g->files[file], line);
}

static void static_checks(mouse_game *g, mouse_report *r) {
    char w[512], m[512];
    for (int i = 0; i < g->nlab; i++)
        for (int j = i + 1; j < g->nlab; j++)
            if (strcmp(g->lab[i].name, g->lab[j].name) == 0) {
                where_of(g, g->lab[j].file, g->lab[j].line, w, sizeof w);
                snprintf(m, sizeof m, "label %s (먼저 %s:%d)", g->lab[i].name, g->files[g->lab[i].file], g->lab[i].line);
                finding(r, F_DUP_LABEL, w, m, 0, -1, NULL);
            }
    for (int i = 0; i < g->nscr; i++)
        for (int j = i + 1; j < g->nscr; j++) {
            Screen *a = &g->scr[i], *b = &g->scr[j];
            if (strcmp(a->name, b->name) != 0) continue;
            if ((a->variant == NULL) != (b->variant == NULL)) continue;
            if (a->variant && strcmp(a->variant, b->variant) != 0) continue;
            where_of(g, b->file, b->line, w, sizeof w);
            snprintf(m, sizeof m, "screen %s (먼저 %s:%d)", a->name, g->files[a->file], a->line);
            finding(r, F_DUP_SCREEN, w, m, 0, -1, NULL);
        }
    for (int i = 0; i < g->ni; i++) {
        Ins *I = &g->ins[i];
        where_of(g, I->file, I->line, w, sizeof w);
        if ((I->op == OP_JUMP || I->op == OP_CALL || I->op == OP_REFLABEL) && I->a < 0) {
            snprintf(m, sizeof m, "%s %s", I->op == OP_REFLABEL ? "call_in_new_context" : OPNAME[I->op], I->s);
            finding(r, F_MISSING_LABEL, w, m, 0, -1, NULL);
        }
        if ((I->op == OP_CALLSCREEN || I->op == OP_SHOWSCREEN) && I->a < 0) {
            snprintf(m, sizeof m, "%s %s", OPNAME[I->op], I->s);
            finding(r, F_MISSING_SCREEN, w, m, 0, -1, NULL);
        }
        if (I->op == OP_CALLSCREEN && I->b == 0) { snprintf(m, sizeof m, "call screen %s([])", I->s); finding(r, F_EMPTY_CHOICE, w, m, 0, -1, NULL); }
        if (I->op == OP_DYN) finding(r, F_DYNAMIC, w, I->s, 0, -1, NULL);
        /* call screen 바로 뒤 `if _return == N` 인데 N 이 선택지 수 이상 */
        if (I->op == OP_CALLSCREEN && I->b > 0) {
            for (int j = i + 1; j < g->ni && j < i + 4; j++) {
                Ins *J = &g->ins[j];
                if (J->op != OP_IF || !J->s) continue;
                const char *p = strstr(J->s, "_return");
                if (!p) continue;
                p = skipws(p + 7);
                if (p[0] == '=' && p[1] == '=') {
                    long v = strtol(skipws(p + 2), NULL, 10);
                    if (v >= I->b || v < 0) {
                        where_of(g, J->file, J->line, w, sizeof w);
                        snprintf(m, sizeof m, "if %s — 선택지는 %d개 (0~%d)", J->s, I->b, I->b - 1);
                        finding(r, F_DEAD_BRANCH, w, m, 0, -1, NULL);
                    }
                }
                break;
            }
        }
    }
    for (int i = 0; i < g->nbtn; i++) {
        Button *b = &g->btn[i];
        for (int k = 0; k < b->nact; k++) {
            Act *a = &b->act[k];
            where_of(g, b->file, b->line, w, sizeof w);
            if ((a->kind == A_JUMP || a->kind == A_CALL || a->kind == A_START) && a->target && a->tidx < 0) {
                snprintf(m, sizeof m, "%s(\"%s\") — screen %s", ANAME[a->kind], a->target, g->scr[b->scr].name);
                finding(r, F_MISSING_LABEL, w, m, 0, -1, NULL);
            }
            if ((a->kind == A_SHOW || a->kind == A_SHOWMENU) && a->target && a->tidx < 0) {
                snprintf(m, sizeof m, "%s(\"%s\") — screen %s", ANAME[a->kind], a->target, g->scr[b->scr].name);
                finding(r, F_MISSING_SCREEN, w, m, 0, -1, NULL);
            }
            if (a->kind == A_ROLLBACK && !g->rollback_enabled) {
                snprintf(m, sizeof m, "screen %s — config.rollback_enabled = False", g->scr[b->scr].name);
                finding(r, F_ROLLBACK_LEAK, w, m, 0, -1, NULL);
            }
        }
    }
    for (int i = 0; i < g->nover; i++)
        if (screen_find(g, g->overlay[i]) < 0) { snprintf(m, sizeof m, "config.overlay_screens 의 %s", g->overlay[i]); finding(r, F_MISSING_SCREEN, "options", m, 0, -1, NULL); }
    for (int i = 0; i < g->nref; i++)
        if (label_find(g, g->reflabel[i]) < 0) { snprintf(m, sizeof m, "파이썬 속 라벨 %s", g->reflabel[i]); finding(r, F_MISSING_LABEL, "init python", m, 0, -1, NULL); }
}

/* ---- 불러오기 */
mouse_game *mouse_load(const char *dir, char *err, size_t errlen) {
    mouse_game *g = xmalloc(sizeof *g);
    memset(g, 0, sizeof *g);
    g->dir = xstrdup(dir);
    g->rollback_enabled = 1;
    g->nfiles = list_rpy(dir, &g->files);
    if (g->nfiles <= 0) { snprintf(err, errlen, "%s 에서 .rpy 파일을 찾지 못했어요", dir); mouse_free(g); return NULL; }
    var_rehash(g);
    for (int f = 0; f < g->nfiles; f++) {
        char path[4096]; size_t n;
#ifdef _WIN32
        snprintf(path, sizeof path, "%s\\%s", dir, g->files[f]);
#else
        snprintf(path, sizeof path, "%s/%s", dir, g->files[f]);
#endif
        char *src = read_file(path, &n);
        if (!src) { snprintf(err, errlen, "%s 를 읽지 못했어요", path); mouse_free(g); return NULL; }
        split_lines(g, f, src, n);
        free(src);
    }
    /* 최상위 줄 하나씩 */
    int curfile = -1;
    for (int i = 0; i < g->nl;) {
        Line *ln = &g->L[i];
        if (ln->file != curfile) {
            if (curfile >= 0) emit(g, OP_END, curfile, 0, NULL);
            curfile = ln->file;
        }
        int e = blockend(g, i, g->nl);
        const char *t = ln->t, *p;
        if (ln->ind == 0 && (p = word(t, "label"))) {
            char name[256]; read_name(skipws(p), name, sizeof name);
            int pc = emit(g, OP_LABEL, ln->file, ln->line, name);
            g->ins[pc].a = label_def(g, name, pc, ln->file, ln->line);
            compile_block(g, i + 1, e);
        } else if (ln->ind == 0 && word(t, "screen")) {
            parse_screen(g, i, e);
        } else if (ln->ind == 0 && ((p = word(t, "default")) || (p = word(t, "define")))) {
            const char *rhs; size_t ll; p = skipws(p);
            if (*p == '-' || isdigit((unsigned char)*p)) { while (*p && *p != ' ') p++; p = skipws(p); }
            if (find_assign(p, &rhs, &ll) == '=') {
                char *nm = xstrndup(p, ll); rtrim(nm);
                if (strcmp(nm, "config.rollback_enabled") == 0) g->rollback_enabled = !word(skipws(rhs), "False");
                if (simple_name(nm)) var_add(g, nm, skipws(rhs));
                free(nm);
            }
        } else {
            /* init python 등: 흐름과 관련된 참조만 줍는다 */
            for (int j = i; j < e; j++) {
                const char *s = g->L[j].t, *q;
                if ((q = strstr(s, "config.overlay_screens.append("))) { char *x = str_lit(q + 30); if (x) { GROW(g->overlay, g->nover, g->cover); g->overlay[g->nover++] = x; } }
                q = s;
                while ((q = strstr(q, "renpy.call_in_new_context("))) { char *x = str_lit(q + 26); if (x) { GROW(g->reflabel, g->nref, g->cref); g->reflabel[g->nref++] = x; } q += 26; }
            }
        }
        i = e;
    }
    if (curfile >= 0) emit(g, OP_END, curfile, 0, NULL);
    /* 이름을 번호로 */
    for (int i = 0; i < g->ni; i++) {
        Ins *I = &g->ins[i];
        if (I->op == OP_JUMP || I->op == OP_CALL || I->op == OP_REFLABEL) {
            int k = label_find(g, I->s);
            I->a = k >= 0 ? g->lab[k].pc : -1;
            if (k >= 0) g->lab[k].refs++;
        }
        if (I->op == OP_CALLSCREEN || I->op == OP_SHOWSCREEN || I->op == OP_HIDESCREEN) I->a = screen_find(g, I->s);
    }
    if (g->nscr > MAXSCR) { snprintf(err, errlen, "화면이 %d개보다 많아요", MAXSCR); mouse_free(g); return NULL; }
    for (int i = 0; i < g->nscr; i++) { g->scr[i].eff0 = g->nbtn; flatten(g, i, i, NULL, NULL, 0, 0); g->scr[i].neff = g->nbtn - g->scr[i].eff0; }
    /* 목록을 받아도 버튼으로 펼치지 않는 화면(보고서 등)은 선택지로 세지 않는다 */
    for (int i = 0; i < g->ni; i++) {
        Ins *I = &g->ins[i];
        int varret = 0;
        if (I->op == OP_CALLSCREEN && I->a >= 0)
            for (int k = 0; k < g->scr[I->a].neff; k++) { Button *bt = &g->btn[g->scr[I->a].eff0 + k]; for (int q = 0; q < bt->nact; q++) if (bt->act[q].kind == A_RETURN && bt->act[q].lit == 0) varret = 1; }
        if (I->op == OP_CALLSCREEN && I->cov && (I->a < 0 || !g->scr[I->a].iter0 || !varret)) { free(I->cov); I->cov = NULL; }
    }
    for (int i = 0; i < g->nref; i++) { int k = label_find(g, g->reflabel[i]); if (k >= 0) g->lab[k].refs++; }
    g->start_label = label_find(g, "start");
    g->ret_var = var_add(g, "_return", NULL);
    /* $ 줄 미리 분석: 플레이 중에는 문자열을 다시 쪼개지 않는다 */
    for (int i = 0; i < g->ni; i++) {
        Ins *I = &g->ins[i];
        if (I->op != OP_EXEC && I->op != OP_SETUNK) continue;
        const char *rhs; size_t ll;
        int op = find_assign(I->s, &rhs, &ll);
        if (!op) { I->op = OP_NOP; continue; }   /* 대입이 없는 호출: 흐름에는 상관없다 (흐름 바꾸는 호출은 따로 명령이 있다) */
        char *lhs = xstrndup(I->s, ll); rtrim(lhs);
        const char *nm = skipws(lhs);
        I->aop = op; I->rhs = rhs;
        if (simple_name(nm) && I->op == OP_EXEC) {
            I->tv = xmalloc(sizeof(int)); I->tv[0] = var_find(g, norm_name(nm)); I->ntv = I->tv[0] >= 0;
        } else {
            char *args[32]; int n = split_args(nm, nm + strlen(nm), args, 32);
            I->tv = xmalloc(sizeof(int) * (size_t)(n ? n : 1)); I->ntv = 0; I->aop = 'u';
            for (int k = 0; k < n; k++) {
                char *a = args[k]; while (*a == '(' || *a == '[') a++;
                rtrim(a); size_t z = strlen(a); while (z && (a[z - 1] == ')' || a[z - 1] == ']')) a[--z] = 0;
                int vi = simple_name(a) ? var_find(g, norm_name(a)) : -1;
                if (vi >= 0) I->tv[I->ntv++] = vi;
            }
            free_args(args, n);
        }
        free(lhs);
    }
    g->game_menu_screen = screen_find(g, "save");
    g->main_menu_screen = screen_find(g, "main_menu");
    return g;
}

void mouse_free(mouse_game *g) {
    if (!g) return;
    for (int i = 0; i < g->nfiles; i++) free(g->files[i]);
    free(g->files);
    for (int i = 0; i < g->nl; i++) free(g->L[i].t);
    free(g->L);
    for (int i = 0; i < g->ni; i++) { free(g->ins[i].s); free(g->ins[i].cov); free(g->ins[i].tv); }
    free(g->ins);
    for (int i = 0; i < g->nlab; i++) free(g->lab[i].name);
    free(g->lab);
    for (int i = 0; i < g->nmenu; i++) { for (int k = 0; k < g->menu[i].nc; k++) { free(g->menu[i].c[k].text); free(g->menu[i].c[k].cond); } free(g->menu[i].c); }
    free(g->menu);
    for (int i = 0; i < g->nscr; i++) {
        Screen *s = &g->scr[i];
        free(s->name); free(s->variant);
        for (int k = 0; k < s->nparams; k++) free(s->params[k]);
        for (int k = 0; k < s->nraw; k++) { free(s->raw[k].label); free(s->raw[k].action); }
        free(s->raw);
        for (int k = 0; k < s->nuse; k++) { free(s->use[k].name); free(s->use[k].args); }
        free(s->use);
    }
    free(g->scr);
    for (int i = 0; i < g->nbtn; i++) { free(g->btn[i].label); for (int k = 0; k < g->btn[i].nact; k++) free(g->btn[i].act[k].target); }
    free(g->btn);
    for (int i = 0; i < g->nvar; i++) { free(g->var[i].name); free(g->var[i].init); }
    free(g->var); free(g->vhash);
    for (int i = 0; i < g->nover; i++) free(g->overlay[i]);
    free(g->overlay);
    for (int i = 0; i < g->nref; i++) free(g->reflabel[i]);
    free(g->reflabel);
    free(g->dir);
    free(g);
}

/* ================================================================ 3. 플레이 */
#define MAXSTACK 200
#define NSLOT 10
#define RING 24

typedef struct { int pc, sp; int stack[MAXSTACK]; unsigned char shown[MAXSCR / 8]; Val *v; } State;
#define SHOWN(st, i) ((st)->shown[(i) >> 3] & (1u << ((i) & 7)))
#define SET_SHOWN(st, i, on) do { if (on) (st)->shown[(i) >> 3] |= (unsigned char)(1u << ((i) & 7)); else (st)->shown[(i) >> 3] &= (unsigned char)~(1u << ((i) & 7)); } while (0)
typedef struct { int pc; unsigned char code; int arg; } Ev;
enum { E_SAY, E_CHOICE, E_BUTTON, E_SAVE, E_LOAD, E_ROLLBACK, E_ROLLBACK_BLOCKED, E_SKIP, E_BRANCH, E_START, E_MAINMENU,
       E_RETURN, E_CALL, E_JUMP, E_TIMEOUT, E_INPUT, E_ESC, E_MENU };

typedef struct {
    mouse_game *g; const mouse_opts *o; mouse_report *r;
    uint64_t rng, seed; long ep;
    State st;
    State slot[NSLOT]; int slot_used[NSLOT];
    State hist[16]; int nhist, hhead;
    Ev ring[RING]; int rn;
    int via_jump, skip, loaded, ended, mainmenus, last_slot;
    long since_load;
    long inter, ops;
    unsigned char *pdone;     /* 이 판에서 실행된 persistent 변경 (불러오기 뒤 되풀이 감지) */
    int found;
} Run;

static uint64_t rnd(Run *R) { uint64_t x = R->rng; x ^= x >> 12; x ^= x << 25; x ^= x >> 27; R->rng = x; return x * 2685821657736338717ULL; }
static int rndn(Run *R, int n) { return n <= 1 ? 0 : (int)(rnd(R) % (uint64_t)n); }
static uint64_t splitmix(uint64_t x) { x += 0x9E3779B97F4A7C15ULL; x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ULL; x = (x ^ (x >> 27)) * 0x94D049BB133111EBULL; return x ^ (x >> 31); }

static void ev_text(Run *R, const Ev *e, char *out, size_t cap) {
    mouse_game *g = R->g;
    char w[300]; Ins *I = (e->pc >= 0 && e->pc < g->ni) ? &g->ins[e->pc] : NULL;
    if (I) where_of(g, I->file, I->line, w, sizeof w); else snprintf(w, sizeof w, "메인 화면");
    switch (e->code) {
    case E_SAY: snprintf(out, cap, "%s 넘김", w); break;
    case E_CHOICE: snprintf(out, cap, "%s 선택지 %d번", w, e->arg); break;
    case E_BUTTON: { Button *b = &g->btn[e->arg]; snprintf(out, cap, "%s [%s] %s「%s」 누름", w, g->scr[b->scr].name, BNAME[b->kind], b->label); break; }
    case E_SAVE: snprintf(out, cap, "%s 저장 %d칸", w, e->arg); break;
    case E_LOAD: snprintf(out, cap, "%s 불러오기 %d칸", w, e->arg); break;
    case E_ROLLBACK: snprintf(out, cap, "%s 되감기", w); break;
    case E_ROLLBACK_BLOCKED: snprintf(out, cap, "%s 되감기 (막힘)", w); break;
    case E_SKIP: snprintf(out, cap, "%s 건너뛰기 %d줄", w, e->arg); break;
    case E_BRANCH: snprintf(out, cap, "%s if → %s", w, e->arg ? "참" : "거짓"); break;
    case E_START: snprintf(out, cap, "%s 새로 시작", w); break;
    case E_MAINMENU: snprintf(out, cap, "%s 메인 화면으로", w); break;
    case E_RETURN: snprintf(out, cap, "%s return", w); break;
    case E_CALL: snprintf(out, cap, "%s call", w); break;
    case E_JUMP: snprintf(out, cap, "%s jump", w); break;
    case E_TIMEOUT: snprintf(out, cap, "%s 시간 초과(0번)", w); break;
    case E_INPUT: snprintf(out, cap, "%s 입력칸에 아무 말", w); break;
    case E_ESC: snprintf(out, cap, "%s ESC", w); break;
    case E_MENU: snprintf(out, cap, "%s 메뉴 닫힘", w); break;
    default: snprintf(out, cap, "%s ?", w);
    }
}
static void ev(Run *R, int code, int arg) {
    Ev e = { R->st.pc, (unsigned char)code, arg };
    R->ring[R->rn % RING] = e; R->rn++;
    if (R->o->log) { char t[700]; ev_text(R, &e, t, sizeof t); fprintf(R->o->log, "  %6ld  %s\n", R->inter, t); }
}
static char *ring_text(Run *R) {
    SB b = { 0 };
    int n = R->rn < RING ? R->rn : RING;
    for (int k = R->rn - n; k < R->rn; k++) { char t[700]; ev_text(R, &R->ring[k % RING], t, sizeof t); sb_puts(&b, t); sb_putc(&b, '\n'); }
    if (!b.s) return xstrdup("");
    return b.s;
}
static void report(Run *R, int type, int file, int line, const char *msg) {
    char w[512]; where_of(R->g, file, line, w, sizeof w);
    char *tr = ring_text(R);
    if (R->r) finding(R->r, type, w, msg, R->seed, R->ep, tr);
    if (R->o->log) fprintf(R->o->log, "  ★ %s — %s — %s\n", FT[type].ko, w, msg);
    free(tr);
    R->found++;
}

/* ---- 식 계산 (아주 작은 파이썬) */
typedef struct { const char *s; Run *R; } P;
static Val V(int k, long long i) { Val v; v.k = (signed char)k; v.i = i; return v; }
static int truth(Val v) { switch (v.k) { case K_INT: return v.i != 0; case K_NONE: return 0; case K_STR: return v.i != 0; default: return -1; } }
static void pws(P *p) { p->s = skipws(p->s); }
static int pkw(P *p, const char *w) { pws(p); const char *q = word(p->s, w); if (q) { p->s = q; return 1; } return 0; }
static Val p_expr(P *p);
static Val p_or(P *p);

static Val collapse(Run *R, int vi) {
    Val *v = &R->st.v[vi];
    if (v->k == K_UNK) {
        int r = rndn(R, 20);
        *v = r < 8 ? V(K_INT, 0) : r < 13 ? V(K_INT, 1) : r < 16 ? V(K_INT, 2 + rndn(R, 4)) : r < 18 ? V(K_NONE, 0) : V(K_STR, 1);
    }
    return *v;
}
static Val p_atom(P *p) {
    pws(p);
    const char *s = p->s;
    if (*s == '(') {
        const char *e = skip_group(s);
        char *in = xstrndup(s + 1, (size_t)(e - s - 2));
        char *args[2]; int n = split_args(in, in + strlen(in), args, 2);
        Val v = V(K_UNK, 0);
        if (n == 1) { P q = { in, p->R }; v = p_expr(&q); }
        free_args(args, n); free(in);
        p->s = e; return v;
    }
    if (*s == '[' || *s == '{') { const char *e = skip_group(s); int empty = *skipws(s + 1) == (*s == '[' ? ']' : '}'); p->s = e; return empty ? V(K_INT, 0) : V(K_UNK, 0); }
    if (*s == '"' || *s == '\'') { const char *e = skip_str(s); int tri = (e - s >= 6 && s[1] == s[0] && s[2] == s[0]); long long len = (e - s) - (tri ? 6 : 2); p->s = e; return V(K_STR, len > 0); }
    if (isdigit((unsigned char)*s)) { char *end; double d = strtod(s, &end); p->s = end; long long iv = (long long)d; if (iv == 0 && d != 0) iv = 1; return V(K_INT, iv); }
    if ((*s == 'f' || *s == 'r' || *s == 'u' || *s == 'b') && (s[1] == '"' || s[1] == '\'')) { p->s = skip_str(s + 1); return V(K_UNK, 0); }
    if (is_id0((unsigned char)*s)) {
        char nm[256]; const char *q = read_name(s, nm, sizeof nm);
        p->s = q;
        if (strcmp(nm, "True") == 0) return V(K_INT, 1);
        if (strcmp(nm, "False") == 0) return V(K_INT, 0);
        if (strcmp(nm, "None") == 0) return V(K_NONE, 0);
        int called = 0;
        for (;;) {
            pws(p);
            if (*p->s == '(' || *p->s == '[') { p->s = skip_group(p->s); called = 1; continue; }
            if (*p->s == '.' && is_id0((unsigned char)p->s[1])) { char t[256]; p->s = read_name(p->s + 1, t, sizeof t); called = 1; continue; }
            break;
        }
        if (called) return V(K_UNK, 0);
        const char *n2 = norm_name(nm);
        if (strcmp(n2, "renpy.emscripten") == 0 || strcmp(n2, "renpy.mobile") == 0 || strcmp(n2, "renpy.android") == 0 || strcmp(n2, "renpy.ios") == 0) return V(K_INT, 0);
        int vi = var_find(p->R->g, n2);
        if (vi < 0) return V(K_UNK, 0);
        return collapse(p->R, vi);
    }
    /* 모르는 것: 끝까지 넘긴다 */
    p->s += strlen(p->s);
    return V(K_UNK, 0);
}
static Val p_unary(P *p) { pws(p); if (*p->s == '-') { p->s++; Val v = p_unary(p); return v.k == K_INT ? V(K_INT, -v.i) : V(K_UNK, 0); } if (*p->s == '+') { p->s++; return p_unary(p); } return p_atom(p); }
static Val p_term(P *p) {
    Val a = p_unary(p);
    for (;;) {
        pws(p); const char *s = p->s; int op = 0;
        if (s[0] == '*' && s[1] != '*') op = '*'; else if (s[0] == '/' && s[1] == '/') op = 'd'; else if (s[0] == '/') op = '/'; else if (s[0] == '%') op = '%';
        if (!op) return a;
        p->s += op == 'd' ? 2 : 1;
        Val b = p_unary(p);
        if (a.k != K_INT || b.k != K_INT) { a = V(K_UNK, 0); continue; }
        if (op == '*') a.i *= b.i; else if (b.i == 0) a = V(K_UNK, 0); else if (op == '%') a.i %= b.i; else a.i /= b.i;
    }
}
static Val p_sum(P *p) {
    Val a = p_term(p);
    for (;;) {
        pws(p); char c = *p->s;
        if ((c != '+' && c != '-') || p->s[1] == '=') return a;
        p->s++;
        Val b = p_term(p);
        if (a.k == K_INT && b.k == K_INT) a.i = c == '+' ? a.i + b.i : a.i - b.i;
        else if (c == '+' && a.k == K_STR && b.k == K_STR) a.i = a.i || b.i;
        else a = V(K_UNK, 0);
    }
}
static Val p_cmp(P *p) {
    Val a = p_sum(p);
    for (;;) {
        pws(p); const char *s = p->s; int op = 0;
        if (s[0] == '<' && s[1] == '=') op = 'l'; else if (s[0] == '>' && s[1] == '=') op = 'g';
        else if (s[0] == '=' && s[1] == '=') op = 'e'; else if (s[0] == '!' && s[1] == '=') op = 'n';
        else if (s[0] == '<') op = '<'; else if (s[0] == '>') op = '>';
        else if (word(s, "is")) op = 'i'; else if (word(s, "in")) op = 'I';
        else if (word(s, "not") && word(skipws(s + 3), "in")) op = 'N';
        if (!op) return a;
        if (op == 'i') { p->s = s + 2; if (pkw(p, "not")) op = 'j'; }
        else if (op == 'N') { p->s = skipws(s + 3) + 2; }
        else if (op == 'I') p->s = s + 2;
        else p->s += (op == '<' || op == '>') ? 1 : 2;
        Val b = p_sum(p);
        Val r = V(K_UNK, 0);
        if (op == 'I' || op == 'N') { a = r; continue; }
        if (op == 'i' || op == 'j' || op == 'e' || op == 'n') {
            int eq = -1;
            if (a.k == K_UNK || b.k == K_UNK) eq = -1;
            else if (a.k != b.k) eq = (a.k == K_NONE || b.k == K_NONE) ? 0 : -1;
            else if (a.k == K_NONE) eq = 1;
            else if (a.k == K_INT) eq = a.i == b.i;
            else if (a.k == K_STR) eq = (a.i == 0 && b.i == 0) ? 1 : (a.i != b.i ? 0 : -1);
            if (eq >= 0) r = V(K_INT, (op == 'e' || op == 'i') ? eq : !eq);
        } else if (a.k == K_INT && b.k == K_INT) {
            int t = op == '<' ? a.i < b.i : op == '>' ? a.i > b.i : op == 'l' ? a.i <= b.i : a.i >= b.i;
            r = V(K_INT, t);
        }
        a = r;
    }
}
static Val p_not(P *p) { if (pkw(p, "not")) { Val v = p_not(p); int t = truth(v); return t < 0 ? V(K_UNK, 0) : V(K_INT, !t); } return p_cmp(p); }
static Val p_and(P *p) {
    Val a = p_not(p);
    while (pkw(p, "and")) {
        Val b = p_not(p); int ta = truth(a), tb = truth(b);
        if (ta == 0) continue;
        if (ta == 1) a = b; else a = tb == 0 ? V(K_INT, 0) : V(K_UNK, 0);
    }
    return a;
}
static Val p_or(P *p) {
    Val a = p_and(p);
    while (pkw(p, "or")) {
        Val b = p_and(p); int ta = truth(a), tb = truth(b);
        if (ta == 1) continue;
        if (ta == 0) a = b; else a = tb == 1 ? V(K_INT, 1) : V(K_UNK, 0);
    }
    return a;
}
static Val p_expr(P *p) {
    pws(p);
    if (word(p->s, "lambda")) { p->s += strlen(p->s); return V(K_UNK, 0); }
    Val a = p_or(p);
    if (pkw(p, "if")) {
        Val c = p_or(p); Val b = V(K_UNK, 0);
        if (pkw(p, "else")) b = p_expr(p);
        int t = truth(c);
        return t == 1 ? a : t == 0 ? b : V(K_UNK, 0);
    }
    return a;
}
static Val eval_str(Run *R, const char *s) { P p = { s, R }; return p_expr(&p); }

static void exec_py(Run *R, const Ins *I) {
    if (!I->ntv) return;
    if (I->aop == 'u') { for (int k = 0; k < I->ntv; k++) R->st.v[I->tv[k]] = V(K_UNK, 0); return; }
    int vi = I->tv[0];
    Val v = eval_str(R, I->rhs);
    if (I->aop == '=') { R->st.v[vi] = v; return; }
    Val o = R->st.v[vi];
    if (o.k == K_INT && v.k == K_INT) {
        if (I->aop == '+') o.i += v.i; else if (I->aop == '-') o.i -= v.i; else if (I->aop == '*') o.i *= v.i; else o = V(K_UNK, 0);
        R->st.v[vi] = o;
    } else R->st.v[vi] = V(K_UNK, 0);
}

static void state_copy(mouse_game *g, State *d, const State *s) {
    Val *keep = d->v;
    d->pc = s->pc; d->sp = s->sp;
    memcpy(d->shown, s->shown, sizeof d->shown);
    memcpy(d->stack, s->stack, sizeof(int) * (size_t)s->sp);
    if (!keep) keep = xmalloc(sizeof(Val) * (size_t)(g->nvar ? g->nvar : 1));
    memcpy(keep, s->v, sizeof(Val) * (size_t)g->nvar);
    d->v = keep;
}
static void new_game(Run *R, int keep_persistent) {
    mouse_game *g = R->g;
    for (int i = 0; i < g->nvar; i++) {
        int pers = strncmp(g->var[i].name, "persistent.", 11) == 0;
        if (pers && keep_persistent) continue;
        R->st.v[i] = V(K_UNK, 0);
    }
    /* default 값: 판마다 처음엔 그대로. persistent 는 30% 는 '이미 해 본 사람' (모름) */
    for (int i = 0; i < g->nvar; i++) {
        if (!g->var[i].init) continue;
        int pers = strncmp(g->var[i].name, "persistent.", 11) == 0;
        if (pers && keep_persistent) continue;
        if (pers && rndn(R, 10) < 3) continue;
        R->st.v[i] = eval_str(R, g->var[i].init);
    }
    R->st.sp = 0;
    memset(R->st.shown, 0, sizeof R->st.shown);
}

enum { RES_NONE, RES_CHANGED, RES_END };

static int goto_label(Run *R, int labidx_or_pc, int is_pc) {
    R->st.pc = is_pc ? labidx_or_pc : R->g->lab[labidx_or_pc].pc;
    R->via_jump = 1;
    return RES_CHANGED;
}
static int do_start(Run *R, int lab) {
    if (lab < 0) lab = R->g->start_label;
    if (lab < 0) { report(R, F_MISSING_LABEL, -1, 0, "label start 가 없다"); R->ended = 1; return RES_END; }
    new_game(R, 1);
    ev(R, E_START, 0);
    return goto_label(R, lab, 0);
}
static int do_save(Run *R, int slot) {
    if (R->st.pc < 0) return RES_NONE;          /* 게임 밖(메인 화면)에서는 저장할 것이 없다 */
    if (slot < 0) slot = rndn(R, NSLOT);
    state_copy(R->g, &R->slot[slot], &R->st); R->slot_used[slot] = 1; R->last_slot = slot;
    R->r ? R->r->saves++ : 0;
    ev(R, E_SAVE, slot);
    return RES_NONE;
}
static int do_load(Run *R, int slot) {
    int cand[NSLOT], n = 0;
    for (int i = 0; i < NSLOT; i++) if (R->slot_used[i]) cand[n++] = i;
    if (!n) return RES_NONE;
    if (slot < 0 || !R->slot_used[slot]) slot = (R->last_slot >= 0 && rndn(R, 10) < 7) ? R->last_slot : cand[rndn(R, n)];   /* 사람은 대개 마지막 저장을 부른다 */
    ev(R, E_LOAD, slot);
    state_copy(R->g, &R->st, &R->slot[slot]);
    R->loaded = 1; R->skip = 0; R->since_load = 0;
    if (R->r) R->r->loads++;
    return RES_CHANGED;
}
static int do_rollback(Run *R) {
    if (!R->g->rollback_enabled) { ev(R, E_ROLLBACK_BLOCKED, 0); if (R->r) R->r->rollbacks_blocked++; return RES_NONE; }
    if (R->nhist < 2) return RES_NONE;
    int back = 1 + rndn(R, R->nhist - 1);
    int idx = (R->hhead - 1 - back + 16 * 4) % 16;
    ev(R, E_ROLLBACK, back);
    state_copy(R->g, &R->st, &R->hist[idx]);
    R->nhist -= back; R->hhead = (R->hhead - back + 16 * 4) % 16;
    R->loaded = 1;   /* 되감기도 되풀이를 만든다 */
    if (R->r) R->r->rollbacks++;
    return RES_CHANGED;
}

static int visit_screen(Run *R, int si, int depth, int menu_ctx);

/* 버튼 하나를 누른다. in_call: call screen 안에서 눌렀나 (Return 이 값을 돌려준다) */
static int press(Run *R, int bi, int in_call, int *returned) {
    mouse_game *g = R->g;
    Button *b = &g->btn[bi];
    b->hits++;
    ev(R, E_BUTTON, bi);
    for (int k = 0; k < b->nact; k++) {
        Act *a = &b->act[k];
        switch (a->kind) {
        case A_RETURN:
            if (in_call) {
                R->st.v[g->ret_var] = a->lit == 1 ? V(K_INT, a->ival) : a->lit == 2 ? V(K_NONE, 0) : V(K_UNK, 0);
                *returned = 1; return RES_NONE;
            }
            *returned = 1; return RES_NONE;     /* 메뉴 화면 닫기 */
        case A_INPUT:
            if (in_call) { ev(R, E_INPUT, 0); R->st.v[g->ret_var] = V(K_UNK, 0); *returned = 1; }
            return RES_NONE;
        case A_HIDE: if (a->tidx >= 0) SET_SHOWN(&R->st, a->tidx, 0); *returned = 1; break;
        case A_JUMP: case A_CALL: {
            if (a->tidx < 0) { char m[300]; snprintf(m, sizeof m, "%s(\"%s\")", ANAME[a->kind], a->target ? a->target : "?"); report(R, F_MISSING_LABEL, b->file, b->line, m); if (R->r) R->r->ignored++; return RES_NONE; }
            if (a->kind == A_CALL) {
                if (R->st.sp >= MAXSTACK) { report(R, F_STACK, b->file, b->line, "Call 버튼"); R->ended = 1; return RES_END; }
                R->st.stack[R->st.sp++] = R->st.pc - 1;   /* 돌아오면 지금 줄을 다시 */
            }
            return goto_label(R, a->tidx, 0);
        }
        case A_START: return do_start(R, a->tidx);
        case A_MAINMENU: ev(R, E_MAINMENU, 0); return RES_END + 1;   /* 호출한 쪽이 메인 화면으로 */
        case A_QUIT: R->ended = 1; if (R->r) R->r->abandoned++; return RES_END;
        case A_SAVE: do_save(R, -1); break;
        case A_LOAD: if (do_load(R, -1) == RES_CHANGED) return RES_CHANGED; break;
        case A_FILE: {
            int sc = b->scr;
            if (strcmp(g->scr[sc].name, "save") == 0) do_save(R, -1);
            else if (do_load(R, -1) == RES_CHANGED) return RES_CHANGED;
            break;
        }
        case A_ROLLBACK: if (do_rollback(R) == RES_CHANGED) return RES_CHANGED; break;
        case A_SKIP: R->skip = 5 + rndn(R, 60); ev(R, E_SKIP, R->skip); if (R->r) R->r->skips++; break;
        case A_SHOW: case A_SHOWMENU: {
            if (a->tidx < 0) { char m[300]; snprintf(m, sizeof m, "%s(\"%s\")", ANAME[a->kind], a->target ? a->target : "?"); report(R, F_MISSING_SCREEN, b->file, b->line, m); if (R->r) R->r->ignored++; return RES_NONE; }
            int res = visit_screen(R, a->tidx, 1, a->kind == A_SHOWMENU);
            if (res != RES_NONE) return res;
            break;
        }
        default: break;
        }
    }
    return RES_NONE;
}

/* 열린 화면에서 아무 버튼이나 몇 번 누른다. menu_ctx: ShowMenu 로 열려 ESC 로 닫힌다 */
static int visit_screen(Run *R, int si, int depth, int menu_ctx) {
    mouse_game *g = R->g;
    Screen *s = &g->scr[si];
    s->shown++;
    if (depth > 5) return RES_NONE;
    int closable = menu_ctx;
    for (int k = 0; k < s->neff; k++) {
        Button *b = &g->btn[s->eff0 + k];
        for (int q = 0; q < b->nact; q++) {
            int kd = b->act[q].kind;
            if (kd == A_RETURN || kd == A_HIDE || kd == A_SHOW || kd == A_SHOWMENU || kd == A_FUNC || kd == A_MAINMENU || kd == A_START || kd == A_JUMP) closable = 1;
        }
    }
    if (!closable && s->modal) {
        char m[300]; snprintf(m, sizeof m, "screen %s — 버튼·키에 닫는 행동이 없다", s->name);
        report(R, F_NO_CLOSE, s->file, s->line, m);
    }
    int presses = 1 + rndn(R, 6);
    for (int k = 0; k < presses && s->neff; k++) {
        if (menu_ctx && rndn(R, 5) == 0) { ev(R, E_ESC, si); return RES_NONE; }
        int bi = s->eff0 + rndn(R, s->neff);
        if (g->btn[bi].kind == B_INPUT) continue;
        int ret = 0;
        int res = press(R, bi, 0, &ret);
        if (res != RES_NONE) return res;
        if (ret) return RES_NONE;
    }
    return RES_NONE;
}

/* 빠른 메뉴·단축키·ESC, 그리고 지금 떠 있는 화면의 버튼 */
static int poke_overlay(Run *R) {
    mouse_game *g = R->g;
    int cand[MAXSCR], nc = 0, total = 1;
    for (int i = 0; i < g->nover; i++) { int si = screen_find(g, g->overlay[i]); if (si >= 0 && nc < MAXSCR) cand[nc++] = si; }
    for (int si = 0; si < g->nscr && nc < MAXSCR; si++) if (SHOWN(&R->st, si)) cand[nc++] = si;
    for (int k = 0; k < nc; k++) total += g->scr[cand[k]].neff;
    int idx = rndn(R, total);
    if (R->r) R->r->menus++;
    if (idx == 0) {
        ev(R, E_ESC, 0);
        if (g->game_menu_screen >= 0) return visit_screen(R, g->game_menu_screen, 1, 1);
        return RES_NONE;
    }
    idx--;
    for (int k = 0; k < nc; k++) {
        int si = cand[k];
        if (idx < g->scr[si].neff) {
            int bi = g->scr[si].eff0 + idx, ret = 0;
            if (g->btn[bi].kind == B_INPUT) return RES_NONE;
            return press(R, bi, 0, &ret);
        }
        idx -= g->scr[si].neff;
    }
    return RES_NONE;
}

/* 플레이어 손이 근질근질: 대사·선택지마다 한 번 */
static int mischief(Run *R) {
    const mouse_opts *o = R->o;
    if (R->skip > 0) { R->skip--; return RES_NONE; }
    int r = rndn(R, 1000), t = 0;
    if (r < (t += o->w_menu)) return poke_overlay(R);
    if (r < (t += o->w_save)) return do_save(R, -1);
    if (r < (t += o->w_load)) return do_load(R, -1);
    if (r < (t += o->w_rollback)) return do_rollback(R);
    if (r < (t += o->w_skip)) { R->skip = 5 + rndn(R, 60); ev(R, E_SKIP, R->skip); if (R->r) R->r->skips++; return RES_NONE; }
    return RES_NONE;
}

static int main_menu(Run *R) {
    mouse_game *g = R->g;
    if (++R->mainmenus > 8) { R->ended = 1; if (R->r) R->r->abandoned++; return RES_END; }
    R->st.pc = -1;
    if (g->main_menu_screen >= 0) {
        for (int k = 0; k < 4; k++) {
            int res = visit_screen(R, g->main_menu_screen, 0, 0);
            if (res == RES_CHANGED || res == RES_END) return res;
            if (res == RES_END + 1) continue;
        }
    }
    return do_start(R, -1);   /* 결국 「입학」을 누른다 */
}

static void interaction(Run *R) {
    R->inter++; R->since_load++;
    if (R->g->rollback_enabled) {
        state_copy(R->g, &R->hist[R->hhead], &R->st);
        R->hhead = (R->hhead + 1) % 16; if (R->nhist < 16) R->nhist++;
    }
}

static int run_episode(Run *R) {
    mouse_game *g = R->g;
    const mouse_opts *o = R->o;
    long spin = 0;
    memset(R->pdone, 0, (size_t)g->ni);
    R->inter = 0; R->ops = 0; R->ended = 0; R->skip = 0; R->loaded = 0; R->mainmenus = 0; R->nhist = 0; R->hhead = 0; R->rn = 0; R->found = 0;
    for (int i = 0; i < NSLOT; i++) R->slot_used[i] = 0;
    R->last_slot = -1; R->since_load = 0;
    new_game(R, 0);
    int res = main_menu(R);
    while (!R->ended && res != RES_END) {
        if (R->inter > o->max_inter) {
            /* 불러오기를 되풀이해서 길어진 것은 게임 탓이 아니다. 불러오기 없이도 이만큼 갔을 때만 보고 */
            if (R->since_load > o->max_inter / 2) {
                char m[200]; snprintf(m, sizeof m, "불러오기 없이 입력 %ld번이 넘었다", R->since_load);
                Ins *I = &g->ins[R->st.pc];
                report(R, F_NO_END, I->file, I->line, m);
            }
            if (R->r) R->r->limited++;
            break;
        }
        if (R->st.pc < 0 || R->st.pc >= g->ni) { report(R, F_FELL_OFF, -1, 0, "명령 범위 밖"); break; }
        Ins *I = &g->ins[R->st.pc];
        R->ops++;
        if (++spin > o->max_spin) {
            char m[200]; snprintf(m, sizeof m, "입력 없이 %ld 문장 — 이 자리에서 돈다", o->max_spin);
            report(R, F_INF_LOOP, I->file, I->line, m); if (R->r) R->r->crashed++; break;
        }
        int vj = R->via_jump; R->via_jump = 0;
        switch (I->op) {
        case OP_NOP: case OP_REFLABEL: R->st.pc++; break;
        case OP_LABEL:
            g->lab[I->a].hits++;
            if (!vj && R->st.pc > 0 && g->ins[R->st.pc - 1].op != OP_END) {
                char m[300]; snprintf(m, sizeof m, "label %s 로 흘러 들어감 (jump/return 빠짐?)", I->s);
                report(R, F_FALLTHROUGH, I->file, I->line, m);
            }
            R->st.pc++; break;
        case OP_SAY: {
            interaction(R); spin = 0;
            int rr = mischief(R);
            if (rr == RES_END + 1) { rr = main_menu(R); if (rr == RES_END) goto done; spin = 0; break; }
            if (rr == RES_END) goto done;
            if (rr == RES_CHANGED) break;
            if (R->skip == 0) ev(R, E_SAY, 0);
            R->st.pc++; break;
        }
        case OP_EXEC: case OP_SETUNK:
            if (I->flag) {
                if (R->pdone[R->st.pc] && R->loaded) {
                    char m[400]; snprintf(m, sizeof m, "%s — 저장 뒤 불러오면 또 실행된다", I->s);
                    report(R, F_REPLAY, I->file, I->line, m);
                }
                R->pdone[R->st.pc] = 1;
            }
            exec_py(R, I);
            R->st.pc++; break;
        case OP_JUMP:
            if (I->a < 0) { char m[300]; snprintf(m, sizeof m, "jump %s", I->s); report(R, F_MISSING_LABEL, I->file, I->line, m); if (R->r) R->r->ignored++; R->st.pc++; break; }
            R->st.pc = I->a; R->via_jump = 1; break;
        case OP_CALL:
            if (I->a < 0) { char m[300]; snprintf(m, sizeof m, "call %s", I->s); report(R, F_MISSING_LABEL, I->file, I->line, m); if (R->r) R->r->ignored++; R->st.pc++; break; }
            if (R->st.sp >= MAXSTACK) { char m[300]; snprintf(m, sizeof m, "call %s — 깊이 %d", I->s, MAXSTACK); report(R, F_STACK, I->file, I->line, m); if (R->r) R->r->crashed++; goto done; }
            R->st.stack[R->st.sp++] = R->st.pc; R->st.pc = I->a; R->via_jump = 1; break;
        case OP_RETURN:
            R->st.v[g->ret_var] = I->s ? eval_str(R, I->s) : V(K_NONE, 0);
            if (R->st.sp == 0) { ev(R, E_RETURN, 0); if (R->r) R->r->endings++; goto done; }
            R->st.pc = R->st.stack[--R->st.sp] + 1; break;
        case OP_IF: {
            Val v = eval_str(R, I->s);
            int t = truth(v);
            if (t < 0) t = rndn(R, 2);
            if (I->cov) I->cov[t]++;
            if (o->log && t >= 0) ev(R, E_BRANCH, t);
            R->st.pc = t ? R->st.pc + 1 : I->a; break;
        }
        case OP_GOTO: R->st.pc = I->a; break;
        case OP_MENU: {
            interaction(R); spin = 0;
            int rr = mischief(R);
            if (rr == RES_END + 1) { rr = main_menu(R); if (rr == RES_END) goto done; break; }
            if (rr == RES_END) goto done;
            if (rr == RES_CHANGED) break;
            Menu *m = &g->menu[I->a];
            int ok[64], n = 0;
            for (int k = 0; k < m->nc && k < 64; k++) { int t = m->c[k].cond ? truth(eval_str(R, m->c[k].cond)) : 1; if (t != 0) ok[n++] = k; }
            if (!n) { report(R, F_EMPTY_CHOICE, I->file, I->line, "menu: 조건 때문에 고를 수 있는 것이 하나도 없다"); if (R->r) R->r->crashed++; goto done; }
            int k = ok[rndn(R, n)];
            m->c[k].hits++; ev(R, E_CHOICE, k);
            R->st.pc = m->c[k].pc; break;
        }
        case OP_SHOWSCREEN:
            if (I->a < 0) { char m[300]; snprintf(m, sizeof m, "show screen %s", I->s); report(R, F_MISSING_SCREEN, I->file, I->line, m); if (R->r) R->r->ignored++; R->st.pc++; break; }
            g->scr[I->a].shown++;
            SET_SHOWN(&R->st, I->a, 1);
            R->st.pc++; break;
        case OP_HIDESCREEN:
            if (I->a >= 0) SET_SHOWN(&R->st, I->a, 0);
            R->st.pc++; break;
        case OP_CALLSCREEN: {
            if (I->a < 0) { char m[300]; snprintf(m, sizeof m, "call screen %s", I->s); report(R, F_MISSING_SCREEN, I->file, I->line, m); if (R->r) R->r->ignored++; R->st.v[g->ret_var] = V(K_UNK, 0); R->st.pc++; break; }
            interaction(R); spin = 0; R->skip = 0;
            int rr = mischief(R);
            if (rr == RES_END + 1) { rr = main_menu(R); if (rr == RES_END) goto done; break; }
            if (rr == RES_END) goto done;
            if (rr == RES_CHANGED) break;
            Screen *s = &g->scr[I->a];
            s->shown++;
            if (I->b == 0) { report(R, F_EMPTY_CHOICE, I->file, I->line, "선택지 목록이 비었다"); if (R->r) R->r->crashed++; goto done; }   /* 버튼이 없으니 진짜로 갇힌다 */
            /* 나가는 버튼 모으기 */
            int ex[256], ne = 0, other[256], no = 0, varret = 0, funcs = 0;
            for (int k = 0; k < s->neff; k++) {
                Button *b = &g->btn[s->eff0 + k]; int isx = 0;
                for (int q = 0; q < b->nact; q++) {
                    int kd = b->act[q].kind;
                    if (kd == A_RETURN || kd == A_INPUT || kd == A_JUMP || kd == A_CALL || kd == A_START || kd == A_MAINMENU || kd == A_QUIT) isx = 1;
                    if (kd == A_RETURN && b->act[q].lit == 0) varret = 1;
                    if (kd == A_FUNC) funcs = 1;
                }
                if (isx) { if (ne < 256) ex[ne++] = s->eff0 + k; } else if (no < 256) other[no++] = s->eff0 + k;
            }
            /* 나가지 않는 버튼도 가끔 눌러 본다 (화면 변수 바꾸기 등) */
            if (no && rndn(R, 4) == 0) { int ret = 0; int r2 = press(R, other[rndn(R, no)], 1, &ret); if (r2 == RES_END) goto done; if (r2 == RES_CHANGED) break; }
            if (I->b > 0 && varret && s->iter0 && I->cov) {
                int k = (I->flag && rndn(R, 6) == 0) ? 0 : rndn(R, I->b);
                if (I->flag && k == 0) ev(R, E_TIMEOUT, 0); else ev(R, E_CHOICE, k);
                I->cov[k]++;
                for (int q = 0; q < ne; q++) { Button *b = &g->btn[ex[q]]; if (b->act[b->nact - 1].kind == A_RETURN && b->act[b->nact - 1].lit == 0) b->hits++; }
                R->st.v[g->ret_var] = V(K_INT, k);
                R->st.pc++; break;
            }
            if (ne) {
                int ret = 0;
                int r2 = press(R, ex[rndn(R, ne)], 1, &ret);
                if (r2 == RES_END + 1) { r2 = main_menu(R); if (r2 == RES_END) goto done; break; }
                if (r2 == RES_END) goto done;
                if (r2 == RES_CHANGED) break;
                if (ret) { R->st.pc++; break; }
                break;   /* 아무 일도 없었다 → 같은 화면에 다시 */
            }
            if (funcs || (I->b > 0)) {
                char m[300]; snprintf(m, sizeof m, "call screen %s", s->name);
                report(R, F_FUNC_ONLY, s->file, s->line, m);
                R->st.v[g->ret_var] = V(K_UNK, 0); R->st.pc++; break;
            }
            { char m[300]; snprintf(m, sizeof m, "call screen %s — Return·입력·Jump 어느 것도 없다", s->name); report(R, F_STUCK, I->file, I->line, m); }
            if (R->r) R->r->crashed++;
            goto done;
        }
        case OP_END: {
            char m[200]; snprintf(m, sizeof m, "%s 끝에 return 없이 닿았다", g->files[I->file]);
            report(R, F_FELL_OFF, I->file, 0, m); goto done;
        }
        case OP_DYN: report(R, F_DYNAMIC, I->file, I->line, I->s); goto done;
        default: R->st.pc++;
        }
    }
done:
    if (R->r) { R->r->inter_total += R->inter; R->r->ops_total += R->ops; }
    return R->found;
}

void mouse_default_opts(mouse_opts *o) {
    memset(o, 0, sizeof *o);
    o->seed = 0x4D4F555345ULL;  /* "MOUSE" */
    o->episodes = 30000;
    o->max_inter = 30000;
    o->max_spin = 200000;
    o->w_menu = 10; o->w_save = 5; o->w_load = 2; o->w_rollback = 5; o->w_skip = 6;
}

static void run_init(Run *R, mouse_game *g, const mouse_opts *o, mouse_report *r) {
    memset(R, 0, sizeof *R);
    R->g = g; R->o = o; R->r = r;
    R->st.v = xmalloc(sizeof(Val) * (size_t)(g->nvar ? g->nvar : 1));
    R->pdone = xmalloc((size_t)(g->ni ? g->ni : 1));
}
static void run_free(Run *R) {
    free(R->st.v); free(R->pdone);
    for (int i = 0; i < NSLOT; i++) free(R->slot[i].v);
    for (int i = 0; i < 16; i++) free(R->hist[i].v);
}

mouse_report *mouse_run(mouse_game *g, const mouse_opts *o) {
    mouse_report *r = xmalloc(sizeof *r);
    memset(r, 0, sizeof *r);
    r->seed = o->seed;
    clock_t t0 = clock();
    static_checks(g, r);
    Run R; run_init(&R, g, o, r);
    for (long e = 0; e < o->episodes; e++) {
        R.seed = splitmix(o->seed ^ (uint64_t)e * 0x9E3779B97F4A7C15ULL);
        R.rng = R.seed | 1; R.ep = e;
        run_episode(&R);
        r->episodes++;
    }
    run_free(&R);
    r->seconds = (double)(clock() - t0) / CLOCKS_PER_SEC;
    return r;
}

int mouse_replay(mouse_game *g, const mouse_opts *o, uint64_t seed) {
    Run R; run_init(&R, g, o, NULL);
    R.seed = seed; R.rng = seed | 1; R.ep = 0;
    if (o->log) fprintf(o->log, "MOUSE replay %016llx\n", (unsigned long long)seed);
    int n = run_episode(&R);
    if (o->log) fprintf(o->log, "끝: 입력 %ld번, 문장 %ld개, 부서짐 %d\n", R.inter, R.ops, n);
    run_free(&R);
    return n;
}

/* ================================================================ 4. 보고 */
int mouse_report_breaks(const mouse_report *r) { int n = 0; for (int i = 0; i < r->nf; i++) if (FT[r->f[i].type].sev == 2) n++; return n; }
int mouse_report_warns(const mouse_report *r) { int n = 0; for (int i = 0; i < r->nf; i++) if (FT[r->f[i].type].sev == 1) n++; return n; }
void mouse_report_free(mouse_report *r) {
    if (!r) return;
    for (int i = 0; i < r->nf; i++) { free(r->f[i].where); free(r->f[i].msg); free(r->f[i].trace); }
    free(r->f); free(r);
}

static int cmp_find(const void *a, const void *b) {
    const Finding *x = a, *y = b;
    if (FT[x->type].sev != FT[y->type].sev) return FT[y->type].sev - FT[x->type].sev;
    if (x->type != y->type) return x->type - y->type;
    return strcmp(x->where, y->where);
}

static void json_str(FILE *f, const char *s) {
    fputc('"', f);
    for (; s && *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') { fputc('\\', f); fputc(c, f); }
        else if (c == '\n') fputs("\\n", f);
        else if (c < 0x20) fprintf(f, "\\u%04x", c);
        else fputc(c, f);
    }
    fputc('"', f);
}

typedef struct { int labels, labels_hit, ifs, ifs_full, choices, choices_hit, btns, btns_hit; } Cov;
static Cov coverage(const mouse_game *g) {
    Cov c = { 0 };
    for (int i = 0; i < g->nlab; i++) { c.labels++; if (g->lab[i].hits) c.labels_hit++; }
    for (int i = 0; i < g->ni; i++) {
        Ins *I = &g->ins[i];
        if (I->op == OP_IF && I->cov) { c.ifs++; if (I->cov[0] && I->cov[1]) c.ifs_full++; }
        if (I->op == OP_CALLSCREEN && I->cov && I->b > 0) for (int k = 0; k < I->b; k++) { c.choices++; if (I->cov[k]) c.choices_hit++; }
        if (I->op == OP_MENU) { Menu *m = &g->menu[I->a]; for (int k = 0; k < m->nc; k++) { c.choices++; if (m->c[k].hits) c.choices_hit++; } }
    }
    for (int i = 0; i < g->nbtn; i++) { if (g->btn[i].kind == B_INPUT || g->btn[i].kind == B_TIMER || g->btn[i].kind == B_ON) continue; c.btns++; if (g->btn[i].hits) c.btns_hit++; }
    return c;
}
/* 실제로 플레이가 닿는 화면의 버튼인가 (안 열리는 화면의 버튼은 '안 눌림'에서 뺀다) */
static int btn_reachable(const mouse_game *g, const Button *b) { return g->scr[b->scr].shown > 0; }

void mouse_report_text(const mouse_game *g, const mouse_report *r, FILE *f, int verbose) {
    qsort(r->f, (size_t)r->nf, sizeof *r->f, cmp_find);
    int nb = mouse_report_breaks(r), nw = mouse_report_warns(r);
    fprintf(f, "MOUSE %s — %ld판, %.2f초 (판당 %.1fµs), 입력 %ld번, 문장 %ld개\n", MOUSE_VERSION, r->episodes, r->seconds,
            r->episodes ? r->seconds * 1e6 / (double)r->episodes : 0.0, r->inter_total, r->ops_total);
    fprintf(f, "  끝까지 감 %ld · 중간에 그만둠 %ld · 부서져 멈춤 %ld · 너무 김 %ld · 오류 무시하고 계속 %ld\n", r->endings, r->abandoned, r->crashed, r->limited, r->ignored);
    fprintf(f, "  저장 %ld · 불러오기 %ld · 되감기 %ld (막힘 %ld) · 건너뛰기 %ld · 메뉴 %ld\n", r->saves, r->loads, r->rollbacks, r->rollbacks_blocked, r->skips, r->menus);
    fprintf(f, "\n%s 부서짐 %d · 위험 %d\n", nb ? "✗" : "✓", nb, nw);
    for (int i = 0; i < r->nf; i++) {
        const Finding *x = &r->f[i];
        fprintf(f, "\n[%s] %s\n  %s\n  %s\n", FT[x->type].sev == 2 ? "부서짐" : "위험", FT[x->type].ko, x->where, x->msg);
        if (x->episode >= 0) fprintf(f, "  %ld번 · 처음 씨앗 %016llx  →  mouse replay <game> %016llx\n", x->count, (unsigned long long)x->seed, (unsigned long long)x->seed);
        else fprintf(f, "  (대본을 읽기만 해서 찾음)\n");
        if (verbose && x->trace && *x->trace) {
            fputs("  마지막 행동:\n", f);
            const char *p = x->trace;
            while (*p) { const char *e = strchr(p, '\n'); if (!e) e = p + strlen(p); fprintf(f, "    %.*s\n", (int)(e - p), p); p = *e ? e + 1 : e; }
        }
    }
    Cov c = coverage(g);
    fprintf(f, "\n가 본 곳: 라벨 %d/%d · 양쪽 다 가 본 if %d/%d · 선택지 %d/%d · 버튼 %d/%d\n",
            c.labels_hit, c.labels, c.ifs_full, c.ifs, c.choices_hit, c.choices, c.btns_hit, c.btns);
    int shown = 0;
    for (int i = 0; i < g->nlab; i++) if (!g->lab[i].hits) {
        if (!shown++) fputs("  안 간 라벨:", f);
        fprintf(f, " %s(%s:%d%s)", g->lab[i].name, g->files[g->lab[i].file], g->lab[i].line, g->lab[i].refs ? "" : ", 아무도 안 부름");
    }
    if (shown) fputc('\n', f);
    shown = 0;
    for (int i = 0; i < g->ni; i++) {
        Ins *I = &g->ins[i];
        if (I->op == OP_CALLSCREEN && I->cov && I->b > 0) for (int k = 0; k < I->b; k++) if (!I->cov[k]) {
            if (!shown++) fputs("  안 고른 선택지:\n", f);
            fprintf(f, "    %s:%d %s %d번\n", g->files[I->file], I->line, I->s, k);
        }
    }
    shown = 0;
    for (int i = 0; i < g->ni; i++) {
        Ins *I = &g->ins[i];
        if (I->op != OP_IF || !I->cov || (I->cov[0] && I->cov[1]) || (!I->cov[0] && !I->cov[1])) continue;
        if (!shown++) fputs("  한쪽으로만 간 if:\n", f);
        if (shown <= (verbose ? 1000 : 15)) fprintf(f, "    %s:%d if %s → 늘 %s\n", g->files[I->file], I->line, I->s, I->cov[1] ? "참" : "거짓");
    }
    if (shown > 15 && !verbose) fprintf(f, "    … %d개 더 (-v)\n", shown - 15);
    shown = 0;
    for (int i = 0; i < g->nbtn; i++) {
        const Button *b = &g->btn[i];
        if (b->hits || b->kind == B_INPUT || b->kind == B_TIMER || b->kind == B_ON || !btn_reachable(g, b)) continue;
        if (!shown++) fputs("  열린 화면에서 안 눌린 버튼:\n", f);
        if (shown <= (verbose ? 1000 : 15)) fprintf(f, "    %s:%d [%s] %s\n", g->files[b->file], b->line, g->scr[b->scr].name, b->label);
    }
    if (shown > 15 && !verbose) fprintf(f, "    … %d개 더 (-v)\n", shown - 15);
}

void mouse_report_json(const mouse_game *g, const mouse_report *r, FILE *f) {
    qsort(r->f, (size_t)r->nf, sizeof *r->f, cmp_find);
    Cov c = coverage(g);
    fprintf(f, "{\"mouse\":\"%s\",\"game\":", MOUSE_VERSION); json_str(f, g->dir);
    fprintf(f, ",\"seed\":\"%016llx\",\"episodes\":%ld,\"seconds\":%.4f,\"interactions\":%ld,\"statements\":%ld,",
            (unsigned long long)r->seed, r->episodes, r->seconds, r->inter_total, r->ops_total);
    fprintf(f, "\"outcomes\":{\"ending\":%ld,\"abandoned\":%ld,\"crashed\":%ld,\"too_long\":%ld,\"errors_ignored\":%ld},", r->endings, r->abandoned, r->crashed, r->limited, r->ignored);
    fprintf(f, "\"actions\":{\"save\":%ld,\"load\":%ld,\"rollback\":%ld,\"rollback_blocked\":%ld,\"skip\":%ld,\"menu\":%ld},",
            r->saves, r->loads, r->rollbacks, r->rollbacks_blocked, r->skips, r->menus);
    fprintf(f, "\"breaks\":%d,\"warnings\":%d,\"findings\":[", mouse_report_breaks(r), mouse_report_warns(r));
    for (int i = 0; i < r->nf; i++) {
        const Finding *x = &r->f[i];
        if (i) fputc(',', f);
        fprintf(f, "{\"type\":\"%s\",\"severity\":\"%s\",\"title\":", FT[x->type].id, FT[x->type].sev == 2 ? "break" : "warning");
        json_str(f, FT[x->type].ko); fputs(",\"where\":", f); json_str(f, x->where); fputs(",\"detail\":", f); json_str(f, x->msg);
        fprintf(f, ",\"count\":%ld,\"static\":%s", x->count, x->episode < 0 ? "true" : "false");
        if (x->episode >= 0) { fprintf(f, ",\"seed\":\"%016llx\",\"trace\":", (unsigned long long)x->seed); json_str(f, x->trace); }
        fputc('}', f);
    }
    fprintf(f, "],\"coverage\":{\"labels\":[%d,%d],\"if_both_ways\":[%d,%d],\"choices\":[%d,%d],\"buttons\":[%d,%d],\"unreached_labels\":[",
            c.labels_hit, c.labels, c.ifs_full, c.ifs, c.choices_hit, c.choices, c.btns_hit, c.btns);
    int first = 1;
    for (int i = 0; i < g->nlab; i++) if (!g->lab[i].hits) { if (!first) fputc(',', f); first = 0; json_str(f, g->lab[i].name); }
    fputs("]}}\n", f);
}

void mouse_map_text(const mouse_game *g, FILE *f) {
    fprintf(f, "파일 %d · 논리 줄 %d · 명령 %d · 라벨 %d · 화면 %d · 버튼 %d · 변수 %d · 못 읽은 문장 %d · 되감기 %s\n",
            g->nfiles, g->nl, g->ni, g->nlab, g->nscr, g->nbtn, g->nvar, g->unknown_stmts, g->rollback_enabled ? "켜짐" : "꺼짐");
    fputs("\n라벨\n", f);
    for (int i = 0; i < g->nlab; i++) fprintf(f, "  %-24s %s:%d  (불림 %d)\n", g->lab[i].name, g->files[g->lab[i].file], g->lab[i].line, g->lab[i].refs);
    fputs("\n대본이 부르는 화면\n", f);
    for (int i = 0; i < g->ni; i++) {
        Ins *I = &g->ins[i];
        if (I->op == OP_CALLSCREEN) fprintf(f, "  %s:%d call screen %s%s (선택지 %d%s)\n", g->files[I->file], I->line, I->s, I->a < 0 ? " ✗없음" : "", I->b, I->flag ? ", 시간 제한" : "");
    }
    fputs("\n화면과 버튼\n", f);
    for (int i = 0; i < g->nscr; i++) {
        Screen *s = &g->scr[i];
        if (!s->neff) continue;
        fprintf(f, "  screen %s%s%s%s (%s:%d)\n", s->name, s->variant ? " variant " : "", s->variant ? s->variant : "", s->modal ? " modal" : "", g->files[s->file], s->line);
        for (int k = 0; k < s->neff; k++) {
            Button *b = &g->btn[s->eff0 + k];
            fprintf(f, "    %s「%s」", BNAME[b->kind], b->label);
            for (int q = 0; q < b->nact; q++) fprintf(f, " %s%s%s%s", ANAME[b->act[q].kind], b->act[q].target ? "(" : "", b->act[q].target ? b->act[q].target : "", b->act[q].target ? ")" : "");
            fputc('\n', f);
        }
    }
    fputs("\n덮개 화면(항상 떠 있음):", f);
    for (int i = 0; i < g->nover; i++) fprintf(f, " %s", g->overlay[i]);
    fputc('\n', f);
}

void mouse_map_json(const mouse_game *g, FILE *f) {
    fprintf(f, "{\"files\":%d,\"statements\":%d,\"rollback_enabled\":%s,\"unknown_statements\":%d,\"labels\":[", g->nfiles, g->ni, g->rollback_enabled ? "true" : "false", g->unknown_stmts);
    for (int i = 0; i < g->nlab; i++) {
        if (i) fputc(',', f);
        fputs("{\"name\":", f); json_str(f, g->lab[i].name); fputs(",\"file\":", f); json_str(f, g->files[g->lab[i].file]);
        fprintf(f, ",\"line\":%d,\"refs\":%d}", g->lab[i].line, g->lab[i].refs);
    }
    fputs("],\"screens\":[", f);
    for (int i = 0; i < g->nscr; i++) {
        Screen *s = &g->scr[i];
        if (i) fputc(',', f);
        fputs("{\"name\":", f); json_str(f, s->name); fputs(",\"file\":", f); json_str(f, g->files[s->file]);
        fprintf(f, ",\"line\":%d,\"modal\":%s,\"buttons\":[", s->line, s->modal ? "true" : "false");
        for (int k = 0; k < s->neff; k++) {
            Button *b = &g->btn[s->eff0 + k];
            if (k) fputc(',', f);
            fputs("{\"kind\":", f); json_str(f, BNAME[b->kind]); fputs(",\"label\":", f); json_str(f, b->label); fputs(",\"actions\":[", f);
            for (int q = 0; q < b->nact; q++) { if (q) fputc(',', f); json_str(f, ANAME[b->act[q].kind]); }
            fputs("]}", f);
        }
        fputs("]}", f);
    }
    fputs("]}\n", f);
}
