# REVIEW-02 — Round 2: debate

Round 1 produced three independent reviews of v0.1.0:

- `docs/review/R1-playtester.md` — a first-time player's run (30 findings, 4 P0)
- `docs/review/R1-codex.md` — systems, economy, balance, robustness (30 findings, 6 P0)
- `docs/review/R1-agy.md` — look, lighting, models, UI, sound (31 findings, 11 P0)

Round 2 is the debate. **Read all three in full** (and the screenshots they cite under
`docs/review/media/`), then write `docs/review/R2-<you>.md` (`playtester`, `codex` or `agy`).
Verify claims against the code before you agree or disagree — quote `file:line`.

## What to write

1. **Duplicates** — findings that are the same bug seen from different angles
   (e.g. the till / payment panel / UI corner problems). Merge them into one item with one root cause.
2. **Disagreements** — every finding from the *other* reviews you think is wrong, overrated,
   underrated, or has a bad proposed fix. Say why, with evidence. Be blunt.
3. **Conflicts between proposals** — where two fixes pull in opposite directions
   (e.g. "less clicking, slower day 1" vs "no free starter stock, harder economy";
   "more customers/bubbles" vs "less noise"). Propose the resolution.
4. **Your v0.2 Top 12** — the twelve changes that would most improve the game, ranked,
   across ALL areas (not only yours). One line each: what, why, owner.
5. **What you will fix in round 3** — the items you own (see AGENTS.md ownership; Lead owns
   `scenes/`, `scripts/game`, `scripts/ui`, `project.godot`). For each: the concrete approach
   and how you will prove it works (test, screenshot, measured number).
6. **Cut list** — things from the reviews that should NOT be done for v0.2 and why.

Keep it under ~250 lines. Tables are welcome.

## Rules

- No code changes in round 2. Only the R2 file (and optional images under `docs/review/media/<you>/`).
- Use subagents if you have them: e.g. one to verify Codex's claims, one to verify the visual claims,
  one to check the playtester's till findings in code.
- No AI vendor or model names in anything you commit. Sign as Playtester / Codex / Antigravity.
- Commit on your review branch with message `docs(review): R2 <you> debate`.
