extends Node
## Unit expiry travels with stock. Index zero is always the next unit to leave.
signal slot_changed(slot_id: String)
signal product_stocked(product_id: String)
signal case_created(case_id: String)
signal case_changed(case_id: String)
signal case_removed(case_id: String)
signal price_changed(product_id: String, cents: int)

const NEVER := 9999
const StarterStock := preload("res://scripts/sim/starter_stock.gd")
const LOCATIONS := ["dock", "backroom", "floor", "carried"]
const DISPLAY_GAP := Vector3(0.006, 0.004, 0.006)
const STACK_LIMITS := {"bar": 3, "tray": 3, "produce": 3, "produce_big": 1}

var _slots := {}
var _cases := {}
var _prices := {}
var _next_id: int


func _ready() -> void:
	Clock.hour_changed.connect(_refresh_reference_prices)


func _refresh_reference_prices(hour: int) -> void:
	# Market updates first. Refresh each affected facing once, leaving printed
	# overrides alone (price_changed currently rebuilds the entire fixture).
	if hour == 0 and (Clock.weekday() == 0 or Clock.day_of_season() == 1):
		for sid: String in _slots:
			var pid: String = _slots[sid].product_id
			if pid != "" and not _prices.has(pid):
				slot_changed.emit(sid)


func reset_new_game() -> void:
	_slots.clear()
	_cases.clear()
	_prices.clear()
	_next_id = 1


func register_slot(slot_id: String, shelf_type: String, space: Vector3) -> void:
	if not _slots.has(slot_id):
		var units: Array[int] = []
		_slots[slot_id] = {"product_id": "", "units": units, "shelf_type": shelf_type, "space": space}


## Pass registered slot IDs or {slot_id, category} rows before opening.
## Result rows are {slot_id, product_id, units}. An empty slot_id means dock.
func starter_plan(fixture_slots: Array) -> Array:
	return StarterStock.plan(fixture_slots, Population.planned_quantities(), self, Catalog)


func slot_capacity(slot_id: String, product_id: String) -> int:
	var grid := slot_layout(slot_id, product_id)
	return grid.x * grid.y * grid.z


## Column, stack and depth counts in the renderer's X/Y/Z order.
func slot_layout(slot_id: String, product_id: String) -> Vector3i:
	var slot: Dictionary = _slots.get(slot_id, {})
	var product := Catalog.get_product(product_id)
	if slot.is_empty() or slot.shelf_type != product.get("shelf_type"):
		return Vector3i.ZERO
	var size := Catalog.unit_size(product_id)
	var space: Vector3 = slot.space
	if slot.shelf_type == "produce" and space.y > 0.0:
		# Open-topped crates can take one layer of large produce above the rim.
		space.y = maxf(space.y, size.y)
	var fit := space / size
	if fit.x < 0.99999 or fit.y < 0.99999 or fit.z < 0.99999:
		return Vector3i.ZERO
	# A snug insert sized to an exact grid needs no display gaps. Otherwise
	# leave the same clearance as Fixture, with a minimum of one fitting unit.
	var grid := Vector3i((space / (size + DISPLAY_GAP)).floor()).max(Vector3i.ONE)
	if fit.is_equal_approx(fit.round()):
		grid = Vector3i(fit.round())
	grid.y = mini(grid.y, STACK_LIMITS.get(product.visual.kind, grid.y))
	return grid


func get_slot(slot_id: String) -> Dictionary:
	return _slots.get(slot_id, {}).duplicate(true)


func get_case(case_id: String) -> Dictionary:
	return _cases.get(case_id, {}).duplicate(true)


func _transfer(source: Dictionary, target: Dictionary, count: int, capacity: int) -> int:
	if not target.units.is_empty() and source.product_id != target.product_id:
		return 0
	var amount := mini(count, mini(source.units.size(), capacity - target.units.size()))
	if amount <= 0:
		return 0
	target.product_id = source.product_id
	for i: int in amount:
		target.units.append(source.units.pop_front())
	return amount


func place_from_case(slot_id: String, case_id: String, count: int) -> int:
	if not _slots.has(slot_id) or not _cases.has(case_id):
		return 0
	var capacity := slot_capacity(slot_id, _cases[case_id].product_id)
	var moved := _transfer(_cases[case_id], _slots[slot_id], count, capacity)
	if moved > 0:
		product_stocked.emit(_slots[slot_id].product_id)
		slot_changed.emit(slot_id)
		case_changed.emit(case_id)
	return moved


func take_from_slot_to_case(slot_id: String, case_id: String, count: int) -> int:
	if not _slots.has(slot_id) or not _cases.has(case_id):
		return 0
	var slot: Dictionary = _slots[slot_id]
	if slot.units.is_empty():
		return 0
	var capacity: int = Catalog.get_product(slot.product_id).case_units
	var moved := _transfer(slot, _cases[case_id], count, capacity)
	if moved > 0:
		_refresh(slot_id)
		case_changed.emit(case_id)
	return moved


func _refresh(slot_id: String) -> void:
	if _slots[slot_id].units.is_empty():
		_slots[slot_id].product_id = ""
	slot_changed.emit(slot_id)


func take_front_unit(slot_id: String) -> Dictionary:
	if not _slots.has(slot_id) or _slots[slot_id].units.is_empty():
		return {}
	var slot: Dictionary = _slots[slot_id]
	var unit := {"product_id": slot.product_id, "expiry_day": slot.units.pop_front()}
	_refresh(slot_id)
	return unit


## Pick a complete prepaid basket or leave every facing untouched. A spoilt
## front unit blocks that facing until the player disposes of it.
func take_pickup(lines: Array) -> bool:
	if lines.is_empty():
		return false
	var seen := {}
	var plan := {}
	for line: Variant in lines:
		if not line is Dictionary or not line.get("product_id") is String \
				or not line.get("qty") is int or line.qty < 1 or seen.has(line.product_id):
			return false
		seen[line.product_id] = true
		var left: int = line.qty
		for sid: String in slots_with(line.product_id):
			for expiry: int in _slots[sid].units:
				if expiry != NEVER and expiry < Clock.day():
					break
				plan[sid] = plan.get(sid, 0) + 1
				left -= 1
				if left == 0:
					break
			if left == 0:
				break
		if left:
			return false
	# Observers may restock immediately on slot_changed.
	for sid: String in plan:
		var slot: Dictionary = _slots[sid]
		slot.units = slot.units.slice(plan[sid])
		if slot.units.is_empty():
			slot.product_id = ""
	for sid: String in plan:
		slot_changed.emit(sid)
	return true


## The basket already owns this dated unit. Return its destination so the scene
## can give a new overflow case a body, even when every facing is occupied.
func return_unit(product_id: String, expiry_day: int) -> String:
	var product := Catalog.get_product(product_id)
	if product.is_empty() or expiry_day < 1:
		return ""
	for target: String in [product_id, ""]:
		for sid: String in slots_with(target):
			var slot: Dictionary = _slots[sid]
			if slot.units.size() < slot_capacity(sid, product_id):
				slot.product_id = product_id
				slot.units.push_front(expiry_day)
				slot_changed.emit(sid)
				return sid
	for cid: String in _cases:
		var box: Dictionary = _cases[cid]
		if box.location == "backroom" and box.product_id == product_id and box.units.size() < product.case_units:
			box.units.append(expiry_day)
			case_changed.emit(cid)
			return cid
	var contents: Array[int] = [expiry_day]
	var id := _store_case(product_id, contents, "backroom")
	case_created.emit(id)
	return id


func slots_with(product_id: String) -> PackedStringArray:
	var result := PackedStringArray()
	for key: String in _slots:
		if _slots[key].product_id == product_id:
			result.append(key)
	return result


func units_on_shelves(product_id: String) -> int:
	return _count(_slots, product_id)


func units_in_cases(product_id: String) -> int:
	return _count(_cases, product_id)


func _count(containers: Dictionary, id: String) -> int:
	var total := 0
	for key: String in containers:
		if containers[key].product_id == id:
			total += containers[key].units.size()
	return total


func create_case(product_id: String, units: int, location: String) -> String:
	var p := Catalog.get_product(product_id)
	if units < 0 or location not in LOCATIONS or (p.is_empty() and (units > 0 or product_id != "")):
		return ""
	var expiry := NEVER
	if units > 0 and p.shelf_life_days > 0:
		expiry = Clock.day() + p.shelf_life_days - 1
	var contents: Array[int] = []
	contents.resize(units)
	contents.fill(expiry)
	var id := _store_case(product_id, contents, location)
	case_created.emit(id)
	return id


func _store_case(product_id: String, contents: Array[int], location: String) -> String:
	var id := "case_%d" % _next_id
	_next_id += 1
	_cases[id] = {"product_id": product_id, "units": contents, "location": location}
	return id


func set_case_location(case_id: String, location: String) -> void:
	if _cases.has(case_id) and location in LOCATIONS and _cases[case_id].location != location:
		_cases[case_id].location = location
		case_changed.emit(case_id)


func remove_case(case_id: String) -> void:
	if _cases.erase(case_id):
		case_removed.emit(case_id)


func cases() -> PackedStringArray:
	return PackedStringArray(_cases.keys())


func get_price(product_id: String) -> int:
	return Sim.promotions.price(product_id, regular_price(product_id))


func regular_price(product_id: String) -> int:
	if _prices.has(product_id):
		return _prices[product_id]
	return Market.reference_price(product_id)


func set_price(product_id: String, cents: int) -> void:
	if cents > 0 and not Catalog.get_product(product_id).is_empty():
		_prices[product_id] = cents
		price_changed.emit(product_id, get_price(product_id))


func remove_expired(slot_id: String) -> int:
	return dispose_expired(slot_id) if _slots.has(slot_id) else 0


## Accept a facing or a case ID, including a carried case at the bin.
func dispose_expired(sid: String) -> int:
	var container: Dictionary = _slots.get(sid, _cases.get(sid, {}))
	if container.is_empty():
		return 0
	var removed := 0
	for i: int in range(container.units.size() - 1, -1, -1):
		if container.units[i] != NEVER and container.units[i] < Clock.day():
			container.units.remove_at(i)
			removed += 1
	if removed > 0:
		Economy.record_waste(container.product_id, removed, Market.unit_cost(container.product_id))
		if _slots.has(sid):
			_refresh(sid)
		else:
			case_changed.emit(sid)
	return removed


func expired_count(slot_id: String) -> int:
	var total := 0
	var container: Dictionary = _slots.get(slot_id, _cases.get(slot_id, {}))
	for expiry: int in container.get("units", []):
		if expiry != NEVER and expiry < Clock.day():
			total += 1
	return total


func to_save() -> Dictionary:
	return {"slots": _slots, "cases": _cases, "prices": _prices, "next": _next_id}.duplicate(true)


func from_save(d: Dictionary) -> void:
	_slots = d.slots.duplicate(true)
	_cases = d.cases.duplicate(true)
	_prices = d.prices.duplicate()
	_next_id = d.next
	# Older saves could hold more stock than the fixture could draw. Keep
	# the FIFO front on display and let the scene sync dated overflow cases.
	for sid: String in _slots:
		var slot: Dictionary = _slots[sid]
		if slot.units.is_empty():
			continue
		var pid: String = slot.product_id
		var capacity := slot_capacity(sid, pid)
		var pack: int = Catalog.get_product(pid).case_units
		for start: int in range(capacity, slot.units.size(), pack):
			var contents: Array[int] = []
			contents.assign(slot.units.slice(start, start + pack))
			_store_case(pid, contents, "backroom")
		if slot.units.size() > capacity:
			slot.units.resize(capacity)
			if capacity == 0:
				slot.product_id = ""


## Fresh reserve units at the dock or in storage, grouped by product.
func restock_counts() -> Dictionary:
	var counts := {}
	var day := Clock.day()
	for box: Dictionary in _cases.values():
		if box.location not in ["dock", "backroom"]:
			continue
		for expiry: int in box.units:
			if expiry == NEVER or expiry >= day:
				counts[box.product_id] = counts.get(box.product_id, 0) + 1
	return counts


## As with pickup, an expired front unit blocks the rest of that facing.
func saleable_on_shelves(product_id: String) -> int:
	var count := 0
	var day := Clock.day()
	for slot: Dictionary in _slots.values():
		if slot.product_id != product_id:
			continue
		for expiry: int in slot.units:
			if expiry != NEVER and expiry < day:
				break
			count += 1
	return count
