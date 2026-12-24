extends "res://tests/test_case.gd"
## First-time tips: queueing, one card at a time, blocking, persistence, signal triggers, key hint rows.

var _saved_tips: Variant
var _saved_seen: Variant


func _begin() -> Hints:
	Settings._loaded = true   # do not load the player's file: that would also switch the language
	_saved_tips = Settings.get_v("tips", true)
	_saved_seen = Settings.get_v("tips_seen", [])
	Settings.set_quiet("tips", true)
	Settings.set_quiet("tips_seen", [])
	var h := Hints.new()
	h.persist = false
	(Engine.get_main_loop() as SceneTree).root.add_child(h)
	return h


func _end(h: Hints) -> void:
	h.free()
	Settings.set_quiet("tips", _saved_tips)
	Settings.set_quiet("tips_seen", _saved_seen)


func test_catalog_is_complete() -> void:
	var cat := Hints.catalog()
	assert_true(cat.size() >= 20, "about 20 tips")
	var seen := {}
	for e in cat:
		assert_true(not seen.has(e["id"]), "unique id " + str(e["id"]))
		seen[e["id"]] = true
		assert_true(str(e["text"]).length() > 20 and str(e["text"]).length() < 200, "short text for " + str(e["id"]))
		assert_true(str(e["icon"]) != "", "icon name for " + str(e["id"]))
	assert_eq(Hints.ids().size(), cat.size())


func test_one_card_at_a_time_and_queue() -> void:
	var h := _begin()
	h.trigger("first_order")
	h.trigger("first_order")
	h.trigger("first_price")
	assert_eq(h.queue.size(), 2, "duplicates are not queued twice")
	h.pump(0.1)
	assert_eq(h.current, "first_order")
	h.pump(0.1)
	assert_eq(h.current, "first_order", "second tip waits")
	assert_eq(h.queue.size(), 1)
	h.dismiss()
	h.pump(0.1)
	assert_eq(h.current, "", "short gap between cards")
	h.pump(Hints.MIN_GAP)
	assert_eq(h.current, "first_price")
	_end(h)


func test_auto_hide_and_seen_once() -> void:
	var h := _begin()
	h.trigger("first_sale")
	h.pump(0.1)
	assert_eq(h.current, "first_sale")
	h.pump(30.0)
	assert_eq(h.current, "", "card hides itself")
	assert_true(h.is_seen("first_sale"))
	h.trigger("first_sale")
	assert_eq(h.queue.size(), 0, "never shown twice")
	_end(h)


func test_blocked_while_window_open() -> void:
	var h := _begin()
	h.force_blocked = true
	h.trigger("first_loan")
	h.pump(5.0)
	assert_eq(h.current, "", "nothing while a window is open")
	assert_eq(h.queue.size(), 1)
	h.force_blocked = false
	h.pump(0.1)
	assert_eq(h.current, "first_loan")
	h.force_blocked = true
	h.pump(30.0)
	assert_eq(h.current, "first_loan", "an open window pauses the timer")
	_end(h)


func test_tips_off_and_replay() -> void:
	var h := _begin()
	Settings.set_quiet("tips", false)
	h.trigger("first_hire")
	assert_eq(h.queue.size(), 0, "off means off")
	Settings.set_quiet("tips", true)
	h.trigger("first_hire")
	h.pump(0.1)
	assert_true(h.is_seen("first_hire"))
	h.dismiss()
	h.replay_all()
	assert_eq(h.seen_count(), 0)
	h.trigger("first_hire")
	assert_eq(h.queue.size(), 1, "replayed tip can show again")
	_end(h)


func test_seen_is_loaded_from_settings() -> void:
	var h := _begin()
	Settings.set_quiet("tips_seen", ["first_rain", "first_loan"])
	h._load_seen()
	assert_true(h.is_seen("first_rain") and h.is_seen("first_loan") and not h.is_seen("first_sale"))
	h.trigger("first_rain")
	assert_eq(h.queue.size(), 0)
	_end(h)


func test_game_signals_trigger_tips() -> void:
	var h := _begin()
	var placed := Orders.place_order([{"product_id": Catalog.all_ids()[0], "cases": 1}], false)
	assert_true(placed.ok, "order goes through")
	Economy.cash_changed.emit(100, 100, "sales")
	Economy.level_up.emit(2)
	Weather.weather_changed.emit({"kind": "sunny"})
	Weather.weather_changed.emit({"kind": "rain"})
	Sim.staff.staff_changed.emit("cashier", true)
	Sim.staff.staff_changed.emit("cashier", false)
	Sim.bank.loan_changed.emit(0)
	Sim.incidents.spill_spawned.emit(1, Vector3.ZERO)
	var q := h.queue.duplicate()
	for id: String in ["first_order", "first_sale", "first_level", "first_rain", "first_hire", "first_spill"]:
		assert_true(q.has(id), "queued " + id)
	assert_true(not q.has("first_loan"), "a repaid loan is not a first loan")
	assert_eq(q.size(), 6)
	_end(h)


func test_key_hint_rows() -> void:
	InputSetup.setup()
	var p := Player.new()
	var idle := KeyHints.rows(p, false)
	assert_true(idle.size() >= 1 and idle[0][1] == "Phone", "idle shows the phone")
	var till := KeyHints.rows(p, true)
	assert_eq(till[0][1], "Scan item")
	assert_eq(KeyHints.key("interact"), "E")
	assert_eq(KeyHints.key("pause"), "Esc")
	assert_eq(KeyHints.rows(null, false), [])
	p.free()
