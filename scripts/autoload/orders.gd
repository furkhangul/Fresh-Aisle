extends Node
## Validate the whole cart before charging. The delivery owns a snapshot of its lines.

signal order_placed(order: Dictionary)
signal delivery_arrived(order_id: String, case_ids: PackedStringArray)
## At midnight, yesterday's cart becomes available or expires.
signal reorder_changed

var _cfg: Dictionary
var _pending: Array[Dictionary] = []
var _next_id: int
var _history := {}  # placement day -> {product_id: total cases}


func _ready() -> void:
	Clock.minute_tick.connect(_deliver)
	Clock.hour_changed.connect(_on_hour)


func reset_new_game() -> void:
	_cfg = Sim.config.orders
	_pending.clear()
	_history.clear()
	_next_id = 1


func offers() -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for id: String in Catalog.all_ids():
		# Retain locked previews. Once licensed, show only suppliers taking orders.
		if Catalog.is_unlocked(id) and not can_order(id):
			continue
		result.append({"product_id": id, "case_units": Catalog.get_product(id).case_units,
			"case_cost": Market.case_cost(id), "trend": Market.cost_trend(id),
			"unlocked": Catalog.is_unlocked(id)})
	return result


func quote(lines: Array, express: bool) -> Dictionary:
	var subtotal := 0
	var error := tr("Empty order") if lines.is_empty() else ""
	for line: Variant in lines:
		if not line is Dictionary or not line.get("product_id") is String or not line.get("cases") is int:
			error = tr("Invalid order line")
			break
		if not can_order(line.product_id) or line.cases <= 0:
			error = tr("Invalid or locked product or quantity")
			break
		var cost := Market.case_cost(line.product_id)
		if line.cases > (9223372036854775807 - subtotal - int(_cfg.express_fee) - int(_cfg.delivery_fee)) / cost:
			error = tr("Quantity too large")
			break
		subtotal += line.cases * cost
	var fee: int = 0 if subtotal >= _cfg.free_at else int(_cfg.delivery_fee)
	var eta: int = Clock.day() * 1440 + int(_cfg.delivery_minute)
	if express:
		eta = Clock.minutes + int(_cfg.express_minutes)
		fee += int(_cfg.express_fee)
		if not Clock.is_open() or eta >= (Clock.day() - 1) * 1440 + Clock.closing_minute_of_day(Clock.day()):
			error = tr("Express delivery must fit within store hours")
	var result := {"subtotal": subtotal, "delivery_fee": fee, "total": subtotal + fee, "eta_minute": eta}
	if not error.is_empty():
		result.error = error
	return result


func place_order(lines: Array, express: bool) -> Dictionary:
	var q := quote(lines, express)
	var result := {"ok": false, "order_id": "", "total": q.total, "eta_minute": q.eta_minute,
		"error": q.get("error", "")}
	if not result.error.is_empty():
		return result
	if not Economy.can_afford(q.total):
		result.error = tr("Insufficient funds")
		return result
	Economy.spend(q.subtotal, "stock")
	Economy.spend(q.delivery_fee, "delivery")
	result.order_id = "order_%d" % _next_id
	_next_id += 1
	result.ok = true
	var order := result.duplicate()
	order.lines = lines.duplicate(true)
	order.express = express
	_pending.append(order)
	_pending.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.eta_minute < b.eta_minute)
	var totals: Dictionary = _history.get_or_add(Clock.day(), {})
	for line: Dictionary in order.lines:
		totals[line.product_id] = totals.get(line.product_id, 0) + line.cases
	order_placed.emit(order.duplicate(true))
	return result


func _on_hour(hour: int) -> void:
	if hour == 0 and not _history.is_empty():
		_history.erase(Clock.day() - 2)
		reorder_changed.emit()


## Editable {product_id, cases} lines from all successful orders placed yesterday.
## Skip unavailable products. Call quote/place_order separately for today's terms.
func reorder_yesterday() -> Array[Dictionary]:
	var lines: Array[Dictionary] = []
	var totals: Dictionary = _history.get(Clock.day() - 1, {})
	for id: String in totals:
		if can_order(id):
			lines.append({"product_id": id, "cases": totals[id]})
	return lines


func pending() -> Array[Dictionary]:
	return _pending.duplicate(true)


func _deliver(now: int) -> void:
	while not _pending.is_empty() and _pending[0].eta_minute <= now:
		var order: Dictionary = _pending.pop_front()
		var ids := PackedStringArray()
		for line: Dictionary in order.lines:
			var count: int = Catalog.get_product(line.product_id).case_units
			for i: int in line.cases:
				ids.append(Inventory.create_case(line.product_id, count, "dock"))
		delivery_arrived.emit(order.order_id, ids)


func to_save() -> Dictionary:
	return {"pending": pending(), "next": _next_id, "history": _history.duplicate(true)}


func validate_history(d: Dictionary, day: int) -> bool:
	var history: Variant = d.get("history", {})
	if not history is Dictionary:
		return false
	for placed: Variant in history:
		if not placed is int or placed < maxi(1, day - 1) or placed > day or not history[placed] is Dictionary:
			return false
		var totals: Dictionary = history[placed]
		for id: Variant in totals:
			if not id is String or Catalog.get_product(id).is_empty() or not totals[id] is int or totals[id] < 1:
				return false
	return true


func from_save(d: Dictionary) -> void:
	_pending.assign(d.pending.duplicate(true))
	_next_id = d.next
	_history = d.get("history", {}).duplicate(true)


func can_order(id: String) -> bool:
	return Catalog.is_available(id) and Sim.trade.disruption().get("category") != Catalog.get_product(id).category
