extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")
const Schema := preload("res://scripts/sim/save_schema.gd")


func _supply(id: String) -> void:
	Inventory.register_slot(id, Catalog.get_product(id).shelf_type, Vector3.ONE)
	var box := Inventory.create_case(id, 2, "dock")
	Inventory.place_from_case(id, box, 1)
	Inventory.place_from_case(id, box, 1)


func _finish() -> void:
	var count := 0
	for id: String in Catalog.all_ids():
		if not Catalog.is_available(id):
			continue
		_supply(id)
		Economy.record_sale(id, 6, 100, 50)
		count += 1
		if count == 10:
			break
	for i: int in 20:
		Economy.record_customer()


func test_daily_draw_is_repeatable_localized_and_independent() -> void:
	var rng_before := Sim.to_save()
	var goals := Sim.challenges.today()
	assert_eq(goals.size(), 3)
	var ids := {}
	for goal: Dictionary in goals:
		assert_true(not ids.has(goal.id))
		ids[goal.id] = true
		assert_eq(goal.progress, 0)
		assert_true(not goal.done and goal.reward_cents > 0)
	assert_eq(Sim.to_save(), rng_before)
	var locale := TranslationServer.get_locale()
	for lang: String in ["tr", "de", "fr", "es", "it", "pt_BR", "ru", "ja", "zh_CN", "ko"]:
		TranslationServer.set_locale(lang)
		var localized := Sim.challenges.today()
		for i: int in goals.size():
			assert_true(localized[i].label != goals[i].label, lang)
			assert_true(str(goals[i].target) in localized[i].label, lang)
	TranslationServer.set_locale(locale)
	Clock.advance(Clock.DAY)
	var tomorrow := Sim.challenges.today()
	assert_true(tomorrow != goals)
	Sim.new_game(42)
	assert_eq(Sim.challenges.today(), goals)
	Clock.sleep_until_morning()
	assert_eq(Sim.challenges.today(), tomorrow)


func test_reward_once_per_goal_and_streak_after_save() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	var earned := []
	var track := func(id: String, reward: int) -> void: earned.append([id, reward])
	Sim.challenges.completed.connect(track)
	Clock.advance(60)
	_supply("pasta_500")
	Economy.record_sale("pasta_500", 2, 100, 50)
	Economy.record_customer()
	var partial := Sim.challenges.today()
	for goal: Dictionary in partial:
		assert_eq(goal.progress, 2 if goal.id == "items" else 1, goal.id)
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(17)
	assert_true(SaveGame.load_game(slot))
	assert_eq(Sim.challenges.today(), partial)
	var cash := Economy.cash_cents
	_finish()
	var reward := 0
	for goal: Dictionary in Sim.challenges.today():
		assert_true(goal.done and goal.progress == goal.target)
		assert_true([goal.id, goal.reward_cents] in earned)
		reward += goal.reward_cents
	assert_eq(earned.size(), 3)
	assert_eq(Economy.cash_cents, cash + 6000 + reward)
	assert_eq(Economy.today().other_income, reward)
	assert_eq(Economy.xp, 6200)
	assert_eq(Sim.challenges.streak, 1)
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(99)
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	_finish()
	assert_eq(earned.size(), 3)
	assert_eq(Sim.challenges.streak, 1)
	Clock.advance(Clock.DAY)
	assert_eq(Sim.challenges.streak, 1)
	for goal: Dictionary in Sim.challenges.today():
		assert_eq(goal.progress, 0)
	_finish()
	assert_eq(Sim.challenges.streak, 2)
	assert_eq(earned.size(), 6)
	Sim.challenges.completed.disconnect(track)
	Clock.advance(2 * Clock.DAY)
	assert_eq(Sim.challenges.streak, 0)


func test_starter_stock_and_repeat_facings_do_not_complete_restock() -> void:
	for day: int in 10:
		for goal: Dictionary in Sim.challenges.today():
			if goal.id != "restock":
				continue
			_supply("pasta_500")
			_supply("rice_1kg")
			assert_eq(Sim.challenges.to_save().progress.restock, PackedStringArray())
			Clock.advance(Clock.opening_minute_of_day(Clock.day()) - 420)
			_supply("pasta_500")
			_supply("pasta_500")
			assert_eq(Sim.challenges.to_save().progress.restock, PackedStringArray(["pasta_500"]))
			return
		Clock.advance(Clock.DAY)
	assert_true(false, "No restocking goal drawn")


func test_v5_save_validation_and_pre_v5_defaults() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	var path := "user://save_%d.json" % slot
	var legacy := files._snapshot()
	for key: String in SaveGame.V5_SERVICES:
		legacy.SaveGame.erase(key)
	legacy.Orders.erase("history")
	files._write(path, {"systems": legacy, "providers": {}})
	Clock.advance(60)
	_finish()
	Clock.sleep_until_morning()
	assert_true(SaveGame.load_game(slot))
	assert_eq(Sim.challenges.streak, 0)
	assert_eq(Sim.wishes.top(), [])
	assert_eq(Sim.daily_highlights(), {})
	assert_eq(Orders.reorder_yesterday(), [])
	var original := files._snapshot()
	for defect: String in ["missing", "streak", "target", "duplicate", "day", "order"]:
		var bad := original.duplicate(true)
		match defect:
			"missing": bad.SaveGame.erase("Wishes")
			"streak": bad.SaveGame.Challenges.streak = 1
			"target": bad.SaveGame.Challenges.progress.serve = 99
			"duplicate":
				bad.SaveGame.Challenges.progress.restock = PackedStringArray(["pasta_500", "pasta_500"])
			"day": bad.SaveGame.Highlights.hours[25] = 1
			"order": bad.Orders.history = {2: {"pasta_500": 1}}
		assert_true(not Schema.error({"systems": bad, "providers": {}}).is_empty(), defect)
	files._cleanup(path)
