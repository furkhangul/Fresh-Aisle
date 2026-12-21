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
	_annex()
	_signage()
	_decor()
	refs["entry"] = Vector3(-2.4, 0, 3.6)
	refs["exit"] = Vector3(-9.0, 0, 6.6)
	refs["spawn_left"] = Vector3(-12.0, 0, 6.6)
	refs["spawn_right"] = Vector3(12.0, 0, 6.6)
	refs["dock"] = Vector3(1.4, 0, -7.4)
	refs["player_start"] = Vector3(3.0, 0, -6.6)
	refs["radio"] = Vector3(0, 2.9, 0)
	refs["cleanliness"] = 1.0
	refs["builder"] = self
	refs["nav"] = nav
	_bake_nav()
	return refs


## Expansion annex (east of the sales floor): built once, switched on/off by ExpansionView.
func _annex() -> void:
	var view := ExpansionView.new()
	view.name = "ExpansionView"
	root.add_child(view)
	view.build(self)
	refs["expansion"] = view


## Re-bake the navigation mesh after the layout changed (expansion stages).
func rebake() -> void:
	_bake_nav()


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
	# The east wall of the sales floor is a "plug": ExpansionView removes it when the annex opens.
	var plug := Node3D.new()
	plug.name = "EastWallPlug"
	nav.add_child(plug)
	refs["east_plug"] = plug
	var paint := Mats.get_mat("wall_paint")
	var brick := Mats.get_mat("brick")
	# back wall of sales floor (z = -5), doorway to backroom at x 3.9..5.1
	_solid(Vector3(9.9, H, WALL_T), Vector3(-1.05, H * 0.5, -5.1), paint)
	_solid(Vector3(0.9, H, WALL_T), Vector3(5.55, H * 0.5, -5.1), paint)
	_solid(Vector3(1.2, H - 2.3, WALL_T), Vector3(4.5, 2.3 + (H - 2.3) * 0.5, -5.1), paint)
	# side walls
	_solid(Vector3(WALL_T, H, 10.2), Vector3(-6.1, H * 0.5, 0), paint)
	_solid(Vector3(WALL_T, H, 10.1), Vector3(6.1, H * 0.5, 0.05), paint, plug)
	_solid(Vector3(WALL_T, H, 4.1), Vector3(6.1, H * 0.5, -7.05), paint)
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
	_solid(Vector3(0.1, H + 0.6, 10.2), Vector3(6.25, (H + 0.6) * 0.5, 0.1), brick, plug, false)
	_solid(Vector3(0.1, H + 0.6, 4.2), Vector3(6.25, (H + 0.6) * 0.5, -7.1), brick, null, false)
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
	# Invisible kerb and street-end walls: the road is decoration, never walkable.
	for wall: Array in [[Vector3(32, 2.5, 0.3), Vector3(0, 1.25, 8.95)],
			[Vector3(0.3, 2.5, 4.2), Vector3(-15.2, 1.25, 6.9)], [Vector3(0.3, 2.5, 4.2), Vector3(15.2, 1.25, 6.9)]]:
		var wb := StaticBody3D.new()
		wb.collision_layer = 1
		var wc := CollisionShape3D.new()
		var wsh := BoxShape3D.new()
		wsh.size = wall[0]
		wc.shape = wsh
		wb.position = wall[1]
		wb.add_child(wc)
		root.add_child(wb)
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
	_neighbours(deco)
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
	f.set_meta("category", "")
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
	refs["checkouts"] = [co]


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
	var comp := Interactable.new().setup("computer", tr("Use computer  (order stock)"), Vector3(0.8, 1.4, 1.4))
	comp.position = Vector3(5.55, 0, -6.6)
	off.add_child(comp)
	refs["computer"] = comp
	# trash bin
	var bin := Interactable.new().setup("trash", tr("Throw away empty case"), Vector3(0.6, 0.9, 0.6))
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
	# design board: opens the decoration catalogue (store name, paint, floor, posters)
	var db := Interactable.new().setup("decor", tr("Decorate the store"), Vector3(0.12, 1.3, 1.0))
	db.position = Vector3(0.0, 0, -8.2)
	off.add_child(db)
	_solid(Vector3(0.05, 1.3, 1.0), Vector3(0.05, 0.9, -8.2), Mats.get_mat("wood"), off, false)
	_solid(Vector3(0.02, 1.1, 0.8), Vector3(0.09, 0.95, -8.2), Mats.get_mat("brand"), off, false)
	refs["decor_board"] = db
	# handling gear: trolley, pallet jack, price-label gun
	refs["tools"] = []
	for spec: Array in [["trolley", Vector3(4.4, 0, -5.8), PI], ["jack", Vector3(2.5, 0, -5.8), PI], ["gun", Vector3(3.5, 0, -5.4), 0.0]]:
		var ct := CarryTool.new().build(spec[0], spec[1], spec[2])
		off.add_child(ct)
		refs["tools"].append(ct)
	# storage racks and pallet for deliveries; StoreState fills rack levels when the pallet is full
	refs["dock_racks"] = []
	for i in 2:
		var p := Vector3(2.0 + i * 2.1, 0, -8.7)
		var levels: Array[float] = []
		var rack := _glb("res://assets/props/storage_rack.glb", p, 0.0, off)
		if rack == null:
			for lv in 4:
				_solid(Vector3(2.0, 0.04, 0.6), p + Vector3(0, 0.2 + lv * 0.6, 0), Mats.get_mat("steel_dark"), off, lv == 0)
				levels.append(0.22 + lv * 0.6)
			for sx in [-0.98, 0.98]:
				_solid(Vector3(0.05, 2.2, 0.05), p + Vector3(sx, 1.1, 0.28), Mats.get_mat("steel_dark"), off, false)
		else:
			for lv in 8:
				var e := rack.find_child("level_%d" % lv, true, false) as Node3D
				if e == null:
					break
				levels.append(e.position.y)
		refs["dock_racks"].append({"pos": p, "levels": levels})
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
	refs["sign_node"] = sign_node
	if sign_node:
		# The imported neon letters glow at 5.5x and clip to a white bar at night: take over the
		# emissive material so DayNight can cap it.
		for mi: Node in sign_node.find_children("*", "MeshInstance3D", true, false):
			var m3 := mi as MeshInstance3D
			for si in m3.mesh.get_surface_count():
				var sm := m3.get_active_material(si) as StandardMaterial3D
				if sm and sm.emission_enabled:
					var own := sm.duplicate() as StandardMaterial3D
					own.emission_energy_multiplier = 0.6
					m3.set_surface_override_material(si, own)
					refs["sign_mats"] = refs.get("sign_mats", []) + [own]
	if sign_node == null:
		_solid(Vector3(5.0, 0.8, 0.15), Vector3(0, H + 0.45, 5.3), Mats.get_mat("brand"), null, false)
		var l := Label3D.new()
		l.text = tr("FRESH AISLE")
		l.font_size = 140
		l.pixel_size = 0.004
		l.position = Vector3(0, H + 0.45, 5.39)
		l.modulate = Color(1, 0.98, 0.9)
		l.outline_size = 0
		root.add_child(l)
		refs["sign_label"] = l
		var sub := Label3D.new()
		sub.text = tr("groceries · fresh produce · bakery")
		sub.font_size = 48
		sub.pixel_size = 0.004
		sub.position = Vector3(0, H + 0.12, 5.39)
		sub.modulate = Color(0.85, 1, 0.9)
		root.add_child(sub)
	# open/closed sign on the door glass
	var oc := Label3D.new()
	oc.text = tr("CLOSED")
	oc.font_size = 64
	oc.pixel_size = 0.003
	oc.position = Vector3(-1.4, 1.7, 5.14)
	oc.modulate = Color(1, 0.3, 0.25)
	oc.double_sided = false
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


const FIXTURE_CATEGORY := {"W1": "dry", "W2": "dry", "E1": "dry", "A1": "snacks", "A2": "snacks",
	"B1": "drinks", "B2": "drinks", "C1": "household", "C2": "household", "F1": "dairy", "F2": "drinks",
	"Z1": "frozen", "P1": "produce", "K1": "bakery"}


func _art(path: String) -> Texture2D:
	return load(path) if ResourceLoader.exists(path) else null


func _picture(tex: Texture2D, size: Vector2, pos: Vector3, rot_y: float, two_sided := false, glow := 0.25) -> Node3D:
	var n := Node3D.new()
	n.position = pos
	n.rotation.y = rot_y
	root.add_child(n)
	var m := StandardMaterial3D.new()
	m.albedo_texture = tex
	m.roughness = 0.6
	m.emission_enabled = true
	m.emission_texture = tex
	m.emission_energy_multiplier = glow
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	for side in ([0.0, PI] if two_sided else [0.0]):
		var q := MeshInstance3D.new()
		var qm := QuadMesh.new()
		qm.size = size
		q.mesh = qm
		q.material_override = m
		q.rotation.y = side
		q.position.z = 0.006 if side == 0.0 else -0.006
		q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		n.add_child(q)
	return n


func _hang_sign(file: String, pos: Vector3, rot_y: float, w := 1.35) -> void:
	var tex := _art("res://assets/art/signs/%s.png" % file)
	if tex == null:
		return
	var h := w / 3.0
	_picture(tex, Vector2(w, h), pos, rot_y, true, 0.35)
	for dx in [-w * 0.4, w * 0.4]:
		var wire := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.004
		cm.bottom_radius = 0.004
		cm.height = H - pos.y - h * 0.5
		wire.mesh = cm
		wire.material_override = Mats.get_mat("steel_dark")
		wire.position = pos + Vector3(dx * cos(rot_y), h * 0.5 + cm.height * 0.5, -dx * sin(rot_y))
		root.add_child(wire)


func _neighbours(deco: Node3D) -> void:
	# a row of buildings either side of the store so it sits in a real street
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	for x in [-10.3, -18.3, -26.3, 10.3, 18.3, 26.3]:
		var kind := "a" if rng.randf() < 0.5 else "b"
		var f := _glb("res://assets/building/facade_%s.glb" % kind, Vector3(x, 0, 5.0), 0.0, deco)
		var h := 9.6 if kind == "a" else 11.0
		if f == null:
			h = rng.randf_range(7.0, 12.0)
		var m := StandardMaterial3D.new()
		m.albedo_color = Color.from_hsv(rng.randf_range(0.03, 0.1), 0.25, rng.randf_range(0.35, 0.55))
		m.roughness = 0.95
		var blk := _solid(Vector3(7.98, h, 14.0), Vector3(x, h * 0.5, -2.35), m, deco, false)
		if absf(x - 10.3) < 0.01:
			refs["east_neighbour"] = [f, blk]
	# trees in pits along the kerb
	var bark := StandardMaterial3D.new()
	bark.albedo_color = Color(0.3, 0.22, 0.16)
	bark.roughness = 1.0
	for i in 5:
		var tx := -22.0 + i * 11.0
		if absf(tx - (-2.4)) < 2.5:
			tx += 3.0
		var tree := Node3D.new()
		tree.position = Vector3(tx, 0.07, 8.35)
		deco.add_child(tree)
		var trunk := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.09
		cm.bottom_radius = 0.14
		cm.height = 2.6
		trunk.mesh = cm
		trunk.position.y = 1.3
		trunk.material_override = bark
		tree.add_child(trunk)
		var leaf := StandardMaterial3D.new()
		leaf.albedo_color = Color.from_hsv(rng.randf_range(0.24, 0.32), 0.55, rng.randf_range(0.32, 0.45))
		leaf.roughness = 0.9
		for k in 6:
			var blob := MeshInstance3D.new()
			var sm := SphereMesh.new()
			var r := rng.randf_range(0.7, 1.1)
			sm.radius = r
			sm.height = r * 1.7
			blob.mesh = sm
			blob.position = Vector3(rng.randf_range(-0.7, 0.7), 2.9 + rng.randf_range(0.0, 1.1), rng.randf_range(-0.7, 0.7))
			blob.material_override = leaf
			tree.add_child(blob)
		tree.set_meta("leaf", leaf)
		refs["trees"] = refs.get("trees", []) + [tree]
	# storefront dressing
	for p: Vector3 in [Vector3(-3.6, 0.07, 5.6), Vector3(-1.2, 0.07, 5.6), Vector3(5.6, 0.07, 5.6)]:
		_glb("res://assets/props/plant_pot.glb", p, 0.0, deco)
	for i in 3:
		_glb("res://assets/props/cart.glb", Vector3(-5.2 + i * 0.22, 0.07, 5.75), 0.0, deco)
	_glb("res://assets/props/atm.glb", Vector3(4.6, 0.07, 5.45), 0.0, deco)


func _decor() -> void:
	for fname: String in FIXTURE_CATEGORY:
		if refs["fixtures"].has(fname):
			(refs["fixtures"][fname] as Node).set_meta("category", FIXTURE_CATEGORY[fname])
	# green accent band around the sales floor at 2.35 m
	var band := Mats.get_mat("wall_accent")
	_solid(Vector3(12.0, 0.16, 0.02), Vector3(0, 2.35, -4.99), band, null, false)
	_solid(Vector3(0.02, 0.16, 10.0), Vector3(-5.99, 2.35, 0), band, null, false)
	_solid(Vector3(0.02, 0.16, 10.0), Vector3(5.99, 2.35, 0), band, refs["east_plug"], false)
	# hanging aisle signs
	_hang_sign("sign_snacks", Vector3(-3.35, 2.55, -1.21), 0.0)
	_hang_sign("sign_drinks", Vector3(-1.25, 2.55, -1.21), 0.0)
	_hang_sign("sign_household", Vector3(1.6, 2.55, -1.21), 0.0)
	_hang_sign("sign_dry", Vector3(-4.0, 2.62, -4.4), 0.0, 1.5)
	_hang_sign("sign_dairy", Vector3(-0.3, 2.62, -4.1), 0.0, 1.2)
	_hang_sign("sign_frozen", Vector3(2.4, 2.62, -3.9), 0.0, 1.2)
	_hang_sign("sign_produce", Vector3(-5.0, 2.55, 2.2), PI * 0.5, 1.4)
	_hang_sign("sign_bakery", Vector3(-5.2, 2.55, -0.35), PI * 0.5, 1.1)
	_hang_sign("sign_checkout", Vector3(3.0, 2.6, 2.7), 0.0, 1.3)
	for i in 4:
		_glb("res://assets/props/basket.glb", Vector3(-3.6, 0.0 + i * 0.12, 4.3), 0.0)
	_glb("res://assets/props/mop_bucket.glb", Vector3(5.4, 0.0, -8.4), 0.6)
	_glb("res://assets/props/plant_pot.glb", Vector3(5.5, 0.0, 4.5), 0.0)
	var staff := _art("res://assets/art/signs/sign_staff_only.png")
	if staff:
		_picture(staff, Vector2(1.05, 0.35), Vector3(4.5, 2.72, -4.98), 0.0, false, 0.3)
	# posters
	var pk := 0
	for p: Array in [["poster_fresh", Vector3(5.98, 1.6, -2.6), -PI * 0.5], ["poster_lowprices", Vector3(-5.98, 1.55, 4.0), PI * 0.5]]:
		var t := _art("res://assets/art/posters/%s.png" % p[0])
		if t:
			var pic := _picture(t, Vector2(0.7, 1.05), p[1], p[2])
			refs["poster_" + ["a", "b"][pk]] = pic
			pk += 1
			if p[1].x > 5.0:
				pic.reparent(refs["east_plug"])
	var hiring := _art("res://assets/art/posters/poster_hiring.png")
	if hiring:
		_picture(hiring, Vector2(0.55, 0.82), Vector3(3.6, 1.35, 5.06), 0.0)
	refs["season_poster"] = _picture(_art("res://assets/art/posters/poster_spring.png"), Vector2(0.7, 1.05), Vector3(5.98, 1.6, 3.6), -PI * 0.5)
	(refs["season_poster"] as Node).reparent(refs["east_plug"])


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
