class_name InflationModel
extends RefCounted
## Bounded weekly random walk. High seasonal availability softens wholesale and retail prices.

static func next_rate(rate: float, rng: RandomNumberGenerator, cfg: Dictionary) -> float:
	var change := rng.randf_range(-cfg.weekly_step, cfg.weekly_step)
	return clampf(rate + change, cfg.weekly_min, cfg.weekly_max)


static func factor(index: float, weight: float, cfg: Dictionary) -> float:
	return index * maxf(cfg.supply_floor, 1.0 + (1.0 - weight) * cfg.supply_response)


static func retail(price: float) -> int:
	return maxi(9, roundi((price + 1.0) / 10.0) * 10 - 1)
