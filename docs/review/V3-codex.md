# V3 Phase A · Simulation handoff

Merge `feat/codex-sim`. The catalogue-only commit is `0020b55`. It contains the product list, matching shopper weights and progression thresholds. All 62 existing records are unchanged. There are 96 additions, 16 per level from 7 through 12, for **158 products**. The original starter range and plan still apply.

## Connecting the scene and phone

Use the typed properties below, including in scene `_ready()`. The existing Sim autoload creates each service once. After startup the same instances are available by absolute node path. The brief restricts project settings edits to `[internationalization]`, so there are no new bare GDScript globals. Registering duplicate autoloads would double the signal handlers.

| Typed access | Node path after deferred startup | Script class |
|---|---|---|
| `Sim.staff` | `/root/Staff` | `StaffSystem` |
| `Sim.incidents` | `/root/Incidents` | `IncidentSystem` |
| `Sim.bank` | `/root/Loan` | `BankSystem` |
| `Sim.promotions` | `/root/Promotions` | `PromotionSystem` |
| `Sim.expansion` | `/root/Expansion` | `ExpansionSystem` |
| `Sim.achievements` | `/root/Achievements` | `AchievementSystem` |

Money is integer cents. Positions are world-space metres. SaveGame validates all six services before applying a snapshot and restores them before scene providers. A legacy v1 empty `systems.SaveGame` resets all six. New game and load do not replay purchase, hire or unlock signals. Read current state to rebuild visuals. Keep role, department, product, loss and achievement IDs untranslated.

## Catalogue and progression

| Level | Lifetime sales | New departments |
|---|---:|---|
| 7 | $22,500 | `meat_fish` |
| 8 | $28,000 | `deli_cheese` |
| 9 | $34,000 | `personal_care`, `baby` |
| 10 | $40,500 | `pet`, `home_stationery` |
| 11 | $47,500 | `international` |
| 12 | $55,000 | `seasonal` |

Use `tr(Catalog.get_product(id).name)` for display. Both counters take `fridge` stock. Use the exact category IDs above when filtering or assigning fixture preferences. New gross margins range from 24.0% to 30.2%. The 20-level ladder remains compatible with existing saves. Product unlocks end at 12.

## Staff

```gdscript
Sim.staff.world_driven: bool
Sim.staff.wage(role: String) -> int
Sim.staff.is_hired(role: String) -> bool
Sim.staff.hire(role: String) -> bool
Sim.staff.dismiss(role: String) -> bool
Sim.staff.next_restock() -> Dictionary
Sim.staff.complete_restock(case_id: String, slot_id: String) -> int
Sim.staff.restock_one() -> int
signal staff_changed(role: String, hired: bool)
signal restocked(case_id: String, slot_id: String, units: int)

Economy.pay_staff(role: String, wage_cents: int) -> bool
Economy.pay_cashier(wage_cents: int, lane: int = 0) -> bool
```

Hire through `Sim.staff.hire` for `stocker` (7500), `cleaner` (5500) and `guard` (9500). It pays immediately. Retained staff are charged at 06:00. A failed charge dismisses the worker. Dismissal and rehire on the same day never repeat a paid shift. Cashiers stay scene-owned. Call `pay_cashier` on hire and each morning before enabling a lane, passing 0 or 1. Persist each lane's cashier in the scene provider.

The default clock workers refill one facing every ten open minutes and clean one spill every five. For animated workers set `world_driven = true`. This leaves automatic work enabled during fast-forward only. Walk to the job returned by `next_restock()`, either `{case_id, slot_id}` or `{}`. On arrival call `complete_restock` once and use its actual moved count. Dock or backroom cases are rechecked for expiry and location. Empty boxes stay for disposal. Cleaners call `clean_spill` on arrival.

## Spills and theft

```gdscript
Sim.incidents.camera: bool
Sim.incidents.spawn_spill(position: Vector3) -> int
Sim.incidents.try_spill(slot_id: String, position: Vector3) -> int
Sim.incidents.spills() -> Array[Dictionary]
Sim.incidents.clean_spill(id: int) -> bool
Sim.incidents.slip(id: int) -> bool
Sim.incidents.buy_camera() -> bool
Sim.incidents.try_theft(visit_id: String, slot_id: String) -> bool
signal spill_spawned(id: int, position: Vector3)
signal spill_cleaned(id: int)
signal slipped(id: int)
signal theft_attempt(visit_id: String, product_id: String, stopped: bool)
signal camera_installed()

Population.release_visit(visit_id: String) -> void
```

1. Before the first pick at a stocked facing call `try_theft` once per visitor. From day 15 the chance is 1.5%. A guard or a one-time 30000-cent camera stops the attempt. On true the service already removed and expensed one unit. Send the visitor out, call `release_visit` once and skip checkout and review. On false continue normal shopping. Virtual shoppers already follow this rule.
2. Call `try_spill` before a normal pick at the shopper's position. A 1% roll can consume one unit as waste. A positive ID means the drop already removed the unit. Zero means continue normally. Use `spawn_spill` for an existing mess when the caller already owns the unit. It only creates a spill.
3. Rebuild props from `spills()` rows `{id, position}`. Call `slip` on contact. Each spill can apply zero satisfaction once per five game minutes. Remove its prop on `spill_cleaned`.

## Weekly flyer

```gdscript
Sim.promotions.publish(discounts: Dictionary) -> bool
Sim.promotions.active() -> Dictionary
Sim.promotions.days_left() -> int
Sim.promotions.discount_percent(id: String) -> int
Sim.promotions.price(id: String, regular_cents: int) -> int
Sim.promotions.demand_multiplier(id: String) -> float
Sim.promotions.traffic_multiplier() -> float
signal flyer_published(discounts: Dictionary)
signal flyer_expired()

Inventory.regular_price(product_id: String) -> int
Inventory.get_price(product_id: String) -> int
Inventory.set_price(product_id: String, cents: int) -> void
```

Publish one dictionary such as `{"pasta_500": 20}`. Choose one to three unlocked products at 5, 10, 15, 20, 25 or 30 percent off. Invalid or overlapping flyers fail atomically. Prices change immediately. The seven trading days include today when published before closing, or start tomorrow after closing. After closing the calendar countdown initially reads eight. The flyer expires at midnight after its last day.

Edit the **regular** price with `regular_price` and `set_price`. Use `get_price` for shelf tags, basket snapshots and checkout. The service emits `Inventory.price_changed` with the effective price. A 20% discount doubles that product's demand weight and adds 6% traffic. Traffic increases by 0.3% per discount point across the flyer. Publication between 06:00 and opening rebuilds today's plan. During trading, existing visits keep their lists and the next morning uses the new weights.

## Finance and achievements

```gdscript
Sim.bank.principal: int
Sim.bank.apr_percent: int
Sim.bank.borrow(cents: int) -> bool
Sim.bank.repay(cents: int) -> bool
Sim.bank.daily_interest() -> int
signal loan_changed(principal: int)

Sim.achievements.all() -> Array[Dictionary]
Sim.achievements.is_unlocked(id: String) -> bool
Sim.achievements.unlocked() -> Dictionary
signal achievement_unlocked(id: String)

Economy.loss_label(reason: String) -> String
```

`Sim.bank.OFFERS` maps 200000, 500000 and 1500000 to 6%, 9% and 12% APR. One loan can be outstanding. Positive partial repayments up to the balance are supported. At 23:59 Economy calls `Sim.bank.charge_interest(day: int) -> void` and `Economy.pay_interest(cents: int) -> void` before profit and tax. Daily interest is rounded over 56 days with a one-cent minimum. Principal enters `other_income` and leaves via `expenses.loan_repayment`. Only `expenses.interest` reduces profit. Read optional expense keys with a zero default.

The 25 rows from `all()` contain `{id, name, description}` translated on read. `unlocked()` maps IDs to game minutes. Connect the unlock signal once for toasts. Use `Economy.loss_label` to display loss IDs. Newly written reviews retain their English template and product name for live locale changes. Historical free-text reviews cannot always be reconstructed.

## Expansion

```gdscript
Sim.expansion.stage: int
Sim.expansion.stages() -> Array[Dictionary]
Sim.expansion.can_buy(next_stage: int) -> bool
Sim.expansion.buy(next_stage: int) -> bool
Sim.expansion.added_slots() -> Dictionary
Sim.expansion.checkout_lanes() -> int
signal stage_bought(stage: int)
```

| Stage | Level | Price | Added capacity |
|---|---:|---:|---|
| 1 | 5 | $6,000 | 6 m east wing, four wall shelves with 64 slots, checkout 2 |
| 2 | 7 | $2,400 | Meat counter and deli case with 15 fridge slots, two cold appliances |
| 3 | 9 | $360 | Two end caps with 12 shelf slots |

These counts follow Lead-World's three fixture groups. Each `stages()` row has `stage, name, price, min_level, width_m, slots, cold_appliances, extra_checkouts`. The translated name and slot deltas are per stage. `added_slots()` is cumulative. Buy in sequence from stage 0. Economy charges `expansion` and persists the appliance count. World code opens the geometry, registers the physical slots and refreshes navigation. Loading a stage must never charge again.

## Localization handoff

After merging scene and UI changes run `python3 -B tools/i18n/extract.py --sync`. This rebuilds `i18n/template.pot` from literal translation calls, dynamic review and calendar tables, weather labels and JSON text. It appends missing entries to each PO without replacing existing work. Use `python3 -B tools/i18n/check.py --verbose tr de` for selected languages or omit the language codes to check all ten. Missing, blank, fuzzy or incompatible format strings fail the check. Placeholder order, precision and escaped percent counts matter.

English is the source and fallback. The registered PO files are `tr, de, fr, es, it, pt_BR, ru, ja, zh_CN, ko`. Each contains all 326 current keys. Phase B translations are still empty, so the checker exits 1 with 326 untranslated, zero missing and zero placeholder mismatches per locale. The selector and live UI rebuild belong to Lead-UI.

## Verification and remaining work

| Check | Result on this branch |
|---|---|
| Godot 4.8 headless import and 600-frame boot | Both exited 0. macOS reported a system CA lookup error. The verbose boot also reported Ogg playback resources still in use on exit. |
| `-s tests/run_tests.gd` | 62/62 passed, 6,464 assertions, zero runner errors. Full-catalogue schedule averaged 2.995 ms and a minute tick 5.7 µs. Wall-clock timing exceeded the unchanged 5 ms budget on earlier busy runs. |
| `-- --autostart --itest` | 100 checks, zero failures. Includes six service paths, real phone cashier hire, stocker wages, flyer activation, discounted checkout and save/load. Godot reported resources in use at exit. |
| `-s tests/sim_year.gd` | Seed 42 reached levels 7–12 on days 27, 31, 35, 40, 45 and 50. The 56-day run reached level 13, with 4,849 paying visits, $64,277.81 sales, $10,065.00 profit and $11,896.69 cash. |
| `python3 -B -m unittest discover -s tools/i18n` | Six tests passed, including deliberately broken placeholders and PO synchronization. |
| `-s tools/validate_assets.gd` | Failed with 97 errors. The validator expects exactly 62 products and the 96 new product GLBs are absent on this track. Existing asset coverage had zero uncredited files. |
| `-- --autostart --bot --days=7` | Both runs acknowledged all seven reports. The final run ended with $7,331.57 and 1.95 stars. The bot serves the till without replenishing stock. Godot reported resources still in use on shutdown. |

The interaction test clicked the original phone's cashier button. Stocker hire and flyer publication used real mouse events in a test-only UIKit panel because this branch lacks Lead's new tabs. Repeat those actions through the final phone after integration. Staff bodies, physical customer incident calls, spill props, expansion geometry, new asset production and final UI are with the other tracks.

The linked worktree refused Git's `index.lock`. Commits used a temporary index and updated only `refs/heads/feat/codex-sim`. Other worktrees can merge normally. In this worktree the ordinary index still matches `b975f29` and can show staged reversions. Before staging further changes, verify `git diff --cached b975f29` is empty. If it is, run `git restore --staged -- .` in a writable terminal in this worktree. This refreshes the index and preserves working files.
