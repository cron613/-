# Scorecard — MIA 메모장 (Go native GUI)

1. Good design is innovative — Score: 1/3
   Evidence: explicit reference design is literal Windows Notepad (see scope); no new interaction
   pattern beyond standard dialog/menu/edit-box conventions (01-evidence.md Structural §1).
   Justification: imitates an existing, decades-old pattern with no structural variation — the
   crypto/repair machinery underneath is novel, but it is invisible at the interaction level.

2. Good design is useful — Score: 3/3
   Evidence: 9/9 primary actions keyboard-reachable with no mouse-only path (01-evidence.md
   Accessibility §3); every label matches its handler exactly, 0 mismatches (Copy & Honesty §5);
   the password gate is a required security step, not a decoy.
   Justification: the primary task (read, reply, save, close) completes in the minimum necessary
   steps on both the locked and unlocked path — no detours, no busywork.

3. Good design is aesthetic — Score: 1/3
   Evidence: 14 distinct CSS spacing values + 19 distinct raw Win32 layout constants with no
   visible common base unit (7, 18, 22, 26, 160 all appear; 01-evidence.md Visual §1); 19
   distinct colors total.
   Justification: the native/web color identity is a genuine strength, but the spacing scale shows
   3+ inconsistencies with no evident system — matches the "3-5 inconsistencies" anchor.

4. Good design makes a product understandable — Score: 1/3
   Evidence: on a word-locked or damaged letter, nothing is shown — no window, no title, no
   context — until the player has already typed into a blind modal (Weight & Friction §3); plus 3
   flagged jargon items ("S-07" status code, "인장"/seal, "서명"/signature used in their
   cryptographic sense with no in-app explainer, Copy & Honesty §4).
   Justification: 2-3+ unclear elements and unexplained jargon present, matching the "jargon
   present" anchor — a first-time, possibly upset player cannot always tell what's happening or why.

5. Good design is unobtrusive — Score: 2/3
   Evidence: 0 idle animation, minimal chrome, content-first layout (01-evidence.md Weight &
   Friction §4); but a 400ms-interval, ~2.4s focus-stealing timer runs unprompted on every open
   (`front_windows.go:98-120`, armed at `main_windows.go:717`).
   Justification: chrome is quiet at rest, but the forced-focus behavior is a real (if brief,
   self-limiting) assertion of control the user didn't ask for — keeps this from a 3.

6. Good design is honest — Score: 3/3
   Evidence: 0 inflations, 0 dark patterns, 0 label→behavior mismatches found across every
   user-facing string and every checked control (01-evidence.md Copy & Honesty, all fields).
   Justification: a clean sweep — the strongest claim in the whole app actively undersells
   (admits possible data loss) rather than oversells.

7. Good design is long-lasting — Score: 3/3
   Evidence: zero CSS trend markers (no gradients, no skeuomorphism, no glassmorphism) and a
   deliberate, decades-stable reference point (Notepad chrome) chosen for fictional fit, not fashion
   (00-scope.md; Visual evidence shows plain flat colors only).
   Justification: the look is boring by design and tied to an enduring OS convention rather than a
   trend cycle, so it will not read as "a specific year's" design.

8. Good design is thorough down to the last detail — Score: 0/3
   Evidence: of the 6 required states, only 2 are present — Error ✅, Success ✅, Empty ❌, Loading
   ❌ (a `busy` flag exists with zero visual representation), Focus ❌ (`outline:0`, zero `:focus`
   rules anywhere), Disabled ❌ (no disabled state exists at all) (01-evidence.md Visual §5).
   Justification: 4 of 6 states missing matches the anchor's own "0: 4+ states missing" rule exactly
   — this is the single lowest-scoring, best-evidenced finding in the audit.

9. Good design is environmentally friendly — Score: 2/3
   Evidence: 7,343 B inline JS / 12,345 B total page, well under 100KB; 0 idle animation (motion
   already fully gated, nothing to respect `prefers-reduced-motion` for); no dark-mode theme exists
   at all — colors are hardcoded light-only throughout (01-evidence.md Visual, Weight & Friction).
   Justification: comfortably under the 500KB/no-constant-motion bar for a 2, but "dark mode
   honored" fails outright (there is no dark mode), which blocks a 3.

10. Good design is as little design as possible — Score: 1/3
    Evidence: 5 concretely removable/duplicated items — dead `pickProc` (never called), dead
    write-only `m.saved` field, two parallel dialog-wrapper functions (`msgBox`/`repairBox`) plus a
    third inlined direct `MessageBoxW` call that bypasses both, and per-window-duplicated
    bring-to-front wiring (01-evidence.md Structural §3-4).
    Justification: 5 distinct redundant/dead elements matches the "3-5 removable elements" anchor —
    a small (15-control) tool shouldn't need two ways to show a dialog or four wiring sites per
    shortcut.

**Total: 17/30**
