extends Node
## Immutable catalogue. Sizes are width, height and depth in metres.

const SIZES := {
	"box_small": Vector3(0.14, 0.20, 0.05), "box_tall": Vector3(0.20, 0.30, 0.07),
	"can": Vector3(0.075, 0.11, 0.075), "can_drink": Vector3(0.066, 0.125, 0.066),
	"bottle_s": Vector3(0.07, 0.22, 0.07), "bottle_l": Vector3(0.095, 0.32, 0.095),
	"carton": Vector3(0.075, 0.20, 0.075), "jar": Vector3(0.08, 0.12, 0.08),
	"bag": Vector3(0.16, 0.24, 0.07), "tub": Vector3(0.11, 0.09, 0.11),
	"pack_big": Vector3(0.30, 0.25, 0.20), "bar": Vector3(0.16, 0.03, 0.06),
	"produce": Vector3(0.09, 0.09, 0.09), "produce_big": Vector3(0.30, 0.25, 0.30),
	"loaf": Vector3(0.25, 0.12, 0.12), "tray": Vector3(0.20, 0.06, 0.14)
}

var _products: Dictionary[String, Dictionary] = {}
var _categories: Dictionary = {}


func reset_new_game() -> void:
	if not _products.is_empty():
		return
	var data: Dictionary = Sim.read_data("products")
	for p: Dictionary in data.products:
		for field: String in ["case_units", "cost", "base_price", "shelf_life_days", "licence"]:
			p[field] = int(p[field])
		_products[p.id] = p
		if not _categories.has(p.category):
			_categories[p.category] = PackedStringArray()
		_categories[p.category].append(p.id)


func all_ids() -> PackedStringArray:
	return PackedStringArray(_products.keys())


func get_product(id: String) -> Dictionary:
	return _products.get(id, {})


func ids_by_category(cat: String) -> PackedStringArray:
	return _categories.get(cat, PackedStringArray()).duplicate()


func unit_size(id: String) -> Vector3:
	var p := get_product(id)
	if p.is_empty():
		return Vector3.ZERO
	if p.has("unit_size"):
		return Vector3(p.unit_size[0], p.unit_size[1], p.unit_size[2])
	return SIZES[p.visual.kind]


func is_unlocked(id: String) -> bool:
	return _products.has(id) and _products[id].licence <= Economy.store_level


## Licences are permanent. The assortment varies without invalidating stock
## bought in a previous season, prices, saved deliveries or fixture contents.
func is_available(id: String) -> bool:
	return is_unlocked(id) and Market.seasonal_available(id)


func to_save() -> Dictionary:
	return {}


@warning_ignore("unused_parameter")
func from_save(d: Dictionary) -> void:
	reset_new_game()
