/* Pure screen document model. No DOM or editor state. */
const MiaScreenModel = (() => {
  "use strict";
  const SEED = {
      schema: "mia.screen-director",
      version: 1,
      scenes: {
        prologue: {
          dialogue_x: 0.13,
          dialogue_y: 0.75,
          dialogue_w: 0.74,
          dialogue_h: 0.22,
          padding: 24,
          text_size: 26,
          name_size: 28,
          line_spacing: 8,
          box_opacity: 0.72,
          text_color: "#EEEEEE",
          name_color: "#FFFFFF",
          box_color: "#101010",
          show_name: true,
          show_clock: true,
          clock_x: 0.98,
          clock_y: 0.035,
          clock_size: 22,
          clock_color: "#999999",
          choice_x: 0.5,
          choice_y: 0.45,
          choice_size: 26,
          choice_spacing: 18,
          background: "",
          overlay: "",
          overlay_opacity: 0.3,
          dim: 0.0,
          fit: "cover",
          quick_menu: false,
        },
        lab: {
          dialogue_x: 0.13,
          dialogue_y: 0.75,
          dialogue_w: 0.74,
          dialogue_h: 0.22,
          padding: 24,
          text_size: 26,
          name_size: 28,
          line_spacing: 8,
          box_opacity: 0.72,
          text_color: "#EEEEEE",
          name_color: "#FFFFFF",
          box_color: "#101010",
          show_name: true,
          show_clock: true,
          clock_x: 0.98,
          clock_y: 0.035,
          clock_size: 22,
          clock_color: "#999999",
          choice_x: 0.5,
          choice_y: 0.45,
          choice_size: 26,
          choice_spacing: 18,
          background: "",
          overlay: "",
          overlay_opacity: 0.3,
          dim: 0.0,
          fit: "cover",
          quick_menu: false,
        },
        memory: {
          dialogue_x: 0.13,
          dialogue_y: 0.75,
          dialogue_w: 0.74,
          dialogue_h: 0.22,
          padding: 24,
          text_size: 26,
          name_size: 28,
          line_spacing: 8,
          box_opacity: 0.72,
          text_color: "#EEEEEE",
          name_color: "#FFFFFF",
          box_color: "#101010",
          show_name: true,
          show_clock: true,
          clock_x: 0.98,
          clock_y: 0.035,
          clock_size: 22,
          clock_color: "#999999",
          choice_x: 0.5,
          choice_y: 0.45,
          choice_size: 26,
          choice_spacing: 18,
          background: "",
          overlay: "",
          overlay_opacity: 0.3,
          dim: 0.0,
          fit: "cover",
          quick_menu: false,
        },
        phone: {
          dialogue_x: 0.13,
          dialogue_y: 0.75,
          dialogue_w: 0.74,
          dialogue_h: 0.22,
          padding: 24,
          text_size: 26,
          name_size: 28,
          line_spacing: 8,
          box_opacity: 0.72,
          text_color: "#EEEEEE",
          name_color: "#FFFFFF",
          box_color: "#101010",
          show_name: true,
          show_clock: true,
          clock_x: 0.98,
          clock_y: 0.035,
          clock_size: 22,
          clock_color: "#999999",
          choice_x: 0.5,
          choice_y: 0.45,
          choice_size: 26,
          choice_spacing: 18,
          background: "",
          overlay: "",
          overlay_opacity: 0.3,
          dim: 0.0,
          fit: "cover",
          quick_menu: false,
        },
        corridor: {
          dialogue_x: 0.13,
          dialogue_y: 0.75,
          dialogue_w: 0.74,
          dialogue_h: 0.22,
          padding: 24,
          text_size: 26,
          name_size: 28,
          line_spacing: 8,
          box_opacity: 0.72,
          text_color: "#EEEEEE",
          name_color: "#FFFFFF",
          box_color: "#101010",
          show_name: true,
          show_clock: true,
          clock_x: 0.98,
          clock_y: 0.035,
          clock_size: 22,
          clock_color: "#999999",
          choice_x: 0.5,
          choice_y: 0.45,
          choice_size: 26,
          choice_spacing: 18,
          background: "",
          overlay: "",
          overlay_opacity: 0.3,
          dim: 0.0,
          fit: "cover",
          quick_menu: false,
        },
        eden: {
          dialogue_x: 0.13,
          dialogue_y: 0.75,
          dialogue_w: 0.74,
          dialogue_h: 0.22,
          padding: 24,
          text_size: 26,
          name_size: 28,
          line_spacing: 8,
          box_opacity: 0.72,
          text_color: "#EEEEEE",
          name_color: "#FFFFFF",
          box_color: "#101010",
          show_name: true,
          show_clock: true,
          clock_x: 0.98,
          clock_y: 0.035,
          clock_size: 22,
          clock_color: "#999999",
          choice_x: 0.5,
          choice_y: 0.45,
          choice_size: 26,
          choice_spacing: 18,
          background: "",
          overlay: "",
          overlay_opacity: 0.3,
          dim: 0.0,
          fit: "cover",
          quick_menu: false,
        },
        tail: {
          dialogue_x: 0.13,
          dialogue_y: 0.75,
          dialogue_w: 0.74,
          dialogue_h: 0.22,
          padding: 24,
          text_size: 26,
          name_size: 28,
          line_spacing: 8,
          box_opacity: 0.72,
          text_color: "#EEEEEE",
          name_color: "#FFFFFF",
          box_color: "#101010",
          show_name: true,
          show_clock: true,
          clock_x: 0.98,
          clock_y: 0.035,
          clock_size: 22,
          clock_color: "#999999",
          choice_x: 0.5,
          choice_y: 0.45,
          choice_size: 26,
          choice_spacing: 18,
          background: "",
          overlay: "",
          overlay_opacity: 0.3,
          dim: 0.0,
          fit: "cover",
          quick_menu: false,
        },
      },
    },
    DEFAULT = SEED.scenes.prologue;
  const SCENES = [
    ["prologue", "프롤로그", "01 / 최초의 인사"],
    ["lab", "연구실", "02 / 표본과 기록"],
    ["memory", "과거 · 부엌", "03 / 남아 있는 일상"],
    ["phone", "통화", "04 / 닿지 않는 연결"],
    ["corridor", "복도", "05 / 뒤따르는 두 걸음"],
    ["eden", "에덴", "06 / 교육의 끝"],
    ["tail", "여백", "07 / 남겨진 시간"],
  ];
  const RANGES = {
    dialogue_x: [0, 0.9],
    dialogue_y: [0, 0.95],
    dialogue_w: [0.2, 1],
    dialogue_h: [0.12, 0.7],
    padding: [0, 72],
    text_size: [16, 56],
    name_size: [16, 56],
    line_spacing: [0, 24],
    box_opacity: [0, 1],
    clock_x: [0.02, 0.98],
    clock_y: [0.02, 0.95],
    clock_size: [14, 42],
    choice_x: [0.1, 0.9],
    choice_y: [0.1, 0.85],
    choice_size: [16, 46],
    choice_spacing: [0, 48],
    overlay_opacity: [0, 1],
    dim: [0, 1],
  };
  const INT_KEYS = new Set([
    "padding",
    "text_size",
    "name_size",
    "line_spacing",
    "clock_size",
    "choice_size",
    "choice_spacing",
  ]);
  const clone = (x) => JSON.parse(JSON.stringify(x));
  function normalize(raw) {
    if (
      !raw ||
      raw.schema !== "mia.screen-director" ||
      raw.version !== 1 ||
      !raw.scenes ||
      typeof raw.scenes !== "object" ||
      Array.isArray(raw.scenes)
    )
      throw Error("지원하는 MIA 화면 감독 파일(version 1)이 아닙니다.");
    const out = clone(SEED);
    for (const [id] of SCENES) {
      const src = raw.scenes[id] ?? {};
      if (!src || typeof src !== "object" || Array.isArray(src))
        throw Error("장면 설정이 올바르지 않습니다.");
      const s = { ...DEFAULT };
      for (const k of Object.keys(DEFAULT)) {
        let v = Object.hasOwn(src, k) ? src[k] : DEFAULT[k];
        if (k in RANGES) {
          if (typeof v !== "number" || !Number.isFinite(v))
            throw Error(k + ": 유한한 숫자가 필요합니다.");
          v = Math.max(RANGES[k][0], Math.min(RANGES[k][1], v));
          v = INT_KEYS.has(k) ? Math.round(v) : Math.round(v * 10000) / 10000;
        } else if (typeof DEFAULT[k] === "boolean") {
          if (typeof v !== "boolean")
            throw Error(k + ": true/false가 필요합니다.");
        } else if (k.endsWith("_color")) {
          if (typeof v !== "string" || !/^#[0-9a-f]{6}$/i.test(v))
            throw Error(k + ": #RRGGBB 색상을 입력하세요.");
          v = v.toUpperCase();
        } else if (k === "background" || k === "overlay") {
          if (typeof v !== "string")
            throw Error("이미지 경로는 문자열이어야 합니다.");
          v = v.trim().replaceAll("\\", "/");
          if (
            v.startsWith("/") ||
            v.includes(":") ||
            v.split("/").includes("..") ||
            (v && !/\.(png|jpe?g|webp)$/i.test(v))
          )
            throw Error("game 폴더 안의 PNG/JPG/WEBP 경로만 사용하세요.");
        } else if (k === "fit" && !["cover", "contain"].includes(v))
          throw Error("fit 값이 올바르지 않습니다.");
        s[k] = v;
      }
      s.dialogue_x =
        Math.round(Math.min(s.dialogue_x, 1 - s.dialogue_w) * 10000) / 10000;
      s.dialogue_y =
        Math.round(Math.min(s.dialogue_y, 1 - s.dialogue_h) * 10000) / 10000;
      out.scenes[id] = s;
    }
    return out;
  }
  return Object.freeze({
    SEED,
    DEFAULT,
    SCENES,
    RANGES,
    INT_KEYS,
    clone,
    normalize,
  });
})();
