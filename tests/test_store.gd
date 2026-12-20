extends "res://tests/test_case.gd"

const Book := preload("res://scripts/sim/ledger.gd")
const PASTA := "pasta_500"
const MILK := "milk_1l"


func test_capacity_and_placement() -> void:
	Inventory.register_slot("a", "shelf", Vector3(0.28, 0.2, 0.15))
	assert_eq(Inventory.slot_capacity("a", PASTA), 6)
	assert_eq(Inventory.slot_capacity("a", MILK), 0)
	var box := Inventory.create_case(PASTA, 12, "dock")
	var other := Inventory.create_case("spaghetti_500", 2, "floor")
	var cold := Inventory.create_case(MILK, 4, "carried")
	assert_eq(Inventory.place_from_case("a", cold, 1), 0)
	assert_eq(Inventory.place_from_case("a", box, 2), 2)
	Inventory.register_slot("a", "shelf", Vector3.ONE)
	assert_eq(Inventory.place_from_case("a", other, 1), 0)
	assert_eq(Inventory.place_from_case("a", box, 20), 4)
	assert_eq(Inventory.place_from_case("a", box, 1), 0)
	assert_eq(Inventory.units_in_cases(PASTA), 6)
	assert_eq(Inventory.units_on_shelves(PASTA), 6)
	assert_eq(Inventory.slots_with(PASTA), PackedStringArray(["a"]))
	assert_eq(Inventory.take_from_slot_to_case("a", other, 2), 0)
	assert_eq(Inventory.take_from_slot_to_case("a", box, 6), 6)
	assert_eq(Inventory.get_slot("a").product_id, "")
	assert_eq(Inventory.take_front_unit("a"), {})
	assert_eq(Inventory.get_case(box).units[0], 9999)


func test_fifo_and_expiry() -> void:
	Inventory.register_slot("cold", "fridge", Vector3.ONE)
	var first := Inventory.create_case(MILK, 4, "backroom")
	Inventory.place_from_case("cold", first, 4)
	Clock.advance(1440)
	var second := Inventory.create_case(MILK, 3, "backroom")
	Inventory.place_from_case("cold", second, 3)
	assert_eq(Inventory.get_slot("cold").units, [7, 7, 7, 7, 8, 8, 8])
	assert_eq(Inventory.take_front_unit("cold"), {"product_id": MILK, "expiry_day": 7})
	var empty := Inventory.create_case("", 0, "floor")
	assert_eq(Inventory.take_from_slot_to_case("cold", empty, 1), 1)
	assert_eq(Inventory.get_case(empty).units, [7])
	Clock.advance(5 * 1440)
	assert_eq(Inventory.expired_count("cold"), 0)
	Clock.advance(1440)
	assert_eq(Inventory.expired_count("cold"), 2)
	assert_eq(Inventory.remove_expired("cold"), 2)
	assert_eq(Economy.today().waste_cents, 2 * Market.unit_cost(MILK))
	assert_eq(Inventory.get_slot("cold").units, [8, 8, 8])


func test_case_lifecycle_and_prices() -> void:
	var events := []
	Inventory.case_created.connect(func(id: String) -> void: events.append(id), CONNECT_ONE_SHOT)
	Inventory.case_changed.connect(func(id: String) -> void: events.append(id), CONNECT_ONE_SHOT)
	Inventory.case_removed.connect(func(id: String) -> void: events.append(id), CONNECT_ONE_SHOT)
	var box := Inventory.create_case(PASTA, 3, "dock")
	Inventory.set_case_location(box, "carried")
	assert_eq(Inventory.get_case(box).location, "carried")
	Inventory.remove_case(box)
	assert_eq(events, [box, box, box])
	assert_true(Inventory.cases().is_empty())
	assert_eq(Inventory.get_price(PASTA), Market.reference_price(PASTA))
	Inventory.set_price(PASTA, 229)
	assert_eq(Inventory.get_price(PASTA), 229)


func test_orders_out_of_sequence() -> void:
	var lines := [{"product_id": PASTA, "cases": 1}]
	var price := Market.case_cost(PASTA)
	assert_eq(Orders.offers().size(), Catalog.all_ids().size())
	assert_eq(Orders.quote(lines, false), {"subtotal": price, "total": price + 1500,
		"delivery_fee": 1500, "eta_minute": 1860})
	assert_true(not Orders.place_order(lines, true).ok)
	var morning := Orders.place_order(lines, false)
	Clock.advance(60)
	var express := Orders.place_order(lines, true)
	assert_true(express.ok and morning.ok)
	assert_eq(express.total, price + 4000)
	assert_eq(Orders.pending().size(), 2)
	lines[0].cases = 16
	assert_eq(Orders.quote(lines, false).delivery_fee, 0)
	var deliveries := []
	var track := func(id: String, boxes: PackedStringArray) -> void: deliveries.append([id, boxes.size()])
	Orders.delivery_arrived.connect(track)
	Clock.advance(119)
	assert_true(Inventory.cases().is_empty())
	Clock.advance(1)
	assert_eq(deliveries, [[express.order_id, 1]])
	Clock.advance(1259)
	assert_eq(Inventory.units_in_cases(PASTA), 12)
	Clock.advance(1)
	Orders.delivery_arrived.disconnect(track)
	assert_eq(deliveries.back(), [morning.order_id, 1])
	assert_eq(Inventory.units_in_cases(PASTA), 24)
	assert_eq(Inventory.get_case(Inventory.cases()[0]).location, "dock")
	assert_true(Orders.pending().is_empty())


func test_invalid_cart_is_atomic() -> void:
	var cash := Economy.cash_cents
	for lines: Array in [[], [{}], [{"product_id": MILK, "cases": 1}],
			[{"product_id": PASTA, "cases": -2}], [{"product_id": PASTA, "cases": 10000}],
			[{"product_id": PASTA, "cases": 1}, {"product_id": "bad", "cases": 2}]]:
		assert_true(not Orders.place_order(lines, false).ok)
	assert_eq(Economy.cash_cents, cash)
	assert_eq(Orders.pending(), [])


func test_ledger_and_daily_close() -> void:
	var reports := []
	Economy.day_report_ready.connect(func(r: Dictionary) -> void: reports.append(r), CONNECT_ONE_SHOT)
	assert_true(Economy.spend(10000, "stock"))
	assert_true(Economy.spend(1500, "delivery"))
	Economy.record_sale(PASTA, 3, 160, 85)
	Economy.record_sale(MILK, 1, 130, 70)
	Economy.record_sale(PASTA, 2, 150, 85)
	Economy.record_customer()
	Economy.record_waste(MILK, 2, 70)
	Economy.record_lost_sale(PASTA, "stockout")
	Reputation.add_satisfaction(1.0)
	var book := Book.new()
	book.restore(Economy.today())
	assert_eq(book.profit(), 910 - 495 - 140 - 1500)
	Clock.advance(1439 - Clock.minutes)
	var r: Dictionary = reports[0]
	assert_eq([r.day, r.revenue, r.cogs, r.gross_profit], [1, 910, 495, 415])
	assert_eq([r.expenses.rent, r.expenses.utilities], [9000, 3100])
	assert_eq(r.net_profit, book.profit() - 12100)
	assert_eq(r.cash_end, 500000 - 10000 - 1500 + 910 - 12100)
	assert_eq([r.customers, r.items_sold, r.lost_sales.stockout], [1, 6, 1])
	assert_eq(r.top_products[0], {"id": PASTA, "qty": 5, "revenue": 780})
	assert_true(r.reputation_delta > 0.0)
	assert_eq(Economy.today().revenue, 0)


func test_credit_limit_level_and_tax() -> void:
	assert_true(Economy.can_afford(550000))
	assert_true(not Economy.spend(550001, "stock"))
	assert_true(not Economy.spend(-1, "stock"))
	Economy.earn(300000, "loan")
	assert_eq(Economy.xp, 0)
	Economy.record_sale(PASTA, 1000, 250, 100)
	assert_eq(Economy.store_level, 2)
	assert_true(Catalog.is_unlocked(MILK))
	var reports := []
	var track := func(r: Dictionary) -> void: reports.append(r)
	Economy.day_report_ready.connect(track)
	Clock.advance(7 * 1440 - Clock.minutes)
	Economy.day_report_ready.disconnect(track)
	assert_eq(reports.size(), 7)
	assert_eq(reports[6].expenses.tax, roundi((150000 - 7 * 12100) * 0.18))


func test_returns_and_disposal_conserve_expiry() -> void:
	Inventory.register_slot("full", "fridge", Catalog.unit_size(MILK))
	Inventory.register_slot("spare", "fridge", Catalog.unit_size(MILK))
	var initial := Inventory.create_case(MILK, 4, "floor")
	Inventory.place_from_case("full", initial, 1)
	var picked := Inventory.take_front_unit("full")
	Clock.advance(2 * 1440)
	assert_eq(Inventory.return_unit(MILK, picked.expiry_day), "full")
	assert_eq(Inventory.get_slot("full").units, [7])
	assert_eq(Inventory.return_unit(MILK, 7), "spare")
	var overflow := Inventory.return_unit(MILK, 7)
	assert_eq(Inventory.get_case(overflow).units, [7])
	assert_eq(Inventory.return_unit(MILK, 9), overflow)
	assert_eq(Inventory.get_case(overflow).units, [7, 9])
	Inventory.set_case_location(overflow, "carried")
	Clock.advance(5 * 1440)
	assert_eq(Inventory.expired_count(overflow), 1)
	assert_eq(Inventory.dispose_expired(overflow), 1)
	assert_eq(Inventory.dispose_expired(overflow), 0)
	assert_eq(Inventory.get_case(overflow).units, [9])
	assert_eq(Inventory.dispose_expired("full"), 1)
	assert_eq(Inventory.get_slot("full").product_id, "")
	assert_eq(Inventory.dispose_expired("full"), 0)
	assert_eq(Inventory.dispose_expired("missing"), 0)
	assert_eq(Economy.today().waste_cents, 2 * Market.unit_cost(MILK))


func test_baguette_full_price_then_markdown_then_waste() -> void:
	var pid := "baguette"
	var cid := Inventory.create_case(pid, 1, "dock")
	var expiry: int = Inventory.get_case(cid).units[0]
	assert_eq(expiry, 3)
	var visit := {"price_sensitivity": 7.0, "popularity_mod": 2.0}
	var price := Market.reference_price(pid)
	for day: int in range(1, 5):
		var left := expiry - Clock.day()
		assert_eq(Market.will_buy(visit, pid, price, left), day == 1)
		assert_eq(Market.will_buy(visit, pid, roundi(price * 0.7), left), day < 4)
		assert_eq(Inventory.dispose_expired(cid), int(day == 4))
		Clock.advance(1440)


func test_all_products_fit_their_rendered_slots() -> void:
	var checked := 0
	for kind: String in Fixture.DEFS:
		var fixture := Fixture.new().setup(kind, kind)
		fixture.register_slots()
		for pid: String in Catalog.all_ids():
			if Catalog.get_product(pid).shelf_type != kind:
				continue
			checked += 1
			var sid: String = fixture.slot_ids()[0]
			var capacity := Inventory.slot_capacity(sid, pid)
			assert_true(capacity > 0, pid)
			var cid := Inventory.create_case(pid, capacity + 1, "dock")
			assert_eq(Inventory.place_from_case(sid, cid, capacity + 1), capacity, pid)
			var display: MultiMeshInstance3D = fixture._mm[sid]
			assert_eq(display.multimesh.instance_count, capacity, pid)
			Inventory.reset_new_game()
			fixture.register_slots()
		if kind == "shelf":
			assert_eq(Inventory.slot_capacity("shelf:0:0", PASTA), 32)
			assert_eq(Inventory.slot_layout("shelf:0:0", "chocolate_bar"), Vector3i(3, 3, 7))
			assert_eq(Inventory.slot_layout("shelf:0:0", "missing"), Vector3i.ZERO)
		fixture.free()
	assert_eq(checked, Catalog.all_ids().size())


func test_overfull_save_becomes_dated_cases_once() -> void:
	Inventory.register_slot("cold", "fridge", Catalog.unit_size(MILK))
	var saved := Inventory.to_save()
	var units: Array[int] = [7, 7, 7, 7, 7, 8, 8, 8, 8, 8, 8, 8, 8, 8]
	saved.slots.cold.product_id = MILK
	saved.slots.cold.units = units.duplicate()
	Inventory.from_save(saved)
	assert_eq(Inventory.cases().size(), 2)
	var restored: Array = Inventory.get_slot("cold").units
	assert_eq(restored, [7])
	for key: String in Inventory.cases():
		var box := Inventory.get_case(key)
		assert_true(box.units.size() <= Catalog.get_product(MILK).case_units)
		restored.append_array(box.units)
	assert_eq(restored, units)
	var migrated := Inventory.to_save()
	Inventory.from_save(migrated)
	assert_eq(Inventory.to_save(), migrated)


func test_default_price_refresh_at_season_change() -> void:
	var pid := "water_1_5l"
	for id: String in [pid, PASTA]:
		Inventory.register_slot(id, "shelf", Vector3.ONE)
		Inventory.place_from_case(id, Inventory.create_case(id, 1, "dock"), 1)
	Inventory.set_price(PASTA, 201)
	Clock.advance(14 * 1440 - Clock.minutes - 1)
	var before := Inventory.get_price(pid)
	var refreshes := {}
	var on_refresh := func(sid: String) -> void: refreshes[sid] = Inventory.get_price(sid)
	Inventory.slot_changed.connect(on_refresh)
	Clock.advance(1)
	Inventory.slot_changed.disconnect(on_refresh)
	assert_true(before != Market.reference_price(pid))
	assert_eq(refreshes, {pid: Market.reference_price(pid)})
	assert_eq(Inventory.get_price(PASTA), 201)


func _opening_slots() -> Array[Dictionary]:
	var slots: Array[Dictionary] = []
	for name: String in StoreBuilder.FIXTURE_CATEGORY:
		var category: String = StoreBuilder.FIXTURE_CATEGORY[name]
		var kind := "fridge" if name.begins_with("F") else "shelf"
		if category in ["produce", "bakery", "frozen"]:
			continue  # No day-one products on these fixtures.
		var fixture := Fixture.new()
		fixture.def = Fixture.DEFS[kind]
		fixture.fixture_name = name
		for sid: String in fixture.slot_ids():
			Inventory.register_slot(sid, kind, fixture.slot_rect(sid).size)
			slots.append({"slot_id": sid, "category": category})
		fixture.free()
	return slots


func test_starter_plan_budgets_by_product_including_pallet() -> void:
	for seed_value: int in [13, 42, 620165212]:
		Sim.new_game(seed_value)
		var slots := _opening_slots()
		var demand := Population.planned_quantities()
		var before := Inventory.to_save()
		var rng := Sim.to_save()
		var rows := Inventory.starter_plan(slots)
		assert_eq(rows, Inventory.starter_plan(slots))
		assert_eq(Inventory.to_save(), before)
		assert_eq(Sim.to_save(), rng)
		var totals := {}
		var used := {}
		var room := {}
		var dock := {}
		for row: Dictionary in rows:
			var sid: String = row.slot_id
			var pid: String = row.product_id
			assert_true(Catalog.is_unlocked(pid) and row.units > 0, pid)
			totals[pid] = totals.get(pid, 0) + row.units
			if sid == "":
				assert_eq(row.units, Catalog.get_product(pid).case_units)
				assert_true(not dock.has(pid))
				dock[pid] = row.units
			else:
				assert_true(not used.has(sid), sid)
				used[sid] = pid
				var capacity := Inventory.slot_capacity(sid, pid)
				assert_true(row.units <= capacity, sid)
				room[pid] = maxi(room.get(pid, 0), capacity - row.units)
		assert_eq(totals.size(), 33)
		assert_true(dock.size() >= 4 and dock.size() <= 6 and dock.has("water_1_5l"))
		for pid: String in dock:
			assert_true(room[pid] >= dock[pid], pid)
		for pid: String in totals:
			assert_eq(totals[pid], maxi(1, ceili(1.5 * demand.get(pid, 0))), pid)
		assert_true(used.size() > totals.size(), "Some products span several facings")


func test_starter_plan_skips_duplicate_and_occupied_slots() -> void:
	Inventory.register_slot("a", "shelf", Catalog.unit_size(PASTA))
	Inventory.register_slot("b", "shelf", Catalog.unit_size(PASTA))
	Inventory.place_from_case("b", Inventory.create_case(PASTA, 1, "floor"), 1)
	assert_eq(Inventory.starter_plan(["a", "a", "b", "absent"]),
		[{"slot_id": "a", "product_id": PASTA, "units": 1}])
