# Fresh Aisle — Technical Contracts

All agents code against this file. Names, signatures, signals, paths and units here are binding.

## 1. Project
- Godot **4.8**, Forward+ renderer, GDScript with static typing. Main scene `res://scenes/main.tscn`.
- Money: `int` **cents**. Time: `int` **game minutes** since day 1 00:00 (`day = minutes / 1440 + 1`).
- Randomness: every sim system uses its own `RandomNumberGenerator` seeded from `Sim.seed` (saved), never `randf()`.
- Data: JSON in `res://data/`. Load with `FileAccess` + `JSON.parse_string`. Products: `data/products.json` (schema §6).

## 2. Folder ownership (see AGENTS.md)
```
scripts/autoload/   Codex   — autoload singletons below (thin, stateful)
scripts/sim/        Codex   — pure logic classes (RefCounted), unit-tested
data/               Codex   — JSON balancing (ids and `visual` fields of products are frozen)
tests/              Codex   — tests + runner
scripts/game/       Lead  — player, interaction, shelves, boxes, checkout, customers' bodies
scripts/ui/         Lead  — HUD, phone, computer apps, menus
scenes/             Lead
assets/             agy     — models, textures, audio, hdri (+ docs/SOURCES.md, CREDITS.md)
tools/blender, tools/audio, tools/validate_assets.gd   agy
```

## 3. Autoloads (implemented by Codex; registered in project.godot by the lead developer in this order)
`Sim, Clock, Catalog, Economy, Market, Inventory, Orders, Weather, Reputation, Population, SaveGame`

Every autoload implements `func to_save() -> Dictionary` and `func from_save(d: Dictionary) -> void`, and `func reset_new_game() -> void`.

### 3.1 Sim (`scripts/autoload/sim.gd`)
```gdscript
var seed: int
func new_game(seed: int = 0) -> void        # 0 = random; calls reset_new_game() on all autoloads in order
func rng(stream: String) -> RandomNumberGenerator   # deterministic per-stream RNG derived from seed
```

### 3.2 Clock (`scripts/autoload/clock.gd`)
```gdscript
signal minute_tick(total_minutes: int)
signal hour_changed(hour: int)
signal day_started(day: int)          # emitted at 06:00 of each day (deliveries at 07:00, opening later)
signal store_opened
signal store_closed
signal day_ended(day: int)            # emitted at 23:59 or when sleep_until_morning() crosses midnight; Economy builds the report on it
signal season_changed(season: int)

var minutes: int                      # total game minutes
var seconds_per_minute: float = 1.0
var paused: bool = false
func day() -> int                     # 1-based
func hour() -> int
func minute() -> int
func weekday() -> int                 # 0 = Monday
func season() -> int                  # 0 Spring, 1 Summer, 2 Autumn, 3 Winter (14 days each)
func day_of_season() -> int           # 1..14
func year() -> int                    # 1-based, 56 days
func is_open() -> bool
func opening_minute_of_day(day: int) -> int   # minutes since that day's 00:00 (480 Mon–Sat, 600 Sun)
func closing_minute_of_day(day: int) -> int   # 1320 Mon–Sat, 1080 Sun
func day_progress() -> float          # 0..1 over 24 h, for the sun
func sleep_until_morning() -> void    # fast-forwards to next day 07:00, emitting all intermediate signals in order
func format_time() -> String          # "08:05"
func format_date() -> String          # "Mon · Spring 3 · Year 1"
func advance(minutes: int) -> void    # for tests and skipping; emits ticks
```
New game starts **day 1 at 07:00** (store closed, one hour to prepare).

### 3.3 Catalog (`scripts/autoload/catalog.gd`)
```gdscript
func all_ids() -> PackedStringArray
func get_product(id: String) -> Dictionary      # schema §6
func ids_by_category(cat: String) -> PackedStringArray
func unit_size(id: String) -> Vector3           # from visual.kind table §6 or product override
func is_unlocked(id: String) -> bool            # licence level <= Economy.store_level
```

### 3.4 Economy (`scripts/autoload/economy.gd`)
```gdscript
signal cash_changed(cash_cents: int, delta: int, reason: String)
signal day_report_ready(report: Dictionary)
signal level_up(level: int)
var cash_cents: int                   # new game: 500000 ($5 000)
var store_level: int                  # 1..20
var xp: int
func earn(cents: int, reason: String) -> void         # reasons: "sales", "refund", "loan", ...
func spend(cents: int, reason: String) -> bool        # false if it would go below -50000; reasons: "stock", "delivery", "rent", "utilities", "wages", "furniture", "tax", "waste"(0-cost bookkeeping) ...
func can_afford(cents: int) -> bool
func record_sale(product_id: String, qty: int, price_cents: int, cost_cents: int) -> void
func record_lost_sale(product_id: String, reason: String) -> void   # "stockout" | "price" | "queue" | "expired"
func record_waste(product_id: String, qty: int, cost_cents: int) -> void
func today() -> Dictionary            # live ledger so far today
# day_report keys: day, revenue, cogs, gross_profit, expenses{rent,utilities,wages,delivery,stock,...}, net_profit, customers, items_sold, lost_sales{stockout,price,queue,expired}, waste_cents, top_products[{id,qty,revenue}], reputation_delta, cash_end
```
Daily bills (rent 9 000 cents base, utilities 2 500 + 600 per fridge/freezer) are charged on `day_ended`.

### 3.5 Market (`scripts/autoload/market.gd`)
```gdscript
var inflation_index: float            # 1.0 at start
func reference_price(id: String) -> int          # cents, P_ref from GDD §4 (rounded to x9 cents)
func unit_cost(id: String) -> int                # wholesale per unit, cents (follows inflation and seasonal supply)
func case_cost(id: String) -> int
func cost_trend(id: String) -> int               # -1, 0, +1 vs a week ago
func demand_multiplier(id: String) -> float      # season × weather × events
func will_buy(visit: Dictionary, id: String, shelf_price: int, days_to_expiry: int) -> bool
func news() -> PackedStringArray                 # headlines for the ticker
```

### 3.6 Inventory (`scripts/autoload/inventory.gd`)
The single source of truth for physical stock. Scene nodes only render and call it.
```gdscript
signal slot_changed(slot_id: String)
signal case_created(case_id: String)
signal case_changed(case_id: String)
signal case_removed(case_id: String)
signal price_changed(product_id: String, cents: int)

# Slots (a slot = one product facing on a fixture)
func register_slot(slot_id: String, shelf_type: String, space: Vector3) -> void   # idempotent; space = usable w,h,d in metres
func slot_capacity(slot_id: String, product_id: String) -> int
func get_slot(slot_id: String) -> Dictionary     # {product_id: String ("" if empty), units: Array[int] (expiry day per unit, index 0 = front), shelf_type, space}
func place_from_case(slot_id: String, case_id: String, count: int) -> int        # returns units placed (0 if wrong shelf type / other product / full)
func take_from_slot_to_case(slot_id: String, case_id: String, count: int) -> int # restock back into an (empty or same-product) case
func take_front_unit(slot_id: String) -> Dictionary   # {} if empty, else {product_id, expiry_day}
func slots_with(product_id: String) -> PackedStringArray
func units_on_shelves(product_id: String) -> int

# Cases (cardboard boxes)
func create_case(product_id: String, units: int, location: String) -> String     # location: "dock" | "backroom" | "floor" | "carried"; returns case_id
func get_case(case_id: String) -> Dictionary     # {product_id, units: Array[int], location}
func set_case_location(case_id: String, location: String) -> void
func remove_case(case_id: String) -> void
func cases() -> PackedStringArray
func units_in_cases(product_id: String) -> int

# Prices
func get_price(product_id: String) -> int        # default = Market.reference_price
func set_price(product_id: String, cents: int) -> void

# Freshness (expiry_day = last day the unit is good; 9999 = never)
func remove_expired(slot_id: String) -> int      # returns count; records waste in Economy
func expired_count(slot_id: String) -> int
```
Case world positions are saved by the scene (lead developer) via `SaveGame.register_provider`.

### 3.7 Orders (`scripts/autoload/orders.gd`)
```gdscript
signal order_placed(order: Dictionary)
signal delivery_arrived(order_id: String, case_ids: PackedStringArray)   # cases created with location "dock"
func offers() -> Array[Dictionary]     # [{product_id, case_units, case_cost, trend, unlocked}]
func quote(lines: Array, express: bool) -> Dictionary   # lines: [{product_id, cases}] → {subtotal, delivery_fee, total, eta_minute}
func place_order(lines: Array, express: bool) -> Dictionary   # {ok: bool, order_id, total, eta_minute, error}
func pending() -> Array[Dictionary]
```
Standard orders arrive next day 07:00; express 120 minutes later (store hours only). Delivery fee 1 500 cents unless subtotal ≥ 15 000; express +2 500.

### 3.8 Weather (`scripts/autoload/weather.gd`)
```gdscript
signal weather_changed(today: Dictionary)
func today() -> Dictionary        # {kind: "sunny"|"cloudy"|"rain"|"heat"|"snow", temp_c: int}
func forecast(days: int) -> Array[Dictionary]
```

### 3.9 Reputation (`scripts/autoload/reputation.gd`)
```gdscript
signal changed(stars: float)
var stars: float                  # 0..5, new game 3.0
func add_satisfaction(value: float) -> void   # 0..1 per visit, EMA
func reviews() -> Array[Dictionary]           # [{day, minute, name, stars, text}]
func add_review(r: Dictionary) -> void
```

### 3.10 Population (`scripts/autoload/population.gd`)
```gdscript
signal customer_due(visit: Dictionary)
var max_in_store: int = 14
var in_store: int                 # maintained via spawned()/report_visit()
func residents() -> Array[Dictionary]
func resident(id: int) -> Dictionary
func spawned(visit_id: String) -> void
func report_visit(visit_id: String, outcome: Dictionary) -> void
```
`visit` = `{visit_id: String, resident_id: int, name: String, archetype: String, list: Array[{product_id: String, qty: int}], budget: int, price_sensitivity: float, patience_min: float, pays_cash: bool, walk_speed: float}`.
`outcome` = `{bought: Array[{product_id, qty, price}], missing: PackedStringArray, too_expensive: PackedStringArray, expired_seen: int, queue_minutes: float, cleanliness: float (0..1), paid: int, change_error: int (cents, + = customer got too much), left_angry: bool}`.
During open hours Population emits `customer_due` on `minute_tick` according to the day's schedule, never exceeding `max_in_store` (excess visits are delayed, then lost as "queue" lost sales after 30 min).

### 3.11 SaveGame (`scripts/autoload/save_game.gd`)
```gdscript
func register_provider(key: String, obj: Object) -> void   # obj has to_save()/from_save()
func save_game(slot: int = 0) -> bool                       # user://save_<slot>.json, atomic (tmp + rename), {"version": 1, ...}
func load_game(slot: int = 0) -> bool
func has_save(slot: int = 0) -> bool
```

## 4. Scenes (lead developer)
`scenes/main.tscn` (world + UI), `scenes/store/store.tscn`, `scenes/player/player.tscn`, `scenes/props/*.tscn` (shelf, fridge, freezer, produce_stand, checkout, case_box, computer), `scenes/customer/customer.tscn`, `scenes/ui/*.tscn`.
Fixture slot ids: `"<fixture_name>:<level>:<index>"`, e.g. `"shelf_A:2:1"`.

## 5. Input actions (created at runtime by `scripts/game/input_setup.gd`)
`move_forward/back/left/right` (WASD), `jump` (Space), `sprint` (Shift), `interact` (E / LMB), `secondary` (RMB), `drop` (G), `open_phone` (Tab), `pause` (Esc), `rotate_left/right` (Q/R), `quick_save` (F5), `quick_load` (F9).

## 6. Product schema (`data/products.json`)
```json
{ "id": "pasta_500", "name": "Penne Pasta 500 g", "category": "dry", "shelf_type": "shelf",
  "visual": {"kind": "box_small", "color": "#E2B33C", "label": "PENNE"},
  "case_units": 12, "cost": 85, "base_price": 159, "shelf_life_days": 0,
  "season": [1.0, 0.9, 1.0, 1.1], "popularity": 0.8, "licence": 1 }
```
`category` ∈ dry, snacks, drinks, dairy, frozen, produce, bakery, household. `shelf_type` ∈ shelf, fridge, freezer, produce, bakery.
`visual.kind` → unit size (w, h, d metres): box_small (0.14, 0.20, 0.05), box_tall (0.20, 0.30, 0.07), can (0.075, 0.11, 0.075), can_drink (0.066, 0.125, 0.066), bottle_s (0.07, 0.22, 0.07), bottle_l (0.095, 0.32, 0.095), carton (0.075, 0.20, 0.075), jar (0.08, 0.12, 0.08), bag (0.16, 0.24, 0.07), tub (0.11, 0.09, 0.11), pack_big (0.30, 0.25, 0.20), bar (0.16, 0.03, 0.06), produce (0.09, 0.09, 0.09), produce_big (0.30, 0.25, 0.30), loaf (0.25, 0.12, 0.12), tray (0.20, 0.06, 0.14).
The 3D model for each product is `res://assets/products/<id>.glb`; if missing, the game builds a coloured placeholder from `visual`.

## 7. Asset contracts (agy)
- **Format:** `.glb`, metres, +Y up, front faces **+Z**, origin bottom centre, applied transforms, ≤ 1 material per product (textures ≤ 512 px, PBR), props ≤ 4 materials (textures ≤ 2048 px).
- **Products:** `assets/products/<product_id>.glb`, exact unit size from §6 (±5%), ≤ 1 200 triangles, fictional brand label texture.
- **Props** (`assets/props/`), dimensions in metres (w × h × d), front +Z:
  - `shelf_unit.glb` 2.0 × 1.9 × 0.6, 4 levels with top surfaces at y = 0.12, 0.55, 0.98, 1.41; usable depth 0.5. Add empty nodes `level_0`…`level_3` at each level's front-left corner.
  - `endcap.glb` 1.0 × 1.5 × 0.5, 3 levels (empties `level_n`).
  - `fridge_upright.glb` 1.4 × 2.1 × 0.8, glass doors (doors as separate child nodes `door_0`, `door_1` with pivot on hinge), 5 levels, internal light.
  - `freezer_chest.glb` 1.8 × 0.9 × 0.9, glass sliding lids (`lid_0`, `lid_1`), 1 level (empty `level_0`) with 2 bins.
  - `produce_stand.glb` 2.0 × 1.0 × 1.0, 3 tilted crates per row ×2 rows (empties `bin_0`…`bin_5`).
  - `bread_rack.glb` 1.2 × 1.6 × 0.5, 4 levels.
  - `checkout_counter.glb` 2.6 × 1.0 × 0.9: belt (child `belt`), scanner (child `scanner`), register with drawer (child `drawer`), card terminal (child `card_terminal`), bagging area (empty `bag_area`), cashier side +X.
  - `case_box.glb` cardboard case 0.40 × 0.30 × 0.30 with separate `flap_0..3` for opening; plus `case_box_open.glb`.
  - `storage_rack.glb` 2.0 × 2.2 × 0.6, 4 levels; `pallet.glb`; `basket.glb` shopping basket; `cart.glb` shopping cart; `computer_desk.glb` with monitor (child `screen` — a quad facing +Z, UV 0..1 for the UI texture); `wall_clock.glb`; `trash_bin.glb`; `plant_pot.glb`; `ceiling_light.glb` (1.2 m fluorescent panel); `door_sliding.glb` (2 panels `panel_l`, `panel_r`); `price_tag.glb` (small strip 0.08 × 0.03); `wet_floor_sign.glb`; `mop_bucket.glb`; `atm.glb` optional.
- **Building:** modular kit `assets/building/` with 2 m grid: `wall.glb` (2 × 3.2 × 0.2), `wall_window.glb`, `wall_door.glb`, `floor_tile.glb` (2 × 2), `ceiling.glb`, `pillar.glb`, exterior `sidewalk.glb`, `road.glb`, `street_lamp.glb`, two background building facades `facade_a.glb`, `facade_b.glb`, store sign `store_sign.glb` (child `neon` mesh for emissive).
- **Materials/textures:** `assets/textures/<name>/` with `albedo`, `normal`, `roughness` (and `ao`) PNGs: floor_tiles_store, floor_concrete, wall_paint, wood, metal_brushed, cardboard, asphalt, sidewalk, brick.
- **Sky:** `assets/hdri/day.hdr`, `assets/hdri/dusk.hdr`, `assets/hdri/night.hdr` (≤ 2k).
- **Characters:** `assets/characters/*.glb` (≥ 6 visually different people) rigged with a shared skeleton and animations; `assets/characters/manifest.json`: `{"models": ["res://assets/characters/a.glb", ...], "anims": {"idle": "<name>", "walk": "<name>", "pick": "<name>", "talk": "<name>"}, "height_m": 1.75}`.
- **Audio:** `assets/audio/sfx/*.ogg` (mono, 44.1 kHz, peak −3 dBFS), `assets/audio/amb/*.ogg` (seamless loops, stereo), `assets/audio/music/*.ogg` (stereo, −16 LUFS), names in `docs/tasks/AGY-02-audio.md`.
- **Validation:** `tools/validate_assets.gd` (headless) checks sizes, triangle counts, required files, and that every file in `assets/` appears in `docs/SOURCES.md` or is listed as generated (`tools/...`).

## 8. Performance budget (M1 MacBook Air, 1080p)
60 fps with 14 customers and a full store; ≤ 1 500 draw calls (shelf products via MultiMesh per slot); RAM ≤ 2 GB.

## 9. Verification commands
```bash
godot --headless --path . --import                       # import assets, must print no errors
godot --headless --path . -s tests/run_tests.gd          # all tests; exit code 0 = pass
godot --headless --path . -s tools/validate_assets.gd    # asset contract check
godot --headless --path . --quit-after 600               # boot main scene for 600 frames, no errors
```
