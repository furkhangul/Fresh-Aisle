# CODEX-01 — Simulation core (all autoloads + tests)

**Agent:** Codex (ChatGPT). **Branch:** `codex/sim-core`. Read `AGENTS.md`, `docs/GDD.md`, `docs/TECH.md` first. Work only in `scripts/autoload/`, `scripts/sim/`, `data/`, `tests/` (+ append to `docs/LOG.md`).

## Goal
Implement every autoload in `docs/TECH.md §3` exactly as specified, backed by pure, unit-tested logic classes, so that the lead developer's scenes (player, shelves, checkout, customers) can run a full simulated store day on top of them. The simulation must also run **headless without any scenes**, for balancing.

## Deliverables
1. `scripts/autoload/{sim,clock,catalog,economy,market,inventory,orders,weather,reputation,population,save_game}.gd`, typed, documented, signatures exactly as TECH §3. Autoloads are already registered in `project.godot` (do not edit it).
2. Pure logic in `scripts/sim/` (class_name, extends RefCounted), e.g. `demand_model.gd` (GDD §4 formula), `resident_generator.gd` (380 residents / 150 households from `data/names.json` + `data/archetypes.json`), `visit_planner.gd` (daily schedule per GDD §5: frequency × loyalty × weather × weekday × payday × hour-of-day curve per archetype), `loyalty_model.gd`, `review_writer.gd` (short English review sentences built from an outcome, e.g. "Out of milk again. Third time this week." — at least 40 templates), `inflation_model.gd`, `weather_model.gd` (seasonal tables), `ledger.gd`, `virtual_shopper.gd` (resolves a visit instantly against Inventory with no scene — used by headless sims and when the player skips time).
3. Data files: `data/config.json` (all tuning numbers: start cash, rent, utilities, delivery fees, time rates, max_in_store, patience ranges…), `data/archetypes.json` (7 archetypes with GDD §4–5 numbers, hour-of-day curves, basket templates by category), `data/names.json` (≥ 300 first names and ≥ 200 surnames, diverse and international), `data/weather.json`, `data/events.json` (GDD §12; events may be stubs for M1 but must load). You may rebalance numbers in `data/products.json` but never change `id`, `category`, `shelf_type` or `visual`.
4. Tests: `tests/run_tests.gd`, a minimal runner (`extends SceneTree`): finds `tests/**/test_*.gd`, instantiates each, runs every `test_*` method with `assert_eq / assert_true / assert_near` helpers from `tests/test_case.gd`, prints a summary, `quit(1)` on any failure. Unit tests for every sim class and every autoload API, including: clock rollover and opening hours, Sunday hours, `sleep_until_morning` signal order, inventory capacity / placement rules / shelf-type mismatch / FIFO expiry order, order delivery timing (standard and express), price → buy probability is monotonic, ledger and day report sums, save → load round-trip equality.
5. `tests/sim_year.gd` (`extends SceneTree`): new game with seed 42, auto-orders and auto-stocks with a simple heuristic, runs 56 days using `virtual_shopper`, prints one line per day (date, weather, customers, revenue, profit, cash, stars, population) and a year summary. Must finish in < 60 s and produce plausible numbers (profitable but not trivially; seasonal patterns visible).

## Rules
- Exact contracts. Signals emitted in the documented order. No scene or node dependencies in `scripts/sim/`.
- Deterministic with a seed (use `Sim.rng("<stream>")`).
- Performance: a full day of 380 residents' scheduling < 5 ms; `minute_tick` handlers < 0.5 ms.
- Run `godot --headless --path . -s tests/run_tests.gd` and `godot --headless --path . -s tests/sim_year.gd` before you finish; paste the summary lines into `docs/LOG.md`.
- Commit in small steps on your branch. Do not merge.
