# v0.2 backlog — decisions after the round 2 debate

Sources: `R1-*.md`, `R2-*.md`. IDs: P = Playtester, C = Codex, A = Antigravity.
This file is the single work list for round 3 (fixes). Each item has exactly one owner branch.

## Rulings on the disagreements

| Topic | Ruling |
|---|---|
| Day-1 payday vs gentle start (P6, C8) | Keep the payday flavour but **smooth the first two hours** (arrivals ramp from 08:00 to 10:00) and remove the 1.35× traffic boost on day 1 only. Basket size unchanged. |
| Auto-card / one-click card | **No auto-pay.** Card stays "type the total", but the keypad shows the total and Enter/OK is one key away; add **hold-and-sweep scanning** on the belt. |
| Starter stock (P9, C7) | ~1.5 days of cover per product, allocated by product across facings, never above the fixture's packing limit, plus **4–6 cases on the pallet** that fit on the dock. |
| Refusal rate at market price (P19 vs C) | Codex's point stands: measure eligible attempts first. Target after the fix: **≤ 12 % of eligible picks refused at market price** (measured on 3 seeds). |
| ".99" button (P20) | Rounds to the **nearest** .99 (never more than ±$0.50 away). |
| Delivery time / opening switch | No 06:00 delivery and no manual open switch in v0.2. Instead: the store **opens at 08:00 but the first customers arrive from ~08:20** (ramp above), and the pallet is reachable. |
| Visual P0s (A1, A3, A4) | Real but not refund-level: P1/P2. They are done in round 3 by Antigravity anyway. |
| GI / SSR / full DSP / soundtrack replacement / new XP system / rival / insolvency | **Cut for v0.2** (all three cut lists agree). |
| Weather sync | Lead already polls `Weather.today()` in `DayNight` (no new signal needed). |

## Already fixed by Lead before round 3 (on main)

- Payment window, phone and SupplyNet on screen (`set_anchors_and_offsets_preset`), Esc leaves the till from the payment window too; sale resumes on re-entry.
- Till camera frames the belt; station collider is ray-only; the player steps out on exit (no trap).
- A customer left at the pay point with nobody at the till runs out of patience (no more blocked closing).
- Invisible kerb/street-end walls + fall safety net; WorldEnvironment named (quality presets work); weather visuals follow load/new game.
- Ambience fades only when the target changes (was 60–120 tweens/s); all ambience silenced at the main menu.
- Fixture slot levels match the GLB `level_*`/`bin_*` empties; shelf-edge price tags readable in front of the rail.

## Round 3 assignments

### Codex — branch `fix/codex` (sim, autoloads, data, tests + the files listed)
Extra files granted for this round: `scripts/game/money.gd`, `scripts/game/sale_book.gd`, `scripts/game/debug_bot.gd`, `scripts/game/interaction_test.gd`.

1. **Save integrity (C4–6):** validate before applying; keep a verified backup slot (atomic replace); never overwrite an unreadable save; expose `SaveGame.validate(slot) -> Dictionary {ok, error}` for Lead. Active visits saved with enough data that Lead can respawn bodies (`Population.active_visits_for_restore()`), or released cleanly.
2. **Sleep and time (C10–11):** sleeping after midnight wakes at the nearest 07:00; Sunday sleep allowed after close.
3. **Money (C9–11, P23/25):** `Money.parse` accepts `1,59` / `1.59`, rejects ambiguous input with an error; cashier wage charged once per worked day (no $0 by dismissing before 06:00); change errors tracked separately from profit (no hidden cash).
4. **Day-1 ramp (C8):** see ruling; keep visit IDs and determinism.
5. **Starter stock + packing (C7, C24, P9):** shared packing helper (`Inventory.slot_capacity(sid, pid)`), starter allocation function `Inventory.starter_plan(fixture_slots) -> Array` that Lead calls from `main.gd`.
6. **Loss accounting + demand (C12–14, P19):** per-visit / per-product breakdown; refusals measured on eligible picks; reviews consistent with score; regulars can return after a price fix.
7. **Perishables (C15–16):** returns keep their expiry; expired units can be disposed (API `Inventory.dispose_expired(sid) -> int`); baguettes 3-day life.
8. **Bot + itest (C28, P30):** `--bot --days=N` runs N days (acknowledges the paused report) and prints N reports; itest adds a **real-click checkout** (InputEvents through the viewport, no direct `_scan`/`complete_payment` calls) plus Esc / re-entry / walk-away checks.
9. Tests for all of the above; all existing tests stay green.

### Antigravity — branch `fix/agy` (assets, tools/blender, tools/audio, CREDITS.md, docs/SOURCES.md)
Exactly the round-3 table in `R2-agy.md` §5, with these limits:
- Do **not** replace the HDRIs (only strip warnings if trivial) and do **not** change any file path or node name that scripts load (`level_*`, `bin_*`, GLB names, audio names in manifest).
- Backface culling: keep double-sided on glass, leaves, labels and thin planes.
- After every batch: `godot --headless --path . --import` with zero new errors, and `godot --headless --path . -s tools/validate_assets.gd` must end at **0 errors**.
- Priority order: fridge glass → cashier/character fixes → fonts/icons/thumbs → audio (hum, card_approved, chime) → props/street → dedupe/culling.

### Lead — branches `fix/lead-ux`, `fix/lead-world`, and main
- **lead-ux** (`scripts/ui/*`, new `scripts/game/objectives.gd`): objectives checklist + correct first hint (P7–8), next-unlock progress on HUD/phone (P21), Poppins via UIKit (A19), HUD hint backdrop + checkbox contrast (P16/18), Settings saved on Esc (P18), single menu logo (P29), day report cash bridge (P23), ".99" ruling, dispose-expired action in the phone/trash UI.
- **lead-world** (`checkout.gd`, `customer.gd`, `customer_director.gd`, `store_state.gd`, `day_night.gd`, `store_builder.gd`, `fixture.gd`): hold-and-sweep scan, remove the duplicate display pole and derive belt height (A15), queue points inside the store + unstick replan (P24/C23), speech bubbles: distance cull 8 m, max 3, full short names (P15/A17), dock reservation/overflow (P11/C18), work lights until the player sleeps (P28), store sign emission and fridge light (A13/A12), preload/stagger customer bodies (C22), FXAA off when MSAA is on.
- **main** (Lead): save/continue/new-game session reset and respawn of saved visits (C4–6, with Codex API), starter stock placement using Codex's plan, integration, merges, full test pass, media and release.

## Definition of done for v0.2

- `run_tests` green, `--itest` green including the real-click checkout, `--bot --days=7` prints 7 reports.
- `validate_assets.gd` 0 errors.
- Playtester replay (R2-playtester §5 table) passes for items 1–3, 5, 7, 12 and improves on 4, 6, 8–11.
