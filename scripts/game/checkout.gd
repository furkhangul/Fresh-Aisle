class_name CheckoutCounter
extends Node3D
## Checkout: queue, conveyor belt, click-to-scan, and payment hand-off to the UI.
## Local space: length along X, customer side +Z, cashier side -Z.

signal till_mode_changed(active: bool)
signal payment_requested(total: int, pays_cash: bool, given: int)
signal scanned(product_id: String, price: int, running_total: int)

const BELT_Y := 0.92
const ITEM_LAYER := 4

var queue: Array = []          # Customer nodes, [0] is being served
var till_active := false
var player: Player = null
var _belt_items: Array[StaticBody3D] = []
var _total := 0
var _serving: Node = null
var _paying := false
var _pay_cash := false
var _pay_given := 0
var station: Interactable
var display: Label3D
## Hired staff (StoreState saves it). Scans and takes payment when the player is not at the till.
var cashier: Node3D = null
const CASHIER_WAGE := 8500         # cents per working day
var _auto_t := 0.0


func build() -> CheckoutCounter:
	add_to_group("checkouts")
	var glb := "res://assets/props/checkout_counter.glb"
	var body := StaticBody3D.new()
	body.collision_layer = 1
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(2.6, 0.9, 0.9)
	cs.shape = bs
	cs.position.y = 0.45
	body.add_child(cs)
	add_child(body)
	if ResourceLoader.exists(glb):
		add_child((load(glb) as PackedScene).instantiate())
	else:
		_box(Vector3(2.6, 0.86, 0.9), Vector3(0, 0.43, 0), Mats.get_mat("counter"))
		_box(Vector3(2.62, 0.04, 0.92), Vector3(0, 0.88, 0), Mats.get_mat("counter_top"))
		_box(Vector3(1.5, 0.02, 0.5), Vector3(-0.55, 0.905, 0.12), Mats.get_mat("belt"))
		_box(Vector3(0.3, 0.06, 0.3), Vector3(0.38, 0.93, 0.1), Mats.get_mat("plastic_black"))
		var glass := _box(Vector3(0.22, 0.01, 0.22), Vector3(0.38, 0.965, 0.1), Mats.get_mat("led"))
		glass.material_override = _scanner_mat()
		_box(Vector3(0.45, 0.14, 0.4), Vector3(0.7, 0.97, -0.22), Mats.get_mat("plastic_black"))
		_box(Vector3(0.38, 0.28, 0.04), Vector3(0.7, 1.22, -0.28), Mats.get_mat("plastic_black"))
		_box(Vector3(0.12, 0.05, 0.18), Vector3(0.25, 0.93, -0.3), Mats.get_mat("plastic_black"))
		_box(Vector3(0.55, 0.1, 0.55), Vector3(1.05, 0.93, 0.05), Mats.get_mat("steel_white"))
	# pole-mounted two-sided price display (cashier side and customer side)
	_box(Vector3(0.03, 0.36, 0.03), Vector3(0.7, 1.06, -0.28), Mats.get_mat("plastic_black"))
	_box(Vector3(0.44, 0.24, 0.04), Vector3(0.7, 1.26, -0.28), Mats.get_mat("plastic_black"))
	display = Label3D.new()
	display.text = "WELCOME"
	display.font_size = 40
	display.pixel_size = 0.001
	display.modulate = Color(0.5, 1.0, 0.7)
	display.position = Vector3(0.7, 1.26, -0.305)
	display.rotation.y = PI
	display.double_sided = false
	add_child(display)
	var cust_disp := display.duplicate() as Label3D
	cust_disp.rotation.y = 0
	cust_disp.position = Vector3(0.7, 1.26, -0.255)
	cust_disp.name = "CustomerDisplay"
	add_child(cust_disp)
	station = Interactable.new().setup("till", "Work the till", Vector3(0.9, 1.6, 0.6))
	station.position = Vector3(0.3, 0, -0.85)
	station.collision_layer = 2  # interaction ray only: never a wall the player can get stuck in
	station.used.connect(_on_station_used)
	add_child(station)
	return self


func _scanner_mat() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.4, 0.05, 0.05)
	m.emission_enabled = true
	m.emission = Color(1, 0.1, 0.1)
	m.emission_energy_multiplier = 1.2
	return m


func _box(s: Vector3, p: Vector3, m: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = s
	mi.mesh = b
	mi.position = p
	mi.material_override = m
	add_child(mi)
	return mi


# ---------- Queue geometry ----------
func queue_point(i: int) -> Vector3:
	return to_global(Vector3(-1.45 - i * 0.8, 0, 0.95))


func unload_point() -> Vector3:
	return to_global(Vector3(-0.85, 0, 0.95))


func pay_point() -> Vector3:
	return to_global(Vector3(0.55, 0, 0.95))


func cashier_point() -> Vector3:
	return to_global(Vector3(0.35, 0, -0.75))


func join_queue(c: Node) -> int:
	if c not in queue:
		queue.append(c)
	return queue.find(c)


func leave_queue(c: Node) -> void:
	var i := queue.find(c)
	if i == -1:
		return
	queue.remove_at(i)
	if c == _serving:
		_clear_belt()
		_serving = null
		_paying = false
		_total = 0
		if till_active:
			_set_display("NEXT PLEASE")


func position_in_queue(c: Node) -> int:
	return queue.find(c)


# ---------- Serving ----------
## Called by the customer at the front of the queue when standing at the unload point.
@warning_ignore("integer_division")
func start_unload(c: Node, basket: Array) -> void:
	if _serving != null:
		return
	_serving = c
	_total = 0
	_paying = false
	for i in basket.size():
		var it: Dictionary = basket[i]
		var body := StaticBody3D.new()
		body.collision_layer = ITEM_LAYER
		body.set_meta("item", it)
		var mi := ProductVisuals.make_instance(it["product_id"])
		body.add_child(mi)
		var sz := ProductVisuals.size_of(it["product_id"])
		var col := CollisionShape3D.new()
		var bx := BoxShape3D.new()
		bx.size = sz.max(Vector3(0.07, 0.07, 0.07))
		col.shape = bx
		col.position.y = sz.y * 0.5
		body.add_child(col)
		add_child(body)
		var x := -1.2 + fmod(i * 0.2, 1.2)
		var z := 0.0 if (i / 6) % 2 == 0 else 0.22  # two rows on the belt
		body.position = Vector3(x, BELT_Y, z)
		body.rotation.y = randf_range(-0.4, 0.4)
		_belt_items.append(body)
	_set_display("%d ITEMS" % basket.size())


func is_serving(c: Node) -> bool:
	return c == _serving


func set_cashier(on: bool) -> void:
	if on == (cashier != null):
		return
	if not on:
		cashier.queue_free()
		cashier = null
		return
	cashier = Node3D.new()
	cashier.name = "Cashier"
	add_child(cashier)
	cashier.position = Vector3(0.35, 0, -0.75)
	cashier.rotation.y = 0.0
	var path := ""
	var f := FileAccess.open("res://assets/characters/manifest.json", FileAccess.READ)
	if f:
		var d: Variant = JSON.parse_string(f.get_as_text())
		if d is Dictionary and not (d.get("models", []) as Array).is_empty():
			path = d["models"][-1]
			var anims: Dictionary = d.get("anims", {})
			cashier.set_meta("idle", anims.get("idle", ""))
	if path != "" and ResourceLoader.exists(path):
		var m := (load(path) as PackedScene).instantiate()
		cashier.add_child(m)
		for n in m.find_children("*", "AnimationPlayer", true, false):
			var a := n as AnimationPlayer
			var idle: String = cashier.get_meta("idle", "")
			if a.has_animation(idle):
				a.play(idle)
	else:
		var body := MeshInstance3D.new()
		var cap := CapsuleMesh.new()
		cap.radius = 0.24
		cap.height = 1.7
		body.mesh = cap
		body.position.y = 0.85
		body.material_override = Mats.get_mat("brand")
		cashier.add_child(body)
	var tag := Label3D.new()
	tag.text = "CASHIER"
	tag.font_size = 28
	tag.pixel_size = 0.003
	tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	tag.position.y = 2.0
	tag.modulate = Color(0.75, 1.0, 0.85)
	cashier.add_child(tag)


func _process(delta: float) -> void:
	if cashier == null or till_active or _serving == null:
		return
	_auto_t += delta
	if not _belt_items.is_empty():
		if _auto_t > 0.7:
			_auto_t = 0.0
			_scan(_belt_items[0])
	elif _paying and _auto_t > 2.0:
		_auto_t = 0.0
		complete_payment(0)


func _unhandled_input(event: InputEvent) -> void:
	if not till_active:
		return
	if event.is_action_pressed("pause") or event.is_action_pressed("drop"):
		exit_till()
		get_viewport().set_input_as_handled()
		return
	if _paying:
		return
	if event is InputEventMouseButton and (event as InputEventMouseButton).pressed and (event as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
		var cam := get_viewport().get_camera_3d()
		var mp := (event as InputEventMouseButton).position
		var from := cam.project_ray_origin(mp)
		var to := from + cam.project_ray_normal(mp) * 4.0
		var q := PhysicsRayQueryParameters3D.create(from, to, ITEM_LAYER)
		var hit := get_world_3d().direct_space_state.intersect_ray(q)
		if hit and hit["collider"] in _belt_items:
			_scan(hit["collider"])
			get_viewport().set_input_as_handled()


func _scan(body: StaticBody3D) -> void:
	var it: Dictionary = body.get_meta("item")
	_belt_items.erase(body)
	_total += int(it["price"])
	Sfx.play("scanner_beep", to_global(Vector3(0.38, 1.0, 0.1)), -3.0, 0.0)
	var tw := create_tween()
	tw.tween_property(body, "position", Vector3(1.0 + randf_range(-0.12, 0.12), BELT_Y + 0.05, randf_range(-0.1, 0.2)), 0.25)
	tw.tween_callback(body.queue_free)
	scanned.emit(it["product_id"], int(it["price"]), _total)
	_set_display("%s\n%s" % [ProductVisuals.product(it["product_id"]).get("name", "").substr(0, 16), Money.fmt(_total)])
	if _belt_items.is_empty() and _serving != null:
		_begin_payment()


func _begin_payment() -> void:
	_paying = true
	var pays_cash: bool = _serving.call("pays_cash")
	var given := _total
	if pays_cash:
		given = _cash_given(_total)
		Sfx.play_random("notes", 2, pay_point() + Vector3(0, 1, 0), -6.0)
	_pay_cash = pays_cash
	_pay_given = given
	_set_display("TOTAL\n%s" % Money.fmt(_total))
	_serving.call("go_pay")
	_auto_t = 0.0
	if till_active:
		payment_requested.emit(_total, pays_cash, given)


func _cash_given(total: int) -> int:
	if randf() < 0.2:
		return total
	for note in [500, 1000, 2000, 5000, 10000]:
		if note >= total and randf() < 0.85:
			return note
	return int(ceil(total / 1000.0)) * 1000


## Called by the payment UI. change_error: + customer got too much, - too little.
func complete_payment(change_error: int) -> void:
	if _serving == null:
		return
	var c := _serving
	Sfx.play("till_close" if c.call("pays_cash") else "card_approved", to_global(Vector3(0.7, 1.0, -0.2)), -4.0)
	Sfx.play("receipt_print", to_global(Vector3(0.7, 1.0, -0.2)), -10.0)
	_set_display("THANK YOU")
	_serving = null
	_paying = false
	queue.erase(c)
	c.call("checkout_done", _total, change_error)
	_total = 0


func _clear_belt() -> void:
	for b in _belt_items:
		b.queue_free()
	_belt_items.clear()


func _set_display(t: String) -> void:
	display.text = t
	var cd := get_node_or_null("CustomerDisplay") as Label3D
	if cd:
		cd.text = t


# ---------- Till mode ----------
func _on_station_used(p: Node) -> void:
	player = p as Player
	if cashier:
		player.message.emit("Your cashier is on shift. Let them go from the phone to work the till yourself.")
		return
	if player.carried:
		player.message.emit("Put the case down before working the till.")
		return
	enter_till()


func enter_till() -> void:
	till_active = true
	player.input_enabled = false
	player.global_position = to_global(Vector3(0.1, 0, -0.95))
	player.velocity = Vector3.ZERO
	# Look at the middle of the belt so every item is on screen.
	var eye := player.global_position + Vector3(0, player.camera.position.y, 0)
	var aim := to_global(Vector3(-0.55, BELT_Y, 0.15)) - eye
	player.rotation.y = atan2(-aim.x, -aim.z)
	player.camera.rotation.x = atan2(aim.y, Vector2(aim.x, aim.z).length())
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	till_mode_changed.emit(true)
	if _serving and _belt_items.is_empty():
		if _paying:
			payment_requested.emit(_total, _pay_cash, _pay_given)
		else:
			_begin_payment()


func exit_till() -> void:
	if not till_active:
		return
	till_active = false
	if player:
		player.input_enabled = true
		player.camera.rotation.x = 0.0
		# Step back out from behind the counter so nothing overlaps the player capsule.
		player.global_position = to_global(Vector3(0.1, 0, -1.6))
		player.velocity = Vector3.ZERO
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	till_mode_changed.emit(false)
