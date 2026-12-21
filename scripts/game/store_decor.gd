class_name StoreDecor
extends Node
## Decoration mode state: store name sign, wall paint, floor tile tint and two wall posters.
## Saved with the game as the "decor" provider. Choices are applied to the shared materials.

const WALLS := [
	["Cream", Color(0.94, 0.91, 0.84)], ["Mint", Color(0.80, 0.92, 0.86)], ["Sky", Color(0.80, 0.88, 0.96)],
	["Peach", Color(0.97, 0.84, 0.74)], ["Sand", Color(0.88, 0.80, 0.64)], ["Soft grey", Color(0.82, 0.83, 0.85)],
]
const FLOORS := [
	["Classic white", Color(1, 1, 1)], ["Warm sand", Color(0.93, 0.84, 0.68)], ["Slate", Color(0.62, 0.65, 0.7)],
	["Fresh mint", Color(0.74, 0.92, 0.84)], ["Terracotta", Color(0.88, 0.6, 0.48)],
]
const SIGNS := [
	["Fresh green", Color(0.16, 0.42, 0.33), Color(1, 0.98, 0.9)], ["Navy", Color(0.12, 0.2, 0.4), Color(0.95, 0.95, 1)],
	["Cherry", Color(0.62, 0.14, 0.18), Color(1, 0.95, 0.9)], ["Charcoal & gold", Color(0.14, 0.14, 0.16), Color(0.98, 0.8, 0.35)],
]
const POSTERS := ["poster_fresh", "poster_lowprices", "poster_hiring", "poster_spring", "poster_summer", "poster_autumn", "poster_winter"]
const POSTER_NAMES := ["Fresh produce", "Low prices", "We're hiring", "Spring", "Summer", "Autumn", "Winter"]
const DEFAULT_NAME := "Fresh Aisle"
const MAX_NAME := 18

var store: Dictionary
var store_name := DEFAULT_NAME
var wall := 0
var floor_i := 0
var sign_style := 0
var poster_a := 0
var poster_b := 1
var _sign: Node3D
var _label: Label3D
var _sub: Label3D


func setup(p_store: Dictionary) -> StoreDecor:
	store = p_store
	name = "StoreDecor"
	SaveGame.register_provider("decor", self)
	return self


func reset() -> void:
	var n: Variant = Sim.get("store_name")
	store_name = String(n) if n != null and String(n) != "" else DEFAULT_NAME
	wall = 0
	floor_i = 0
	sign_style = 0
	poster_a = 0
	poster_b = 1
	apply()


func to_save() -> Dictionary:
	return {"name": store_name, "wall": wall, "floor": floor_i, "sign": sign_style, "pa": poster_a, "pb": poster_b}


func from_save(d: Dictionary) -> void:
	store_name = String(d.get("name", DEFAULT_NAME)).left(MAX_NAME)
	wall = clampi(int(d.get("wall", 0)), 0, WALLS.size() - 1)
	floor_i = clampi(int(d.get("floor", 0)), 0, FLOORS.size() - 1)
	sign_style = clampi(int(d.get("sign", 0)), 0, SIGNS.size() - 1)
	poster_a = clampi(int(d.get("pa", 0)), 0, POSTERS.size() - 1)
	poster_b = clampi(int(d.get("pb", 1)), 0, POSTERS.size() - 1)
	apply()


func set_name_text(t: String) -> void:
	var clean := t.strip_edges().left(MAX_NAME)
	store_name = clean if clean != "" else DEFAULT_NAME
	apply()


func apply() -> void:
	(Mats.get_mat("wall_paint") as StandardMaterial3D).albedo_color = WALLS[wall][1]
	(Mats.get_mat("floor_tiles") as StandardMaterial3D).albedo_color = FLOORS[floor_i][1]
	_apply_posters()
	_apply_sign()


func _apply_posters() -> void:
	for pair: Array in [["poster_a", poster_a], ["poster_b", poster_b]]:
		var n: Node3D = store.get(pair[0])
		if n == null or not is_instance_valid(n):
			continue
		var path := "res://assets/art/posters/%s.png" % POSTERS[pair[1]]
		if not ResourceLoader.exists(path):
			continue
		var tex: Texture2D = load(path)
		for q in n.get_children():
			var m := (q as MeshInstance3D).material_override as StandardMaterial3D
			if m:
				m.albedo_texture = tex
				m.emission_texture = tex


## The imported sign says "FRESH AISLE" in 3D letters, so a renamed or restyled store gets its own board.
func _apply_sign() -> void:
	var custom := store_name != DEFAULT_NAME or sign_style != 0
	var glb: Node3D = store.get("sign_node")
	if glb and is_instance_valid(glb):
		glb.visible = not custom
	if not custom:
		if _sign:
			_sign.visible = false
		store["sign_label"] = null
		store["sign_mats"] = store.get("sign_mats", [])
		return
	if _sign == null:
		_sign = Node3D.new()
		_sign.position = Vector3(0, 3.65, 5.3)
		add_child(_sign)
		var board := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(5.2, 0.8, 0.16)
		board.mesh = bm
		board.name = "Board"
		board.material_override = StandardMaterial3D.new()
		_sign.add_child(board)
		_label = Label3D.new()
		_label.pixel_size = 0.0045
		_label.font_size = 150
		_label.outline_size = 0
		_label.position = Vector3(0, 0.02, 0.09)
		_sign.add_child(_label)
	_sign.visible = true
	var st: Array = SIGNS[sign_style]
	((_sign.get_node("Board") as MeshInstance3D).material_override as StandardMaterial3D).albedo_color = st[1]
	_label.text = store_name.to_upper()
	_label.set_meta("base", st[2])
	_label.modulate = st[2]
	_label.width = 1100
	_label.font_size = 150 if store_name.length() <= 12 else 110
	store["sign_label"] = _label
