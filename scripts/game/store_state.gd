class_name StoreState
extends Node
## Scene-side save provider: where loose cases lie and where the player stands (TECH §3.11).
## Spawns CaseBox nodes for Inventory cases (deliveries, loads).

var store: Dictionary
var player: Player
var _nodes: Dictionary = {}    # case_id -> CaseBox
var _pending_pos: Dictionary = {}


func setup(p_store: Dictionary) -> StoreState:
	store = p_store
	Orders.delivery_arrived.connect(_on_delivery)
	Inventory.case_removed.connect(func(id: String) -> void: _nodes.erase(id))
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


func dock_slot(i: int) -> Vector3:
	var base: Vector3 = store["dock"]
	var col := i % 3
	var row := (i / 3) % 2
	var lvl := i / 6
	return base + Vector3(-0.42 + col * 0.42, 0.14 + lvl * 0.31, -0.2 + row * 0.32)


func _on_delivery(_order_id: String, case_ids: PackedStringArray) -> void:
	var start := _count_on_dock()
	for i in case_ids.size():
		spawn_case(case_ids[i], dock_slot(start + i), randf_range(-0.05, 0.05))
	Sfx.play("truck_arrive", store["dock"] + Vector3(0, 1, -2), -4.0)


func _count_on_dock() -> int:
	var n := 0
	for id: String in _nodes:
		var c: CaseBox = _nodes[id]
		if is_instance_valid(c) and c.global_position.distance_to(store["dock"]) < 1.4:
			n += 1
	return n


## After new game / load: make sure every non-carried case has a body.
func sync_cases() -> void:
	for id: String in _nodes.keys():
		if is_instance_valid(_nodes[id]):
			(_nodes[id] as Node).queue_free()
	_nodes.clear()
	var i := 0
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
		else:
			p = dock_slot(i)
			i += 1
		spawn_case(id, p, rot)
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
	if player and d.has("player"):
		var a: Array = d["player"]
		player.global_position = Vector3(a[0], a[1], a[2])
		player.rotation.y = a[3]


func reset_new_game() -> void:
	_pending_pos.clear()
	(store["checkout"] as CheckoutCounter).set_cashier(false)


func _ready() -> void:
	Clock.day_started.connect(func(_d: int) -> void:
		var co: CheckoutCounter = store["checkout"]
		if co.cashier:
			Economy.spend(CheckoutCounter.CASHIER_WAGE, "wages"))
