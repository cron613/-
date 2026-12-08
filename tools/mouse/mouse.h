/* MOUSE — MIA Observable User Simulation Engine
 *
 * 게임을 부수려고 하는 가상 플레이어. Ren'Py 를 띄우지 않고 game 폴더의 .rpy 를 직접 읽어
 * 상태 기계로 바꾼 뒤, 모든 버튼·선택지·입력·저장·불러오기·되감기·건너뛰기를
 * 수만 번 마구 눌러 본다. 부서진 곳은 씨앗(seed) 하나로 그대로 다시 재현된다.
 *
 * 모듈로 쓰기:   #include "mouse.h"  →  mouse_load → mouse_run → mouse_report_json
 * 명령줄로 쓰기: mouse run game/   (mouse_cli.c)
 *
 * C99, 표준 라이브러리만 쓴다.
 */
#ifndef MOUSE_H
#define MOUSE_H

#include <stdio.h>
#include <stddef.h>
#include <stdint.h>

#define MOUSE_VERSION "1.0"

typedef struct mouse_game mouse_game;
typedef struct mouse_report mouse_report;

typedef struct {
    uint64_t seed;      /* 첫 씨앗. 판마다 이 값에서 새 씨앗을 뽑는다 */
    long episodes;      /* 몇 판 */
    long max_inter;     /* 한 판의 최대 입력 횟수 (넘으면 '끝나지 않음') */
    long max_spin;      /* 입력 없이 실행되는 최대 문장 수 (넘으면 '무한 루프') */
    /* 대사 한 줄마다 하는 짓 (천분율). 나머지는 그냥 넘김 */
    int w_menu;         /* 빠른 메뉴·단축키·설정 화면 들어가서 아무 버튼 */
    int w_save;         /* 저장 */
    int w_load;         /* 불러오기 */
    int w_rollback;     /* 되감기 */
    int w_skip;         /* 건너뛰기 (여러 줄 한꺼번에) */
    FILE *log;          /* NULL 이 아니면 모든 행동을 한 줄씩 적는다 (replay) */
} mouse_opts;

void mouse_default_opts(mouse_opts *o);

/* game 폴더를 읽는다. 실패하면 NULL 과 err 에 이유 */
mouse_game *mouse_load(const char *game_dir, char *err, size_t errlen);
void mouse_free(mouse_game *g);

/* 수만 판을 돌린다 */
mouse_report *mouse_run(mouse_game *g, const mouse_opts *o);
/* 씨앗 하나로 한 판만 다시 돌리며 o->log 에 모두 적는다. 돌아오는 값: 찾은 부서짐 수 */
int mouse_replay(mouse_game *g, const mouse_opts *o, uint64_t episode_seed);

void mouse_report_text(const mouse_game *g, const mouse_report *r, FILE *f, int verbose);
void mouse_report_json(const mouse_game *g, const mouse_report *r, FILE *f);
int  mouse_report_breaks(const mouse_report *r);   /* 부서짐 (반드시 고칠 것) 종류 수 */
int  mouse_report_warns(const mouse_report *r);    /* 위험 (확인할 것) 종류 수 */
void mouse_report_free(mouse_report *r);

/* 정적 지도: 라벨·화면·버튼 */
void mouse_map_text(const mouse_game *g, FILE *f);
void mouse_map_json(const mouse_game *g, FILE *f);

#endif
