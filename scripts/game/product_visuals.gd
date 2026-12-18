class_name ProductVisuals
extends RefCounted
## Mesh + base transform for every product. Uses assets/products/<id>.glb (agy) when present,
## otherwise a coloured placeholder built from the product's `visual` block (TECH §6).

const SIZES := {
	"box_small": Vector3(0.14, 0.20, 0.05), "box_tall": Vector3(0.20, 0.30, 0.07),
	"can": Vector3(0.075, 0.11, 0.075), "can_drink": Vector3(0.066, 0.125, 0.066),
	"bottle_s": Vector3(0.07, 0.22, 0.07), "bottle_l": Vector3(0.095, 0.32, 0.095),
	"carton": Vector3(0.075, 0.20, 0.075), "jar": Vector3(0.08, 0.12, 0.08),
	"bag": Vector3(0.16, 0.24, 0.07), "tub": Vector3(0.11, 0.09, 0.11),
	"pack_big": Vector3(0.30, 0.25, 0.20), "bar": Vector3(0.16, 0.03, 0.06),
	"produce": Vector3(0.09, 0.09, 0.09), "produce_big": Vector3(0.30, 0.25, 0.30),
	"loaf": Vector3(0.25, 0.12, 0.12), "tray": Vector3(0.20, 0.06, 0.14),
}
const ROUND := ["can", "can_drink", "bottle_s", "bottle_l", "jar", "tub"]

static var _cache: Dictionary = {}   # id -> {mesh: Mesh, base: Transform3D, size: Vector3}
static var _products: Dictionary = {}


static func product(id: String) -> Dictionary:
	if _products.is_empty():
		var f := FileAccess.open("res://data/products.json", FileAccess.READ)
		if f:
			var d: Variant = JSON.parse_string(f.get_as_text())
			if d is Dictionary:
				for p: Dictionary in d.get("products", []):
					_products[p["id"]] = p
	return _products.get(id, {})


static func size_of(id: String) -> Vector3:
	var p := product(id)
	if p.is_empty():
		return Vector3(0.1, 0.1, 0.1)
	return SIZES.get(p["visual"]["kind"], Vector3(0.1, 0.1, 0.1))


static func get_visual(id: String) -> Dictionary:
	if _cache.has(id):
		return _cache[id]
	var v := _from_glb(id)
	if v.is_empty():
		v = _placeholder(id)
	_cache[id] = v
	return v


static func make_instance(id: String) -> MeshInstance3D:
	var v := get_visual(id)
	var mi := MeshInstance3D.new()
	mi.mesh = v["mesh"]
	mi.transform = v["base"]
	return mi


static func _from_glb(id: String) -> Dictionary:
	var path := "res://assets/products/%s.glb" % id
	if not ResourceLoader.exists(path):
		return {}
	var scene := load(path) as PackedScene
	if scene == null:
		return {}
	var root := scene.instantiate()
	var found := _first_mesh(root, Transform3D.IDENTITY)
	root.free()
	if found.is_empty():
		return {}
	found["size"] = size_of(id)
	return found


static func _first_mesh(n: Node, acc: Transform3D) -> Dictionary:
	var t := acc
	if n is Node3D:
		t = acc * (n as Node3D).transform
	if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
		return {"mesh": (n as MeshInstance3D).mesh, "base": t}
	for c in n.get_children():
		var r := _first_mesh(c, t)
		if not r.is_empty():
			return r
	return {}


static func _placeholder(id: String) -> Dictionary:
	var p := product(id)
	var kind: String = p.get("visual", {}).get("kind", "box_small")
	var col := Color.from_string(p.get("visual", {}).get("color", "#cccccc"), Color.GRAY)
	var s: Vector3 = SIZES.get(kind, Vector3(0.1, 0.1, 0.1))
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.roughness = 0.45 if kind in ROUND else 0.7
	mat.metallic = 0.35 if kind in ["can", "can_drink"] else 0.0
	var mesh: Mesh
	if kind in ROUND:
		var c := CylinderMesh.new()
		c.top_radius = s.x * 0.5 * (0.55 if kind.begins_with("bottle") else 1.0)
		c.bottom_radius = s.x * 0.5
		c.height = s.y
		c.radial_segments = 14
		mesh = c
	elif kind.begins_with("produce"):
		var sp := SphereMesh.new()
		sp.radius = s.x * 0.5
		sp.height = s.y
		sp.radial_segments = 12
		sp.rings = 6
		mesh = sp
	else:
		var b := BoxMesh.new()
		b.size = s
		mesh = b
	mesh.surface_set_material(0, mat)
	return {"mesh": mesh, "base": Transform3D(Basis.IDENTITY, Vector3(0, s.y * 0.5, 0)), "size": s}
