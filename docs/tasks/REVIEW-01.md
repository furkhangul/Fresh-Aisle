# REVIEW-01 — Critical review of Fresh Aisle v0.1.0 (round 1 of 4)

The game is playable end to end. The goal now is to make it **excellent**: a supermarket sim that could stand next to the best of the genre on Steam (Supermarket Simulator, Supermarket Together, Grocery Store Simulator, Two Point / Planet Coaster–level polish for UI and feel). Be harsh. Praise nothing that is merely "fine".

## The process
1. **Round 1 — review (this task).** Three reviewers work in parallel, each from their own angle. **Do not change game code or assets in this round.** Only write your review file (and scratch scripts/screenshots outside the repo or under `docs/review/media/<you>/`).
2. Round 2 — debate: each reviewer reads the other two reviews and answers them (agree / disagree / why / priority).
3. Round 3 — fixes, split by ownership (AGENTS.md).
4. Round 4 — the playtester plays again and checks.

## How to play / observe the game (Godot 4.8 at `godot`)
Run `godot --headless --path . --import` once in your worktree first (takes a few minutes the first time).

| What | Command |
|---|---|
| Unit tests | `godot --headless --path . -s tests/run_tests.gd` |
| Interaction test (real player code paths) | `godot --headless --path . -- --autostart --itest` |
| Bot plays N days (prints hourly + day reports) | `godot --headless --path . -- --autostart --bot --days=N` |
| 16 screenshots (windowed, needs GPU) | `godot --path . --resolution 1920x1080 -- --autostart --shots=/abs/dir` |
| Camera shots → video | `godot --path . --write-movie /abs/out.avi --fixed-fps 30 --resolution 1920x1080 -- --autostart --cine=timelapse` (also `store`, `checkout`, `stocking`) |
| Full year headless sim | `tests/sim_year.gd` (see file header) |

You may write your own throwaway GDScript drivers (e.g. a script that walks the player, presses inputs, opens every window, screenshots each step) under a scratch folder outside the repo, and run them with `-s` or by adding a temporary node — just don't commit them. Read the code (`scripts/`, `data/`, `docs/GDD.md`, `docs/TECH.md`) to understand intended behaviour.

## What every review must contain
Write **`docs/review/R1-<you>.md`** with:
1. **Verdict** — one paragraph: would a Steam player refund this after 2 hours? Why?
2. **Findings** — a numbered list. Each item: `[P0|P1|P2] area — problem — evidence (command output, screenshot path, file:line) — proposed fix — owner (lead/codex/agy)`.
   - P0 = breaks the game or makes it look amateur in the first 10 minutes. P1 = clearly hurts fun/retention. P2 = polish.
3. **Top 5** — the five changes that would improve the game most, in order.
4. **Ideas** — features or moments that would make players love it and talk about it (keep them buildable by AI agents with free assets).

Evidence over opinion: every P0/P1 needs proof you saw it (numbers, screenshots, logs, code lines).

## Your angle
- **Playtester:** first-time player experience, minute by minute. Tutorial clarity, controls, feel (movement, interaction, camera), feedback (sounds, UI responses), difficulty curve over the first 3–7 days, boredom points, confusing moments, bugs, visual bugs (clipping, floating objects, z-fighting, text overlap), UI readability at 1080p.
- **Codex:** systems and balance. Run multi-day bot sims (3, 7, 14 days) and the year sim; analyse money curve, level-up pace, demand, price response, lost sales, reviews, difficulty, exploits (e.g. extreme prices), save/load robustness, performance (frame time with 14 customers), code smells and latent bugs across `scripts/`.
- **Antigravity:** look and sound. Lighting, materials, colour palette, model quality and scale, product variety on shelves, character look/animation, store layout realism, exterior, post-processing (SSAO/SSR/glow/tonemap/AA), UI visual design, audio mix and missing sounds. Compare against genre leaders; be specific about what to make and how (Blender scripts, free CC0 sources).

## Rules
- Use subagents / parallel workers freely to cover more ground.
- Commit only `docs/review/R1-<you>.md` (+ optional `docs/review/media/<you>/*.jpg`, max ~15 images, ≤ 400 KB each) on your branch. Conventional commit, no co-author trailers.
- Do not mention AI vendor or model names in committed files; sign as `Playtester`, `Codex`, or `Antigravity`.
