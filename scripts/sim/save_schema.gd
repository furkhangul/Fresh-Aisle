extends RefCounted
## Check the decoded v1 snapshot before any system or scene receives from_save().
## New optional fields have defaults in their owning systems for pre-upgrade saves.

const Metrics := preload("res://scripts/sim/loss_metrics.gd")


static func _fields(row: Variant, types: Dictionary) -> bool:
	if not row is Dictionary:
		return false
	for key: String in types:
		var value: Variant = row.get(key)
		if typeof(value) != types[key] or (value is float and not is_finite(value)):
			return false
	return true


static func _integer_map(data: Dictionary, nonnegative: bool = true) -> bool:
	for key: Variant in data:
		if not key is String or not data[key] is int or (nonnegative and data[key] < 0):
			return false
	return true


static func error(state: Variant) -> String:
	if not _fields(state, {"systems": TYPE_DICTIONARY, "providers": TYPE_DICTIONARY}):
		return Sim.tr("Invalid save contents.")
	var s: Dictionary = state.systems
	for key: String in Sim.SYSTEMS:
		if not s.get(key) is Dictionary:
			return Sim.tr("Missing or invalid system %s.") % key
	if not _fields(s.Sim, {"seed": TYPE_INT, "states": TYPE_DICTIONARY}) \
			or not _integer_map(s.Sim.states, false) or not Sim.validate_options(s.Sim):
		return Sim.tr("Invalid simulation seed or random streams.")
	if not _fields(s.Clock, {"minutes": TYPE_INT, "rate": TYPE_FLOAT, "paused": TYPE_BOOL,
			"elapsed": TYPE_FLOAT}) or s.Clock.minutes < 0 or s.Clock.rate <= 0 or s.Clock.elapsed < 0:
		return Sim.tr("Invalid clock.")
	if not _fields(s.Market, {"index": TYPE_FLOAT, "previous": TYPE_FLOAT, "rate": TYPE_FLOAT}) \
			or s.Market.index <= 0 or s.Market.previous <= 0:
		return Sim.tr("Invalid market.")
	if not _fields(s.Weather, {"seed": TYPE_INT, "today": TYPE_DICTIONARY}) \
			or not _fields(s.Weather.today, {"kind": TYPE_STRING, "temp_c": TYPE_INT}) \
			or s.Weather.today.kind not in ["sunny", "cloudy", "rain", "heat", "snow"]:
		return Sim.tr("Invalid weather.")
	if not _fields(s.Reputation, {"stars": TYPE_FLOAT, "reviews": TYPE_ARRAY}) \
			or s.Reputation.stars < 0 or s.Reputation.stars > 5:
		return Sim.tr("Invalid reputation.")
	for review: Variant in s.Reputation.reviews:
		if not _fields(review, {"day": TYPE_INT, "minute": TYPE_INT, "name": TYPE_STRING,
				"stars": TYPE_INT, "text": TYPE_STRING}) or review.stars < 1 or review.stars > 5 \
				or not review.get("item", "") is String:
			return Sim.tr("Invalid review.")
	if not _economy(s.Economy, s.Clock.minutes / 1440 + 1):
		return Sim.tr("Invalid accounts.")
	if not SaveGame.validate_services(s.SaveGame, s.Clock.minutes, s.Economy.level):
		return Sim.tr("Invalid store services.")
	if not _inventory(s.Inventory):
		return Sim.tr("Invalid stock or prices.")
	if not _orders(s.Orders) or not Orders.validate_history(s.Orders, s.Clock.minutes / Clock.DAY + 1):
		return Sim.tr("Invalid pending orders.")
	if not _population(s.Population):
		return Sim.tr("Invalid resident or shopping visit.")
	# Check references against the incoming population and time, never the
	# currently running store. Legacy bundles may omit all v4 services.
	if s.SaveGame.has("Challenges") and not Sim.challenges.valid_session(s.SaveGame.Challenges,
			s.Sim.seed, s.Clock.minutes / Clock.DAY + 1):
		return Sim.tr("Invalid store services.")
	if s.SaveGame.has("Wishes") and not Sim.wishes.valid_references(s.SaveGame.Wishes,
			s.Economy.level, s.Population.people.size()):
		return Sim.tr("Invalid store services.")
	if s.SaveGame.has("Stats") and not Sim.stats.valid_session(s.SaveGame.Stats,
			s.Clock.minutes, s.Sim.get("options", {}).get("sandbox", false)):
		return Sim.tr("Invalid store services.")
	if s.SaveGame.has("Trade") and not Sim.trade.validate_dates(s.SaveGame.Trade,
			s.Clock.minutes, s.Economy.level):
		return Sim.tr("Invalid store services.")
	if s.SaveGame.has("Loyalty"):
		for id: int in s.SaveGame.Loyalty.spend:
			if id >= s.Population.people.size():
				return Sim.tr("Invalid store services.")
	if s.SaveGame.has("Pickups"):
		var pickups: Dictionary = s.SaveGame.Pickups
		if pickups.last_miss > s.Clock.minutes:
			return Sim.tr("Invalid store services.")
		for order: Dictionary in pickups.pending:
			if order.deadline <= s.Clock.minutes or order.deadline > s.Clock.minutes + Sim.pickups.WINDOW:
				return Sim.tr("Invalid store services.")
	for key: Variant in state.providers:
		if not key is String or not state.providers[key] is Dictionary:
			return Sim.tr("Invalid save provider.")
	if state.providers.has("scene") and not _scene(state.providers.scene, s.Inventory.cases):
		return Sim.tr("Invalid scene data.")
	return ""


static func _economy(d: Dictionary, day: int) -> bool:
	if not _fields(d, {"cash": TYPE_INT, "level": TYPE_INT, "xp": TYPE_INT, "cold": TYPE_INT,
			"week": TYPE_INT, "opening": TYPE_FLOAT, "ledger": TYPE_DICTIONARY}) \
			or d.level < 1 or d.level > Sim.config.economy.level_revenue.size() or d.xp < 0 or d.cold < 0:
		return false
	var paid: Variant = d.get("cashier_paid_day", 0)
	if not paid is int or paid < 0 or paid > day:
		return false
	var days: Variant = d.get("paid_days", {})
	if not days is Dictionary or not _integer_map(days):
		return false
	for role: String in days:
		if role not in ["cashier", "cashier_2", "stocker", "cleaner", "guard"] or days[role] > day:
			return false
	var r: Dictionary = d.ledger
	if not _fields(r, {"revenue": TYPE_INT, "cogs": TYPE_INT, "items_sold": TYPE_INT,
			"waste_cents": TYPE_INT, "customers": TYPE_INT, "cash_end": TYPE_INT, "expenses": TYPE_DICTIONARY,
			"lost_sales": TYPE_DICTIONARY, "top_products": TYPE_ARRAY}):
		return false
	if r.cash_end != d.cash or mini(r.revenue, r.cogs) < 0 or mini(r.customers, r.waste_cents) < 0:
		return false
	if not r.expenses.has_all(["rent", "utilities", "wages", "stock", "delivery", "tax"]) \
			or not r.lost_sales.has_all(["stockout", "price", "queue", "expired"]) \
			or not _integer_map(r.lost_sales) or not _integer_map(r.expenses) or not Metrics.valid_metrics(r):
		return false
	for field: String in ["cash_start", "other_income", "change_refunded", "change_overpaid"]:
		if r.has(field) and (not r[field] is int or (field != "cash_start" and r[field] < 0)):
			return false
	var products := {}
	var units := 0
	var sales := 0
	for line: Variant in r.top_products:
		if not _fields(line, {"id": TYPE_STRING, "qty": TYPE_INT, "revenue": TYPE_INT}) \
				or not _product(line.id) or line.qty <= 0 or line.revenue < 0 or products.has(line.id):
			return false
		products[line.id] = true
		units += line.qty
		sales += line.revenue
	return units == r.items_sold and sales == r.revenue


static func _product(id: Variant) -> bool:
	return id is String and not Catalog.get_product(id).is_empty()


static func _stock(row: Variant) -> bool:
	if not _fields(row, {"product_id": TYPE_STRING, "units": TYPE_ARRAY}):
		return false
	for expiry: Variant in row.units:
		if not expiry is int or expiry < 1:
			return false
	return _product(row.product_id) or (row.product_id == "" and row.units.is_empty())


static func _inventory(d: Dictionary) -> bool:
	if not _fields(d, {"slots": TYPE_DICTIONARY, "cases": TYPE_DICTIONARY, "prices": TYPE_DICTIONARY,
			"next": TYPE_INT}) or d.next < 1:
		return false
	for id: Variant in d.prices:
		if not _product(id) or not d.prices[id] is int or d.prices[id] <= 0:
			return false
	for id: Variant in d.slots:
		var slot: Variant = d.slots[id]
		if not id is String or not _stock(slot) or not _fields(slot, {"shelf_type": TYPE_STRING, "space": TYPE_VECTOR3}):
			return false
		if not slot.space.is_finite() or minf(slot.space.x, minf(slot.space.y, slot.space.z)) <= 0:
			return false
		if slot.shelf_type not in ["shelf", "fridge", "freezer", "produce", "bakery"] \
				or (slot.product_id != "" and Catalog.get_product(slot.product_id).shelf_type != slot.shelf_type):
			return false
	for id: Variant in d.cases:
		var box: Variant = d.cases[id]
		if not _id(id, "case_", d.next) or not _stock(box) or box.get("location") not in Inventory.LOCATIONS:
			return false
	return true


static func _id(key: Variant, prefix: String, next: int) -> bool:
	if not key is String or not key.begins_with(prefix):
		return false
	var number: int = key.trim_prefix(prefix).to_int()
	return number >= 1 and number < next and key == prefix + str(number)


static func _orders(d: Dictionary) -> bool:
	if not _fields(d, {"pending": TYPE_ARRAY, "next": TYPE_INT}) or d.next < 1:
		return false
	var ids := {}
	var previous := 0
	for order: Variant in d.pending:
		if not _fields(order, {"order_id": TYPE_STRING, "eta_minute": TYPE_INT, "total": TYPE_INT,
				"express": TYPE_BOOL, "lines": TYPE_ARRAY}) or not _id(order.order_id, "order_", d.next) \
				or ids.has(order.order_id) or order.eta_minute < previous or order.lines.is_empty():
			return false
		previous = order.eta_minute
		ids[order.order_id] = true
		for line: Variant in order.lines:
			if not _fields(line, {"product_id": TYPE_STRING, "cases": TYPE_INT}) \
					or not _product(line.product_id) or line.cases < 1:
				return false
	return true


static func _population(d: Dictionary) -> bool:
	if not _fields(d, {"people": TYPE_ARRAY, "homes": TYPE_ARRAY, "queue": TYPE_ARRAY,
			"active": TYPE_DICTIONARY, "offered": TYPE_DICTIONARY, "limit": TYPE_INT,
			"month_stars": TYPE_FLOAT, "month_days": TYPE_INT}) or d.people.is_empty() \
			or d.limit < d.active.size() + d.offered.size() or not d.get("progress", {}) is Dictionary:
		return false
	var profiles := {}
	for p: Dictionary in Sim.read_data("archetypes"):
		profiles[p.name] = true
	for home: Variant in d.homes:
		if not _fields(home, {"surname": TYPE_STRING, "distance": TYPE_INT, "last_shop": TYPE_INT}):
			return false
	for i: int in d.people.size():
		var p: Variant = d.people[i]
		if not _fields(p, {"id": TYPE_INT, "name": TYPE_STRING, "household": TYPE_INT,
				"archetype": TYPE_STRING, "weekly_budget": TYPE_INT, "frequency": TYPE_FLOAT,
				"loyalty": TYPE_FLOAT, "price_perception": TYPE_FLOAT, "memory": TYPE_ARRAY}) \
				or p.id != i or p.household < 0 or p.household >= d.homes.size() \
				or not profiles.has(p.archetype) or p.frequency <= 0 or p.loyalty < 0 or p.loyalty > 1:
			return false
		for memory: Variant in p.memory:
			if not _fields(memory, {"day": TYPE_INT, "stockouts": TYPE_PACKED_STRING_ARRAY,
					"price_perception": TYPE_FLOAT, "satisfaction": TYPE_FLOAT}):
				return false
	var seen := {}
	var previous := 0
	for entry: Variant in d.queue:
		if not _fields(entry, {"time": TYPE_INT, "visit": TYPE_DICTIONARY}) or entry.time < previous \
				or not _visit(entry.visit, d.people, seen):
			return false
		previous = entry.time
	for key: Variant in d.offered:
		var entry: Variant = d.offered[key]
		if not _fields(entry, {"time": TYPE_INT, "visit": TYPE_DICTIONARY}) \
				or not _visit(entry.visit, d.people, seen) or key != entry.visit.visit_id:
			return false
	for key: Variant in d.active:
		if not _visit(d.active[key], d.people, seen) or key != d.active[key].visit_id:
			return false
	for key: Variant in d.get("progress", {}):
		if not d.active.has(key) or not _progress(d.progress[key], d.active[key].list):
			return false
	return true


static func _line(line: Variant) -> bool:
	return _fields(line, {"product_id": TYPE_STRING, "qty": TYPE_INT}) and _product(line.product_id) and line.qty > 0


static func _visit(v: Variant, people: Array, seen: Dictionary) -> bool:
	if not _fields(v, {"visit_id": TYPE_STRING, "resident_id": TYPE_INT, "name": TYPE_STRING,
			"archetype": TYPE_STRING, "list": TYPE_ARRAY, "budget": TYPE_INT, "price_sensitivity": TYPE_FLOAT,
			"patience_min": TYPE_FLOAT, "pays_cash": TYPE_BOOL, "walk_speed": TYPE_FLOAT}) \
			or v.resident_id < 0 or v.resident_id >= people.size() or v.patience_min <= 0 \
			or seen.has(v.visit_id) or v.list.is_empty():
		return false
	var day: int = v.visit_id.get_slice("_", 0).to_int()
	if day < 1 or v.visit_id != "%d_%d" % [day, v.resident_id] or v.archetype != people[v.resident_id].archetype:
		return false
	seen[v.visit_id] = true
	for line: Variant in v.list:
		if not _line(line):
			return false
	return true


static func _progress(d: Variant, wanted: Array) -> bool:
	if not _fields(d, {"basket": TYPE_ARRAY, "remaining": TYPE_ARRAY}):
		return false
	var available := {}
	for line: Dictionary in wanted:
		available[line.product_id] = line.qty
	for item: Variant in d.basket:
		if not _fields(item, {"product_id": TYPE_STRING, "price": TYPE_INT, "expiry": TYPE_INT}) \
				or item.price <= 0 or item.expiry < 1 or available.get(item.product_id, 0) <= 0:
			return false
		available[item.product_id] -= 1
	for line: Variant in d.remaining:
		if not _line(line) or available.get(line.product_id, 0) < line.qty:
			return false
		available[line.product_id] -= line.qty
	var scanned: Variant = d.get("scanned", 0)
	var tender: Variant = d.get("tender", 0)
	return scanned is int and scanned >= 0 and scanned <= d.basket.size() and tender is int and tender >= 0


static func _pose(pose: Variant) -> bool:
	if not pose is Array or pose.size() != 4:
		return false
	for value: Variant in pose:
		if not (value is float or value is int) or not is_finite(value):
			return false
	return true


static func _scene(scene: Dictionary, cases: Dictionary) -> bool:
	if not _fields(scene, {"cases": TYPE_DICTIONARY, "cashier": TYPE_BOOL}) \
			or (scene.has("player") and not _pose(scene.player)):
		return false
	for key: Variant in scene.cases:
		if not cases.has(key) or not _pose(scene.cases[key]):
			return false
	return true
