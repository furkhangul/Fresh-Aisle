extends Node
## JSON envelope. Object-free Variant encoding preserves full float and RNG precision,
## typed arrays and scene transforms. Verify the payload before applying any state.
## Providers are restored after all simulation services, in registration order.

const VERSION := 1
var _providers := {}


func _ready() -> void:
	# Last autoload. Initialize before the main scene registers fixtures.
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


func save_game(slot: int = 0) -> bool:
	var systems := {}
	for key: String in Sim.SYSTEMS:
		systems[key] = get_node("/root/" + key).to_save()
	var providers := {}
	var live := _live_providers()
	for key: String in live:
		providers[key] = live[key].to_save()
	var payload := Marshalls.variant_to_base64({"systems": systems, "providers": providers})
	var data := {"version": VERSION, "checksum": payload.sha256_text(), "data": payload}
	var path := _path(slot)
	var file := FileAccess.open(path + ".tmp", FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(JSON.stringify(data, "", false, true))
	file.flush()
	var ok := file.get_error() == OK
	file.close()
	if ok and DirAccess.rename_absolute(path + ".tmp", path) == OK:
		return true
	DirAccess.remove_absolute(path + ".tmp")
	return false


func load_game(slot: int = 0) -> bool:
	var file := FileAccess.open(_path(slot), FileAccess.READ)
	if file == null:
		return false
	var parser := JSON.new()
	if parser.parse(file.get_as_text()) != OK:
		return false
	var data: Variant = parser.data
	if not data is Dictionary or data.get("version") != VERSION or not data.get("data") is String:
		return false
	var payload: String = data.data
	if payload.sha256_text() != data.get("checksum"):
		return false
	var decoded: Variant = Marshalls.base64_to_variant(payload)
	if not decoded is Dictionary or not decoded.get("systems") is Dictionary or not decoded.get("providers") is Dictionary:
		return false
	for key: String in Sim.SYSTEMS:
		if not decoded.systems.get(key) is Dictionary:
			return false
	for key: String in Sim.SYSTEMS:
		get_node("/root/" + key).from_save(decoded.systems[key])
	var live := _live_providers()
	for key: String in live:
		if decoded.providers.has(key):
			live[key].from_save(decoded.providers[key])
	return true


func reset_new_game() -> void:
	_live_providers()


func to_save() -> Dictionary:
	return {}


@warning_ignore("unused_parameter")
func from_save(d: Dictionary) -> void:
	pass
