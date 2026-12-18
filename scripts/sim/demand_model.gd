class_name DemandModel
extends RefCounted
## Purchase probability given an item already on the list. Popularity weights list selection.

static func probability(ratio: float, sensitivity: float, popularity_mod: float, cfg: Dictionary) -> float:
	if ratio > cfg.price_ceiling:
		return 0.0
	return clampf(popularity_mod / (1.0 + exp(sensitivity * (ratio - cfg.midpoint))), 0.0, 1.0)


static func eligible(price: int, reference: int, days: int, cfg: Dictionary) -> bool:
	return price >= 0 and days >= 0 and (
		days > cfg.markdown_days or price <= roundi(reference * (1.0 - cfg.markdown)))


static func multiplier(product: Dictionary, season: int, events: Array[Dictionary]) -> float:
	var result: float = product.season[season]
	for event: Dictionary in events:
		result *= event.get("categories", {}).get(product.category, 1.0)
		result *= event.get("products", {}).get(product.id, 1.0)
	return result
