extends Node
## Two short collection windows per day. No reservation or missed-order fee.
## Picking commits the quoted price, even if the shelf ticket has changed.

signal order_received(order: Dictionary)
signal order_expired(id: String)

const WINDOW := 120
const NOTICE := 60
const ARRIVALS := {"online": 60, "phone": 300}

var _pending: Array[Dictionary] = []
var _completed := 0
var _missed := 0
var _revenue := 0
var _last_miss := -NOTICE


func _ready() -> void:
	Clock.minute_tick.connect(_tick)


func _tick(now: int) -> void:
	if not _pending.is_empty() and now >= _pending[0].deadline:
		var order: Dictionary = _pending.pop_front()
		_missed += 1
		_last_miss = now
		order_expired.emit(order.id)
	if now % 60 != 0:
		return
	var since_open := now % Clock.DAY - Clock.opening_minute_of_day(Clock.day())
	for channel: String in ARRIVALS:
		if since_open == ARRIVALS[channel]:
			_offer(channel)


func _offer(channel: String) -> void:
	var available := PackedStringArray()
	var stocked := PackedStringArray()
	for id: String in Catalog.all_ids():
		if Catalog.is_available(id):
			available.append(id)
			if Inventory.units_on_shelves(id) > 0:
				stocked.append(id)
	# Prefer achievable orders. A store with bare shelves still gets requests.
	var pool := available if stocked.is_empty() else stocked
	if pool.is_empty():
		return
	var rng := Sim.rng("pickups")
	var lines: Array[Dictionary] = []
	var total := 0
	for i: int in mini(2, pool.size()):
		var index := rng.randi_range(0, pool.size() - 1)
		var id := pool[index]
		pool.remove_at(index)
		var limit := clampi(Inventory.units_on_shelves(id), 1, 3)
		var qty := rng.randi_range(1, limit)
		var price := roundi(mini(Inventory.get_price(id), Market.reference_price(id)) * 1.10)
		lines.append({"product_id": id, "qty": qty, "price": price})
		total += qty * price
	var order := {"id": "pickup_%d_%s" % [Clock.day(), channel], "channel": channel,
		"lines": lines, "total": total, "deadline": Clock.minutes + WINDOW}
	_pending.append(order)
	order_received.emit(order.duplicate(true))


func pending() -> Array[Dictionary]:
	return _pending.duplicate(true)


func fulfill(id: String) -> bool:
	if _pending.is_empty() or _pending[0].id != id or Clock.minutes >= _pending[0].deadline:
		return false
	# Claim before the first stock or cash signal can re-enter fulfillment.
	var order: Dictionary = _pending.pop_front()
	if not Inventory.take_pickup(order.lines):
		_pending.push_front(order)
		return false
	_completed += 1
	_revenue += order.total
	for line: Dictionary in order.lines:
		Economy.record_sale(line.product_id, line.qty, line.price, Market.unit_cost(line.product_id))
	Economy.record_customer()
	return true


func summary() -> Dictionary:
	return {"completed": _completed, "missed": _missed, "revenue": _revenue}


func news() -> PackedStringArray:
	var result := PackedStringArray()
	for order: Dictionary in _pending:
		var due: String = "%02d:%02d" % [order.deadline % Clock.DAY / 60, order.deadline % 60]
		if order.channel == "online":
			result.append(tr("Online pickup due by %s") % due)
		else:
			result.append(tr("Phone pickup due by %s") % due)
	if Clock.minutes < _last_miss + NOTICE:
		result.append(tr("Pickup window missed"))
	return result


func reset_new_game() -> void:
	_pending.clear()
	_completed = 0
	_missed = 0
	_revenue = 0
	_last_miss = -NOTICE


func to_save() -> Dictionary:
	var data := summary()
	data.pending = pending()
	data.last_miss = _last_miss
	return data


func from_save(d: Dictionary) -> void:
	_pending.assign(d.pending.duplicate(true))
	_completed = d.completed
	_missed = d.missed
	_revenue = d.revenue
	_last_miss = d.last_miss


func validate_save(d: Dictionary) -> bool:
	for key: String in ["completed", "missed", "revenue"]:
		if not d.get(key) is int or d[key] < 0:
			return false
	if not d.get("last_miss") is int or d.last_miss < -NOTICE \
			or not d.get("pending") is Array or d.pending.size() > 1:
		return false
	for order: Variant in d.pending:
		if not order is Dictionary or not order.get("deadline") is int or order.deadline < WINDOW \
				or not order.get("channel") in ARRIVALS or not order.get("total") is int \
				or not order.get("lines") is Array or order.lines.size() not in [1, 2]:
			return false
		var day: int = order.deadline / Clock.DAY + 1
		if order.get("id") != "pickup_%d_%s" % [day, order.channel] \
				or order.deadline % Clock.DAY != Clock.opening_minute_of_day(day) + ARRIVALS[order.channel] + WINDOW:
			return false
		var seen := {}
		var total := 0
		for line: Variant in order.lines:
			if not line is Dictionary or not line.get("product_id") is String or seen.has(line.product_id) \
					or Catalog.get_product(line.product_id).is_empty() or not line.get("qty") is int \
					or line.qty < 1 or line.qty > 3 or not line.get("price") is int or line.price <= 0:
				return false
			seen[line.product_id] = true
			total += line.qty * line.price
		if total <= 0 or total != order.total:
			return false
	return true
