extends Node

signal bankruptcy_warning(consecutive: int)
signal game_over(summary: Dictionary)

var consecutive_losses := 0
var bankrupt := false


func daily(_limit: int = 0) -> Array[Dictionary]:
	return []


func weekly(_limit: int = 0) -> Array[Dictionary]:
	return []


func summary() -> Dictionary:
	return {"day": Clock.day(), "cash_cents": Economy.cash_cents, "level": Economy.store_level,
		"revenue": 0, "profit": 0, "customers": 0, "waste": 0, "satisfaction": 0.0,
		"top_sellers": []}


func record_satisfaction(_value: float) -> void:
	pass


func reset_new_game() -> void:
	pass


func to_save() -> Dictionary:
	return {}


func from_save(_d: Dictionary) -> void:
	reset_new_game()


func validate_save(d: Dictionary) -> bool:
	return d.is_empty()
