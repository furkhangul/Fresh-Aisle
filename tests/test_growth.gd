extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")
const PASTA := "pasta_500"


func test_licences_and_department_weights() -> void:
	var levels: Array = Sim.config.economy.level_revenue
	var profiles: Array = Sim.read_data("archetypes")
	var counts := {}
	var id_pattern := RegEx.create_from_string("^[a-z0-9]+(_[a-z0-9]+)*$")
	for id: String in Catalog.all_ids():
		var p := Catalog.get_product(id)
		assert_true(id_pattern.search(id) != null, id)
		assert_true(p.licence >= 1 and p.licence <= 12 and p.season.size() == 4, id)
		counts[p.licence] = counts.get(p.licence, 0) + 1
		if p.licence < 7:
			continue
		assert_true(p.popularity > 0 and p.case_units > 0 and p.cost > 0 and p.season.min() > 0, id)
		var margin: float = 1.0 - float(p.cost) / p.base_price
		assert_true(margin >= 0.2 and margin <= 0.45, id)
		for profile: Dictionary in profiles:
			assert_true(profile.basket.get(p.category, 0) > 0, id)
	for category: String in ["meat_fish", "deli_cheese", "personal_care", "baby", "pet",
			"home_stationery", "international", "seasonal"]:
		assert_true(not Catalog.ids_by_category(category).is_empty(), category)
	for level: int in range(2, 13):
		assert_true(counts.get(level, 0) > 0 and levels[level - 1] > levels[level - 2])
		Economy.record_sale(PASTA, 1, int(levels[level - 1]) - Economy.xp, 1)
		assert_eq(Economy.store_level, level)
	for id: String in Catalog.all_ids():
		assert_true(Catalog.is_unlocked(id), id)
	assert_true(Sim.achievements.is_unlocked("level_12"))


func test_expansion_sequence_costs_and_checkout_shifts() -> void:
	var stages := Sim.expansion.stages()
	assert_eq(stages.size(), 3)
	assert_eq(Sim.expansion.checkout_lanes(), 1)
	assert_true(not Economy.pay_cashier(8500, 1))
	assert_true(not Sim.expansion.buy(1))
	Economy.store_level = 12
	assert_true(not Sim.expansion.can_buy(1), "insufficient funds")
	assert_true(Sim.bank.borrow(500000))
	assert_true(not Sim.expansion.buy(2))
	var bought := []
	var track := func(stage: int) -> void: bought.append(stage)
	Sim.expansion.stage_bought.connect(track)
	var cash := Economy.cash_cents
	var cold := Economy.cold_appliances
	for row: Dictionary in stages:
		assert_true(Sim.expansion.can_buy(row.stage))
		assert_true(Sim.expansion.buy(row.stage))
		assert_true(not Sim.expansion.buy(row.stage))
		assert_eq(Sim.expansion.checkout_lanes(), 2)
		cash -= row.price
		cold += row.cold_appliances
		assert_eq(Economy.cash_cents, cash)
		assert_eq(Economy.cold_appliances, cold)
	Sim.expansion.stage_bought.disconnect(track)
	assert_eq(Sim.expansion.added_slots(), {"shelf": 76, "fridge": 15, "freezer": 0, "produce": 0, "bakery": 0})
	assert_eq(bought, [1, 2, 3])
	assert_true(not Sim.expansion.buy(4))
	assert_true(Sim.achievements.is_unlocked("expansion"))
	for lane: int in [0, 1, 1, 0]:
		assert_true(Economy.pay_cashier(8500, lane))
	assert_eq(Economy.today().expenses.wages, 17000)


func test_flyer_validation_prices_demand_and_expiry() -> void:
	var regular := Market.reference_price(PASTA)
	var demand := Market.demand_multiplier(PASTA)
	var queue: Array = Population.to_save().queue
	for invalid: Dictionary in [{}, {"bad": 15}, {"feta": 20}, {PASTA: 4}, {PASTA: 25.0},
			{PASTA: 10, "water_1_5l": 10, "cola_1l": 10, "cereal_flakes": 10}]:
		assert_true(not Sim.promotions.publish(invalid))
	assert_eq(Population.to_save().queue, queue)
	var prices := []
	var record := func(id: String, price: int) -> void: prices.append([id, price])
	Inventory.price_changed.connect(record)
	var flyer := {PASTA: 20}
	assert_true(Sim.promotions.publish(flyer))
	flyer[PASTA] = 5
	assert_true(not Sim.promotions.publish(flyer))
	assert_eq(Sim.promotions.days_left(), 7)
	assert_eq(Sim.promotions.active(), {PASTA: 20})
	assert_near(Sim.promotions.traffic_multiplier(), 1.06)
	assert_near(Market.demand_multiplier(PASTA), 2.0 * demand)
	assert_true(Population.to_save().queue != queue)
	assert_eq(Inventory.regular_price(PASTA), regular)
	assert_eq(Inventory.get_price(PASTA), roundi(regular * 0.8))
	assert_eq(Market.reference_price(PASTA), regular)
	Inventory.set_price(PASTA, 201)
	assert_eq(Inventory.get_price(PASTA), 161)
	assert_eq(Sim.promotions.price(PASTA, 1), 1)
	var expired := []
	Sim.promotions.flyer_expired.connect(func() -> void: expired.append(Clock.day()), CONNECT_ONE_SHOT)
	Clock.advance(7 * 1440 - Clock.minutes - 1)
	assert_eq(Sim.promotions.days_left(), 1)
	Clock.advance(1)
	Inventory.price_changed.disconnect(record)
	assert_eq(expired, [8])
	assert_eq(prices, [[PASTA, roundi(regular * 0.8)], [PASTA, 161], [PASTA, 201]])
	assert_eq(Inventory.get_price(PASTA), 201)
	assert_eq(Sim.promotions.active(), {})
	assert_near(Sim.promotions.traffic_multiplier(), 1.0)
	assert_true(Sim.promotions.publish(flyer))


func test_flyer_during_trade_keeps_live_visits_and_survives_load() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	Clock.advance(100)
	var population := Population.to_save()
	assert_true(Sim.promotions.publish({PASTA: 15}))
	assert_eq(Population.to_save(), population)
	Clock.advance(1320 - Clock.minutes)
	Economy.record_sale(PASTA, 1, 2250000, 100)
	assert_true(Sim.expansion.buy(1))
	assert_true(Sim.expansion.buy(2))
	var cold := Economy.cold_appliances
	var cash := Economy.cash_cents
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(70)
	assert_eq(Sim.expansion.stage, 0)
	assert_eq(Sim.promotions.active(), {})
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_eq(Sim.expansion.stage, 2)
	assert_eq(Economy.cash_cents, cash)
	assert_eq(Economy.cold_appliances, cold)
	assert_eq(Sim.promotions.active(), {PASTA: 15})
	assert_true(not Sim.expansion.validate_save({"stage": 4}))
	assert_true(not Sim.promotions.validate_save({"discounts": {PASTA: -5}, "end_day": 8}))


func test_localized_reviews_use_saved_english_keys() -> void:
	var locale := TranslationServer.get_locale()
	var language := Translation.new()
	language.locale = "de"
	language.add_message("Out of %s today.", "%s war heute ausverkauft.")
	language.add_message("Milk", "Milch")
	language.add_message("Store full", "Laden voll")
	TranslationServer.add_translation(language)
	var review := {"name": "Ada", "stars": 3, "day": 1, "minute": 420, "text": "Out of %s today.", "item": "Milk"}
	Reputation.add_review(review)
	TranslationServer.set_locale("de")
	assert_eq(Reputation.reviews()[0].text, "Milch war heute ausverkauft.")
	assert_eq(Economy.loss_label("denied"), "Laden voll")
	assert_eq(Reputation.to_save().reviews[0], review)
	TranslationServer.set_locale("en")
	assert_eq(Reputation.reviews()[0].text, "Out of Milk today.")
	TranslationServer.remove_translation(language)
	TranslationServer.set_locale(locale)
