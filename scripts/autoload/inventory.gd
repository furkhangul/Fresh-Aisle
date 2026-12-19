extends Node
## Unit expiry travels with stock. Index zero is always the next unit to leave.
signal slot_changed(slot_id: String)
signal case_created(case_id: String)
signal case_changed(case_id: String)
signal case_removed(case_id: String)
signal price_changed(product_id: String, cents: int)

const NEVER := 9999
const LOCATIONS := ["dock", "backroom", "floor", "carried"]

var _slots := {}
var _cases := {}
var _prices := {}
var _next_id: int


func reset_new_game() -> void:
	_slots.clear()
	_cases.clear()
	_prices.clear()
	_next_id = 1


func register_slot(slot_id: String, shelf_type: String, space: Vector3) -> void:
	if not _slots.has(slot_id):
		var units: Array[int] = []
		_slots[slot_id] = {"product_id": "", "units": units, "shelf_type": shelf_type, "space": space}


func slot_capacity(slot_id: String, product_id: String) -> int:
	var slot: Dictionary = _slots.get(slot_id, {})
	if slot.is_empty() or slot.shelf_type != Catalog.get_product(product_id).get("shelf_type"):
		return 0
	# Allow for single-precision error at an exact fit.
	var fit: Vector3 = slot.space / Catalog.unit_size(product_id) + Vector3.ONE * 0.00001
	return maxi(0, floori(fit.x)) * maxi(0, floori(fit.y)) * maxi(0, floori(fit.z))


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
	if _prices.has(product_id):
		return _prices[product_id]
	return Market.reference_price(product_id)


func set_price(product_id: String, cents: int) -> void:
	if cents > 0 and not Catalog.get_product(product_id).is_empty():
		_prices[product_id] = cents
		price_changed.emit(product_id, cents)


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
