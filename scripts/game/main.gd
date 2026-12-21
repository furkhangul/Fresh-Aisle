extends Node3D
## Entry point: builds the world once, shows the main menu over a slow exterior fly-by,
## starts/loads games, and wires scene objects to the simulation and UI.

var store: Dictionary
var ui: UIRoot
var player: Player
var director: CustomerDirector
var staff_dir: StaffDirector
var incident_view: IncidentView
var state: StoreState
var day_night: DayNight
var world_fx: WorldFx
var decor: StoreDecor
var season: SeasonDressing
var photo: PhotoMode
var sfx: Sfx
var menu_cam: Camera3D
var _menu_t := 0.0
var _tut := 0          # 0 = off; 1..5 first-day hints
var objectives: Objectives


func _ready() -> void:
	InputSetup.setup()
	var args := Array(OS.get_cmdline_user_args())
	if args.has("--autostart") or args.has("--bot") or args.has("--itest") or args.has("--wtest") or args.any(func(a: String) -> bool: return a.begins_with("--shots") or a.begins_with("--perf") or a.begins_with("--cine")):
		UIRoot.slot = 9
	sfx = Sfx.new()
	sfx.name = "Sfx"
	add_child(sfx)
	store = StoreBuilder.new().build(self)
	day_night = DayNight.new().setup(store)
	day_night.name = "DayNight"
	add_child(day_night)
	world_fx = WorldFx.new().setup(day_night)
	world_fx.name = "WorldFx"
	add_child(world_fx)
	director = CustomerDirector.new().setup(store)
	director.name = "Customers"
	add_child(director)
	staff_dir = StaffDirector.new().setup(store)
	add_child(staff_dir)
	incident_view = IncidentView.new().setup(store, director, staff_dir)
	add_child(incident_view)
	incident_view.message.connect(func(t: String) -> void: ui.hud.toast(t, UIKit.GOLD, 5.0))
	state = StoreState.new()
	state.name = "StoreState"
	add_child(state)
	state.setup(store)
	store["state"] = state
	player = Player.new()
	player.name = "Player"
	add_child(player)
	player.global_position = store["player_start"]
	state.player = player
	Settings.player = player
	menu_cam = Camera3D.new()
	menu_cam.fov = 55
	add_child(menu_cam)
	decor = StoreDecor.new().setup(store)
	add_child(decor)
	season = SeasonDressing.new().setup()
	add_child(season)
	ui = UIRoot.new()
	add_child(ui)
	photo = PhotoMode.new().setup(self)
	add_child(photo)
	ui.bind_player(player)
	objectives = Objectives.new().setup(ui)
	add_child(objectives)
	ui.new_game_requested.connect(_new_game)
	ui.continue_requested.connect(_continue)
	ui.quit_to_menu_requested.connect(_to_menu)
	var co: CheckoutCounter = store["checkout"]
	co.till_mode_changed.connect(ui.set_till_mode)
	ui.till_exit_requested.connect(co.exit_till)
	co.payment_requested.connect(func(total: int, cash: bool, given: int) -> void: ui.open_payment(co, total, cash, given))
	(store["computer"] as Interactable).used.connect(func(_p: Node) -> void: ui.open_computer())
	(store["trash"] as Interactable).used.connect(_on_trash)
	(store["decor_board"] as Interactable).used.connect(func(_p: Node) -> void: DecorPanel.new().open(ui, decor))
	Clock.store_opened.connect(_on_open)
	Clock.store_closed.connect(_on_close)
	Clock.hour_changed.connect(func(_h: int) -> void: _street_ambience())
	Economy.level_up.connect(func(_l: int) -> void: _update_lock_labels())
	(store["expansion"] as ExpansionView).stage_changed.connect(func(_s: int) -> void:
		Sfx.play("extension_construction", Vector3(9.0, 1.5, 0.0))
		_update_lock_labels()
		_refresh_fixtures())
	Sim.new_game(1)
	_register_fixtures()
	Settings.load_all()
	if OS.get_cmdline_user_args().has("--autostart"):
		_new_game()
		if OS.get_cmdline_user_args().has("--bot"):
			add_child(DebugBot.new().setup(self, co))
		if OS.get_cmdline_user_args().has("--wtest"):
			add_child(WorldTest.new().setup(self))
		if OS.get_cmdline_user_args().has("--itest"):
			add_child(InteractionTest.new().setup(self))
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--cine="):
				add_child(CineTool.new().setup(self, a.substr(7)))
			if a.begins_with("--perf="):
				var qi := -1
				for b in OS.get_cmdline_user_args():
					if b.begins_with("--quality="):
						qi = int(b.substr(10))
				add_child(PerfTool.new().setup(self, a.substr(7), qi))
			if a.begins_with("--shots="):
				add_child(ShotTool.new().setup(self, a.substr(8)))
	else:
		_to_menu()


func _register_fixtures() -> void:
	(store["expansion"] as ExpansionView).sync()
	for f: Fixture in store["fixtures"].values():
		f.register_slots()


func _refresh_fixtures() -> void:
	for f: Fixture in store["fixtures"].values():
		f.refresh_all()


# ---------------- menu ----------------
func _to_menu() -> void:
	director.clear_all()
	if Sfx.inst:
		Sfx.inst.stop_radio()
	Sfx.stop_all_ambience()
	Clock.minutes = 18 * 60 + 40          # golden hour for the fly-by
	menu_cam.current = true
	ui.show_main_menu()


func _process(delta: float) -> void:
	if ui.in_menu:
		_menu_t += delta * 0.05
		var a := sin(_menu_t) * 0.45
		menu_cam.global_position = Vector3(sin(a) * 11.0 - 1.0, 2.2 + sin(_menu_t * 0.7) * 0.3, 15.5 + cos(a) * 1.5)
		menu_cam.look_at(Vector3(-1.0, 2.0, 4.0))
	elif _tut > 0:
		_tutorial()


func _enter_game() -> void:
	ui.leave_menu()
	player.camera.current = true
	_ambience()
	if Clock.is_open() and Sfx.inst:
		Sfx.inst.start_radio(store["radio"])


## Forget everything about the current shift: shoppers, the checkout queue/belt and till mode.
func _reset_session() -> void:
	var co: CheckoutCounter = store["checkout"]
	co.exit_till()
	director.clear_all()
	for lane: CheckoutCounter in (store["expansion"] as ExpansionView).all_lanes():
		lane._clear_belt()
		lane.queue.clear()
		lane._serving = null
		lane._paying = false
		lane._total = 0
		lane._set_display(tr("WELCOME"))
	ui.close_all()
	_drop_carried()


func _new_game() -> void:
	_reset_session()
	Sim.new_game(0)
	_register_fixtures()
	state.reset_new_game()
	decor.reset()
	season.refresh()
	state.sync_cases()
	_starter_stock()
	_refresh_fixtures()
	_update_lock_labels()
	player.global_position = store["player_start"]
	player.rotation.y = 0.0
	_enter_game()
	ui.hud.toast(tr("Welcome to Fresh Aisle! You have %s and a half-empty store. Doors open at 08:00.") % Money.fmt(Economy.cash_cents), UIKit.GREEN, 7.0)
	_hint(tr("Your first cases are on the pallet ahead on your left, by the racks. Look at one and press [E] to pick it up."))
	_tut = 1
	objectives.start()
	SaveGame.save_game(UIRoot.slot)


func _continue() -> void:
	_reset_session()
	Sim.new_game(1)
	_register_fixtures()
	decor.reset()
	if not SaveGame.load_game(UIRoot.slot):
		# Never overwrite a save we could not read: stay in the menu and say so.
		Sim.new_game(1)
		_register_fixtures()
		_to_menu()
		ui.hud.toast(tr("The save file could not be read, so it was left untouched. Start a new store or try again."), UIKit.RED, 8.0)
		return
	(store["expansion"] as ExpansionView).sync()
	state.sync_cases()
	decor.apply()
	season.refresh()
	_refresh_fixtures()
	_update_lock_labels()
	_tut = 0
	_enter_game()


## Fixtures whose products are still locked show a card instead of looking broken.
func _update_lock_labels() -> void:
	var min_level := {}
	for id in Catalog.all_ids():
		var p := Catalog.get_product(id)
		min_level[p.shelf_type] = mini(int(min_level.get(p.shelf_type, 99)), int(p.licence))
	for f: Fixture in store["fixtures"].values():
		var need: int = min_level.get(f.def["shelf_type"], 1)
		var lab := f.get_node_or_null("LockCard") as Label3D
		if need <= Economy.store_level:
			if lab:
				lab.queue_free()
			continue
		if lab == null:
			lab = Label3D.new()
			lab.name = "LockCard"
			lab.font_size = 42
			lab.pixel_size = 0.0035
			lab.outline_size = 12
			lab.modulate = Color(1, 0.95, 0.85)
			lab.outline_modulate = Color(0.12, 0.3, 0.24)
			lab.position = Vector3(0, f.def["size"].y + 0.25, 0.1)
			lab.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
			f.add_child(lab)
		lab.text = tr("Coming soon\nunlocks at store level %d") % need


func _drop_carried() -> void:
	for c: CaseBox in player.cart:
		if is_instance_valid(c) and c != player.carried:
			c.queue_free()
	player.cart.clear()
	player.has_gun = false
	player.tool = null
	for t: CarryTool in store.get("tools", []):
		t.park()
		t.model.visible = true
	if player.carried:
		player.carried.queue_free()
		player.carried = null


## Partly stocked shelves and a few cases on the pallet so day 1 is playable at once.
func _starter_stock() -> void:
	var by_type := {}
	for id in Catalog.all_ids():
		if Catalog.is_unlocked(id):
			var st: String = Catalog.get_product(id).shelf_type
			if not by_type.has(st):
				by_type[st] = []
			by_type[st].append(id)
	for st: String in by_type:
		(by_type[st] as Array).sort()
	var used := {}
	var rng := RandomNumberGenerator.new()
	rng.seed = Sim.seed
	for f: Fixture in store["fixtures"].values():
		var st: String = f.def["shelf_type"]
		var cat: String = f.get_meta("category", "")
		var all_of_type: Array = by_type.get(st, [])
		if all_of_type.is_empty():
			continue
		var pool: Array = all_of_type.filter(func(id: String) -> bool: return Catalog.get_product(id).category == cat)
		if pool.is_empty():
			pool = all_of_type
		for sid in f.slot_ids():
			if rng.randf() < 0.3:
				continue
			var key := st + cat
			var pid: String = pool[int(used.get(key, 0)) % pool.size()]
			used[key] = int(used.get(key, 0)) + 1
			var cap := Inventory.slot_capacity(sid, pid)
			if cap <= 0:
				continue
			var cid := Inventory.create_case(pid, maxi(1, int(cap * rng.randf_range(0.4, 0.8))), "backroom")
			Inventory.place_from_case(sid, cid, 999)
			Inventory.remove_case(cid)
	var i := 0
	for pid: String in ["water_1_5l", "milk_1l", "pasta_500", "cola_1l", "toilet_paper", "cereal_flakes"]:
		if Catalog.get_product(pid).is_empty() or not Catalog.is_unlocked(pid):
			continue
		var cid := Inventory.create_case(pid, int(Catalog.get_product(pid).case_units), "dock")
		state.spawn_case(cid, state.dock_slot(i), rng.randf_range(-0.05, 0.05))
		i += 1


# ---------------- world events ----------------
func _on_open() -> void:
	if Sfx.inst and not Clock.sleeping:
		Sfx.inst.start_radio(store["radio"])


func _on_close() -> void:
	if Sfx.inst:
		Sfx.inst.stop_radio()


func _on_trash(p: Node) -> void:
	var pl := p as Player
	if pl.carried == null:
		ui.hud.toast(tr("Bring an empty case here to throw it away."), UIKit.GOLD, 3.0)
		return
	if pl.carried.units_left() > 0:
		ui.hud.toast(tr("That case still holds %d items. Put them on a shelf first.") % pl.carried.units_left(), UIKit.GOLD, 3.5)
		return
	pl.discard_carried()


func _ambience() -> void:
	Sfx.ambience("fluorescent_hum_loop", -26.0, Vector3(0, 3.0, 0))
	Sfx.ambience("fridge_hum_loop", -18.0, Vector3(-0.3, 1.0, -4.5))
	Sfx.ambience("store_hvac_loop", -28.0)
	Sfx.ambience("backroom_loop", -20.0, Vector3(3.0, 1.5, -7.0))
	_street_ambience()


func _street_ambience() -> void:
	var night := Clock.hour() >= 21 or Clock.hour() < 6
	Sfx.ambience("street_day_loop", -80.0 if night else -16.0, Vector3(-2.4, 1.5, 8.0))
	Sfx.ambience("street_night_loop", -16.0 if night else -80.0, Vector3(-2.4, 1.5, 8.0))


# ---------------- first-day hints ----------------
func _hint(t: String) -> void:
	ui.hud.toast(t, UIKit.GOLD, 9.0)


func _tutorial() -> void:
	match _tut:
		1:
			if player.carried:
				_tut = 2
				_hint(tr("Walk to a matching shelf and hold [E] to stock it. Right-click takes items back into the case."))
		2:
			if player.carried and player.carried.units_left() == 0:
				_tut = 3
				_hint(tr("Case empty! Throw it in the bin by the back-room door. Tip: look at a price tag and press [E] to change prices."))
		3:
			if Clock.is_open():
				_tut = 4
				_hint(tr("We're open. When customers queue, stand behind the till and press [E] to serve them."))
		4:
			if int(Economy.today().get("customers", 0)) >= 1:
				_tut = 5
				_hint(tr("First sale! Order stock on the back-office computer before midnight; it arrives at 07:00."))
		5:
			_tut = 0
