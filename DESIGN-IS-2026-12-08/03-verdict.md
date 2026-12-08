# Verdict — MIA 메모장 (Go native GUI)

**REDESIGN.** Total score 17/30 (below the 20-point REFINE threshold), and principle #8
(thorough) scored 0/3 on hard, countable evidence (4 of 6 required states — empty, loading,
focus, disabled — are simply absent from both the native and web surfaces), with #1 (innovative),
#3 (aesthetic), #4 (understandable), and #10 (as little as possible) all also scoring 1/3. This is
not a "polish pass" profile — the bones (useful, honest, long-lasting, unobtrusive) are genuinely
good, but the surface has accumulated enough missing states, ungoverned spacing, unexplained
jargon, and duplicated wiring that a refine pass would be chasing symptoms one at a time rather
than fixing the shared root cause: **this tool was built by wiring up each feature independently
(one keyboard handler + one menu item + one dialog call per action, repeated per surface) instead
of from one small, deliberate interaction/state model.**

## Why redesign and not refine

Total is 7 points under the REFINE bar, and the one 0-score (thoroughness/states) is not a
one-line fix — it requires deciding what an empty reply, an in-progress decrypt, a focused
control, and a disabled button should each *look like*, consistently, across both the native
Win32 surface and its browser-mode twin. That's a small design-system decision the project has
never made, not a bug to patch.

## Top 5 highest-leverage moves

1. **#8 Thorough** — Design and implement the 4 missing states (empty, loading, focus, disabled),
   starting with the most consequential one: a visible "열고 있어요…" state during the
   PBKDF2/decrypt wait, so the window isn't simply blank/absent before a blind password modal.
   Evidence: 01-evidence.md Visual §5; Weight & Friction §3 (`main_windows.go:588-732`,
   `repairui_windows.go:20-58`).

2. **#4 Understandable** — Give the locked/damaged-letter flow visible context *before* the modal
   appears (a title, an icon, one line of "why"), and drop or explain the two cryptographic-jargon
   terms ("인장"/seal, "서명"/signature) and the bare "S-07" status code directly in the UI instead
   of only in `읽어주세요.txt`. Evidence: 01-evidence.md Copy & Honesty §4; Weight & Friction §3.

3. **#10 As little design as possible** — Collapse to one accelerator table (not 4 independent
   wiring sites per shortcut) and one dialog helper (not `msgBox` + `repairBox` + a bypassing
   direct call). Evidence: 01-evidence.md Structural §3 (`main_windows.go:404-418,509-518,
   555-561,638-641`).

4. **#3 Aesthetic** — Adopt one spacing base unit and round every CSS/Win32 layout constant onto
   it; the current scale has no visible system (7, 18, 22, 26, 160 all coexist).
   Evidence: 01-evidence.md Visual §1.

5. **Accessibility detail (feeds #8)** — Fix the one measured contrast failure (`#777` on
   `#f9f9f9`, 4.25:1) and add a real `:focus` style — right now focus is explicitly stripped
   (`outline:0`) and never replaced. Evidence: 01-evidence.md Visual §4-5, Accessibility §1
   (`page.go:22,26,30`).
