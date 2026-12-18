extends "res://tests/test_case.gd"

class TestSaveProvider extends RefCounted:
	var pos := Vector3(2.125, 1.0, -0.3)

	func to_save() -> Dictionary:
		return {"position": pos}

	func from_save(d: Dictionary) -> void:
		pos = d.position


func _snapshot() -> Dictionary:
	var result := {}
	for key: String in Sim.SYSTEMS:
		result[key] = Sim.get_node("/root/" + key).to_save()
	return result


func _unused_slot() -> int:
	var slot := -OS.get_process_id()
	while SaveGame.has_save(slot) or FileAccess.file_exists("user://save_%d.json.tmp" % slot):
		slot -= 1
	return slot


func test_round_trip_and_replay() -> void:
	var slot := _unused_slot()
	var path := "user://save_%d.json" % slot
	assert_true(not SaveGame.has_save(slot))
	var fixture := TestSaveProvider.new()
	SaveGame.register_provider("fixture", fixture)
	var pos := fixture.pos
	Inventory.register_slot("test", "shelf", Vector3(0.4, 0.45, 0.5))
	var box := Inventory.create_case("pasta_500", 6, "floor")
	Inventory.place_from_case("test", box, 3)
	Inventory.set_price("pasta_500", 149)
	Orders.place_order([{"product_id": "pasta_500", "cases": 2}], false)
	Economy.record_sale("pasta_500", 1, 149, 80)
	for id: String in Catalog.all_ids():
		Economy.record_sale(id, 1, 99, 50)
	Population.customer_due.connect(Population.resolve_virtual)
	Clock.advance(250)
	var before := _snapshot()
	assert_true(SaveGame.save_game(slot))
	assert_true(SaveGame.has_save(slot))
	assert_true(SaveGame.save_game(slot))
	assert_true(not FileAccess.file_exists(path + ".tmp"))
	Clock.advance(1440)
	var after := _snapshot()
	Sim.new_game(901)
	fixture.pos = Vector3.ZERO
	assert_true(SaveGame.load_game(slot), "load saved game")
	assert_eq(fixture.pos, pos)
	var restored := _snapshot()
	for key: String in before:
		assert_eq(restored[key], before[key], key)
	Clock.advance(1440)
	var replay := _snapshot()
	for key: String in after:
		assert_eq(replay[key], after[key], key + " replay")
	Population.customer_due.disconnect(Population.resolve_virtual)
	DirAccess.remove_absolute(path)


func test_reject_corruption_without_mutation() -> void:
	var slot := _unused_slot()
	var path := "user://save_%d.json" % slot
	assert_true(not SaveGame.load_game(slot))
	for text: String in ["{", '{"version":2}', '{"version":1,"data":{},"checksum":"x"}']:
		var file := FileAccess.open(path, FileAccess.WRITE)
		file.store_string(text)
		file.close()
		assert_true(not SaveGame.load_game(slot))
		assert_eq(Economy.cash_cents, 500000)
	DirAccess.remove_absolute(path)
