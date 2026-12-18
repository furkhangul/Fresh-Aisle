class_name VirtualShopper
extends RefCounted
## Synchronous checkout against injected stock, market and ledger interfaces.
## The caller reports the returned outcome exactly once.

static func shop(visit: Dictionary, inventory: Object, market: Object, economy: Object,
		day: int, queue_minutes: float) -> Dictionary:
	var outcome := {"bought": [], "missing": PackedStringArray(), "too_expensive": PackedStringArray(),
		"expired_seen": 0, "queue_minutes": queue_minutes, "cleanliness": 1.0, "paid": 0,
		"change_error": 0, "left_angry": queue_minutes > visit.patience_min}
	if outcome.left_angry:
		economy.record_lost_sale("", "queue")
		return outcome
	for line: Dictionary in visit.list:
		var id: String = line.product_id
		var price: int = inventory.get_price(id)
		var bought := 0
		var reason := ""
		for key: String in inventory.slots_with(id):
			var slot: Dictionary = inventory.get_slot(key)
			for expiry: int in slot.units:
				var days := 9999 if expiry == 9999 else expiry - day
				if days < 0:
					outcome.expired_seen += 1
					reason = "expired"
					break
				if outcome.paid + price > visit.budget or not market.will_buy(visit, id, price, days):
					reason = "price"
					break
				inventory.take_front_unit(key)
				outcome.paid += price
				bought += 1
				if bought == line.qty:
					break
			if bought == line.qty or reason == "price":
				break
		if bought > 0:
			economy.record_sale(id, bought, price, market.unit_cost(id))
			outcome.bought.append({"product_id": id, "qty": bought, "price": price})
		if bought < line.qty:
			if reason.is_empty():
				reason = "stockout"
			economy.record_lost_sale(id, reason)
			if reason == "price":
				outcome.too_expensive.append(id)
			elif reason == "stockout":
				outcome.missing.append(id)
	return outcome
