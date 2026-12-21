extends Node


func rival(_day: int = 0) -> Dictionary:
	return {"open": false, "phase": "closed", "category": "", "traffic": 1.0,
		"products": PackedStringArray(), "discount_pct": 0, "end_day": 0}


func rival_price(_id: String, reference_cents: int) -> int:
	return reference_cents


func contracts() -> Array[Dictionary]:
	return []


func sign(_category: String) -> bool:
	return false


func disruption(_day: int = 0) -> Dictionary:
	return {}


func news() -> PackedStringArray:
	return []


func cost_multiplier(_id: String, _day: int) -> float:
	return 1.0


func close_day(_day: int) -> void:
	pass


func reset_new_game() -> void:
	pass


func to_save() -> Dictionary:
	return {}


func from_save(_d: Dictionary) -> void:
	reset_new_game()


func validate_save(d: Dictionary) -> bool:
	return d.is_empty()
