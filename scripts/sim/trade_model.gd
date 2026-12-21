extends RefCounted
## Deterministic windows. Looking ahead never advances a simulation stream.

const OPENING_DAY := 30
const CAMPAIGN_DAYS := 28
const DEPARTMENTS := {"dry": "Pantry", "snacks": "Snacks", "drinks": "Drinks",
	"dairy": "Dairy & fridge", "produce": "Fresh produce", "bakery": "Bakery",
	"frozen": "Frozen food", "household": "Household"}


static func supply(stream_seed: int, week: int) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = stream_seed + week
	var categories := DEPARTMENTS.keys()
	var dear: String = categories.pop_at(rng.randi_range(0, categories.size() - 1))
	var cheap: String = categories[rng.randi_range(0, categories.size() - 1)]
	# One affected department for two consecutive days. The opening morning is safe.
	var strike := {}
	if rng.randf() < 0.03:
		var start := week * 7 + rng.randi_range(2, 6)
		strike = {"category": categories[rng.randi_range(0, categories.size() - 1)],
			"start_day": start, "end_day": start + 1}
	return {"dear": dear, "cheap": cheap, "strike": strike}


static func campaign(stream_seed: int, day: int, staples: PackedStringArray) -> Dictionary:
	var result := {"open": day >= OPENING_DAY, "phase": "closed", "category": "", "traffic": 1.0,
		"products": PackedStringArray(), "discount_pct": 0, "end_day": OPENING_DAY - 1}
	if day < OPENING_DAY:
		return result
	var elapsed := day - OPENING_DAY
	var cycle := elapsed / CAMPAIGN_DAYS
	var rng := RandomNumberGenerator.new()
	rng.seed = stream_seed + cycle
	var war := OPENING_DAY + cycle * CAMPAIGN_DAYS + rng.randi_range(1, CAMPAIGN_DAYS - 7)
	var weekly := elapsed % 7
	if day >= war and day < war + 7:
		result.phase = "price_war"
		result.discount_pct = 10
		result.end_day = war + 6
		result.traffic = 0.88
		var pool := staples.duplicate()
		for i: int in mini(8, pool.size()):
			var index := rng.randi_range(0, pool.size() - 1)
			result.products.append(pool[index])
			pool.remove_at(index)
	else:
		if weekly < 3:
			result.phase = "promotion"
			result.category = DEPARTMENTS.keys()[(elapsed / 7) % DEPARTMENTS.size()]
			result.discount_pct = 5
			result.end_day = day + 2 - weekly
			result.traffic = 0.94
		else:
			result.phase = "open"
			result.end_day = day + 6 - weekly
			result.traffic = 0.98
		if day < war:
			result.end_day = mini(result.end_day, war - 1)
	return result
