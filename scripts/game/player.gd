class_name Player
extends CharacterBody3D
## First-person store owner: walk, carry cases, stock shelves, price products, use things.

signal request_price_editor(product_id: String)
signal message(text: String)

const WALK := 3.2
const SPRINT := 5.4
const JUMP := 3.6
const REACH := 2.6
const PLACE_REPEAT := 0.11

var input_enabled := true
var mouse_sensitivity := 0.0022
var carried: CaseBox = null
var camera: Camera3D
var hold: Node3D
var _ray: RayCast3D
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity", 9.8)
var _place_timer := 0.0
var _step_dist := 0.0
var _target: Object = null
var _target_slot := ""
var highlight: MeshInstance3D
var tool: CarryTool = null            # trolley or pallet jack in hand
var has_gun := false                  # price-label gun equipped
var cart: Array[CaseBox] = []         # cases on the trolley / jack; `carried` is the selected one
var _sel := 0
var _bob_amp := 1.0
var _pulse := 0.0
var _pulse_col := Color(0.5, 1.0, 0.6)


func _ready() -> void:
	add_to_group("player")
	collision_layer = 1
	collision_mask = 1
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.3
	cap.height = 1.75
	cs.shape = cap
	cs.position.y = 0.875
	add_child(cs)
	camera = Camera3D.new()
	camera.position.y = 1.62
	camera.fov = 72.0
	camera.near = 0.03
	add_child(camera)
	camera.current = true
	_ray = RayCast3D.new()
	_ray.target_position = Vector3(0, 0, -REACH)
	_ray.collision_mask = 2
	_ray.collide_with_areas = false
	camera.add_child(_ray)
	hold = Node3D.new()
	hold.position = Vector3(0.22, -0.42, -0.62)
	camera.add_child(hold)
	highlight = MeshInstance3D.new()
	var hm := BoxMesh.new()
	highlight.mesh = hm
	var mat := StandardMaterial3D.new()
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = Color(1, 0.95, 0.5, 0.16)
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.no_depth_test = false
	highlight.material_override = mat
	highlight.visible = false
	highlight.top_level = true
	add_child(highlight)


func _unhandled_input(event: InputEvent) -> void:
	if not input_enabled:
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var m := event as InputEventMouseMotion
		rotate_y(-m.relative.x * mouse_sensitivity)
		camera.rotate_x(-m.relative.y * mouse_sensitivity)
		camera.rotation.x = clampf(camera.rotation.x, -1.45, 1.45)
	elif event.is_action_pressed("interact"):
		_primary()
		_place_timer = 0.35
	elif event.is_action_pressed("secondary"):
		_secondary()
		_place_timer = 0.35
	elif event.is_action_pressed("drop"):
		drop_case()
	elif event is InputEventMouseButton and event.pressed and (event.button_index == MOUSE_BUTTON_WHEEL_UP or event.button_index == MOUSE_BUTTON_WHEEL_DOWN):
		cycle_case(1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else -1)
	elif event.is_action_pressed("cycle_case"):
		cycle_case(1)


func _physics_process(delta: float) -> void:
	var dir := Vector3.ZERO
	if input_enabled:
		var v := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
		dir = (transform.basis * Vector3(v.x, 0, v.y))
		dir.y = 0
		dir = dir.normalized() * minf(1.0, v.length())
		# gamepad look
		var look := Vector2(Input.get_joy_axis(0, JOY_AXIS_RIGHT_X), Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y))
		if look.length() > 0.15:
			rotate_y(-look.x * delta * 2.6)
			camera.rotate_x(-look.y * delta * 2.0)
			camera.rotation.x = clampf(camera.rotation.x, -1.45, 1.45)
	var speed := SPRINT if Input.is_action_pressed("sprint") and carried == null and tool == null else WALK
	speed *= carry_speed_factor()
	velocity.x = lerpf(velocity.x, dir.x * speed, minf(1.0, delta * 12.0))
	velocity.z = lerpf(velocity.z, dir.z * speed, minf(1.0, delta * 12.0))
	if is_on_floor():
		if input_enabled and Input.is_action_just_pressed("jump"):
			velocity.y = JUMP
	else:
		velocity.y -= _gravity * delta
	move_and_slide()
	if global_position.y < -3.0:
		# Safety net: never fall out of the world (and never save a fallen position).
		global_position = Vector3(0.0, 0.3, 6.6)
		velocity = Vector3.ZERO
	var hspeed := Vector2(velocity.x, velocity.z).length()
	if is_on_floor() and hspeed > 0.5:
		_step_dist += hspeed * delta
		var load_k := 1.0 + 0.35 * float(carry_load())
		camera.position.y = 1.62 + sin(_step_dist * 4.2) * 0.018 * load_k
		camera.rotation.z = lerpf(camera.rotation.z, sin(_step_dist * 2.1) * 0.004 * load_k, minf(1.0, delta * 8.0))
		if _step_dist > 0.75:
			_step_dist = 0.0
			Sfx.play_random("footstep_tile", 5, global_position, -10.0)
	_update_target()
	if input_enabled and carried != null and _place_timer >= 0.0:
		_place_timer -= delta
		if _place_timer < 0.0:
			if Input.is_action_pressed("interact"):
				_primary(true)
				_place_timer = PLACE_REPEAT
			elif Input.is_action_pressed("secondary"):
				_secondary(true)
				_place_timer = PLACE_REPEAT
			else:
				_place_timer = 0.0
	if tool != null:
		_update_tool(delta)
	elif carried:
		var tgt := hold.global_transform
		tgt.origin += Vector3(0, -0.05 * minf(_pulse, 1.0) * 0.0 - _pulse * 0.04, 0)
		carried.global_transform = carried.global_transform.interpolate_with(tgt, minf(1.0, delta * 20.0))
	if _pulse > 0.0:
		_pulse = maxf(0.0, _pulse - delta * 5.0)
		(highlight.material_override as StandardMaterial3D).albedo_color = Color(1, 0.95, 0.5, 0.16).lerp(Color(_pulse_col.r, _pulse_col.g, _pulse_col.b, 0.5), _pulse)


func _update_target() -> void:
	_target = null
	_target_slot = ""
	highlight.visible = false
	if not input_enabled:
		return
	if _ray.is_colliding():
		_target = _ray.get_collider()
		if _target is Fixture:
			var f := _target as Fixture
			_target_slot = f.slot_at_global(_ray.get_collision_point())
			if _target_slot != "":
				var r := f.slot_rect(_target_slot)
				highlight.visible = true
				highlight.global_transform = f.global_transform * Transform3D(Basis.IDENTITY.scaled(r.size + Vector3(0.01, 0.01, 0.01)), r.get_center())


## What the crosshair points at and which slot of a shelf (for the HUD key hints).
func target_node() -> Object:
	return _target if is_instance_valid(_target) else null


func target_slot() -> String:
	return _target_slot


func can_take_more() -> bool:
	return carried == null or _cart_room()


## Prompt text for the HUD.
func current_prompt() -> String:
	if _target == null:
		return tr("[G] Drop case") if carried else ""
	if _target is Fixture:
		if _target_slot == "":
			return ""
		var s: Dictionary = Inventory.get_slot(_target_slot)
		var pid: String = s.get("product_id", "")
		var n: int = (s.get("units", []) as Array).size()
		var pname: String = ProductVisuals.product(pid).get("name", "") if pid != "" else "Empty slot"
		if carried:
			return tr("%s  (%d)\n[E / hold LMB] Stock   [RMB] Take back   [G] Drop case") % [pname, n]
		if pid == "":
			return tr("Empty slot (%s)") % tr((_target as Fixture).def["shelf_type"])
		if has_gun:
			return tr("%s  ·  %s\n[E] Label at market price %s   [RMB] Set price") % [pname, Money.fmt(Inventory.get_price(pid)), Money.fmt(Market.reference_price(pid))]
		return tr("%s  ·  %d on shelf  ·  %s\n[E] Set price") % [pname, n, Money.fmt(Inventory.get_price(pid))]
	if _target is CaseBox:
		var c := _target as CaseBox
		if carried and not _cart_room():
			return tr("[G] Drop the case you carry first") if tool == null else tr("The %s is full") % tr(tool._label())
		return tr("%s  ·  %d units\n[E] Pick up") % [tr(ProductVisuals.product(c.product_id()).get("name", "Empty case")), c.units_left()]
	if _target is Customer:
		return tr("[E] Help the customer") if (_target as Customer).is_asking() else ""
	if _target is Interactable:
		return "[E] %s" % tr((_target as Interactable).prompt(self))
	return ""


func _primary(repeat: bool = false) -> void:
	if _target is Fixture and _target_slot != "":
		if carried:
			_stock_one(repeat)
		elif not repeat:
			var pid: String = Inventory.get_slot(_target_slot).get("product_id", "")
			if pid != "":
				if has_gun:
					_gun_label(pid)
				else:
					request_price_editor.emit(pid)
		return
	if repeat:
		return
	if _target is CaseBox and (carried == null or _cart_room()):
		pick_up(_target as CaseBox)
	elif _target is Customer:
		(_target as Customer).help()
	elif _target is Interactable:
		(_target as Interactable).interact(self)


func _secondary(_repeat: bool = false) -> void:
	if has_gun and carried == null and _target is Fixture and _target_slot != "":
		var gpid: String = Inventory.get_slot(_target_slot).get("product_id", "")
		if gpid != "":
			request_price_editor.emit(gpid)
		return
	if carried and _target is Fixture and _target_slot != "":
		var got := Inventory.take_from_slot_to_case(_target_slot, carried.case_id, 1)
		if got > 0:
			Sfx.play_random("item_pick", 2, carried.global_position, -6.0)
			carried.refresh()


func _stock_one(repeat: bool) -> void:
	var f := _target as Fixture
	var pid := carried.product_id()
	if pid == "" or carried.units_left() == 0:
		if not repeat:
			message.emit(tr("This case is empty. Take it to the bin by the back door."))
		return
	var prod := ProductVisuals.product(pid)
	var slot: Dictionary = Inventory.get_slot(_target_slot)
	if prod.get("shelf_type", "") != f.def["shelf_type"]:
		if not repeat:
			message.emit(tr("%s goes on a %s, not a %s.") % [tr(prod.get("name", pid)), tr(prod.get("shelf_type", "")), tr(f.def["shelf_type"])])
			Sfx.play("error_buzz", Vector3.INF, -12.0)
			_pulse = 1.0
			_pulse_col = Color(1.0, 0.35, 0.3)
		return
	var spid: String = slot.get("product_id", "")
	if spid != "" and spid != pid and not (slot.get("units", []) as Array).is_empty():
		if not repeat:
			message.emit(tr("This slot already holds %s.") % tr(ProductVisuals.product(spid).get("name", spid)))
		return
	var placed := Inventory.place_from_case(_target_slot, carried.case_id, 1)
	if placed > 0:
		var kind: String = prod.get("visual", {}).get("kind", "box_small")
		var snd := "item_place_1" if kind.begins_with("can") else ("item_place_2" if kind.begins_with("bottle") else ("item_place_4" if kind == "bag" else "item_place_3"))
		Sfx.play(snd, f.slot_global_center(_target_slot), -4.0)
		carried.refresh()
		_pulse = 1.0
		_pulse_col = Color(0.5, 1.0, 0.6)
		if repeat == false:
			camera.position.y -= 0.012
	elif not repeat:
		message.emit(tr("No more room in this slot."))


func pick_up(c: CaseBox) -> void:
	if carried and tool != null:
		if not _cart_room():
			message.emit(tr("The %s is full.") % tr(tool._label()))
			return
	carried = c
	c.set_carried(true)
	c.reparent(get_tree().current_scene)
	if tool != null:
		cart.append(c)
		_sel = cart.size() - 1
	Sfx.play_random("box_pickup", 2, c.global_position, -4.0)
	_pulse = 1.0
	_pulse_col = Color(0.6, 0.9, 1.0)


# ---------------- handling gear ----------------
func carry_load() -> int:
	if tool != null:
		return cart.size()
	return 1 if carried else 0


## Heavier loads slow you down: one case in hand -12%, a full trolley about -20% on top of its wheels.
func carry_speed_factor() -> float:
	var k := 1.0
	if tool != null:
		k = tool.speed_factor() - 0.03 * float(cart.size())
	elif carried:
		k = 0.88
	if carried and carried.units_left() > 0:
		k -= 0.02 * float(carry_load())
	return maxf(k, 0.45)


func _cart_room() -> bool:
	return tool != null and cart.size() < tool.capacity()


func cycle_case(dir: int) -> void:
	if tool == null or cart.size() < 2:
		return
	_sel = posmod(_sel + dir, cart.size())
	carried = cart[_sel]
	Sfx.play("item_pick_1", global_position, -10.0)
	_pulse = 1.0
	_pulse_col = Color(1.0, 0.95, 0.5)


func take_tool(t: CarryTool) -> void:
	if t.tool_kind == "gun":
		has_gun = true
		t.held = true
		t.model.visible = false
		Sfx.play("price_gun", global_position, -4.0)
		message.emit(tr("Price-label gun ready: [E] on a shelf labels it at the market price, [RMB] opens the editor."))
		return
	if tool != null:
		message.emit(tr("Park your %s first.") % tr(tool._label()))
		return
	tool = t
	t.held = true
	t.collision_layer = 0
	cart.clear()
	if carried:
		cart.append(carried)
		_sel = 0
	Sfx.play("basket_pickup", global_position, -4.0)
	message.emit(tr("You took the %s. [Wheel / C] switches the case in use, [G] drops it.") % tr(t._label()))


func release_tool(t: CarryTool) -> void:
	if t.tool_kind == "gun":
		has_gun = false
		t.held = false
		t.model.visible = true
		return
	if t != tool:
		return
	if not cart.is_empty():
		message.emit(tr("Unload the %s first ([G] drops the selected case).") % tr(t._label()))
		return
	tool = null
	t.park()
	Sfx.play("basket_pickup", global_position, -8.0)


func _update_tool(delta: float) -> void:
	var yaw := Basis(Vector3.UP, rotation.y)
	var want := Transform3D(yaw, global_position + yaw * Vector3(0, 0, -0.95))
	tool.global_transform = tool.global_transform.interpolate_with(want, minf(1.0, delta * 14.0))
	for i in cart.size():
		var c := cart[i]
		var local := tool.slot_xf(i)
		if i == _sel:
			local.origin.y += 0.04 + _pulse * 0.05
		c.global_transform = c.global_transform.interpolate_with(tool.global_transform * local, minf(1.0, delta * 18.0))


func _gun_label(pid: String) -> void:
	var cents := Market.reference_price(pid)
	Inventory.set_price(pid, cents)
	Sfx.play("price_gun", global_position, -2.0)
	_pulse = 1.0
	_pulse_col = Color(0.5, 1.0, 0.6)
	message.emit(tr("Labelled %s at %s") % [tr(ProductVisuals.product(pid).get("name", pid)), Money.fmt(cents)])


func _forget_case(c: CaseBox) -> void:
	cart.erase(c)
	_sel = clampi(_sel, 0, maxi(cart.size() - 1, 0))
	carried = cart[_sel] if (tool != null and not cart.is_empty()) else null


func drop_case() -> void:
	if carried == null:
		return
	var c := carried
	_forget_case(c)
	var space := get_world_3d().direct_space_state
	var from := global_position + (-global_transform.basis.z) * 0.9 + Vector3(0, 1.2, 0)
	var q := PhysicsRayQueryParameters3D.create(from, from + Vector3(0, -3, 0), 1)
	q.exclude = [get_rid()]
	var hit := space.intersect_ray(q)
	var p: Vector3 = hit.get("position", global_position + (-global_transform.basis.z) * 0.9)
	c.global_transform = Transform3D(Basis(Vector3.UP, rotation.y), p)
	c.set_carried(false)
	Sfx.play_random("box_drop", 3, p, -2.0)


func discard_carried() -> void:
	if carried == null:
		return
	var id := carried.case_id
	var old := carried
	_forget_case(old)
	old.queue_free()
	Inventory.remove_case(id)
	Sfx.play("box_flatten", global_position, -4.0)
