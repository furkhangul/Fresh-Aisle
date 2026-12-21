extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")


func _close() -> void:
	Clock.advance(Clock.day() * Clock.DAY - 1 - Clock.minutes)
	Clock.advance(1)


func test_chart_series_are_calendar_aligned_and_visit_weighted() -> void:
	assert_eq(Sim.stats.daily(), [])
	assert_eq(Sim.stats.weekly(), [])
	Economy.record_sale("pasta_500", 3, 100, 40)
	Economy.record_sale("rice_1kg", 1, 150, 50)
	Economy.record_customer()
	Economy.record_waste("rice_1kg", 1, 50)
	Reputation.add_satisfaction(0.2)
	_close()
	var first := Sim.stats.daily()[0]
	assert_eq(first.day, 1)
	assert_eq(first.week, 1)
	assert_eq(first.revenue, 450)
	assert_eq(first.customers, 1)
	assert_eq(first.waste, 50)
	assert_eq(first.top_sellers[0], {"id": "pasta_500", "qty": 3, "revenue": 300})
	assert_near(first.satisfaction, 0.2)
	first.top_sellers[0].qty = 999
	assert_eq(Sim.stats.daily()[0].top_sellers[0].qty, 3)
	Economy.record_sale("rice_1kg", 4, 200, 50)
	Economy.record_customer()
	for i: int in 3:
		Reputation.add_satisfaction(1.0)
	_close()
	Clock.advance(5 * Clock.DAY)
	Economy.record_sale("pasta_500", 4, 190, 60)
	_close()
	var days := Sim.stats.daily()
	var weeks := Sim.stats.weekly()
	assert_eq(days.size(), 8)
	assert_eq(weeks.size(), 2)
	assert_eq(Sim.stats.daily(2), days.slice(6))
	assert_eq(Sim.stats.weekly(1), [weeks[1]])
	assert_eq(weeks[0].day, 7)
	assert_eq(weeks[0].customers, 2)
	assert_eq(weeks[0].revenue, 1250)
	assert_eq(weeks[0].waste, 50)
	assert_eq(weeks[0].top_sellers[0], {"id": "rice_1kg", "qty": 5, "revenue": 950})
	assert_near(weeks[0].satisfaction, 0.8)
	assert_eq(weeks[1].day, 8)
	assert_eq(weeks[1].week, 2)
	assert_eq(weeks[1].satisfaction, 0.0)
	var profit := 0
	for row: Dictionary in days:
		profit += row.profit
	assert_eq(weeks[0].profit + weeks[1].profit, profit)
	var total := Sim.stats.summary()
	assert_eq(total.top_sellers[0], {"id": "pasta_500", "qty": 7, "revenue": 1060})
	assert_eq(total.profit, profit)
	assert_eq(total.revenue, 2010)
	assert_eq(total.cash_cents, Economy.cash_cents)
	assert_near(total.satisfaction, 0.8)


func test_stats_resume_midday_and_reject_corrupt_history() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	Economy.record_sale("pasta_500", 3, 100, 60)
	_close()
	Reputation.add_satisfaction(0.75)
	var before := Sim.stats.to_save()
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(91)
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_eq(Sim.stats.to_save(), before)
	Reputation.add_satisfaction(0.25)
	_close()
	assert_near(Sim.stats.daily(1)[0].satisfaction, 0.5)
	var data := Sim.stats.to_save()
	assert_true(Sim.stats.validate_save(data))
	assert_true(not Sim.stats.valid_session(data, Clock.DAY, false))
	for defect: String in ["score", "sales", "day", "visits", "streak"]:
		var bad := data.duplicate(true)
		match defect:
			"score": bad.days[1].score_sum = NAN
			"sales": bad.days[0].top_sellers[0].revenue = 50000
			"day": bad.days[1].day = 1
			"visits": bad.visits = -1
			"streak": bad.consecutive_losses = 2
		assert_true(not Sim.stats.validate_save(bad), defect)


func test_bankruptcy_warns_then_ends_once_and_restart_clears_it() -> void:
	var warnings := []
	var endings := []
	var warn := func(streak: int) -> void: warnings.append(streak)
	var finish := func(report: Dictionary) -> void: endings.append(report)
	Sim.stats.bankruptcy_warning.connect(warn)
	Sim.stats.game_over.connect(finish)
	assert_true(Economy.spend(Economy.cash_cents + 50000, "stock"))
	Clock.advance(3 * Clock.DAY - Clock.minutes)
	assert_eq(warnings, [3])
	assert_eq(endings, [])
	assert_eq(Sim.stats.consecutive_losses, 3)
	assert_true(not Sim.stats.bankrupt)
	var files := SaveTests.new()
	var slot := files._unused_slot()
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(8)
	assert_true(SaveGame.load_game(slot))
	Clock.paused = false
	Clock.advance(Clock.closing_minute_of_day(Clock.day()))
	assert_true(Clock.try_sleep_until_morning())
	assert_eq(Clock.minutes, 4 * Clock.DAY - 1)
	assert_true(not Clock.try_sleep_until_morning())
	assert_true(Clock.paused)
	assert_true(Sim.stats.bankrupt)
	assert_eq(endings.size(), 1)
	assert_eq(endings[0].day, 4)
	assert_eq(endings[0].cash_cents, Economy.cash_cents)
	assert_eq(endings[0].level, Economy.store_level)
	assert_eq(endings[0].profit, Economy.cash_cents + 50000)
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(19)
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_true(Sim.stats.bankrupt and Clock.paused)
	assert_eq(Sim.stats.summary(), endings[0])
	Clock.paused = false
	Clock._process(10.0)
	assert_eq(Clock.minutes, 4 * Clock.DAY - 1)
	Clock.advance(Clock.DAY)
	assert_eq(Sim.stats.summary(), endings[0])
	assert_eq(warnings, [3])
	assert_eq(endings.size(), 1)
	Sim.stats.bankruptcy_warning.disconnect(warn)
	Sim.stats.game_over.disconnect(finish)
	Sim.new_game(42)
	assert_true(not Sim.stats.bankrupt)
	assert_eq(Sim.stats.consecutive_losses, 0)
	assert_eq(Sim.stats.daily(), [])
	assert_eq(Clock.day(), 1)


func test_debt_boundary_recovery_and_sandbox() -> void:
	# Exactly -$500 after mandatory bills is still within the overdraft.
	Economy.cold_appliances = 0
	var bills: int = Sim.config.economy.rent + Sim.config.economy.utilities
	assert_true(Economy.spend(Economy.cash_cents + 50000 - bills, "stock"))
	_close()
	assert_eq(Economy.cash_cents, -50000)
	assert_eq(Sim.stats.consecutive_losses, 0)
	Clock.advance(2 * Clock.DAY)
	assert_eq(Sim.stats.consecutive_losses, 2)
	Economy.earn(100000, "loan")
	_close()
	assert_eq(Sim.stats.consecutive_losses, 0)
	Sim.new_game(42, {"sandbox": true, "start_cash_cents": 0})
	assert_true(Economy.spend(Economy.cash_cents + 50000, "stock"))
	Clock.advance(6 * Clock.DAY)
	assert_true(Economy.cash_cents < -50000)
	assert_eq(Sim.stats.consecutive_losses, 0)
	assert_true(not Sim.stats.bankrupt)
	assert_eq(Sim.stats.daily().size(), 6)
	var snapshot := Sim.stats.to_save()
	assert_true(Sim.stats.valid_session(snapshot, Clock.minutes, true))
	assert_true(not Sim.stats.valid_session(snapshot, Clock.minutes, false))


func test_legacy_history_starts_with_next_close() -> void:
	Clock.advance(9 * Clock.DAY)
	var old := SaveGame.to_save()
	for key: String in ["Stats", "Pickups", "Trade", "Loyalty"]:
		old.erase(key)
	assert_true(SaveGame.validate_services(old, Clock.minutes, Economy.store_level))
	SaveGame.from_save(old)
	assert_eq(Sim.stats.daily(), [])
	_close()
	assert_eq(Sim.stats.weekly()[0].week, 2)
	assert_eq(Sim.stats.weekly()[0].day, 10)
	assert_true(Sim.stats.validate_save(Sim.stats.to_save()))
