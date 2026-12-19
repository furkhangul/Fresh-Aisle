# Round 3 · Simulation, saves and checkout verification

The three requested checks passed on Godot 4.8. The simulation changes are on `fix/codex`. The scene and phone still need the calls below before players get the complete workflow. The checkout test runs through the viewport. The bot still scans automatically for unattended testing.

## What changed

- Saves keep the v1 envelope. The loader checks nested types, stock, accounts, orders, residents, unique visit IDs, basket quantities, checkout progress and scene poses before restoring any system. Writes stage and verify bytes beside the destination and publish by rename. The first save seeds a backup. Later saves retain the previous verified primary. An unreadable primary blocks replacement.
- Sleep targets the nearest future 07:00. The player guard accepts Sunday closing at 18:00 and requires an empty store. Cashier payment persists by day. Short change is returned immediately, excess change leaves the drawer, and neither changes accrual profit.
- Day one keeps the 1.2× payday basket and omits the 1.35× traffic bonus. The first two hours' planned visits are spread from 08:20 to 10:00 with shorter gaps toward 10:00. This reuses the existing IDs and lists without an extra draw. Later paydays retain both bonuses.
- Opening quantities use the planned list totals, rounded up at 1.5 days with a minimum of one unit per unlocked product. The four practice cases come out of that budget. Capacity uses catalog dimensions, display clearances, exact fits and stack limits. Loading an overfull shelf moves the excess to dated backroom cases. Market rollovers refresh unprinted shelf prices.
- Returns preserve expiry, disposal charges waste once, and baguettes have three days of life. Day one permits full price, days two and three require markdown and day four is expired.
- Only affordable picks passing the date and markdown checks count toward price resistance. The demand curve is steeper below 1.15× market and retains the old midpoint, premium curve and ceiling. Satisfaction reflects units filled. Positive reviews avoid complaints and claims of complete fulfillment on partial trips. Observed price ratios are bounded at 2×, daily impressions move 10% toward market and the price factor has a 15% floor.
- The bot processes only the report's next-day button while paused, checks report order and count, and fails if a day stalls for 120 real seconds. The interaction test clicks projected colliders and payment controls, uses E and Esc, checks both FOV limits, resumes a partly scanned belt and an unpaid tender, and waits for a real unattended shopper to abandon the sale.

## Calls for Lead

### Continue, New Game and Save & quit

```gdscript
SaveGame.validate(slot: int = 0) -> Dictionary
SaveGame.validate_backup(slot: int = 0) -> Dictionary
SaveGame.save_game(slot: int = 0) -> bool
SaveGame.load_game(slot: int = 0) -> bool
SaveGame.load_backup(slot: int = 0) -> bool
Population.set_visit_progress(visit_id: String, progress: Dictionary) -> bool
Population.active_visits_for_restore() -> Array[Dictionary]
Population.is_active(visit_id: String) -> bool
Population.report_visit(visit_id: String, outcome: Dictionary) -> void
```

1. Validate before clearing the session. Both validation calls return `{ok: bool, error: String}`. On failure, show the error and offer the verified backup. Loading `user://save_<slot>.json.bak` leaves both files intact. Save recovered play to a different slot or explicitly archive the unreadable primary first. Keep the pause menu open on a failed write.
2. Providers run before simulation capture. In `StoreState.to_save()`, call `set_visit_progress` for each unresolved shopper. Pass `basket: Array[{product_id: String, price: int, expiry: int}]` and `remaining: Array[{product_id: String, qty: int}]`, including the in-progress line if unfinished. Optional `scanned: int` and `tender: int` survive the round trip. Include scene state such as queue order, position, current phase, pending belt items or scanned indices, wait time and outcomes as needed. Extra fields round-trip. A provider may implement `validate_save(d: Dictionary) -> bool` for its own data.
3. Reset bodies, station, queue, belt, pending payment and input on both entry paths. After loading, spawn one body per returned visit dictionary using its `progress`. These are already admitted. Avoid taking the picked stock again. Check `is_active` before booking the sale, then call `report_visit` once. Missing progress releases the reservation with a warning. Historical saves lack the picked basket, so those units cannot be reconstructed safely.

### Phone, checkout and reports

```gdscript
Clock.can_sleep() -> bool
Clock.try_sleep_until_morning() -> bool
Economy.pay_cashier(wage_cents: int) -> bool
Money.parse(text: String) -> int
Money.parse_checked(text: String) -> Dictionary
SaleBook.commit(basket: Array, _total: int, change_error: int) -> void
Economy.today() -> Dictionary
```

Use the sleep guard for the button and the checked call after the fade. The unguarded `Clock.sleep_until_morning() -> void` remains available for deliberate full-day simulation. Call `pay_cashier(CheckoutCounter.CASHIER_WAGE)` before hiring and **instead of** the direct morning spend for retained staff. Reject the shift on false. Dismissal leaves that day's payment intact.

`parse` returns −1 for errors. Use `parse_checked` for `{ok: bool, cents: int, error: String}` and disable printing on errors or a nonpositive price. Keep the existing checkout call. It uses the basket's individual price snapshots and handles change automatically. Positive error means excess change. The report reconciles as `cash_start + revenue + other_income − sum(expenses) − change_overpaid = cash_end`. Include stock purchases in this sum. `change_refunded` records short change already made good. Never subtract it twice.

### Stock and physical shoppers

```gdscript
Inventory.starter_plan(fixture_slots: Array) -> Array
Inventory.slot_capacity(slot_id: String, product_id: String) -> int
Inventory.slot_layout(slot_id: String, product_id: String) -> Vector3i
Inventory.return_unit(product_id: String, expiry_day: int) -> String
Inventory.expired_count(slot_id: String) -> int
Inventory.dispose_expired(sid: String) -> int
Market.pick_reason(visit: Dictionary, id: String, shelf_price: int, days_to_expiry: int, remaining_budget: int) -> String
Economy.record_lost_sale(product_id: String, reason: String, visit_id: String = "", qty: int = 1) -> void
```

- Replace the random starter loop after slot registration. Pass a flat array of `{slot_id, category}` rows or slot IDs. The plan returns `{slot_id, product_id, units}` rows without moving stock. An empty slot ID means a dock case. For other rows create the specified quantity, transfer it into the slot and remove only the empty case. The layout is columns, layers, depth rows. Use it in the renderer so three-layer limits also change where the next row begins.
- Replace temporary return cases with `return_unit(pid, item.expiry)`. It returns the receiving slot or backroom case ID, or an empty string on invalid input. Give new overflow cases bodies. Both expiry calls accept slots and case IDs, including carried cases.
- Call `pick_reason` once per attempted unit in place of the separate budget check and `will_buy`. An empty string means take it. Other results are `expired`, `freshness`, `budget` and `price`. After checking available facings, record the unfilled quantity with the visit ID and reason, using `stockout` for exhausted stock. Record abandoned basket units as `queue`. Population handles denied admission.
- Keep `lost_sales` as four legacy event counters. Display `losses.visits`, `lines`, `units` and `denied` separately. Look up `losses.by_visit[visit_id][product_id][reason]` or `losses.by_product[product_id][reason]` for quantities. An admission denial has an empty product ID and zero units. Two-argument legacy calls cannot identify people. `picks` holds `eligible`, `refused`, `market_eligible` and `market_refused`. Divide the last by the third only when nonzero.

## Measurements

Baseline is `b5d1bbb`. The market probe used 200 units per unlocked product and virtual checkout through closing. Baseline counters were instrumented in a disposable copy at the eligible purchase draw. The new test reads the ledger. The opening-stock probe compared the original starter loop with the new plan on the same registered fixture types. All three plans cover 33 products and four full dock cases.

| Seed | Scheduled before → after | First arrival | Before 09:00 | Market refusals before → after | Starter units | Chocolate units | Starter retail |
|---|---:|---|---:|---|---:|---:|---:|
| 13 | 108 → 76 | 08:20 → 08:20 | 3 → 3 | 203/768 (26.4%) → 38/584 (6.5%) | 3,977 → 901 | 639 → 39 | $8,220.83 → $1,948.19 |
| 42 | 119 → 95 | 08:05 → 08:20 | 9 → 6 | 248/850 (29.2%) → 49/696 (7.0%) | 4,036 → 1,082 | 623 → 41 | $7,739.44 → $2,346.28 |
| 620165212 | 125 → 93 | 08:16 → 08:20 | 14 → 5 | 269/886 (30.4%) → 58/740 (7.8%) | 3,921 → 1,157 | 549 → 54 | $8,343.89 → $2,615.73 |

| Seed 42 shelf price | Units sold before → after | Gross profit before → after | Closing stars before → after |
|---|---:|---:|---:|
| 0.70× | 840 → 715 | $383.23 → $317.52 | 4.24 → 4.28 |
| 1.00× | 602 → 647 | $683.73 → $700.50 | 3.92 → 4.01 |
| 1.10× | 444 → 440 | $630.20 → $572.47 | 3.71 → 3.21 |
| 1.40× | 141 → 109 | $320.42 → $193.96 | 3.31 → 2.02 |
| 1.61× | 0 → 0 | $0 → $0 | 3.13 → 1.61 |

- All nine seed-42 residents requesting pasta on the revised first day were scheduled again within 56 plans after correcting $159 to $1.59. The earlier review found 19 of 20 locked out under the old schedule.
- A standard pasta facing fell from 80 stored and 32 visible to 32 stored and visible. All 62 products matched the displayed instance count at capacity. The reviewed drawer example now closes at $5,891.06 instead of $5,891.31. A worked shift costs $85 once, including dismissal and same-day rehire.
- The existing automated seed-42 year changed from $41,131.88 to $55,517.27 revenue, $6,076.59 to $11,895.92 profit and $9,853.11 to $15,467.21 ending cash. This harness orders, stocks and marks down automatically. The large increase warrants balance review.

## Verification and remaining work

| Godot 4.8 headless command after `--path .` | Before | After |
|---|---|---|
| `-s tests/run_tests.gd` | 26 passed, 2,743 assertions | 47 passed, 4,172 assertions, 0 test errors |
| `-- --autostart --itest` | 31 checks, direct checkout calls | 89 checks, 0 failures, real pointer and key events |
| `-- --autostart --bot --days=7` | 1 report at the 15,000-frame baseline cutoff | 7 sequential reports printed and acknowledged, exit 0 |
| `--import` and `--quit-after 600` | Host diagnostics already present | Both exit 0 with diagnostics below |
| `-s tools/validate_assets.gd` | 114 uncovered paths in round two | Exit 1, 114 of 264 paths still missing from the source register |

The save suite rejects 16 malformed, checksum-valid snapshots without changing live state, exercises backup staging failure, and restores a mid-payment basket for one settlement. The orphan warning is intentional. Real scene respawn and session clearing still depend on Lead. The physical bot uses the existing random starter loop with the new capacity limits until Lead calls the plan. Its final run ended at $7,674.47 and 2.06 stars without restocking. This is a progression check, not a controlled balance comparison.

Scene, UI and asset work remains with its assigned owners. In particular, the current phone still uses the old Sunday and hire checks. Physical shoppers still use the legacy loss and temporary return calls. The integration test checks returned quantity. Original expiry and full-shelf overflow are verified separately through the new API. The previous review's extra timed staffing harness, replenishment suggestions and weather notification were outside the final assignment. No insolvency or automatic player payment was added.

The host logged the macOS certificate error. Scene runs also logged the missing settings section `s` and shutdown resource leaks. The interaction run reported 36 objects and 18 resources, unchanged from baseline. The final bot reported 92 objects and 30 resources at exit. No asset, scene, settings or UI files were changed.
