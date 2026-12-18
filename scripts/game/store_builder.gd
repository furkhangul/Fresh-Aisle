class_name StoreBuilder
extends RefCounted
## Builds the M1 store: shell, street, fixtures, checkout, office, navigation.
## Sales floor x[-6,6] z[-5,5]; backroom x[0,6] z[-9,-5]; street to +Z. Ceiling 3.2 m.

const H := 3.2
const WALL_T := 0.2

var root: Node3D
var nav: NavigationRegion3D
var refs := {}


func build(parent: Node3D) -> Dictionary:
	root = Node3D.new()
	root.name = "Store"
	parent.add_child(root)
	nav = NavigationRegion3D.new()
	nav.name = "Nav"
	root.add_child(nav)
	refs = {"fixtures": {}, "lights": [], "neon": [], "doors": []}
	_floors()
	_walls()
	_ceiling_and_lights()
	_street()
	_fixtures()
	_checkout()
	_office()
	_signage()
	refs["entry"] = Vector3(-2.4, 0, 3.6)
	refs["exit"] = Vector3(-9.0, 0, 6.6)
	refs["spawn_left"] = Vector3(-12.0, 0, 6.6)
	refs["spawn_right"] = Vector3(12.0, 0, 6.6)
	refs["dock"] = Vector3(1.4, 0, -7.4)
	refs["player_start"] = Vector3(3.0, 0, -6.6)
	refs["radio"] = Vector3(0, 2.9, 0)
	refs["cleanliness"] = 1.0
	_bake_nav()
	return refs


# ---------------- helpers ----------------
func _solid(size: Vector3, pos: Vector3, mat: Material, parent: Node3D = null, collide := true) -> MeshInstance3D:
	var p := parent if parent else nav
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size
	mi.mesh = b
	mi.material_override = mat
	if collide:
		var body := StaticBody3D.new()
		body.collision_layer = 1
		body.position = pos
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = size
		cs.shape = bs
		body.add_child(cs)
		body.add_child(mi)
		p.add_child(body)
	else:
		mi.position = pos
		p.add_child(mi)
	return mi


func _glb(path: String, pos: Vector3, rot_y := 0.0, parent: Node3D = null) -> Node3D:
	if not ResourceLoader.exists(path):
		return null
	var n := (load(path) as PackedScene).instantiate() as Node3D
	n.position = pos
	n.rotation.y = rot_y
	(parent if parent else root).add_child(n)
	return n


# ---------------- shell ----------------
func _floors() -> void:
	_solid(Vector3(12, 0.1, 10.6), Vector3(0, -0.05, 0.3), Mats.get_mat("floor_tiles"))
	_solid(Vector3(6, 0.1, 4), Vector3(3, -0.05, -7), Mats.get_mat("floor_concrete"))
	# skirting stripe for a finished look
	_solid(Vector3(12, 0.12, 0.02), Vector3(0, 0.06, -4.89), Mats.get_mat("wall_accent"), null, false)


func _walls() -> void:
	var paint := Mats.get_mat("wall_paint")
	var brick := Mats.get_mat("brick")
	# back wall of sales floor (z = -5), doorway to backroom at x 3.9..5.1
	_solid(Vector3(9.9, H, WALL_T), Vector3(-1.05, H * 0.5, -5.1), paint)
	_solid(Vector3(0.9, H, WALL_T), Vector3(5.55, H * 0.5, -5.1), paint)
	_solid(Vector3(1.2, H - 2.3, WALL_T), Vector3(4.5, 2.3 + (H - 2.3) * 0.5, -5.1), paint)
	# side walls
	_solid(Vector3(WALL_T, H, 10.2), Vector3(-6.1, H * 0.5, 0), paint)
	_solid(Vector3(WALL_T, H, 14.2), Vector3(6.1, H * 0.5, -2), paint)
	# backroom walls
	_solid(Vector3(WALL_T, H, 4), Vector3(-0.1, H * 0.5, -7), paint)
	_solid(Vector3(3.6, H, WALL_T), Vector3(1.6, H * 0.5, -9.1), paint)
	_solid(Vector3(1.0, H, WALL_T), Vector3(5.6, H * 0.5, -9.1), paint)
	_solid(Vector3(1.6, H - 2.4, WALL_T), Vector3(4.2, 2.4 + (H - 2.4) * 0.5, -9.1), paint)
	# back door (closed roller door, visual only)
	_solid(Vector3(1.6, 2.4, 0.08), Vector3(4.2, 1.2, -9.15), Mats.get_mat("steel_dark"), null, true)
	# exterior skin
	_solid(Vector3(6.3, H + 0.6, 0.1), Vector3(-3.05, (H + 0.6) * 0.5, -5.25), brick, null, false)
	_solid(Vector3(0.1, H + 0.6, 10.4), Vector3(-6.25, (H + 0.6) * 0.5, 0), brick, null, false)
	_solid(Vector3(0.1, H + 0.6, 14.4), Vector3(6.25, (H + 0.6) * 0.5, -2), brick, null, false)
	_solid(Vector3(6.4, H + 0.6, 0.1), Vector3(3, (H + 0.6) * 0.5, -9.25), brick, null, false)
	# front facade (z = 5): low wall, glass, header; door gap x -3.2..-1.6
	var low := 0.55
	for seg: Array in [[-6.2, -3.2], [-1.6, 6.2]]:
		var w: float = seg[1] - seg[0]
		var cx: float = (seg[0] + seg[1]) * 0.5
		_solid(Vector3(w, low, 0.3), Vector3(cx, low * 0.5, 5.1), brick)
		var g := _solid(Vector3(w, 2.1, 0.04), Vector3(cx, low + 1.05, 5.1), Mats.get_mat("window_glass"))
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for mx in range(int(ceil(w / 2.0)) + 1):
			var x: float = minf(seg[0] + mx * 2.0, seg[1])
			_solid(Vector3(0.08, 2.1, 0.12), Vector3(x, low + 1.05, 5.1), Mats.get_mat("door_frame"), null, false)
	_solid(Vector3(12.4, H - 2.65, 0.3), Vector3(0, 2.65 + (H - 2.65) * 0.5, 5.1), brick)
	_solid(Vector3(12.4, 0.6, 0.3), Vector3(0, H + 0.3, 5.1), brick, null, false)
	# sliding door
	var door := Node3D.new()
	door.position = Vector3(-2.4, 0, 5.1)
	root.add_child(door)
	var pl := _solid(Vector3(0.8, 2.6, 0.04), Vector3(-0.4, 1.3, 0), Mats.get_mat("window_glass"), door, false)
	var pr := _solid(Vector3(0.8, 2.6, 0.04), Vector3(0.4, 1.3, 0), Mats.get_mat("window_glass"), door, false)
	for p in [pl, pr]:
		var frame := MeshInstance3D.new()
		var fm := BoxMesh.new()
		fm.size = Vector3(0.82, 0.06, 0.06)
		frame.mesh = fm
		frame.position.y = -1.27
		frame.material_override = Mats.get_mat("door_frame")
		p.add_child(frame)
	refs["doors"].append({"node": door, "l": pl, "r": pr, "open": 0.0})


func _ceiling_and_lights() -> void:
	_solid(Vector3(12.4, 0.1, 10.4), Vector3(0, H + 0.05, 0), Mats.get_mat("ceiling"), null, false)
	_solid(Vector3(6.4, 0.1, 4.4), Vector3(3, H + 0.05, -7), Mats.get_mat("ceiling"), null, false)
	for x in [-4.0, 0.0, 4.0]:
		for z in [-2.6, 1.4]:
			_light_panel(Vector3(x, H - 0.02, z), 1.0)
	_light_panel(Vector3(2.0, H - 0.02, -7.0), 0.7)
	_light_panel(Vector3(4.6, H - 0.02, -7.6), 0.6)


func _light_panel(p: Vector3, energy: float) -> void:
	var glb := _glb("res://assets/props/ceiling_light.glb", p - Vector3(0, 0.05, 0), 0.0, nav)
	if glb == null:
		_solid(Vector3(1.2, 0.04, 0.3), p, Mats.get_mat("light_panel"), null, false)
	var l := OmniLight3D.new()
	l.position = p - Vector3(0, 0.35, 0)
	l.omni_range = 6.0
	l.omni_attenuation = 0.9
	l.light_energy = 1.25 * energy
	l.light_color = Color(1.0, 0.97, 0.92)
	l.light_specular = 0.4
	l.shadow_enabled = false
	root.add_child(l)
	refs["lights"].append(l)


func _street() -> void:
	# sidewalk is navigable (customers arrive along it); road and buildings are decoration
	_solid(Vector3(30, 0.15, 3.6), Vector3(0, -0.075 + 0.07, 6.95), Mats.get_mat("sidewalk"))
	_solid(Vector3(30, 0.05, 0.25), Vector3(0, 0.12, 8.75), Mats.get_mat("floor_concrete"), null, false)
	var deco := Node3D.new()
	deco.name = "Street"
	root.add_child(deco)
	_solid(Vector3(80, 0.1, 9), Vector3(0, -0.05, 13.3), Mats.get_mat("asphalt"), deco, false)
	_solid(Vector3(80, 0.12, 4), Vector3(0, 0.0, 19.8), Mats.get_mat("sidewalk"), deco, false)
	_solid(Vector3(80, 0.1, 80), Vector3(0, -0.12, -20), Mats.get_mat("floor_concrete"), deco, false)
	for i in 8:
		var x := -26.0 + i * 7.4
		var dash := _solid(Vector3(2.4, 0.01, 0.15), Vector3(x, 0.005, 13.3), Mats.get_mat("counter_top"), deco, false)
		dash.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# facades across the street
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var x := -30.0
	while x < 30.0:
		var w := rng.randf_range(6.0, 9.0)
		var h := rng.randf_range(7.0, 16.0)
		var placed := _glb("res://assets/building/facade_%s.glb" % ("a" if rng.randf() < 0.5 else "b"), Vector3(x + w * 0.5, 0, 23.0), PI, deco)
		if placed == null:
			var m := StandardMaterial3D.new()
			m.albedo_color = Color.from_hsv(rng.randf_range(0.02, 0.12), rng.randf_range(0.15, 0.4), rng.randf_range(0.55, 0.85))
			m.roughness = 0.9
			_solid(Vector3(w - 0.2, h, 6), Vector3(x + w * 0.5, h * 0.5, 25.0), m, deco, false)
			for fy in range(1, int(h / 3.0)):
				for fx in range(int(w / 2.0)):
					var win := _solid(Vector3(1.0, 1.4, 0.05), Vector3(x + 1.2 + fx * 2.0, fy * 3.0, 21.97), Mats.get_mat("window_glass"), deco, false)
					win.set_meta("lit", rng.randf())
					refs["neon"].append(win)
		x += w
	# street lamps along our sidewalk
	for lx in [-9.0, 0.0, 9.0]:
		var placed := _glb("res://assets/building/street_lamp.glb", Vector3(lx, 0.07, 8.4), 0.0, deco)
		if placed == null:
			_solid(Vector3(0.12, 4.5, 0.12), Vector3(lx, 2.25, 8.4), Mats.get_mat("steel_dark"), deco, false)
			_solid(Vector3(0.6, 0.12, 0.3), Vector3(lx, 4.5, 8.2), Mats.get_mat("steel_dark"), deco, false)
		var sl := SpotLight3D.new()
		sl.position = Vector3(lx, 4.4, 8.1)
		sl.rotation_degrees = Vector3(-90, 0, 0)
		sl.spot_range = 9.0
		sl.spot_angle = 55.0
		sl.light_color = Color(1.0, 0.82, 0.55)
		sl.light_energy = 0.0
		sl.shadow_enabled = false
		deco.add_child(sl)
		refs["lights_street"] = refs.get("lights_street", []) + [sl]


# ---------------- fixtures ----------------
func _fixture(kind: String, fname: String, pos: Vector3, rot: float) -> Fixture:
	var f := Fixture.new()
	f.position = pos
	f.rotation.y = rot
	nav.add_child(f)
	f.setup(kind, fname)
	refs["fixtures"][fname] = f
	return f


func _fixtures() -> void:
	_fixture("shelf", "W1", Vector3(-5.0, 0, -4.68), 0)
	_fixture("shelf", "W2", Vector3(-2.95, 0, -4.68), 0)
	_fixture("fridge", "F1", Vector3(-1.05, 0, -4.58), 0)
	_fixture("fridge", "F2", Vector3(0.45, 0, -4.58), 0)
	_fixture("freezer", "Z1", Vector3(2.4, 0, -4.48), 0)
	_fixture("shelf", "A1", Vector3(-3.35, 0, -0.9), 0)
	_fixture("shelf", "A2", Vector3(-3.35, 0, -1.52), PI)
	_fixture("shelf", "B1", Vector3(-1.25, 0, -0.9), 0)
	_fixture("shelf", "B2", Vector3(-1.25, 0, -1.52), PI)
	_fixture("shelf", "C1", Vector3(1.6, 0, -0.9), 0)
	_fixture("shelf", "C2", Vector3(1.6, 0, -1.52), PI)
	_fixture("produce", "P1", Vector3(-5.5, 0, 2.2), PI * 0.5)
	_fixture("bakery", "K1", Vector3(-5.7, 0, -0.35), PI * 0.5)
	_fixture("shelf", "E1", Vector3(5.68, 0, 0.0), -PI * 0.5)


func _checkout() -> void:
	var co := CheckoutCounter.new()
	co.position = Vector3(3.0, 0, 2.7)
	nav.add_child(co)
	co.build()
	refs["checkout"] = co


func _office() -> void:
	var off := Node3D.new()
	off.name = "Office"
	nav.add_child(off)
	# desk + computer (faces -X, player stands at x ~ 4.7)
	var desk := _glb("res://assets/props/computer_desk.glb", Vector3(5.55, 0, -6.6), -PI * 0.5, off)
	if desk == null:
		_solid(Vector3(0.7, 0.76, 1.4), Vector3(5.6, 0.38, -6.6), Mats.get_mat("wood"), off)
		_solid(Vector3(0.06, 0.4, 0.62), Vector3(5.75, 1.0, -6.6), Mats.get_mat("plastic_black"), off, false)
		var scr := _solid(Vector3(0.01, 0.34, 0.56), Vector3(5.715, 1.0, -6.6), Mats.get_mat("led"), off, false)
		scr.material_override = _screen_mat()
	var comp := Interactable.new().setup("computer", "Use computer  (order stock)", Vector3(0.8, 1.4, 1.4))
	comp.position = Vector3(5.55, 0, -6.6)
	off.add_child(comp)
	refs["computer"] = comp
	# trash bin
	var bin := Interactable.new().setup("trash", "Throw away empty case", Vector3(0.6, 0.9, 0.6))
	bin.position = Vector3(0.6, 0, -5.7)
	off.add_child(bin)
	if _glb("res://assets/props/trash_bin.glb", Vector3.ZERO, 0.0, bin) == null:
		var tb := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.28
		cm.bottom_radius = 0.24
		cm.height = 0.85
		tb.mesh = cm
		tb.position.y = 0.425
		tb.material_override = Mats.get_mat("counter")
		bin.add_child(tb)
	refs["trash"] = bin
	# storage racks and pallet for deliveries
	for i in 2:
		var p := Vector3(2.0 + i * 2.1, 0, -8.7)
		if _glb("res://assets/props/storage_rack.glb", p, 0.0, off) == null:
			for lv in 4:
				_solid(Vector3(2.0, 0.04, 0.6), p + Vector3(0, 0.2 + lv * 0.6, 0), Mats.get_mat("steel_dark"), off, lv == 0)
			for sx in [-0.98, 0.98]:
				_solid(Vector3(0.05, 2.2, 0.05), p + Vector3(sx, 1.1, 0.28), Mats.get_mat("steel_dark"), off, false)
	if _glb("res://assets/props/pallet.glb", refs.get("dock", Vector3(1.4, 0, -7.4)), 0.0, off) == null:
		_solid(Vector3(1.2, 0.14, 1.0), Vector3(1.4, 0.07, -7.4), Mats.get_mat("wood"), off, false)


func _screen_mat() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.1, 0.3, 0.25)
	m.emission_enabled = true
	m.emission = Color(0.3, 0.9, 0.7)
	m.emission_energy_multiplier = 0.8
	return m


func _signage() -> void:
	var sign_node := _glb("res://assets/building/store_sign.glb", Vector3(0, H + 0.05, 5.3), 0.0)
	if sign_node == null:
		_solid(Vector3(5.0, 0.8, 0.15), Vector3(0, H + 0.45, 5.3), Mats.get_mat("brand"), null, false)
	var l := Label3D.new()
	l.text = "FRESH AISLE"
	l.font_size = 140
	l.pixel_size = 0.004
	l.position = Vector3(0, H + 0.45, 5.39)
	l.modulate = Color(1, 0.98, 0.9)
	l.outline_size = 0
	root.add_child(l)
	refs["sign_label"] = l
	var sub := Label3D.new()
	sub.text = "groceries · fresh produce · bakery"
	sub.font_size = 48
	sub.pixel_size = 0.004
	sub.position = Vector3(0, H + 0.12, 5.39)
	sub.modulate = Color(0.85, 1, 0.9)
	root.add_child(sub)
	# open/closed sign on the door glass
	var oc := Label3D.new()
	oc.text = "CLOSED"
	oc.font_size = 64
	oc.pixel_size = 0.003
	oc.position = Vector3(-1.4, 1.7, 5.14)
	oc.modulate = Color(1, 0.3, 0.25)
	root.add_child(oc)
	refs["open_sign"] = oc
	# wall clock inside, above the fridges
	var clock := Label3D.new()
	clock.text = "07:00"
	clock.font_size = 96
	clock.pixel_size = 0.0035
	clock.position = Vector3(-0.3, 2.75, -4.98)
	clock.modulate = Color(0.95, 0.35, 0.25)
	root.add_child(clock)
	refs["wall_clock"] = clock


func _bake_nav() -> void:
	var nm := NavigationMesh.new()
	nm.cell_size = 0.1
	nm.cell_height = 0.05
	nm.agent_radius = 0.3
	nm.agent_height = 1.7
	nm.agent_max_climb = 0.25
	nm.agent_max_slope = 30.0
	nm.geometry_parsed_geometry_type = NavigationMesh.PARSED_GEOMETRY_STATIC_COLLIDERS
	nm.geometry_collision_mask = 1
	nm.filter_baking_aabb = AABB(Vector3(-16, -1, -10), Vector3(32, 4, 19.2))
	nav.navigation_mesh = nm
	var map := nav.get_world_3d().navigation_map
	NavigationServer3D.map_set_cell_size(map, 0.1)
	NavigationServer3D.map_set_cell_height(map, 0.05)
	nav.bake_navigation_mesh(false)
