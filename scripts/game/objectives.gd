class_name Objectives
extends Node
## First-day checklist shown top-right on the HUD. Every tick comes from a real game event
## (Inventory/Orders/Clock/Economy signals or the price editor), never from a timer.
## Also the level-progress helper shared by the HUD and the phone.

signal changed

const SERVE_GOAL := 3
const STEPS := [
	["stock", "Stock a shelf from a case"],
	["price", "Check a price tag  [E]"],
	["serve", "Serve customers at the till"],
	["order", "Order stock on the computer"],
	["sleep", "Sleep from your phone  [Tab]"],
]
## Same texts through tr() so the extractor sees them; STEPS keeps them as keys.
func _step_texts() -> Array[String]:
	return [tr("Stock a shelf from a case"), tr("Check a price tag  [E]"), tr("Serve customers at the till"),
		tr("Order stock on the computer"), tr("Sleep from your phone  [Tab]")]


var ui: UIRoot
var active := false
var done := {}
var served := 0
var _seen_customers := 0
var _carried := {}          # case_id -> units while carried
var _load_frame := -1     # process frame of the last from_save()


func setup(p_ui: UIRoot) -> Objectives:
	ui = p_ui
	return self


func _ready() -> void:
	SaveGame.register_provider("objectives", self)
	Inventory.case_changed.connect(_on_case_changed)
	Inventory.case_removed.connect(func(id: String) -> void: _carried.erase(id))
	Inventory.price_changed.connect(func(_id: String, _c: int) -> void: tick("price"))
	Orders.order_placed.connect(func(_o: Dictionary) -> void: tick("order"))
	Clock.day_started.connect(func(_d: int) -> void:
		if Clock.sleeping:
			tick("sleep"))
	Clock.minute_tick.connect(func(_m: int) -> void: _count_customers())
	Economy.cash_changed.connect(func(_c: int, _d: int, reason: String) -> void:
		if reason == "sales":
			_count_customers())
	if ui:
		ui.price_editor_opened.connect(func(_pid: String) -> void: tick("price"))
		# Continue: a save without this provider (older saves) means no checklist. Checked at the
		# end of the frame so it does not depend on the order main.gd connected its own handler.
		ui.continue_requested.connect(func() -> void:
			_after_continue.call_deferred())
	_publish()


func _after_continue() -> void:
	if _load_frame != Engine.get_process_frames():
		stop()


## New store: show the checklist from scratch.
func start() -> void:
	active = true
	done.clear()
	served = 0
	_seen_customers = int(Economy.today().get("customers", 0))
	_carried.clear()
	_publish()


func stop() -> void:
	active = false
	_publish()


func is_done(id: String) -> bool:
	return done.has(id)


func tick(id: String) -> void:
	if not active or done.has(id):
		return
	done[id] = true
	Sfx.play("ui_click", Vector3.INF, -6.0, 0.0)
	if done.size() >= STEPS.size():
		active = false
		if ui:
			ui.hud.toast(tr("First-day checklist complete. The store is yours!"), UIKit.GREEN, 5.0)
	_publish()


func _on_case_changed(id: String) -> void:
	var c := Inventory.get_case(id)
	if c.get("location", "") != "carried":
		_carried.erase(id)
		return
	var n: int = (c.get("units", []) as Array).size()
	if _carried.has(id) and n < int(_carried[id]):
		tick("stock")
	_carried[id] = n


func _count_customers() -> void:
	var now := int(Economy.today().get("customers", 0))
	if now > _seen_customers:
		served += now - _seen_customers
		if active and not done.has("serve"):
			if served >= SERVE_GOAL:
				tick("serve")
			else:
				_publish()
	_seen_customers = now     # the ledger restarts each day


func _publish() -> void:
	if ui and ui.hud:
		ui.hud.set_objectives(rows() if active else [])
	changed.emit()


## [{text, done}] for the HUD.
func rows() -> Array:
	var out := []
	for s: Array in STEPS:
		var t: String = tr(s[1])
		if s[0] == "serve":
			t += "  %d/%d" % [mini(served, SERVE_GOAL), SERVE_GOAL]
		out.append({"text": t, "done": done.has(s[0])})
	return out


func to_save() -> Dictionary:
	return {"active": active, "done": done.keys(), "served": served}


func from_save(d: Dictionary) -> void:
	_load_frame = Engine.get_process_frames()
	active = bool(d.get("active", false))
	done.clear()
	for k: Variant in d.get("done", []):
		done[str(k)] = true
	served = int(d.get("served", 0))
	_seen_customers = int(Economy.today().get("customers", 0))
	_carried.clear()
	_publish()


# ---------------- level progress (HUD + phone) ----------------
## {level, max, to_go, frac, unlocks} toward the next store level.
static func level_progress() -> Dictionary:
	var lv := Economy.store_level
	var table: Array = Sim.config.get("economy", {}).get("level_revenue", [])
	if lv < 1 or lv >= table.size():
		return {"level": lv, "max": true, "to_go": 0, "frac": 1.0, "unlocks": ""}
	var need := int(table[lv])
	var prev := int(table[lv - 1])
	var frac := clampf(float(Economy.xp - prev) / maxf(1.0, float(need - prev)), 0.0, 1.0)
	return {"level": lv, "max": false, "to_go": maxi(0, need - Economy.xp), "frac": frac,
		"unlocks": departments_at(lv + 1)}


## Departments whose first products unlock at exactly this level ("Dairy & fridge").
static func departments_at(level: int) -> String:
	var old := {}
	var fresh := PackedStringArray()
	for id in Catalog.all_ids():
		var p := Catalog.get_product(id)
		if int(p.get("licence", 1)) < level:
			old[p.get("category", "")] = true
	for id in Catalog.all_ids():
		var p := Catalog.get_product(id)
		var cat: String = p.get("category", "")
		if int(p.get("licence", 1)) == level and not old.has(cat):
			var n: String = UIStrings.category(cat)
			if not fresh.has(n):
				fresh.append(n)
	if fresh.is_empty():
		for id in Catalog.all_ids():
			if int(Catalog.get_product(id).get("licence", 1)) == level:
				return TranslationServer.translate("new products")
	return TranslationServer.translate(" & ").join(fresh)


## "Level 1 → 2: $2,500 to go · unlocks Dairy & fridge"
static func level_text() -> String:
	var lp := level_progress()
	if lp["max"]:
		return TranslationServer.translate("Level %d · top level reached") % int(lp["level"])
	var t := TranslationServer.translate("Level %d → %d: %s to go") % [int(lp["level"]), int(lp["level"]) + 1, UIKit.dollars(int(lp["to_go"]))]
	if str(lp["unlocks"]) != "":
		t += TranslationServer.translate(" · unlocks %s") % str(lp["unlocks"])
	return t


func _notification(what: int) -> void:
	if what == NOTIFICATION_TRANSLATION_CHANGED and ui and ui.hud:
		_publish()
