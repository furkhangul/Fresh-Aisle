extends Node
## Timed competition, supply shocks and seven-day supplier commitments.
## Campaigns and strikes derive from the seed. Only signed terms need saving.

const Model := preload("res://scripts/sim/trade_model.gd")
const TERM := 7
const MINIMUM := 8
const DISCOUNT := 10
const PENALTY := 500

var _active := {}
var _history := {}
var _weekly := {}
var _campaign_day := 0
var _campaign := {}
var _staples := PackedStringArray()


func _ready() -> void:
	Orders.order_placed.connect(_record_order)


func reset_new_game() -> void:
	_active.clear()
	_history.clear()
	_weekly.clear()
	_campaign_day = 0
	_staples.clear()
	# Initialize both streams before any read-only forecast.
	Sim.rng("wholesale")
	Sim.rng("rival")


func _campaign_for(day: int) -> Dictionary:
	if day != _campaign_day:
		if day >= Model.OPENING_DAY and _staples.is_empty():
			for id: String in Catalog.all_ids():
				if Catalog.get_product(id).licence == 1:
					_staples.append(id)
		_campaign_day = day
		_campaign = Model.campaign(Sim.rng("rival").seed, day, _staples)
	return _campaign


func rival(day: int = 0) -> Dictionary:
	var result := _campaign_for(day if day > 0 else Clock.day()).duplicate(true)
	if result.open:
		var recovered := 0.0
		if Sim.loyalty.enabled:
			recovered += 0.35
		for id: String in Sim.promotions.active():
			if _competes(result, id):
				recovered += 0.4
				break
		result.traffic = lerpf(result.traffic, 1.0, recovered)
	return result


func _competes(campaign: Dictionary, id: String) -> bool:
	return id in campaign.products or (campaign.category != "" and
		Catalog.get_product(id).get("category") == campaign.category)


func rival_price(id: String, reference_cents: int) -> int:
	var today := _campaign_for(Clock.day())
	if not _competes(today, id):
		return reference_cents
	return maxi(1, roundi(reference_cents * (1.0 - today.discount_pct / 100.0)))


func _supply(day: int) -> Dictionary:
	var week := (day - 1) / 7
	if not _weekly.has(week):
		# Keep this week and last week's quote hot for the wholesale catalogue.
		if _weekly.size() >= 2:
			_weekly.erase(_weekly.keys()[0])
		_weekly[week] = Model.supply(Sim.rng("wholesale").seed, week)
	return _weekly[week]


func disruption(day: int = 0) -> Dictionary:
	day = day if day > 0 else Clock.day()
	var strike: Dictionary = _supply(day).strike
	if strike.is_empty() or day < strike.start_day or day > strike.end_day:
		return {}
	return {"category": strike.category, "end_day": strike.end_day}


func _eligible(category: String) -> bool:
	# At 23:59 the ledger has already closed. New terms start next morning.
	if Clock.minutes % Clock.DAY == Clock.DAY - 1:
		return false
	if not Model.DEPARTMENTS.has(category) or disruption().get("category") == category:
		return false
	for id: String in Catalog.ids_by_category(category):
		if Catalog.is_available(id):
			return true
	return false


func contracts() -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for category: String in Model.DEPARTMENTS:
		if not _active.has(category) and not _eligible(category):
			continue
		var term: Dictionary = _active.get(category, {})
		result.append({"category": category, "discount_pct": DISCOUNT, "minimum": MINIMUM,
			"ordered": term.get("ordered", 0), "end_day": term.get("end_day", Clock.day() + TERM - 1),
			"penalty_cents": PENALTY, "active": not term.is_empty()})
	return result


func sign(category: String) -> bool:
	if _active.has(category) or not _eligible(category):
		return false
	_active[category] = {"end_day": Clock.day() + TERM - 1, "ordered": 0}
	return true


func _record_order(order: Dictionary) -> void:
	for line: Dictionary in order.lines:
		var category: String = Catalog.get_product(line.product_id).category
		if _active.has(category):
			_active[category].ordered += line.cases


func _discounted(category: String, day: int) -> bool:
	if _active.has(category):
		var end: int = _active[category].end_day
		if day <= end and day > end - TERM:
			return true
	if day < Clock.day():
		for end: int in _history.get(category, []):
			if day <= end and day > end - TERM:
				return true
	return false


func cost_multiplier(id: String, day: int) -> float:
	var category: String = Catalog.get_product(id).category
	var week := _supply(day)
	var factor := 1.0
	if day > 7:
		if category == week.dear:
			factor = 1.08
		elif category == week.cheap:
			factor = 0.92
	if disruption(day).get("category") == category:
		factor *= 1.2
	if _discounted(category, day):
		factor *= 1.0 - DISCOUNT / 100.0
	return factor


func close_day(day: int) -> void:
	if day != Clock.day() or Clock.minutes % Clock.DAY != Clock.DAY - 1:
		return
	var penalty := 0
	for category: String in _active.keys():
		var term: Dictionary = _active[category]
		if term.end_day <= day:
			penalty += maxi(0, MINIMUM - term.ordered) * PENALTY
			# At 23:59 a back-to-back renewal still needs the preceding
			# term for the comparison with this weekday last week.
			if not _history.has(category):
				_history[category] = []
			var history: Array = _history[category]
			history.append(term.end_day)
			if history.size() > 2:
				history.pop_front()
			_active.erase(category)
	if penalty > 0:
		Economy.pay_contract_penalty(penalty)


func news() -> PackedStringArray:
	var lines := PackedStringArray()
	var day := Clock.day()
	var today := _campaign_for(day)
	if day == Model.OPENING_DAY:
		lines.append(tr("A rival store opens today."))
	if today.phase == "promotion":
		lines.append(tr("Rival sale: %s") % tr(Model.DEPARTMENTS[today.category]))
	elif today.phase == "price_war":
		lines.append(tr("Price war: 10% off eight products"))
	var strike := disruption()
	if not strike.is_empty():
		lines.append(tr("Supplier strike: %s unavailable") % tr(Model.DEPARTMENTS[strike.category]))
	if day > 7:
		var week := _supply(day)
		lines.append(tr("Wholesale: %s up 8%%, %s down 8%%") % [
			tr(Model.DEPARTMENTS[week.dear]), tr(Model.DEPARTMENTS[week.cheap])])
	return lines


func to_save() -> Dictionary:
	return {"active": _active.duplicate(true), "history": _history.duplicate(true)}


func from_save(d: Dictionary) -> void:
	reset_new_game()
	_active = d.get("active", {}).duplicate(true)
	_history = d.get("history", {}).duplicate(true)


func validate_save(d: Dictionary) -> bool:
	if d.is_empty():
		return true
	if not d.get("active") is Dictionary or not d.get("history") is Dictionary:
		return false
	for category: Variant in d.history:
		var history: Variant = d.history[category]
		if not category is String or not Model.DEPARTMENTS.has(category) or not history is Array \
				or history.is_empty() or history.size() > 2:
			return false
		var prior := 0
		for end: Variant in history:
			if not end is int or end < TERM or end - TERM < prior:
				return false
			prior = end
	for category: Variant in d.active:
		var term: Variant = d.active[category]
		if not category is String or not Model.DEPARTMENTS.has(category) or not term is Dictionary \
				or not term.get("ordered") is int or term.ordered < 0 or not term.get("end_day") is int \
				or term.end_day < TERM or term.end_day - TERM < d.history.get(category, [0]).back():
			return false
	return true


## Called after structural validation, against the saved clock and licence.
func validate_dates(d: Dictionary, minutes: int, level: int) -> bool:
	if d.is_empty():
		return true
	var closed := (minutes + 1) / Clock.DAY
	for category: String in Model.DEPARTMENTS:
		if not d.active.has(category) and not d.history.has(category):
			continue
		if d.history.has(category) and d.history[category].back() > closed:
			return false
		if d.active.has(category):
			var end: int = d.active[category].end_day
			if end <= closed or end > minutes / Clock.DAY + TERM:
				return false
		var licensed := false
		for id: String in Catalog.ids_by_category(category):
			if Catalog.get_product(id).licence <= level:
				licensed = true
				break
		if not licensed:
			return false
	return true
