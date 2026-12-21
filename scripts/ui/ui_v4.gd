class_name UIV4
extends RefCounted
## Adapter for the V4 simulation APIs (difficulty, sandbox, save slots, statistics series, bankruptcy).
## Every accessor tolerates a missing autoload or method and returns empty data, so the UI keeps
## working against older builds and in tests.

const DIFFICULTIES := ["relaxed", "normal", "hard"]
const MAX_SLOTS := 3


## Screenshots only: rows shown instead of the real slots.
static var fake_slots: Array = []


static func slots() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	if not fake_slots.is_empty():
		for i in fake_slots.size():
			var r: Dictionary = {"slot": i, "exists": false, "valid": false, "day": 1, "cash_cents": 0, "level": 1,
				"playtime_seconds": 0, "difficulty": "normal", "sandbox": false, "store_name": ""}
			r.merge(fake_slots[i], true)
			out.append(r)
		return out
	var sg := UIData.sys("SaveGame")
	if sg != null and sg.has_method("slots"):
		for row: Variant in sg.call("slots"):
			out.append(row as Dictionary)
	if out.is_empty():
		for i in MAX_SLOTS:
			out.append({"slot": i, "exists": SaveGame.has_save(i), "valid": SaveGame.has_save(i), "day": 0, "cash_cents": 0,
				"level": 0, "playtime_seconds": 0, "difficulty": "normal", "sandbox": false, "store_name": ""})
	return out


static func difficulty_name(id: String) -> String:
	return {"relaxed": TranslationServer.translate("Relaxed"), "normal": TranslationServer.translate("Normal"),
		"hard": TranslationServer.translate("Hard")}.get(id, id.capitalize())


## Start cash in cents for a difficulty (sandbox may override).
static func start_cash(id: String) -> int:
	var sim := UIData.sys("Sim")
	if sim != null:
		var modes: Variant = sim.get("MODES")
		if modes is Dictionary and (modes as Dictionary).has(id) and (modes[id] as Dictionary).has("cash"):
			return int(modes[id]["cash"])
		var cfg: Variant = sim.get("config")
		if cfg != null and cfg.get("economy") is Dictionary:
			return int((cfg.get("economy") as Dictionary).get("start_cash", 500000))
	return 500000


## Rent and bills multiplier for a difficulty.
static func bill_factor(id: String) -> float:
	return {"relaxed": 0.75, "normal": 1.0, "hard": 1.25}.get(id, 1.0)


static func store_name() -> String:
	var sim := UIData.sys("Sim")
	var n: Variant = sim.get("store_name") if sim != null else null
	return str(n) if n != null and str(n) != "" else "Fresh Aisle"


static func configure_new_game(opts: Dictionary) -> void:
	var sim := UIData.sys("Sim")
	if sim != null and sim.has_method("configure_new_game"):
		sim.call("configure_new_game", opts)


static func daily(limit := 0) -> Array:
	return _series("daily", limit)


static func weekly(limit := 0) -> Array:
	return _series("weekly", limit)


static func _series(kind: String, limit: int) -> Array:
	var st := UIData.sys("Stats")
	if st != null and st.has_method(kind):
		return st.call(kind, limit) as Array
	return []


static func summary() -> Dictionary:
	return UIData.call_sys("Stats", "summary", [], {}) as Dictionary


static func bankrupt() -> bool:
	return bool(UIData.sys("Stats").get("bankrupt")) if UIData.has("Stats") else false


static func consecutive_losses() -> int:
	return int(UIData.sys("Stats").get("consecutive_losses")) if UIData.has("Stats") else 0


## "2 h 10 min" style, short and language neutral.
static func playtime(seconds: int) -> String:
	var h := seconds / 3600
	var m := (seconds % 3600) / 60
	return "%d:%02d" % [h, m]


## Sample series for screenshots and tests when the simulation has no closed days yet.
static func sample_days(n := 14) -> Array:
	var rows: Array = []
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	var ids := Catalog.all_ids()
	for i in n:
		var rev := 90000 + i * 4200 + rng.randi_range(-12000, 12000)
		var tops: Array = []
		for k in mini(5, ids.size()):
			tops.append({"id": ids[(i + k * 3) % ids.size()], "qty": 30 - k * 5 + rng.randi_range(0, 6), "revenue": 9000 - k * 1200})
		rows.append({"day": i + 1, "week": i / 7 + 1, "revenue": rev, "profit": int(rev * 0.22) - 9000 + rng.randi_range(-4000, 4000),
			"customers": 38 + i * 2 + rng.randi_range(-6, 6), "satisfaction": clampf(0.62 + i * 0.012 + rng.randf_range(-0.06, 0.06), 0.0, 1.0),
			"waste": rng.randi_range(0, 4200), "top_sellers": tops})
	return rows
