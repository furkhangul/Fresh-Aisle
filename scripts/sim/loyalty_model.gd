class_name LoyaltyModel
extends RefCounted
## Summarize what happened, retaining a rolling record for future visits and reviews.

static func update(person: Dictionary, visit: Dictionary, outcome: Dictionary, day: int,
		ratio: float, cfg: Dictionary) -> float:
	var missing: int = outcome.missing.size()
	var expensive: int = outcome.too_expensive.size()
	var requested := 0
	var filled := 0
	for line: Dictionary in visit.list:
		requested += line.qty
	for line: Dictionary in outcome.bought:
		filled += line.qty
	var wait := minf(1.0, outcome.queue_minutes / visit.patience_min)
	var score: float = 1.0 - (missing * cfg.stockout + expensive * cfg.price) / maxi(1, visit.list.size())
	# A partial line still costs satisfaction. A completely failed trip
	# must rate below the starting three stars, regardless of the cause.
	if requested > 0 and (filled > 0 or missing + expensive + outcome.expired_seen > 0):
		score = minf(score, lerpf(cfg.upset, 1.0, float(filled) / requested))
	score -= wait * cfg.queue + (1.0 - outcome.cleanliness) * cfg.dirt + outcome.expired_seen * cfg.expired
	if outcome.left_angry or outcome.change_error < 0:
		score = minf(score, cfg.upset)
	score = clampf(score, 0.0, 1.0)
	var loyalty := lerpf(person.loyalty, score, cfg.loyalty_rate)
	if outcome.left_angry:
		loyalty = person.loyalty - cfg.angry
	if outcome.change_error < 0:
		loyalty = person.loyalty - cfg.short_change
	person.loyalty = clampf(loyalty, 0.0, 1.0)
	ratio = clampf(ratio, 0.0, 2.0)
	person.price_perception = lerpf(clampf(person.price_perception, 0.0, 2.0), ratio, cfg.price_rate)
	person.memory.append({"day": day, "stockouts": outcome.missing.duplicate(), "price_perception": ratio,
		"queue_minutes": outcome.queue_minutes, "cleanliness": outcome.cleanliness,
		"expired_seen": outcome.expired_seen, "satisfaction": score})
	if person.memory.size() > cfg.memory:
		person.memory.pop_front()
	return score


static func spread(people: Array[Dictionary], id: int, score: float, cfg: Dictionary,
		rng: RandomNumberGenerator) -> void:
	if (score > cfg.upset and score < cfg.happy) or people.size() < 2:
		return
	var amount: float = cfg.word_of_mouth if score >= cfg.happy else -cfg.word_of_mouth
	var count := rng.randi_range(cfg.neighbors[0], cfg.neighbors[1])
	# Consecutive homes form a neighbourhood ring.
	for offset: int in range(1, mini(count + 1, people.size())):
		var neighbor: Dictionary = people[(id + offset) % people.size()]
		neighbor.loyalty = clampf(neighbor.loyalty + amount, 0.0, 1.0)
