/* Screen action commands and AI panel. Loaded after model.js and editor.js. */
const AI_SCHEMA = {
  title: "MIA Screen Director action request",
  type: "object",
  additionalProperties: false,
  properties: {
    schema: { const: "mia.screen-actions" },
    version: { const: 1 },
    request_id: { type: "string", minLength: 1, maxLength: 128 },
    base_revision: {
      type: "string",
      description: "inspect의 revision. 없으면 현재 상태에 적용.",
    },
    dry_run: { type: "boolean", default: false },
    commands: {
      type: "array",
      minItems: 1,
      maxItems: 100,
      items: {
        oneOf: [
          {
            type: "object",
            additionalProperties: false,
            properties: {
              op: { const: "set" },
              scene: {
                type: "string",
                enum: [
                  "prologue",
                  "lab",
                  "memory",
                  "phone",
                  "corridor",
                  "eden",
                  "tail",
                  "프롤로그",
                  "연구실",
                  "과거 · 부엌",
                  "통화",
                  "복도",
                  "에덴",
                  "여백",
                  "과거",
                  "부엌",
                ],
              },
              values: {
                type: "object",
                properties: {
                  dialogue_x: {
                    type: "number",
                    default: 0.13,
                    minimum: 0,
                    maximum: 0.9,
                  },
                  dialogue_y: {
                    type: "number",
                    default: 0.75,
                    minimum: 0,
                    maximum: 0.95,
                  },
                  dialogue_w: {
                    type: "number",
                    default: 0.74,
                    minimum: 0.2,
                    maximum: 1,
                  },
                  dialogue_h: {
                    type: "number",
                    default: 0.22,
                    minimum: 0.12,
                    maximum: 0.7,
                  },
                  padding: {
                    type: "integer",
                    default: 24,
                    minimum: 0,
                    maximum: 72,
                  },
                  text_size: {
                    type: "integer",
                    default: 26,
                    minimum: 16,
                    maximum: 56,
                  },
                  name_size: {
                    type: "integer",
                    default: 28,
                    minimum: 16,
                    maximum: 56,
                  },
                  line_spacing: {
                    type: "integer",
                    default: 8,
                    minimum: 0,
                    maximum: 24,
                  },
                  box_opacity: {
                    type: "number",
                    default: 0.72,
                    minimum: 0,
                    maximum: 1,
                  },
                  text_color: {
                    type: "string",
                    default: "#EEEEEE",
                    pattern: "^#[0-9a-fA-F]{6}$",
                  },
                  name_color: {
                    type: "string",
                    default: "#FFFFFF",
                    pattern: "^#[0-9a-fA-F]{6}$",
                  },
                  box_color: {
                    type: "string",
                    default: "#101010",
                    pattern: "^#[0-9a-fA-F]{6}$",
                  },
                  show_name: { type: "boolean", default: true },
                  show_clock: { type: "boolean", default: true },
                  clock_x: {
                    type: "number",
                    default: 0.98,
                    minimum: 0.02,
                    maximum: 0.98,
                  },
                  clock_y: {
                    type: "number",
                    default: 0.035,
                    minimum: 0.02,
                    maximum: 0.95,
                  },
                  clock_size: {
                    type: "integer",
                    default: 22,
                    minimum: 14,
                    maximum: 42,
                  },
                  clock_color: {
                    type: "string",
                    default: "#999999",
                    pattern: "^#[0-9a-fA-F]{6}$",
                  },
                  choice_x: {
                    type: "number",
                    default: 0.5,
                    minimum: 0.1,
                    maximum: 0.9,
                  },
                  choice_y: {
                    type: "number",
                    default: 0.45,
                    minimum: 0.1,
                    maximum: 0.85,
                  },
                  choice_size: {
                    type: "integer",
                    default: 26,
                    minimum: 16,
                    maximum: 46,
                  },
                  choice_spacing: {
                    type: "integer",
                    default: 18,
                    minimum: 0,
                    maximum: 48,
                  },
                  background: {
                    type: "string",
                    default: "",
                    description:
                      "game 폴더 안의 PNG/JPG/WEBP 상대 경로. 빈 문자열로 해제.",
                  },
                  overlay: {
                    type: "string",
                    default: "",
                    description:
                      "game 폴더 안의 PNG/JPG/WEBP 상대 경로. 빈 문자열로 해제.",
                  },
                  overlay_opacity: {
                    type: "number",
                    default: 0.3,
                    minimum: 0,
                    maximum: 1,
                  },
                  dim: { type: "number", default: 0.0, minimum: 0, maximum: 1 },
                  fit: {
                    type: "string",
                    default: "cover",
                    enum: ["cover", "contain"],
                  },
                  quick_menu: { type: "boolean", default: false },
                },
                additionalProperties: false,
                minProperties: 1,
              },
            },
            required: ["op", "scene", "values"],
          },
          {
            type: "object",
            additionalProperties: false,
            properties: {
              op: { const: "preset" },
              scene: {
                type: "string",
                enum: [
                  "prologue",
                  "lab",
                  "memory",
                  "phone",
                  "corridor",
                  "eden",
                  "tail",
                  "프롤로그",
                  "연구실",
                  "과거 · 부엌",
                  "통화",
                  "복도",
                  "에덴",
                  "여백",
                  "과거",
                  "부엌",
                ],
              },
              name: { enum: ["quiet", "readable", "system", "default"] },
            },
            required: ["op", "scene", "name"],
          },
          {
            type: "object",
            additionalProperties: false,
            properties: {
              op: { const: "reset" },
              scene: {
                type: "string",
                enum: [
                  "prologue",
                  "lab",
                  "memory",
                  "phone",
                  "corridor",
                  "eden",
                  "tail",
                  "프롤로그",
                  "연구실",
                  "과거 · 부엌",
                  "통화",
                  "복도",
                  "에덴",
                  "여백",
                  "과거",
                  "부엌",
                ],
              },
            },
            required: ["op", "scene"],
          },
          {
            type: "object",
            additionalProperties: false,
            properties: {
              op: { const: "copy" },
              source: {
                type: "string",
                enum: [
                  "prologue",
                  "lab",
                  "memory",
                  "phone",
                  "corridor",
                  "eden",
                  "tail",
                  "프롤로그",
                  "연구실",
                  "과거 · 부엌",
                  "통화",
                  "복도",
                  "에덴",
                  "여백",
                  "과거",
                  "부엌",
                ],
              },
              targets: {
                type: "array",
                items: {
                  type: "string",
                  enum: [
                    "prologue",
                    "lab",
                    "memory",
                    "phone",
                    "corridor",
                    "eden",
                    "tail",
                    "프롤로그",
                    "연구실",
                    "과거 · 부엌",
                    "통화",
                    "복도",
                    "에덴",
                    "여백",
                    "과거",
                    "부엌",
                  ],
                },
                minItems: 1,
                maxItems: 7,
              },
              preserve_images: { type: "boolean", default: true },
            },
            required: ["op", "source", "targets"],
          },
        ],
      },
    },
  },
  required: ["schema", "version", "commands"],
  "x-mia": {
    scenes: {
      prologue: "프롤로그",
      lab: "연구실",
      memory: "과거 · 부엌",
      phone: "통화",
      corridor: "복도",
      eden: "에덴",
      tail: "여백",
    },
    aliases: {
      프롤로그: "prologue",
      연구실: "lab",
      "과거 · 부엌": "memory",
      통화: "phone",
      복도: "corridor",
      에덴: "eden",
      여백: "tail",
      과거: "memory",
      부엌: "memory",
    },
    reference_resolution: [1280, 720],
    geometry: ["dialogue_x + dialogue_w <= 1", "dialogue_y + dialogue_h <= 1"],
    coordinates: "위치는 0~1의 화면 비율. 크기와 여백은 기준 해상도 px.",
    operations: "한 요청 전체를 검증한 뒤 한 번에 반영. 실패하면 변경 없음.",
  },
};
const AI_ALIASES = AI_SCHEMA["x-mia"].aliases;
const AI_PRESETS = {
  quiet: { box_opacity: 0, dialogue_x: 0.16, dialogue_w: 0.68, text_size: 26 },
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
};
const aiReceipts = new Map();
let lastAIStateKey = "",
  aiStateGeneration = 0;
function aiCanonical(value) {
  if (Array.isArray(value)) return "[" + value.map(aiCanonical).join(",") + "]";
  if (value && typeof value === "object")
    return (
      "{" +
      Object.keys(value)
        .sort()
        .map((k) => JSON.stringify(k) + ":" + aiCanonical(value[k]))
        .join(",") +
      "}"
    );
  if (typeof value === "number" && !Number.isFinite(value))
    throw Error("유한한 숫자가 필요합니다.");
  return JSON.stringify(value);
}
async function aiRevision(document) {
  const bytes = new TextEncoder().encode(aiCanonical(document));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (x) =>
    x.toString(16).padStart(2, "0"),
  ).join("");
}
function aiFail(code, message, details = {}) {
  const e = Error(message);
  e.code = code;
  e.details = details;
  throw e;
}
function aiKeys(obj, allowed, required = []) {
  if (!obj || typeof obj !== "object" || Array.isArray(obj))
    aiFail("INVALID_REQUEST", "JSON 객체가 필요합니다.");
  const missing = required.filter((k) => !Object.hasOwn(obj, k)),
    unknown = Object.keys(obj).filter((k) => !allowed.includes(k));
  if (missing.length || unknown.length)
    aiFail("INVALID_KEYS", "필수/알 수 없는 속성을 확인하세요.", {
      missing: missing.sort(),
      unknown: unknown.sort(),
    });
}
function aiScene(name) {
  if (typeof name !== "string")
    aiFail("INVALID_SCENE", "scene에는 장면 이름이 필요합니다.");
  name = AI_ALIASES[name] || name;
  if (!Object.hasOwn(SEED.scenes, name))
    aiFail("INVALID_SCENE", "알 수 없는 장면: " + name, {
      allowed: SCENES.map((x) => x[0]),
    });
  return name;
}
function aiImageList() {
  return [...assets.keys()].sort();
}
async function aiInspect(scene = null) {
  const document = clone(doc),
    id = scene === null ? selected : aiScene(scene);
  return {
    ok: true,
    schema: "mia.screen-state",
    version: 1,
    revision: await aiRevision(document),
    selected_scene: id,
    scene_names: Object.fromEntries(SCENES.map((x) => [x[0], x[1]])),
    settings: document.scenes[id],
    document,
    available_images: aiImageList(),
    persisted: false,
  };
}
async function aiApply(request) {
  try {
    return await aiApplyInner(request);
  } catch (e) {
    return {
      ok: false,
      error: {
        code: e.code || "INVALID_VALUE",
        message: e.message,
        details: e.details || {},
      },
      revision: await aiRevision(doc),
      applied: false,
    };
  }
}
async function aiApplyInner(request) {
  aiKeys(
    request,
    ["schema", "version", "commands", "dry_run", "base_revision", "request_id"],
    ["schema", "version", "commands"],
  );
  if (request.schema !== "mia.screen-actions" || request.version !== 1)
    aiFail("INVALID_VERSION", "mia.screen-actions / version 1이 필요합니다.");
  if (Object.hasOwn(request, "dry_run") && typeof request.dry_run !== "boolean")
    aiFail("INVALID_VALUE", "dry_run은 true 또는 false여야 합니다.");
  if (
    Object.hasOwn(request, "base_revision") &&
    typeof request.base_revision !== "string"
  )
    aiFail("INVALID_VALUE", "base_revision은 문자열이어야 합니다.");
  const rid = request.request_id ?? null;
  if (
    Object.hasOwn(request, "request_id") &&
    (typeof rid !== "string" || rid.length < 1 || rid.length > 128)
  )
    aiFail("INVALID_VALUE", "request_id는 1~128자 문자열이어야 합니다.");
  const fingerprint = aiCanonical(request);
  if (aiReceipts.has(rid)) {
    const previous = aiReceipts.get(rid);
    if (previous.fingerprint !== fingerprint)
      aiFail(
        "REQUEST_ID_CONFLICT",
        "같은 request_id에 다른 명령을 사용할 수 없습니다.",
      );
    return { ...clone(previous.receipt), replayed: true };
  }
  const start = clone(doc),
    base = await aiRevision(start);
  if (Object.hasOwn(request, "base_revision") && request.base_revision !== base)
    aiFail(
      "REVISION_CONFLICT",
      "조회 이후 화면이 바뀌었습니다. 다시 inspect하세요.",
      { current_revision: base },
    );
  if (
    !Array.isArray(request.commands) ||
    request.commands.length < 1 ||
    request.commands.length > 100
  )
    aiFail("INVALID_COMMANDS", "commands에는 1~100개의 명령이 필요합니다.");
  let candidate = clone(start);
  for (const [index, c] of request.commands.entries()) {
    try {
      if (!c || typeof c !== "object" || Array.isArray(c))
        aiFail("INVALID_COMMAND", "명령은 JSON 객체여야 합니다.");
      if (c.op === "set") {
        aiKeys(c, ["op", "scene", "values"], ["op", "scene", "values"]);
        const id = aiScene(c.scene);
        if (
          !c.values ||
          typeof c.values !== "object" ||
          Array.isArray(c.values) ||
          !Object.keys(c.values).length
        )
          aiFail("INVALID_VALUE", "values에는 수정할 속성이 필요합니다.");
        aiKeys(c.values, Object.keys(DEFAULT));
        for (const [k, v] of Object.entries(c.values)) {
          if (k in RANGES) {
            const [lo, hi] = RANGES[k];
            if (
              typeof v !== "number" ||
              !Number.isFinite(v) ||
              v < lo ||
              v > hi
            )
              aiFail("OUT_OF_RANGE", k + "의 허용 범위를 벗어났습니다.", {
                minimum: lo,
                maximum: hi,
              });
            if (INT_KEYS.has(k) && !Number.isInteger(v))
              aiFail("INVALID_VALUE", k + "에는 정수가 필요합니다.");
          }
        }
        Object.assign(candidate.scenes[id], c.values);
      } else if (c.op === "preset") {
        aiKeys(c, ["op", "scene", "name"], ["op", "scene", "name"]);
        const id = aiScene(c.scene);
        if (typeof c.name !== "string" || !Object.hasOwn(AI_PRESETS, c.name))
          aiFail(
            "INVALID_PRESET",
            "지원 프리셋: quiet, readable, system, default",
          );
        candidate.scenes[id] = {
          ...candidate.scenes[id],
          ...clone(AI_PRESETS[c.name]),
        };
      } else if (c.op === "reset") {
        aiKeys(c, ["op", "scene"], ["op", "scene"]);
        candidate.scenes[aiScene(c.scene)] = clone(DEFAULT);
      } else if (c.op === "copy") {
        aiKeys(
          c,
          ["op", "source", "targets", "preserve_images"],
          ["op", "source", "targets"],
        );
        const source = aiScene(c.source),
          preserve = Object.hasOwn(c, "preserve_images")
            ? c.preserve_images
            : true;
        if (
          !Array.isArray(c.targets) ||
          !c.targets.length ||
          c.targets.length > 7 ||
          typeof preserve !== "boolean"
        )
          aiFail(
            "INVALID_VALUE",
            "targets는 1~7개 장면, preserve_images는 true/false여야 합니다.",
          );
        for (const t of c.targets) {
          const id = aiScene(t),
            old = candidate.scenes[id];
          candidate.scenes[id] = clone(candidate.scenes[source]);
          if (preserve) {
            candidate.scenes[id].background = old.background;
            candidate.scenes[id].overlay = old.overlay;
          }
        }
      } else aiFail("INVALID_OPERATION", "지원 op: set, preset, reset, copy");
    } catch (e) {
      e.details = { ...(e.details || {}), command_index: index };
      throw e;
    }
  }
  for (const [scene, s] of Object.entries(candidate.scenes)) {
    if (
      s.dialogue_x + s.dialogue_w > 1.00000001 ||
      s.dialogue_y + s.dialogue_h > 1.00000001
    )
      aiFail("INVALID_GEOMETRY", "대사창이 화면 밖으로 나갑니다.", {
        scene,
        hint: "x + w <= 1, y + h <= 1",
      });
  }
  candidate = normalize(candidate);
  const changes = [];
  for (const [scene, s] of Object.entries(candidate.scenes))
    for (const [field, after] of Object.entries(s))
      if (after !== start.scenes[scene][field])
        changes.push({
          scene,
          field,
          before: start.scenes[scene][field],
          after,
        });
  const warnings = [];
  for (const [scene, s] of Object.entries(candidate.scenes))
    for (const field of ["background", "overlay"])
      if (s[field] && !assets.has(s[field]))
        warnings.push({
          code: "IMAGE_NOT_CONNECTED",
          scene,
          field,
          path: s[field],
        });
  const dry = request.dry_run ?? false,
    rev = await aiRevision(candidate);
  // No await between this comparison and commit: concurrent edits cannot be overwritten.
  if (aiCanonical(doc) !== aiCanonical(start))
    aiFail(
      "REVISION_CONFLICT",
      "명령 처리 중 화면이 변경되었습니다. 다시 inspect하세요.",
    );
  if (changes.length && !dry) {
    checkpoint();
    doc = candidate;
    render();
  }
  const receipt = {
    ok: true,
    schema: "mia.screen-result",
    version: 1,
    request_id: rid,
    applied: Boolean(changes.length && !dry),
    dry_run: dry,
    base_revision: base,
    revision: rev,
    changes,
    warnings,
    document: clone(candidate),
    persisted: false,
    replayed: false,
  };
  if (rid !== null && !dry) {
    aiReceipts.set(rid, { fingerprint, receipt: clone(receipt) });
    if (aiReceipts.size > 64) aiReceipts.delete(aiReceipts.keys().next().value);
  }
  return receipt;
}
async function syncAIState() {
  const key = aiCanonical(doc) + "|" + selected + "|" + aiImageList().join("|");
  if (key === lastAIStateKey) return;
  lastAIStateKey = key;
  const generation = ++aiStateGeneration;
  try {
    const state = await aiInspect();
    if (generation !== aiStateGeneration) return;
    const text = JSON.stringify(state, null, 2);
    $("aiState").value = text;
    $("mia-ai-state").textContent = text;
  } catch (e) {
    $("aiState").value = JSON.stringify({ ok: false, error: e.message });
  }
}
window.MIA_SCREEN_DIRECTOR = Object.freeze({
  version: "1.1",
  inspect: aiInspect,
  apply: aiApply,
  schema: () => clone(AI_SCHEMA),
});
// Semantic buttons and readable state let agents operate without JavaScript execution.
$("aiBtn").onclick = () => {
  syncAIState();
  $("aiDialog").showModal();
};
$("aiClose").onclick = () => $("aiDialog").close();
async function runAI(dry) {
  try {
    const request = JSON.parse($("aiRequest").value);
    request.dry_run = dry;
    const result = await aiApply(request);
    $("aiResult").value = JSON.stringify(result, null, 2);
    notice(
      result.ok
        ? dry
          ? "명령 검증 완료 · 화면은 변경하지 않았습니다."
          : "AI 명령 적용 완료 · JSON 내보내기로 저장하세요."
        : result.error.message,
      !result.ok,
    );
  } catch (e) {
    $("aiResult").value = JSON.stringify(
      { ok: false, error: { code: "INVALID_JSON", message: e.message } },
      null,
      2,
    );
    notice("명령 JSON을 확인하세요.", true);
  }
}
$("aiValidate").onclick = () => runAI(true);
$("aiApply").onclick = () => runAI(false);
$("aiRefresh").onclick = () => {
  lastAIStateKey = "";
  syncAIState();
};
$("aiCopyState").onclick = async () => {
  try {
    await navigator.clipboard.writeText(
      JSON.stringify(await aiInspect(), null, 2),
    );
    notice("AI용 현재 상태를 복사했습니다.");
  } catch (e) {
    $("aiState").focus();
    $("aiState").select();
    notice("현재 상태를 선택했습니다. 복사 단축키를 사용하세요.");
  }
};
$("aiGuide").onclick = async () => {
  const guide =
    'MIA Screen Director 외부 AI 인터페이스\n1. AI 명령 창의 현재 상태를 읽거나 await window.MIA_SCREEN_DIRECTOR.inspect()를 호출하세요.\n2. window.MIA_SCREEN_DIRECTOR.schema()로 장면·필드·범위를 확인하세요.\n3. schema="mia.screen-actions", version=1, base_revision=현재 revision, commands=[{op:"set",scene:"lab",values:{text_size:30}}] 형식으로 작성하세요.\n4. 검증 버튼 또는 dry_run:true로 결과를 확인한 뒤 적용하세요. 여러 명령은 한 번에 반영되고 실패하면 변경되지 않습니다.\n5. 적용 후 게임용 JSON 내보내기로 저장하세요. 이 도구는 자체 AI 모델이나 네트워크 서비스를 호출하지 않습니다.';
  try {
    await navigator.clipboard.writeText(guide);
    notice("외부 AI용 사용 설명을 복사했습니다.");
  } catch (e) {
    $("aiResult").value = guide;
    notice("외부 AI용 사용 설명을 결과 칸에 표시했습니다.");
  }
};
const beforeAIPaint = paint;
paint = function () {
  beforeAIPaint();
  syncAIState();
};
// Stable hooks for browser agents. Existing accessible Korean labels remain intact.
const beforeAISceneList = sceneList;
sceneList = function () {
  beforeAISceneList();
  $("scenes")
    .querySelectorAll("button")
    .forEach((b, i) => {
      b.dataset.miaScene = SCENES[i][0];
    });
};
