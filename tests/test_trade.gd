extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")
const PASTA := "pasta_500"


func _row(category: String) -> Dictionary:
	for row: Dictionary in Sim.trade.contracts():
		if row.category == category:
			return row
	return {}


func test_campaign_calendar_and_response() -> void:
	var snapshot := Sim.to_save()
	assert_true(not Sim.trade.rival(29).open)
	var opening := Sim.trade.rival(30)
	assert_true(opening.open and opening.traffic < 1.0)
	assert_eq(opening.phase, "promotion")
	var war_days: Array[int] = []
	for day: int in range(30, 58):
		var campaign := Sim.trade.rival(day)
		assert_true(campaign.end_day >= day)
		if campaign.phase == "price_war":
			war_days.append(day)
	assert_eq(war_days.size(), 7)
	var war := Sim.trade.rival(war_days[0])
	assert_eq(war.end_day, war_days.back())
	assert_eq(war.discount_pct, 10)
	assert_eq(war.products.size(), 8)
	var products := {}
	for id: String in war.products:
		assert_true(not products.has(id) and Catalog.is_unlocked(id))
		products[id] = true
	assert_eq(Sim.trade.rival(war.end_day).products, war.products)
	assert_eq(Sim.to_save(), snapshot, "forecast leaves random streams untouched")
	Clock.minutes = (war.end_day - 1) * Clock.DAY + 420
	assert_eq(Sim.trade.rival_price(war.products[0], 200), 180)
	assert_eq(Sim.trade.rival_price("milk_1l", 200), 200)
	assert_true("Price war: 10% off eight products" in Market.news())
	assert_true(Sim.promotions.publish({war.products[0]: 10}))
	var response: float = Sim.trade.rival().traffic
	assert_true(response > war.traffic)
	Sim.loyalty.set_enabled(true)
	assert_true(Sim.trade.rival().traffic > response)
	Clock.minutes += Clock.DAY
	assert_true(Sim.trade.rival().phase != "price_war")


func test_contract_rewards_only_paid_cases_and_persists() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	var base := Market.unit_cost(PASTA)
	assert_true(not Sim.trade.sign("unknown"))
	assert_true(not Sim.trade.sign("dairy"))
	assert_true(Sim.trade.sign("dry"))
	assert_true(not Sim.trade.sign("dry"))
	assert_true(Market.unit_cost(PASTA) < base)
	var terms := _row("dry")
	assert_eq(terms.end_day, 7)
	assert_eq(terms.discount_pct, 10)
	var lines := [{"product_id": PASTA, "cases": 2}, {"product_id": "rice_1kg", "cases": 3},
		{"product_id": "chips_salted", "cases": 1}]
	Orders.quote(lines, false)
	assert_true(not Orders.place_order(lines, true).ok)
	assert_true(not Orders.place_order([{"product_id": PASTA, "cases": 50000}], false).ok)
	assert_eq(_row("dry").ordered, 0)
	var cash := Economy.cash_cents
	var order := Orders.place_order(lines, false)
	assert_true(order.ok)
	assert_eq(Economy.cash_cents, cash - order.total)
	assert_eq(_row("dry").ordered, 5)
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(19)
	assert_true(not _row("dry").active)
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_eq(_row("dry").ordered, 5)
	Clock.advance(Clock.DAY)
	assert_eq(_row("dry").ordered, 5, "delivery does not count twice")
	assert_true(Orders.place_order([{"product_id": PASTA, "cases": 3}], false).ok)
	var reports := []
	var track := func(report: Dictionary) -> void: reports.append(report)
	Economy.day_report_ready.connect(track)
	Clock.advance(7 * Clock.DAY - Clock.minutes)
	Economy.day_report_ready.disconnect(track)
	assert_eq(reports.back().expenses.get("contract_penalty", 0), 0)
	assert_true(not _row("dry").active)
	assert_true(Sim.trade.sign("dry"), "a completed term can be renewed")


func test_shortfall_charged_once_even_below_credit_limit() -> void:
	assert_true(Sim.trade.sign("drinks"))
	var reports := []
	var track := func(report: Dictionary) -> void: reports.append(report)
	Economy.day_report_ready.connect(track)
	Clock.advance(7 * Clock.DAY - 2 - Clock.minutes)
	assert_true(Economy.spend(Economy.cash_cents + 50000, "stock"))
	Clock.advance(1)
	Economy.day_report_ready.disconnect(track)
	assert_eq(reports.back().expenses.contract_penalty, 4000)
	assert_true(reports.back().cash_end < -54000)
	var cash := Economy.cash_cents
	Sim.trade.close_day(7)
	assert_eq(Economy.cash_cents, cash)
	assert_eq(Economy.today().expenses.get("contract_penalty", 0), 0)


func test_strike_excludes_new_orders_for_two_days() -> void:
	var day := 1
	while day < 5000 and Sim.trade.disruption(day).is_empty():
		day += 1
	assert_true(day < 5000, "expected at least one seeded supplier strike")
	if day == 5000:
		return
	var strike := Sim.trade.disruption(day)
	assert_eq(strike.end_day, day + 1)
	var id := Catalog.ids_by_category(strike.category)[0]
	Economy.store_level = 12
	Clock.minutes = (day - 2) * Clock.DAY + 420
	var lines := [{"product_id": id, "cases": 1}]
	assert_true(Orders.place_order(lines, false).ok)
	Clock.advance(Clock.DAY)
	assert_eq(Inventory.units_in_cases(id), Catalog.get_product(id).case_units)
	var cash := Economy.cash_cents
	assert_true(not Orders.can_order(id))
	assert_true(not Orders.place_order(lines, false).ok)
	assert_eq(Economy.cash_cents, cash)
	for offer: Dictionary in Orders.offers():
		assert_true(offer.product_id != id)
	assert_true("Supplier strike" in " ".join(Market.news()))
	Clock.minutes += Clock.DAY
	assert_true(not Orders.can_order(id))
	Clock.minutes += Clock.DAY
	assert_true(Orders.can_order(id))


func test_weekly_costs_and_trend_follow_previous_quote() -> void:
	var before := {}
	for id: String in Catalog.all_ids():
		before[id] = Market.unit_cost(id)
	Clock.advance(7 * Clock.DAY)
	var up := false
	var down := false
	for id: String in Catalog.all_ids():
		var cost := Market.unit_cost(id)
		up = up or cost > before[id] * 1.05
		down = down or cost < before[id] * 0.95
		assert_eq(Market.cost_trend(id), signi(cost - before[id]), id)
	assert_true(up and down)


func test_renewal_close_boundary_and_invalid_saved_terms() -> void:
	assert_true(Sim.trade.sign("dry"))
	var signed := Sim.trade.to_save()
	assert_true(Sim.trade.validate_save(signed))
	assert_true(Sim.trade.validate_dates(signed, Clock.minutes, 1))
	assert_true(not Sim.trade.validate_dates(signed, 7 * Clock.DAY - 1, 1))
	signed.active.dry.end_day = 8
	assert_true(not Sim.trade.validate_dates(signed, Clock.minutes, 1))
	signed.active.dry.end_day = -9223372036854775807
	assert_true(not Sim.trade.validate_save(signed))
	assert_true(not Sim.trade.validate_save({"active": {}, "history": {"dry": [7, 8]}}))
	Clock.advance(7 * Clock.DAY - 2 - Clock.minutes)
	var final_quote := Market.unit_cost(PASTA)
	Clock.advance(1)
	assert_true(Market.unit_cost(PASTA) > final_quote)
	assert_true(not Sim.trade.sign("dry"))
	var archive := Sim.trade.to_save()
	assert_true(Sim.trade.validate_dates(archive, Clock.minutes, 1))
	assert_true(not Sim.trade.validate_dates(archive, Clock.minutes - 1, 1))
	Clock.advance(1)
	assert_true(Sim.trade.sign("dry"))
	Clock.advance(7 * Clock.DAY - 1)
	assert_eq(Market.cost_trend(PASTA), signi(Market.unit_cost(PASTA) - final_quote))
	assert_eq(Sim.trade.to_save().history.dry, [7, 14])
	assert_true(Sim.trade.validate_save(Sim.trade.to_save()))
