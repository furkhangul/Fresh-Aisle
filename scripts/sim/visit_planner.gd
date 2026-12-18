class_name VisitPlanner
extends RefCounted
## Build the day's arrival queue and sample lists from shared weighted tables.
## Each category's weight is divided among its unlocked products.

static func plan(people: Array[Dictionary], homes: Array, profiles: Array, products: Array[Dictionary],
		day: int, opening: int, closing: int, traffic: float, cfg: Dictionary,
		rng: RandomNumberGenerator) -> Array[Dictionary]:
	var payday := (day - 1) % int(cfg.payday_interval) == 0
	traffic *= cfg.weekday[(day - 1) % 7] / 7.0
	if payday:
		traffic *= cfg.payday_traffic
	var counts := {}
	for item: Dictionary in products:
		counts[item.category] = counts.get(item.category, 0) + 1
	var tables := {}
	for p: Dictionary in profiles:
		var weights := PackedFloat32Array()
		for item: Dictionary in products:
			weights.append(p.basket[item.category] * item.weight / counts[item.category])
		var hours := PackedFloat32Array(p.hours.slice(opening / 60 - 8, closing / 60 - 8))
		tables[p.name] = {"profile": p, "weights": weights, "hours": hours}
	var queue: Array[Dictionary] = []
	for person: Dictionary in people:
		var chance: float = traffic * person.frequency * (cfg.loyalty_base + person.loyalty * cfg.loyalty_weight)
		chance *= maxf(0.0, 1.0 - (person.price_perception - 1.0) * cfg.price_weight)
		if rng.randf() >= chance:
			continue
		var table: Dictionary = tables[person.archetype]
		var p: Dictionary = table.profile
		var time := opening + rng.rand_weighted(table.hours) * 60 + rng.randi_range(0, 59)
		var size := rng.randi_range(p.basket_size[0], p.basket_size[1])
		if day - homes[person.household].last_shop >= cfg.pantry_days:
			size += int(cfg.pantry_bonus)
		if payday:
			size = roundi(size * cfg.payday_basket)
		var lines: Array[Dictionary] = []
		var quantities := {}
		for i: int in size:
			var id: String = products[rng.rand_weighted(table.weights)].id
			var qty := 2 if rng.randf() < cfg.repeat_unit else 1
			if quantities.has(id):
				quantities[id].qty += qty
			else:
				var line := {"product_id": id, "qty": qty}
				quantities[id] = line
				lines.append(line)
		var visit := {
			"visit_id": "%d_%d" % [day, person.id], "resident_id": person.id,
			"name": person.name, "archetype": person.archetype, "list": lines,
			"budget": roundi(person.weekly_budget / person.frequency),
			"price_sensitivity": float(p.price_sensitivity),
			"patience_min": rng.randf_range(p.patience[0], p.patience[1]),
			"pays_cash": rng.randf() < p.cash,
			"walk_speed": rng.randf_range(cfg.walk_speed[0], cfg.walk_speed[1])
		}
		queue.append({"time": (day - 1) * 1440 + time, "visit": visit})
	queue.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.time < b.time)
	return queue
