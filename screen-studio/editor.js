"use strict";
const { SEED, DEFAULT, SCENES, RANGES, INT_KEYS, clone, normalize } =
  MiaScreenModel;
const STORE = "mia-screen-director-v1",
  $ = (id) => document.getElementById(id);
let doc = clone(SEED),
  selected = "prologue",
  tab = "layout",
  target = "dialogue",
  undo = [],
  redo = [],
  guides = true,
  safe = false,
  clean = false,
  saved = JSON.stringify(doc),
  assets = new Map(),
  urls = [],
  drag = null;
function notice(text, error = false) {
  $("notice").textContent = text;
  $("notice").classList.toggle("error", error);
}
function checkpoint() {
  undo.push(clone(doc));
  if (undo.length > 80) undo.shift();
  redo = [];
}
function change(k, v, record = true) {
  const draft = clone(doc);
  draft.scenes[selected][k] = v;
  try {
    const next = normalize(draft);
    if (JSON.stringify(next) !== JSON.stringify(doc)) {
      if (record) checkpoint();
      doc = next;
    }
    render(false);
  } catch (e) {
    notice(e.message, true);
  }
}
function status() {
  const dirty = JSON.stringify(doc) !== saved;
  $("dirty").textContent = dirty ? "MODIFIED / 저장 전" : "LOCAL / SAVED";
  $("undo").disabled = !undo.length;
  $("redo").disabled = !redo.length;
}
function sceneList() {
  const el = $("scenes");
  el.replaceChildren();
  SCENES.forEach(([id, title, sub], i) => {
    const b = document.createElement("button");
    b.className = "scene" + (selected === id ? " active" : "");
    b.setAttribute("aria-pressed", String(selected === id));
    const name = document.createElement("b");
    name.textContent = title;
    const small = document.createElement("small");
    small.textContent = sub;
    b.append(name, small);
    b.onclick = () => {
      selected = id;
      render(true);
    };
    el.append(b);
    if (selected === id) {
      $("sceneCount").textContent = String(i + 1).padStart(2, "0") + " / 07";
      $("sceneTitle").textContent = title;
    }
  });
}
function selectTarget(t) {
  target = t;
  document
    .querySelectorAll("[data-target]")
    .forEach((el) => el.classList.toggle("selected", el.dataset.target === t));
  $("selection").textContent =
    "선택: " +
    { dialogue: "대사창", clock: "시계", choice: "선택지" }[t] +
    " · 드래그로 이동";
}
function paint() {
  const s = doc.scenes[selected],
    scale = $("stage").clientWidth / 1280,
    box = $("gameBox");
  box.style.left = s.dialogue_x * 100 + "%";
  box.style.top = s.dialogue_y * 100 + "%";
  box.style.width = s.dialogue_w * 100 + "%";
  box.style.height = s.dialogue_h * 100 + "%";
  $("boxFill").style.background = s.box_color;
  $("boxFill").style.opacity = s.box_opacity;
  $("boxContent").style.padding = `${8 * scale}px ${s.padding * scale}px 0`;
  $("who").hidden = !s.show_name;
  $("who").style.fontSize = s.name_size * scale + "px";
  $("who").style.color = s.name_color;
  $("who").style.height = s.show_name ? (s.name_size + 11) * scale + "px" : "0";
  $("who").textContent = $("speaker").value;
  $("what").style.fontSize = s.text_size * scale + "px";
  $("what").style.lineHeight =
    (s.text_size * 1.2 + s.line_spacing) * scale + "px";
  $("what").style.color = s.text_color;
  $("what").style.paddingTop = s.show_name ? "0" : 8 * scale + "px";
  $("what").textContent = $("sample").value;
  const c = $("clock");
  c.hidden = !s.show_clock;
  c.style.left = s.clock_x * 100 + "%";
  c.style.top = s.clock_y * 100 + "%";
  c.style.transform = `translate(${-s.clock_x * 100}%,${-s.clock_y * 100}%)`;
  c.style.fontSize = s.clock_size * scale + "px";
  c.style.color = s.clock_color;
  const choices = $("choices");
  choices.hidden = !$("showChoices").checked;
  choices.style.left = s.choice_x * 100 + "%";
  choices.style.top = s.choice_y * 100 + "%";
  choices.style.transform = `translate(${-s.choice_x * 100}%,${-s.choice_y * 100}%)`;
  choices.style.fontSize = s.choice_size * scale + "px";
  choices.style.gap = s.choice_spacing * scale + "px";
  for (const [key, id] of [
    ["background", "bg"],
    ["overlay", "over"],
  ]) {
    const im = $(id),
      asset = assets.get(s[key]);
    im.hidden = !asset;
    if (asset && im.src !== asset.url) im.src = asset.url;
    im.style.objectFit = s.fit;
  }
  $("over").style.opacity = s.overlay_opacity;
  $("dim").style.opacity = s.dim;
  $("stage").classList.toggle("guides", guides && !clean);
  $("safeArea").hidden = !safe || clean;
  selectTarget(target);
  $("guide").setAttribute("aria-pressed", String(guides));
  $("safe").setAttribute("aria-pressed", String(safe));
  $("clean").setAttribute("aria-pressed", String(clean));
  $("statWidth").textContent = Math.round(s.dialogue_w * 1280) + " px";
  $("statText").textContent = s.text_size + " px";
  $("statAlpha").textContent = Math.round(s.box_opacity * 100) + "%";
  $("statBg").textContent = s.background
    ? assets.has(s.background)
      ? "이미지 연결됨"
      : "이미지 연결 필요"
    : "검은 배경";
  const missing = [s.background, s.overlay].filter((p) => p && !assets.has(p));
  $("overflow").textContent = missing.length
    ? "미연결 이미지: " + missing.join(", ")
    : $("boxContent").scrollHeight > $("boxContent").clientHeight + 2
      ? "샘플 대사가 대사창 높이를 초과합니다. 높이 또는 글자 크기를 조절하세요."
      : "";
  status();
}
function section(text) {
  const h = document.createElement("span");
  h.className = "eyebrow";
  h.style.marginTop = "20px";
  h.textContent = text;
  return h;
}
function field(label, key, step = 1, percent = false) {
  const wrap = document.createElement("div");
  wrap.className = "field";
  const lab = document.createElement("label");
  lab.htmlFor = "f-" + key;
  lab.textContent = label;
  const row = document.createElement("div");
  row.className = "row";
  const range = document.createElement("input"),
    num = document.createElement("input");
  range.type = "range";
  range.id = "f-" + key;
  range.setAttribute("aria-label", label);
  num.type = "number";
  num.setAttribute("aria-label", label + " 수치");
  const [a, b] = RANGES[key];
  range.min = a;
  range.max = b;
  range.step = step;
  range.value = doc.scenes[selected][key];
  num.min = percent ? a * 100 : a;
  num.max = percent ? b * 100 : b;
  num.step = percent ? step * 100 : step;
  num.value = percent
    ? Math.round(doc.scenes[selected][key] * 100)
    : doc.scenes[selected][key];
  range.onpointerdown = () => checkpoint();
  range.oninput = () => {
    change(key, Number(range.value), false);
    syncFields();
  };
  range.onkeydown = (e) => {
    if (
      [
        "ArrowLeft",
        "ArrowRight",
        "ArrowUp",
        "ArrowDown",
        "Home",
        "End",
        "PageUp",
        "PageDown",
      ].includes(e.key)
    )
      checkpoint();
  };
  num.onchange = () => {
    if (num.value === "") {
      num.value = percent
        ? doc.scenes[selected][key] * 100
        : doc.scenes[selected][key];
      return;
    }
    change(key, Number(num.value) / (percent ? 100 : 1));
    syncFields();
  };
  range.dataset.field = key;
  num.dataset.number = key;
  num.dataset.percent = String(percent);
  row.append(range, num);
  wrap.append(lab, row);
  return wrap;
}
function toggle(label, key) {
  const lab = document.createElement("label");
  lab.className = "toggle";
  const span = document.createElement("span");
  span.textContent = label;
  const input = document.createElement("input");
  input.type = "checkbox";
  input.checked = doc.scenes[selected][key];
  input.onchange = () => change(key, input.checked);
  lab.append(span, input);
  return lab;
}
function color(label, key) {
  const w = document.createElement("div");
  w.className = "field";
  const l = document.createElement("label");
  l.textContent = label;
  const row = document.createElement("div");
  row.className = "color-row";
  const swatch = document.createElement("input"),
    text = document.createElement("input");
  swatch.type = "color";
  swatch.setAttribute("aria-label", label);
  text.type = "text";
  text.setAttribute("aria-label", label + " HEX");
  text.value = swatch.value = doc.scenes[selected][key];
  swatch.onchange = () => {
    change(key, swatch.value);
    text.value = swatch.value;
  };
  text.onchange = () => {
    change(key, text.value);
    swatch.value = doc.scenes[selected][key];
  };
  row.append(swatch, text);
  w.append(l, row);
  return w;
}
function asset(label, key) {
  const w = document.createElement("div");
  w.className = "field";
  const l = document.createElement("label");
  l.textContent = label;
  const sel = document.createElement("select");
  sel.className = "asset-select";
  sel.setAttribute("aria-label", label);
  const options = new Set(["", ...assets.keys(), doc.scenes[selected][key]]);
  for (const path of options) {
    const op = document.createElement("option");
    op.value = path;
    op.textContent = path || "이미지 없음";
    sel.append(op);
  }
  sel.value = doc.scenes[selected][key];
  sel.onchange = () => {
    change(key, sel.value);
    inspector();
  };
  w.append(l, sel);
  return w;
}
function inspector() {
  const el = $("inspector");
  el.replaceChildren();
  const add = (...nodes) => el.append(...nodes);
  document
    .querySelectorAll("[data-tab]")
    .forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.tab === tab)),
    );
  if (tab === "layout") {
    add(
      section("DIALOGUE BOX"),
      field("왼쪽 위치 · %", "dialogue_x", 0.01, true),
      field("위쪽 위치 · %", "dialogue_y", 0.01, true),
      field("너비 · %", "dialogue_w", 0.01, true),
      field("높이 · %", "dialogue_h", 0.01, true),
      field("내부 여백 · px", "padding", 1),
      field("배경 불투명도 · %", "box_opacity", 0.01, true),
      section("CLOCK / CHOICES"),
      toggle("시계 표시", "show_clock"),
      field("시계 가로 · %", "clock_x", 0.01, true),
      field("시계 세로 · %", "clock_y", 0.01, true),
      field("선택지 가로 · %", "choice_x", 0.01, true),
      field("선택지 세로 · %", "choice_y", 0.01, true),
      field("선택지 간격 · px", "choice_spacing", 1),
    );
  } else if (tab === "text") {
    add(
      section("TYPOGRAPHY"),
      field("본문 크기 · px", "text_size", 1),
      field("이름 크기 · px", "name_size", 1),
      field("줄 간격 · px", "line_spacing", 1),
      field("시계 크기 · px", "clock_size", 1),
      field("선택지 크기 · px", "choice_size", 1),
      toggle("이름 표시", "show_name"),
      toggle("게임 빠른 메뉴", "quick_menu"),
      section("COLOR"),
      color("본문", "text_color"),
      color("이름", "name_color"),
      color("시계", "clock_color"),
      color("대사창", "box_color"),
    );
  } else {
    add(
      section("SCENE IMAGES"),
      asset("배경 이미지", "background"),
      asset("겹침 이미지", "overlay"),
      field("배경 어둡게 · %", "dim", 0.01, true),
      field("겹침 불투명도 · %", "overlay_opacity", 0.01, true),
    );
    const l = document.createElement("label");
    l.className = "field";
    l.textContent = "이미지 맞춤 ";
    const sel = document.createElement("select");
    for (const [v, t] of [
      ["cover", "화면 채우기"],
      ["contain", "전체 이미지 표시"],
    ]) {
      const o = document.createElement("option");
      o.value = v;
      o.textContent = t;
      sel.append(o);
    }
    sel.value = doc.scenes[selected].fit;
    sel.onchange = () => change("fit", sel.value);
    l.append(sel);
    add(l);
    const p = document.createElement("p");
    p.className = "hint";
    p.textContent =
      "프로젝트의 game 폴더를 연결하면 이미지 목록이 표시됩니다. 이미지 파일 자체는 JSON에 포함되지 않습니다.";
    add(p);
  }
}
function syncFields() {
  document
    .querySelectorAll("[data-field]")
    .forEach((e) => (e.value = doc.scenes[selected][e.dataset.field]));
  document
    .querySelectorAll("[data-number]")
    .forEach(
      (e) =>
        (e.value =
          e.dataset.percent === "true"
            ? Math.round(doc.scenes[selected][e.dataset.number] * 100)
            : doc.scenes[selected][e.dataset.number]),
    );
}
function render(full = true) {
  if (full) {
    sceneList();
    inspector();
  }
  paint();
}
function download(blob, name) {
  const u = URL.createObjectURL(blob),
    a = document.createElement("a");
  a.href = u;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(u), 2000);
}
document.querySelectorAll("[data-tab]").forEach(
  (b) =>
    (b.onclick = () => {
      tab = b.dataset.tab;
      inspector();
    }),
);
document.querySelectorAll("[data-preset]").forEach(
  (b) =>
    (b.onclick = () => {
      const p = {
        quiet: {
          box_opacity: 0,
          dialogue_x: 0.16,
          dialogue_w: 0.68,
          text_size: 26,
        },
        readable: {
          box_opacity: 0.9,
          dialogue_x: 0.1,
          dialogue_w: 0.8,
          text_size: 30,
        },
        system: {
          box_opacity: 0.85,
          dialogue_x: 0.16,
          dialogue_w: 0.68,
          dialogue_y: 0.38,
          dialogue_h: 0.25,
          show_name: false,
        },
        default: DEFAULT,
      }[b.dataset.preset];
      checkpoint();
      doc.scenes[selected] = { ...doc.scenes[selected], ...clone(p) };
      doc = normalize(doc);
      render();
      notice("선택한 장면에 프리셋을 적용했습니다.");
    }),
);
$("undo").onclick = () => {
  if (undo.length) {
    redo.push(clone(doc));
    doc = undo.pop();
    render();
  }
};
$("redo").onclick = () => {
  if (redo.length) {
    undo.push(clone(doc));
    doc = redo.pop();
    render();
  }
};
$("guide").onclick = () => {
  guides = !guides;
  clean = false;
  paint();
};
$("safe").onclick = () => {
  safe = !safe;
  clean = false;
  paint();
};
$("clean").onclick = () => {
  clean = !clean;
  paint();
};
$("showChoices").onchange = paint;
$("speaker").oninput = paint;
$("sample").oninput = paint;
$("draft").onclick = () => {
  try {
    localStorage.setItem(STORE, JSON.stringify(doc));
    saved = JSON.stringify(doc);
    status();
    notice("이 브라우저에 작업을 저장했습니다. 배포에는 JSON을 내보내세요.");
  } catch (e) {
    notice("브라우저 저장 실패: " + e.message, true);
  }
};
$("export").onclick = () => {
  try {
    const valid = normalize(doc);
    download(
      new Blob([JSON.stringify(valid, null, 2) + "\n"], {
        type: "application/json",
      }),
      "director.json",
    );
    saved = JSON.stringify(doc);
    status();
    notice(
      "director.json 내보냄 · game/mia_director/director.json에 복사하세요.",
    );
  } catch (e) {
    notice(e.message, true);
  }
};
$("import").onclick = () => $("jsonInput").click();
$("jsonInput").onchange = async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  try {
    const next = normalize(JSON.parse(await file.text()));
    checkpoint();
    doc = next;
    render();
    notice("설정을 불러왔습니다. 실행 취소로 이전 상태를 복구할 수 있습니다.");
  } catch (err) {
    notice("불러오기 실패: " + err.message, true);
  }
  e.target.value = "";
};
$("folder").onclick = () => $("folderInput").click();
$("folderInput").onchange = (e) => {
  for (const u of urls) URL.revokeObjectURL(u);
  assets.clear();
  urls = [];
  for (const file of e.target.files) {
    let path = (file.webkitRelativePath || file.name)
      .split("/")
      .slice(1)
      .join("/");
    if (!/\.(png|jpe?g|webp)$/i.test(path) || /^(gui|tl)\//.test(path))
      continue;
    const url = URL.createObjectURL(file);
    urls.push(url);
    assets.set(path, { file, url });
  }
  $("assetsInfo").textContent =
    assets.size + "개 이미지 연결됨 · 기기 내부 파일";
  render();
  notice("이미지 목록을 연결했습니다. 배경 탭에서 장면에 지정하세요.");
};
$("copyAll").onclick = () => {
  checkpoint();
  const s = clone(doc.scenes[selected]);
  for (const [id] of SCENES) {
    const { background, overlay } = doc.scenes[id];
    doc.scenes[id] = { ...s, background, overlay };
  }
  render();
  notice("배치를 모든 장면에 적용했습니다. 장면별 이미지는 유지됩니다.");
};
$("resetScene").onclick = () => {
  checkpoint();
  doc.scenes[selected] = clone(DEFAULT);
  render();
  notice("선택한 장면을 기본값으로 복원했습니다.");
};
for (const el of document.querySelectorAll("[data-target]")) {
  el.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    selectTarget(el.dataset.target);
    checkpoint();
    const s = doc.scenes[selected];
    drag = {
      id: e.pointerId,
      x: e.clientX,
      y: e.clientY,
      orig: clone(s),
      kind: el.dataset.target,
    };
    el.setPointerCapture(e.pointerId);
  });
  el.addEventListener("pointermove", (e) => {
    if (!drag || drag.id !== e.pointerId) return;
    const r = $("stage").getBoundingClientRect(),
      s = doc.scenes[selected],
      dx = (e.clientX - drag.x) / r.width,
      dy = (e.clientY - drag.y) / r.height,
      o = drag.orig;
    let kx, ky;
    if (drag.kind === "dialogue") {
      kx = "dialogue_x";
      ky = "dialogue_y";
      s[kx] = Math.max(0, Math.min(1 - s.dialogue_w, o[kx] + dx));
      s[ky] = Math.max(0, Math.min(1 - s.dialogue_h, o[ky] + dy));
    } else {
      kx = drag.kind + "_x";
      ky = drag.kind + "_y";
      const b = el.getBoundingClientRect();
      s[kx] = Math.max(
        RANGES[kx][0],
        Math.min(
          RANGES[kx][1],
          o[kx] + dx / Math.max(0.1, 1 - b.width / r.width),
        ),
      );
      s[ky] = Math.max(
        RANGES[ky][0],
        Math.min(
          RANGES[ky][1],
          o[ky] + dy / Math.max(0.1, 1 - b.height / r.height),
        ),
      );
    }
    s[kx] = Math.round(s[kx] * 10000) / 10000;
    s[ky] = Math.round(s[ky] * 10000) / 10000;
    paint();
    syncFields();
  });
  const end = (e) => {
    if (drag && drag.id === e.pointerId) {
      drag = null;
      notice("화면 위치 변경 · 실행 취소 가능");
    }
  };
  el.addEventListener("pointerup", end);
  el.addEventListener("pointercancel", end);
}
$("helpBtn").onclick = () => $("help").showModal();
$("closeHelp").onclick = () => $("help").close();
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input,textarea,select")) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
    e.preventDefault();
    $(e.shiftKey ? "redo" : "undo").click();
  }
});
window.addEventListener("beforeunload", (e) => {
  if (JSON.stringify(doc) !== saved) {
    e.preventDefault();
    e.returnValue = "";
  }
});
new ResizeObserver(paint).observe($("stage"));
// Export a real composition at the reference resolution. Guides are intentionally omitted.
$("downloadPng").onclick = async () => {
  try {
    await document.fonts.ready;
    const s = doc.scenes[selected],
      c = document.createElement("canvas");
    c.width = 1280;
    c.height = 720;
    const ctx = c.getContext("2d");
    ctx.fillStyle = "#000";
    ctx.fillRect(0, 0, 1280, 720);
    const drawAsset = async (key, alpha = 1) => {
      const a = assets.get(s[key]);
      if (!a) {
        if (s[key]) throw Error("미연결 이미지를 먼저 연결하세요: " + s[key]);
        return;
      }
      const im = new Image();
      im.src = a.url;
      await im.decode();
      const z = (s.fit === "contain" ? Math.min : Math.max)(
        1280 / im.width,
        720 / im.height,
      );
      ctx.globalAlpha = alpha;
      ctx.drawImage(
        im,
        (1280 - im.width * z) / 2,
        (720 - im.height * z) / 2,
        im.width * z,
        im.height * z,
      );
      ctx.globalAlpha = 1;
    };
    await drawAsset("background");
    ctx.globalAlpha = s.dim;
    ctx.fillStyle = "#000";
    ctx.fillRect(0, 0, 1280, 720);
    ctx.globalAlpha = 1;
    await drawAsset("overlay", s.overlay_opacity);
    const x = s.dialogue_x * 1280,
      y = s.dialogue_y * 720,
      w = s.dialogue_w * 1280,
      h = s.dialogue_h * 720;
    ctx.globalAlpha = s.box_opacity;
    ctx.fillStyle = s.box_color;
    ctx.fillRect(x, y, w, h);
    ctx.globalAlpha = 1;
    ctx.save();
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    ctx.clip();
    let ty = y + (s.show_name ? s.name_size + 19 : 16);
    ctx.textBaseline = "top";
    if (s.show_name) {
      ctx.font = s.name_size + "px Mia";
      ctx.fillStyle = s.name_color;
      ctx.fillText($("speaker").value, x + s.padding, y + 8);
    }
    ctx.font = s.text_size + "px Mia";
    ctx.fillStyle = s.text_color;
    for (const para of $("sample").value.split("\n")) {
      let line = "";
      for (const ch of para) {
        if (ctx.measureText(line + ch).width > w - 2 * s.padding && line) {
          ctx.fillText(line, x + s.padding, ty);
          ty += s.text_size * 1.2 + s.line_spacing;
          line = "";
        }
        line += ch;
      }
      ctx.fillText(line, x + s.padding, ty);
      ty += s.text_size * 1.2 + s.line_spacing;
    }
    ctx.restore();
    if (s.show_clock) {
      ctx.font = s.clock_size + "px Mia";
      ctx.fillStyle = s.clock_color;
      ctx.fillText(
        "00:17",
        s.clock_x * (1280 - ctx.measureText("00:17").width),
        s.clock_y * (720 - s.clock_size * 1.2),
      );
    }
    if ($("showChoices").checked) {
      ctx.font = s.choice_size + "px Mia";
      ctx.fillStyle = "#eee";
      const lines = ["손을 뻗는다", "가만히 있는다"],
        lh = s.choice_size * 1.5,
        total = 2 * lh + s.choice_spacing,
        mw =
          Math.max(...lines.map((t) => ctx.measureText(t).width)) +
          s.choice_size * 1.6,
        bx = s.choice_x * (1280 - mw),
        by = s.choice_y * (720 - total);
      lines.forEach((t, i) => {
        const yy = by + i * (lh + s.choice_spacing);
        ctx.fillStyle = "#111";
        ctx.fillRect(bx, yy, mw, lh);
        ctx.fillStyle = "#eee";
        ctx.fillText(
          t,
          bx + (mw - ctx.measureText(t).width) / 2,
          yy + s.choice_size * 0.25,
        );
      });
    }
    c.toBlob((b) => {
      if (b) download(b, "MIA_screen_" + selected + ".png");
    }, "image/png");
    notice(
      "편집기 배치 미리보기를 PNG로 내보냈습니다. 본편 스크린샷은 아닙니다.",
    );
  } catch (e) {
    notice("PNG 내보내기 실패: " + e.message, true);
  }
};
