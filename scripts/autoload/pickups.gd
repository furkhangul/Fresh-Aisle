extends Node

signal order_received(order: Dictionary)
signal order_expired(id: String)


func pending() -> Array[Dictionary]:
	return []


func fulfill(_id: String) -> bool:
	return false


func summary() -> Dictionary:
	return {"completed": 0, "missed": 0, "revenue": 0}


func news() -> PackedStringArray:
	return []


func reset_new_game() -> void:
	pass


func to_save() -> Dictionary:
	return {}


func from_save(_d: Dictionary) -> void:
	reset_new_game()


func validate_save(d: Dictionary) -> bool:
	return d.is_empty()
