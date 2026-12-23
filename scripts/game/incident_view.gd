class_name IncidentView
extends Node3D
## World side of spills, shoplifting, security cameras and the weekly flyer.
## The simulation (Incidents / Promotions autoloads) decides; this node shows it and reports to the player.

signal message(text: String)

var store: Dictionary
var director: CustomerDirector
var staff: StaffDirector
var _spills := {}          # id -> Node3D
var _cams: Array[Node3D] = []
var _flyer: Node3D
var _flyer_label: Label3D
var _poll := 0.0
var _slip_t := 0.0


func setup(p_store: Dictionary, p_director: CustomerDirector, p_staff: StaffDirector) -> IncidentView:
	store = p_store
	director = p_director
	staff = p_staff
	name = "IncidentView"
	Sim.incidents.theft_attempt.connect(_on_theft)
	Sim.incidents.spill_spawned.connect(func(id: int, pos: Vector3) -> void:
		_add_spill(id, pos)
		Sfx.play("spill", pos, -2.0)
		message.emit(tr("Something was spilled in the store. Clean it up before someone slips.")))
	Sim.incidents.spill_cleaned.connect(_remove_spill)
	Sim.promotions.flyer_published.connect(func(_d: Dictionary) -> void:
		_update_flyer()
		Sfx.play("flyer_rustle", Vector3(-5.0, 1.5, 4.9)))
	Sim.promotions.flyer_expired.connect(_update_flyer)
	_build_cameras()
	_build_flyer()
	return self


func _process(delta: float) -> void:
	_poll -= delta
	if _poll <= 0.0:
		_poll = 0.5
		_sync_spills()
		for c in _cams:
			c.visible = Sim.incidents.camera
		_update_flyer()
	_slip_t -= delta
	if _slip_t <= 0.0:
		_slip_t = 0.25
		_check_slips()


# ---------------- spills ----------------
func _sync_spills() -> void:
	var live := {}
	for s: Dictionary in Sim.incidents.spills():
		live[int(s["id"])] = s["position"]
		if not _spills.has(int(s["id"])):
			_add_spill(int(s["id"]), s["position"])
	for id: int in _spills.keys():
		if not live.has(id):
			_remove_spill(id)


func _add_spill(id: int, pos: Vector3) -> void:
	if _spills.has(id):
		return
	var n := Node3D.new()
	n.name = "Spill_%d" % id
	n.position = Vector3(pos.x, 0.0, pos.z)
	add_child(n)
	var puddle_glb := "res://assets/props/spill_puddle.glb"
	var puddle := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.42
	cm.bottom_radius = 0.42
	cm.height = 0.006
	puddle.mesh = cm
	puddle.position.y = 0.004
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.85, 0.9, 0.98, 0.55)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.roughness = 0.05
	m.metallic_specular = 1.0
	puddle.material_override = m
	puddle.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	puddle.scale = Vector3(1.0, 1.0, randf_range(0.7, 1.0))
	if ResourceLoader.exists(puddle_glb):
		puddle.queue_free()
		var pg := (load(puddle_glb) as PackedScene).instantiate() as Node3D
		pg.rotation.y = randf() * TAU
		n.add_child(pg)
	else:
		n.add_child(puddle)
	var sign_path := "res://assets/props/wet_floor_sign.glb"
	if ResourceLoader.exists(sign_path):
		var sg := (load(sign_path) as PackedScene).instantiate() as Node3D
		sg.position = Vector3(0.45, 0, 0.1)
		sg.rotation.y = randf_range(-0.6, 0.6)
		n.add_child(sg)
	else:
		var cone := MeshInstance3D.new()
		var cc := CylinderMesh.new()
		cc.top_radius = 0.02
		cc.bottom_radius = 0.16
		cc.height = 0.5
		cone.mesh = cc
		cone.position = Vector3(0.45, 0.25, 0.1)
		var cm2 := StandardMaterial3D.new()
		cm2.albedo_color = Color(1.0, 0.85, 0.1)
		cone.material_override = cm2
		n.add_child(cone)
	var it := Interactable.new().setup("spill", "Mop up the spill", Vector3(0.9, 0.4, 0.9))
	it.collision_layer = 2   # interaction ray only: a puddle is never a wall
	it.used.connect(func(_p: Node) -> void:
		if Sim.incidents.clean_spill(id):
			Sfx.play("mop", n.global_position, -4.0))
	n.add_child(it)
	_spills[id] = n


func _remove_spill(id: int) -> void:
	var n: Node3D = _spills.get(id)
	_spills.erase(id)
	if n and is_instance_valid(n):
		n.queue_free()


## Customers who walk through a mess slip (rating hit handled by Incidents).
func _check_slips() -> void:
	if _spills.is_empty() or director == null:
		return
	for c: Customer in director.active:
		if not is_instance_valid(c):
			continue
		for id: int in _spills:
			var n: Node3D = _spills[id]
			if is_instance_valid(n) and c.global_position.distance_to(n.global_position) < 0.45:
				if Sim.incidents.slip(id):
					c.slip()
					message.emit(tr("A customer slipped on a spill! Mop it up before it hurts your rating."))
				break


# ---------------- theft ----------------
func _on_theft(visit_id: String, product_id: String, stopped: bool) -> void:
	var c := director.find_visit(visit_id) if director else null
	var pname := tr(String(ProductVisuals.product(product_id).get("name", product_id)))
	if stopped:
		var g := staff.guard() if staff else null
		if c:
			c.caught(g != null)
		if g and c:
			g.chase(c)
	else:
		Sfx.play("shoplift_alarm", Vector3.INF, -2.0)
		message.emit(tr("A shoplifter got away with %s!") % pname)


# ---------------- cameras ----------------
func _build_cameras() -> void:
	var spots: Array = [[Vector3(-5.6, 3.0, 4.6), PI * 0.75], [Vector3(5.6, 3.0, -4.6), -PI * 0.25], [Vector3(11.5, 3.0, 4.6), PI * 0.75]]
	for s: Array in spots:
		var n := Node3D.new()
		n.position = s[0]
		n.rotation.y = s[1]
		n.visible = false
		add_child(n)
		var glb := "res://assets/props/security_camera.glb"
		if ResourceLoader.exists(glb):
			n.add_child((load(glb) as PackedScene).instantiate())
		else:
			var body := MeshInstance3D.new()
			var bm := BoxMesh.new()
			bm.size = Vector3(0.12, 0.12, 0.3)
			body.mesh = bm
			body.rotation.x = 0.35
			body.material_override = Mats.get_mat("plastic_black")
			n.add_child(body)
			var lens := MeshInstance3D.new()
			var sm := SphereMesh.new()
			sm.radius = 0.04
			sm.height = 0.08
			lens.mesh = sm
			lens.position = Vector3(0, -0.04, 0.15)
			lens.material_override = Mats.get_mat("led")
			n.add_child(lens)
		_cams.append(n)


# ---------------- flyer ----------------
func _build_flyer() -> void:
	_flyer = Node3D.new()
	_flyer.position = Vector3(-5.0, 1.5, 4.97)
	_flyer.rotation.y = PI
	_flyer.visible = false
	add_child(_flyer)
	var q := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(0.8, 1.1)
	q.mesh = qm
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(1.0, 0.9, 0.35)
	m.roughness = 0.7
	q.material_override = m
	_flyer.add_child(q)
	_flyer_label = Label3D.new()
	_flyer_label.font_size = 36
	_flyer_label.pixel_size = 0.0018
	_flyer_label.modulate = Color(0.55, 0.05, 0.05)
	_flyer_label.outline_size = 0
	_flyer_label.position.z = 0.004
	_flyer_label.width = 420
	_flyer_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_flyer.add_child(_flyer_label)


func _update_flyer() -> void:
	var act: Dictionary = Sim.promotions.active()
	_flyer.visible = not act.is_empty()
	if act.is_empty():
		return
	var lines := PackedStringArray([tr("WEEKLY DEALS")])
	for pid: String in act:
		var nm := String(ProductVisuals.product(pid).get("name", pid))
		lines.append("-%d%%  %s" % [Sim.promotions.discount_percent(pid), tr(nm)])
	var txt := "\n".join(lines)
	if _flyer_label.text != txt:
		_flyer_label.text = txt
