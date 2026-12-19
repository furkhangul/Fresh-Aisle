extends "res://tests/test_case.gd"

const Planner := preload("res://scripts/sim/visit_planner.gd")
const Writer := preload("res://scripts/sim/review_writer.gd")
const Shopper := preload("res://scripts/sim/virtual_shopper.gd")
const SEEDS := [13, 42, 620165212]


func _stock(ratio: float) -> void:
	for id: String in Catalog.all_ids():
		if Catalog.is_unlocked(id):
			Inventory.register_slot(id, Catalog.get_product(id).shelf_type, Vector3(5, 5, 5))
			Inventory.place_from_case(id, Inventory.create_case(id, 200, "dock"), 200)
			Inventory.set_price(id, roundi(Market.reference_price(id) * ratio))


func test_eligible_refusals_and_failed_trips() -> void:
	Population.customer_due.connect(Population.resolve_virtual)
	for n: int in SEEDS:
		for ratio: float in [0.7, 1.0, 1.1, 1.4, 1.61]:
			if n != 42 and ratio != 1.0:
				continue
			Sim.new_game(n)
			var schedule: Array = Population.to_save().queue
			assert_eq(schedule[0].time, 500)
			var early := schedule.filter(func(row: Dictionary) -> bool: return row.time < 540).size()
			_stock(ratio)
			Clock.advance(1320 - Clock.minutes)
			var r := Economy.today()
			var picks: Dictionary = r.picks
			print("DEMAND seed=%d ratio=%.2f scheduled=%d first=%d early=%d refused=%d/%d sold=%d gross=%d stars=%.2f" % [
				n, ratio, schedule.size(), schedule[0].time, early, picks.refused, picks.eligible,
				r.items_sold, r.gross_profit, Reputation.stars])
			assert_eq(picks.eligible - picks.refused, r.items_sold)
			if ratio == 1.0:
				assert_true(picks.market_eligible > 300)
				assert_eq(picks.market_eligible, picks.eligible)
				assert_eq(picks.market_refused, picks.refused)
				assert_true(picks.market_refused <= 0.12 * picks.market_eligible, str(n))
			elif ratio == 1.61:
				assert_eq(r.items_sold, 0)
				assert_true(Reputation.stars < 3.0)
				assert_eq(r.losses.visits, schedule.size())
				for review: Dictionary in Reputation.reviews():
					assert_true(review.stars <= 2)
	Population.customer_due.disconnect(Population.resolve_virtual)


func test_first_morning_and_later_paydays() -> void:
	var wave: Array[Dictionary] = []
	for i: int in 10:
		wave.append({"time": 480 + i})
	wave.append({"time": 600})
	Planner._ramp(wave, 480)
	assert_eq(wave.front().time, 500)
	assert_eq(wave.back().time, 600)
	assert_true(wave[1].time - wave[0].time > wave[9].time - wave[8].time)
	# With no pantry bonus and the same draws, the later payday with neutral
	# traffic must preserve every list, identity and unwarped arrival time.
	var cfg: Dictionary = Sim.config.population.duplicate(true)
	cfg.pantry_bonus = 0
	var people := Population.residents()
	var profiles: Array = Sim.read_data("archetypes")
	var homes: Array = Population.to_save().homes
	var products: Array[Dictionary] = [{"id": "pasta_500", "weight": 1.0, "category": "dry"}]
	var rng := RandomNumberGenerator.new()
	rng.seed = 13
	var first := Planner.plan(people, homes, profiles, products, 1, 480, 1320, 1.0, cfg, rng)
	rng.seed = 13
	var payday := Planner.plan(people, homes, profiles, products, 15, 480, 1320, 1.0, cfg, rng)
	assert_true(payday.size() > first.size())
	cfg.payday_traffic = 1.0
	rng.seed = 13
	var control := Planner.plan(people, homes, profiles, products, 15, 480, 1320, 1.0, cfg, rng)
	assert_eq(first.size(), control.size())
	var original := {}
	for row: Dictionary in control:
		original[row.visit.resident_id] = row
	for row: Dictionary in first:
		var id: int = row.visit.resident_id
		assert_eq(row.visit.visit_id, "1_%d" % id)
		assert_eq(row.visit.list, original[id].visit.list)
		var raw: int = original[id].time % 1440
		if raw < 600:
			assert_true(row.time >= 500 and row.time < 600)
		else:
			assert_eq(row.time, raw)


func test_budget_freshness_price_and_queue_units() -> void:
	var id := "pasta_500"
	var visit := {"visit_id": "1_4", "price_sensitivity": 7.0}
	assert_eq(Market.pick_reason(visit, id, 159, -1, 500), "expired")
	assert_eq(Market.pick_reason(visit, id, 159, 1, 500), "freshness")
	assert_eq(Market.pick_reason(visit, id, 159, 5, 100), "budget")
	assert_eq(Economy.today().picks.eligible, 0)
	assert_eq(Market.pick_reason(visit, id, 999, 5, 1000), "price")
	assert_eq(Economy.today().picks, {"eligible": 1, "refused": 1, "market_eligible": 0, "market_refused": 0})
	Economy.record_lost_sale(id, "price", "1_4", 2)
	Economy.record_lost_sale("milk_1l", "budget", "1_4")
	Economy.record_lost_sale(id, "stockout", "1_5", 2)
	for unit: int in 5:
		Economy.record_lost_sale(id, "queue", "1_6")
	Economy.record_lost_sale("", "denied", "1_7")
	var r := Economy.today()
	assert_eq(r.losses.visits, 4)
	assert_eq(r.losses.denied, 1)
	assert_eq(r.losses.lines, 4)
	assert_eq(r.losses.units, 10)
	assert_eq(r.losses.by_visit["1_6"][id], {"queue": 5})
	assert_eq(r.losses.by_product[id], {"price": 2, "stockout": 2, "queue": 5})
	assert_eq(r.losses.by_product.milk_1l, {"budget": 1})
	assert_eq(r.lost_sales, {"stockout": 1, "price": 2, "expired": 0, "queue": 6})
	var save := Economy.to_save()
	Economy.reset_new_game()
	Economy.from_save(save)
	assert_eq(Economy.today(), r)
	r.losses.by_product.clear()
	assert_eq(Economy.today().losses.by_product.size(), 2)


func test_partial_line_across_facings() -> void:
	var id := "pasta_500"
	for sid: String in ["A", "B"]:
		Inventory.register_slot(sid, "shelf", Vector3.ONE)
		var qty := 1 if sid == "A" else 5
		Inventory.place_from_case(sid, Inventory.create_case(id, qty, "dock"), qty)
	var v := {"visit_id": "1_3", "price_sensitivity": 7.0, "popularity_mod": 2.0,
		"budget": 5000, "patience_min": 5.0, "list": [{"product_id": id, "qty": 8}]}
	var outcome := Shopper.shop(v, Inventory, Market, Economy, 1, 0.0)
	assert_eq(outcome.bought[0].qty, 6)
	assert_eq(Economy.today().losses.by_visit["1_3"][id], {"stockout": 2})
	assert_eq(Economy.today().picks.eligible, 6)


func test_retry_after_price_correction() -> void:
	_stock(1.0)
	Inventory.set_price("pasta_500", 15900)
	var affected := {}
	for entry: Dictionary in Population.to_save().queue:
		for line: Dictionary in entry.visit.list:
			if line.product_id == "pasta_500":
				affected[entry.visit.resident_id] = true
	Population.customer_due.connect(Population.resolve_virtual)
	Clock.advance(1320 - Clock.minutes)
	Population.customer_due.disconnect(Population.resolve_virtual)
	Inventory.set_price("pasta_500", 159)
	assert_true(affected.size() > 0)
	var cfg: Dictionary = Sim.config.population
	assert_true(Planner.price_factor(100.0, cfg) > 0)
	for id: int in affected:
		var impression: float = Population.resident(id).price_perception
		assert_true(impression <= 2.0 and Planner.price_factor(impression, cfg) > 0)
	var returned := {}
	for day: int in range(2, 58):
		Clock.advance((day - 1) * 1440 + 420 - Clock.minutes)
		for entry: Dictionary in Population.to_save().queue:
			if affected.has(entry.visit.resident_id):
				returned[entry.visit.resident_id] = true
	print("RETRY seed=42 rescheduled within 56 plans: %d/%d" % [returned.size(), affected.size()])
	assert_eq(returned.size(), affected.size())


func test_positive_partial_review() -> void:
	var outcome := {"missing": ["pasta_500"], "too_expensive": [], "expired_seen": 0,
		"left_angry": false, "change_error": 0, "cleanliness": 1.0, "queue_minutes": 0.0}
	for score: float in [0.71, 0.95]:
		var text := Writer.write(outcome, score, "pasta", Sim.rng("writer"), Sim.config.feedback)
		assert_true(text in Writer.TEMPLATES.mostly)
