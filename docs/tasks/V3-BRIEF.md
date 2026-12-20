# V3 brief — content, features, expansion, languages

Context: v0.2 fixed the core loop. This round makes the game bigger and international.
Owner of the plan: lead developer (furkhangul). Phase A = build (parallel). Phase B = translations. Phase C = replay + release.
Everything is released together as **v0.2.0** (the changelog is extended at the end).

## Product goals

1. **Products:** 62 → at least **150**, in new departments. Fix the progression stall after level 6 (levels up to 12).
2. **Store:** the shop can be **expanded** (buy extension stages from SupplyNet/computer), with new fixtures and a second checkout lane.
3. **Jobs / staff:** hire a **Stocker** (fills shelves from back-room cases), **Cleaner** (cleans spills), **Security guard** (stops shoplifters) besides the existing **Cashier**; each has a daily wage, shows on the phone Staff tab, and works visibly (3D body walking around).
4. **New features:** weekly **promotions** (flyer: pick products to discount, traffic and demand react), **spills** (a dropped product leaves a mess; slipping hurts rating if not cleaned), **shoplifting** (small chance; guard or a camera upgrade prevents it), **bank loan** (borrow, daily interest, repay), **achievements** (about 25, shown in a phone tab, toast on unlock, saved).
5. **UI:** a consistent redesign (see track Lead-UI).
6. **Languages:** English (default), **Turkish**, German, French, Spanish, Italian, Brazilian Portuguese, Russian, Japanese, Simplified Chinese, Korean. A language selector in Settings (default from the OS language, saved). All UI text, product names, news, reviews, objectives, achievements translate.

## New departments (data/products.json; unlock levels 7–12)

Meat & Fish (fridge counter), Deli & Cheese (fridge), Personal care, Baby, Pet, Home & stationery, an international aisle (include Turkish items such as tea, simit, baklava, olives, feta, tahini, lokum), seasonal items, more of the existing categories. Each product: realistic name (English), cost, price, case size, shelf life, season multipliers, popularity, licence level. Keep ids lowercase_with_underscores. Keep prices consistent with the existing economy (margins 20–45 %).

## Conventions every track must follow

- Strings the player sees: `tr("English text")`; the English text is the key. Format strings: `tr("Level %d") % n`. Never build a sentence from pieces; use one string with placeholders. Do not translate ids or save keys.
- Product/news/review/achievement text in data files: keep English in the file; code shows it with `tr(name)`.
- Do not rename files, node names, ids or audio keys that scripts load.
- Tests stay green: `godot --headless --path . -s tests/run_tests.gd`, `-- --autostart --itest`, `-- --autostart --bot --days=7`, `-s tools/validate_assets.gd` (0 errors; register every new asset in `docs/SOURCES.md`).
- Commit small, no AI tool/vendor names, no co-author trailers, do not push, never commit `.import` files.
- Write your report to `docs/review/V3-<track>.md`: what changed, public APIs others must call (exact signatures), numbers, what is not done.

## Tracks (branch, owner, files)

### Codex — `feat/codex-sim` — `scripts/sim`, `scripts/autoload`, `data`, `tests`, `tools/i18n`, `i18n` (new), plus `scripts/game/debug_bot.gd`, `interaction_test.gd`
1. **Products first** (commit within the first hour so others can build on it): extend `data/products.json` to ≥150 products with the departments above; `licence` up to 12; update `data/config.json` unlock levels and `level_revenue` so levels 7–12 are reachable; update starter plan/tests as needed.
2. **Staff and features simulation:** Staff (stocker, cleaner, guard) with wages through `Economy.pay_*` once per day; promotions; spills; shoplifting; loan; achievements (data file `data/achievements.json` + `Achievements` autoload, saved). Provide APIs for Lead (exact signatures in the report) and signals (`spill_spawned`, `theft_attempt`, `achievement_unlocked`, etc.).
3. **Expansion economics:** `data/expansion.json` (stages: price, min level, capacity added: extra slots by shelf type); `Expansion` autoload with `can_buy(stage)`, `buy(stage)`, saved state.
4. **i18n tooling:** `tools/i18n/extract.py` scans `scripts/**/*.gd` for `tr("...")` and `data/*.json` text fields and writes `i18n/template.pot`; `tools/i18n/check.py` reports missing/untranslated entries and placeholder mismatches (`%d`, `%s`, `%.1f`) per language and exits 1 on mismatch; `i18n/<lang>.po` files; register them in `project.godot` under `[internationalization]` — edit only that section.
5. Wrap your own text in `tr()` (reviews, news, events, loss reasons).
6. Tests for everything (new unit tests; the real-click itest extended for staff hire and a promotion).

### Antigravity — `feat/agy-assets` — `assets/**` (not `assets/art/**`), `tools/blender`, `tools/audio`, `CREDITS.md`, `docs/SOURCES.md`
1. **Fonts for all languages:** OFL fonts covering Latin, Cyrillic, Greek, Japanese, Simplified Chinese, Korean (Noto Sans family; subset with fonttools so the repo stays small, target < 25 MB total) in `assets/fonts/` plus `OFL.txt`; write `assets/fonts/README.md` saying which font file serves which language.
2. **Models for the new fixtures** (same conventions as the existing GLBs: `level_*`/`bin_*` empties at board tops, local origin bottom centre, front +Z): meat/fish counter, deli case, wall shelf, end-cap display, a **second checkout counter**, store-extension wall/floor pieces, a security camera, a broom/mop prop for the cleaner, and a **security guard**, **stocker** and **cleaner** character (reuse the cashier rig, 3 uniforms) with the same animations.
3. **Product models:** run the generator for all products in `data/products.json` (Codex commits the ≥150 list early; `git merge feat/codex-sim` when it lands) via `tools/blender/make_products.py` and thumbnails via `render_thumbs.py`; every product needs a GLB, a thumb and an entry in `docs/SOURCES.md`; keep poly budget and file size small.
4. **Sound:** spill/slip, shoplifting alarm, achievement jingle, promotion flyer rustle, extension construction; extra music only if free CC0/CC-BY and listed in SOURCES.
5. Icons (SVG) for new departments, staff, achievements; language buttons use language names (no flags).

### Lead-UI — `feat/lead-ui` (subagent) — `scripts/ui/*`, `scripts/game/objectives.gd`, small hooks in `main.gd`
1. **Redesign:** one consistent visual language across HUD, phone, SupplyNet, price editor, day report, settings, menu (spacing grid, type scale, card style, icon buttons, hover/pressed/focus states for keyboard and gamepad, UI scale option 80–150 %).
2. Phone as a **vertical device** centred on screen with tabs: Today, Stock, Prices, Staff, Promotions, Finance (loan), Achievements, Reviews, News/Weather.
3. SupplyNet: category sidebar, search, sort, "suggested order" button, expansion tab.
4. **Settings → Language** dropdown (11 languages, each in its own language), UI scale, subtitles for speech bubbles; applies live via `TranslationServer.set_locale` and rebuilds open windows. Default from `OS.get_locale_language()`, saved in settings.
5. Wrap **every** player-visible string in `scripts/ui/*` and `objectives.gd` in `tr()`; layouts must survive 40 % longer text (autowrap, minimum sizes) and CJK/Cyrillic glyphs.
6. HUD: staff status, promotions banner, achievement toast, loan reminder.

### Lead-World — `feat/lead-world` (subagent) — `scripts/game/*` except UI/objectives, `scenes`
1. **Expansion in 3D:** `store_builder.gd` builds extension stages from Codex's `Expansion` state (opened wall, extra floor, new fixtures registered, nav mesh re-baked, second checkout lane with its own queue in the customer director).
2. New fixture kinds (meat/fish counter, deli case, wall shelf, end cap) in `Fixture.DEFS` using agy's GLB empties (box fallback if a GLB is missing).
3. **Staff bodies:** stocker (walks from the back room to fixtures and places cases visibly), cleaner (walks to spills and mops), guard (patrols; stops a thief), using agy's characters (fallback: tinted cashier model).
4. Spills (prop at the customer's position on `spill_spawned`), shoplifters (a customer pockets an item and walks out unless the guard/camera stops them), promotions (shelf-edge sale tags, flyer poster, bigger crowds).
5. Wrap player-visible strings in `scripts/game/*` in `tr()` (speech bubbles, prompts, toasts).

## Phase B — translations (after A is merged)
Codex: `tr`, `de`, `fr`, `es`, `it`. Antigravity: `pt_BR`, `ru`, `ja`, `zh_CN`, `ko`. Product names short and natural; placeholders intact; friendly, clear game-UI style. Done when `python3 tools/i18n/check.py` exits 0 for every language.

## Phase C — replay and release
Screens in every language for overflow; playtester replay; media refresh; README/CHANGELOG (TR+EN) updated; release v0.2.0.
