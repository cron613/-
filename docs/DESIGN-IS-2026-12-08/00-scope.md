# Scope — MIA 메모장 (Go native GUI)

**Audited**: `tools/mia_memo_go/` — the standalone Windows GUI (`main_windows.go`, `askword_windows.go`,
`front_windows.go`, `repairui_windows.go`), its browser-mode twin (`page.go`/`web.go`), and the
plain-text player-facing copy that ships with it (`읽어주세요.txt`, `repair_text.go`).

No running instance is available in this environment (headless Linux-container-style session, no
Windows display). Visual facts are read from source (Win32 drawing calls, color literals, font
creation, layout constants) and marked INFERRED rather than measured from a live screenshot.

**Primary user**: a player — often non-technical, on a shared/locked-down school or festival
computer — who just quit the game (MIA, a horror visual novel) after an ending. The game closes,
then this program opens a window showing a letter ("언니에게.mia") the game wrote. The player may
also drag a `.mia` file onto the `.exe` later to reopen it, or double-click a corrupted one to run
the bundled repair flow.

**Primary task**: read the letter, optionally type a reply below a fixed "답장은 이 줄 아래에
쓰면 전해집니다." marker, save (Ctrl+S), close. A secondary task is the self-repair flow
(`MIA 수리기사`) when the file is damaged.

**Constraints**:
- Go standard library + raw `golang.org/x/sys`-free Win32 syscalls only — no GUI framework, no
  `fmt`, no `encoding/json` (project principle: "가볍게").
  "설치할 것 없음" / "실행 파일 가볍게" — a diagnostic tool, not a showcase app.
- Must still run on Windows 7/8 if rebuilt with an older Go toolchain (per `docs/편지.md`); the
  default build targets Windows 10+.
- Visual tone must not clash with the game's quiet, slightly unsettling register, but the tool
  itself must be legible and unambiguous — this is the thing a frightened or upset player opens
  right after finishing a horror story.
- A browser-mode twin (same look, served as static HTML/CSS/JS in `page.go`) must stay visually
  identical in spirit for Linux/headless fallback.

**Reference design**: Windows Notepad — the window is deliberately styled to *look like* a
notepad window (tab bar, menu bar, status bar), because the fiction is "a program left a text file
and someone is reading it with a notepad." Departures from literal Notepad are evaluated against
that fiction, not against modern note-app conventions.

**Art request (separate deliverable, not part of this audit)**: the user also asked for images
the game might need. Since no image-generation tool is available in this session, that will be
delivered as an art-direction brief (scene list + mood/composition/palette notes, suitable for
handing to an illustrator or an image-generation model) rather than rendered images. Tracked
separately from this Rams audit; see the end of this session's work for that document.
