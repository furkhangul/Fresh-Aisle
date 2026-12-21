# V3 Phase A report: Lead-World (`feat/lead-world`)

Merged `feat/codex-sim` and `feat/agy-assets` into this branch; the game runs with all three tracks.

## What changed
- **Fixture kinds** (`fixture.gd`): `meat_counter` (GLB `meat_fish_counter`), `deli_case`, `wall_shelf`, `end_cap` (GLB `endcap`). Board heights are read from the GLB `level_N` empties when present (`glb_levels`), box fallbacks otherwise. Chilled kinds use `shelf_type` "fridge", wall shelf and end cap use "shelf". Each fixture copies its DEFS entry.
- **Expansion in 3D** (`expansion_view.gd`, `ExpansionView`): an annex east of the sales floor (x 6.1..12.1) is built once and switched on and off. Stage source: `Expansion.stage` (polled, plus `stage_bought`). Stage 1: east wall opens (plug removed, header and piers), floor, walls, ceiling, lights, 4 wall shelves (64 slots), second checkout lane (`checkout_counter_2.glb`). Stage 2: meat counter and deli case (15 fridge slots). Stage 3: two end caps (12 slots). Slot counts match `data/expansion.json`. Nav is re-baked on every change; the east neighbour building is hidden. `ExpansionView.force(n)` pins a stage for tests and shots.
- **Second lane**: `store["checkouts"]` lists active lanes. `Customer._pick_lane()` chooses the shortest open lane (unstaffed lanes count as closed once any lane is staffed). With the annex open, a hired cashier also staffs lane 2 (second wage each morning, `StoreState._staff_second_lane`).
- **Staff bodies** (`staff_body.gd`, `staff_director.gd`): stocker, cleaner and guard use `staff_<role>.glb` (cashier model with a hat as fallback), NavigationAgent3D movement, `Sim.staff.world_driven = true`. Stocker: `Staff.next_restock()` -> walks to the case -> carries it -> `Staff.complete_restock()` -> empties go to the bin. Cleaner walks to spills, mops, `Incidents.clean_spill`. Guard patrols (more waypoints when the annex is open) and chases caught thieves.
- **Incidents** (`incident_view.gd`): spill props (puddle GLB, wet-floor sign, "Mop up the spill" prompt for the player), slips (`Incidents.slip`), customers drop items (`try_spill`) and shoplift (`try_theft`; thief flees with a returned basket, a stopped thief freezes and the guard walks over), security cameras shown when `Incidents.camera`, flyer poster inside the window, red-and-yellow sale tags on shelves.
- **i18n**: all player-visible strings in `scripts/game` (except debug tools) go through `tr()`.
- Sounds wired: `spill`, `slip`, `shoplift_alarm`, `flyer_rustle`, `extension_construction`, `mop`.
- Tests and tools: `scripts/game/world_test.gd` (`-- --autostart --wtest`, 24 checks), 7 new shot views in `shot_tool.gd` (20 to 26).

## Public API
- `ExpansionView.sync()`, `.force(stage)`, `.current_stage()`, `.lane2()`, `.all_lanes()`; signal `stage_changed(stage)`. Reached via `store["expansion"]`.
- `CheckoutCounter.lane`, `.glb_path`, `.floor_rect`, `.is_open()`, `.is_staffed()`, `.lane_load()`.
- `StoreState.case_node(case_id) -> CaseBox`.
- `CustomerDirector.find_visit(visit_id)`; `Customer.slip()`, `.caught(by_guard)`.

## Verification (from the worktree)
- import: 0 SCRIPT ERROR
- `tests/run_tests.gd`: 62/62 passed
- `--autostart --itest`: 100 checks, 0 failed
- `--autostart --wtest`: 24 checks, 0 failed
- `--autostart --bot --days=7`: PASS 7 reports acknowledged
- `tools/validate_assets.gd`: 0 errors, 0 warnings
- Shots in the scratchpad `v3world` were looked at (annex, chilled counters, lane 2, staff and spill, sale tags).

## Not done / notes
- The agy extension building kit (`wall_opening`, `wall_extension`, `floor_extension`, `ceiling_extension`) is not used; the annex shell is built from boxes with the store materials.
- Lane 2 has no separate hire button: its cashier follows the lane 1 cashier. Lane 2 can also be worked by the player.
- `tr()` labels built once (door sign, lock cards, checkout displays) do not refresh on a live language switch until the next change of their text.
- Achievement toasts and the phone tabs belong to Lead-UI.
- `test_planner_and_tick_budget` is a timing test and failed once under load; it passes when the machine is idle.
