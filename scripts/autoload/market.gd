extends Node
## Prices change at week and season boundaries. Demand also reflects today's events.

## Recompute open shelf quotes and Pricing.suggest after the market updates.
signal reference_prices_changed()

const CalendarModel := preload("res://scripts/sim/calendar_model.gd")
const Demand := preload("res://scripts/sim/demand_model.gd")
const Inflation := preload("res://scripts/sim/inflation_model.gd")

var inflation_index: float
var _previous: float
var _rate: float
var _cfg: Dictionary


func _ready() -> void:
	Clock.hour_changed.connect(_on_hour)


func reset_new_game() -> void:
	_cfg = Sim.config.market
	inflation_index = 1.0
	_previous = 1.0
	_rate = (_cfg.weekly_min + _cfg.weekly_max) / 2.0


func _on_hour(hour: int) -> void:
	if hour == 0 and Clock.weekday() == 0:
		_previous = inflation_index
		_rate = Inflation.next_rate(_rate, Sim.rng("inflation"), _cfg)
		inflation_index *= 1.0 + _rate
	if hour == 0 and (Clock.weekday() == 0 or Clock.day_of_season() == 1):
		reference_prices_changed.emit()


func _factor(p: Dictionary, index: float, season: int) -> float:
	return Inflation.factor(index, p.season[season], _cfg)


func reference_price(id: String) -> int:
	var p := Catalog.get_product(id)
	return Inflation.retail(p.base_price * _factor(p, inflation_index, Clock.season()))


func unit_cost(id: String) -> int:
	var p := Catalog.get_product(id)
	return _wholesale(p, inflation_index, Clock.season(), Clock.day())


func _wholesale(p: Dictionary, index: float, season: int, day: int) -> int:
	return maxi(1, roundi(p.cost * _factor(p, index, season) * Sim.trade.cost_multiplier(p.id, day)))


func case_cost(id: String) -> int:
	return unit_cost(id) * Catalog.get_product(id).case_units


func cost_trend(id: String) -> int:
	if Clock.day() <= 7:
		return 0
	var season := (Clock.day() - 8) / int(Sim.config.clock.season_days) % 4
	var p := Catalog.get_product(id)
	return signi(unit_cost(id) - _wholesale(p, _previous, season, Clock.day() - 7))


func active_events() -> Array[Dictionary]:
	var result: Array[Dictionary] = [Sim.events.get(Weather.today().kind, {})]
	result.append_array(calendar())
	return result


func demand_multiplier(id: String) -> float:
	return product_demand(Catalog.get_product(id), Clock.season(), active_events())


## The planner computes the shared season and event list once per day.
func product_demand(product: Dictionary, season: int, events: Array[Dictionary]) -> float:
	return Demand.multiplier(product, season, events) * Sim.promotions.demand_multiplier(product.id)


func will_buy(visit: Dictionary, id: String, shelf_price: int, days_to_expiry: int) -> bool:
	return pick_reason(visit, id, shelf_price, days_to_expiry, shelf_price).is_empty()


## One decision per attempted unit. Only affordable, fresh units enter the
## resistance denominator. An empty reason means take the unit.
func pick_reason(visit: Dictionary, id: String, shelf_price: int, days_to_expiry: int,
		remaining_budget: int) -> String:
	if days_to_expiry < 0:
		return "expired"
	if shelf_price > remaining_budget:
		return "budget"
	var ref := reference_price(id)
	if not Demand.eligible(shelf_price, ref, days_to_expiry, _cfg):
		return "freshness"
	var competing := Sim.trade.rival_price(id, ref)
	var chance := Demand.probability(float(shelf_price) / competing, visit.price_sensitivity,
		visit.get("popularity_mod", 1.0), _cfg)
	var refused := Sim.rng("purchases").randf() >= chance
	Economy.record_pick(shelf_price == ref, refused)
	return "price" if refused else ""


func news() -> PackedStringArray:
	var lines := PackedStringArray([tr("Price index %.2f%%") % (inflation_index * 100.0)])
	var current := {}
	for event: Dictionary in active_events():
		if event.has("name"):
			lines.append(tr(event.name))
			current[event.id] = true
	# Standard deliveries arrive tomorrow. Announce each event once ahead of
	# the first spike, without repeating the forecast on multi-day holidays.
	for event: Dictionary in calendar(Clock.day() + 1):
		if not current.has(event.id):
			lines.append(tr("Tomorrow · %s") % tr(event.name))
	lines.append_array(Sim.pickups.news())
	lines.append_array(Sim.trade.news())
	return lines


func to_save() -> Dictionary:
	return {"index": inflation_index, "previous": _previous, "rate": _rate}


func from_save(d: Dictionary) -> void:
	inflation_index = d.index
	_previous = d.previous
	_rate = d.rate


func calendar(day: int = 0) -> Array[Dictionary]:
	return CalendarModel.events(Sim.events, Clock.day() if day == 0 else day)


func seasonal_available(id: String, day: int = 0) -> bool:
	return not Catalog.get_product(id).is_empty() and CalendarModel.available(
		Sim.events, id, Clock.day() if day == 0 else day)
