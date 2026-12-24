extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")


func _review(stars: int, name: String) -> void:
	Reputation.add_review({"name": name, "day": Clock.day(), "minute": Clock.minutes,
		"stars": stars, "text": "Out of %s today.", "item": "Milk"})


func _settle() -> void:
	Clock.advance(Clock.day() * Clock.DAY - 1 - Clock.minutes)


func test_highlights_from_close_to_final_report_and_next_day() -> void:
	assert_eq(Sim.daily_highlights(), {})
	Clock.advance(60)
	Economy.record_sale("pasta_500", 2, 100, 40)
	Economy.record_sale("rice_1kg", 2, 125, 50)
	Economy.record_customer()
	Economy.record_sale("rice_1kg", 1, 900, 50)
	Economy.record_customer()
	_review(5, "Sam")
	_review(1, "Ada")
	# Newer reviews can push both original extremes out of the phone feed.
	for i: int in int(Sim.config.feedback.review_limit):
		_review(3, "Lee")
	Clock.advance(60)
	Economy.record_sale("pasta_500", 4, 125, 40)
	Economy.record_customer()
	Clock.advance(Clock.closing_minute_of_day(1) - Clock.minutes)
	var preview := Sim.daily_highlights()
	assert_true(not preview.final)
	assert_eq(preview.best_seller, {"id": "pasta_500", "qty": 6, "revenue": 700})
	assert_eq(preview.busiest_hour, {"hour": 8, "customers": 2})
	assert_eq(preview.biggest_basket, {"qty": 4, "revenue": 500})
	assert_eq(preview.happiest_review.name, "Sam")
	assert_eq(preview.angriest_review.name, "Ada")
	assert_eq(preview.angriest_review.text, "Out of Milk today.")
	assert_eq(preview.profit_change, null)
	# A late checkout still counts. The peak remains the earlier hour on ties.
	for i: int in 2:
		Economy.record_sale("rice_1kg", 5, 125, 50)
		Economy.record_customer()
	var reports := []
	Sim.highlights.highlights_ready.connect(func(row: Dictionary) -> void:
		reports.append(row), CONNECT_ONE_SHOT)
	_settle()
	var first := Sim.daily_highlights()
	assert_eq(reports, [first])
	assert_true(first.final)
	assert_eq(first.best_seller, {"id": "rice_1kg", "qty": 13, "revenue": 2400})
	assert_eq(first.biggest_basket, {"qty": 5, "revenue": 625})
	assert_eq(first.busiest_hour, preview.busiest_hour)
	assert_eq(first.net_profit, Sim.stats.daily()[0].profit)
	assert_eq(first.profit_change, null)
	reports[0].best_seller.qty = -1
	Clock.advance(480)
	assert_eq(Sim.daily_highlights(), first)
	_settle()
	var second := Sim.daily_highlights()
	assert_eq(second.day, 2)
	assert_eq(second.profit_change, Sim.stats.daily()[1].profit - first.net_profit)
	for key: String in ["best_seller", "busiest_hour", "biggest_basket", "happiest_review", "angriest_review"]:
		assert_eq(second[key], {}, key)


func test_highlights_resume_counters_and_translate_after_load() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	Clock.advance(90)
	_review(2, "Ada")
	Economy.record_sale("pasta_500", 2, 125, 40)
	Economy.record_customer()
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(99)
	assert_true(SaveGame.load_game(slot))
	Economy.record_sale("rice_1kg", 1, 99, 40)
	Economy.record_customer()
	_settle()
	var closed := Sim.daily_highlights()
	assert_eq(closed.busiest_hour, {"hour": 8, "customers": 2})
	assert_eq(closed.biggest_basket, {"qty": 2, "revenue": 250})
	assert_eq(closed.angriest_review.name, "Ada")
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(21)
	assert_eq(Sim.daily_highlights(), {})
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_eq(Sim.daily_highlights(), closed)
	var locale := TranslationServer.get_locale()
	TranslationServer.set_locale("tr")
	assert_eq(Sim.daily_highlights().angriest_review.text, Reputation.reviews()[0].text)
	TranslationServer.set_locale(locale)
	var bad := Sim.highlights.to_save()
	bad.hours[24] = 1
	assert_true(not Sim.highlights.validate_save(bad))
	bad = Sim.highlights.to_save()
	bad.last.angriest_review.stars = 7
	assert_true(not Sim.highlights.validate_save(bad))
	assert_eq(Sim.daily_highlights(), closed)
