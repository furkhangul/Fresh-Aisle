class_name ShotTool
extends Node
## Visual check (user arg --shots=<dir>): renders a fixed set of views at chosen times and quits.
## Run windowed (not headless): godot --path . -- --autostart --shots=/abs/dir

var main: Node
var dir := ""
var _i := 0
var _wait := 0.0
var _running := false
const VIEWS := [
	# name, game minute of day, camera pos, look-at
	["01_entrance_morning", 600, Vector3(-2.4, 1.65, 3.6), Vector3(0.5, 1.2, -4.0)],
	["02_aisle", 640, Vector3(-2.3, 1.62, 1.8), Vector3(-2.3, 1.0, -4.5)],
	["03_checkout", 700, Vector3(4.6, 1.7, 4.3), Vector3(2.6, 0.9, 2.4)],
	["04_fridges", 760, Vector3(-0.4, 1.6, -2.2), Vector3(-0.3, 1.2, -4.6)],
	["05_backroom", 800, Vector3(3.0, 1.62, -6.0), Vector3(1.4, 0.4, -8.4)],
	["06_street_day", 820, Vector3(4.0, 1.7, 12.5), Vector3(-1.0, 2.0, 5.0)],
	["07_street_dusk", 1190, Vector3(4.0, 1.7, 12.5), Vector3(-1.0, 2.0, 5.0)],
	["08_street_night", 1290, Vector3(-6.0, 1.7, 11.0), Vector3(-1.0, 2.2, 5.0)],
	["09_inside_night", 1300, Vector3(5.0, 1.65, 4.0), Vector3(-3.0, 1.0, -3.0)],
	# views below let the store run first so customers are inside
	["10_customers_aisle", -1, Vector3(5.2, 1.7, 3.8), Vector3(-2.0, 0.9, -1.0)],
	["11_customers_queue", -1, Vector3(4.4, 1.6, -0.2), Vector3(1.6, 1.0, 3.6)],
	# v0.2 world: the 5th entry forces an expansion stage
	["20_east_wall_closed", 640, Vector3(2.0, 1.65, 0.0), Vector3(6.0, 1.4, 0.0), 0],
	["21_annex_opening", 640, Vector3(2.5, 1.65, 0.8), Vector3(10.0, 1.1, -1.0), 3],
	["22_annex_chilled", 640, Vector3(8.4, 1.65, 0.6), Vector3(9.0, 1.0, -2.6), 3],
	["23_lane2", 640, Vector3(6.6, 1.7, 0.9), Vector3(9.6, 0.9, 2.7), 3],
	["24_annex_street", 640, Vector3(14.0, 1.7, 12.5), Vector3(9.0, 1.8, 4.0), 3],
	["25_staff_spill", 640, Vector3(-2.6, 1.65, 4.4), Vector3(-2.6, 1.0, 0.6), 3, "staff"],
	["26_flyer_tags", 640, Vector3(-3.3, 1.5, -2.2), Vector3(-3.3, 1.1, -1.5), 3, "flyer"],
	# v4 look: shafts, probe, wet street (5th = stage, 6th = scene, 7th = weather)
	["30_shafts_morning", 570, Vector3(3.5, 1.6, -1.5), Vector3(-1.0, 1.4, 4.5), 0, "", "sunny"],
	["31_shafts_afternoon", 960, Vector3(-3.0, 1.6, -2.0), Vector3(2.0, 1.4, 4.5), 0, "", "sunny"],
	["32_street_rain_day", 820, Vector3(4.0, 1.7, 12.5), Vector3(-1.0, 1.2, 5.0), 0, "", "rain"],
	["33_street_rain_night", 1290, Vector3(-6.0, 1.7, 11.0), Vector3(-1.0, 1.2, 5.0), 0, "", "rain"],
	["34_store_rain", 700, Vector3(-2.4, 1.65, 3.6), Vector3(0.5, 1.2, 4.6), 0, "", "rain"],
	["35_street_night_dry", 1290, Vector3(-6.0, 1.7, 11.0), Vector3(-1.0, 1.2, 5.0), 0, "", "sunny"],
	["40_trolley", 640, Vector3(3.2, 1.62, -6.6), Vector3(3.2, 0.5, -5.2), 0, "post_trolley"],
	["41_backroom_tools", 640, Vector3(2.0, 1.65, -6.9), Vector3(0.4, 0.9, -8.0), 0, ""],
	["42_decor_street", 1000, Vector3(2.0, 1.7, 12.5), Vector3(0.0, 2.4, 5.0), 0, "decor"],
	["43_decor_inside", 700, Vector3(2.0, 1.65, -1.0), Vector3(-1.0, 1.2, 4.5), 0, ""],
	["44_season_winter", 700, Vector3(-2.0, 1.65, 0.5), Vector3(0.5, 2.0, 4.8), 0, "season", "sunny"],
]


func setup(p_main: Node, p_dir: String) -> ShotTool:
	main = p_main
	dir = p_dir
	if dir != "":
		DirAccess.make_dir_recursive_absolute(dir)
	return self


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS   # keep shooting while a modal pauses the tree
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--res="):   # fixed window size so contact sheets compare across runs
			var wh := a.substr(6).split("x")
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
			DisplayServer.window_set_size(Vector2i(int(wh[0]), int(wh[1])))
		elif a.begins_with("--uiscale="):
			Settings.set_v("ui_scale", float(a.substr(10)))
	main.ui.tutorial.stop()   # world views stay clean; view 25 starts it again on purpose
	if OS.get_cmdline_user_args().has("--uionly"):
		_i = VIEWS.size() + 2   # skip the world views: language QA only needs the windows
		_apply(0)
		_apply_ui(2)
		return
	_apply(0)


func _apply(i: int) -> void:
	var v: Array = VIEWS[i]
	if int(v[1]) >= 0:
		Clock.minutes = (Clock.day() - 1) * 1440 + int(v[1])
		Clock.paused = true
	elif Clock.paused:
		# reopen at 10:00 and let customers arrive for a while
		Clock.minutes = (Clock.day() - 1) * 1440 + 600
		Clock.paused = false
		Engine.time_scale = 4.0
		_wait = 22.0
		_running = true
	if v.size() > 4:
		(main.store["expansion"] as ExpansionView).force(int(v[4]))
		Engine.time_scale = 1.0
	if v.size() > 5 and String(v[5]) != "":
		_stage_scene(String(v[5]))
	if v.size() > 6:
		_force_weather(String(v[6]))
	var cam: Camera3D = main.player.camera
	main.player.input_enabled = false
	main.player.set_physics_process(false)
	main.player.global_position = Vector3(v[2].x, 0.0, v[2].z)
	cam.global_position = v[2]
	cam.look_at(v[3])
	if v.size() > 5 and String(v[5]) == "post_trolley":
		_post_trolley()
	if not _running:
		_wait = 2.5 if i == 0 else 1.2
	_running = false


func _force_weather(kind: String) -> void:
	var w: Dictionary = Weather.today().duplicate()
	w["kind"] = kind
	Weather._today = w
	Weather.weather_changed.emit(w)
	main.world_fx.wetness = 1.0 if kind == "rain" else 0.0


func _post_trolley() -> void:
	var pl: Player = main.player
	pl.rotation.y = PI
	var tools: Array = main.store["tools"]
	pl.take_tool(tools[0])
	for pid in ["milk_1l", "pasta_500", "cola_1l"]:
		var cb := CaseBox.new().setup(Inventory.create_case(pid, 6, "floor"))
		main.add_child(cb)
		cb.global_position = pl.global_position + Vector3(0, 0, -1.0)
		pl.pick_up(cb)
	pl._update_tool(1.0)
	pl.camera.rotation = Vector3(-0.5, 0, 0)


## Dress the set for a world shot: staff standing around, a spill, a flyer.
func _stage_scene(what: String) -> void:
	match what:
		"staff":
			Economy.cash_cents = 500000
			for role in ["stocker", "cleaner", "guard"]:
				Sim.staff.hire(role)
			Sim.incidents.camera = true
			main.staff_dir.sync()
			var spots := {"stocker": Vector3(-1.8, 0, 1.6), "cleaner": Vector3(-3.1, 0, 1.4), "guard": Vector3(-2.2, 0, 2.7)}
			for role: String in spots:
				var b: StaffBody = main.staff_dir.bodies[role]
				b.set_physics_process(false)
				b.global_position = spots[role]
				b.rotation.y = PI * 0.8 if role != "guard" else PI
			Sim.incidents.spawn_spill(Vector3(-3.3, 0, 2.1))
			main.incident_view._sync_spills()
		"decor":
			main.decor.store_name = "Corner Fresh"
			main.decor.sign_style = 3
			main.decor.wall = 1
			main.decor.floor_i = 3
			main.decor.poster_b = 5
			main.decor.apply()
		"season":
			main.decor.reset()
			main.season.force("winter", "Christmas")
		"flyer":
			var ids: Array = []
			for sid: String in (main.store["fixtures"]["A2"] as Fixture).slot_ids():
				var pid: String = Inventory.get_slot(sid).get("product_id", "")
				if pid != "" and pid not in ids and ids.size() < 3:
					ids.append(pid)
			var d := {}
			for id in ids:
				d[id] = 20
			Sim.promotions.publish(d)
			main.incident_view._update_flyer()
			main._refresh_fixtures()


var _await_belt := false


func _process(delta: float) -> void:
	_wait -= delta
	if _await_belt:
		var co: CheckoutCounter = main.store["checkout"]
		if co._serving != null and co._belt_items.size() >= 2 and _wait > 1.0:
			_await_belt = false
			Engine.time_scale = 1.0
			_wait = 0.6
		elif _wait <= 0.0:
			_await_belt = false
			Engine.time_scale = 1.0
		return
	if _wait > 0.0:
		return
	var img := get_viewport().get_texture().get_image()
	var path := dir.path_join("%s.png" % _shot_name(_i))
	img.save_png(path)
	print("[shot] ", path)
	_i += 1
	if _i >= VIEWS.size() + UI_SHOTS.size():
		get_tree().quit()
		return
	if _i >= VIEWS.size():
		_apply_ui(_i - VIEWS.size())
		return
	_apply(_i)


const UI_SHOTS := ["17_till", "18_till_payment", "12_phone", "13_supply_order", "14_price_editor", "15_day_report", "16_main_menu",
		"19_phone_stock", "20_phone_prices", "21_phone_staff", "22_phone_finance", "23_phone_reviews", "24_phone_news", "25_settings", "26_pause", "27_phone_promos", "28_phone_achievements",
		"29_new_game", "30_load", "31_stats", "32_stats_weekly", "33_controls", "34_settings_bottom", "35_credits", "36_game_over", "37_tutorial", "38_pause_full", "39_hud_tips"]


func _shot_name(i: int) -> String:
	return VIEWS[i][0] if i < VIEWS.size() else UI_SHOTS[i - VIEWS.size()]


## Scroll every ScrollContainer in the open windows to its end (settings: shows the lower sections).
func _scroll_all(n: Node) -> void:
	await get_tree().create_timer(0.4, true).timeout
	_scroll_rec(n)


func _scroll_rec(n: Node) -> void:
	if n is ScrollContainer:
		(n as ScrollContainer).scroll_vertical = 100000
	for c in n.get_children():
		_scroll_rec(c)


func _click_text(n: Node, text: String) -> void:
	await get_tree().create_timer(0.3, true).timeout
	_press_rec(n, TranslationServer.translate(text))


func _press_rec(n: Node, text: String) -> void:
	if n is Button and (n as Button).text == text:
		(n as Button).toggled.emit(true)
		(n as Button).button_pressed = true
	for c in n.get_children():
		_press_rec(c, text)


func _apply_ui(k: int) -> void:
	var ui: UIRoot = main.ui
	Engine.time_scale = 1.0
	ui.close_all()
	var co: CheckoutCounter = main.store["checkout"]
	if k >= 2 and co.till_active:
		co.exit_till()
	if k >= 7 and ui.in_menu:
		ui.leave_menu()
	match k:
		0:
			main.player.camera.position = Vector3(0, 1.62, 0)
			main.player.camera.rotation = Vector3.ZERO
			co.player = main.player
			co.enter_till()
			_await_belt = true
			Engine.time_scale = 3.0
			_wait = 40.0
			return
		1:
			for i in 40:
				if co._belt_items.is_empty():
					break
				co._scan(co._belt_items[0])
		2: ui.open_phone()
		3: ui.open_computer()
		4: ui.open_price_editor("pasta_500")
		5: ui.open_day_report(Economy.today())
		6: ui.show_main_menu()
		7: ui.open_phone(1)
		8: ui.open_phone(2)
		9: ui.open_phone(3)
		10: ui.open_phone(5)
		11: ui.open_phone(7)
		12: ui.open_phone(8)
		13: ui.open_settings()
		14: ui.open_pause()
		15: ui.open_phone(4)
		16: ui.open_phone(6)
		17: ui.open_new_game_for_shot()
		18: ui.open_load_for_shot()
		19: StatsScreen.open(ui, true)
		20:
			StatsScreen.open(ui, true)
			_click_text(ui, "Weekly")
		21: ControlsScreen.open(ui)
		22:
			ui.open_settings()
			_scroll_all(ui)
		23: ui.open_credits_for_shot()
		24: ui.open_game_over({"day": 23, "revenue": 4120000, "customers": 1180, "profit": -85000})
		25:
			ui.tutorial.start()
			ui.tutorial._manual_hide = false
		26: ui.open_pause()
		27:
			ui.hints.preview("first_price")
			ui.hud.preview_keys(KeyHints.rows_for_preview())
			ui.hud.toast(tr("Order placed: %s, arrives %s.") % ["$123.45", "07:00"], UIKit.GREEN)
	_wait = 1.0
