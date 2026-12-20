class_name StoreState
extends Node
## Scene-side save provider: where loose cases lie and where the player stands (TECH §3.11).
## Spawns CaseBox nodes for Inventory cases (deliveries, loads).

var store: Dictionary
var player: Player
var _nodes: Dictionary = {}    # case_id -> CaseBox
var _pending_pos: Dictionary = {}
## Reserved dock cells, in fill order: [{pos, rot, below}] (below = supporting cell index or -1).
var _cells: Array = []
## Delivered cases with no free cell yet: they wait "on the truck" and arrive as cells clear.
var _overflow: Array[String] = []
var _overflow_t := 0.0


func setup(p_store: Dictionary) -> StoreState:
	store = p_store
	Orders.delivery_arrived.connect(_on_delivery)
	Inventory.case_removed.connect(func(id: String) -> void: _nodes.erase(id))
	# Cases the simulation creates on its own (returned units, shelf overflow) need a body too.
	Inventory.case_created.connect(func(id: String) -> void: _give_body.call_deferred(id))
	SaveGame.register_provider("scene", self)
	return self


func spawn_case(case_id: String, at: Vector3, rot := 0.0) -> CaseBox:
	if _nodes.has(case_id) and is_instance_valid(_nodes[case_id]):
		return _nodes[case_id]
	var c := CaseBox.new()
	get_tree().current_scene.add_child(c)
	c.setup(case_id)
	c.global_transform = Transform3D(Basis(Vector3.UP, rot), at)
	_nodes[case_id] = c
	return c


## The body of a case, or null.
func case_node(case_id: String) -> CaseBox:
	var n: Variant = _nodes.get(case_id)
	return n if n != null and is_instance_valid(n) else null


## Position of dock cell i (fill order). Kept for callers that place a fresh game's cases in order.
func dock_slot(i: int) -> Vector3:
	_build_cells()
	return _cells[clampi(i, 0, _cells.size() - 1)]["pos"]


func dock_capacity() -> int:
	_build_cells()
	return _cells.size()


## Cells: pallet (2 layers), then the storage rack levels, then a second floor row east of the
## pallet (2 layers). Every cell is below the ceiling and reachable from the walkway.
func _build_cells() -> void:
	if not _cells.is_empty():
		return
	var base: Vector3 = store.get("dock", Vector3(1.4, 0, -7.4))
	var block := func(origin: Vector3, y0: float) -> void:
		for lvl in 2:
			for row in 2:
				for col in 3:
					var below := -1 if lvl == 0 else _cells.size() - 6
					_cells.append({"pos": origin + Vector3(-0.42 + col * 0.42, y0 + lvl * 0.31, -0.2 + row * 0.32), "rot": 0.0, "below": below})
	block.call(base, 0.15)
	for rack: Dictionary in store.get("dock_racks", []):
		var p: Vector3 = rack["pos"]
		for y: float in rack["levels"]:
			if y + CaseBox.SIZE.y > 2.4:
				continue
			for k in 4:
				_cells.append({"pos": p + Vector3(-0.72 + k * 0.48, y + 0.005, 0.1), "rot": 0.0, "below": -1})
	block.call(base + Vector3(1.45, 0, 0), 0.0)


func _cell_free(i: int) -> bool:
	var p: Vector3 = _cells[i]["pos"]
	for id: String in _nodes:
		var c: CaseBox = _nodes[id]
		if not is_instance_valid(c) or c.collision_layer == 0:   # carried cases hold no cell
			continue
		var d := c.global_position - p
		if absf(d.x) < 0.36 and absf(d.z) < 0.3 and absf(d.y) < 0.25:
			return false
	return true


## First free, supported cell (or -1 when the dock is full).
func free_dock_cell() -> int:
	_build_cells()
	for i in _cells.size():
		if not _cell_free(i):
			continue
		var b: int = _cells[i]["below"]
		if b >= 0 and _cell_free(b):
			continue
		return i
	return -1


## Put a case body on the dock; returns false (and keeps it on the truck) when no cell is free.
func place_on_dock(case_id: String) -> bool:
	var i := free_dock_cell()
	if i < 0:
		if case_id not in _overflow:
			_overflow.append(case_id)
		return false
	spawn_case(case_id, _cells[i]["pos"], float(_cells[i]["rot"]) + randf_range(-0.05, 0.05))
	return true


func _on_delivery(_order_id: String, case_ids: PackedStringArray) -> void:
	var waiting := 0
	for id in case_ids:
		if not place_on_dock(id):
			waiting += 1
	Sfx.play("truck_arrive", store["dock"] + Vector3(0, 1, -2), -4.0)
	if waiting > 0 and player:
		player.message.emit(tr("The dock is full: %d case(s) wait on the truck and are unloaded as room frees up.") % waiting)


func _process(delta: float) -> void:
	if _overflow.is_empty():
		return
	_overflow_t += delta
	if _overflow_t < 1.0:
		return
	_overflow_t = 0.0
	while not _overflow.is_empty():
		var id: String = _overflow[0]
		if Inventory.get_case(id).is_empty() or (_nodes.has(id) and is_instance_valid(_nodes[id])):
			_overflow.pop_front()
			continue
		var i := free_dock_cell()
		if i < 0:
			return
		_overflow.pop_front()
		spawn_case(id, _cells[i]["pos"], float(_cells[i]["rot"]))


func _give_body(case_id: String) -> void:
	if Inventory.get_case(case_id).is_empty() or Inventory.get_case(case_id).get("location", "") == "carried":
		return
	if _nodes.has(case_id) and is_instance_valid(_nodes[case_id]):
		return
	place_on_dock(case_id)


## Cases still waiting on the truck.
func overflow_count() -> int:
	return _overflow.size()


## After new game / load: make sure every non-carried case has a body.
func sync_cases() -> void:
	for id: String in _nodes.keys():
		if is_instance_valid(_nodes[id]):
			(_nodes[id] as Node).queue_free()
	_nodes.clear()
	_overflow.clear()
	var unplaced: Array[String] = []
	for id in Inventory.cases():
		var c: Dictionary = Inventory.get_case(id)
		if c.get("location", "") == "carried":
			Inventory.set_case_location(id, "floor")
		var p: Vector3
		var rot := 0.0
		if _pending_pos.has(id):
			var a: Array = _pending_pos[id]
			p = Vector3(a[0], a[1], a[2])
			rot = a[3]
			spawn_case(id, p, rot)
		else:
			unplaced.append(id)
	# cases without a saved position go to free dock cells after the saved ones are in place
	for id in unplaced:
		place_on_dock(id)
	_pending_pos.clear()


func to_save() -> Dictionary:
	var cases := {}
	for id: String in _nodes:
		var c: CaseBox = _nodes[id]
		if is_instance_valid(c):
			var p := c.global_position
			cases[id] = [p.x, p.y, p.z, c.global_rotation.y]
	var d := {"cases": cases, "cashier": (store["checkout"] as CheckoutCounter).cashier != null}
	if player:
		d["player"] = [player.global_position.x, player.global_position.y, player.global_position.z, player.rotation.y]
	return d


func from_save(d: Dictionary) -> void:
	_pending_pos = d.get("cases", {})
	(store["checkout"] as CheckoutCounter).set_cashier(bool(d.get("cashier", false)))
	_staff_second_lane(false)
	if player and d.has("player"):
		var a: Array = d["player"]
		player.global_position = Vector3(a[0], a[1], a[2])
		player.rotation.y = a[3]


func reset_new_game() -> void:
	_pending_pos.clear()
	_overflow.clear()
	(store["checkout"] as CheckoutCounter).set_cashier(false)


var main_toast: Callable = Callable()


func _ready() -> void:
	Clock.day_started.connect(func(_d: int) -> void:
		var co: CheckoutCounter = store["checkout"]
		if co.cashier and not Economy.pay_cashier(CheckoutCounter.CASHIER_WAGE):
			# Cannot afford the shift: the cashier does not work today.
			co.set_cashier(false)
			if main_toast.is_valid():
				main_toast.call(tr("Not enough cash for your cashier's wage today. They stayed home."))
		_staff_second_lane(true)
	)


## With the annex open, a hired cashier also works the second lane (a second wage, paid each morning).
## Not derived from saves: lane 2 is staffed again on the next sync.
func _staff_second_lane(pay: bool) -> void:
	var view := store.get("expansion") as ExpansionView
	if view == null:
		return
	var lane2 := view.lane2()
	var want: bool = view.stage >= 1 and (store["checkout"] as CheckoutCounter).cashier != null
	if want and pay and lane2.cashier == null and not Economy.pay_cashier(CheckoutCounter.CASHIER_WAGE):
		want = false
	elif want and pay and lane2.cashier != null:
		want = Economy.pay_cashier(CheckoutCounter.CASHIER_WAGE)
	lane2.set_cashier(want)
