class_name CaseBox
extends StaticBody3D
## A cardboard case of one product. Stock lives in Inventory (case_id); this node is its body.

const SIZE := Vector3(0.40, 0.30, 0.30)

var case_id: String = ""
var _label: Label3D
var _label2: Label3D
var _shape: CollisionShape3D


func setup(p_case_id: String) -> CaseBox:
	case_id = p_case_id
	name = "Case_%s" % case_id
	collision_layer = 1 | 2
	add_to_group("cases")
	_shape = CollisionShape3D.new()
	var b := BoxShape3D.new()
	b.size = SIZE
	_shape.shape = b
	_shape.position.y = SIZE.y * 0.5
	add_child(_shape)
	var glb := "res://assets/props/case_box.glb"
	if ResourceLoader.exists(glb):
		add_child((load(glb) as PackedScene).instantiate())
	else:
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = SIZE
		mi.mesh = bm
		mi.position.y = SIZE.y * 0.5
		mi.material_override = Mats.get_mat("cardboard")
		add_child(mi)
		var tape := MeshInstance3D.new()
		var tm := BoxMesh.new()
		tm.size = Vector3(SIZE.x + 0.002, 0.004, 0.06)
		tape.mesh = tm
		tape.position.y = SIZE.y + 0.001
		var tmat := StandardMaterial3D.new()
		tmat.albedo_color = Color(0.82, 0.7, 0.5)
		tmat.roughness = 0.3
		tape.material_override = tmat
		add_child(tape)
	_label = _make_label(Vector3(0, SIZE.y * 0.55, SIZE.z * 0.5 + 0.003), 0.0)
	_label2 = _make_label(Vector3(0, SIZE.y * 0.55, -SIZE.z * 0.5 - 0.003), PI)
	Inventory.case_changed.connect(func(id: String) -> void:
		if id == case_id:
			refresh())
	refresh()
	return self


func _make_label(p: Vector3, rot: float) -> Label3D:
	var l := Label3D.new()
	l.position = p
	l.rotation.y = rot
	l.pixel_size = 0.0009
	l.font_size = 40
	l.modulate = Color(0.15, 0.1, 0.06)
	l.outline_size = 0
	l.width = 380
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(l)
	return l


func refresh() -> void:
	var c: Dictionary = Inventory.get_case(case_id)
	if c.is_empty():
		return
	var pid: String = c.get("product_id", "")
	var n: int = (c.get("units", []) as Array).size()
	var pname: String = tr(ProductVisuals.product(pid).get("name", pid)) if pid != "" else tr("Empty case")
	var txt := "%s\n× %d" % [pname, n] if n > 0 else tr("EMPTY\n(take to the bin)")
	_label.text = txt
	_label2.text = txt


func product_id() -> String:
	return Inventory.get_case(case_id).get("product_id", "")


func units_left() -> int:
	return (Inventory.get_case(case_id).get("units", []) as Array).size()


func set_carried(carried: bool) -> void:
	_shape.disabled = carried
	collision_layer = 0 if carried else (1 | 2)
	Inventory.set_case_location(case_id, "carried" if carried else "floor")
