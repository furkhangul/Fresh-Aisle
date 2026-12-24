extends Node
## Session root. Each named stream advances independently and resumes at its saved state.

const SYSTEMS := ["Sim", "Clock", "Catalog", "Economy", "Market", "Inventory", "Orders",
	"Weather", "Reputation", "Population", "SaveGame"]

const DEFAULT_STORE_NAME := "Fresh Aisle"
const MAX_START_CASH := 100_000_000
const MODES := {
	"relaxed": {"rent": 0.75, "cash": 750_000},
	"normal": {"rent": 1.0},
	"hard": {"rent": 1.25, "cash": 350_000}
}

var difficulty := "normal"
var sandbox := false
var store_name := DEFAULT_STORE_NAME
var start_cash_cents: int
var _pending_options := {}
var _playtime_seconds := 0.0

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
var highlights := preload("res://scripts/autoload/highlights.gd").new()
var wishes := preload("res://scripts/autoload/wishes.gd").new()
var services: Dictionary = {
	"Staff": staff, "Incidents": incidents, "Bank": bank,
	"Promotions": promotions, "Expansion": expansion, "Achievements": achievements,
	"Trade": trade, "Loyalty": loyalty, "Pickups": pickups, "Stats": stats,
	"Highlights": highlights, "Wishes": wishes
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


func _process(delta: float) -> void:
	# Sleep, manual advances and the clock speed setting must not inflate playtime.
	if not Clock.paused and not stats.bankrupt:
		_playtime_seconds += delta


func bill_multiplier() -> float:
	return MODES[difficulty].rent


func configure_new_game(options: Dictionary) -> void:
	_pending_options = options.duplicate()


func _set_options(options: Dictionary) -> void:
	var mode: Variant = options.get("difficulty")
	difficulty = mode if mode is String and MODES.has(mode) else "normal"
	sandbox = options.get("sandbox") is bool and options.sandbox
	store_name = options.store_name.strip_edges() if options.get("store_name") is String else ""
	if store_name.is_empty():
		store_name = DEFAULT_STORE_NAME
	start_cash_cents = MODES[difficulty].get("cash", config.economy.start_cash)
	if sandbox and options.get("start_cash_cents") is int:
		start_cash_cents = clampi(options.start_cash_cents, 0, MAX_START_CASH)
	_pending_options = {}


func new_game(seed: int = 0, options: Dictionary = {}) -> void:
	_set_options(_pending_options if options.is_empty() else options)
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
	_playtime_seconds = 0.0
	_streams.clear()
	for service: Node in services.values():
		service.reset_new_game()


func to_save() -> Dictionary:
	var states := {}
	for key: String in _streams:
		states[key] = _streams[key].state
	return {"seed": seed, "states": states, "options": {
		"difficulty": difficulty, "sandbox": sandbox, "store_name": store_name,
		"start_cash_cents": start_cash_cents, "playtime_seconds": _playtime_seconds}}


func validate_options(d: Dictionary) -> bool:
	if not d.has("options"):
		return true  # Existing v1 saves predate the New Game screen.
	var o: Variant = d.options
	# Playtime is fractional in the save and converted to signed integer seconds in the picker.
	return o is Dictionary and o.get("difficulty") is String and MODES.has(o.difficulty) \
		and o.get("sandbox") is bool and o.get("store_name") is String and not o.store_name.strip_edges().is_empty() \
		and o.get("start_cash_cents") is int and o.start_cash_cents >= 0 and o.start_cash_cents <= MAX_START_CASH \
		and o.get("playtime_seconds") is float and is_finite(o.playtime_seconds) \
		and o.playtime_seconds >= 0.0 and o.playtime_seconds < float(0x7fff_ffff_ffff_ffff)


func from_save(d: Dictionary) -> void:
	seed = d.seed
	var options: Dictionary = d.get("options", {})
	_set_options(options)
	_playtime_seconds = options.get("playtime_seconds", 0.0)
	_streams.clear()
	for key: String in d.states:
		rng(key).state = d.states[key]


## Latest day after closing. See Highlights.daily_highlights for settlement and ties.
func daily_highlights() -> Dictionary:
	return highlights.daily_highlights()
