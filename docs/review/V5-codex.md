# V5 Track A integration

All six features are available through the simulation. The phone, report layout, buttons and tips belong to Track B. Read the current values when opening a view or restoring a save, then listen for changes. Money is in integer cents. Resolve product names with `tr(Catalog.get_product(id).name)`.

## Daily report

Call `Sim.daily_highlights() -> Dictionary` or listen for `Sim.highlights.highlights_ready(summary: Dictionary)`. Before the first close the result is empty. Doors closing gives a preview with `final == false`. Late checkouts can still count. Settlement at 23:59 includes bills and tax, emits the signal and keeps the result available until the next close.

| Field | Meaning |
| --- | --- |
| `day`, `final` | Day number and settlement status |
| `best_seller` | `{id, qty, revenue}` by units sold, with product ID breaking ties |
| `busiest_hour` | `{hour, customers}` by paid checkouts, earliest hour on ties |
| `biggest_basket` | `{qty, revenue}` by units, then value. Includes pickups |
| `happiest_review`, `angriest_review` | First highest and lowest ratings of the day, with localized text. Collapse identical records when showing a single review |
| `net_profit`, `profit_change` | Net profit and its signed difference from the previous day. Change is `null` without a prior report |

Missing product, hour, basket and review records are empty dictionaries. Review extremes survive eviction from the phone feed.

## Today and stock

- `Sim.challenges.today() -> Array[Dictionary]` returns three rows with `id, label, progress, target, done, reward_cents`. The localized label already includes the target. Listen to `Sim.challenges.changed()` for progress and midnight rollover, and `Sim.challenges.completed(id: String, reward_cents: int)` for each payout. Each goal pays $5 automatically as other income. It does not increase sales XP.
- The game seed and day select three distinct tasks from serving customers, selling units, selling different products and restocking different products during opening hours. Staff restocks count. Opening setup and duplicate facings do not. `Sim.challenges.streak` increases as soon as the third goal pays. An incomplete day breaks the streak at midnight.
- `Sim.low_stock() -> Array[Dictionary]` returns `{product_id, on_shelf, in_reserve, ordered, lost_units}` in units. It includes products with at most two saleable shelf units and either fresh reserve stock or a pending delivery. The dock counts as storage. Carried and floor cases are excluded. Sort order is today's unfilled stockout units descending, then product ID. `Sim.low_stock_changed()` coalesces changes within a frame. Read the list on the signal and hide the alert if empty.
- `Sim.wishes.top(limit: int = 5) -> Array[Dictionary]` returns `{product_id, count}` by distinct residents, highest count first. Listen to `Sim.wishes.changed()` and `Sim.wishes.fulfilled(product_id: String, count: int)`. A completed visit has a 15% chance to request one product from the next two licence levels. Each resident can have one outstanding wish. Unlocking it adds 0.03 loyalty to that resident, capped at 1. Departing residents leave the tally.

## Supplier and shelf actions

- `Orders.reorder_yesterday() -> Array[Dictionary]` returns an editable cart of `{product_id, cases}`. It combines successful standard and express orders by placement day, skips unavailable lines and costs nothing until the player confirms. Use `Orders.quote` and `Orders.place_order` with today's delivery choice. Refresh on `Orders.reorder_changed()` at midnight.
- `Pricing.suggest(product_id: String) -> int` returns market price plus 5% rounded to the nearest price ending in 9 cents. Cheap items can round back to market. Unknown IDs return zero. Refresh on `Market.reference_prices_changed()`. Apply only on acceptance via `Inventory.set_price`, which emits `Inventory.price_changed`.

## Save compatibility

Version 1 saves retain progress, streak, current and settled highlights, requests, and two days of placed orders. Low stock and suggestions derive from saved inventory, pending orders, loss counters and market conditions. Older stores start with empty new history. A missing part of a V5 service bundle or invalid product, resident, day or progress data fails validation before loading.

## Headless verification

Godot 4.8 stable ran with `--headless --path .` throughout. The game checks used `-- --autostart` with the test slot.

| Check | Result |
| --- | --- |
| `--import` | Exit 0, zero script errors |
| `-s tests/run_tests.gd` | 103 passed, 8,375 assertions, zero failures or runner errors |
| `--itest` | 109 checks, zero failures |
| `--wtest` | 45 checks, zero failures |
| `-s tests/sim_year.gd` | 56 days, 4,995 customers, level 13, $10,373.16 net profit. Weekly and daily totals reconciled |
| Localization | `python3 tools/i18n/extract.py --sync` and `python3 tools/i18n/check.py` covered 785 entries in each of ten languages. Zero missing, untranslated or mismatched placeholders. Six tooling tests passed |
| Additional runtime checks | All 120 goal, target and locale combinations rendered translated labels with their number. Multiple stock changes in one frame gave one update, and replenishment cleared it |
| `--bot --days=7` | Seven sequential reports printed and acknowledged, exit 0 |
| `-s tools/validate_assets.gd` | 272 GLBs, 787 asset files, zero uncovered files, zero validator warnings or errors |
| `--quit-after 600` | Main scene booted for 600 frames, exit 0 |

All gate commands exited 0 with zero script errors. Godot also logged a macOS certificate lookup failure, a Button theme variation error at `scripts/ui/ui_kit.gd:149`, a headless texture lookup at `scripts/game/photo_mode.gd:111`, and 184 transform lookups before tree entry at `scripts/game/customer_props.gd:68` during the bot run. Some scene checks reported resources in use at shutdown. The legacy visit test intentionally exercises the warning for missing shopper progress.

No window was opened. Visual layout, screenshots, audio and the upcoming Track B controls were outside this verification. The bot exercises the existing checkout and report flow. The new APIs were exercised in the simulation tests.

## Git handoff

The sandbox denied this linked worktree's `index.lock`. Commits used a separate index and advanced only this branch. The ordinary index still matches the starting commit, so status in this worktree can show staged reversions and untracked copies of new files. Other worktrees can merge the branch normally.

To refresh the ordinary index from a writable terminal here, use the guarded command below. It leaves working files intact and stops if anything else has been staged since the starting commit.

```sh
git diff --cached --quiet 9e58fc9 && git restore --staged -- .
```
