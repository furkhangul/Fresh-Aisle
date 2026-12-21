extends RefCounted
## Roll up closed days. Both scores and product counts retain their original
## denominators, including unpaid visits and products outside a day's top ten.

static func week(day: int) -> int:
	return (day - 1) / 7 + 1 if day > 0 else 0


static func aggregate(days: Array) -> Dictionary:
	var result := {"day": 0, "week": 0, "revenue": 0, "profit": 0, "customers": 0,
		"satisfaction": 0.0, "waste": 0, "top_sellers": []}
	var sellers := {}
	var visits := 0
	var score := 0.0
	for row: Dictionary in days:
		result.day = row.day
		result.revenue += row.revenue
		result.profit += row.profit
		result.customers += row.customers
		result.waste += row.waste
		visits += row.visits
		score += row.score_sum
		for line: Dictionary in row.top_sellers:
			if not sellers.has(line.id):
				sellers[line.id] = line.duplicate()
			else:
				sellers[line.id].qty += line.qty
				sellers[line.id].revenue += line.revenue
	result.week = week(result.day)
	if visits > 0:
		result.satisfaction = score / visits
	result.top_sellers = sellers.values()
	result.top_sellers.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.qty > b.qty if a.qty != b.qty else a.id < b.id)
	return result


static func series(days: Array[Dictionary], by_week: bool, limit: int) -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	# Walk backwards so requesting a small chart never processes earlier weeks.
	var end := days.size()
	while end > 0 and (limit <= 0 or rows.size() < limit):
		var start := end - 1
		if by_week:
			var period := week(days[start].day)
			while start > 0 and week(days[start - 1].day) == period:
				start -= 1
		rows.append(aggregate(days.slice(start, end)))
		end = start
	rows.reverse()
	return rows
