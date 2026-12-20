class_name CheckoutCounter
extends Node3D
## Checkout: queue, conveyor belt, click-to-scan, and payment hand-off to the UI.
## Local space: length along X, customer side +Z, cashier side -Z.

signal till_mode_changed(active: bool)
signal payment_requested(total: int, pays_cash: bool, given: int)
signal scanned(product_id: String, price: int, running_total: int)

## Belt surface height when the counter GLB is missing (fallback belt box top).
const BELT_Y_FALLBACK := 0.915
const ITEM_LAYER := 4
## Items that fit on the belt at once (two rows of six); the rest follow as slots free up.
const BELT_SLOTS := 12
## Queue spots inside the store (local space, customer side +Z). The line runs west from the
## unload point, then folds back and forth in front of the counter so it never reaches the wall.
const QUEUE_SPOTS := [
	Vector3(-1.45, 0, 0.95), Vector3(-2.25, 0, 0.95), Vector3(-3.05, 0, 0.95), Vector3(-3.85, 0, 0.95),
	Vector3(-3.85, 0, 0.15), Vector3(-3.05, 0, 0.15), Vector3(-2.25, 0, 0.15),
	Vector3(-2.25, 0, -0.65), Vector3(-3.05, 0, -0.65), Vector3(-3.85, 0, -0.65),
]
## Sales-floor interior (global x/z) that queue spots are clamped to.
const FLOOR_RECT := Rect2(-5.6, -4.4, 11.2, 9.0)
## Per-counter clamp for queue spots (the annex lane widens it).
var floor_rect := FLOOR_RECT
## 0 = the original lane, 1 = the lane added by the first expansion stage.
var lane := 0
## Counter model; the annex lane swaps in its own.
var glb_path := "res://assets/props/checkout_counter.glb"

## Belt surface (local): derived from the GLB "belt" node when present.
var belt_y := BELT_Y_FALLBACK
var belt_rect := Rect2(-1.3, -0.13, 1.5, 0.5)   # x/z extent of the belt (local)
var _scanner_pos := Vector3(0.38, 1.0, 0.1)

var queue: Array = []          # Customer nodes, [0] is being served
var till_active := false
var player: Player = null
var _belt_items: Array[StaticBody3D] = []
var _belt_pending: Array = []   # basket items still in the basket (belt full)
var _sweeping := false
var _last_sweep := Vector2.INF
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
	var glb := glb_path
	var body := StaticBody3D.new()
	body.collision_layer = 1
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(2.6, 0.9, 0.9)
	cs.shape = bs
	cs.position.y = 0.45
	body.add_child(cs)
	add_child(body)
	var has_glb := ResourceLoader.exists(glb)
	if has_glb:
		var model := (load(glb) as PackedScene).instantiate() as Node3D
		add_child(model)
		_fit_to_model(model)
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
	# Two-sided price display. The GLB already has a register mast, so the panel sits on it;
	# only the fallback counter gets its own pole.
	var disp_pos := Vector3(0.7, 1.26, -0.28)
	if has_glb:
		disp_pos = Vector3(0.44, 1.13, -0.26)
	else:
		_box(Vector3(0.03, 0.36, 0.03), Vector3(0.7, 1.06, -0.28), Mats.get_mat("plastic_black"))
	_box(Vector3(0.44, 0.24, 0.04), disp_pos, Mats.get_mat("plastic_black"))
	display = Label3D.new()
	display.text = tr("WELCOME")
	display.font_size = 40
	display.pixel_size = 0.001
	display.modulate = Color(0.5, 1.0, 0.7)
	display.position = disp_pos + Vector3(0, 0, -0.025)
	display.rotation.y = PI
	display.double_sided = false
	add_child(display)
	var cust_disp := display.duplicate() as Label3D
	cust_disp.rotation.y = 0
	cust_disp.position = disp_pos + Vector3(0, 0, 0.025)
	cust_disp.name = "CustomerDisplay"
	add_child(cust_disp)
	station = Interactable.new().setup("till", tr("Work the till"), Vector3(0.9, 1.6, 0.6))
	station.position = Vector3(0.3, 0, -0.85)
	station.collision_layer = 2  # interaction ray only: never a wall the player can get stuck in
	station.used.connect(_on_station_used)
	add_child(station)
	return self


## Read belt height/extent and scanner position from the imported counter.
func _fit_to_model(model: Node3D) -> void:
	var belt := model.find_child("belt", true, false) as MeshInstance3D
	if belt:
		var a := _local_xform(belt) * belt.get_aabb()
		belt_y = a.end.y
		belt_rect = Rect2(a.position.x, a.position.z, a.size.x, a.size.z)
	var sc := model.find_child("scanner", true, false) as Node3D
	if sc:
		_scanner_pos = _local_xform(sc).origin + Vector3(0, 0.1, 0)


func _local_xform(n: Node3D) -> Transform3D:
	var t := Transform3D.IDENTITY
	var c: Node = n
	while c != null and c != self:
		t = (c as Node3D).transform * t
		c = c.get_parent()
	return t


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
## Standing spot for the i-th waiting customer (behind the one unloading). Spots past the end
## of the line are not used: those customers wait where they are (see queue_capacity()).
func queue_point(i: int) -> Vector3:
	var p := to_global(QUEUE_SPOTS[clampi(i, 0, QUEUE_SPOTS.size() - 1)])
	p.x = clampf(p.x, floor_rect.position.x, floor_rect.end.x)
	p.z = clampf(p.z, floor_rect.position.y, floor_rect.end.y)
	return p


func queue_capacity() -> int:
	return QUEUE_SPOTS.size()


func unload_point() -> Vector3:
	return to_global(Vector3(-0.85, 0, 0.95))


func pay_point() -> Vector3:
	return to_global(Vector3(0.55, 0, 0.95))


func cashier_point() -> Vector3:
	return to_global(Vector3(0.35, 0, -0.75))


func is_staffed() -> bool:
	return cashier != null or till_active


## A lane takes customers when somebody can serve it. The first lane is always open (the player may walk up).
func is_open() -> bool:
	return lane == 0 or is_staffed()


## Customers a new arrival would wait behind. Closed lanes count as very long; when some lane is staffed,
## unstaffed ones do too (customers do not queue at an empty till).
func lane_load() -> int:
	var any_staffed := false
	for c: CheckoutCounter in get_tree().get_nodes_in_group("checkouts"):
		if c.is_staffed() and c.visible:
			any_staffed = true
	var closed := not is_open() or (any_staffed and not is_staffed())
	return queue.size() + (1000 if closed else 0)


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
			_set_display(tr("NEXT PLEASE"))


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
	_belt_pending.clear()
	for i in basket.size():
		if i < BELT_SLOTS:
			_put_on_belt(basket[i], i)
		else:
			_belt_pending.append(basket[i])
	_set_display(tr("%d ITEMS") % basket.size())


## Local position of belt slot i: two rows of six, the scanner end first.
@warning_ignore("integer_division")
func belt_slot_pos(i: int) -> Vector3:
	var per_row := BELT_SLOTS / 2
	var col := i % per_row
	var row := (i / per_row) % 2
	var step := (belt_rect.size.x - 0.2) / per_row
	var x := belt_rect.position.x + 0.1 + step * (col + 0.5)
	var z := belt_rect.position.y + belt_rect.size.y * (0.3 if row == 0 else 0.72)
	return Vector3(x, belt_y, z)


func _put_on_belt(it: Dictionary, slot: int) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.collision_layer = ITEM_LAYER
	body.set_meta("item", it)
	body.set_meta("slot", slot)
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
	body.position = belt_slot_pos(slot)
	body.rotation.y = randf_range(-0.4, 0.4)
	_belt_items.append(body)
	return body


## Number of items still to scan (on the belt plus those waiting in the basket).
func items_left() -> int:
	return _belt_items.size() + _belt_pending.size()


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
	tag.text = tr("CASHIER")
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
	var mb := event as InputEventMouseButton
	if mb and mb.button_index == MOUSE_BUTTON_LEFT and not mb.pressed:
		_sweeping = false
		return
	if _paying:
		_sweeping = false
		return
	if mb and mb.pressed and mb.button_index == MOUSE_BUTTON_LEFT:
		# Click scans one item; keeping the button held sweeps (see motion below).
		_sweeping = true
		_last_sweep = mb.position
		if _scan_at(mb.position):
			get_viewport().set_input_as_handled()
		return
	var mm := event as InputEventMouseMotion
	if mm and _sweeping:
		if not (mm.button_mask & MOUSE_BUTTON_MASK_LEFT):
			_sweeping = false
			return
		# Sample the whole drag segment so a fast sweep does not skip items.
		var from := _last_sweep if _last_sweep != Vector2.INF else mm.position
		var steps := maxi(1, ceili(from.distance_to(mm.position) / 6.0))
		var any := false
		for k in range(1, steps + 1):
			any = _scan_at(from.lerp(mm.position, float(k) / steps)) or any
			if _paying:
				break
		_last_sweep = mm.position
		if any:
			get_viewport().set_input_as_handled()


## Scan the belt item under a screen point, if any.
func _scan_at(mp: Vector2) -> bool:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return false
	var from := cam.project_ray_origin(mp)
	var to := from + cam.project_ray_normal(mp) * 4.0
	var q := PhysicsRayQueryParameters3D.create(from, to, ITEM_LAYER)
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if hit and hit["collider"] in _belt_items:
		_scan(hit["collider"])
		return true
	return false


func _scan(body: StaticBody3D) -> void:
	var it: Dictionary = body.get_meta("item")
	_belt_items.erase(body)
	body.collision_layer = 0   # already scanned: a sweep must not hit it again mid-tween
	_total += int(it["price"])
	Sfx.play("scanner_beep", to_global(_scanner_pos), -3.0, 0.0)
	var tw := create_tween()
	tw.tween_property(body, "position", Vector3(1.0 + randf_range(-0.12, 0.12), belt_y + 0.05, randf_range(-0.1, 0.2)), 0.25)
	tw.tween_callback(body.queue_free)
	# Belt overflow: the next basket item goes onto the slot that just freed.
	if not _belt_pending.is_empty():
		var nb := _put_on_belt(_belt_pending.pop_front(), int(body.get_meta("slot", 0)))
		var end := nb.position
		nb.position = end + Vector3(-0.12, 0.06, 0)
		create_tween().tween_property(nb, "position", end, 0.2)
	scanned.emit(it["product_id"], int(it["price"]), _total)
	_set_display("%s\n%s" % [tr(ProductVisuals.product(it["product_id"]).get("name", "")).substr(0, 16), Money.fmt(_total)])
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
	_set_display(tr("TOTAL") + "\n" + Money.fmt(_total))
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
	_set_display(tr("THANK YOU"))
	_serving = null
	_paying = false
	queue.erase(c)
	c.call("checkout_done", _total, change_error)
	_total = 0


func _clear_belt() -> void:
	for b in _belt_items:
		b.queue_free()
	_belt_items.clear()
	_belt_pending.clear()


func _set_display(t: String) -> void:
	display.text = t
	var cd := get_node_or_null("CustomerDisplay") as Label3D
	if cd:
		cd.text = t


# ---------- Till mode ----------
func _on_station_used(p: Node) -> void:
	player = p as Player
	if cashier:
		player.message.emit(tr("Your cashier is on shift. Let them go from the phone to work the till yourself."))
		return
	if player.carried:
		player.message.emit(tr("Put the case down before working the till."))
		return
	enter_till()


func enter_till() -> void:
	till_active = true
	player.input_enabled = false
	player.global_position = to_global(Vector3(0.1, 0, -0.95))
	player.velocity = Vector3.ZERO
	# Look at the middle of the belt so every item is on screen.
	var eye := player.global_position + Vector3(0, player.camera.position.y, 0)
	var aim := to_global(Vector3(belt_rect.get_center().x, belt_y, belt_rect.get_center().y)) - eye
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
	_sweeping = false
	if player:
		player.input_enabled = true
		player.camera.rotation.x = 0.0
		# Step back out from behind the counter so nothing overlaps the player capsule.
		player.global_position = to_global(Vector3(0.1, 0, -1.6))
		player.velocity = Vector3.ZERO
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	till_mode_changed.emit(false)
