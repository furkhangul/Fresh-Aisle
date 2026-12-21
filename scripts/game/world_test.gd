class_name WorldTest
extends Node
## End-to-end check of the v0.2 world: expansion stages, second lane, staff bodies, spills, shoplifting hooks.
## Run: godot --headless --path . -- --autostart --wtest     (prints PASS/FAIL lines, quits with the failure count)

var main: Node
var fails := 0
var checks := 0


func setup(p_main: Node) -> WorldTest:
	main = p_main
	return self


func _ready() -> void:
	_run.call_deferred()


func _ok(cond: bool, what: String) -> void:
	checks += 1
	print("[wtest] ", "PASS " if cond else "FAIL ", what)
	if not cond:
		fails += 1


func _wait(seconds: float) -> void:
	await get_tree().create_timer(seconds, true, true).timeout


func _reachable(from: Vector3, to: Vector3) -> bool:
	var map: RID = main.store["nav"].get_world_3d().navigation_map
	var path := NavigationServer3D.map_get_path(map, from, to, true)
	return path.size() >= 2 and Vector3(path[path.size() - 1]).distance_to(to) < 0.8


func _run() -> void:
	await _wait(0.5)
	Clock.paused = false
	Engine.time_scale = 4.0
	var store: Dictionary = main.store
	var view: ExpansionView = store["expansion"]
	# --- expansion stages
	_ok(view.stage == 0 and (store["checkouts"] as Array).size() == 1, "stage 0: one lane, wall closed")
	var base_fixtures := (store["fixtures"] as Dictionary).size()
	view.force(3)
	await _wait(0.3)
	_ok((store["checkouts"] as Array).size() == 2, "stage 3: two lanes")
	_ok((store["fixtures"] as Dictionary).size() == base_fixtures + 8, "stage 3: 8 new fixtures registered (%d)" % (store["fixtures"] as Dictionary).size())
	var slots := 0
	for n: String in ["N1", "N2", "N3", "N4"]:
		slots += (store["fixtures"][n] as Fixture).slot_ids().size()
	_ok(slots == 64, "wall shelves add 64 slots (%d)" % slots)
	var cold := (store["fixtures"]["M1"] as Fixture).slot_ids().size() + (store["fixtures"]["D1"] as Fixture).slot_ids().size()
	_ok(cold == 15, "meat + deli add 15 fridge slots (%d)" % cold)
	var caps := (store["fixtures"]["NE1"] as Fixture).slot_ids().size() + (store["fixtures"]["NE2"] as Fixture).slot_ids().size()
	_ok(caps == 12, "end caps add 12 slots (%d)" % caps)
	var lane2: CheckoutCounter = view.lane2()
	_ok(_reachable(store["entry"], lane2.unload_point()), "lane 2 is reachable from the entrance")
	var bad := 0
	for f: Fixture in (store["fixtures"] as Dictionary).values():
		var sid: String = f.slot_ids()[0]
		if not _reachable(store["entry"], f.approach_point(sid)):
			bad += 1
			print("[wtest] unreachable: ", f.fixture_name)
	_ok(bad == 0, "every fixture is reachable from the entrance")
	# lane choice: an unstaffed second lane is not used, a staffed shorter one is
	var c := Customer.new()
	c.store = store
	var at := Vector3(5, 0, 1)
	_ok(c._pick_lane(at) == store["checkout"], "unstaffed lane 2 is ignored")
	lane2.set_cashier(true)
	_ok(c._pick_lane(at) == lane2, "staffed lane 2 is chosen when lane 1 is unstaffed")
	var dummies: Array = []
	for i in 3:
		var d := Node.new()
		dummies.append(d)
		(store["checkout"] as CheckoutCounter).queue.append(d)
	(store["checkout"] as CheckoutCounter).set_cashier(true)
	_ok(c._pick_lane(at) == lane2, "the shorter lane wins")
	(store["checkout"] as CheckoutCounter).queue.clear()
	(store["checkout"] as CheckoutCounter).set_cashier(false)
	lane2.set_cashier(false)
	c.free()
	for d: Node in dummies:
		d.free()
	view.force(0)
	await _wait(0.3)
	_ok((store["checkouts"] as Array).size() == 1 and (store["fixtures"] as Dictionary).size() == base_fixtures, "stage 0 again: annex off")
	view.force(-1)

	# --- staff bodies
	Economy.cash_cents = 500000
	for role in ["stocker", "cleaner", "guard"]:
		_ok(Sim.staff.hire(role), "hired %s" % role)
	await _wait(1.0)
	_ok(get_tree().get_nodes_in_group("staff_bodies").size() == 3, "three staff bodies exist")
	# stocker: a case with no facing yet goes into an empty compatible slot
	var pid := ""
	for id in Catalog.all_ids():
		if not Catalog.is_unlocked(id):
			continue
		for sid in Inventory.slots_with(id):
			if (Inventory.get_slot(sid).units as Array).size() < Inventory.slot_capacity(sid, id):
				pid = id
				break
		if pid != "":
			break
	_ok(pid != "", "found a product without a facing")
	if pid != "":
		var cid := Inventory.create_case(pid, int(Catalog.get_product(pid).case_units), "dock")
		main.state.place_on_dock(cid)
		_ok(not Sim.staff.next_restock().is_empty(), "restock job exists for the new case")
		var sb: StaffBody = main.staff_dir.bodies.get("stocker")
		var before := Inventory.units_on_shelves(pid)
		var t := 0.0
		while t < 90.0 and Inventory.units_on_shelves(pid) <= before:
			await _wait(1.0)
			t += 1.0
		_ok(Inventory.units_on_shelves(pid) > before, "stocker walked the case to a shelf (%d s real)" % int(t))
		_ok(Inventory.get_case(cid).is_empty() or (Inventory.get_case(cid).units as Array).size() > 0, "case is accounted for")
	# cleaner: a spill gets mopped by the body
	var sid_ := Sim.incidents.spawn_spill(Vector3(-2.0, 0, 2.0))
	await _wait(1.0)
	_ok(main.incident_view._spills.has(sid_), "spill prop appears")
	var t2 := 0.0
	while t2 < 60.0 and not Sim.incidents.spills().is_empty():
		await _wait(1.0)
		var dbg: StaffBody = main.staff_dir.bodies.get("cleaner")
		if int(t2) % 3 == 0:
			print("[wtest] .. cleaner st=%d pos=%s tgt=%s fin=%s" % [dbg.state, dbg.global_position, dbg._agent.target_position, dbg._agent.is_navigation_finished()])
		t2 += 1.0
	var cl: StaffBody = main.staff_dir.bodies.get("cleaner")
	print("[wtest] cleaner state=%d pos=%s nav_done=%s" % [cl.state, cl.global_position, cl._agent.is_navigation_finished()])
	_ok(Sim.incidents.spills().is_empty(), "cleaner mopped the spill (%d s real)" % int(t2))
	await _wait(1.0)
	_ok(main.incident_view._spills.is_empty(), "spill prop removed")
	# guard patrols
	var g: StaffBody = main.staff_dir.guard()
	var p0 := g.global_position
	await _wait(6.0)
	_ok(g.global_position.distance_to(p0) > 1.0, "guard patrols")
	Engine.time_scale = 1.0
	await _handling_checks()
	await _living_checks()
	print("[wtest] %d checks, %d failed" % [checks, fails])
	get_tree().quit(fails)


## Trolley, pallet jack and price gun (V4 handling).
func _handling_checks() -> void:
	var pl: Player = main.player
	var tools: Array = main.store["tools"]
	_ok(tools.size() == 3, "three handling tools exist")
	var by := {}
	for t: CarryTool in tools:
		by[t.tool_kind] = t
	pl.global_position = Vector3(3.0, 0, -6.0)
	var ids: Array[String] = []
	for i in 4:
		ids.append(Inventory.create_case("pasta_500", 6, "floor"))
	var bodies: Array[CaseBox] = []
	for id in ids:
		var cb := CaseBox.new().setup(id)
		main.add_child(cb)
		bodies.append(cb)
	var base := pl.carry_speed_factor()
	pl.take_tool(by["trolley"])
	_ok(pl.tool == by["trolley"], "player takes the trolley")
	for i in 3:
		pl.pick_up(bodies[i])
	_ok(pl.cart.size() == 3, "trolley holds 3 cases")
	pl.pick_up(bodies[3])
	_ok(pl.cart.size() == 3 and pl.carried == bodies[2], "a 4th case does not fit")
	pl.cycle_case(1)
	_ok(pl.carried == bodies[0], "cycling selects the next case")
	_ok(pl.carry_speed_factor() < 1.0 and pl.carry_speed_factor() < base, "a loaded trolley slows the player")
	pl.drop_case()
	_ok(pl.cart.size() == 2 and pl.carried != null, "dropping leaves the others on the trolley")
	for c: CaseBox in pl.cart.duplicate():
		pl.carried = c
		pl.drop_case()
	_ok(pl.cart.is_empty() and pl.carried == null, "trolley emptied")
	pl.release_tool(by["trolley"])
	_ok(pl.tool == null, "trolley parked")
	pl.take_tool(by["jack"])
	_ok((by["jack"] as CarryTool).capacity() == 6, "pallet jack carries 6")
	pl.release_tool(by["jack"])
	pl.take_tool(by["gun"])
	var pid := "pasta_500"
	Inventory.set_price(pid, 12345)
	pl._gun_label(pid)
	_ok(Inventory.regular_price(pid) == Market.reference_price(pid), "price gun labels at market price")
	pl.release_tool(by["gun"])
	for c in bodies:
		if is_instance_valid(c):
			c.queue_free()
	for id in ids:
		Inventory.remove_case(id)


## Decoration mode, seasonal dressing, photo mode and shopper props (V4 living store).
func _living_checks() -> void:
	var d: StoreDecor = main.decor
	d.reset()
	d.set_name_text("Corner Fresh")
	d.wall = 2
	d.floor_i = 3
	d.sign_style = 1
	d.poster_b = 4
	d.apply()
	var saved := d.to_save()
	d.reset()
	_ok(d.store_name == "Fresh Aisle" and d.wall == 0, "decor resets to defaults")
	d.from_save(saved)
	_ok(d.store_name == "Corner Fresh" and d.wall == 2 and d.floor_i == 3 and d.sign_style == 1 and d.poster_b == 4, "decor survives a save round-trip")
	_ok(main.store["sign_label"] != null and (main.store["sign_label"] as Label3D).text == "CORNER FRESH", "custom store sign shows the name")
	_ok((Mats.get_mat("wall_paint") as StandardMaterial3D).albedo_color.is_equal_approx(StoreDecor.WALLS[2][1]), "wall paint applied")
	d.reset()
	main.season.force("winter", "Christmas")
	_ok(main.season.get_node_or_null("Dressing_winter") != null, "winter dressing appears")
	main.season.force("")
	await _wait(0.2)
	_ok(main.season.get_node_or_null("Dressing_winter") == null, "dressing removed when the event ends")
	# photo mode
	var ph: PhotoMode = main.photo
	ph.start()
	_ok(ph.active and ph.cam.current and not main.ui.visible, "photo mode: free camera, UI hidden")
	ph.capture()
	_ok(FileAccess.file_exists(ph._last_path) or DisplayServer.get_name() == "headless", "photo mode writes a PNG")
	ph.stop()
	_ok(not ph.active and main.ui.visible and main.player.camera.current, "photo mode restores the game view")
	# shopper props
	var v1 := {"resident_id": 1, "list": [1, 2, 3, 4, 5, 6]}
	_ok(CustomerProps.wants_cart(v1) and not CustomerProps.wants_cart({"list": [1]}), "long lists get a cart, short ones a basket")
