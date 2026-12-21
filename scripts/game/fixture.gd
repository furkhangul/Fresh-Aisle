class_name Fixture
extends StaticBody3D
## A store fixture (shelf, fridge, freezer, produce stand, bread rack) with product slots.
## Inventory (autoload) owns the stock; this node only registers slots, renders units and price tags.
## Local space: origin bottom centre, front faces +Z (TECH §7).

const DEFS := {
	"shelf": {"size": Vector3(2.0, 1.9, 0.6), "shelf_type": "shelf", "glb": "shelf_unit",
		"levels": [{"y": 0.12, "h": 0.40, "slots": 3}, {"y": 0.55, "h": 0.40, "slots": 3}, {"y": 0.98, "h": 0.40, "slots": 3}, {"y": 1.41, "h": 0.42, "slots": 3}],
		"depth": 0.5, "z_front": 0.28},
	"fridge": {"size": Vector3(1.4, 2.1, 0.8), "shelf_type": "fridge", "glb": "fridge_upright",
		"levels": [{"y": 0.34, "h": 0.28, "slots": 2}, {"y": 0.66, "h": 0.28, "slots": 2}, {"y": 0.98, "h": 0.28, "slots": 2}, {"y": 1.30, "h": 0.28, "slots": 2}, {"y": 1.62, "h": 0.28, "slots": 2}],
		"depth": 0.6, "z_front": 0.3},
	"freezer": {"size": Vector3(1.8, 0.9, 0.9), "shelf_type": "freezer", "glb": "freezer_chest",
		"levels": [{"y": 0.22, "h": 0.55, "slots": 2}], "depth": 0.7, "z_front": 0.36},
	"produce": {"size": Vector3(2.0, 1.0, 1.0), "shelf_type": "produce", "glb": "produce_stand",
		"levels": [{"y": 0.64, "h": 0.22, "slots": 3, "z_front": 0.46, "depth": 0.44}, {"y": 0.81, "h": 0.22, "slots": 3, "z_front": 0.04, "depth": 0.44}],
		"depth": 0.44, "z_front": 0.48},
	"bakery": {"size": Vector3(1.2, 1.6, 0.5), "shelf_type": "bakery", "glb": "bread_rack",
		"levels": [{"y": 0.22, "h": 0.3, "slots": 2}, {"y": 0.56, "h": 0.3, "slots": 2}, {"y": 0.9, "h": 0.3, "slots": 2}, {"y": 1.24, "h": 0.3, "slots": 2}],
		"depth": 0.42, "z_front": 0.23},
	# --- v0.2 kinds. meat_counter/deli_case hold chilled ("fridge") products; wall_shelf/end_cap hold shelf products.
	# "glb_levels": read the board heights from the GLB's level_N empties when they exist.
	"meat_counter": {"size": Vector3(2.0, 1.25, 0.95), "shelf_type": "fridge", "glb": "meat_fish_counter", "glb_levels": true, "cool": true,
		"levels": [{"y": 0.78, "h": 0.17, "slots": 3, "z_front": 0.34, "depth": 0.5}, {"y": 0.96, "h": 0.17, "slots": 3, "z_front": -0.02, "depth": 0.3}],
		"depth": 0.5, "z_front": 0.34},
	"deli_case": {"size": Vector3(1.8, 1.35, 0.85), "shelf_type": "fridge", "glb": "deli_case", "glb_levels": true, "cool": true,
		"levels": [{"y": 0.68, "h": 0.22, "slots": 3, "z_front": 0.28, "depth": 0.46}, {"y": 0.92, "h": 0.2, "slots": 3, "z_front": 0.18, "depth": 0.36}, {"y": 1.14, "h": 0.18, "slots": 3, "z_front": 0.08, "depth": 0.28}],
		"depth": 0.46, "z_front": 0.28},
	"wall_shelf": {"size": Vector3(2.0, 2.2, 0.5), "shelf_type": "shelf", "glb": "wall_shelf", "glb_levels": true,
		"levels": [{"y": 0.14, "h": 0.38, "slots": 4}, {"y": 0.54, "h": 0.38, "slots": 4}, {"y": 0.94, "h": 0.38, "slots": 4}, {"y": 1.34, "h": 0.38, "slots": 4}],
		"depth": 0.4, "z_front": 0.21},
	"end_cap": {"size": Vector3(1.0, 1.5, 0.5), "shelf_type": "shelf", "glb": "endcap", "glb_levels": true,
		"levels": [{"y": 0.12, "h": 0.40, "slots": 2}, {"y": 0.56, "h": 0.40, "slots": 2}, {"y": 1.0, "h": 0.42, "slots": 2}],
		"depth": 0.42, "z_front": 0.22},
}
const MARGIN := 0.03

var kind: String = "shelf"
var fixture_name: String = "shelf_A"
var def: Dictionary
var _mm: Dictionary = {}      # slot_id -> MultiMeshInstance3D
var _tags: Dictionary = {}    # slot_id -> Label3D
var _tag_bgs: Dictionary = {} # slot_id -> StandardMaterial3D of the tag card


func setup(p_kind: String, p_name: String) -> Fixture:
	kind = p_kind
	fixture_name = p_name
	name = p_name
	def = (DEFS[kind] as Dictionary).duplicate(true)
	collision_layer = 1 | 2
	add_to_group("fixtures")
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = def["size"]
	shape.shape = box
	shape.position.y = def["size"].y * 0.5
	add_child(shape)
	_build_visual()
	for sid in slot_ids():
		var mmi := MultiMeshInstance3D.new()
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mmi.multimesh = mm
		add_child(mmi)
		_mm[sid] = mmi
		var tag := Label3D.new()
		tag.pixel_size = 0.0007
		tag.font_size = 30
		tag.line_spacing = -4.0
		tag.vertical_alignment = VERTICAL_ALIGNMENT_TOP
		tag.outline_size = 0
		tag.modulate = Color(0.08, 0.08, 0.1)
		tag.double_sided = false
		var r := slot_rect(sid)
		# Shelf-edge label hanging just below the board, in front of the rail (GLB level empties = board tops).
		tag.position = Vector3(r.position.x + r.size.x * 0.5, r.position.y - 0.006, r.position.z + r.size.z + 0.034)
		add_child(tag)
		_tags[sid] = tag
		var bg := MeshInstance3D.new()
		var q := QuadMesh.new()
		q.size = Vector2(0.15, 0.05)
		bg.mesh = q
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(1, 0.97, 0.82) if kind != "fridge" else Color(0.93, 0.97, 1)
		m.roughness = 0.6
		bg.material_override = m
		_tag_bgs[sid] = m
		bg.position = tag.position - Vector3(0, 0.026, 0.002)
		add_child(bg)
	Inventory.slot_changed.connect(_on_slot_changed)
	Inventory.price_changed.connect(func(_id: String, _c: int) -> void: refresh_all())
	Sim.promotions.flyer_published.connect(func(_d: Dictionary) -> void: refresh_all())
	Sim.promotions.flyer_expired.connect(refresh_all)
	return self


func register_slots() -> void:
	for sid in slot_ids():
		var r := slot_rect(sid)
		Inventory.register_slot(sid, def["shelf_type"], r.size)
	refresh_all()


func slot_ids() -> PackedStringArray:
	var out := PackedStringArray()
	var levels: Array = def["levels"]
	for l in levels.size():
		for i in int(levels[l]["slots"]):
			out.append("%s:%d:%d" % [fixture_name, l, i])
	return out


## Local-space box of a slot: position = min corner (x left, y board top, z back), size = usable w,h,d.
func slot_rect(sid: String) -> AABB:
	var parts := sid.split(":")
	var l := int(parts[1])
	var i := int(parts[2])
	var lv: Dictionary = def["levels"][l]
	var w: float = def["size"].x
	var n := int(lv["slots"])
	var sw := (w - MARGIN * 2.0) / n
	var depth: float = lv.get("depth", def["depth"])
	var zf: float = lv.get("z_front", def["z_front"])
	return AABB(Vector3(-w * 0.5 + MARGIN + i * sw, lv["y"], zf - depth), Vector3(sw - 0.01, lv["h"], depth))


func slot_at_local(p: Vector3) -> String:
	var best := ""
	var best_d := 1e9
	for sid in slot_ids():
		var r := slot_rect(sid)
		if p.x < r.position.x - 0.01 or p.x > r.end.x + 0.01:
			continue
		var cy := r.position.y + r.size.y * 0.5
		var d := absf(p.y - cy)
		if p.y < r.position.y - 0.08 or p.y > r.end.y + 0.06:
			continue
		if d < best_d:
			best_d = d
			best = sid
	return best


func slot_at_global(p: Vector3) -> String:
	return slot_at_local(to_local(p))


## Where a customer stands to reach a slot (global).
func approach_point(sid: String) -> Vector3:
	var r := slot_rect(sid)
	return to_global(Vector3(r.position.x + r.size.x * 0.5, 0.0, def["size"].z * 0.5 + 0.55))


func slot_global_center(sid: String) -> Vector3:
	var r := slot_rect(sid)
	return to_global(r.get_center())


func refresh_all() -> void:
	for sid in slot_ids():
		_render_slot(sid)


func _on_slot_changed(sid: String) -> void:
	if _mm.has(sid):
		_render_slot(sid)


@warning_ignore("integer_division")
func _render_slot(sid: String) -> void:
	var data: Dictionary = Inventory.get_slot(sid)
	var mmi: MultiMeshInstance3D = _mm[sid]
	var tag: Label3D = _tags[sid]
	var pid: String = data.get("product_id", "")
	var units: Array = data.get("units", [])
	if pid == "" or units.is_empty():
		mmi.multimesh.instance_count = 0
		tag.text = "—" if pid == "" else _tag_text(pid)
		_style_tag(sid, pid)
		return
	var vis := ProductVisuals.get_visual(pid)
	var s: Vector3 = vis["size"]
	var r := slot_rect(sid)
	var cols := maxi(1, int(r.size.x / (s.x + 0.006)))
	var rows := maxi(1, int(r.size.z / (s.z + 0.006)))
	var stack := maxi(1, int(r.size.y / (s.y + 0.004)))
	if kind == "produce":
		stack = mini(stack, 3)
	var per_row := cols * stack
	var count := mini(units.size(), cols * rows * stack)
	var mm := mmi.multimesh
	if mm.mesh != vis["mesh"]:
		mm.instance_count = 0
		mm.mesh = vis["mesh"]
	mm.instance_count = count
	var base: Transform3D = vis["base"]
	var gap_x := (r.size.x - cols * s.x) / float(cols + 1)
	for idx in count:
		var row := idx / per_row
		var rem := idx % per_row
		var st := rem / cols
		var col := rem % cols
		var x := r.position.x + gap_x + col * (s.x + gap_x) + s.x * 0.5
		var z := r.end.z - row * (s.z + 0.006) - s.z * 0.5
		var y := r.position.y + st * s.y
		if kind == "produce":
			x += sin(idx * 12.9898) * 0.01
			z += cos(idx * 78.233) * 0.01
			y += st * -0.015
		var t := Transform3D(Basis(Vector3.UP, sin(idx * 3.7) * 0.05), Vector3(x, y, z))
		mm.set_instance_transform(idx, t * base)
	tag.text = _tag_text(pid)
	_style_tag(sid, pid)


func _tag_text(pid: String) -> String:
	var pct: int = Sim.promotions.discount_percent(pid)
	var price := Money.fmt(Inventory.get_price(pid))
	return ("-%d%%  %s\n%s" % [pct, price, _short(pid)]) if pct > 0 else "%s\n%s" % [price, _short(pid)]


## Sale tags turn red-and-yellow while a flyer discount runs.
func _style_tag(sid: String, pid: String) -> void:
	var m: StandardMaterial3D = _tag_bgs[sid]
	var sale: bool = pid != "" and Sim.promotions.discount_percent(pid) > 0
	m.albedo_color = Color(1.0, 0.86, 0.25) if sale else (Color(1, 0.97, 0.82) if kind != "fridge" else Color(0.93, 0.97, 1))
	(_tags[sid] as Label3D).modulate = Color(0.7, 0.04, 0.04) if sale else Color(0.08, 0.08, 0.1)


func _short(pid: String) -> String:
	var p := ProductVisuals.product(pid)
	var n: String = tr(p.get("name", pid))
	return n.substr(0, 18)


func _build_visual() -> void:
	var glb := "res://assets/props/%s.glb" % def["glb"]
	if ResourceLoader.exists(glb):
		var inst := (load(glb) as PackedScene).instantiate()
		add_child(inst)
		if def.get("glb_levels", false):
			_levels_from_glb(inst)
		if kind == "fridge" or def.get("cool", false):
			_fridge_light()
		return
	var size: Vector3 = def["size"]
	var steel := Mats.get_mat("steel_white")
	match kind:
		"fridge":
			_box(Vector3(size.x, size.y, size.z), Vector3(0, size.y * 0.5, 0), Mats.get_mat("steel_dark"), true)
			_box(Vector3(size.x - 0.08, size.y - 0.3, 0.02), Vector3(0, size.y * 0.5 + 0.05, size.z * 0.5 + 0.005), Mats.get_mat("glass"))
			_box(Vector3(size.x - 0.1, 0.03, 0.02), Vector3(0, size.y - 0.12, size.z * 0.5 - 0.06), Mats.get_mat("led"))
			for lv: Dictionary in def["levels"]:
				_box(Vector3(size.x - 0.1, 0.015, def["depth"]), Vector3(0, lv["y"] - 0.008, def["z_front"] - def["depth"] * 0.5), Mats.get_mat("wire"))
			_fridge_light()
		"meat_counter", "deli_case":
			var h: float = size.y
			_box(Vector3(size.x, 0.42, size.z), Vector3(0, 0.21, 0), Mats.get_mat("steel_white"))
			_box(Vector3(size.x - 0.06, 0.04, size.z - 0.1), Vector3(0, 0.44, -0.02), Mats.get_mat("wire"))
			_box(Vector3(size.x, 0.05, size.z), Vector3(0, 0.025, 0), Mats.get_mat("steel_dark"))
			_box(Vector3(size.x - 0.04, h - 0.5, 0.02), Vector3(0, 0.46 + (h - 0.5) * 0.5, size.z * 0.5 - 0.02), Mats.get_mat("glass"))
			_box(Vector3(size.x, 0.03, size.z * 0.55), Vector3(0, h - 0.015, -size.z * 0.22), Mats.get_mat("steel_white"))
			_box(Vector3(size.x - 0.1, 0.03, 0.02), Vector3(0, h - 0.08, size.z * 0.1), Mats.get_mat("led"))
			if kind == "deli_case":
				_box(Vector3(size.x, h - 0.45, 0.03), Vector3(0, 0.45 + (h - 0.45) * 0.5, -size.z * 0.5 + 0.015), Mats.get_mat("steel_dark"))
			for lv: Dictionary in def["levels"]:
				var d: float = lv.get("depth", def["depth"])
				_box(Vector3(size.x - 0.1, 0.015, d), Vector3(0, lv["y"] - 0.008, lv.get("z_front", def["z_front"]) - d * 0.5), Mats.get_mat("wire"))
		"freezer":
			_box(Vector3(size.x, 0.25, size.z), Vector3(0, 0.125, 0), Mats.get_mat("steel_white"))
			_box(Vector3(size.x, size.y - 0.25, 0.05), Vector3(0, 0.25 + (size.y - 0.25) * 0.5, size.z * 0.5 - 0.025), steel)
			_box(Vector3(size.x, size.y - 0.25, 0.05), Vector3(0, 0.25 + (size.y - 0.25) * 0.5, -size.z * 0.5 + 0.025), steel)
			_box(Vector3(0.05, size.y - 0.25, size.z), Vector3(size.x * 0.5 - 0.025, 0.25 + (size.y - 0.25) * 0.5, 0), steel)
			_box(Vector3(0.05, size.y - 0.25, size.z), Vector3(-size.x * 0.5 + 0.025, 0.25 + (size.y - 0.25) * 0.5, 0), steel)
			_box(Vector3(size.x - 0.1, 0.02, size.z - 0.1), Vector3(0, size.y - 0.01, 0), Mats.get_mat("glass"))
		"produce":
			_box(Vector3(size.x, 0.4, size.z), Vector3(0, 0.2, 0), Mats.get_mat("wood"))
			for lv: Dictionary in def["levels"]:
				var d: float = lv["depth"]
				_box(Vector3(size.x - 0.04, 0.04, d), Vector3(0, lv["y"] - 0.02, lv["z_front"] - d * 0.5), Mats.get_mat("crate"))
				_box(Vector3(size.x - 0.04, 0.12, 0.02), Vector3(0, lv["y"] + 0.04, lv["z_front"]), Mats.get_mat("crate"))
				_box(Vector3(0.04, lv["y"], d), Vector3(0, lv["y"] * 0.5, lv["z_front"] - d * 0.5), Mats.get_mat("wood"))
		_:
			_box(Vector3(size.x, size.y, 0.03), Vector3(0, size.y * 0.5, -size.z * 0.5 + 0.015), steel)
			_box(Vector3(0.03, size.y, size.z), Vector3(-size.x * 0.5 + 0.015, size.y * 0.5, 0), steel)
			_box(Vector3(0.03, size.y, size.z), Vector3(size.x * 0.5 - 0.015, size.y * 0.5, 0), steel)
			_box(Vector3(size.x, 0.1, size.z), Vector3(0, 0.05, 0), Mats.get_mat("steel_dark"))
			for lv: Dictionary in def["levels"]:
				_box(Vector3(size.x - 0.06, 0.02, def["depth"] + 0.04), Vector3(0, lv["y"] - 0.01, def["z_front"] - def["depth"] * 0.5 + 0.02), steel)
				_box(Vector3(size.x - 0.06, 0.05, 0.012), Vector3(0, lv["y"] - 0.025, def["z_front"] + 0.03), Mats.get_mat("rail"))
			if kind == "shelf":
				_box(Vector3(size.x, 0.18, 0.03), Vector3(0, size.y + 0.09, -size.z * 0.5 + 0.03), Mats.get_mat("brand"))


## Snap board heights to the GLB's level_N empties (board tops) when every level has one.
func _levels_from_glb(inst: Node) -> void:
	var levels: Array = def["levels"]
	var ys: Array[float] = []
	for i in levels.size():
		var e := inst.find_child("level_%d" % i, true, false) as Node3D
		if e == null:
			return
		ys.append(e.position.y)
	for i in levels.size():
		levels[i]["y"] = ys[i]


## Cool interior light behind the glass (the LED strip mesh alone lights nothing).
func _fridge_light() -> void:
	var size: Vector3 = def["size"]
	var light := OmniLight3D.new()
	light.name = "FridgeLight"
	light.position = Vector3(0, size.y * 0.62, size.z * 0.18)
	light.omni_range = 1.5
	light.omni_attenuation = 1.2
	light.light_energy = 0.7
	light.light_specular = 0.2
	light.light_color = Color(0.85, 0.93, 1.0)
	light.shadow_enabled = false
	add_child(light)


func _box(s: Vector3, p: Vector3, m: Material, _shadow := true) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = s
	mi.mesh = b
	mi.position = p
	mi.material_override = m
	add_child(mi)
	return mi
