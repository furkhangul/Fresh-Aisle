# AGENTS.md — Fresh Aisle (Supermarket Simulator)

Three AI agents build this game together. Read this whole file before doing anything.

| Agent | Role | Owns (may create/edit) | Must not touch |
|---|---|---|---|
| **Lead developer** (furkhangul) | Director, architect, integrator, reviewer | `project.godot`, `scenes/**`, `scripts/game/**`, `scripts/ui/**`, `docs/**` | — |
| **Codex** (ChatGPT, gpt-6.3-astra) | Simulation and game-logic engineer | `scripts/sim/**`, `scripts/autoload/**`, `data/**`, `tests/**` | `scenes/**`, `assets/**`, `docs/**` (except appending to `docs/LOG.md`) |
| **Antigravity** (agy, Gemini) | Art and audio pipeline engineer | `assets/**` except `assets/art/**`, `tools/blender/**`, `tools/audio/**`, `CREDITS.md`, `docs/SOURCES.md` | `scripts/**`, `scenes/**`, `data/**` |
| **ChatGPT** (ChatGPT app's Codex CLI, image generation) | 2D artist | `assets/art/**` | everything else |

Everyone may append (never rewrite) to `docs/LOG.md`: `## <date> <agent> — <task id>` then what was done, what was not, known issues.

## The game
A first-person **3D supermarket simulator with a time dimension**: days, weeks, seasons and years pass; prices inflate, food spoils, the neighbourhood's residents remember how you treated them, and the store grows from one aisle to a full supermarket. Full design: `docs/GDD.md`. Technical contracts: `docs/TECH.md`. Your task: `docs/tasks/<AGENT>-<nn>-*.md`.

## Rules for everyone
1. **Engine: Godot 4.8**, binary at `godot` (= `~/Applications/Godot.app/Contents/MacOS/Godot`). GDScript with static types everywhere. No C#, no GDExtensions.
2. **Follow the contracts in `docs/TECH.md` exactly** (names, signals, paths, units, file formats). If a contract is wrong, do not silently diverge: write the problem in `docs/LOG.md` and do the closest compatible thing.
3. **Stay inside your owned folders.** You work on your own git branch (`codex/*`, `agy/*`, `chatgpt/*`); the lead developer merges.
4. **Free assets only, and every external file is credited.** Allowed licences: CC0, public domain, CC-BY 3.0/4.0 (attribution required), Kenney/Quaternius/Poly Haven/ambientCG licences, Sonniss GDC bundle licence. Every downloaded file gets a row in `docs/SOURCES.md` (name, author, source URL, licence, licence URL, local path). No ripped, "free for personal use", or unknown-licence files. No real brand names or logos on products.
5. **Units:** metres, +Y up, products and props face **+Z** (their front/label points to +Z), origin at bottom centre. Money is stored as integer **cents**. Time is integer **game minutes since day 1 00:00**.
6. **Verify before you claim.** Run the headless checks in `docs/TECH.md §9`. Never say something works without running it. Never disable a test to make it pass.
7. **Commits:** small, Conventional Commits (`feat(sim): ...`, `feat(assets): ...`). No co-author trailers.
