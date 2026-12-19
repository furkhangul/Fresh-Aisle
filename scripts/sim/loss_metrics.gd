extends RefCounted
## Count people, product lines and unfilled units independently. An admission
## failure has a visit ID but no product and zero picked units.

const REASONS := ["stockout", "expired", "budget", "freshness", "price", "queue", "denied"]
var losses := {"by_visit": {}, "by_product": {}, "visits": 0, "lines": 0, "units": 0, "denied": 0}
var picks := {"eligible": 0, "refused": 0, "market_eligible": 0, "market_refused": 0}


func pick(at_market: bool, refused: bool) -> void:
	picks.eligible += 1
	picks.refused += int(refused)
	if at_market:
		picks.market_eligible += 1
		picks.market_refused += int(refused)


func record(visit_id: String, id: String, reason: String, qty: int) -> void:
	var visits: Dictionary = losses.by_visit
	if not visit_id.is_empty():
		if not visits.has(visit_id):
			visits[visit_id] = {}
			losses.visits += 1
		var lines: Dictionary = visits[visit_id]
		if id.is_empty():
			if not lines.has(""):
				lines[""] = {reason: 0}
				losses.denied += int(reason == "denied")
			return
		if not lines.has(id):
			lines[id] = {}
			losses.lines += 1
		lines[id][reason] = lines[id].get(reason, 0) + qty
	elif not id.is_empty():
		# The legacy two-argument call lacks the identity needed to count people.
		losses.lines += 1
	if not id.is_empty():
		losses.units += qty
		if not losses.by_product.has(id):
			losses.by_product[id] = {}
		var totals: Dictionary = losses.by_product[id]
		totals[reason] = totals.get(reason, 0) + qty


static func _counts(data: Variant, keys: Array) -> bool:
	if not data is Dictionary:
		return false
	for key: String in keys:
		if not data.get(key) is int or data[key] < 0:
			return false
	return true


static func _products(products: Variant, admission: bool) -> bool:
	if not products is Dictionary:
		return false
	for id: Variant in products:
		if not id is String or not products[id] is Dictionary:
			return false
		if id == "" and admission and products[id] in [{"denied": 0}, {"queue": 0}]:
			continue
		if Catalog.get_product(id).is_empty() or products[id].is_empty():
			return false
		for reason: Variant in products[id]:
			if reason not in REASONS or reason == "denied" or not products[id][reason] is int or products[id][reason] <= 0:
				return false
	return true


static func valid_metrics(data: Dictionary) -> bool:
	if data.has("picks"):
		var p: Variant = data.picks
		if not _counts(p, ["eligible", "refused", "market_eligible", "market_refused"]):
			return false
		if p.refused > p.eligible or p.market_eligible > p.eligible or p.market_refused > mini(p.market_eligible, p.refused):
			return false
	if not data.has("losses"):
		return true
	var l: Variant = data.losses
	if not _counts(l, ["visits", "lines", "units", "denied"]) or not l.get("by_visit") is Dictionary:
		return false
	if l.visits != l.by_visit.size() or l.denied > l.visits or not _products(l.get("by_product"), false):
		return false
	for key: Variant in l.by_visit:
		if not key is String or key.is_empty() or not _products(l.by_visit[key], true):
			return false
	return true
