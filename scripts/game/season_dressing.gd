class_name SeasonDressing
extends Node3D
## Calendar-driven decoration. Reads the active holiday from Market.calendar() (events track) and
## shows a matching set: a GLB from assets/props/season_<set>.glb when present (art track),
## otherwise a light procedural garland and a banner, so the store always changes with the date.

const SETS := {
	"winter": ["christmas", "lights", "new_year"],
	"spring": ["valentines", "easter"],
	"lantern": ["ramadan", "eid"],
	"halloween": ["halloween", "fair"],
	"school": ["back_to_school"],
	"sale": ["black_friday"],
}
const COLORS := {
	"winter": [Color(1.0, 0.25, 0.25), Color(0.3, 1.0, 0.4), Color(1.0, 0.9, 0.4)],
	"spring": [Color(1.0, 0.5, 0.7), Color(1.0, 0.85, 0.4), Color(0.7, 0.9, 1.0)],
	"lantern": [Color(1.0, 0.75, 0.3), Color(1.0, 0.55, 0.2)],
	"halloween": [Color(1.0, 0.5, 0.1), Color(0.6, 0.2, 0.8)],
	"school": [Color(0.3, 0.6, 1.0), Color(1.0, 0.85, 0.2), Color(0.9, 0.3, 0.3)],
	"sale": [Color(1.0, 0.15, 0.15), Color(1.0, 0.95, 0.3)],
}

var _current := ""
var _node: Node3D
var _day := -1


func setup() -> SeasonDressing:
	name = "SeasonDressing"
	return self


## Which dressing set is active today ("" for none) and the caption of the holiday.
func active_set() -> Dictionary:
	var rows: Array = []
	if Market.has_method("calendar"):
		rows = Market.calendar()
	for row: Dictionary in rows:
		for set_name: String in SETS:
			if String(row.get("id", "")) in SETS[set_name]:
				return {"set": set_name, "caption": String(row.get("name", ""))}
	return {}


func _process(_delta: float) -> void:
	if Clock.day() == _day or not _forced.is_empty():
		return
	_day = Clock.day()
	refresh()


var _forced := {}


## Test/shot hook: pretend a holiday set is active ({} clears it).
func force(set_name: String, caption: String = "") -> void:
	_forced = {"set": set_name, "caption": caption} if set_name != "" else {}
	_current = "?"
	refresh()


func refresh() -> void:
	var a := _forced if not _forced.is_empty() else active_set()
	var want: String = a.get("set", "")
	if want == _current and _current != "?":
		return
	_current = want
	if _node:
		_node.queue_free()
		_node = null
	if want == "":
		return
	_node = Node3D.new()
	_node.name = "Dressing_" + want
	add_child(_node)
	var path := "res://assets/props/season_%s.glb" % want
	if ResourceLoader.exists(path):
		_node.add_child((load(path) as PackedScene).instantiate())
	else:
		_garland(want)
	var cap := Label3D.new()
	cap.text = tr(String(a.get("caption", "")))
	cap.font_size = 72
	cap.pixel_size = 0.003
	cap.position = Vector3(-4.6, 2.95, 4.9)
	cap.rotation.y = PI
	cap.modulate = Color(1, 0.95, 0.8)
	cap.outline_size = 10
	_node.add_child(cap)


## A string of bulbs along the inside of the shop window and ceiling-hung shapes.
func _garland(set_name: String) -> void:
	var cols: Array = COLORS[set_name]
	var mm := MultiMeshInstance3D.new()
	var mesh := SphereMesh.new()
	mesh.radius = 0.07 if set_name != "lantern" else 0.13
	mesh.height = mesh.radius * (2.0 if set_name != "lantern" else 2.6)
	mesh.radial_segments = 8
	mesh.rings = 4
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.emission_enabled = true
	m.emission_energy_multiplier = 1.6
	mesh.material = m
	var n := 28
	var mmesh := MultiMesh.new()
	mmesh.transform_format = MultiMesh.TRANSFORM_3D
	mmesh.use_colors = true
	mmesh.mesh = mesh
	mmesh.instance_count = n
	for i in n:
		var x := -5.8 + 11.6 * float(i) / float(n - 1)
		var sag := sin(float(i) / float(n - 1) * PI * 6.0) * 0.12
		var y := 2.95 - absf(sag) if set_name != "lantern" else 2.9 - (0.25 if i % 2 == 0 else 0.0)
		mmesh.set_instance_transform(i, Transform3D(Basis.IDENTITY, Vector3(x, y, 4.85)))
		mmesh.set_instance_color(i, cols[i % cols.size()])
	mm.multimesh = mmesh
	mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# emission follows the vertex colour through a tiny shader-free trick: per-instance colour is albedo,
	# the emission tint is the shared warm white, which reads as lit bulbs at night.
	m.emission = Color(1, 0.9, 0.7)
	_node.add_child(mm)
