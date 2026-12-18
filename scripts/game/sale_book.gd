class_name SaleBook
extends RefCounted
## Books a finished checkout into Economy (one place, so the accounting rule lives in one spot).


static func commit(basket: Array, _total: int, change_error: int) -> void:
	var grouped := {}
	for it: Dictionary in basket:
		var pid: String = it["product_id"]
		if not grouped.has(pid):
			grouped[pid] = {"qty": 0, "price": int(it["price"])}
		grouped[pid]["qty"] += 1
	for pid: String in grouped:
		var g: Dictionary = grouped[pid]
		Economy.record_sale(pid, g["qty"], g["price"], Market.unit_cost(pid))
	# Economy.record_sale already adds price*qty to cash. Only the till error is booked here:
	# change_error > 0 means the customer was handed too much change.
	if change_error > 0:
		Economy.spend(change_error, "till_shortage")
	elif change_error < 0:
		Economy.earn(-change_error, "till_overage")
	Sfx.play("money_in", Vector3.INF, -14.0, 0.0)
