class_name AchievementSystem
extends Node
## Unlocks are permanent within a save. Only their IDs and game minutes persist.

signal achievement_unlocked(id: String)

var _definitions: Dictionary = {}
var _unlocked: Dictionary = {}


func _ready() -> void:
	for row: Dictionary in Sim.read_data("achievements"):
		_definitions[row.id] = row
	Economy.cash_changed.connect(_on_cash)
	Economy.day_report_ready.connect(_on_report)
	Economy.level_up.connect(_on_level)
	Reputation.changed.connect(_on_rating)
	Orders.order_placed.connect(_on_order)
	Sim.staff.staff_changed.connect(func(role: String, hired: bool) -> void:
		if hired:
			_unlock("hire_" + role))
	Sim.incidents.spill_cleaned.connect(func(_id: int) -> void: _unlock("clean_spill"))
	Sim.incidents.theft_attempt.connect(func(_visit: String, _pid: String, stopped: bool) -> void:
		if stopped:
			_unlock("stop_theft"))
	Sim.bank.loan_changed.connect(func(balance: int) -> void:
		if balance == 0:
			_unlock("repaid"))
	Sim.promotions.flyer_published.connect(func(_discounts: Dictionary) -> void: _unlock("flyer"))
	Sim.expansion.stage_bought.connect(func(_stage: int) -> void: _unlock("expansion"))


func reset_new_game() -> void:
	_unlocked.clear()


## Resolve names at display time so switching language updates existing badges.
func all() -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	for row: Dictionary in _definitions.values():
		rows.append({"id": row.id, "name": tr(row.name), "description": tr(row.description)})
	return rows


func is_unlocked(id: String) -> bool:
	return _unlocked.has(id)


func unlocked() -> Dictionary:
	return _unlocked.duplicate()


func _unlock(id: String) -> void:
	if is_unlocked(id) or not _definitions.has(id):
		return
	_unlocked[id] = Clock.minutes
	achievement_unlocked.emit(id)


func _on_cash(_cash: int, _delta: int, reason: String) -> void:
	if reason != "sales":
		return
	_unlock("first_sale")
	if Economy.xp >= 100000:
		_unlock("sales_1000")
	if Economy.xp >= 1000000:
		_unlock("sales_10000")


func _on_report(report: Dictionary) -> void:
	if report.customers >= 50:
		_unlock("customers_50")
	if report.items_sold >= 100:
		_unlock("items_100")
	if report.net_profit > 0:
		_unlock("profit")
	if report.items_sold >= 25 and report.waste_cents == 0:
		_unlock("no_waste")
	if report.day >= 7:
		_unlock("week")
	if report.day >= 4 * int(Sim.config.clock.season_days):
		_unlock("year")


func _on_level(level: int) -> void:
	for milestone: int in [3, 6, 9, 12]:
		if level >= milestone:
			_unlock("level_%d" % milestone)


func _on_rating(stars: float) -> void:
	if stars >= 4.0:
		_unlock("stars_4")
	if stars >= 4.5:
		_unlock("stars_45")


func _on_order(order: Dictionary) -> void:
	_unlock("order")
	if order.express:
		_unlock("express")


func to_save() -> Dictionary:
	return {"unlocked": unlocked()}


func validate_save(d: Dictionary) -> bool:
	if not d.get("unlocked") is Dictionary:
		return false
	for id: Variant in d.unlocked:
		if not id is String or not _definitions.has(id) or not d.unlocked[id] is int or d.unlocked[id] < 0:
			return false
	return true


func from_save(d: Dictionary) -> void:
	_unlocked = d.unlocked.duplicate()
