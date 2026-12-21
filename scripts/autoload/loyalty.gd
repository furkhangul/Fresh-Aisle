extends Node
## Card points are lifetime dollars spent. Preserve pennies between visits.
## Cashback is paid after checkout, so both tills and virtual visits keep the
## ticket prices the shopper saw and the same gross sales ledger.

const REBATES := [1, 3, 5]

var enabled := false
var _spend := {}


func _ready() -> void:
	Clock.day_started.connect(_prune_members)


func _prune_members(day: int) -> void:
	# Population may shrink at the monthly growth step, then reuse those IDs.
	if (day - 1) % int(Sim.config.population.month_days) == 0:
		for id: int in _spend.keys():
			if Population.resident(id).is_empty():
				_spend.erase(id)


func set_enabled(value: bool) -> void:
	enabled = value


func enroll(resident_id: int) -> bool:
	if not enabled or _spend.has(resident_id) or Population.resident(resident_id).is_empty():
		return false
	_spend[resident_id] = 0
	return true


func card(resident_id: int) -> Dictionary:
	if not _spend.has(resident_id):
		return {}
	var points: int = _spend[resident_id] / 100
	var tier := 2 if points >= 75 else (1 if points >= 25 else 0)
	return {"points": points, "tier": tier, "discount_pct": REBATES[tier]}


func summary() -> Dictionary:
	var points := 0
	for amount: int in _spend.values():
		points += amount / 100
	return {"enabled": enabled, "members": _spend.size(), "points": points}


func on_paid(resident: Dictionary, paid: int) -> void:
	if not enabled or paid <= 0:
		return
	var id: int = resident.id
	if not _spend.has(id) and not enroll(id):
		return
	# Use the tier at arrival. Crossing a threshold upgrades the next visit.
	var percent: int = card(id).discount_pct
	_spend[id] += paid
	resident.loyalty = minf(1.0, resident.loyalty + 0.01 + 0.005 * percent)
	var rebate := (paid / 100) * percent + ((paid % 100) * percent + 50) / 100
	if rebate > 0:
		Economy.pay_rebate(rebate)


func reset_new_game() -> void:
	enabled = false
	_spend.clear()


func to_save() -> Dictionary:
	return {"enabled": enabled, "spend": _spend.duplicate()}


func from_save(d: Dictionary) -> void:
	enabled = d.enabled
	_spend = d.spend.duplicate()


func validate_save(d: Dictionary) -> bool:
	if not d.get("enabled") is bool or not d.get("spend") is Dictionary:
		return false
	for id: Variant in d.spend:
		if not id is int or id < 0 or not d.spend[id] is int or d.spend[id] < 0:
			return false
	return true
