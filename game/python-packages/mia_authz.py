"""mia_authz — 편지를 읽거나 쓰기 전에 한 번 더 확인하는 안전장치(파이썬 쪽).

Python/Go/Zig 삼중 승인 체계의 첫 번째 축(게임 쪽). 여기서 하는 일은 작다 —
편지 경로가 게임 저장 폴더(config.savedir) 바로 밑을 벗어나지 않았는지, 그
저장 폴더 자체가 실제 폴더인지만 본다. 게임은 원래 config.savedir 밖의 경로를
받을 길이 없으므로 이 확인은 거의 항상 참이다 — 그래도 Go(mia_memo_go의
schoolLetterArgs)·Zig(mia_verify)의 같은 종류 확인과 짝을 맞춰 둔다.

이 모듈 혼자서 완전한 보안 경계가 되는 건 아니다. 실패해도 이 모듈은 어떤
파일도 건드리지 않는다 — 읽기/쓰기를 "하기 전"에만 부른다.
"""
import os

__all__ = ["MiaAuthzError", "check_letter_request"]


class MiaAuthzError(Exception):
    """편지 요청이 승인을 통과하지 못했다. 호출하는 쪽은 이미 일반 Exception을
    narrative-safe 하게 처리하고 있으므로(저장 실패 문구 등) 새 처리기가 필요 없다."""


def check_letter_request(path, save_dir):
    """(ok, reason). ok=False 면 path 를 열거나/쓰면 안 된다.

    reason 은 로그용 짧은 영문 토큰이다 — 화면에 그대로 보여주지 않는다. 화면
    문구는 호출하는 쪽이 이미 쓰고 있는 어휘(NOT_FOUND_TEXT 등)로 고른다.
    """
    if not save_dir or not os.path.isdir(save_dir):
        return False, "save_dir_missing"
    try:
        real_dir = os.path.realpath(save_dir)
        real_path = os.path.realpath(path)
    except Exception:
        return False, "path_error"
    if os.path.dirname(real_path) != real_dir:
        return False, "path_escape"
    return True, ""
