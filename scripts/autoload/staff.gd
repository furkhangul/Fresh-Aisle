class_name StaffSystem
extends Node
## The checkout retains its existing cashier. These roles each have one shift per day.

signal staff_changed(role: String, hired: bool)
signal restocked(case_id: String, slot_id: String, units: int)

const WAGES := {"stocker": 7500, "cleaner": 5500, "guard": 9500}

## A scene with animated employees commits work on arrival. Fast-forward always
## uses the clock, even when the scene has opted into driving normal shifts.
var world_driven: bool = false
var _hired: Dictionary = {}


func _ready() -> void:
	Clock.day_started.connect(_start_shifts)
	Clock.minute_tick.connect(_work)


func reset_new_game() -> void:
	_hired.clear()


func wage(role: String) -> int:
	return WAGES.get(role, 0)


func is_hired(role: String) -> bool:
	return _hired.has(role)


func hire(role: String) -> bool:
	if not WAGES.has(role) or is_hired(role) or not Economy.pay_staff(role, wage(role)):
		return false
	_hired[role] = true
	staff_changed.emit(role, true)
	return true


func dismiss(role: String) -> bool:
	if not _hired.erase(role):
		return false
	staff_changed.emit(role, false)
	return true


func _start_shifts(_day: int) -> void:
	for role: String in WAGES:
		if is_hired(role) and not Economy.pay_staff(role, wage(role)):
			dismiss(role)


func _work(now: int) -> void:
	if _hired.is_empty() or (world_driven and not Clock.sleeping) or not Clock.is_open():
		return
	if now % 10 == 0 and is_hired("stocker"):
		restock_one()
	if now % 5 == 0 and is_hired("cleaner"):
		var spills: Array[Dictionary] = Sim.incidents.spills()
		if not spills.is_empty():
			Sim.incidents.clean_spill(spills[0].id)


func _available(case_id: String) -> Dictionary:
	var box := Inventory.get_case(case_id)
	if box.get("location") not in ["backroom", "dock"] or box.units.is_empty() \
			or Inventory.expired_count(case_id) > 0:
		return {}
	return box


## Refill existing facings first. Start a new facing only for products no
## longer on display, so a single delivery cannot monopolize every free slot.
func next_restock() -> Dictionary:
	if not is_hired("stocker"):
		return {}
	var fallback: Dictionary = {}
	for case_id: String in Inventory.cases():
		var box := _available(case_id)
		if box.is_empty():
			continue
		var pid: String = box.product_id
		var facings := Inventory.slots_with(pid)
		for slot_id: String in facings:
			var slot := Inventory.get_slot(slot_id)
			if slot.units.size() < Inventory.slot_capacity(slot_id, pid):
				return {"case_id": case_id, "slot_id": slot_id}
		if fallback.is_empty() and facings.is_empty():
			for slot_id: String in Inventory.slots_with(""):
				if Inventory.slot_capacity(slot_id, pid) > 0:
					fallback = {"case_id": case_id, "slot_id": slot_id}
					break
	return fallback


## Recheck both ends after walking. Leave empty boxes in place for the bin.
func complete_restock(case_id: String, slot_id: String) -> int:
	if not is_hired("stocker"):
		return 0
	var box := _available(case_id)
	if box.is_empty():
		return 0
	var moved := Inventory.place_from_case(slot_id, case_id, box.units.size())
	if moved > 0:
		restocked.emit(case_id, slot_id, moved)
	return moved


func restock_one() -> int:
	var job := next_restock()
	return 0 if job.is_empty() else complete_restock(job.case_id, job.slot_id)


func to_save() -> Dictionary:
	return {"hired": _hired.duplicate()}


func validate_save(d: Dictionary) -> bool:
	if not d.get("hired") is Dictionary:
		return false
	for role: Variant in d.hired:
		if not role is String or not WAGES.has(role) or not d.hired[role] is bool or not d.hired[role]:
			return false
	return true


func from_save(d: Dictionary) -> void:
	_hired = d.hired.duplicate()
