extends Node
## Session root. Each named stream advances independently and resumes at its saved state.

const SYSTEMS := ["Sim", "Clock", "Catalog", "Economy", "Market", "Inventory", "Orders",
	"Weather", "Reputation", "Population", "SaveGame"]

var seed: int
var config: Dictionary = read_data("config")
var events: Dictionary = read_data("events")
var _streams: Dictionary[String, RandomNumberGenerator] = {}


func read_data(file: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string("res://data/%s.json" % file))


func new_game(seed: int = 0) -> void:
	if seed == 0:
		var source := RandomNumberGenerator.new()
		source.randomize()
		seed = source.randi() + 1
	self.seed = seed
	for system: String in SYSTEMS:
		get_node("/root/" + system).reset_new_game()


func rng(stream: String) -> RandomNumberGenerator:
	if not _streams.has(stream):
		var generator := RandomNumberGenerator.new()
		generator.seed = ("%d/%s" % [seed, stream]).sha256_text().left(15).hex_to_int()
		_streams[stream] = generator
	return _streams[stream]


func reset_new_game() -> void:
	_streams.clear()


func to_save() -> Dictionary:
	var states := {}
	for key: String in _streams:
		states[key] = _streams[key].state
	return {"seed": seed, "states": states}


func from_save(d: Dictionary) -> void:
	seed = d.seed
	_streams.clear()
	for key: String in d.states:
		rng(key).state = d.states[key]
