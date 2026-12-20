class_name ExpansionSystem
extends Node
## Stages are cumulative. World code owns the fixtures and registers their actual slots.

signal stage_bought(stage: int)

var stage: int = 0
var _stages: Array[Dictionary] = []
var _buying: bool = false


func _ready() -> void:
	for row: Dictionary in Sim.read_data("expansion"):
		for key: String in ["stage", "price", "min_level", "width_m", "cold_appliances", "extra_checkouts"]:
			row[key] = int(row[key])
		for shelf_type: String in row.slots:
			row.slots[shelf_type] = int(row.slots[shelf_type])
		_stages.append(row)


func reset_new_game() -> void:
	stage = 0


## Each row describes only the additions from that purchase.
func stages() -> Array[Dictionary]:
	var rows := _stages.duplicate(true)
	for row: Dictionary in rows:
		row.name = tr(row.name)
	return rows


func added_slots() -> Dictionary:
	var counts := {}
	for shelf_type: String in _stages[0].slots:
		counts[shelf_type] = 0
		for i: int in stage:
			counts[shelf_type] += _stages[i].slots[shelf_type]
	return counts


func checkout_lanes() -> int:
	var lanes := 1
	for i: int in stage:
		lanes += _stages[i].extra_checkouts
	return lanes


func can_buy(next_stage: int) -> bool:
	if _buying or next_stage != stage + 1 or next_stage > _stages.size():
		return false
	var row: Dictionary = _stages[next_stage - 1]
	return Economy.store_level >= row.min_level and Economy.can_afford(row.price)


func buy(next_stage: int) -> bool:
	if not can_buy(next_stage):
		return false
	var row: Dictionary = _stages[next_stage - 1]
	# Economy emits cash_changed synchronously. Observers must see the purchased
	# capacity and must not be able to charge another stage inside that callback.
	_buying = true
	stage = next_stage
	Economy.cold_appliances += row.cold_appliances
	var paid := Economy.spend(row.price, "expansion")
	_buying = false
	if not paid:
		stage -= 1
		Economy.cold_appliances -= row.cold_appliances
		return false
	stage_bought.emit(stage)
	return true


func to_save() -> Dictionary:
	return {"stage": stage}


func validate_save(d: Dictionary) -> bool:
	return d.get("stage") is int and d.stage >= 0 and d.stage <= _stages.size()


func from_save(d: Dictionary) -> void:
	# Economy restores its own appliance count. Loading never repurchases a stage.
	stage = d.stage
