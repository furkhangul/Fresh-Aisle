class_name CustomerDirector
extends Node3D
## Spawns Customer bodies for Population.customer_due visits; drives doors and crowd ambience.

## Speech bubbles: only within this distance of the camera, and at most this many at once.
const BUBBLE_RANGE := 8.0
const BUBBLE_MAX := 3

var store: Dictionary
var active: Array[Customer] = []
var _qm_t := 0.0
var _due: Array[Dictionary] = []   # visits waiting for a body (one body per frame)


func setup(p_store: Dictionary) -> CustomerDirector:
	store = p_store
	Population.customer_due.connect(_on_due)
	Customer.preload_models()
	# keep running under a pausing modal so bubbles can be hidden there
	process_mode = Node.PROCESS_MODE_ALWAYS
	return self


func _on_due(visit: Dictionary) -> void:
	_due.append(visit)


func _spawn(visit: Dictionary) -> void:
	var c := Customer.new().setup(visit, store)
	var side: Vector3 = store["spawn_left"] if randf() < 0.5 else store["spawn_right"]
	c.position = side + Vector3(0, 0.1, randf_range(-0.6, 0.6))
	add_child(c)
	active.append(c)
	c.tree_exited.connect(func() -> void: active.erase(c))
	Population.spawned(str(visit.get("visit_id", "")))


func _exit_tree() -> void:
	Customer.release_models()


func find_visit(visit_id: String) -> Customer:
	for c in active:
		if is_instance_valid(c) and str(c.visit.get("visit_id", "")) == visit_id:
			return c
	return null


func clear_all() -> void:
	_due.clear()
	for c in active.duplicate():
		if is_instance_valid(c):
			c.queue_free()
	active.clear()


func _process(delta: float) -> void:
	_update_bubbles()
	if get_tree().paused:
		return
	if not _due.is_empty():
		_spawn(_due.pop_front())
	_qm_t -= delta
	if _qm_t <= 0.0:
		_qm_t = 3.0
		_balance_lanes()
	# automatic sliding doors open for anyone within 2.2 m
	var bodies: Array = []
	bodies.append_array(active)
	bodies.append_array(get_tree().get_nodes_in_group("player"))
	for d: Dictionary in store.get("doors", []):
		var dn: Node3D = d["node"]
		var near := false
		for b: Node3D in bodies:
			if is_instance_valid(b) and b.global_position.distance_to(dn.global_position) < 2.2:
				near = true
				break
		var target := 1.0 if near else 0.0
		var prev: float = d["open"]
		d["open"] = move_toward(prev, target, delta * 2.2)
		if prev == 0.0 and d["open"] > 0.0:
			Sfx.play("door_slide_open", dn.global_position + Vector3(0, 2, 0), -8.0)
		elif prev == 1.0 and d["open"] < 1.0:
			Sfx.play("door_slide_close", dn.global_position + Vector3(0, 2, 0), -10.0)
		(d["l"] as Node3D).position.x = -0.4 - 0.78 * d["open"]
		(d["r"] as Node3D).position.x = 0.4 + 0.78 * d["open"]
	var n := active.size()
	Sfx.ambience("crowd_murmur_light_loop", -60.0 if n == 0 else lerpf(-24.0, -12.0, clampf(n / 8.0, 0, 1)))
	Sfx.ambience("crowd_murmur_busy_loop", -80.0 if n < 8 else -14.0)


## Show only the nearest few speech bubbles near the camera; none while a window is open.
func _update_bubbles() -> void:
	var cam := get_viewport().get_camera_3d()
	var ui: Variant = get_tree().current_scene.get("ui") if get_tree().current_scene else null
	var modal: bool = get_tree().paused or (ui != null and is_instance_valid(ui) and ui.has_method("is_modal_open") and ui.is_modal_open())
	var speaking: Array = []
	for c in active:
		if not is_instance_valid(c):
			continue
		if modal or cam == null or not c.is_speaking():
			c.set_bubble_visible(false)
			continue
		var d := c.global_position.distance_to(cam.global_position)
		if d > BUBBLE_RANGE:
			c.set_bubble_visible(false)
		else:
			speaking.append([d, c])
	speaking.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	for i in speaking.size():
		(speaking[i][1] as Customer).set_bubble_visible(i < BUBBLE_MAX)


## Queue manager: when one open lane is much longer than another, the last shopper in line moves over.
func _balance_lanes() -> void:
	var lanes: Array = store.get("checkouts", [])
	if lanes.size() < 2:
		return
	var longest: CheckoutCounter = null
	var shortest: CheckoutCounter = null
	for c: CheckoutCounter in lanes:
		if longest == null or c.lane_load() > longest.lane_load() and c.lane_load() < 1000:
			longest = c
		if shortest == null or c.lane_load() < shortest.lane_load():
			shortest = c
	if longest == null or shortest == null or longest == shortest:
		return
	if longest.queue.size() < 4 or shortest.lane_load() > longest.queue.size() - 3:
		return
	var mover: Customer = longest.queue[longest.queue.size() - 1] as Customer
	if mover == null or not is_instance_valid(mover) or mover.state != Customer.S.QUEUE:
		return
	mover.switch_lane(shortest)
