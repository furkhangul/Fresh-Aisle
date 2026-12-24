extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")
const PASTA := "pasta_500"
const RICE := "rice_1kg"


func test_low_stock_reserves_orders_rank_and_restore() -> void:
	var box := Inventory.create_case(PASTA, 9, "backroom")
	Inventory.register_slot("a", "shelf", Vector3.ONE)
	Inventory.register_slot("b", "shelf", Vector3.ONE)
	Inventory.place_from_case("a", box, 2)
	Inventory.place_from_case("b", box, 1)
	assert_eq(Sim.low_stock(), [])
	Inventory.take_front_unit("b")
	assert_true(Orders.place_order([{"product_id": RICE, "cases": 2},
		{"product_id": PASTA, "cases": 1}], false).ok)
	var rice: int = 2 * Catalog.get_product(RICE).case_units
	assert_eq(Sim.low_stock()[0].product_id, PASTA)
	Economy.record_lost_sale(RICE, "stockout", "v", 3)
	Economy.record_lost_sale(PASTA, "stockout", "v", 1)
	Economy.record_lost_sale(PASTA, "price", "v", 8)
	var expected := [
		{"product_id": RICE, "on_shelf": 0, "in_reserve": 0, "ordered": rice, "lost_units": 3},
		{"product_id": PASTA, "on_shelf": 2, "in_reserve": 6,
			"ordered": Catalog.get_product(PASTA).case_units, "lost_units": 1}]
	assert_eq(Sim.low_stock(), expected)
	var files := SaveTests.new()
	var slot := files._unused_slot()
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(17)
	assert_eq(Sim.low_stock(), [])
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_eq(Sim.low_stock(), expected)
	Clock.advance(Clock.DAY)
	assert_eq(Sim.low_stock()[1], {"product_id": RICE, "on_shelf": 0,
		"in_reserve": rice, "ordered": 0, "lost_units": 0})


func test_alert_excludes_carried_empty_and_spoiled_reserves() -> void:
	var box := Inventory.create_case("milk_1l", 4, "floor")
	Inventory.create_case(PASTA, 0, "backroom")
	assert_eq(Sim.low_stock(), [])
	Inventory.set_case_location(box, "carried")
	assert_eq(Sim.low_stock(), [])
	Inventory.set_case_location(box, "dock")
	Inventory.register_slot("cold", "fridge", Vector3.ONE)
	Inventory.place_from_case("cold", box, 3)
	assert_eq(Sim.low_stock(), [])
	Clock.advance(7 * Clock.DAY)
	assert_eq(Sim.low_stock(), [])
	Inventory.create_case("milk_1l", 1, "backroom")
	assert_eq(Sim.low_stock()[0].on_shelf, 0)
	assert_eq(Sim.low_stock()[0].in_reserve, 1)


func test_low_stock_signal_only_for_changed_rows() -> void:
	var events := []
	var on_change := func() -> void: events.append(Sim.low_stock())
	Sim.low_stock_changed.connect(on_change)
	var box := Inventory.create_case(PASTA, 3, "dock")
	assert_true(Sim._stock_pending)
	Sim._refresh_low_stock()
	Inventory.set_case_location(box, "backroom")
	Sim._refresh_low_stock()
	Inventory.remove_case(box)
	Sim._refresh_low_stock()
	Sim.low_stock_changed.disconnect(on_change)
	assert_eq(events.size(), 2)
	assert_eq(events.back(), [])
