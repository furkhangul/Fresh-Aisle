# V4 simulation integration

The first commit provides callable placeholder APIs. Use the typed references on
`Sim` from any script. As in V3, the same services are mounted as root nodes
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
  Check exists and valid before displaying stats. Existing save/load/backup APIs stay intact.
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

## Calendar, decorating and buying

- `Market.calendar(day: int = 0) -> Array[Dictionary]` returns active holidays
  for an absolute day (0 means today). Use `row.id` for dressing and
  `tr(row.name)` for the caption. Refresh on load and `Clock.day_started`.
  IDs are `valentines, easter, ramadan, eid, back_to_school, fair, halloween,
  black_friday, lights, christmas, new_year`. `Market.news() -> PackedStringArray`
  contains localized headlines.
- `Market.seasonal_available(id: String, day: int = 0) -> bool` tests a product's
  season. `Orders.can_order(id: String) -> bool` also checks licence and supply.
- `Sim.trade.rival(day: int = 0) -> Dictionary` returns `open:bool, phase:String`
  (`closed/open/promotion/price_war`), `category:String, traffic:float,
  products:PackedStringArray, discount_pct:int, end_day:int`.
  `Sim.trade.rival_price(id: String, reference_cents: int) -> int` quotes today.
  `Sim.trade.disruption(day: int = 0) -> Dictionary` returns {} or
  `{category:String, end_day:int}`. End days are inclusive.
- `Sim.trade.contracts() -> Array[Dictionary]` rows have `category:String,
  discount_pct:int, minimum:int, ordered:int, end_day:int, penalty_cents:int,
  active:bool`. Quantities are cases. Call `Sim.trade.sign(category: String) -> bool`.
  Respond to the rival via `Sim.promotions.publish({product_id: percent})` or loyalty.

## Cards and pickups

- `Sim.loyalty.enabled:bool`, `set_enabled(value: bool) -> void`,
  `enroll(resident_id: int) -> bool`, `card(resident_id: int) -> Dictionary`
  ({} or `{points:int, tier:int, discount_pct:int}`),
  `summary() -> Dictionary` (`{enabled:bool, members:int, points:int}`).
  Paid shoppers join when enabled. Discounts are cashback booked after checkout.
  Keep the original till total and call `Population.report_visit` once as usual.
- `Sim.pickups.pending() -> Array[Dictionary]` rows are
  `{id:String, channel:String, lines:Array[{product_id:String, qty:int}],
  total:int, deadline:int}`. Channels are `online` and `phone`.
  `Sim.pickups.fulfill(id: String) -> bool` collects fresh shelf units and books
  the sale. Refresh on signals `order_received(order: Dictionary)` and
  `order_expired(id: String)`, on fulfillment and after load.
  `Sim.pickups.summary() -> Dictionary` returns `{completed:int, missed:int, revenue:int}`.
