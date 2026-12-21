class_name ExpansionView
extends Node
## 3D side of store expansion. The annex east of the sales floor is built once (hidden, collision off);
## sync() switches stages on/off from the Expansion autoload (or a forced stage in tests/shots),
## adds/removes the stage fixtures in store["fixtures"], opens/closes the east wall and re-bakes navigation.
## The autoload is optional: without it the stage is 0 unless force() was called.

signal stage_changed(stage: int)

const MAX_STAGE := 3
const X0 := 6.1            # old east wall (the opening)
const X1 := 12.1           # annex east wall
## Fixtures per stage: [kind, name, category, position, rotation_y]
const STAGE_FIXTURES := {
	1: [["wall_shelf", "N1", "dry", Vector3(7.5, 0, -4.75), 0.0],
		["wall_shelf", "N2", "household", Vector3(10.3, 0, -4.75), 0.0],
		["wall_shelf", "N3", "snacks", Vector3(11.75, 0, -1.5), -PI * 0.5],
		["wall_shelf", "N4", "drinks", Vector3(11.75, 0, 1.2), -PI * 0.5]],
	2: [["meat_counter", "M1", "meat", Vector3(7.8, 0, -2.3), 0.0],
		["deli_case", "D1", "deli", Vector3(10.2, 0, -2.3), 0.0]],
	3: [["end_cap", "NE1", "snacks", Vector3(8.3, 0, -0.3), 0.0],
		["end_cap", "NE2", "drinks", Vector3(9.9, 0, -0.3), 0.0]],
}
const LANE2_POS := Vector3(9.6, 0, 2.7)

var stage := 0
var _forced := -1
var _b: StoreBuilder
var _store: Dictionary
var _shell: Node3D
var _groups := {}          # stage -> Node3D
var _fixtures := {}        # stage -> Array[Fixture]
var _lane2: CheckoutCounter
var _built := false
var _first_sync := true


func build(b: StoreBuilder) -> void:
	_b = b
	_store = b.refs
	_shell = _group("AnnexShell", b.nav)
	_build_shell()
	for st in range(1, MAX_STAGE + 1):
		_groups[st] = _group("Stage%d" % st, b.nav)
		_fixtures[st] = []
		for row: Array in STAGE_FIXTURES.get(st, []):
			var f := Fixture.new()
			f.position = row[3]
			f.rotation.y = row[4]
			(_groups[st] as Node3D).add_child(f)
			f.setup(row[0], row[1])
			f.set_meta("category", row[2])
			_fixtures[st].append(f)
	_build_lane2()
	_build_signs()
	for st in _groups:
		_set_active(_groups[st], false)
	_set_active(_shell, false)
	_built = true


func _group(n: String, parent: Node3D) -> Node3D:
	var g := Node3D.new()
	g.name = n
	parent.add_child(g)
	return g


# ---------------- build ----------------
func _build_shell() -> void:
	var H := StoreBuilder.H
	var T := StoreBuilder.WALL_T
	var paint := Mats.get_mat("wall_paint")
	var brick := Mats.get_mat("brick")
	var w := X1 - X0
	var cx := (X0 + X1) * 0.5
	_b._solid(Vector3(w + 0.1, 0.1, 10.6), Vector3(cx, -0.05, 0.3), Mats.get_mat("floor_tiles"), _shell)
	_b._solid(Vector3(w + 0.1, H, T), Vector3(cx, H * 0.5, -5.1), paint, _shell)
	_b._solid(Vector3(T, H, 10.2), Vector3(X1, H * 0.5, 0.0), paint, _shell)
	_b._solid(Vector3(w + 0.3, H + 0.6, 0.1), Vector3(cx + 0.1, (H + 0.6) * 0.5, -5.25), brick, _shell, false)
	_b._solid(Vector3(0.1, H + 0.6, 10.4), Vector3(X1 + 0.15, (H + 0.6) * 0.5, 0.0), brick, _shell, false)
	# opening: header beam and two corner piers (the old wall's footprint)
	_b._solid(Vector3(0.3, H - 2.7, 10.0), Vector3(X0, 2.7 + (H - 2.7) * 0.5, 0.0), paint, _shell, false)
	for pz in [-4.85, 4.85]:
		_b._solid(Vector3(0.3, H, 0.3), Vector3(X0, H * 0.5, pz), paint, _shell)
	# front facade (z = 5.1), same pattern as the main store
	var low := 0.55
	var a := X0 + 0.1
	var e := X1 + 0.1
	var fw := e - a
	var fcx := (a + e) * 0.5
	_b._solid(Vector3(fw, low, 0.3), Vector3(fcx, low * 0.5, 5.1), brick, _shell)
	var g := _b._solid(Vector3(fw, 2.1, 0.04), Vector3(fcx, low + 1.05, 5.1), Mats.get_mat("window_glass"), _shell)
	g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for mx in range(int(ceil(fw / 2.0)) + 1):
		_b._solid(Vector3(0.08, 2.1, 0.12), Vector3(minf(a + mx * 2.0, e), low + 1.05, 5.1), Mats.get_mat("door_frame"), _shell, false)
	_b._solid(Vector3(fw, H - 2.65, 0.3), Vector3(fcx, 2.65 + (H - 2.65) * 0.5, 5.1), brick, _shell)
	_b._solid(Vector3(fw, 0.6, 0.3), Vector3(fcx, H + 0.3, 5.1), brick, _shell, false)
	# ceiling and lights
	_b._solid(Vector3(w + 0.3, 0.1, 10.4), Vector3(cx + 0.1, H + 0.05, 0.0), Mats.get_mat("ceiling"), _shell, false)
	for x in [8.0, 11.0]:
		for z in [-2.6, 1.4]:
			_light(Vector3(x, H - 0.02, z))
	# accent band on the new walls
	var band := Mats.get_mat("wall_accent")
	_b._solid(Vector3(w, 0.16, 0.02), Vector3(cx, 2.35, -4.99), band, _shell, false)
	_b._solid(Vector3(0.02, 0.16, 10.0), Vector3(X1 - 0.11, 2.35, 0.0), band, _shell, false)


func _light(p: Vector3) -> void:
	if _b._glb("res://assets/props/ceiling_light.glb", p - Vector3(0, 0.05, 0), 0.0, _shell) == null:
		_b._solid(Vector3(1.2, 0.04, 0.3), p, Mats.get_mat("light_panel"), _shell, false)
	var l := OmniLight3D.new()
	l.position = p - Vector3(0, 0.35, 0)
	l.omni_range = 6.0
	l.omni_attenuation = 0.9
	l.light_energy = 1.25
	l.light_color = Color(1.0, 0.97, 0.92)
	l.light_specular = 0.4
	l.shadow_enabled = false
	_shell.add_child(l)
	_store["lights"].append(l)


func _build_lane2() -> void:
	_lane2 = CheckoutCounter.new()
	_lane2.position = LANE2_POS
	_lane2.lane = 1
	_lane2.glb_path = "res://assets/props/checkout_counter_2.glb"
	_lane2.floor_rect = Rect2(-5.6, -4.4, 17.2, 9.0)
	(_groups[1] as Node3D).add_child(_lane2)
	_lane2.build()


func _build_signs() -> void:
	_sign(1, tr("CHECKOUT 2"), Vector3(LANE2_POS.x, 2.6, LANE2_POS.z))
	_sign(2, tr("Meat & Fish"), Vector3(7.8, 2.3, -2.3))
	_sign(2, tr("Deli & Cheese"), Vector3(10.2, 2.3, -2.3))


func _sign(st: int, text: String, p: Vector3) -> void:
	var l := Label3D.new()
	l.text = text
	l.font_size = 64
	l.pixel_size = 0.004
	l.position = p
	l.modulate = Color(1, 0.98, 0.9)
	l.outline_size = 14
	l.outline_modulate = Color(0.1, 0.32, 0.25)
	l.double_sided = true
	(_groups[st] as Node3D).add_child(l)


# ---------------- state ----------------
## Stage reported by the Expansion autoload (0 when it is missing); force() overrides it.
func current_stage() -> int:
	if _forced >= 0:
		return clampi(_forced, 0, MAX_STAGE)
	var e := get_node_or_null("/root/Expansion")
	if e == null:
		return 0
	for m in ["get_stage", "current_stage", "stage_count_bought"]:
		if e.has_method(m):
			return clampi(int(e.call(m)), 0, MAX_STAGE)
	for prop in ["stage", "current_stage", "level"]:
		if prop in e:
			return clampi(int(e.get(prop)), 0, MAX_STAGE)
	return 0


## Pin the stage (tests, shots); pass -1 to follow the autoload again.
func force(st: int) -> void:
	_forced = st
	sync()


func _ready() -> void:
	set_process(true)
	var e := get_node_or_null("/root/Expansion")
	if e:
		for sig in ["stage_bought", "stage_changed", "expanded", "changed"]:
			if e.has_signal(sig):
				e.connect(sig, func(_a: Variant = null) -> void: sync())
				break


func _process(_d: float) -> void:
	if _built and current_stage() != stage:
		sync()


## Make the world match the stage: wall plug, shell, stage groups, fixtures, lanes, navigation.
func sync() -> void:
	if not _built:
		return
	var target := current_stage()
	var changed := target != stage or _first_sync
	stage = target
	_set_active(_store["east_plug"], stage < 1)
	_set_active(_shell, stage >= 1)
	for n: Variant in _store.get("east_neighbour", []):
		if n is Node3D:
			(n as Node3D).visible = stage < 1
	var fixtures: Dictionary = _store["fixtures"]
	for st in range(1, MAX_STAGE + 1):
		var on := stage >= st
		_set_active(_groups[st], on)
		for f: Fixture in _fixtures[st]:
			if on and not fixtures.has(f.fixture_name):
				fixtures[f.fixture_name] = f
				f.register_slots()
			elif not on and fixtures.has(f.fixture_name):
				fixtures.erase(f.fixture_name)
	var lanes: Array = [_store["checkout"]]
	if stage >= 1:
		lanes.append(_lane2)
	elif _lane2.cashier != null:
		_lane2.set_cashier(false)
	_store["checkouts"] = lanes
	if changed and is_instance_valid(_store.get("state")):
		(_store["state"] as StoreState)._staff_second_lane(false)
	if changed:
		_b.rebake()
		if not _first_sync:
			stage_changed.emit(stage)
	_first_sync = false


## Every checkout counter, active or not (session resets clear all of them).
func lane2() -> CheckoutCounter:
	return _lane2


func all_lanes() -> Array:
	return [_store["checkout"], _lane2]


## Show/hide a group and switch its collision, processing and lights.
func _set_active(n: Node3D, on: bool) -> void:
	n.visible = on
	n.process_mode = Node.PROCESS_MODE_INHERIT if on else Node.PROCESS_MODE_DISABLED
	var nodes := n.find_children("*", "CollisionObject3D", true, false)
	for c: Node in nodes:
		var co := c as CollisionObject3D
		if on:
			if co.has_meta("_layer"):
				co.collision_layer = int(co.get_meta("_layer"))
		else:
			if not co.has_meta("_layer"):
				co.set_meta("_layer", co.collision_layer)
			co.collision_layer = 0
	for c: Node in n.find_children("*", "CollisionShape3D", true, false):
		(c as CollisionShape3D).disabled = not on
