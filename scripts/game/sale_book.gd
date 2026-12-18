class_name SaleBook
extends RefCounted
## Books a finished checkout into Economy (one place, so the accounting rule lives in one spot).


static func commit(basket: Array, total: int, change_error: int) -> void:
	var grouped := {}
	for it: Dictionary in basket:
		var pid: String = it["product_id"]
		if not grouped.has(pid):
			grouped[pid] = {"qty": 0, "price": int(it["price"])}
		grouped[pid]["qty"] += 1
	for pid: String in grouped:
		var g: Dictionary = grouped[pid]
		Economy.record_sale(pid, g["qty"], g["price"], Market.unit_cost(pid))
	# Money actually kept: the total, minus change handed out by mistake (or plus change kept back).
	var kept := total - change_error
	if kept != 0:
		Economy.earn(kept, "sales")
	Sfx.play("money_in", Vector3.INF, -14.0, 0.0)
