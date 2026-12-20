extends RefCounted
## Opening stock is budgeted per product, including the case reserved for
## practice. Repeated facings can redistribute the budget but never increase it.

const COVER_DAYS := 1.5
const DOCK_CASES := 4
const FIRST_CASES := ["water_1_5l", "cola_1l", "pasta_500", "cereal_flakes"]


static func plan(fixture_slots: Array, demand: Dictionary, inventory: Object, catalog: Object) -> Array[Dictionary]:
	var free := {}
	for entry: Variant in fixture_slots:
		var sid: String = entry if entry is String else entry.slot_id
		var slot: Dictionary = inventory.get_slot(sid)
		if not slot.is_empty() and slot.units.is_empty():
			free[sid] = "" if entry is String else entry.get("category", "")
	var remaining := {}
	for pid: String in catalog.all_ids():
		if catalog.is_unlocked(pid):
			remaining[pid] = maxi(1, ceili(COVER_DAYS * demand.get(pid, 0)))

	# Give every product a turn before giving any product a second facing.
	var rows: Array[Dictionary] = []
	var placed := true
	while placed and not free.is_empty():
		placed = false
		for pid: String in remaining:
			if remaining[pid] <= 0:
				continue
			var product: Dictionary = catalog.get_product(pid)
			var sid := _next_facing(free, product, inventory)
			if sid.is_empty():
				continue
			var count := mini(remaining[pid], inventory.slot_capacity(sid, pid))
			rows.append({"slot_id": sid, "product_id": pid, "units": count})
			free.erase(sid)
			remaining[pid] -= count
			placed = true

	# A tutorial case must fit back into one matching, still labelled facing.
	var dock: Array[Dictionary] = []
	for pid: String in FIRST_CASES + Array(remaining.keys()):
		if dock.size() == DOCK_CASES:
			break
		if not remaining.has(pid):
			continue
		var pack: int = catalog.get_product(pid).case_units
		for row: Dictionary in rows:
			if row.product_id == pid and row.units > pack:
				row.units -= pack
				dock.append({"slot_id": "", "product_id": pid, "units": pack})
				remaining.erase(pid)
				break
	rows.append_array(dock)
	return rows


static func _next_facing(free: Dictionary, product: Dictionary, inventory: Object) -> String:
	var fallback := ""
	for sid: String in free:
		if inventory.slot_capacity(sid, product.id) == 0:
			continue
		if free[sid] == product.category or free[sid] == "":
			return sid
		if fallback.is_empty():
			fallback = sid
	return fallback
