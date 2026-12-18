class_name CustomerDirector
extends Node3D
## Spawns Customer bodies for Population.customer_due visits; drives doors and crowd ambience.

var store: Dictionary
var active: Array[Customer] = []


func setup(p_store: Dictionary) -> CustomerDirector:
	store = p_store
	Population.customer_due.connect(_on_due)
	return self


func _on_due(visit: Dictionary) -> void:
	var c := Customer.new().setup(visit, store)
	var side: Vector3 = store["spawn_left"] if randf() < 0.5 else store["spawn_right"]
	c.position = side + Vector3(0, 0.1, randf_range(-0.6, 0.6))
	add_child(c)
	active.append(c)
	c.tree_exited.connect(func() -> void: active.erase(c))
	Population.spawned(str(visit.get("visit_id", "")))


func clear_all() -> void:
	for c in active.duplicate():
		if is_instance_valid(c):
			c.queue_free()
	active.clear()


func _process(delta: float) -> void:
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
