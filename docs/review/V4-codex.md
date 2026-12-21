# V4 simulation integration

The API-only handoff is `e665271`. The implementation follows on the same branch.
Use the typed references on `Sim` from any script. As in V3, the same services
are mounted as root nodes
`/root/Stats`, `/root/Trade`, `/root/Loyalty` and `/root/Pickups` after startup.
There is no project setting change. Currency is integer cents. Days start at 1.
Minute timestamps are absolute. Identifiers are stable across locales.

## New Game and Continue

- Set `UIRoot.slot` to 0, 1 or 2 before either request. Leave automation on 9.
- Before emitting the existing no-argument `new_game_requested`, call
  `Sim.configure_new_game(options: Dictionary) -> void`. The next
  `Sim.new_game(seed: int = 0, options: Dictionary = {}) -> void` consumes it once.
  Direct callers may pass options as the second argument instead.
- Options are `difficulty: String` (`"relaxed"`, `"normal"` default, `"hard"`),
  `sandbox: bool` (default false), `start_cash_cents: int` (sandbox override),
  `store_name: String` (default `"Fresh Aisle"`). Read current values from
  `Sim.difficulty`, `Sim.sandbox`, `Sim.start_cash_cents`, `Sim.store_name`.
- `SaveGame.slots() -> Array[Dictionary]` returns three rows.
  `SaveGame.slot_info(slot: int) -> Dictionary` returns one.
  Keys are `slot:int, exists:bool, valid:bool, day:int, cash_cents:int, level:int,
  playtime_seconds:int, difficulty:String, sandbox:bool, store_name:String`.
  Check exists and valid before displaying stats. Previews verify the checksum,
  schema and live providers without mutating the session. A damaged file returns
  `exists=true, valid=false`. Save, load and backup use their existing APIs.
  Playtime excludes paused time and sleep skips. Legacy v1 stores default to
  Normal with zero recorded playtime and start chart history at the next close.
- World decoration state belongs in an existing or new provider registered through
  `SaveGame.register_provider(key, obj)`. Read the store name after New Game or load.

## Charts and end of run

- `Sim.stats.daily(limit: int = 0) -> Array[Dictionary]` and
  `Sim.stats.weekly(limit: int = 0) -> Array[Dictionary]` return closed days or
  calendar weeks in ascending order, including the last partial week. Zero means
  all, positive means the newest N rows. Each row has
  `day:int, week:int, revenue:int, profit:int, customers:int, satisfaction:float,
  waste:int, top_sellers:Array[{id:String, qty:int, revenue:int}]`. Day is the
  last included day. Satisfaction is the mean visit score from 0 to 1 (0 if empty).
- `Sim.stats.summary() -> Dictionary` returns cumulative totals with the same
  metrics plus `day:int, cash_cents:int, level:int`. Show `Sim.stats.bankrupt:bool`
  on resume and listen to `Sim.stats.game_over(summary: Dictionary)` during play.
  `Sim.stats.bankruptcy_warning(consecutive: int)` signals the third consecutive
  close below −$500. The next such close ends play. Check
  `Sim.stats.consecutive_losses:int` for the current streak. Restart through the
  same New Game request to reset the scene, fixtures and simulation together.
  Show the final summary in place of the usual next-day modal. The closing
  report still fires. Real-time ticks and sleep stop at the fourth close.
  On loading a finished store, read `summary()` directly. Loading never emits
  the warning or game-over signal a second time.

## Calendar, decorating and buying

- `Market.calendar(day: int = 0) -> Array[Dictionary]` returns active holidays
  for an absolute day (0 means today). Use `row.id` for dressing and
  `tr(row.name)` for the caption. Refresh on load and `Clock.day_started`.
  IDs are `valentines, easter, ramadan, eid, back_to_school, fair, halloween,
  black_friday, lights, christmas, new_year`. `Market.news() -> PackedStringArray`
  contains localized headlines. It announces the next holiday one day early
  so standard deliveries can arrive before the demand spike. Event rows include
  `id:String, name:String, traffic:float, products:Dictionary` and optional
  `categories:Dictionary`. Each map holds demand multipliers by ID.
- `Market.seasonal_available(id: String, day: int = 0) -> bool` tests a product's
  season. `Catalog.is_available(id: String) -> bool` adds licence eligibility.
  `Orders.can_order(id: String) -> bool` also checks supply. Use `Orders.offers()`
  for the shop. Existing stock and paid deliveries survive season changes and
  strikes. `Catalog.is_unlocked()` keeps its permanent licence meaning.
- `Sim.trade.rival(day: int = 0) -> Dictionary` returns `open:bool, phase:String`
  (`closed/open/promotion/price_war`), `category:String, traffic:float,
  products:PackedStringArray, discount_pct:int, end_day:int`.
  `Sim.trade.rival_price(id: String, reference_cents: int) -> int` quotes today.
  `Sim.trade.disruption(day: int = 0) -> Dictionary` returns {} or
  `{category:String, end_day:int}`. End days are inclusive.
- `Sim.trade.contracts() -> Array[Dictionary]` rows have `category:String,
  discount_pct:int, minimum:int, ordered:int, end_day:int, penalty_cents:int,
  active:bool`. Quantities are cases. The penalty is per missing case. Call `Sim.trade.sign(category: String) -> bool`.
  Respond to the rival via `Sim.promotions.publish({product_id: percent})` or loyalty.

## Cards and pickups

- `Sim.loyalty.enabled:bool`, `set_enabled(value: bool) -> void`,
  `enroll(resident_id: int) -> bool`, `card(resident_id: int) -> Dictionary`
  ({} or `{points:int, tier:int, discount_pct:int}`),
  `summary() -> Dictionary` (`{enabled:bool, members:int, points:int}`).
  Paid shoppers join when enabled. Discounts are cashback booked after checkout.
  Keep the original till total and call `Population.report_visit` once as usual.
- `Sim.pickups.pending() -> Array[Dictionary]` rows are
  `{id:String, channel:String, lines:Array[{product_id:String, qty:int, price:int}],
  total:int, deadline:int}`. Price is per unit. Channels are `online` and `phone`.
  `Sim.pickups.fulfill(id: String) -> bool` collects fresh shelf units and books
  the sale. Refresh on signals `order_received(order: Dictionary)` and
  `order_expired(id: String)`, on fulfillment and after load.
  `Sim.pickups.summary() -> Dictionary` returns `{completed:int, missed:int, revenue:int}`.

## Balance and timing

| Mode | Starting cash | Daily rent |
|---|---:|---:|
| Relaxed | $7,500 | $67.50 |
| Normal | $5,000 | $90.00 |
| Hard | $3,500 | $112.50 |

Sandbox preserves the selected rent, accepts starting cash from 0 to 100,000,000
cents and disables bankruptcy. The ordinary spending limit still applies.
A close at exactly −$500 clears the streak. Only a lower closing balance counts.
The streak is measured after interest, contract penalties, rent, utilities and tax.

| Annual days | Event ID | Examples of extra demand |
|---|---|---|
| 5 | `valentines` | Chocolate and strawberries |
| 7 | `easter` | Chocolate eggs, eggs and flour |
| 10–13 | `ramadan` | Rice, lentils, soup and water |
| 14 | `eid` | Baklava, lokum and Turkish coffee |
| 28–30 | `back_to_school` | Stationery, biscuits and juice |
| 38 | `fair` | Pumpkins and baking ingredients |
| 40–41 | `halloween` | Pumpkins and candy |
| 47 | `black_friday` | Household goods and personal care |
| 54 | `lights` | Chocolate |
| 55 | `christmas` | Gingerbread, gift chocolates and turkey |
| 56 | `new_year` | Sparkling drinks and snacks |

These are recurring dates in the game's 56-day year. Twelve seasonal products
rotate by season at level 12. The game keeps their original product and visual IDs.

The rival opens on day 30. Three-day department promotions offer 5% off every
seven days. Once per 28-day cycle, a seeded seven-day price war takes priority
and cuts eight staple prices by 10%. Matching flyers recover 40% of the lost
traffic and active loyalty recovers 35%. Price comparisons also affect future
visits through each resident's price perception.

From week two, one department costs 8% more at wholesale and another 8% less.
Each week has a 3% chance of a two-day supplier strike. New orders for that
department stop and the replacement cost rises 20%. Contracts give 10% off
for seven days in exchange for eight cases. Placed orders count once. The last
close charges $5 for each missing case. The ledger keys are `contract_penalty`
and `loyalty`, with localized labels in `Economy.expense_labels() -> Dictionary`.

Members earn one point per cumulative dollar. At 0, 25 and 75 points the
cashback rate is 1%, 3% and 5% respectively. The next checkout uses the new
tier. The loyalty boost is 0.015, 0.025 or 0.035 per paid visit, capped at 1.
Turning the program off preserves cards.

Online and phone orders arrive 60 and 300 minutes after opening. Each has a
120-minute window. Prices are fixed at 110% of the lower of the shelf and
reference prices, rounded per unit. Fulfillment removes all requested fresh
units from shelf fronts together. An incomplete order leaves stock and cash
untouched. A missed order expires without a fee.

## Integration boundaries

The simulation supplies the APIs, signals and translated ticker text. The New
Game screen, chart rendering, game-over dialog, restart button, contract and
pickup controls, card toggle, sign and event dressing belong to UI and world.
For a same-settings restart, capture the current options before resetting.

```gdscript
Sim.configure_new_game({
    "difficulty": Sim.difficulty, "sandbox": Sim.sandbox,
    "start_cash_cents": Sim.start_cash_cents, "store_name": Sim.store_name
})
new_game_requested.emit()
```

The normal scene handler resets the store and saves to the selected slot.
Use an explicit restart action because that flow replaces the slot's primary
save. The lower-level `Clock.advance()` remains available to calendar tests
while gameplay is stopped. The final chart history and summary stay frozen.

## Verification

The test bot served the checkout for seven days and acknowledged all seven
reports. It sold 1,480 items to 365 paying customers, earned $3,161.20 in
revenue and $613.93 in profit, and ended with $7,179.44 cash and 1.10 stars.
It never replenishes stock. Its stockout count rose from 10 on day one to
424 on Saturday. Those last two days lost money. The year simulation restocks
and pays daily wages, so it measures the economics of an operated store.

The seed-42 year reached level 12 on day 50. Over 56 days the store served
4,894 paying customers, took $63,895.22 in sales, earned $9,930.99 in profit,
wasted $745.11 and finished with $11,825.45 cash, 4.02 stars and 389 residents.
The run took 9.645 seconds. All eight weekly rollups and the cumulative chart
matched the independent report totals. With a 15.5% net margin under regular
restocking and late-week losses without it, I kept Normal's starting cash,
base rent and progression thresholds unchanged.

| Gate | Result |
|---|---|
| Godot 4.8 import | Exit 0, zero script errors |
| Simulation tests | 86/86 passed, 7,797 assertions, zero runner errors |
| Interaction and world | 104/104 and 24/24 passed |
| Seven-day bot | 7/7 daily reports acknowledged |
| Year | 56 days, profitable, chart reconciliation passed |
| Asset validation | 220 GLBs, 631 files covered, zero warnings or errors |
| Localization | 639 entries in each of ten locales, zero missing, untranslated or mismatched placeholders. Six tooling tests passed. |
| Headless boot | 600 frames, exit 0 |

The schedule averaged 4.411 ms and minute ticks 11.7 µs on the passing run.
Under concurrent load the existing 5 ms schedule test failed on earlier runs.
No timing limit was changed. A runtime locale check also exercised holiday,
pickup and wholesale headlines in all ten languages.

Godot reported a macOS system certificate lookup error. Scene runs also logged
the existing built-in Button theme variation error at `scripts/ui/ui_kit.gd:128`
and some reported resources still in use on exit. Those diagnostics remain
outside the simulation track. The interaction and world checks still passed.

## Git handoff

The sandbox denied `index.lock` in this linked worktree. Commits used a separate
index and updated only `refs/heads/feat/v4-codex`. Other worktrees can merge the
branch normally. The original index still matches `1862ec4`, so ordinary status
here may show staged reversions. Before staging anything here in a writable
terminal, run `git diff --cached --quiet 1862ec4 && git restore --staged -- .`.
The guard protects any newly staged changes. Working files are preserved.
