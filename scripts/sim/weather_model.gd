class_name WeatherModel
extends RefCounted
## A forecast and the corresponding day's observation use the same daily seed.

static func sample(season: int, rng: RandomNumberGenerator, table: Dictionary) -> Dictionary:
	var row: Dictionary = table.seasons[season]
	var kind: String = table.kinds[rng.rand_weighted(PackedFloat32Array(row.weights))]
	var bounds: Array = table.get(kind + "_temp", row.temp)
	return {"kind": kind, "temp_c": rng.randi_range(bounds[0], bounds[1])}
