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
