"""브라우저 메모장(tools/mia_memo_go/page.go)의 「둘만 아는 말」 입력 칸 — 한글 조합 중 Enter.

브라우저마다 한글을 조합하는 중에 누른 Enter 의 이벤트 순서가 다르다. 예전 코드는 keydown 의 Enter(13)만 봐서
· 크롬(Windows): 조합 중 Enter 가 keydown 229 로 와서 → 한 번 더 눌러야 열렸다
· 크롬(맥): keydown 13 이 두 번 오는데 첫 번째에는 마지막 글자가 빠져 있어 → 「말이 맞지 않습니다」가 먼저 떴다
이 시험은 page.go 안의 진짜 스크립트를 떼어 Node 로 돌리고, 브라우저별 이벤트 순서를 그대로 흘려 본다.
기준: Enter 한 번에 정확히 한 번, 다 조합된 말로 보낸다.

Node 가 없으면 건너뛴다.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / 'tools' / 'mia_memo_go' / 'page.go'
NODE = shutil.which('node')

HARNESS = r'''
const SNIPPET = %s;
function run(events) {
  const sent = [];
  const box = { value: "", listeners: {}, addEventListener(t, f) { this.listeners[t] = f; }, select() {} };
  const els = { word: box, open: {}, lock: {}, lockmsg: { innerHTML: "", appendChild() {} } };
  const $ = id => els[id];
  const req = (m, u, body, done) => { sent.push(body); pending.push(done); };
  const pending = [];
  const cls = () => {}, loadLetter = () => {}, document = { createTextNode: t => t };
  const window = { event: null };
  new Function("$", "req", "cls", "loadLetter", "document", "window", SNIPPET)($, req, cls, loadLetter, document, window);
  for (const ev of events) {
    if (ev.value !== undefined) box.value = ev.value;
    if (ev.type === "compositionstart" || ev.type === "compositionend") box.listeners[ev.type] && box.listeners[ev.type]();
    else if (ev.type === "keydown") box.onkeydown && box.onkeydown({ keyCode: ev.keyCode, isComposing: !!ev.isComposing });
    else if (ev.type === "keyup") box.onkeyup && box.onkeyup({ keyCode: ev.keyCode });
    else if (ev.type === "click") els.open.onclick();
    else if (ev.type === "answer") { const d = pending.shift(); d && d(200, { ok: false, error: "말이 맞지 않습니다." }); }
  }
  return sent;
}
const cases = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(cases.map(run)));
'''

# 「계란말이」의 마지막 「이」를 조합하는 중에 Enter
TYPING = [dict(type='compositionstart', value='계란말ㅇ'), dict(type='keydown', keyCode=229, isComposing=True, value='계란말이')]
CASES = {
    '조합 끝난 뒤 Enter (모든 브라우저)': (
        [dict(type='keydown', keyCode=13, value='계란말이'), dict(type='keyup', keyCode=13)], ['계란말이']),
    '크롬 Windows: 조합 중 Enter → keydown 229 → 조합 끝 → keyup 13': (
        TYPING + [dict(type='compositionend', value='계란말이'), dict(type='keyup', keyCode=13)], ['계란말이']),
    '크롬 맥: keydown 13(조합 중, 마지막 글자 빠짐) → 조합 끝 → keydown 13 → keyup 13': (
        [dict(type='compositionstart', value='계란말'), dict(type='keydown', keyCode=13, isComposing=True, value='계란말'),
         dict(type='compositionend', value='계란말이'), dict(type='keydown', keyCode=13, value='계란말이'),
         dict(type='keyup', keyCode=13)], ['계란말이']),
    '파이어폭스: 조합 끝 → keyup 13 (조합을 끝낸 Enter 의 keydown 없음)': (
        [dict(type='compositionstart', value='계란말ㅇ'), dict(type='compositionend', value='계란말이'),
         dict(type='keyup', keyCode=13)], ['계란말이']),
    '「열기」 단추': ([dict(type='click', value='계란말이')], ['계란말이']),
    '답을 기다리는 동안 Enter 를 또 눌러도 한 번만': (
        [dict(type='keydown', keyCode=13, value='귤'), dict(type='keyup', keyCode=13),
         dict(type='keydown', keyCode=13), dict(type='keyup', keyCode=13)], ['귤']),
    '틀렸다는 답을 받은 뒤 다시 Enter 하면 다시 보낸다': (
        [dict(type='keydown', keyCode=13, value='귤'), dict(type='keyup', keyCode=13), dict(type='answer'),
         dict(type='keydown', keyCode=13, value='계란말이'), dict(type='keyup', keyCode=13)], ['귤', '계란말이']),
    '빈 칸에서 Enter 는 보내지 않는다': ([dict(type='keydown', keyCode=13, value=''), dict(type='keyup', keyCode=13)], []),
    '조합 중 다른 글자를 치는 동안은 보내지 않는다': (TYPING + [dict(type='keyup', keyCode=229)], []),
}


def snippet():
    src = PAGE.read_text(encoding='utf-8')
    start = src.index('// 둘만 아는 말: 한글을 조합하는 중에 Enter')
    end = src.index('function loadLetter(){')
    js = src[start:end].replace('%%WRONG_WORD_TEXT%%', '말이 맞지 않습니다.')
    return js


@unittest.skipUnless(NODE, 'Node 가 있어야 한다')
class MemoWordInputTests(unittest.TestCase):

    def test_enter_sends_once_with_full_word_in_every_browser(self):
        names = list(CASES)
        script = HARNESS % json.dumps(snippet())
        out = subprocess.run([NODE, '-e', script], input=json.dumps([CASES[n][0] for n in names]),
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        results = json.loads(out.stdout)
        for name, got in zip(names, results):
            with self.subTest(name):
                self.assertEqual(got, CASES[name][1])

    def test_page_has_no_unfilled_placeholders_in_word_script(self):
        self.assertFalse(re.search(r'%%(?!WRONG_WORD_TEXT%%|WORD_TEXT%%)\w+%%', snippet()))


if __name__ == '__main__':
    unittest.main()
