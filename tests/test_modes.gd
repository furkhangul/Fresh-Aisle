extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")

# Exercise the actual three-slot picker against private files, including
# the absent and corrupt cases, without reading or writing the player's saves.
class Preview extends "res://scripts/autoload/save_game.gd":
	var files: Array[int] = []

	func _path(slot: int) -> String:
		return super._path(files[slot])


func test_difficulty_starting_cash_and_close() -> void:
	var balances := {"relaxed": [750000, 6750], "normal": [500000, 9000], "hard": [350000, 11250]}
	for mode: String in balances:
		Sim.new_game(42, {"difficulty": mode, "start_cash_cents": 1})
		assert_eq(Sim.difficulty, mode)
		assert_eq(Economy.cash_cents, balances[mode][0])
		assert_eq(Economy.today().cash_start, Economy.cash_cents)
		var reports: Array[Dictionary] = []
		Economy.day_report_ready.connect(func(r: Dictionary) -> void: reports.append(r), CONNECT_ONE_SHOT)
		Clock.advance(Clock.DAY - 1 - Clock.minutes)
		assert_eq(reports[0].expenses.rent, balances[mode][1])
		assert_eq(reports[0].expenses.utilities, 3100)


func test_pending_options_consumed_once_and_cash_bounds() -> void:
	var settings := {"difficulty": "hard", "sandbox": true, "start_cash_cents": 123456, "store_name": "  Küçük 🌿  "}
	Sim.configure_new_game(settings)
	settings.start_cash_cents = 0
	Sim.new_game(7)
	assert_eq([Sim.store_name, Sim.sandbox, Sim.difficulty, Economy.cash_cents], ["Küçük 🌿", true, "hard", 123456])
	Sim.new_game(7)
	assert_eq([Sim.store_name, Sim.sandbox, Sim.difficulty, Economy.cash_cents], ["Fresh Aisle", false, "normal", 500000])
	Sim.new_game(7, {"sandbox": true, "start_cash_cents": -5, "difficulty": "bad", "store_name": "  "})
	assert_eq([Sim.store_name, Sim.difficulty, Economy.cash_cents], ["Fresh Aisle", "normal", 0])
	Sim.new_game(7, {"sandbox": true, "start_cash_cents": 100000001})
	assert_eq(Economy.cash_cents, 100000000)
	Sim.configure_new_game({"difficulty": "relaxed"})
	Sim.new_game(7, {"difficulty": "hard"})
	assert_eq(Sim.difficulty, "hard")
	Sim.new_game(7)
	assert_eq(Sim.difficulty, "normal")


func test_picker_previews_do_not_apply_state_and_playtime_resumes() -> void:
	var files := SaveTests.new()
	var preview := Preview.new()
	var first := files._unused_slot()
	Sim.new_game(42, {"store_name": "Pazar", "difficulty": "hard", "sandbox": true, "start_cash_cents": 100000})
	Sim._process(61.75)
	Clock.paused = true
	Sim._process(120.0)
	Clock.sleep_until_morning()
	Economy.record_sale("pasta_500", 1, 250000, 85)
	var cash := Economy.cash_cents
	assert_true(SaveGame.save_game(first))
	var second := files._unused_slot()
	files._write("user://save_%d.json" % second, {})
	preview.files = [first, second, files._unused_slot()]
	Sim.new_game(93)
	var before := files._snapshot()
	var rows := preview.slots()
	preview.free()
	assert_eq(rows.size(), 3)
	assert_eq(rows[0], {"slot": 0, "exists": true, "valid": true, "day": 2, "level": 2, "cash_cents": cash,
		"playtime_seconds": 61, "store_name": "Pazar", "difficulty": "hard", "sandbox": true})
	assert_eq([rows[1].slot, rows[1].exists, rows[1].valid], [1, true, false])
	assert_eq([rows[2].slot, rows[2].exists, rows[2].valid], [2, false, false])
	assert_eq(files._snapshot(), before)
	assert_true(SaveGame.load_game(first))
	assert_eq([Sim.store_name, Sim.difficulty, Sim.sandbox, Sim.start_cash_cents], ["Pazar", "hard", true, 100000])
	Clock.paused = false
	Sim._process(0.25)
	assert_true(SaveGame.save_game(first))
	assert_eq(SaveGame.slot_info(first).playtime_seconds, 62)
	for slot: int in [first, second]:
		files._cleanup("user://save_%d.json" % slot)


func test_corrupt_options_and_legacy_metadata() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	var path := "user://save_%d.json" % slot
	var legacy := files._snapshot()
	Sim.new_game(52, {"difficulty": "relaxed", "sandbox": true, "store_name": "Example"})
	var before := files._snapshot()
	var defects := {"difficulty": "invalid", "sandbox": 1, "playtime_seconds": NAN, "store_name": [], "start_cash_cents": -1}
	for key: String in defects:
		var invalid := legacy.duplicate(true)
		invalid.Sim.options[key] = defects[key]
		files._write(path, {"systems": invalid, "providers": {}})
		assert_true(not SaveGame.slot_info(slot).valid, key)
		assert_true(not SaveGame.load_game(slot), key)
		assert_eq(files._snapshot(), before, key)
	var partial := legacy.duplicate(true)
	partial.SaveGame.erase("Loyalty")
	files._write(path, {"systems": partial, "providers": {}})
	assert_true(not SaveGame.slot_info(slot).valid)
	legacy.Sim.erase("options")
	for key: String in ["Trade", "Loyalty", "Pickups", "Stats"]:
		legacy.SaveGame.erase(key)
	files._write(path, {"systems": legacy, "providers": {}})
	var row := SaveGame.slot_info(slot)
	assert_eq([row.valid, row.playtime_seconds, row.store_name, row.difficulty, row.sandbox], [true, 0, "Fresh Aisle", "normal", false])
	assert_true(SaveGame.load_game(slot))
	assert_eq([Sim.difficulty, Sim.sandbox, Sim.store_name, Sim.start_cash_cents], ["normal", false, "Fresh Aisle", 500000])
	files._cleanup(path)
