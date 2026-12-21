extends Node

var enabled := false


func set_enabled(value: bool) -> void:
	enabled = value


func enroll(_resident_id: int) -> bool:
	return false


func card(_resident_id: int) -> Dictionary:
	return {}


func summary() -> Dictionary:
	return {"enabled": enabled, "members": 0, "points": 0}


func on_paid(_resident: Dictionary, _paid: int) -> void:
	pass


func reset_new_game() -> void:
	enabled = false


func to_save() -> Dictionary:
	return {"enabled": enabled}


func from_save(d: Dictionary) -> void:
	enabled = d.get("enabled", false)


func validate_save(d: Dictionary) -> bool:
	return d.get("enabled") is bool
