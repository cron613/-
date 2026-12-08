/* MOUSE 명령줄. 다른 도구(release.bat, 파이썬 시험 등)가 모듈처럼 부를 수 있게
 * 결과는 --json 으로 한 줄 JSON, 종료 코드는  0 깨끗함 / 1 부서짐 / 2 사용법·읽기 오류.
 *
 *   mouse run    [game] [-n 판수] [-s 씨앗] [--json] [-v] [--strict]
 *   mouse replay  game  씨앗          한 판을 한 줄씩 다시 보여 준다
 *   mouse map    [game] [--json]      라벨·화면·버튼 지도
 *   mouse check  [game] [--json]      대본만 읽고 검사 (0판)
 */
#include "mouse.h"
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#endif

static void usage(FILE *f) {
    fputs("MOUSE " MOUSE_VERSION " — MIA Observable User Simulation Engine\n"
          "게임을 부수려는 가상 플레이어. 모든 버튼·선택지·입력·저장·불러오기·되감기·건너뛰기를 수만 번 눌러 본다.\n\n"
          "  mouse run    [game] [-n 판수] [-s 씨앗] [--json] [-v] [--strict]\n"
          "  mouse replay  game  씨앗\n"
          "  mouse map    [game] [--json]\n"
          "  mouse check  [game] [--json]\n\n"
          "  game     .rpy 가 있는 폴더 (기본: game)\n"
          "  -n       판 수 (기본 30000)\n"
          "  -s       첫 씨앗, 16진수 (기본 고정 — 같은 결과가 다시 나온다)\n"
          "  --json   결과를 JSON 한 줄로\n"
          "  -v       부서진 곳마다 마지막 행동 24개, 목록 전부\n"
          "  --strict 위험도 실패로 친다 (종료 코드 1)\n"
          "  --steps  한 판 최대 입력 수 (기본 30000)\n"
          "  --spin   입력 없이 도는 최대 문장 수 (기본 200000)\n"
          "  --menu --save --load --rollback --skip  대사마다 그 짓을 할 확률 (천분율)\n\n"
          "종료 코드: 0 깨끗함 · 1 부서짐 · 2 사용법/읽기 오류\n", f);
}

int main(int argc, char **argv) {
#ifdef _WIN32
    SetConsoleOutputCP(65001);
#endif
    if (argc < 2 || !strcmp(argv[1], "-h") || !strcmp(argv[1], "--help") || !strcmp(argv[1], "help")) { usage(stdout); return argc < 2 ? 2 : 0; }
    if (!strcmp(argv[1], "--version")) { puts(MOUSE_VERSION); return 0; }
    const char *cmd = argv[1], *dir = NULL, *seedarg = NULL;
    mouse_opts o; mouse_default_opts(&o);
    int json = 0, verbose = 0, strict = 0;
    for (int i = 2; i < argc; i++) {
        const char *a = argv[i];
#define NEXT() (i + 1 < argc ? argv[++i] : (fprintf(stderr, "mouse: %s 뒤에 값이 필요해요\n", a), exit(2), ""))
        if (!strcmp(a, "--json")) json = 1;
        else if (!strcmp(a, "-v")) verbose = 1;
        else if (!strcmp(a, "--strict")) strict = 1;
        else if (!strcmp(a, "-n")) o.episodes = atol(NEXT());
        else if (!strcmp(a, "-s")) o.seed = strtoull(NEXT(), NULL, 16);
        else if (!strcmp(a, "--steps")) o.max_inter = atol(NEXT());
        else if (!strcmp(a, "--spin")) o.max_spin = atol(NEXT());
        else if (!strcmp(a, "--menu")) o.w_menu = atoi(NEXT());
        else if (!strcmp(a, "--save")) o.w_save = atoi(NEXT());
        else if (!strcmp(a, "--load")) o.w_load = atoi(NEXT());
        else if (!strcmp(a, "--rollback")) o.w_rollback = atoi(NEXT());
        else if (!strcmp(a, "--skip")) o.w_skip = atoi(NEXT());
        else if (a[0] == '-') { fprintf(stderr, "mouse: 모르는 옵션 %s\n", a); return 2; }
        else if (!dir) dir = a;
        else if (!seedarg) seedarg = a;
        else { fprintf(stderr, "mouse: 인자가 너무 많아요: %s\n", a); return 2; }
    }
    if (!dir) dir = "game";
    if (o.episodes < 0 || o.max_inter < 1 || o.max_spin < 1) { fputs("mouse: 값이 이상해요\n", stderr); return 2; }

    char err[512];
    mouse_game *g = mouse_load(dir, err, sizeof err);
    if (!g) { fprintf(stderr, "mouse: %s\n", err); return 2; }
    int rc = 0;

    if (!strcmp(cmd, "map")) {
        if (json) mouse_map_json(g, stdout); else mouse_map_text(g, stdout);
    } else if (!strcmp(cmd, "replay")) {
        if (!seedarg) { fputs("mouse: replay 에는 씨앗이 필요해요 (보고서에 나온 16진수)\n", stderr); mouse_free(g); return 2; }
        o.log = stdout;
        rc = mouse_replay(g, &o, strtoull(seedarg, NULL, 16)) ? 1 : 0;
    } else if (!strcmp(cmd, "run") || !strcmp(cmd, "check")) {
        if (!strcmp(cmd, "check")) o.episodes = 0;
        mouse_report *r = mouse_run(g, &o);
        if (json) mouse_report_json(g, r, stdout); else mouse_report_text(g, r, stdout, verbose);
        rc = mouse_report_breaks(r) || (strict && mouse_report_warns(r)) ? 1 : 0;
        mouse_report_free(r);
    } else { usage(stderr); rc = 2; }
    mouse_free(g);
    return rc;
}
