extends Node
## Session root. Each named stream advances independently and resumes at its saved state.

const SYSTEMS := ["Sim", "Clock", "Catalog", "Economy", "Market", "Inventory", "Orders",
	"Weather", "Reputation", "Population", "SaveGame"]

var seed: int
var config: Dictionary = read_data("config")
var events: Dictionary = read_data("events")
var _streams: Dictionary[String, RandomNumberGenerator] = {}


# Keep the project autoload order stable. The final autoload mounts these
# siblings once, before the first new game and before scene code runs.
var staff := preload("res://scripts/autoload/staff.gd").new()
var incidents := preload("res://scripts/autoload/incidents.gd").new()
var bank := preload("res://scripts/autoload/bank.gd").new()
var promotions := preload("res://scripts/autoload/promotions.gd").new()
var expansion := preload("res://scripts/autoload/expansion.gd").new()
var achievements := preload("res://scripts/autoload/achievements.gd").new()
var trade := preload("res://scripts/autoload/trade.gd").new()
var loyalty := preload("res://scripts/autoload/loyalty.gd").new()
var pickups := preload("res://scripts/autoload/pickups.gd").new()
var stats := preload("res://scripts/autoload/stats.gd").new()
var services: Dictionary = {
	"Staff": staff, "Incidents": incidents, "Bank": bank,
	"Promotions": promotions, "Expansion": expansion, "Achievements": achievements,
	"Trade": trade, "Loyalty": loyalty, "Pickups": pickups, "Stats": stats
}


func mount_services() -> void:
	for key: String in services:
		var service: Node = services[key]
		service.name = "Loan" if key == "Bank" else key
		# Root is still entering the tree. Initialize synchronously here, then
		# expose the same instance to optional /root/* scene adapters.
		add_child(service)
		service.reparent.call_deferred(get_tree().root)
	promotions.flyer_published.connect(Population.on_flyer_published)


func read_data(file: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string("res://data/%s.json" % file))


var difficulty := "normal"
var sandbox := false
var store_name := "Fresh Aisle"
var start_cash_cents := 500000
var _pending_options := {}


func configure_new_game(options: Dictionary) -> void:
	_pending_options = options.duplicate()


func new_game(seed: int = 0, options: Dictionary = {}) -> void:
	var settings := _pending_options if options.is_empty() else options
	_pending_options = {}
	difficulty = settings.get("difficulty", "normal")
	sandbox = settings.get("sandbox", false)
	store_name = settings.get("store_name", "Fresh Aisle")
	start_cash_cents = settings.get("start_cash_cents", config.economy.start_cash)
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
	for service: Node in services.values():
		service.reset_new_game()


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
