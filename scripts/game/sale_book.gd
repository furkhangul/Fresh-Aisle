class_name SaleBook
extends RefCounted
## Books a finished checkout into Economy (one place, so the accounting rule lives in one spot).


static func commit(basket: Array, _total: int, change_error: int) -> void:
	# Prices are snapshots. Two units of the same product can have different labels.
	for it: Dictionary in basket:
		var pid: String = it["product_id"]
		Economy.record_sale(pid, 1, int(it["price"]), Market.unit_cost(pid))
	Economy.record_change_error(change_error)
	Sfx.play("money_in", Vector3.INF, -14.0, 0.0)
