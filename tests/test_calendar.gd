extends "res://tests/test_case.gd"

const Demand := preload("res://scripts/sim/demand_model.gd")


func test_annual_calendar_and_forecast_isolation() -> void:
	var dates := {
		5: "valentines", 7: "easter", 10: "ramadan", 11: "ramadan", 12: "ramadan", 13: "ramadan",
		14: "eid", 28: "back_to_school", 29: "back_to_school", 30: "back_to_school",
		38: "fair", 40: "halloween", 41: "halloween", 47: "black_friday", 54: "lights",
		55: "christmas", 56: "new_year"
	}
	var before := Sim.to_save()
	for day: int in range(1, 57):
		var rows := Market.calendar(day)
		assert_eq(rows, Market.calendar(day + 56))
		assert_eq(rows.size(), 1 if dates.has(day) else 0, str(day))
		if rows.is_empty():
			continue
		var event: Dictionary = rows[0]
		assert_eq(event.id, dates.get(day))
		assert_true(event.traffic > 1.0 and not event.products.is_empty())
		for id: String in event.products:
			var product := Catalog.get_product(id)
			assert_true(not product.is_empty() and Market.seasonal_available(id, day), id)
			var season := (day - 1) / 14
			assert_true(Demand.multiplier(product, season, rows) > product.season[season], id)
		event.products.clear()
		assert_true(not Market.calendar(day)[0].products.is_empty())
	assert_eq(Sim.to_save(), before)
	assert_eq(Clock.minutes, 420)


func test_live_event_demand_and_news() -> void:
	Clock.minutes = 3 * Clock.DAY + 420
	assert_true("Tomorrow · Valentine's Day" in Market.news())
	Clock.minutes = 9 * Clock.DAY + 420
	assert_true("Ramadan" in Market.news())
	assert_true("Tomorrow · Ramadan" not in Market.news())
	Clock.minutes = 4 * Clock.DAY + 420
	var chocolate := Catalog.get_product("chocolate_bar")
	assert_near(Market.demand_multiplier(chocolate.id), 3.0 * chocolate.season[0])
	assert_true("Valentine's Day" in Market.news())
	Clock.minutes += Clock.DAY
	assert_near(Market.demand_multiplier(chocolate.id), chocolate.season[0])
	assert_true("Valentine's Day" not in Market.news())


func test_rotating_assortment_and_existing_stock() -> void:
	assert_true(Market.seasonal_available("chocolate_eggs"))
	assert_true(not Catalog.is_available("chocolate_eggs"))
	assert_true(not Catalog.is_available("missing"))
	Economy.store_level = 12
	assert_true(Catalog.is_unlocked("gingerbread") and not Catalog.is_available("gingerbread"))
	var offers := {}
	for row: Dictionary in Orders.offers():
		offers[row.product_id] = row.unlocked
	assert_true(offers.get("chocolate_eggs", false))
	assert_true(not offers.has("gingerbread"))
	assert_true(Orders.quote([{"product_id": "gingerbread", "cases": 1}], false).has("error"))
	Clock.minutes = 13 * Clock.DAY + 1320
	var order := Orders.place_order([{"product_id": "chocolate_eggs", "cases": 1}], false)
	assert_true(order.ok)
	Clock.sleep_until_morning()
	assert_true(not Catalog.is_available("chocolate_eggs") and Catalog.is_available("sunscreen"))
	assert_eq(Inventory.units_in_cases("chocolate_eggs"), Catalog.get_product("chocolate_eggs").case_units)
	for id: String in Population.planned_quantities():
		assert_true(Catalog.is_available(id), id)
	for id: String in Catalog.ids_by_category("seasonal"):
		var seasons := 0
		for day: int in [1, 15, 29, 43]:
			if Market.seasonal_available(id, day):
				seasons += 1
			assert_eq(Market.seasonal_available(id, day), Market.seasonal_available(id, day + 56))
		assert_true(seasons > 0 and seasons < 4, id)
