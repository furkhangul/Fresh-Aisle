class_name ResidentGenerator
extends RefCounted
## Stable integer IDs also locate a resident in the population array.

static func generate(count: int, start: int, names: Dictionary, profiles: Array,
		cfg: Dictionary, rng: RandomNumberGenerator, homes: Array) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	while homes.size() < cfg.households:
		homes.append({"surname": names.last[rng.randi() % names.last.size()],
			"distance": rng.randi_range(cfg.distance_m[0], cfg.distance_m[1]), "last_shop": 0})
	for id: int in range(start, start + count):
		var home: int = id if id < homes.size() else rng.randi() % homes.size()
		var profile: Dictionary = profiles[rng.randi() % profiles.size()]
		var first: String = names.first[rng.randi() % names.first.size()]
		result.append({
			"id": id, "name": first + " " + homes[home].surname, "household": home,
			"home_distance": homes[home].distance, "archetype": profile.name,
			"weekly_budget": rng.randi_range(profile.budget[0], profile.budget[1]),
			"frequency": rng.randf_range(profile.frequency[0], profile.frequency[1]),
			"preferred_hours": profile.hours, "basket_template": profile.basket,
			"loyalty": rng.randf_range(cfg.loyalty[0], cfg.loyalty[1]),
			"price_perception": 1.0, "memory": []
		})
	return result
