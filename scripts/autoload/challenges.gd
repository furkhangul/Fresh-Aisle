extends Node
## Three goals drawn without replacement. Progress stops at each target, so a
## completed goal is also its own payment receipt across saves and callbacks.

signal changed()
signal completed(id: String, reward_cents: int)

const REWARD := 500
const TARGETS := {"serve": [10, 15, 20], "items": [30, 40, 50],
	"variety": [5, 6, 8], "restock": [2, 3, 4]}

var streak := 0
var _goals := {}
var _progress := {}


func _ready() -> void:
	Economy.customer_served.connect(func() -> void: _advance("serve", 1))
	Economy.items_sold.connect(_sale)
	Inventory.product_stocked.connect(_stock)
	Clock.hour_changed.connect(_hour)


# Use a fresh daily stream so even querying an old save cannot change tomorrow.
func _draw(game_seed: int, day: int) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = ("%d/challenges/%d" % [game_seed, day]).sha256_text().left(15).hex_to_int()
	var choices := TARGETS.keys()
	var goals := {}
	for i: int in 3:
		var id: String = choices.pop_at(rng.randi_range(0, choices.size() - 1))
		var options: Array = TARGETS[id]
		goals[id] = options[rng.randi_range(0, options.size() - 1)]
	return goals


func _targets() -> Dictionary:
	if _goals.is_empty():
		_goals = _draw(Sim.seed, Clock.day())
	return _goals


func _label(id: String, target: int) -> String:
	match id:
		"serve": return tr("Serve %d customers") % target
		"items": return tr("Sell %d items") % target
		"variety": return tr("Sell %d different products") % target
		"restock": return tr("Restock %d different products while open") % target
	return ""


## Fresh rows with translated labels. The streak counts consecutive days on
## which all three goals were met, including today as soon as the third pays.
func today() -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	for id: String in _targets():
		var target: int = _goals[id]
		var count := _count(_progress, id)
		rows.append({"id": id, "label": _label(id, target), "target": target,
			"progress": count, "done": count == target, "reward_cents": REWARD})
	return rows


func _count(progress: Dictionary, id: String) -> int:
	if id in ["variety", "restock"]:
		return progress[id].size()
	return progress[id]


func _all_done(goals: Dictionary, progress: Dictionary) -> bool:
	for id: String in goals:
		if _count(progress, id) != goals[id]:
			return false
	return true


func _sale(product_id: String, qty: int) -> void:
	_advance("items", qty)
	_advance("variety", 1, product_id)


func _stock(product_id: String) -> void:
	# Initial fixture setup also transfers from cases, before the doors open.
	if Clock.is_open():
		_advance("restock", 1, product_id)


func _advance(id: String, amount: int, product_id: String = "") -> void:
	var target: int = _targets().get(id, 0)
	var before := _count(_progress, id)
	if before >= target:
		return
	if id in ["variety", "restock"]:
		if product_id in _progress[id] or Catalog.get_product(product_id).is_empty():
			return
		_progress[id].append(product_id)
	else:
		_progress[id] += mini(amount, target - before)
	if _count(_progress, id) == target:
		if _all_done(_goals, _progress):
			streak += 1
		Economy.earn(REWARD, "challenge")
		completed.emit(id, REWARD)
	changed.emit()


func _hour(hour: int) -> void:
	if hour != 0:
		return
	if _goals.is_empty() or not _all_done(_goals, _progress):
		streak = 0
	_clear_day()
	changed.emit()


func _clear_day() -> void:
	_goals = {}
	_progress = {"serve": 0, "items": 0, "variety": PackedStringArray(), "restock": PackedStringArray()}


func reset_new_game() -> void:
	streak = 0
	_clear_day()


func to_save() -> Dictionary:
	return {"streak": streak, "progress": _progress.duplicate(true)}


func from_save(d: Dictionary) -> void:
	streak = d.streak
	_goals = _draw(Sim.seed, Clock.day())
	_progress = d.progress.duplicate(true)


func validate_save(d: Dictionary) -> bool:
	if not d.get("streak") is int or d.streak < 0 or not d.get("progress") is Dictionary:
		return false
	for id: String in ["serve", "items"]:
		if not d.progress.get(id) is int or d.progress[id] < 0:
			return false
	for id: String in ["variety", "restock"]:
		if not d.progress.get(id) is PackedStringArray:
			return false
		var seen := {}
		for product_id: String in d.progress[id]:
			if seen.has(product_id) or Catalog.get_product(product_id).is_empty():
				return false
			seen[product_id] = true
	return true


func valid_session(d: Dictionary, game_seed: int, day: int) -> bool:
	var goals := _draw(game_seed, day)
	for id: String in TARGETS:
		if _count(d.progress, id) > goals.get(id, 0):
			return false
	var complete := int(_all_done(goals, d.progress))
	return d.streak >= complete and d.streak <= day - 1 + complete
