"use strict";
try {
  const old = localStorage.getItem(STORE);
  if (old) {
    doc = normalize(JSON.parse(old));
    saved = JSON.stringify(doc);
    notice("이 브라우저에 저장된 화면 작업을 복원했습니다.");
  }
} catch (e) {
  notice("저장된 작업을 읽지 못해 기본값을 사용합니다. " + e.message, true);
}
render();
document.fonts.ready.then(paint);
