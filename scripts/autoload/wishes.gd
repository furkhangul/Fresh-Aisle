extends Node
## Sim.wishes holds one outstanding request per resident, separate from their basket.
## Requests never generate lost sales or spoil the shopper's review.

signal changed
signal fulfilled(product_id: String, count: int)

const REQUEST_CHANCE := 0.15

var _requests := {}  # resident ID -> locked product ID


func _ready() -> void:
	Population.visit_finished.connect(_on_visit)
	Population.population_shrank.connect(_prune)
	Economy.level_up.connect(_on_level_up)


## Phone list of {product_id, count}, most requested first. Ties sort by stable ID.
func top(limit: int = 5) -> Array[Dictionary]:
	var counts := {}
	for product_id: String in _requests.values():
		counts[product_id] = counts.get(product_id, 0) + 1
	var rows: Array[Dictionary] = []
	for product_id: String in counts:
		rows.append({"product_id": product_id, "count": counts[product_id]})
	rows.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.product_id < b.product_id if a.count == b.count else a.count > b.count)
	rows.resize(clampi(limit, 0, rows.size()))
	return rows


func _on_visit(resident_id: int) -> void:
	if _requests.has(resident_id):
		return
	var rng := Sim.rng("wishes")
	if rng.randf() >= REQUEST_CHANCE:
		return
	# Keep the list within reach, including when only one licence is left.
	var choices := PackedStringArray()
	for id: String in Catalog.all_ids():
		if not Catalog.is_unlocked(id) and Catalog.get_product(id).licence <= Economy.store_level + 2:
			choices.append(id)
	if not choices.is_empty():
		_requests[resident_id] = choices[rng.randi_range(0, choices.size() - 1)]
		changed.emit()


func _on_level_up(_level: int) -> void:
	var granted := {}
	for resident_id: int in _requests.keys():
		var product_id: String = _requests[resident_id]
		if Catalog.is_unlocked(product_id):
			_requests.erase(resident_id)
			Population.reward_wish(resident_id)
			granted[product_id] = granted.get(product_id, 0) + 1
	for product_id: String in granted:
		fulfilled.emit(product_id, granted[product_id])
	if not granted.is_empty():
		changed.emit()


func _prune(remaining: int) -> void:
	# Residents who move away leave their IDs available for new arrivals.
	var before := _requests.size()
	for id: int in _requests.keys():
		if id >= remaining:
			_requests.erase(id)
	if _requests.size() != before:
		changed.emit()


func reset_new_game() -> void:
	_requests.clear()


func to_save() -> Dictionary:
	return {"requests": _requests.duplicate()}


func from_save(d: Dictionary) -> void:
	_requests = d.requests.duplicate()


func validate_save(d: Dictionary) -> bool:
	if not d.get("requests") is Dictionary:
		return false
	for id: Variant in d.requests:
		var product_id: Variant = d.requests[id]
		if not id is int or id < 0 or not product_id is String or Catalog.get_product(product_id).is_empty():
			return false
	return true


## Check the incoming population and licences, independent of the current game.
func valid_references(d: Dictionary, level: int, residents: int) -> bool:
	for id: int in d.requests:
		if id >= residents or Catalog.get_product(d.requests[id]).licence <= level:
			return false
	return true
