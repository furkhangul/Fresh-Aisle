extends Node
## Capture accounts once, after mandatory bills, interest and tax. The current
## day's visit scores are kept separately so a midday save cannot drop them.

signal bankruptcy_warning(consecutive: int)
signal game_over(summary: Dictionary)

const Model := preload("res://scripts/sim/stats_model.gd")
const WARNING_CLOSE := 3
const FINAL_CLOSE := WARNING_CLOSE + 1
const DEBT_LIMIT := -50000

var consecutive_losses := 0
var bankrupt: bool:
	get:
		return consecutive_losses >= FINAL_CLOSE

var _days: Array[Dictionary] = []
var _visits := 0
var _score_sum := 0.0


func _ready() -> void:
	Economy.day_report_ready.connect(_close)


func daily(limit: int = 0) -> Array[Dictionary]:
	return Model.series(_days, false, limit)


func weekly(limit: int = 0) -> Array[Dictionary]:
	return Model.series(_days, true, limit)


func summary() -> Dictionary:
	var result := Model.aggregate(_days)
	result.cash_cents = _days.back().cash_end if bankrupt else Economy.cash_cents
	result.level = _days.back().level if bankrupt else Economy.store_level
	return result


func record_satisfaction(value: float) -> void:
	if not bankrupt and is_finite(value):
		_visits += 1
		_score_sum += clampf(value, 0.0, 1.0)


func _close(report: Dictionary) -> void:
	if bankrupt or (not _days.is_empty() and report.day <= _days.back().day):
		return
	_days.append({"day": report.day, "revenue": report.revenue, "profit": report.net_profit,
		"customers": report.customers, "waste": report.waste_cents, "cash_end": report.cash_end,
		"level": Economy.store_level, "top_sellers": report.top_products.duplicate(true),
		"visits": _visits, "score_sum": _score_sum})
	_visits = 0
	_score_sum = 0.0
	if Sim.sandbox or report.cash_end >= DEBT_LIMIT:
		consecutive_losses = 0
		return
	consecutive_losses += 1
	if consecutive_losses == WARNING_CLOSE:
		bankruptcy_warning.emit(consecutive_losses)
	elif bankrupt:
		Clock.paused = true
		game_over.emit(summary())


func reset_new_game() -> void:
	_days.clear()
	_score_sum = 0.0
	_visits = 0
	consecutive_losses = 0


func to_save() -> Dictionary:
	return {"days": _days.duplicate(true), "score_sum": _score_sum, "visits": _visits,
		"consecutive_losses": consecutive_losses}


func from_save(d: Dictionary) -> void:
	_days.assign(d.days.duplicate(true))
	_score_sum = d.score_sum
	_visits = d.visits
	consecutive_losses = d.consecutive_losses
	if bankrupt:
		Clock.paused = true


func _valid_scores(row: Dictionary) -> bool:
	return row.get("visits") is int and row.visits >= 0 and row.get("score_sum") is float \
		and is_finite(row.score_sum) and row.score_sum >= 0.0 and row.score_sum <= row.visits


func _valid_day(row: Dictionary) -> bool:
	if not _valid_scores(row) or not row.get("profit") is int or not row.get("cash_end") is int \
			or not row.get("top_sellers") is Array or not row.get("level") is int \
			or row.level < 1 or row.level > Sim.config.economy.level_revenue.size():
		return false
	for key: String in ["customers", "waste", "revenue"]:
		if not row.get(key) is int or row[key] < 0:
			return false
	var sales := 0
	var seen := {}
	for item: Variant in row.top_sellers:
		if not item is Dictionary or not item.get("id") is String or seen.has(item.id) \
				or Catalog.get_product(item.id).is_empty() or not item.get("qty") is int or item.qty <= 0 \
				or not item.get("revenue") is int or item.revenue < 0:
			return false
		seen[item.id] = true
		sales += item.revenue
	return sales == row.revenue


func validate_save(d: Dictionary) -> bool:
	if not d.get("days") is Array or not _valid_scores(d) or not d.get("consecutive_losses") is int \
			or d.consecutive_losses < 0 or d.consecutive_losses > FINAL_CLOSE:
		return false
	var last_day := 0
	var losses := 0
	for row: Variant in d.days:
		if not row is Dictionary or not row.get("day") is int or row.day <= last_day \
				or (last_day > 0 and row.day != last_day + 1) or not _valid_day(row):
			return false
		last_day = row.day
		losses = losses + 1 if row.cash_end < DEBT_LIMIT else 0
	# Sandbox records full history but never accumulates a debt streak.
	return d.consecutive_losses == 0 or d.consecutive_losses == losses


## Check against the incoming session, after validating row types. A legacy
## save may have no history, or its series may begin after the first week.
func valid_session(d: Dictionary, minutes: int, sandbox: bool) -> bool:
	if not d.days.is_empty() and d.days.back().day > (minutes + 1) / Clock.DAY:
		return false
	if sandbox:
		return d.consecutive_losses == 0
	var streak := 0
	for row: Dictionary in d.days:
		if streak == FINAL_CLOSE:
			return false
		streak = streak + 1 if row.cash_end < DEBT_LIMIT else 0
	return d.consecutive_losses == streak
