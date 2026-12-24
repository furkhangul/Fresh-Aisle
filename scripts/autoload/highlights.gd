extends Node
## Track paid checkouts and review extremes independently of the bounded review
## feed. Only the current counters and the last settled snapshot are retained.

signal highlights_ready(summary: Dictionary)

const REVIEWS := ["happiest_review", "angriest_review"]

var _hours := {}
var _basket := {}
var _today := {}
var _last := {}


func _ready() -> void:
	Economy.items_sold.connect(_sold)
	Economy.cash_changed.connect(_cash)
	Economy.customer_served.connect(_served)
	Reputation.review_added.connect(_review)
	Economy.day_report_ready.connect(_close)


func reset_new_game() -> void:
	_last = {}
	_clear_counters()


func _clear_counters() -> void:
	_hours.clear()
	_basket = {"qty": 0, "revenue": 0}
	_today = {"biggest_basket": {}, "happiest_review": {}, "angriest_review": {}}


# Every checkout path (including pickup) books its lines before counting the customer.
func _sold(_product_id: String, qty: int) -> void:
	_basket.qty += qty


func _cash(_balance: int, delta: int, reason: String) -> void:
	if reason == "sales":
		_basket.revenue += delta


func _served() -> void:
	var hour := Clock.hour()
	_hours[hour] = _hours.get(hour, 0) + 1
	var best: Dictionary = _today.biggest_basket
	if _basket.qty > 0 and (best.is_empty() or _basket.qty > best.qty or (
			_basket.qty == best.qty and _basket.revenue > best.revenue)):
		_today.biggest_basket = _basket
	_basket = {"qty": 0, "revenue": 0}


func _review(review: Dictionary) -> void:
	if review.day != Clock.day():
		return
	if _today.happiest_review.is_empty() or review.stars > _today.happiest_review.stars:
		_today.happiest_review = review.duplicate()
	if _today.angriest_review.is_empty() or review.stars < _today.angriest_review.stars:
		_today.angriest_review = review.duplicate()


func _snapshot(report: Dictionary, settled: bool) -> Dictionary:
	var result := _today.duplicate(true)
	result.day = report.day
	result.final = settled
	result.best_seller = {} if report.top_products.is_empty() else report.top_products[0].duplicate()
	result.busiest_hour = {}
	for hour: int in _hours:
		var peak: Dictionary = result.busiest_hour
		if peak.is_empty() or _hours[hour] > peak.customers or (
				_hours[hour] == peak.customers and hour < peak.hour):
			result.busiest_hour = {"hour": hour, "customers": _hours[hour]}
	result.net_profit = report.net_profit
	result.profit_change = null
	for row: Dictionary in Sim.stats.daily(2):
		if row.day == report.day - 1:
			result.profit_change = report.net_profit - row.profit
	return result


func _close(report: Dictionary) -> void:
	_last = _snapshot(report, true)
	_clear_counters()
	highlights_ready.emit(daily_highlights())


## Latest closed day, or {} before the first close. After doors close and before
## settlement, final=false and net_profit still excludes the closing bills.
## Empty records are {}. Profit change is in cents, null without a prior report.
## The biggest basket ranks by quantity then revenue. Peak hour counts checkouts.
func daily_highlights() -> Dictionary:
	var result := _last.duplicate(true)
	if Clock.minutes % Clock.DAY >= Clock.closing_minute_of_day(Clock.day()) \
			and result.get("day", 0) != Clock.day():
		result = _snapshot(Economy.today(), false)
	if not result.is_empty():
		for key: String in REVIEWS:
			if not result[key].is_empty():
				result[key] = Reputation.render_review(result[key])
	return result


func to_save() -> Dictionary:
	return {"hours": _hours, "basket": _basket, "today": _today, "last": _last}.duplicate(true)


func from_save(d: Dictionary) -> void:
	_hours = d.hours.duplicate()
	_basket = d.basket.duplicate()
	_today = d.today.duplicate(true)
	_last = d.last.duplicate(true)


func _valid_basket(row: Variant, minimum: int) -> bool:
	return row is Dictionary and row.get("qty") is int and row.qty >= minimum \
		and row.get("revenue") is int and row.revenue >= 0


func _valid_activity(row: Variant) -> bool:
	if not row is Dictionary or not row.get("biggest_basket") is Dictionary \
			or (not row.biggest_basket.is_empty() and not _valid_basket(row.biggest_basket, 1)):
		return false
	for key: String in REVIEWS:
		var review: Variant = row.get(key)
		if not review is Dictionary:
			return false
		if review.is_empty():
			continue
		if not review.get("day") is int or review.day < 1 or not review.get("minute") is int \
				or not review.get("stars") is int or review.stars < 1 or review.stars > 5 \
				or not review.get("name") is String or not review.get("text") is String \
				or not review.get("item", "") is String:
			return false
	return true


func validate_save(d: Dictionary) -> bool:
	if not d.get("hours") is Dictionary or not _valid_basket(d.get("basket"), 0) \
			or not _valid_activity(d.get("today")) or not d.get("last") is Dictionary:
		return false
	for hour: Variant in d.hours:
		if not hour is int or hour < 0 or hour > 23 or not d.hours[hour] is int or d.hours[hour] <= 0:
			return false
	var last: Dictionary = d.last
	if last.is_empty():
		return true
	if not _valid_activity(last) or not last.get("day") is int or last.day < 1 \
			or not last.get("final") is bool or not last.final or not last.get("net_profit") is int \
			or not last.has("profit_change") or (last.profit_change != null and not last.profit_change is int):
		return false
	var product: Variant = last.get("best_seller")
	var peak: Variant = last.get("busiest_hour")
	return product is Dictionary and (product.is_empty() or (_valid_basket(product, 1) \
		and product.get("id") is String and not Catalog.get_product(product.id).is_empty())) \
		and peak is Dictionary and (peak.is_empty() or (peak.get("hour") is int and peak.hour >= 0 \
		and peak.hour < 24 and peak.get("customers") is int and peak.customers > 0))
