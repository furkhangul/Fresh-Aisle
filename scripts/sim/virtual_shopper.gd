class_name VirtualShopper
extends RefCounted
## Synchronous checkout against injected stock, market and ledger interfaces.
## The caller reports the returned outcome exactly once.

static func shop(visit: Dictionary, inventory: Object, market: Object, economy: Object,
		day: int, queue_minutes: float) -> Dictionary:
	var outcome := {"bought": [], "missing": PackedStringArray(), "too_expensive": PackedStringArray(),
		"expired_seen": 0, "queue_minutes": queue_minutes, "cleanliness": 1.0, "paid": 0,
		"change_error": 0, "left_angry": queue_minutes > visit.patience_min}
	var visit_id: String = visit.get("visit_id", "")
	if outcome.left_angry:
		economy.record_lost_sale("", "queue", visit_id)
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
				reason = market.pick_reason(visit, id, price, days, visit.budget - outcome.paid)
				if not reason.is_empty():
					if reason == "expired":
						outcome.expired_seen += 1
					break
				inventory.take_front_unit(key)
				outcome.paid += price
				bought += 1
				if bought == line.qty:
					break
			if bought == line.qty or reason in ["price", "budget"]:
				break
		if bought > 0:
			economy.record_sale(id, bought, price, market.unit_cost(id))
			outcome.bought.append({"product_id": id, "qty": bought, "price": price})
		if bought < line.qty:
			if reason.is_empty():
				reason = "stockout"
			economy.record_lost_sale(id, reason, visit_id, line.qty - bought)
			if reason in ["price", "budget", "freshness"]:
				outcome.too_expensive.append(id)
			elif reason == "stockout":
				outcome.missing.append(id)
	return outcome
