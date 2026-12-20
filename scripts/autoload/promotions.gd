class_name PromotionSystem
extends Node
## A flyer runs for seven trading days, including publication day.
## Discounts never overwrite a manager's regular price or the wholesale quote.

signal flyer_published(discounts: Dictionary)
signal flyer_expired

const MAX_PRODUCTS := 3
const PERCENTAGES := [5, 10, 15, 20, 25, 30]
var _discounts := {}
var _end_day: int


func _ready() -> void:
	Clock.hour_changed.connect(_expire)


func reset_new_game() -> void:
	_discounts.clear()
	_end_day = 0


func _valid(lines: Dictionary, check_licences: bool) -> bool:
	if lines.is_empty() or lines.size() > MAX_PRODUCTS:
		return false
	for id: Variant in lines:
		if not id is String or Catalog.get_product(id).is_empty() or (check_licences and not Catalog.is_unlocked(id)):
			return false
		if not lines[id] is int or lines[id] not in PERCENTAGES:
			return false
	return true


func publish(discounts: Dictionary) -> bool:
	if not _discounts.is_empty() or not _valid(discounts, true):
		return false
	_discounts = discounts.duplicate()
	# A flyer published after closing gets all seven trading days starting tomorrow.
	_end_day = Clock.day() + 7 + int(Clock.minutes % Clock.DAY >= Clock.closing_minute_of_day(Clock.day()))
	_refresh(_discounts)
	flyer_published.emit(active())
	return true


func active() -> Dictionary:
	return _discounts.duplicate()


func days_left() -> int:
	return maxi(0, _end_day - Clock.day())


func discount_percent(id: String) -> int:
	return _discounts.get(id, 0)


func price(id: String, regular_cents: int) -> int:
	var percent := discount_percent(id)
	if percent == 0:
		return regular_cents
	# Divide first to avoid overflowing a 64-bit user-entered price.
	return maxi(1, (regular_cents / 100) * (100 - percent) + (regular_cents % 100 * (100 - percent) + 50) / 100)


func demand_multiplier(id: String) -> float:
	return 1.0 + discount_percent(id) * 0.05


func traffic_multiplier() -> float:
	var total := 0
	for percent: int in _discounts.values():
		total += percent
	return 1.0 + total * 0.003


func _expire(hour: int) -> void:
	if hour == 0 and not _discounts.is_empty() and days_left() == 0:
		var old := _discounts
		_discounts = {}
		_end_day = 0
		_refresh(old)
		flyer_expired.emit()


func _refresh(lines: Dictionary) -> void:
	for id: String in lines:
		Inventory.price_changed.emit(id, Inventory.get_price(id))


func to_save() -> Dictionary:
	return {"discounts": active(), "end_day": _end_day}


func validate_save(d: Dictionary) -> bool:
	if not d.get("discounts") is Dictionary or not d.get("end_day") is int:
		return false
	if d.discounts.is_empty():
		return d.end_day == 0
	return d.end_day > 0 and _valid(d.discounts, false)


func from_save(d: Dictionary) -> void:
	_discounts = d.discounts.duplicate()
	_end_day = d.end_day
