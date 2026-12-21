extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")


func test_card_tiers_rebate_and_program_pause() -> void:
	var program := Sim.loyalty
	var person := Population.resident(0)
	var initial: float = person.loyalty
	assert_true(not program.enroll(0))
	assert_eq(program.card(0), {})
	program.set_enabled(true)
	assert_true(not program.enroll(-1))
	assert_true(not program.enroll(Population.residents().size()))
	assert_true(program.enroll(0))
	assert_true(not program.enroll(0))
	assert_eq(program.card(0), {"points": 0, "tier": 0, "discount_pct": 1})
	program.on_paid(person, 2499)
	assert_eq(program.card(0).points, 24)
	program.on_paid(person, 1)
	assert_eq(program.card(0), {"points": 25, "tier": 1, "discount_pct": 3})
	assert_eq(Economy.today().expenses.loyalty, 25)
	program.on_paid(person, 5000)
	assert_eq(program.card(0), {"points": 75, "tier": 2, "discount_pct": 5})
	assert_true(person.loyalty > initial and person.loyalty <= 1.0)
	program.set_enabled(false)
	program.on_paid(person, 200)
	assert_eq(program.summary(), {"enabled": false, "members": 1, "points": 75})
	assert_eq(Economy.today().expenses.loyalty, 175)
	program.set_enabled(true)
	program.on_paid(person, 200)
	assert_eq(Economy.today().expenses.loyalty, 185)
	assert_eq(program.card(0).points, 77)


func test_repeat_visit_is_rewarded_only_once() -> void:
	Sim.loyalty.set_enabled(true)
	var entry: Dictionary = Population.to_save().queue[0]
	Clock.advance(entry.time - Clock.minutes)
	var visit: Dictionary = entry.visit
	Population.spawned(visit.visit_id)
	var outcome := {"bought": [{"product_id": visit.list[0].product_id, "qty": 1, "price": 599}],
		"missing": PackedStringArray(), "too_expensive": PackedStringArray(), "expired_seen": 0,
		"queue_minutes": 0.0, "cleanliness": 1.0, "paid": 599, "change_error": 0, "left_angry": false}
	Economy.record_sale(visit.list[0].product_id, 1, 599, 100)
	Population.report_visit(visit.visit_id, outcome)
	Population.report_visit(visit.visit_id, outcome)
	assert_eq(Sim.loyalty.card(visit.resident_id).points, 5)
	assert_eq(Economy.today().expenses.loyalty, 6)
	assert_eq(Economy.today().net_profit, 493)
	assert_eq(Economy.today().customers, 1)


func _stock(id: String, qty: int, sid: String) -> void:
	Inventory.register_slot(sid, Catalog.get_product(id).shelf_type, Vector3.ONE)
	var box := Inventory.create_case(id, qty, "dock")
	assert_eq(Inventory.place_from_case(sid, box, qty), qty)


func test_pickup_quote_and_all_or_nothing_sale() -> void:
	var received := []
	Sim.pickups.order_received.connect(func(order: Dictionary) -> void:
		received.append(order), CONNECT_ONE_SHOT)
	_stock("pasta_500", 3, "dry")
	_stock("rice_1kg", 3, "rice")
	Inventory.set_price("pasta_500", 9999999)
	Clock.advance(540 - Clock.minutes)
	assert_eq(received, Sim.pickups.pending())
	var order: Dictionary = received[0]
	assert_eq(order.channel, "online")
	assert_eq(order.deadline, Clock.minutes + 120)
	assert_eq(order.lines.size(), 2)
	assert_eq(Sim.pickups.news().size(), 1)
	var units := 0
	var cogs := 0
	var total := 0
	for line: Dictionary in order.lines:
		units += line.qty
		cogs += line.qty * Market.unit_cost(line.product_id)
		total += line.qty * roundi(Market.reference_price(line.product_id) * 1.10)
		Inventory.set_price(line.product_id, 1)
	assert_eq(order.total, total)
	var last: Dictionary = order.lines.back()
	var sid: String = Inventory.slots_with(last.product_id)[0]
	var box := Inventory.create_case("", 0, "dock")
	Inventory.take_from_slot_to_case(sid, box, 3)
	var before := Inventory.to_save()
	var cash := Economy.cash_cents
	assert_true(not Sim.pickups.fulfill(order.id))
	assert_eq(Inventory.to_save(), before)
	assert_eq(Economy.cash_cents, cash)
	Inventory.place_from_case(sid, box, 3)
	assert_true(Sim.pickups.fulfill(order.id))
	assert_true(not Sim.pickups.fulfill(order.id))
	assert_eq(Inventory.units_on_shelves("rice_1kg") + Inventory.units_on_shelves("pasta_500"), 6 - units)
	assert_eq(Economy.cash_cents, cash + total)
	assert_eq(Economy.today().cogs, cogs)
	assert_eq(Economy.today().customers, 1)
	assert_eq(Economy.today().items_sold, units)
	assert_eq(Sim.pickups.summary(), {"completed": 1, "missed": 0, "revenue": total})
	assert_eq(Sim.pickups.pending(), [])
	assert_eq(Sim.pickups.news(), PackedStringArray())


func test_pickup_expiry_save_round_trip_and_replay() -> void:
	Sim.loyalty.set_enabled(true)
	Sim.loyalty.on_paid(Population.resident(2), 3768)
	Clock.advance(540 - Clock.minutes)
	var files := SaveTests.new()
	var slot := files._unused_slot()
	var first: Dictionary = Sim.pickups.pending()[0]
	assert_true(SaveGame.save_game(slot))
	var missed := []
	Sim.pickups.order_expired.connect(func(id: String) -> void: missed.append(id), CONNECT_ONE_SHOT)
	var cash := Economy.cash_cents
	Clock.advance(119)
	assert_eq(Sim.pickups.pending(), [first])
	Clock.advance(1)
	assert_eq(missed, [first.id])
	assert_eq(Sim.pickups.summary().missed, 1)
	assert_eq(Sim.pickups.news().size(), 1)
	assert_true(not Sim.pickups.fulfill(first.id))
	assert_eq(Economy.cash_cents, cash)
	Clock.advance(120)
	var second: Dictionary = Sim.pickups.pending()[0]
	assert_eq(second.channel, "phone")
	assert_true(second.id != first.id)
	Sim.new_game(37)
	assert_eq(Sim.loyalty.card(2), {})
	assert_eq(Sim.pickups.summary().missed, 0)
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_eq(Sim.loyalty.card(2).points, 37)
	assert_eq(Sim.pickups.pending(), [first])
	Clock.advance(240)
	assert_eq(Sim.pickups.pending(), [second])
	var data := Sim.pickups.to_save()
	data.pending[0].lines[0].qty = -1
	assert_true(not Sim.pickups.validate_save(data))
	assert_eq(Sim.pickups.pending(), [second])
	assert_true(not Sim.loyalty.validate_save({"enabled": true, "spend": {1: -10}}))


func test_no_pickup_through_expired_stock_and_no_partial_signals() -> void:
	_stock("milk_1l", 1, "old")
	Clock.advance(7 * Clock.DAY)
	_stock("milk_1l", 1, "old")
	_stock("milk_1l", 1, "fresh")
	_stock("milk_1l", 1, "extra")
	var line := {"product_id": "milk_1l", "qty": 3}
	var snapshots := []
	var watch := func(_sid: String) -> void: snapshots.append(Inventory.units_on_shelves("milk_1l"))
	Inventory.slot_changed.connect(watch)
	assert_true(not Inventory.take_pickup([line]))
	assert_eq(snapshots, [])
	line.qty = 2
	assert_true(not Inventory.take_pickup([line, line]))
	assert_true(Inventory.take_pickup([line]))
	Inventory.slot_changed.disconnect(watch)
	assert_eq(snapshots, [2, 2])
	assert_eq(Inventory.get_slot("old").units, [7, 14])


func test_virtual_sales_share_the_card_program() -> void:
	Sim.loyalty.set_enabled(true)
	for id: String in Catalog.all_ids():
		if Catalog.is_available(id):
			_stock(id, 5, "virtual_" + id)
	Population.customer_due.connect(Population.resolve_virtual)
	Clock.advance(720 - Clock.minutes)
	Population.customer_due.disconnect(Population.resolve_virtual)
	var members: int = Sim.loyalty.summary().members
	assert_true(members > 0)
	assert_eq(members, Economy.today().customers)
	assert_true(Economy.today().expenses.loyalty > 0)
