class_name IncidentSystem
extends Node
## Customer code supplies world positions and the facing being browsed. Only
## successful drops and unprevented thefts remove a unit from inventory.

signal spill_spawned(id: int, position: Vector3)
signal spill_cleaned(id: int)
signal slipped(id: int)
signal theft_attempt(visit_id: String, product_id: String, stopped: bool)
signal camera_installed()

const CAMERA_COST := 30000
const THEFT_START_DAY := 15
const THEFT_CHANCE := 0.015
const DROP_CHANCE := 0.01
const SLIP_INTERVAL := 5

var camera: bool = false
var _spills: Dictionary = {}
var _next_id: int = 1


func reset_new_game() -> void:
	camera = false
	_spills.clear()
	_next_id = 1


## For an existing mess, including a product already removed from a basket.
func spawn_spill(position: Vector3) -> int:
	if not position.is_finite():
		return 0
	var id := _next_id
	_next_id += 1
	_spills[id] = {"position": position, "next_slip": Clock.minutes}
	spill_spawned.emit(id, position)
	return id


## Call before taking a unit. A positive result means that unit was dropped.
func try_spill(slot_id: String, position: Vector3) -> int:
	if not position.is_finite() or Sim.rng("spills").randf() >= DROP_CHANCE:
		return 0
	if not _lose_unit(slot_id):
		return 0
	return spawn_spill(position)


func spills() -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for id: int in _spills:
		result.append({"id": id, "position": _spills[id].position})
	return result


func clean_spill(id: int) -> bool:
	if not _spills.erase(id):
		return false
	spill_cleaned.emit(id)
	return true


## Debounce repeated collision callbacks while a customer stands in a spill.
func slip(id: int) -> bool:
	if not _spills.has(id) or Clock.minutes < _spills[id].next_slip:
		return false
	_spills[id].next_slip = Clock.minutes + SLIP_INTERVAL
	Reputation.add_satisfaction(0.0)
	slipped.emit(id)
	return true


func buy_camera() -> bool:
	if camera or not Economy.can_afford(CAMERA_COST):
		return false
	camera = true
	Economy.spend(CAMERA_COST, "furniture")
	camera_installed.emit()
	return true


## Call once per visit at the first stocked facing, before the normal pick.
## True means the visitor stole a unit and can leave without a sale.
func try_theft(visit_id: String, slot_id: String) -> bool:
	if Clock.day() < THEFT_START_DAY or visit_id.is_empty():
		return false
	var slot := Inventory.get_slot(slot_id)
	if slot.is_empty() or slot.units.is_empty() or Sim.rng("theft").randf() >= THEFT_CHANCE:
		return false
	var stopped: bool = camera or Sim.staff.is_hired("guard")
	if not stopped and not _lose_unit(slot_id):
		return false
	theft_attempt.emit(visit_id, slot.product_id, stopped)
	return not stopped


func _lose_unit(slot_id: String) -> bool:
	var unit := Inventory.take_front_unit(slot_id)
	if unit.is_empty():
		return false
	Economy.record_waste(unit.product_id, 1, Market.unit_cost(unit.product_id))
	return true


func to_save() -> Dictionary:
	return {"camera": camera, "spills": _spills.duplicate(true), "next_id": _next_id}


func validate_save(d: Dictionary) -> bool:
	if not d.get("camera") is bool or not d.get("spills") is Dictionary \
			or not d.get("next_id") is int or d.next_id <= 0:
		return false
	for id: Variant in d.spills:
		var row: Variant = d.spills[id]
		if not id is int or id <= 0 or id >= d.next_id or not row is Dictionary \
				or not row.get("position") is Vector3 or not row.position.is_finite() \
				or not row.get("next_slip") is int or row.next_slip < 0:
			return false
	return true


func from_save(d: Dictionary) -> void:
	camera = d.camera
	_spills = d.spills.duplicate(true)
	_next_id = d.next_id
