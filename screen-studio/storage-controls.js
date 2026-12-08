/* 브라우저에 남는 흔적 지우기: 이 도구는 작업을 이 브라우저의 localStorage(mia-screen-director-v1)에만 저장한다. 게임 파일은 건드리지 않는다. */
(function () {
  var k = "mia-screen-director-v1";
  var b = document.createElement("button");
  b.type = "button";
  b.textContent = "브라우저 저장 지우기";
  b.title =
    "이 브라우저에 남은 작업 기록(" +
    k +
    ")을 지웁니다. 게임 파일은 그대로입니다.";
  b.style.cssText =
    "position:fixed;left:8px;bottom:8px;z-index:99999;font:12px sans-serif;padding:4px 8px;opacity:.55;cursor:pointer";
  b.onmouseenter = function () {
    b.style.opacity = "1";
  };
  b.onmouseleave = function () {
    b.style.opacity = ".55";
  };
  b.onclick = function () {
    if (
      !confirm(
        "이 브라우저에 저장된 작업 기록을 지울까요?\n(저장하지 않은 작업도 사라집니다. 게임 파일은 그대로입니다.)",
      )
    )
      return;
    try {
      localStorage.removeItem(k);
      sessionStorage.clear();
    } catch (e) {}
    alert("지웠습니다. 창을 닫으면 이 도구의 흔적은 남지 않습니다.");
  };
  document.body.appendChild(b);
})();
