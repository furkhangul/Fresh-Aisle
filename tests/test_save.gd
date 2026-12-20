extends "res://tests/test_case.gd"

class TestSaveProvider extends RefCounted:
	var pos := Vector3(2.125, 1.0, -0.3)
	var active_id := ""
	var progress := {}

	func to_save() -> Dictionary:
		if active_id != "":
			Population.set_visit_progress(active_id, progress)
		return {"position": pos}

	func validate_save(d: Dictionary) -> bool:
		return d.get("position") is Vector3 and d.position.is_finite()

	func from_save(d: Dictionary) -> void:
		pos = d.position


func _snapshot() -> Dictionary:
	var result := {}
	for key: String in Sim.SYSTEMS:
		result[key] = Sim.get_node("/root/" + key).to_save()
	return result


func _unused_slot() -> int:
	var slot := -OS.get_process_id()
	while true:
		var path := "user://save_%d.json" % slot
		var used := false
		for suffix: String in ["", ".tmp", ".bak", ".bak.tmp"]:
			if FileAccess.file_exists(path + suffix) or DirAccess.dir_exists_absolute(path + suffix):
				used = true
				break
		if not used:
			return slot
		slot -= 1
	return slot


func _cleanup(path: String) -> void:
	for suffix: String in ["", ".tmp", ".bak", ".bak.tmp"]:
		if FileAccess.file_exists(path + suffix):
			DirAccess.remove_absolute(path + suffix)


func _write(path: String, state: Dictionary) -> void:
	var payload := Marshalls.variant_to_base64(state)
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(JSON.stringify({"version": 1, "checksum": payload.sha256_text(), "data": payload}))
	file.close()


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
	_cleanup(path)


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
		assert_true(not SaveGame.validate(slot).ok)
		assert_true(not SaveGame.save_game(slot), "preserve unreadable primary")
		assert_eq(FileAccess.get_file_as_string(path), text)
	_cleanup(path)


func test_backup_and_failed_replacement() -> void:
	var slot := _unused_slot()
	var path := "user://save_%d.json" % slot
	var first := _snapshot()
	assert_true(SaveGame.save_game(slot))
	assert_eq(SaveGame.validate(slot), {"ok": true, "error": ""})
	assert_true(SaveGame.validate_backup(slot).ok)
	var original := FileAccess.get_file_as_string(path)
	Economy.earn(110, "loan")
	assert_true(SaveGame.save_game(slot))
	assert_eq(FileAccess.get_file_as_string(path + ".bak"), original)
	var latest := FileAccess.get_file_as_string(path)
	assert_true(latest != original)
	# A failed backup write must abort before the primary is replaced.
	assert_eq(DirAccess.make_dir_absolute(path + ".bak.tmp"), OK)
	Economy.earn(220, "loan")
	assert_true(not SaveGame.save_game(slot))
	assert_eq(DirAccess.remove_absolute(path + ".bak.tmp"), OK)
	assert_true(not FileAccess.file_exists(path + ".tmp"))
	assert_eq(FileAccess.get_file_as_string(path), latest)
	assert_eq(FileAccess.get_file_as_string(path + ".bak"), original)
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string("{bad")
	file.close()
	assert_true(not SaveGame.load_game(slot))
	assert_true(not SaveGame.save_game(slot))
	assert_true(SaveGame.load_backup(slot))
	assert_eq(_snapshot(), first)
	assert_eq(FileAccess.get_file_as_string(path), "{bad")
	_cleanup(path)


func test_reject_nested_errors_before_applying() -> void:
	var slot := _unused_slot()
	var path := "user://save_%d.json" % slot
	var box := Inventory.create_case("milk_1l", 2, "dock")
	Orders.place_order([{"product_id": "pasta_500", "cases": 1}], false)
	var original := _snapshot()
	var fixture := TestSaveProvider.new()
	SaveGame.register_provider("fixture", fixture)
	for defect: String in ["stock", "bill", "resident", "order", "duplicate", "pose", "progress",
			"visit", "provider", "metrics", "picks", "scans", "tender", "expiry", "cash", "sales"]:
		var data := original.duplicate(true)
		data.Sim.seed = 7
		var scene := {"cases": {}, "cashier": false}
		var providers := {"scene": scene}
		var pop: Dictionary = data.Population
		var first: Dictionary = pop.queue[0].visit
		match defect:
			"stock": data.Inventory.cases[box].units[0] = -1
			"bill": data.Economy.ledger.expenses.erase("wages")
			"cash": data.Economy.cash = 123
			"sales": data.Economy.ledger.items_sold = 1
			"resident": pop.people[0].household = pop.homes.size()
			"order": data.Orders.pending[0].lines[0].product_id = "missing"
			"duplicate": pop.active[first.visit_id] = first
			"pose": scene.player = [1, 2, NAN, 3]
			"progress": pop.progress[first.visit_id] = {"basket": [], "remaining": []}
			"visit": first.list[0].qty = 0
			"provider": providers.fixture = {"position": "broken"}
			"metrics":
				data.Economy.ledger.losses = {"visits": 0, "lines": 0, "units": 0, "denied": 0,
					"by_visit": {}, "by_product": {"milk_1l": {"price": []}}}
			"picks": data.Economy.ledger.picks = "bad"
			"scans", "tender", "expiry":
				pop.queue.pop_front()
				pop.active[first.visit_id] = first
				var item := {"product_id": first.list[0].product_id, "price": 100, "expiry": 9999}
				var progress := {"basket": [item], "remaining": []}
				pop.progress[first.visit_id] = progress
				if defect == "scans":
					progress.scanned = 2
				elif defect == "tender":
					progress.tender = -1
				else:
					item.expiry = 0
		_write(path, {"systems": data, "providers": providers})
		var status := SaveGame.validate(slot)
		assert_true(not status.ok and not status.error.is_empty(), defect)
		assert_true(not SaveGame.load_game(slot), defect)
		assert_eq(_snapshot(), original, defect)
	_cleanup(path)


func _admit() -> Dictionary:
	var entry: Dictionary = Population.to_save().queue[0]
	Clock.advance(entry.time - Clock.minutes)
	Population.spawned(entry.visit.visit_id)
	return entry.visit


func test_release_legacy_orphan() -> void:
	var slot := _unused_slot()
	var path := "user://save_%d.json" % slot
	var visit := _admit()
	assert_true(Population.is_active(visit.visit_id))
	var data := _snapshot()
	data.Population.erase("progress")
	_write(path, {"systems": data, "providers": {}})
	assert_true(SaveGame.validate(slot).ok)
	assert_true(SaveGame.load_game(slot))
	assert_eq(Population.in_store, 0)
	assert_true(Population.active_visits_for_restore().is_empty())
	assert_eq(Economy.to_save(), data.Economy)
	assert_eq(Inventory.to_save(), data.Inventory)
	_cleanup(path)


func test_mid_payment_resume_once() -> void:
	var slot := _unused_slot()
	var path := "user://save_%d.json" % slot
	var visit := _admit()
	var id: String = visit.visit_id
	var pid: String = visit.list[0].product_id
	var price := Inventory.get_price(pid)
	Inventory.register_slot("source", Catalog.get_product(pid).shelf_type, Vector3.ONE)
	var box := Inventory.create_case(pid, 1, "dock")
	assert_eq(Inventory.place_from_case("source", box, 1), 1)
	var unit := Inventory.take_front_unit("source")
	var snapshot := {"basket": [{"product_id": pid, "price": price, "expiry": unit.expiry_day}],
		"remaining": [], "tender": 5000, "scanned": 1}
	assert_true(not Population.set_visit_progress("unknown", snapshot))
	var fixture := TestSaveProvider.new()
	fixture.active_id = id
	fixture.progress = snapshot
	SaveGame.register_provider("fixture", fixture)
	assert_true(Population.active_visits_for_restore().is_empty())
	var cash := Economy.cash_cents
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(7)
	assert_true(SaveGame.load_game(slot))
	assert_eq(Population.in_store, 1)
	assert_eq(Inventory.units_on_shelves(pid), 0)
	var visits := Population.active_visits_for_restore()
	assert_eq(visits.size(), 1)
	if not visits.is_empty():
		assert_eq(visits[0].visit_id, id)
		assert_eq(visits[0].progress, snapshot)
		visits[0].progress.basket.clear()
		assert_eq(Population.active_visits_for_restore()[0].progress, snapshot)
	# The scene gates settlement on the unresolved visit, including repeated callbacks.
	for attempt: int in 2:
		if Population.is_active(id):
			Economy.record_sale(pid, 1, price, Market.unit_cost(pid))
			Population.report_visit(id, {"paid": price, "bought": [{"product_id": pid, "qty": 1, "price": price}],
				"missing": PackedStringArray(), "too_expensive": PackedStringArray(), "expired_seen": 0,
				"queue_minutes": 0.0, "cleanliness": 1.0, "change_error": 0, "left_angry": false})
	assert_eq(Economy.cash_cents, cash + price)
	assert_eq(Economy.today().customers, 1)
	assert_eq(Population.in_store, 0)
	assert_true(Population.active_visits_for_restore().is_empty())
	_cleanup(path)
