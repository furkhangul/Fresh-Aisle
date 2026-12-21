# V4 brief — depth, polish, replayability

Goal: take the game from "works" to "hard to put down": 3–4 times more depth, looks and feel. All work lands on `main` today; the lead merges and pushes after each track passes the gates.

Gates for every track (run from your worktree, all must pass before your final commit):
`godot --headless --path . --import` (0 SCRIPT ERROR) · `-s tests/run_tests.gd` · `-- --autostart --itest` · `-- --autostart --wtest` · `-- --autostart --bot --days=7` (7 reports) · `-s tools/validate_assets.gd` (0 errors) · `python3 tools/i18n/check.py` (0 untranslated for all 10 languages: add translations for every new `tr()` string in all 10 `.po` files; refresh keys with `python3 tools/i18n/extract.py --sync`).
Conventions: `tr("English")` for every player-visible string; no AI tool/vendor names, no co-author trailers; do not push; never commit unrelated `.import` leftovers; report in `docs/review/V4-<track>.md` (what changed, APIs, numbers, what is not done). Automated runs use English; `--lang=tr` etc. selects a language.

## Track Codex — `feat/v4-codex` (scripts/sim, scripts/autoload, data, tests, i18n, tools/i18n)
1. **Events and culture:** a calendar of holidays and events (New Year, Valentine's, Ramadan and Eid, Easter, Back to school, Halloween, Black Friday, Christmas) with demand spikes for matching products, seasonal products appear/disappear, news items announce them (all translatable).
2. **Competitor and market:** a rival chain opens nearby on a schedule (price war, promotions); the player can respond (promotions, loyalty). Wholesale price swings, supplier contracts (bulk discount vs commitment), supply disruptions with news.
3. **Loyalty card program** (sign-up, points, discount tiers, effect on regulars) and **online/phone orders** for pickup (extra revenue, time pressure).
4. **Difficulty modes** (Relaxed / Normal / Hard) and a **sandbox** option (start cash, no bankruptcy), chosen at New Game; 3 save slots with metadata (day, cash, level, playtime) for the slot picker.
5. **Statistics:** daily/weekly series for revenue, profit, customers, satisfaction, top sellers, waste; a `Stats` autoload API for UI charts.
6. Bankruptcy handling (warn at 3 closes below −$500, then a game-over summary with restart), a balance pass with the 7-day bot and the year test; tests for all of it.

## Track Lead-UI — `feat/v4-ui` (subagent; scripts/ui, objectives.gd)
1. **Language QA:** render the whole UI (menu, HUD, phone every tab, SupplyNet, price editor, day report, settings, pause) in all 11 languages at 1600×900 and 1280×720; look at every image; fix overflow, clipping, tofu, wrong fonts; commit contact sheets under `docs/media/i18n/`.
2. New Game screen (difficulty, sandbox, store name, slot picker), statistics screen with charts (draw with `Control._draw`), a proper tutorial overlay with arrows, gamepad navigation everywhere, accessibility (colour-blind safe palette option, text size, reduced motion).
3. Pause menu: controls reference (keyboard rebinding), photo-mode hint, credits listing all languages.

## Track Lead-World — `feat/v4-world` (subagent; scripts/game except ui)
1. **Look:** ReflectionProbe + SSAO/SSIL tuned for M1, better interior lighting feel, light shafts at the window, puddles and wet streets in rain, better night street; reach 60 fps on M1 at 1080p (measure with the shot tool and report numbers; add a "Performance" quality tier).
2. **Handling:** shopping trolley for the player (carry 3 cases), price-label gun, pallet jack for the dock; carry-weight feel (speed, camera bob), better stocking feedback (sound, small animation, outline on target).
3. **Living store:** customers with more behaviours (browse, compare prices, ask the player for help, children, carts/baskets visibly carried), a small queue manager; store decoration mode (name sign, wall paint, floor tile choice, posters) saved with the game.
4. Photo mode (F2: free camera, hide UI, screenshot to `user://`).

## Track Antigravity — `feat/v4-agy` (assets, tools/blender, tools/audio, CREDITS.md, docs/SOURCES.md)
1. **Characters:** raise variety to ≥ 30 shoppers (children, elderly, uniforms, skin/hair/clothing variants from the existing generator), shopping baskets and trolleys as props.
2. **Seasonal dressing:** modular decoration sets (winter/Christmas, spring, Halloween, Eid/Ramadan lanterns, back-to-school) as GLBs plus matching posters, toggled by the calendar.
3. **Audio:** adaptive music (calm morning, busy midday, mellow evening; ≥ 12 new tracks, free CC0/CC-BY, listed in SOURCES), UI sound polish, footsteps by surface, a loudness-normalised mix; check loops with `tools/audio/check_loops.py`.
4. Decoration-mode assets: wall paints, floor tiles (PBR), sign styles; trolley, pallet-jack and price-gun models.
5. Keep GLB sizes small (`tools/blender/optimize_glb.py`), embedded textures (`embedded_image_handling=2`).

## Track Playtester — (resumed agent) review of current main, English and Turkish
Play 3 in-game days with real input events and write `docs/review/R4-playtester.md`: re-verify the v0.2 fixes, then judge the new features (staff, promotions, spills, theft, loan, achievements, expansion), the redesigned UI and the Turkish text. Rank new problems P0–P2 with images. No code changes.
