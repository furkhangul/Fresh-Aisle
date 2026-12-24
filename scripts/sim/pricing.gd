class_name Pricing
extends RefCounted
## Read-only shelf price suggestions in cents. Apply with Inventory.set_price().

const Inflation := preload("res://scripts/sim/inflation_model.gd")


## Add 5% to today's market price and round to the nearest .x9.
## Cheap items can round back to market. Unknown products return 0.
static func suggest(product_id: String) -> int:
	if Catalog.get_product(product_id).is_empty():
		return 0
	return Inflation.retail(Market.reference_price(product_id) * 1.05)
