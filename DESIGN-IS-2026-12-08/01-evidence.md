# Evidence — MIA 메모장 (Go native GUI)

All facts below were gathered by five parallel evidence subagents (Structural, Visual, Copy &
Honesty, Weight & Friction, Accessibility) reading source only — no running instance was available
in this environment, so Visual/Accessibility numbers are explicitly flagged MEASURED (literal CSS
values) vs INFERRED (read from Win32 code, not observed on screen).

## Structural

- **Interactive elements**: 15 distinct created controls/menu-items across the whole app surface —
  main window's 1 EDIT + 1 STATIC status bar (`main_windows.go:696,699`); File menu 저장/끝내기 (2
  items, `:555,557`); View menu 확대/축소/기본크기 (3 items, `:559-561`); the "둘만 아는 말" dialog's
  EDIT + 2 buttons + up to 2 STATIC labels (`askword_windows.go:116-125`); plus one stock
  MessageBoxW ("MIA 수리기사" report, `repairui_windows.go:11-17`) with no custom buttons.
- **Max nesting depth**: 2 (top window → child control). One extra *behavioral* layer, not
  parentage: the EDIT control is subclassed (`SetWindowLongPtrW`, `main_windows.go:708`) so
  `editProc` wraps the original window proc (`main_windows.go:481`).
- **Repeated patterns** (same affordance wired independently in 3-4 places each):
  - Save (Ctrl+S): keydown handler + WM_CHAR swallow + menu WM_COMMAND + menu label — 4 sites
    (`main_windows.go:404-406, 452-453, 509-510, 555`).
  - Quit (Ctrl+W): same 4-site pattern (`:407-409, 452-453, 511-512, 557`).
  - Zoom ×3 variants, each wired in keydown handler + menu WM_COMMAND + menu label
    (`:410-418, 513-518, 559-561`).
  - Modal/report dialogs: 6 independent call sites all constructing `MessageBoxW` through two
    *different* thin wrappers (`msgBox`, `repairBox`) plus one inlined direct call at
    `main_windows.go:641` that bypasses both wrappers — no single "show dialog" routine.
  - Bring-to-front-on-open logic duplicated per window (main window + ask-word dialog each
    independently call `armFront`/`userTouched`/`stopFront`, `main_windows.go:717,726-727` and
    `askword_windows.go:126,135-136`).
- **Dead code**: `pickProc` defined, zero call sites (`main_windows.go:177-185`). `m.saved` field
  write-only, dirty-check actually uses a separate `savedU16` var (`:165,234,254-255`).
  `idWordEdit` constant set at control creation but never referenced again (`askword_windows.go:27,123`).
  No unused imports or unused syscall proc declarations found.

## Visual

- **Spacing scale (CSS, MEASURED)**: 14 distinct px values (0,4,6,7,8,10,12,14,16,18,22,26,28,160).
- **Spacing (Win32, INFERRED, pre-DPI-scale)**: 19 distinct raw values, all passed through
  `scale(v)=v*dpi/96` at runtime (`main_windows.go:309`).
- **Type scale (CSS, MEASURED)**: 12,13,14,16,17 px. **Type scale (Win32, INFERRED)**: 13,15,16
  (pre-scale), via `CreateFontW` height arg (negative = exact char height convention).
- **Distinct colors**: 23 literal color values in source, but only **19 visually distinct** — the
  4 Win32 `COLORREF` literals (BGR-packed, not RGB) decode to colors *already* present in the CSS
  (`0xF3F3F3`→`#F3F3F3`, `0x4A4A4A`→`#4A4A4A`, `0x1C2BC4`→`#C42B1C`, `0xFFFFFF`→`#fff`) — the native
  and browser surfaces are color-identical by construction, not by accident.
- **Lowest contrast**: `#777` on `#f9f9f9` (dropdown-menu keyboard-shortcut hint text, e.g. "Ctrl+S")
  = **4.25:1, below the WCAG AA 4.5:1 floor for normal text** (`page.go:22,26`). Every other
  foreground/background pair measured is ≥4.9:1 (most are 6-17:1).
- **States checklist**: Error ✅ (`"저장하지 못했습니다."`, red text), Success ✅ (`"저장됨"` /
  `"저장됨 · 서명함"`), Empty ❌ (no styled empty-reply state), Loading ❌ (a `busy` boolean guards
  double-submit on `/api/word` but has zero visual representation, `page.go:136-138`), Focus ❌ (no
  custom focus ring; CSS explicitly strips it — `outline:0` on `#reply`, `page.go:30` — and zero
  `:focus` rules exist anywhere in the stylesheet), Disabled ❌ (no `disabled`/`:disabled` anywhere
  in the HTML, no `EnableWindow`/`WS_DISABLED` anywhere in the four Win32 files).

## Copy & Honesty

- Every player-facing string was enumerated (~45 distinct strings across menu/status/dialog/repair
  text, see subagent transcript); all are short, plain, first-person-from-MIA or neutral-utility in
  register.
- **Inflations**: none found. The strongest claim (`repair_text.go:24`, "예비본으로 바꿔 두었습니다.
  마지막 답장 하나쯤은 빠졌을 수 있습니다.") actively *undersells* — it admits possible data loss
  rather than promising perfection.
- **Dark patterns**: none found. The save-confirmation dialog is a standard three-button
  Yes/No/Cancel with no default-button trap (`main_windows.go:382-394`); the web version's visually
  "primary" save button (`page.go:74`, class `"p"`) doesn't hide or disable Cancel/저장 안 함.
- **Jargon flagged** (4 items, all low-stakes): "MIA 서신 형식 S-07" status-bar code with no
  in-app explanation (`main_windows.go:306`); "인장"(seal)/"서명"(signature) used in their
  cryptographic sense without a first-time explainer in the app itself (`:295,297,302-303`,
  mitigated only in `읽어주세요.txt`, not cross-referenced from the UI); the bare `*` unsaved-title
  marker (`:285`) assumes Notepad-literate players.
- **Label→behavior mismatches**: none found across 9 checked controls (save, exit, zoom×3, dialog
  열기/닫기, web menu actions) — every label does exactly what it says.

## Weight & Friction

- **Page weight (web twin, MEASURED)**: 12,345 bytes total (`pageFilled`) — 3,174 B inline CSS +
  7,343 B inline JS. Zero external requests of any kind (no CDN, no font, no image) —
  `page.go:5`'s own comment states this as a design goal, and it's true.
- **Network requests on first paint**: 2 (`GET /api/letter` then `GET /api/ping`), regardless of
  locked/unlocked state. Recurring: one `GET /api/ping` every 10s for the tab's life
  (`page.go:156`). No other request fires without a user action.
- **Time-to-interactive (native, ESTIMATED)**: **the window is not shown until after the letter is
  fully read and decrypted.** `openWithRepairman` runs disk I/O + (if word-locked) a full *modal,
  blocking* word-prompt dialog with its own message loop, THEN PBKDF2 (up to 5,000,000 iterations
  per the header's stored count) + AES-GCM decrypt + HMAC-stream + zlib inflate + SLH-DSA verify —
  **all of this happens before `pShowWindow`** (`main_windows.go:588-732`, `repairui_windows.go:20-58`).
  On a healthy unlocked letter this is fast (no PBKDF2 needed); on a locked letter the player sees
  *nothing at all* — no window, no splash — until they've already typed the word into a dialog that
  appeared with zero prior visual context.
- **Idle animation count**: 0. No CSS transition/animation/@keyframes anywhere. The one Win32 timer
  (`frontTimerID`, 400ms, `front_windows.go:102`) is a window-manager z-order nudge (steal focus from
  the just-closed game), self-limits to ~2.4s, and is killed the instant the user touches
  input — not a visual animation and not persistent.
- **Automatic modals on a *normal* open**: 0. Up to 1 blocking modal/lock-screen can appear, but
  only conditionally (word-locked letter, or a letter needing auto-repair) — and these are mutually
  exclusive outcomes of one flow, never stacked.

## Accessibility

(Static analysis only — no screen reader, no rendered window available.)

- **Contrast**: 19 pairs checked, 18 PASS, **1 FAIL** — the same `#777`-on-`#f9f9f9` dropdown
  shortcut-hint text identified under Visual (`page.go:22,26`), 4.25:1 against a 4.5:1 floor.
- **Focus order**: Native main window has exactly one focusable control (the edit box) — no Tab
  cycling exists or is needed. Native ask-word dialog correctly uses `IsDialogMessageW`
  (`askword_windows.go:138`) giving a real Tab order: Edit → 열기 → 닫기 → wraps. Web page has no
  `tabindex` anywhere; DOM order is 3 menu buttons then the reply textarea, with modal buttons only
  entering the order when their container's `.on` class is toggled (inferred from CSS `display`
  toggling, not observed).
- **Keyboard reachability**: 9 of 9 checked primary actions (save, quit, zoom×3, dialog open/cancel,
  web menu toggle) are keyboard-reachable through an explicit code path — no mouse-only action
  found on either surface.
- **ARIA**: 0 roles, 0 `aria-*` attributes anywhere in the web page. Two `<nav>` elements exist but
  wrap only modal action buttons, not the primary content; the main editable region (`#page`) is a
  bare `<div>` with no landmark.
- **Skip link**: none. Not critical given the DOM is only 3 buttons before the content, but no
  explicit bypass mechanism exists.

## Known gaps

- No live render was possible (headless environment) — every Visual/Accessibility fact above is
  either a literal CSS value (MEASURED) or read from Win32 drawing calls (INFERRED); nothing here
  was confirmed against an actual rendered window or a real screen reader.
- The repair-flow MessageBoxW's internal keyboard behavior (item under Accessibility §3) is cited
  as "OS-default, not independently verifiable from source."
- `screen-studio/index.html` (a *different* dev tool, not this audited surface) was out of scope.
