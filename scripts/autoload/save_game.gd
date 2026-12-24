extends Node
## JSON envelope. Object-free Variant encoding preserves full float and RNG precision,
## typed arrays and scene transforms. Verify the payload before applying any state.
## Providers are restored after all simulation services, in registration order.

const VERSION := 1
const V4_SERVICES := ["Trade", "Loyalty", "Pickups", "Stats"]
const V5_SERVICES := ["Highlights", "Wishes", "Challenges"]
const Schema := preload("res://scripts/sim/save_schema.gd")
var _providers := {}


func _ready() -> void:
	# Last autoload. Initialize before the main scene registers fixtures.
	Sim.mount_services()
	Sim.new_game()


func register_provider(key: String, obj: Object) -> void:
	if obj != null and obj.has_method("to_save") and obj.has_method("from_save"):
		_providers[key] = weakref(obj)


func _live_providers() -> Dictionary:
	var result := {}
	for key: String in _providers.keys():
		var provider: Object = _providers[key].get_ref()
		if provider == null:
			_providers.erase(key)
		else:
			result[key] = provider
	return result


func _path(slot: int) -> String:
	return "user://save_%d.json" % slot


func has_save(slot: int = 0) -> bool:
	return FileAccess.file_exists(_path(slot))


func validate(slot: int = 0) -> Dictionary:
	return _status(_path(slot))


func validate_backup(slot: int = 0) -> Dictionary:
	return _status(_path(slot) + ".bak")


func _status(path: String) -> Dictionary:
	var result := _read(path)
	return {"ok": result.error == "", "error": result.error}


func _read(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {"error": tr("Cannot open the save file.")}
	var text := file.get_as_text()
	file.close()
	var parser := JSON.new()
	if parser.parse(text) != OK or not parser.data is Dictionary:
		return {"error": tr("Invalid save file.")}
	var data: Dictionary = parser.data
	if typeof(data.get("version")) not in [TYPE_INT, TYPE_FLOAT] or data.version != VERSION \
			or not data.get("data") is String:
		return {"error": tr("Unsupported or missing save version.")}
	var payload: String = data.data
	if not data.get("checksum") is String or payload.sha256_text() != data.checksum:
		return {"error": tr("Save checksum failed.")}
	var state: Variant = Marshalls.base64_to_variant(payload)
	var problem := Schema.error(state)
	if not problem.is_empty():
		return {"error": problem}
	var live := _live_providers()
	if live.has("scene") and not state.providers.has("scene"):
		return {"error": tr("Missing scene data.")}
	for key: String in live:
		if state.providers.has(key) and live[key].has_method("validate_save") \
				and not live[key].validate_save(state.providers[key]):
			return {"error": tr("Invalid save data for %s.") % key}
	return {"error": "", "state": state, "text": text}


## Never move the primary out of place. Prepare its replacement beside it,
## then publish the previous verified bytes as backup before the final rename.
func save_game(slot: int = 0) -> bool:
	var path := _path(slot)
	var previous := ""
	if has_save(slot):
		var old := _read(path)
		if old.error != "":
			return false
		previous = old.text
	# Scene providers can attach the current basket to each visit before Population is captured.
	var providers := {}
	var live := _live_providers()
	for key: String in live:
		providers[key] = live[key].to_save()
	var systems := {}
	for key: String in Sim.SYSTEMS:
		systems[key] = get_node("/root/" + key).to_save()
	var payload := Marshalls.variant_to_base64({"systems": systems, "providers": providers})
	var data := {"version": VERSION, "checksum": payload.sha256_text(), "data": payload}
	var text := JSON.stringify(data, "", false, true)
	var tmp := path + ".tmp"
	if not _stage(tmp, text):
		return false
	var ok: bool = _read(tmp).error == ""
	if ok and (previous != "" or not FileAccess.file_exists(path + ".bak")):
		var backup := path + ".bak"
		ok = _stage(backup + ".tmp", previous if previous != "" else text)
		if ok and DirAccess.rename_absolute(backup + ".tmp", backup) != OK:
			DirAccess.remove_absolute(backup + ".tmp")
			ok = false
	if ok and DirAccess.rename_absolute(tmp, path) == OK:
		return true
	DirAccess.remove_absolute(tmp)
	return false


func _stage(tmp: String, text: String) -> bool:
	var file := FileAccess.open(tmp, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(text)
	file.flush()
	var ok := file.get_error() == OK
	file.close()
	if ok:
		var check := FileAccess.open(tmp, FileAccess.READ)
		if check != null and check.get_as_text() == text:
			return true
	DirAccess.remove_absolute(tmp)
	return false


func load_game(slot: int = 0) -> bool:
	return _load(_path(slot))


## Recovery is explicit. Loading the backup never modifies either file.
func load_backup(slot: int = 0) -> bool:
	return _load(_path(slot) + ".bak")


func _load(path: String) -> bool:
	var result := _read(path)
	if result.error != "":
		return false
	var state: Dictionary = result.state
	for key: String in Sim.SYSTEMS:
		get_node("/root/" + key).from_save(state.systems[key])
	var live := _live_providers()
	for key: String in live:
		if state.providers.has(key):
			live[key].from_save(state.providers[key])
	return true


func reset_new_game() -> void:
	_live_providers()


## SaveGame was an empty dictionary in earlier v1 snapshots. Restore these
## services after Clock/Economy/Inventory, before any scene provider runs.
func to_save() -> Dictionary:
	var state := {}
	for key: String in Sim.services:
		state[key] = Sim.services[key].to_save()
	return state


func validate_services(state: Dictionary, minutes: int, level: int) -> bool:
	if state.is_empty():
		return true
	var legacy := not V4_SERVICES.any(func(key: String) -> bool: return state.has(key))
	var pre_v5 := not V5_SERVICES.any(func(key: String) -> bool: return state.has(key))
	for key: String in Sim.services:
		if pre_v5 and key in V5_SERVICES:
			continue
		if legacy and key in V4_SERVICES:
			continue  # Pre-v4 service bundle.
		if not state.get(key) is Dictionary or not Sim.services[key].validate_save(state[key]):
			return false
	var day := minutes / Clock.DAY + 1
	if not pre_v5 and state.Highlights.last.get("day", 0) > (minutes + 1) / Clock.DAY:
		return false
	if state.Bank.charged_day > day:
		return false
	for minute: int in state.Achievements.unlocked.values():
		if minute > minutes:
			return false
	for spill: Dictionary in state.Incidents.spills.values():
		if spill.next_slip > minutes + Sim.incidents.SLIP_INTERVAL:
			return false
	var flyer: Dictionary = state.Promotions
	if not flyer.discounts.is_empty():
		if flyer.end_day <= day or flyer.end_day > day + 8:
			return false
		for id: String in flyer.discounts:
			if Catalog.get_product(id).licence > level:
				return false
	return true


func from_save(d: Dictionary) -> void:
	for key: String in Sim.services:
		if d.has(key):
			Sim.services[key].from_save(d[key])
		else:
			Sim.services[key].reset_new_game()


func slot_info(slot: int) -> Dictionary:
	# Read through the same checksum, schema and provider checks as Continue.
	# A preview never applies state or trusts an unverified metadata cache.
	var row := {"slot": slot, "exists": has_save(slot), "valid": false, "day": 0, "cash_cents": 0,
		"level": 0, "playtime_seconds": 0, "difficulty": "normal", "sandbox": false, "store_name": ""}
	if not row.exists:
		return row
	var result := _read(_path(slot))
	if result.error != "":
		return row
	var systems: Dictionary = result.state.systems
	var options: Dictionary = systems.Sim.get("options", {})
	row.valid = true
	row.day = systems.Clock.minutes / Clock.DAY + 1
	row.cash_cents = systems.Economy.cash
	row.level = systems.Economy.level
	row.playtime_seconds = int(options.get("playtime_seconds", 0.0))
	row.difficulty = options.get("difficulty", "normal")
	row.sandbox = options.get("sandbox", false)
	row.store_name = options.get("store_name", Sim.DEFAULT_STORE_NAME)
	return row


func slots() -> Array[Dictionary]:
	return [slot_info(0), slot_info(1), slot_info(2)]
