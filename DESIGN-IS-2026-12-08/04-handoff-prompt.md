```
/make-plan Redesign MIA 메모장 (the native Go/Win32 GUI + its browser-mode twin, tools/mia_memo_go/). Current design failed audit at 17/30 with a critical gap in principle #8 (thorough — 4 of 6 required states missing), plus 1/3 scores on #1 innovative, #3 aesthetic, #4 understandable, and #10 as-little-as-possible.

Verdict paragraph (quoted from 03-verdict.md):
> REDESIGN. Total score 17/30 (below the 20-point REFINE threshold), and principle #8 (thorough) scored 0/3 on hard, countable evidence (4 of 6 required states — empty, loading, focus, disabled — are simply absent from both the native and web surfaces), with #1 (innovative), #3 (aesthetic), #4 (understandable), and #10 (as little as possible) all also scoring 1/3. This is not a "polish pass" profile — the bones (useful, honest, long-lasting, unobtrusive) are genuinely good, but the surface has accumulated enough missing states, ungoverned spacing, unexplained jargon, and duplicated wiring that a refine pass would be chasing symptoms one at a time rather than fixing the shared root cause: this tool was built by wiring up each feature independently (one keyboard handler + one menu item + one dialog call per action, repeated per surface) instead of from one small, deliberate interaction/state model.

Why redesign and not refine: total is 7 points under the REFINE bar, and the one 0-score (thoroughness/states) is not a one-line fix — it requires deciding what an empty reply, an in-progress decrypt, a focused control, and a disabled button should each look like, consistently, across both the native Win32 surface and its browser-mode twin. That is a design-system decision the project has never made, not a bug to patch.

Preserve from current design:
- The "notepad left behind by a program" fiction (tab strip + menu bar + status bar chrome) — it is the right metaphor for this artifact and no evidence says otherwise; the problems are in missing states and duplicated wiring, not the concept. File: tools/mia_memo_go/main_windows.go (window chrome), tools/mia_memo_go/page.go (pageHTML chrome).
- Full keyboard reachability — every primary action (save, quit, zoom×3, dialog open/cancel, menu toggle) currently has an explicit keyboard path with zero mouse-only actions (01-evidence.md Accessibility §3). Do not regress this.
- The honest, hedge-rather-than-oversell copy register (repair_text.go, sealed.go constants) — 0 inflations, 0 dark patterns found; keep this tone in any rewritten strings.
- The deliberate color identity between the native Win32 surface and the browser twin (the 4 Win32 COLORREF literals decode to the exact same hex values already used in page.go's CSS) — keep native/web visually identical by construction, just with a tighter, more deliberate palette.

Discard (structural patterns causing the failures):
- The "nothing is shown until the password modal/decrypt finishes" startup sequence for locked or damaged letters — all of openWithRepairman's disk-read + blocking word-dialog + PBKDF2/AES-GCM/SLH-DSA verification currently runs before any window appears. Evidence: tools/mia_memo_go/main_windows.go:588-732, tools/mia_memo_go/repairui_windows.go:20-58. Caused the #8 thorough=0 and contributed to #4 understandable=1.
- The 4-site independent wiring per keyboard shortcut (save: keydown handler + WM_CHAR swallow + menu WM_COMMAND + menu label; same pattern for quit and for each of the 3 zoom actions) and the 3-way split dialog mechanism (msgBox() wrapper, repairBox() wrapper, and one inlined direct MessageBoxW call that bypasses both). Evidence: tools/mia_memo_go/main_windows.go:404-418,452-453,509-518,555-561,638-641. Caused the #10 as-little-as-possible=1.
- The ungoverned spacing/type scale — 14 distinct CSS px values and 19 distinct raw Win32 layout constants with no visible common base unit (values like 7, 18, 22, 26, 160 all coexist with no apparent system). Evidence: 01-evidence.md Visual §1-2. Caused the #3 aesthetic=1.

Top 5 moves from the audit (verbatim):
1. #8 Thorough: Design and implement the 4 missing states (empty, loading, focus, disabled), starting with a visible "열고 있어요…" state during the PBKDF2/decrypt wait so the window isn't blank/absent before a blind password modal. Evidence: tools/mia_memo_go/main_windows.go:588-732, tools/mia_memo_go/repairui_windows.go:20-58.
2. #4 Understandable: Give the locked/damaged-letter flow visible context (title/icon/one line of "why") before the modal appears, and surface the "인장"(seal)/"서명"(signature)/"S-07" jargon with an in-app explainer instead of only in 읽어주세요.txt. Evidence: tools/mia_memo_go/main_windows.go:295,297,302-303,306.
3. #10 As little design as possible: Collapse to one accelerator table and one dialog helper — no more than one wiring site per shortcut, no more than one way to show a modal. Evidence: tools/mia_memo_go/main_windows.go:404-418,509-518,555-561,638-641.
4. #3 Aesthetic: Adopt one spacing base unit (e.g. 4px) and round every page.go CSS value and every Win32 layout constant onto it. Evidence: 01-evidence.md Visual §1.
5. Accessibility detail (feeds #8): fix the one measured contrast failure (#777 on #f9f9f9, 4.25:1, below the 4.5:1 floor) and add a real :focus style — focus is currently stripped (outline:0) and never replaced. Evidence: tools/mia_memo_go/page.go:22,26,30.

Redesign principles in priority order:
1. #8 Thorough — success looks like: every one of the 6 states (empty/loading/error/success/focus/disabled) has a real, considered visual treatment on both the native and web surface, with no silent "nothing happens yet" window.
2. #4 Understandable — success looks like: a first-time player, including one who just finished a frightening story and is not thinking clearly, can tell what the window wants from them and why, with zero unexplained jargon left unexplained in-app.
3. #10 As little design as possible — success looks like: one accelerator/shortcut table, one dialog-presentation function, one focus-steal implementation shared by both windows instead of two independent copies.

Deliverables for the plan:
- New information architecture for the states (what empty/loading/focus/disabled look like, specified once, applied to both main_windows.go and page.go) — not derived from the current ad hoc per-feature styling.
- New primary flow for the locked/damaged-letter case specifically, compared side-by-side to the current "blank window until you've already typed a password" flow.
- States checklist (empty, loading, error, success, focus, disabled) confirmed present on both surfaces before this is considered done.
- Migration path: this is a rebuild of presentation/wiring, not of the underlying letter format or crypto — no migration of player data is needed, but the 7 committed Windows/Linux binaries (tools/memo_builds/ + the two root-level ones) must be rebuilt via tools/mia_memo_build.ps1 and tests/test_memo_release.py re-verified once the Go source changes land.
- Cutover criteria: the redesigned build replaces the current one directly (single executable, no feature flag) once tests/test_memo_release.py, the existing Go test suite, and a manual pass through both the locked and unlocked letter flows all pass.

Anti-patterns to guard against (specific to REDESIGN):
- Porting the current per-feature wiring style (handler + menu item + dialog call, copy-pasted per action) under new visuals — this redesign exists specifically to collapse that duplication, not re-skin it.
- Keeping both the old and new state-handling behind a flag indefinitely — this is a small, single-developer tool; cut over directly once verified.
- Chasing a contemporary UI trend instead of the principles above — principle #7 (long-lasting) scored 3/3 specifically because the current look avoids fashion; do not spend the redesign budget on a visual facelift that would cost that score.
- Treating the Preserve list as optional — keyboard-completeness, the honest copy register, and the native/web color identity must survive this redesign unchanged.
```
