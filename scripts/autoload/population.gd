extends Node
## Owns resident history and the daily queue. Scenes acknowledge admission with spawned().
signal customer_due(visit: Dictionary)
## Once per completed visit, including virtual trips. Excludes denied entries and theft.
signal visit_finished(resident_id: int)
signal population_shrank(remaining: int)

const Generator := preload("res://scripts/sim/resident_generator.gd")
const Planner := preload("res://scripts/sim/visit_planner.gd")
const Loyalty := preload("res://scripts/sim/loyalty_model.gd")
const Writer := preload("res://scripts/sim/review_writer.gd")
const Shopper := preload("res://scripts/sim/virtual_shopper.gd")

var max_in_store: int = 14
var in_store: int
var _people: Array[Dictionary] = []
var _homes: Array = []
var _queue: Array[Dictionary] = []
var _active := {}
var _progress := {}
var _offered := {}
var _profiles: Array
var _names: Dictionary
var _cfg: Dictionary
var _feedback: Dictionary
# The same assortment and trading conditions often last several days.
# Cache only sampling weights, never visit decisions, times or baskets.
var _conditions: Array = []
var _products: Array[Dictionary] = []
var _tables := {}
var _month_stars: float
var _month_days: int


func _ready() -> void:
	Clock.day_started.connect(_plan)
	Clock.minute_tick.connect(_tick)
	Clock.store_closed.connect(_close)
	Clock.day_ended.connect(_sample_stars)


func reset_new_game() -> void:
	_cfg = Sim.config.population
	_feedback = Sim.config.feedback
	_profiles = Sim.read_data("archetypes")
	_conditions.clear()
	_names = Sim.read_data("names")
	max_in_store = _cfg.max_in_store
	in_store = 0
	_month_stars = 0.0
	_month_days = 0
	_homes.clear()
	_active.clear()
	_progress.clear()
	_offered.clear()
	_people = Generator.generate(_cfg.residents, 0, _names, _profiles, _cfg, Sim.rng("residents"), _homes)
	_plan(Clock.day())


func residents() -> Array[Dictionary]:
	return _people.duplicate(true)


func resident(id: int) -> Dictionary:
	return _people[id].duplicate(true) if id >= 0 and id < _people.size() else {}


## A newly licensed item rewards only the residents who asked for it.
func reward_wish(resident_id: int) -> void:
	if resident_id >= 0 and resident_id < _people.size():
		var person := _people[resident_id]
		person.loyalty = minf(1.0, person.loyalty + 0.03)


## Demand still scheduled for this day. Opening stock uses the original plan
## without drawing a second schedule or advancing any random stream.
func planned_quantities() -> Dictionary:
	var counts := {}
	for entry: Dictionary in _queue:
		for line: Dictionary in entry.visit.list:
			counts[line.product_id] = counts.get(line.product_id, 0) + line.qty
	return counts


func _plan(day: int) -> void:
	if day > 1 and (day - 1) % int(_cfg.month_days) == 0:
		_grow()
	if day > 1:
		for person: Dictionary in _people:
			person.price_perception = lerpf(clampf(person.price_perception, 0.0, 2.0), 1.0, _cfg.price_decay)
	_schedule(day)


## Refresh the plan before opening only. Never reschedule a shopper who has already visited.
func on_flyer_published(_discounts: Dictionary) -> void:
	var now := Clock.minutes % Clock.DAY
	if now >= int(Sim.config.clock.day_start) and now < Clock.opening_minute_of_day(Clock.day()):
		_schedule(Clock.day())


func _schedule(day: int) -> void:
	var traffic: float = Sim.promotions.traffic_multiplier() * Sim.trade.rival(day).traffic
	var events := Market.active_events()
	var season := Clock.season()
	for event: Dictionary in events:
		traffic *= event.get("traffic", 1.0)
	var opening := Clock.opening_minute_of_day(day)
	var closing := Clock.closing_minute_of_day(day)
	var conditions := [Economy.store_level, season, events, Sim.promotions.active(), opening, closing]
	if _conditions != conditions:
		_conditions = conditions
		_products.clear()
		for id: String in Catalog.all_ids():
			var p := Catalog.get_product(id)
			if Catalog.is_available(id):
				_products.append({"id": id, "category": p.category,
					"weight": p.popularity * Market.product_demand(p, season, events)})
		_tables = Planner.build_tables(_profiles, _products, opening, closing)
	_queue = Planner.plan(_people, _homes, _profiles, _products, day, opening, closing,
		traffic, _cfg, Sim.rng("schedule"), _tables)


func _sample_stars(_day: int) -> void:
	_month_stars += Reputation.stars
	_month_days += 1


func _grow() -> void:
	var average := _month_stars / _month_days if _month_days > 0 else Reputation.stars
	_month_stars = 0.0
	_month_days = 0
	var rate := lerpf(_cfg.growth[0], _cfg.growth[1], average / 5.0)
	var change := roundi(rate * _people.size())
	if change > 0:
		_people.append_array(Generator.generate(change, _people.size(), _names, _profiles, _cfg,
			Sim.rng("residents"), _homes))
	elif change < 0 and _active.is_empty():
		_people.resize(maxi(1, _people.size() + change))
		population_shrank.emit(_people.size())
	for person: Dictionary in _people:
		person.weekly_budget = roundi(person.weekly_budget * (1.0 + _cfg.wage_growth))


func _tick(now: int) -> void:
	# A scene may defer spawning. Reserve the place until it acknowledges the
	# visit or its original queue deadline passes, even across save/load.
	if not _offered.is_empty():
		for key: String in _offered.keys():
			if now - _offered[key].time >= _cfg.delay_minutes:
				_offered.erase(key)
				Economy.record_lost_sale("", "denied", key)
	while not _queue.is_empty() and _queue[0].time <= now:
		if now - _queue[0].time >= _cfg.delay_minutes:
			Economy.record_lost_sale("", "denied", _queue.pop_front().visit.visit_id)
			continue
		if in_store + _offered.size() >= max_in_store or not Clock.is_open():
			return
		var entry: Dictionary = _queue.pop_front()
		var visit: Dictionary = entry.visit
		_offered[visit.visit_id] = entry
		if Clock.sleeping:
			resolve_virtual(visit)
		else:
			customer_due.emit(visit.duplicate(true))


func _close() -> void:
	for entry: Dictionary in _queue:
		Economy.record_lost_sale("", "denied", entry.visit.visit_id)
	for key: String in _offered:
		Economy.record_lost_sale("", "denied", key)
	_queue.clear()
	_offered.clear()


func spawned(visit_id: String) -> void:
	if _offered.has(visit_id):
		_active[visit_id] = _offered[visit_id].visit
		_offered.erase(visit_id)
		in_store += 1


func is_active(visit_id: String) -> bool:
	return _active.has(visit_id)


## The scene records picked units, unfinished lines and any checkout state
## before saving. Keep these separate from the immutable original request.
func set_visit_progress(visit_id: String, progress: Dictionary) -> bool:
	if not is_active(visit_id) or not progress.get("basket") is Array or not progress.get("remaining") is Array:
		return false
	_progress[visit_id] = progress.duplicate(true)
	return true


func active_visits_for_restore() -> Array[Dictionary]:
	var visits: Array[Dictionary] = []
	for id: String in _active:
		if _progress.has(id):
			var visit: Dictionary = _active[id].duplicate(true)
			visit.progress = _progress[id].duplicate(true)
			visits.append(visit)
	return visits


func resolve_virtual(visit: Dictionary) -> void:
	if not _offered.has(visit.visit_id):
		return
	spawned(visit.visit_id)
	# Virtual shoppers have no world position, but can still pocket one unit
	# at their first stocked facing. Never ring up a stolen item as a sale.
	if Clock.day() >= Sim.incidents.THEFT_START_DAY:
		for line: Dictionary in visit.list:
			var facings := Inventory.slots_with(line.product_id)
			if facings.is_empty():
				continue
			if Sim.incidents.try_theft(visit.visit_id, facings[0]):
				release_visit(visit.visit_id)
				return
			break
	var wait := Sim.rng("queue").randf_range(_cfg.virtual_queue[0], _cfg.virtual_queue[1])
	var outcome := Shopper.shop(visit, Inventory, Market, Economy, Clock.day(), wait)
	report_visit(visit.visit_id, outcome)


## A shoplifter leaves without a checkout, a purchase record or a review.
func release_visit(visit_id: String) -> void:
	if _active.erase(visit_id):
		_progress.erase(visit_id)
		in_store -= 1


func report_visit(visit_id: String, outcome: Dictionary) -> void:
	if not _active.has(visit_id):
		return
	var visit: Dictionary = _active[visit_id]
	release_visit(visit_id)
	var person: Dictionary = _people[visit.resident_id]
	if outcome.paid > 0:
		Economy.record_customer()
		_homes[person.household].last_shop = Clock.day()
	var ratio := 0.0
	var samples := 0
	var filled := 0
	for line: Dictionary in outcome.bought:
		filled += line.qty
		ratio += float(line.price) / Sim.trade.rival_price(line.product_id, Market.reference_price(line.product_id))
		samples += 1
	for id: String in outcome.too_expensive:
		ratio += float(Inventory.get_price(id)) / Sim.trade.rival_price(id, Market.reference_price(id))
		samples += 1
	ratio = ratio / samples if samples > 0 else person.price_perception
	var score := Loyalty.update(person, visit, outcome, Clock.day(), ratio, _feedback)
	if outcome.paid > 0:
		Sim.loyalty.on_paid(person, outcome.paid)
	Loyalty.spread(_people, person.id, score, _feedback, Sim.rng("neighbors"))
	Reputation.add_satisfaction(score)
	Reputation.expired_seen(outcome.expired_seen)
	var rng := Sim.rng("reviews")
	if rng.randf() < _feedback.review_chance:
		var requested := 0
		for line: Dictionary in visit.list:
			requested += line.qty
		var review := outcome.duplicate()
		review.partial = filled < requested
		var ids: PackedStringArray = outcome.missing if not outcome.missing.is_empty() else outcome.too_expensive
		var item: String = "" if ids.is_empty() else Catalog.get_product(ids[0]).get("name", ids[0])
		Reputation.add_review({"day": Clock.day(), "minute": Clock.minutes, "name": visit.name,
			"stars": maxi(1, roundi(score * 5.0)), "text": Writer.choose(review, score, rng, _feedback), "item": item})
	visit_finished.emit(person.id)


func to_save() -> Dictionary:
	return {"people": _people, "homes": _homes, "queue": _queue, "active": _active,
		"progress": _progress, "offered": _offered, "limit": max_in_store, "month_stars": _month_stars,
		"month_days": _month_days}.duplicate(true)


func from_save(d: Dictionary) -> void:
	_people.assign(d.people.duplicate(true))
	_homes = d.homes.duplicate(true)
	_queue.assign(d.queue.duplicate(true))
	_active = d.active.duplicate(true)
	_progress = d.get("progress", {}).duplicate(true)
	for id: String in _active.keys():
		if not _progress.has(id):
			push_warning("Releasing visit %s without saved shopper progress" % id)
			_active.erase(id)
	_offered = d.offered.duplicate(true)
	in_store = _active.size()
	_month_days = d.month_days
	_month_stars = d.month_stars
	max_in_store = d.limit
