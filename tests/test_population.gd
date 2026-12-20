extends "res://tests/test_case.gd"

const Loyalty := preload("res://scripts/sim/loyalty_model.gd")
const Writer := preload("res://scripts/sim/review_writer.gd")
const Shopper := preload("res://scripts/sim/virtual_shopper.gd")


func _outcome() -> Dictionary:
	return {"bought": [], "missing": PackedStringArray(), "too_expensive": PackedStringArray(),
		"expired_seen": 0, "queue_minutes": 0.0, "cleanliness": 1.0, "paid": 0,
		"change_error": 0, "left_angry": false}


func test_generation_and_seed() -> void:
	var people := Population.residents()
	var homes := {}
	var profiles := {}
	for person: Dictionary in people:
		homes[person.household] = true
		profiles[person.archetype] = true
		assert_true(person.loyalty >= 0.0 and person.loyalty <= 1.0)
	assert_eq(people.size(), 380)
	assert_eq(homes.size(), 150)
	assert_eq(profiles.size(), 7)
	var names: Dictionary = Sim.read_data("names")
	assert_true(names.first.size() >= 300 and names.last.size() >= 200)
	var queue: Array = Population.to_save().queue
	Sim.new_game(42)
	assert_eq(Population.residents(), people)
	assert_eq(Population.to_save().queue, queue)
	Sim.new_game(43)
	assert_true(Population.resident(0) != people[0])
	assert_eq(Population.resident(-1), {})


func test_open_hours_and_profiles() -> void:
	Clock.advance(6 * 1440)
	var queue: Array = Population.to_save().queue
	assert_true(queue.size() > 10)
	var times := {}
	var sensitivities := {}
	for p: Dictionary in Sim.read_data("archetypes"):
		sensitivities[p.name] = p.price_sensitivity
	for entry: Dictionary in queue:
		var t: int = entry.time % 1440
		assert_true(t >= 600 and t < 1080)
		var v: Dictionary = entry.visit
		assert_eq(v.price_sensitivity, sensitivities[v.archetype])
		assert_true(v.patience_min >= 3.0 and v.patience_min <= 9.0)
		assert_true(v.budget > 0 and v.walk_speed > 0 and not v.list.is_empty())
		assert_true(not times.has(v.visit_id))
		times[v.visit_id] = t
		for line: Dictionary in v.list:
			assert_true(Catalog.is_unlocked(line.product_id) and line.qty > 0)


func test_capacity_and_delay() -> void:
	Population.max_in_store = 1
	var arrivals := []
	var admit := func(v: Dictionary) -> void:
		arrivals.append(v)
		Population.spawned(v.visit_id)
		Population.spawned(v.visit_id)
	Population.customer_due.connect(admit)
	var queue: Array = Population.to_save().queue
	Clock.advance(queue[1].time + 29 - Clock.minutes)
	assert_eq(Population.in_store, 1)
	assert_eq(arrivals.size(), 1)
	assert_eq(Economy.today().lost_sales.queue, 0)
	Clock.advance(1)
	assert_true(Economy.today().lost_sales.queue >= 1)
	var first: Dictionary = arrivals[0]
	var outcome := _outcome()
	outcome.paid = 99
	Population.report_visit(first.visit_id, outcome)
	Population.report_visit(first.visit_id, outcome)
	assert_eq(Population.in_store, 0)
	assert_eq(Population.resident(first.resident_id).memory.size(), 1)
	assert_eq(Economy.today().customers, 1)
	Clock.advance(120)
	Population.customer_due.disconnect(admit)
	assert_eq(arrivals.size(), 2)


func test_loyalty_memory_and_neighbors() -> void:
	var people := Population.residents()
	var cfg: Dictionary = Sim.config.feedback
	var visit: Dictionary = Population.to_save().queue[0].visit
	var person: Dictionary = people[0]
	var outcome := _outcome()
	var original: float = person.loyalty
	outcome.left_angry = true
	var score := Loyalty.update(person, visit, outcome, 1, 1.4, cfg)
	assert_near(person.loyalty, original - 0.1)
	assert_true(person.price_perception > 1.0)
	var neighbor: float = people[1].loyalty
	Loyalty.spread(people, 0, score, cfg, Sim.rng("test"))
	assert_true(people[1].loyalty < neighbor)
	outcome.left_angry = false
	outcome.change_error = -100
	Loyalty.update(person, visit, outcome, 2, 1.0, cfg)
	assert_near(person.loyalty, original - 0.25)
	for day: int in range(3, 14):
		Loyalty.update(person, visit, _outcome(), day, 1.0, cfg)
	assert_eq(person.memory.size(), 10)
	assert_eq(person.memory[0].day, 4)
	assert_true(person.loyalty > original)


func test_review_writer_and_reputation() -> void:
	var phrases := {}
	for options: Array in Writer.TEMPLATES.values():
		for text: String in options:
			phrases[text] = true
	assert_true(phrases.size() >= 40)
	var outcome := _outcome()
	outcome.missing.append("milk_1l")
	var text := Writer.write(outcome, 0.6, "milk", Sim.rng("writer"), Sim.config.feedback)
	assert_true("milk" in text)
	var review := {"name": "Sam", "day": 1, "minute": 720, "stars": 3, "text": text}
	Reputation.add_review(review)
	assert_eq(Reputation.reviews(), [review])
	assert_near(Reputation.stars, 3.0)
	Reputation.add_satisfaction(1.0)
	assert_true(Reputation.stars > 3.0)
	var previous := Reputation.stars
	Reputation.expired_seen(2)
	assert_near(Reputation.stars, previous - 0.1)


func test_virtual_shopper_checkout_and_losses() -> void:
	var visit := {"budget": 500, "price_sensitivity": 9.0, "popularity_mod": 2.0, "patience_min": 4.0,
		"list": [{"product_id": "pasta_500", "qty": 2}, {"product_id": "sugar_1kg", "qty": 1},
		{"product_id": "milk_1l", "qty": 1}, {"product_id": "coffee_250", "qty": 1}]}
	for id: String in ["pasta_500", "milk_1l", "coffee_250"]:
		Inventory.register_slot(id, Catalog.get_product(id).shelf_type, Vector3.ONE)
		Inventory.place_from_case(id, Inventory.create_case(id, 3, "dock"), 3)
	var outcome := Shopper.shop(visit, Inventory, Market, Economy, 8, 1.0)
	assert_eq(outcome.paid, 318)
	assert_eq(outcome.expired_seen, 1)
	assert_eq(outcome.missing, PackedStringArray(["sugar_1kg"]))
	assert_eq(outcome.too_expensive, PackedStringArray(["coffee_250"]))
	assert_eq(Inventory.units_on_shelves("pasta_500"), 1)
	assert_eq(Economy.today().revenue, 318)
	assert_true(Shopper.shop(visit, Inventory, Market, Economy, 8, 5.0).left_angry)
	assert_eq(Economy.today().lost_sales, {"price": 1, "stockout": 1, "queue": 1, "expired": 1})


func test_sleep_resolves_visits() -> void:
	var reports := []
	Economy.day_report_ready.connect(func(r: Dictionary) -> void: reports.append(r), CONNECT_ONE_SHOT)
	Clock.sleep_until_morning()
	assert_true(reports[0].lost_sales.stockout > 0)
	assert_eq(Population.in_store, 0)
	assert_true(Reputation.stars < 3.0)


func test_planner_and_tick_budget() -> void:
	Economy.store_level = 12
	var start := Time.get_ticks_usec()
	for i: int in 20:
		Population._plan(1)
	var planning := (Time.get_ticks_usec() - start) / 20.0
	start = Time.get_ticks_usec()
	Clock.advance(960)
	var tick := (Time.get_ticks_usec() - start) / 960.0
	print("PERF 380 residents, full catalogue | mean schedule %.1f us | mean minute %.1f us" % [planning, tick])
	assert_true(planning < 5000.0)
	assert_true(tick < 500.0)


func test_unacknowledged_arrival_releases_place() -> void:
	Population.max_in_store = 1
	var offers := []
	var observe := func(v: Dictionary) -> void: offers.append(v.visit_id)
	Population.customer_due.connect(observe)
	var queue: Array = Population.to_save().queue
	Clock.advance(queue[0].time + 30 - Clock.minutes)
	assert_true(Economy.today().lost_sales.queue >= 1)
	Population.spawned(offers[0])
	assert_eq(Population.in_store, 0)
	Clock.advance(90)
	Population.customer_due.disconnect(observe)
	assert_true(offers.size() > 1)
