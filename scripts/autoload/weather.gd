extends Node
## Forecasting never consumes the gameplay random streams.

signal weather_changed(today: Dictionary)

const Model := preload("res://scripts/sim/weather_model.gd")
var _table: Dictionary
var _today: Dictionary
var _seed: int


func _ready() -> void:
	Clock.hour_changed.connect(_on_hour)


func reset_new_game() -> void:
	_table = Sim.read_data("weather")
	_seed = Sim.rng("weather").seed
	_today = _sample(Clock.day())


func _sample(day: int) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = _seed + day
	return Model.sample((day - 1) / int(Sim.config.clock.season_days) % 4, rng, _table)


func _on_hour(hour: int) -> void:
	if hour == 0:
		_today = _sample(Clock.day())
		weather_changed.emit(today())


func today() -> Dictionary:
	return _today.duplicate()


func forecast(days: int) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for offset: int in range(1, days + 1):
		result.append(_sample(Clock.day() + offset))
	return result


func to_save() -> Dictionary:
	return {"today": today(), "seed": _seed}


func from_save(d: Dictionary) -> void:
	_today = d.today.duplicate()
	_seed = d.seed
