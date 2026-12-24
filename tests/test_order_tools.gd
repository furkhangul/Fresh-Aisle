extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")
const PASTA := "pasta_500"
const RICE := "rice_1kg"


func test_repeat_combines_paid_orders_by_placement_day() -> void:
	var lines := [{"product_id": PASTA, "cases": 2}, {"product_id": RICE, "cases": 1}]
	assert_true(not Orders.place_order(lines, true).ok)
	assert_true(Orders.place_order(lines, false).ok)
	lines[0].cases = 1
	Clock.advance(60)
	assert_true(Orders.place_order([lines[0]], true).ok)
	assert_eq(Orders.reorder_yesterday(), [])
	var changes := []
	var on_change := func() -> void: changes.append(Orders.reorder_yesterday())
	Orders.reorder_changed.connect(on_change)
	Clock.advance(Clock.DAY - Clock.minutes)
	var expected := [{"product_id": PASTA, "cases": 3}, {"product_id": RICE, "cases": 1}]
	assert_eq(changes, [expected])
	assert_eq(Orders.pending().size(), 1, "standard delivery still pending")
	Clock.advance(420)
	assert_true(Orders.pending().is_empty())
	var cash := Economy.cash_cents
	var cart := Orders.reorder_yesterday()
	assert_eq(cart, expected)
	assert_true(not Orders.quote(cart, false).has("error"))
	assert_eq(Economy.cash_cents, cash)
	assert_true(Orders.pending().is_empty())
	cart.clear()
	assert_eq(Orders.reorder_yesterday(), expected)
	Clock.advance(Clock.DAY)
	Orders.reorder_changed.disconnect(on_change)
	assert_eq(changes, [expected, []])
	assert_true(Orders.to_save().history.is_empty())


func test_repeat_removes_out_of_season_lines() -> void:
	Economy.store_level = 12
	Clock.minutes = 14 * Clock.DAY - 2
	assert_true(Orders.place_order([{"product_id": "flower_seeds", "cases": 1},
		{"product_id": PASTA, "cases": 1}], false).ok)
	Clock.advance(2)
	assert_eq(Orders.reorder_yesterday(), [{"product_id": PASTA, "cases": 1}])


func test_order_history_save_load_and_legacy_default() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	var first := [{"product_id": PASTA, "cases": 1}]
	var second := [{"product_id": RICE, "cases": 2}]
	assert_true(Orders.place_order(first, false).ok)
	Clock.advance(Clock.DAY)
	assert_true(Orders.place_order(second, false).ok)
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(13)
	assert_true(Orders.to_save().history.is_empty())
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_eq(Orders.reorder_yesterday(), first)
	Clock.advance(Clock.DAY)
	assert_eq(Orders.reorder_yesterday(), second)
	var legacy := Orders.to_save()
	legacy.erase("history")
	assert_true(Orders.validate_history(legacy, Clock.day()))
	Orders.from_save(legacy)
	assert_eq(Orders.reorder_yesterday(), [])
	for history: Variant in [[], {1: {PASTA: 1}}, {4: {PASTA: 1}}, {2: {"bad": 1}}, {2: {PASTA: -1}}]:
		assert_true(not Orders.validate_history({"history": history}, Clock.day()))


func test_suggest_tracks_market_without_setting_price() -> void:
	Inventory.set_price(PASTA, 229)
	assert_eq(Pricing.suggest(PASTA), 169)
	assert_eq(Pricing.suggest("carrot"), 19)
	assert_eq(Pricing.suggest("unknown"), 0)
	for id: String in Catalog.all_ids():
		var suggested := Pricing.suggest(id)
		assert_eq(suggested % 10, 9, id)
		assert_near(suggested, Market.reference_price(id) * 1.05, 5.0)
	Market.inflation_index = 1.2
	assert_eq(Pricing.suggest(PASTA), 199)
	assert_eq(Inventory.regular_price(PASTA), 229)


func test_market_refreshes_suggestions_once_per_boundary() -> void:
	var days := []
	var observed := func() -> void: days.append([Clock.day(), Pricing.suggest(PASTA)])
	Market.reference_prices_changed.connect(observed)
	Clock.advance(14 * Clock.DAY - Clock.minutes)
	Market.reference_prices_changed.disconnect(observed)
	assert_eq(days.size(), 2)
	assert_eq(days[0][0], 8)
	assert_eq(days[1], [15, Pricing.suggest(PASTA)])
