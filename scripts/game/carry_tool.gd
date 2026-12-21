class_name CarryTool
extends Interactable
## Handling gear in the back room: shopping trolley (3 cases), pallet jack (6 cases, slow) and the
## price-label gun. The player takes one with [E]; trolley and jack follow the player and hold the
## cases, the gun changes what [E] does on a shelf (label at market price).

const KINDS := {
	"trolley": {"cap": 3, "speed": 0.92, "glb": "res://assets/props/cart.glb", "prompt": "Take the trolley (carries 3 cases)"},
	"jack": {"cap": 6, "speed": 0.7, "glb": "res://assets/props/pallet_jack.glb", "prompt": "Take the pallet jack (carries 6 cases, slow)"},
	"gun": {"cap": 0, "speed": 1.0, "glb": "res://assets/props/price_gun.glb", "prompt": "Take the price-label gun"},
}

var tool_kind := ""
var home := Transform3D.IDENTITY
var held := false
var model: Node3D


func build(p_kind: String, pos: Vector3, rot_y: float) -> CarryTool:
	tool_kind = p_kind
	var size := Vector3(0.7, 0.9, 1.0) if p_kind != "gun" else Vector3(0.3, 0.9, 0.3)
	setup(p_kind, KINDS[p_kind]["prompt"], size)
	collision_layer = 2          # the player's ray sees it; the body never blocks walking
	position = pos
	rotation.y = rot_y
	home = Transform3D(Basis(Vector3.UP, rot_y), pos)
	add_to_group("carry_tools")
	model = _make_model(p_kind)
	add_child(model)
	return self


func _make_model(k: String) -> Node3D:
	var path: String = KINDS[k]["glb"]
	if ResourceLoader.exists(path):
		var n := (load(path) as PackedScene).instantiate() as Node3D
		if n:
			return n
	var root := Node3D.new()
	var steel := Mats.get_mat("steel_white")
	var dark := Mats.get_mat("steel_dark")
	match k:
		"jack":   # two forks and a tiller
			for sx in [-0.2, 0.2]:
				root.add_child(_box(Vector3(0.14, 0.07, 1.0), Vector3(sx, 0.06, 0.1), dark))
			root.add_child(_box(Vector3(0.6, 0.1, 0.2), Vector3(0, 0.1, -0.45), steel))
			root.add_child(_box(Vector3(0.05, 0.9, 0.05), Vector3(0, 0.55, -0.55), steel))
			root.add_child(_box(Vector3(0.3, 0.04, 0.05), Vector3(0, 1.0, -0.55), dark))
		"gun":
			root.add_child(_box(Vector3(0.5, 0.06, 0.4), Vector3(0, 0.85, 0), Mats.get_mat("wood")))
			root.add_child(_box(Vector3(0.05, 0.85, 0.05), Vector3(0, 0.425, 0), dark))
			var body := _box(Vector3(0.06, 0.1, 0.18), Vector3(0, 0.93, 0), Mats.get_mat("brand"))
			root.add_child(body)
		_:        # trolley fallback: wire basket on wheels
			root.add_child(_box(Vector3(0.58, 0.04, 0.9), Vector3(0, 0.3, 0), Mats.get_mat("wire")))
			root.add_child(_box(Vector3(0.58, 0.3, 0.03), Vector3(0, 0.45, 0.45), Mats.get_mat("wire")))
	return root


func _box(size: Vector3, pos: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.position = pos
	mi.material_override = mat
	return mi


func capacity() -> int:
	return int(KINDS[tool_kind]["cap"])


func speed_factor() -> float:
	return float(KINDS[tool_kind]["speed"])


## Local transform of the cart's deck cell i (0-based). The cart faces the player: -Z is forward.
func slot_xf(i: int) -> Transform3D:
	if tool_kind == "jack":
		var col := i % 2
		var lvl := i / 2
		return Transform3D(Basis.IDENTITY, Vector3(-0.2 + col * 0.4, 0.1 + lvl * 0.31, 0.15))
	var cells := [Vector3(0, 0.3, 0.2), Vector3(0, 0.3, -0.2), Vector3(0, 0.6, 0.0)]
	return Transform3D(Basis.IDENTITY, cells[clampi(i, 0, 2)])


func prompt(p: Node) -> String:
	var pl := p as Player
	if held:
		return tr("Park the %s") % tr(_label())
	if pl and tool_kind != "gun" and pl.tool != null:
		return tr("Park your %s first") % tr(pl.tool._label())
	return tr(KINDS[tool_kind]["prompt"])


func _label() -> String:
	return {"trolley": "trolley", "jack": "pallet jack", "gun": "price-label gun"}[tool_kind]


func interact(player: Node) -> void:
	var pl := player as Player
	if pl == null:
		return
	if held:
		pl.release_tool(self)
	else:
		pl.take_tool(self)


func park() -> void:
	held = false
	global_transform = home
	collision_layer = 2


## Never called: gives the string extractor the literals that are looked up dynamically above.
func _i18n_keys() -> Array[String]:
	return [tr("Take the trolley (carries 3 cases)"), tr("Take the pallet jack (carries 6 cases, slow)"), tr("Take the price-label gun"),
			tr("trolley"), tr("pallet jack"), tr("price-label gun")]
