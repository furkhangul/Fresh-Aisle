class_name StaffBody
extends CharacterBody3D
## A hired employee you can see: stocker (back room -> shelf), cleaner (mops spills), guard (patrols, stops thieves).
## Walks with a NavigationAgent3D. The economic effect happens through the Staff / Incidents autoloads when the
## body arrives (Staff.world_driven), never by teleporting stock.

enum S { IDLE, TO_CASE, TO_SHELF, PLACE, TO_SPILL, MOP, PATROL, LOOK, CHASE, HOLD, RETURN }

const ROLE_COLORS := {"stocker": Color(0.95, 0.62, 0.15), "cleaner": Color(0.25, 0.7, 0.95), "guard": Color(0.35, 0.4, 0.95)}
const SPEED := 1.4
const STUCK_SECONDS := 5.0

var role := ""
var store: Dictionary
var state := S.IDLE
var home := Vector3.ZERO
var waypoints: Array[Vector3] = []

var _agent: NavigationAgent3D
var _anim: AnimationPlayer
var _anim_names := {"idle": "", "walk": "", "pick": "", "talk": ""}
var _t := 0.0
var _think := 0.0
var _stuck := 0.0
var _last_pos := Vector3.ZERO
var _wp := 0
var _bubble: Label3D
var _bubble_t := 0.0
# stocker
var _job := {}
var _case_node: CaseBox
var _case_layer := 0
var _carry: Node3D
# cleaner
var _spill_id := 0
var _mop: Node3D
# guard
var _target: Customer


func setup(p_role: String, p_store: Dictionary, p_home: Vector3) -> StaffBody:
	role = p_role
	store = p_store
	home = p_home
	name = "Staff_%s" % role
	collision_layer = 0
	collision_mask = 1
	add_to_group("staff_bodies")
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.26
	cap.height = 1.7
	cs.shape = cap
	cs.position.y = 0.85
	add_child(cs)
	_agent = NavigationAgent3D.new()
	_agent.path_desired_distance = 0.45
	_agent.target_desired_distance = 0.5
	_agent.radius = 0.32
	_agent.avoidance_enabled = true
	_agent.max_speed = 1.8
	_agent.velocity_computed.connect(_on_velocity)
	add_child(_agent)
	_build_body()
	_bubble = Label3D.new()
	_bubble.position.y = 2.1
	_bubble.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_bubble.font_size = 40
	_bubble.pixel_size = 0.004
	_bubble.outline_size = 10
	_bubble.modulate = Color(1, 1, 1, 0)
	add_child(_bubble)
	position = p_home
	_last_pos = p_home
	return self


# ---------------- body ----------------
## Role model assets/characters/staff_<role>.glb or <role>.glb when present; otherwise the cashier model with a role hat and name tag.
func _build_body() -> void:
	var path := ""
	for cand in ["res://assets/characters/staff_%s.glb" % role, "res://assets/characters/%s.glb" % role]:
		if ResourceLoader.exists(cand):
			path = cand
			break
	var role_model := path != ""
	var anims := {}
	var f := FileAccess.open("res://assets/characters/manifest.json", FileAccess.READ)
	if f:
		var d: Variant = JSON.parse_string(f.get_as_text())
		if d is Dictionary:
			anims = (d as Dictionary).get("anims", {})
			if path == "":
				path = String((d as Dictionary).get("cashier", ""))
	if path != "" and ResourceLoader.exists(path):
		var m := (load(path) as PackedScene).instantiate()
		add_child(m)
		_anim = _find_anim(m)
		if _anim:
			for k: String in _anim_names:
				_anim_names[k] = String(anims.get(k, ""))
			_play("idle")
	else:
		var body := MeshInstance3D.new()
		var cap := CapsuleMesh.new()
		cap.radius = 0.24
		cap.height = 1.7
		body.mesh = cap
		body.position.y = 0.85
		body.material_override = Mats.get_mat("brand")
		add_child(body)
		role_model = false
	var col: Color = ROLE_COLORS.get(role, Color.WHITE)
	if not role_model:
		var hat := MeshInstance3D.new()
		var hm := BoxMesh.new()
		hm.size = Vector3(0.24, 0.06, 0.27)
		hat.mesh = hm
		hat.position = Vector3(0, 1.78, 0.0)
		var mat := StandardMaterial3D.new()
		mat.albedo_color = col
		mat.roughness = 0.7
		hat.material_override = mat
		add_child(hat)

	var tag := Label3D.new()
	tag.text = tr(role.capitalize())
	tag.font_size = 28
	tag.pixel_size = 0.003
	tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	tag.position.y = 1.98
	tag.modulate = col.lightened(0.4)
	tag.outline_size = 8
	add_child(tag)


func _find_anim(n: Node) -> AnimationPlayer:
	if n is AnimationPlayer:
		return n
	for c in n.get_children():
		var r := _find_anim(c)
		if r:
			return r
	return null


func _play(k: String) -> void:
	if _anim == null:
		return
	var a: String = _anim_names.get(k, "")
	if a == "" or not _anim.has_animation(a):
		return
	if _anim.current_animation != a:
		_anim.play(a, 0.25)


func say(t: String, secs := 2.2) -> void:
	_bubble.text = t
	_bubble_t = secs
	_bubble.modulate.a = 1.0


# ---------------- movement ----------------
func go(p: Vector3) -> void:
	var map := get_world_3d().navigation_map
	_agent.target_position = NavigationServer3D.map_get_closest_point(map, p)
	_stuck = 0.0
	_last_pos = global_position


func arrived() -> bool:
	return _agent.is_navigation_finished()


func _physics_process(delta: float) -> void:
	if Clock.paused:
		velocity = Vector3.ZERO
		return
	if not _agent.is_navigation_finished():
		var dir := _agent.get_next_path_position() - global_position
		dir.y = 0
		var v := dir.normalized() * SPEED if dir.length() > 0.01 else Vector3.ZERO
		if _agent.avoidance_enabled:
			_agent.velocity = v
		else:
			_on_velocity(v)
		_stuck += delta
		if global_position.distance_to(_last_pos) > 0.3:
			_stuck = 0.0
			_last_pos = global_position
		if _stuck > STUCK_SECONDS:
			_stuck = 0.0
			_give_up()
	else:
		_on_velocity(Vector3.ZERO)
	_bubble_t = maxf(_bubble_t - delta, 0.0)
	if _bubble_t <= 0.0 and _bubble.modulate.a > 0.0:
		_bubble.modulate.a = maxf(_bubble.modulate.a - delta * 2.0, 0.0)
	_tick(delta)


func _on_velocity(v: Vector3) -> void:
	velocity = Vector3(v.x, velocity.y - 9.8 * get_physics_process_delta_time(), v.z)
	if is_on_floor():
		velocity.y = 0.0
	move_and_slide()
	var flat := Vector2(v.x, v.z)
	if flat.length() > 0.1:
		rotation.y = lerp_angle(rotation.y, atan2(v.x, v.z), 0.15)
		_play("walk")
	elif state != S.PLACE and state != S.MOP:
		_play("idle")


func _face(p: Vector3) -> void:
	rotation.y = atan2(p.x - global_position.x, p.z - global_position.z)


## Could not get there: drop the job and go home.
func _give_up() -> void:
	_end_job()
	if state == S.RETURN or state == S.IDLE:
		# stuck even on the way home: step to the nearest walkable point
		var map := get_world_3d().navigation_map
		global_position = NavigationServer3D.map_get_closest_point(map, global_position)
	state = S.RETURN
	go(home)


# ---------------- brains ----------------
func _tick(delta: float) -> void:
	_t -= delta
	if Clock.sleeping:
		if state != S.IDLE and state != S.RETURN:
			_end_job()
			state = S.RETURN
			go(home)
		return
	match role:
		"stocker":
			_tick_stocker(delta)
		"cleaner":
			_tick_cleaner(delta)
		"guard":
			_tick_guard(delta)


func _tick_stocker(delta: float) -> void:
	match state:
		S.IDLE:
			_think -= delta
			if _think > 0.0:
				return
			_think = 1.5
			var job: Dictionary = Sim.staff.next_restock()
			if job.is_empty():
				return
			var st := store.get("state") as StoreState
			var node: CaseBox = st.case_node(job["case_id"]) if st else null
			var fx: Fixture = store["fixtures"].get(String(job["slot_id"]).split(":")[0])
			if node == null or fx == null or node.collision_layer == 0:
				return
			_job = job
			_case_node = node
			state = S.TO_CASE
			go(node.global_position + Vector3(0, 0, 0.5))
		S.TO_CASE:
			if not is_instance_valid(_case_node) or Inventory.get_case(_job["case_id"]).is_empty():
				_give_up()
			elif arrived() or global_position.distance_to(_case_node.global_position) < 1.0:
				_face(_case_node.global_position)
				_play("pick")
				_take_case()
				state = S.TO_SHELF
				go((store["fixtures"][String(_job["slot_id"]).split(":")[0]] as Fixture).approach_point(_job["slot_id"]))
		S.TO_SHELF:
			var fx: Fixture = store["fixtures"].get(String(_job["slot_id"]).split(":")[0])
			if fx == null:
				_give_up()
			elif arrived():
				_face(fx.slot_global_center(_job["slot_id"]))
				_play("pick")
				state = S.PLACE
				_t = 1.3
		S.PLACE:
			if _t <= 0.0:
				var moved: int = Sim.staff.complete_restock(_job["case_id"], _job["slot_id"])
				if moved > 0:
					Sfx.play("item_place_1", global_position, -6.0)
				_finish_case()
				_end_job()
				state = S.RETURN
				go(home)
		S.RETURN:
			if arrived():
				state = S.IDLE
				_think = 0.5


func _take_case() -> void:
	_case_layer = _case_node.collision_layer
	_case_node.collision_layer = 0
	_case_node.visible = false
	Sfx.play("box_pickup_1", global_position, -6.0)
	_carry = Node3D.new()
	_carry.position = Vector3(0, 0.95, 0.38)
	add_child(_carry)
	var glb := "res://assets/props/case_box.glb"
	if ResourceLoader.exists(glb):
		_carry.add_child((load(glb) as PackedScene).instantiate())
	else:
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = CaseBox.SIZE
		mi.mesh = bm
		mi.position.y = CaseBox.SIZE.y * 0.5
		mi.material_override = Mats.get_mat("cardboard")
		_carry.add_child(mi)


## Empty cases go to the bin; cases with units left are set back where they were.
func _finish_case() -> void:
	if not is_instance_valid(_case_node):
		return
	var id: String = _job["case_id"]
	var left := Inventory.get_case(id)
	if left.is_empty() or (left.get("units", []) as Array).is_empty():
		Inventory.remove_case(id)
		_case_node.queue_free()
	else:
		_case_node.visible = true
		_case_node.collision_layer = _case_layer
	_case_node = null


func _end_job() -> void:
	if is_instance_valid(_case_node):
		_case_node.visible = true
		_case_node.collision_layer = _case_layer if _case_layer != 0 else (1 | 2)
	_case_node = null
	_job = {}
	if _carry:
		_carry.queue_free()
		_carry = null
	if _mop:
		_mop.queue_free()
		_mop = null
	_spill_id = 0
	_target = null


func _tick_cleaner(delta: float) -> void:
	match state:
		S.IDLE:
			_think -= delta
			if _think > 0.0:
				return
			_think = 1.0
			var spills: Array[Dictionary] = Sim.incidents.spills()
			if spills.is_empty():
				return
			var best: Dictionary = spills[0]
			for s: Dictionary in spills:
				if global_position.distance_to(s["position"]) < global_position.distance_to(best["position"]):
					best = s
			_spill_id = int(best["id"])
			state = S.TO_SPILL
			go(best["position"] + Vector3(0, 0, 0.5))
		S.TO_SPILL:
			if not _spill_exists(_spill_id):
				_end_job()
				state = S.RETURN
				go(home)
			elif arrived():
				_face(_spill_pos(_spill_id))
				_play("pick")
				_attach_mop()
				state = S.MOP
				_t = 2.6
				Sfx.play("mop", global_position, -4.0)
		S.MOP:
			if _mop:
				_mop.rotation.z = sin(_t * 7.0) * 0.35
			if _t <= 0.0:
				Sim.incidents.clean_spill(_spill_id)
				_end_job()
				state = S.RETURN
				go(home)
		S.RETURN:
			if arrived():
				state = S.IDLE
				_think = 0.3


func _spill_exists(id: int) -> bool:
	for s: Dictionary in Sim.incidents.spills():
		if int(s["id"]) == id:
			return true
	return false


func _spill_pos(id: int) -> Vector3:
	for s: Dictionary in Sim.incidents.spills():
		if int(s["id"]) == id:
			return s["position"]
	return global_position


func _attach_mop() -> void:
	_mop = Node3D.new()
	_mop.position = Vector3(0.2, 0.0, 0.45)
	add_child(_mop)
	if ResourceLoader.exists("res://assets/props/broom_mop.glb"):
		_mop.add_child((load("res://assets/props/broom_mop.glb") as PackedScene).instantiate())
		return
	var handle := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.015
	cm.bottom_radius = 0.015
	cm.height = 1.2
	handle.mesh = cm
	handle.position.y = 0.6
	handle.material_override = Mats.get_mat("wood")
	_mop.add_child(handle)
	var head := MeshInstance3D.new()
	var hm := BoxMesh.new()
	hm.size = Vector3(0.3, 0.05, 0.12)
	head.mesh = hm
	head.position.y = 0.03
	head.material_override = Mats.get_mat("steel_white")
	_mop.add_child(head)


func _tick_guard(delta: float) -> void:
	match state:
		S.IDLE, S.RETURN:
			if waypoints.is_empty():
				return
			_wp = (_wp + 1) % waypoints.size()
			state = S.PATROL
			go(waypoints[_wp])
		S.PATROL:
			if arrived():
				state = S.LOOK
				_t = randf_range(2.0, 3.5)
				_play("idle")
		S.LOOK:
			if _t <= 0.0:
				state = S.IDLE
		S.CHASE:
			if _target == null or not is_instance_valid(_target):
				state = S.RETURN
				go(home)
				return
			_think -= delta
			if _think <= 0.0:
				_think = 0.4
				go(_target.global_position)
			if global_position.distance_to(_target.global_position) < 1.3:
				_face(_target.global_position)
				say(tr("Hey! Put that back."), 2.4)
				_play("talk")
				state = S.HOLD
				_t = 2.6
		S.HOLD:
			if _t <= 0.0:
				_target = null
				state = S.IDLE


## A thief was spotted: walk over and have a word.
func chase(c: Customer) -> void:
	if role != "guard" or state == S.CHASE or state == S.HOLD:
		return
	_target = c
	state = S.CHASE
	_think = 0.0
	say(tr("Stop right there!"), 1.8)
