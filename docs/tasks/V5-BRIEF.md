# V5 brief: simple, friendly features and first-time tips

Goal: make the game easier to learn and nicer to play. **Every feature must be simple**: one clear idea, no new menus
that need explaining, nothing that adds a spreadsheet. If a feature needs a paragraph to explain, cut it down.

Rules that apply to every track:
- Read `AGENTS.md` and `docs/TECH.md` first. Stay inside your owned folders.
- **Headless only.** Never start the game with a window. Always use `godot --headless ...`. Do not take screenshots.
- Every new player-facing English string goes through `tr()` and must be translated into all 10 languages
  (`python3 tools/i18n/extract.py --sync`, fill `i18n/*.po`, then `python3 tools/i18n/check.py` must report 0 missing).
- Verify before you claim: `--import` (0 SCRIPT ERROR), `tests/run_tests.gd`, `--itest`, `--wtest`,
  `--bot --days=7` (7 reports), `tools/validate_assets.gd`. Add tests for what you build.
- No AI vendor or model names in code, docs, commits or credits. No co-author trailers. Conventional Commits, small commits.
- Stop only processes you started. Do not touch `~/Desktop`; your work folder is the worktree you were given.
- When done, write `docs/review/V5-<track>.md`: what was added, how it was verified, what was not verified.

## Track A: Codex (sim and data)
Owns `scripts/sim/**`, `scripts/autoload/**`, `data/**`, `tests/**`. Expose each feature as a small, documented API the UI can call, with signals where useful. All state is saved and loaded with the game.

1. **Daily highlights:** after closing, `Sim.daily_highlights()` returns best seller, busiest hour, biggest basket, happiest and angriest customer reviews, and the day's profit change versus yesterday.
2. **Daily challenges:** 3 small goals per day (for example serve 25 customers, finish the day with nothing out of stock, restock 4 products, keep the queue under 3 people). Each pays a small cash reward. Seeded by the day so they are fair and repeatable. Streak counter.
3. **Low-stock alerts:** `Sim.low_stock()` lists products that are nearly out on the shelf but still in the back room or ordered, sorted by how many sales are being lost.
4. **Reorder yesterday:** one call that rebuilds yesterday's order.
5. **Suggested price:** `Pricing.suggest(product_id)` returns a fair price (market price plus a small margin, rounded to .x9). The player can always ignore it.
6. **Wish list:** customers sometimes ask for something the store does not sell. Keep a tally of the top requests, shown on the phone as a short list. Unlocking a requested product gives a small loyalty bump.

## Track B: lead UI (scripts/game, scripts/ui)
Owns `scripts/game/**`, `scripts/ui/**`, `scenes/**`.

1. **First-time tips (the main task).** A `Hints` system: the first time the player does something, a small tip card appears
   (icon, one or two short sentences, auto-hides, "Got it"). Triggered by game signals, never by timers alone.
   About 20 tips, for example: first case picked up, first shelf stocked, first price change, first order placed,
   first customer at the till, first scan, first payment, first change given, first spill, first expiry, first hire,
   first level-up, first loan, first holiday, first rainy day, first day end, first low-stock alert, first challenge done.
   Never more than one card at a time, queue the rest. Saved per player; Settings has **Tips on/off** and **Replay all tips**.
   Tips never appear while a window is open or the player is mid-payment.
2. **Key hint bar:** a slim bar at the bottom showing what the buttons do for what you are looking at ("E Pick up case", "Right-click Take back").
3. **HUD cleanup:** quieter top-left status, clearer money and time, nothing overlapping at 1280x720 and 1920x1080, all 11 languages.
4. **Show Track A's features** once they land (merge `feat/v5-codex` when told): highlights on the end-of-day report, a Challenges card on the Today tab, low-stock alerts, a "Suggest price" button, "Reorder yesterday" button, the wish list.
5. Keep every screen readable with the existing layout checker (`--layout`).

## Track C: agy (assets, fonts, sounds)
Owns `assets/**` except `assets/art/**`, `tools/blender/**`, `tools/audio/**`, `CREDITS.md`.

1. **UI icon pack:** one consistent set of 64x64 icons (PNG, transparent): phone apps, tip card, challenges, alert, wish list, highlights, and the 25 achievements (`data/achievements.json`). Put them in `assets/ui/icons/` with a manifest `assets/ui/icons/icons.json` mapping names to files.
2. **Chinese font:** replace the subset NotoSansSC with a build that has the missing characters (at least 莓, 橄榄, 鳕 and common food words). Keep the download size in check. Credit it.
3. **Sounds:** tip pop, challenge complete, small cash reward, alert ping, in `assets/audio/ui/`, short and quiet.
4. **Decoration props:** 6 simple props for decoration mode (potted plant, welcome mat, wall clock, small poster set, basket stack, bench). Low-poly, PBR textures, GLB with embedded textures (`gltf/embedded_image_handling=2`, and delete any extracted sidecar PNGs).
5. Every external file is credited with licence and link in `CREDITS.md`.
