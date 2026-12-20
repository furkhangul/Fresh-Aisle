extends "res://tests/test_case.gd"

const Demand := preload("res://scripts/sim/demand_model.gd")
const Inflation := preload("res://scripts/sim/inflation_model.gd")
const WeatherTable := preload("res://scripts/sim/weather_model.gd")


func test_streams_reset_and_resume() -> void:
	var first := Sim.rng("test").randi()
	var saved := Sim.to_save()
	var second := Sim.rng("test").randi()
	Sim.new_game(42)
	Sim.rng("other").randi()
	assert_eq(Sim.rng("test").randi(), first)
	Sim.from_save(saved)
	assert_eq(Sim.rng("test").randi(), second)
	Sim.new_game()
	assert_true(Sim.seed != 0)


func test_calendar_and_hours() -> void:
	assert_eq(Clock.minutes, 420)
	assert_eq(Clock.format_date(), "Mon · Spring 1 · Year 1")
	assert_near(Clock.day_progress(), 7.0 / 24)
	assert_true(not Clock.is_open())
	Clock.advance(65)
	assert_eq(Clock.format_time(), "08:05")
	assert_true(Clock.is_open())
	Clock.advance(835)
	assert_true(not Clock.is_open())
	Clock.advance(6 * 1440 + 599 - Clock.minutes)
	assert_eq(Clock.weekday(), 6)
	assert_true(not Clock.is_open())
	Clock.advance(1)
	assert_true(Clock.is_open())
	Clock.advance(480)
	assert_true(not Clock.is_open())
	assert_eq(Clock.format_time(), "18:00")
	Clock.advance(56 * 1440 - Clock.minutes)
	assert_eq([Clock.day(), Clock.season(), Clock.day_of_season(), Clock.year()], [57, 0, 1, 2])


func test_sleep_signal_order() -> void:
	var events := []
	var ticks := []
	Clock.minutes = 13 * 1440 + 599
	Clock.store_opened.connect(func() -> void: events.append("open"), CONNECT_ONE_SHOT)
	Clock.store_closed.connect(func() -> void: events.append("close"), CONNECT_ONE_SHOT)
	Clock.day_ended.connect(func(d: int) -> void: events.append("end%d" % d), CONNECT_ONE_SHOT)
	Clock.season_changed.connect(func(s: int) -> void: events.append("season%d" % s), CONNECT_ONE_SHOT)
	Clock.day_started.connect(func(d: int) -> void: events.append("start%d" % d), CONNECT_ONE_SHOT)
	var capture := func(t: int) -> void: ticks.append(t)
	Clock.minute_tick.connect(capture)
	Clock.sleep_until_morning()
	Clock.minute_tick.disconnect(capture)
	assert_eq(events, ["open", "close", "end14", "season1", "start15"])
	assert_eq(ticks.size(), 1440 - 599 + 420)
	assert_eq(ticks.back(), Clock.minutes)
	assert_eq(Clock.format_time(), "07:00")


func test_sleep_after_close_never_crosses_store_hours() -> void:
	var openings: Array[int] = []
	var capture := func() -> void: openings.append(Clock.minutes)
	Clock.store_opened.connect(capture)
	var sunday := 6 * 1440
	Clock.minutes = sunday + 18 * 60 - 1
	assert_true(not Clock.try_sleep_until_morning())
	assert_eq(Clock.minutes, sunday + 1079)
	for t: int in [1080, 1439, 1440, 1441, 1440 + 419]:
		Clock.minutes = sunday + t
		assert_true(Clock.can_sleep())
		assert_true(Clock.try_sleep_until_morning())
		assert_eq(Clock.minutes, sunday + 1440 + 420)
		assert_true(not Clock.can_sleep())
	Clock.store_opened.disconnect(capture)
	assert_eq(openings, [])
	Clock.minutes = 7 * 1440 + 1320
	assert_true(Clock.can_sleep())
	Population.in_store = 1
	assert_true(not Clock.try_sleep_until_morning())
	assert_eq(Clock.minutes, 7 * 1440 + 1320)
	Population.in_store = 0


func test_process_pause_and_rate() -> void:
	Clock._process(2.0)
	assert_eq(Clock.minutes, 420)
	Clock.paused = false
	Clock.seconds_per_minute = 0.5
	Clock._process(1.25)
	assert_eq(Clock.minutes, 422)
	Clock._process(0.25)
	assert_eq(Clock.minutes, 423)


func test_catalogue() -> void:
	assert_true(Catalog.all_ids().size() >= 150)
	assert_eq(Catalog.all_ids().size(), Sim.read_data("products").products.size())
	assert_true("milk_1l" in Catalog.ids_by_category("dairy"))
	assert_eq(Catalog.unit_size("pasta_500"), Vector3(0.14, 0.20, 0.05))
	for id: String in Catalog.all_ids():
		assert_true(Catalog.unit_size(id).min_axis_index() >= 0 and Catalog.unit_size(id).length() > 0)
		assert_eq(Catalog.is_unlocked(id), Catalog.get_product(id).licence == 1)
		assert_eq(Market.reference_price(id) % 10, 9)
		assert_eq(Market.case_cost(id), Market.unit_cost(id) * Catalog.get_product(id).case_units)


func test_probability_and_expiry() -> void:
	var cfg: Dictionary = Sim.config.market
	for k: int in [3, 4, 5, 6, 7, 9, 10]:
		var previous := 1.0
		for i: int in range(0, 171):
			var probability := Demand.probability(i / 100.0, k, 1.0, cfg)
			assert_true(probability <= previous)
			previous = probability
		assert_near(Demand.probability(1.15, k, 1.0, cfg), 0.5)
		assert_eq(previous, 0.0)
	assert_true(Demand.eligible(70, 100, 1, cfg))
	assert_true(not Demand.eligible(71, 100, 1, cfg))
	var visit := {"price_sensitivity": 6.0}
	assert_true(not Market.will_buy(visit, "milk_1l", 1, -1))
	assert_true(not Market.will_buy(visit, "milk_1l", 999, 5))
	assert_true(not Market.will_buy(visit, "milk_1l", Market.reference_price("milk_1l"), 1))


func test_weekly_rate_and_seasonal_supply() -> void:
	var cfg: Dictionary = Sim.config.market
	var rate := 0.003
	for i: int in 100:
		rate = Inflation.next_rate(rate, Sim.rng("test"), cfg)
		assert_true(rate >= cfg.weekly_min and rate <= cfg.weekly_max)
	assert_eq(Inflation.retail(135), 139)
	assert_eq(Market.cost_trend("watermelon"), 0)
	Clock.advance(14 * 1440 - Clock.minutes)
	assert_true(Market.inflation_index > 1.0)
	assert_eq(Market.cost_trend("watermelon"), -1)
	assert_true(Market.demand_multiplier("ice_cream") >= 3.0)
	assert_true(not Market.news().is_empty())


func test_forecast_replay_and_events() -> void:
	var forecast := Weather.forecast(56)
	assert_eq(Weather.forecast(56), forecast)
	var updates := []
	var capture := func(w: Dictionary) -> void: updates.append(w)
	Weather.weather_changed.connect(capture)
	Clock.advance(56 * 1440)
	Weather.weather_changed.disconnect(capture)
	assert_eq(updates, forecast)
	assert_eq(Weather.today(), forecast.back())
	var table: Dictionary = Sim.read_data("weather")
	for season: int in 4:
		for i: int in 20:
			var w := WeatherTable.sample(season, Sim.rng("samples"), table)
			assert_true(w.kind != "snow" or season == 3)
			assert_true(w.kind != "heat" or season == 1)
	var events: Array[Dictionary] = [Sim.events.rain]
	assert_near(Demand.multiplier(Catalog.get_product("umbrella"), 0, events), 7.2)


func test_cashier_wage_once_per_shift_across_reload() -> void:
	const WAGE := 8500
	assert_true(not Economy.pay_cashier(0))
	assert_true(Economy.pay_cashier(WAGE))
	assert_true(Economy.pay_cashier(WAGE))
	assert_eq(Economy.cash_cents, 500000 - WAGE)
	var save := Economy.to_save()
	Sim.new_game(42)
	Economy.from_save(save)
	assert_true(Economy.pay_cashier(WAGE))
	assert_eq(Economy.today().expenses.wages, WAGE)
	save.erase("cashier_paid_day")
	Economy.from_save(save)
	assert_true(Economy.pay_cashier(WAGE))
	assert_eq(Economy.cash_cents, 500000 - WAGE)
	Clock.advance(1440)
	assert_true(Economy.pay_cashier(WAGE))
	assert_eq(Economy.today().expenses.wages, WAGE)
	assert_eq(Economy.cash_cents, 500000 - 2 * WAGE - 12100)
	Clock.advance(1440)
	assert_true(Economy.spend(Economy.cash_cents + 50000, "stock"))
	assert_true(not Economy.pay_cashier(WAGE))
	assert_eq(Economy.today().expenses.wages, 0)
	Economy.earn(WAGE, "loan")
	assert_true(Economy.pay_cashier(WAGE))
	assert_eq(Economy.cash_cents, -50000)


func test_change_and_cash_bridge() -> void:
	var reports: Array[Dictionary] = []
	Economy.day_report_ready.connect(func(r: Dictionary) -> void: reports.append(r), CONNECT_ONE_SHOT)
	assert_true(Economy.spend(18644, "stock"))
	Economy.record_sale("pasta_500", 1, 119472, 85)
	var basket := [{"product_id": "pasta_500", "price": 159}, {"product_id": "pasta_500", "price": 219}]
	SaleBook.commit(basket, 378, -25)
	assert_eq(Economy.today().change_refunded, 25)
	assert_eq(Economy.cash_cents, 500000 - 18644 + 119850)
	Clock.advance(1439 - Clock.minutes)
	var r := reports[0]
	assert_eq([r.cash_start, r.revenue, r.change_refunded, r.change_overpaid], [500000, 119850, 25, 0])
	assert_eq(r.cash_end, 589106)
	assert_eq(Economy.today().cash_start, r.cash_end)
	assert_eq(Economy.today().change_refunded, 0)
	Clock.advance(1)
	Economy.earn(40, "refund")
	assert_true(Economy.spend(Economy.cash_cents + 50000, "stock"))
	var profit: int = Economy.today().net_profit
	Economy.record_change_error(30)
	assert_eq(Economy.cash_cents, -50030)
	assert_eq(Economy.today().net_profit, profit)
	var save := Economy.to_save()
	Sim.new_game(42)
	Economy.from_save(save)
	r = Economy.today()
	assert_eq([r.change_overpaid, r.other_income], [30, 40])
	assert_eq(r.cash_start + r.revenue + r.other_income - r.expenses.stock - r.change_overpaid, r.cash_end)
