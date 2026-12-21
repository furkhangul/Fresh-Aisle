extends RefCounted
## Annual dates use the game's four 14-day seasons. Calendar lookups, including
## forecasts, are independent of the clock and consume no random draws.

const SEASON_DAYS := 14
const YEAR_DAYS := SEASON_DAYS * 4


static func events(data: Dictionary, day: int) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	if day < 1:
		return result
	var today := (day - 1) % YEAR_DAYS
	for id: String in data.calendar:
		var event: Dictionary = data[id]
		var start := int(event.season) * SEASON_DAYS + int(event.day) - 1
		if posmod(today - start, YEAR_DAYS) < int(event.get("days", 1)):
			var row := event.duplicate(true)
			row.id = id
			result.append(row)
	return result


static func available(data: Dictionary, id: String, day: int) -> bool:
	if day < 1:
		return false
	if not data.seasonal.has(id):
		return true
	# JSON season numbers are floats. Array.has distinguishes them from ints.
	var season := (day - 1) / SEASON_DAYS % 4
	return float(season) in data.seasonal[id]
