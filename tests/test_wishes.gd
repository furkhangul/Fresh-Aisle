extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")
const Schema := preload("res://scripts/sim/save_schema.gd")


func test_wishes_follow_real_visits_and_replay() -> void:
	var changes := []
	var observe := func() -> void: changes.append(Sim.wishes.top())
	Sim.wishes.changed.connect(observe)
	Clock.sleep_until_morning()
	Sim.wishes.changed.disconnect(observe)
	var snapshot := Sim.wishes.to_save()
	assert_true(not snapshot.requests.is_empty())
	assert_eq(changes.size(), snapshot.requests.size())
	assert_true(Sim.wishes.top().size() <= 5)
	for id: int in snapshot.requests:
		var product_id: String = snapshot.requests[id]
		assert_true(not Catalog.is_unlocked(product_id))
		assert_true(not Population.resident(id).memory.is_empty())
	Sim.new_game(42)
	assert_eq(Sim.wishes.top(), [])
	Clock.sleep_until_morning()
	assert_eq(Sim.wishes.to_save(), snapshot)
	Sim.new_game(42)
	Economy.store_level = 20
	Clock.sleep_until_morning()
	assert_eq(Sim.wishes.top(), [])


func test_wish_ranking_save_and_unlock_rewards_only_requesters_once() -> void:
	var wishes := Sim.wishes
	wishes.from_save({"requests": {0: "milk_1l", 1: "milk_1l", 2: "apple", 3: "banana"}})
	var expected := [{"product_id": "milk_1l", "count": 2}, {"product_id": "apple", "count": 1},
		{"product_id": "banana", "count": 1}]
	assert_eq(wishes.top(), expected)
	assert_eq(wishes.top(2), expected.slice(0, 2))
	assert_eq(wishes.top(-1), [])
	var files := SaveTests.new()
	var slot := files._unused_slot()
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(77)
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_eq(wishes.top(), expected)
	var before := Population.residents()
	var fulfilled := []
	wishes.fulfilled.connect(func(id: String, count: int) -> void:
		fulfilled.append([id, count]), CONNECT_ONE_SHOT)
	Economy.record_sale("pasta_500", 1, int(Sim.config.economy.level_revenue[1]), 100)
	assert_eq(fulfilled, [["milk_1l", 2]])
	assert_eq(wishes.top(), expected.slice(1))
	Economy.level_up.emit(2)
	for id: int in range(4):
		assert_near(Population.resident(id).loyalty, before[id].loyalty + (0.03 if id < 2 else 0.0))


func test_departed_residents_and_invalid_wishes() -> void:
	var wishes := Sim.wishes
	wishes.from_save({"requests": {0: "milk_1l", 379: "apple"}})
	Population.population_shrank.emit(379)
	assert_eq(wishes.top(), [{"product_id": "milk_1l", "count": 1}])
	var state: Dictionary = {"systems": SaveTests.new()._snapshot(), "providers": {}}
	assert_eq(Schema.error(state), "")
	for invalid: Variant in [null, {-1: "milk_1l"}, {0: "unknown"}, {0: "pasta_500"},
			{380: "apple"}, {0: 42}]:
		state.systems.SaveGame.Wishes.requests = invalid
		assert_true(not Schema.error(state).is_empty())
