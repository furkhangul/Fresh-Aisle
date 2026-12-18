class_name Mats
extends RefCounted
## Shared material library. Uses PBR texture sets from assets/textures/<name>/ (agy) when present,
## falling back to tuned flat materials so the game always looks coherent.

static var _cache: Dictionary = {}

const FLAT := {
	"floor_tiles": {"color": Color(0.86, 0.85, 0.82), "rough": 0.25, "tex": "floor_tiles_store", "uv": 1.0},
	"floor_concrete": {"color": Color(0.55, 0.55, 0.54), "rough": 0.8, "tex": "floor_concrete", "uv": 0.5},
	"wall_paint": {"color": Color(0.94, 0.91, 0.84), "rough": 0.85, "tex": "wall_paint", "uv": 0.5, "no_albedo": true},
	"wall_accent": {"color": Color(0.16, 0.42, 0.33), "rough": 0.8},
	"brick": {"color": Color(0.55, 0.3, 0.24), "rough": 0.9, "tex": "brick", "uv": 0.5},
	"asphalt": {"color": Color(0.17, 0.17, 0.18), "rough": 0.9, "tex": "asphalt", "uv": 0.25},
	"sidewalk": {"color": Color(0.6, 0.59, 0.57), "rough": 0.85, "tex": "sidewalk", "uv": 0.5},
	"ceiling": {"color": Color(0.95, 0.95, 0.94), "rough": 0.9},
	"steel_white": {"color": Color(0.9, 0.91, 0.92), "rough": 0.35, "metal": 0.4},
	"steel_dark": {"color": Color(0.22, 0.23, 0.25), "rough": 0.4, "metal": 0.6},
	"wire": {"color": Color(0.75, 0.76, 0.78), "rough": 0.3, "metal": 0.8},
	"rail": {"color": Color(0.8, 0.82, 0.85), "rough": 0.3, "metal": 0.5},
	"wood": {"color": Color(0.55, 0.38, 0.22), "rough": 0.7, "tex": "wood", "uv": 1.0},
	"crate": {"color": Color(0.66, 0.5, 0.32), "rough": 0.75},
	"cardboard": {"color": Color(0.71, 0.55, 0.36), "rough": 0.9, "tex": "cardboard", "uv": 1.0},
	"counter": {"color": Color(0.16, 0.42, 0.33), "rough": 0.5},
	"counter_top": {"color": Color(0.85, 0.84, 0.8), "rough": 0.2},
	"belt": {"color": Color(0.08, 0.08, 0.09), "rough": 0.6},
	"plastic_black": {"color": Color(0.07, 0.07, 0.08), "rough": 0.4},
	"brand": {"color": Color(0.16, 0.42, 0.33), "rough": 0.6},
	"door_frame": {"color": Color(0.3, 0.31, 0.33), "rough": 0.4, "metal": 0.7},
}


static func get_mat(key: String) -> Material:
	if _cache.has(key):
		return _cache[key]
	var m := StandardMaterial3D.new()
	match key:
		"glass":
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.albedo_color = Color(0.75, 0.88, 0.95, 0.18)
			m.roughness = 0.05
			m.metallic_specular = 0.9
		"led":
			m.albedo_color = Color(1, 1, 1)
			m.emission_enabled = true
			m.emission = Color(0.9, 0.96, 1)
			m.emission_energy_multiplier = 3.0
		"light_panel":
			m.albedo_color = Color(1, 1, 1)
			m.emission_enabled = true
			m.emission = Color(1, 0.97, 0.92)
			m.emission_energy_multiplier = 2.2
		"neon":
			m.albedo_color = Color(0.2, 1, 0.6)
			m.emission_enabled = true
			m.emission = Color(0.25, 1, 0.65)
			m.emission_energy_multiplier = 0.0
		"window_glass":
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.albedo_color = Color(0.7, 0.82, 0.9, 0.12)
			m.roughness = 0.02
		_:
			var d: Dictionary = FLAT.get(key, {"color": Color.MAGENTA, "rough": 0.5})
			m.albedo_color = d["color"]
			m.roughness = d.get("rough", 0.5)
			m.metallic = d.get("metal", 0.0)
			if d.has("tex"):
				_apply_textures(m, d["tex"], d.get("uv", 1.0), d.get("no_albedo", false))
	_cache[key] = m
	return m


static func _apply_textures(m: StandardMaterial3D, tex: String, uv: float, no_albedo := false) -> void:
	var dir := "res://assets/textures/%s/" % tex
	var albedo := _find(dir, "albedo")
	if albedo == null:
		return
	if not no_albedo:
		m.albedo_color = Color.WHITE
		m.albedo_texture = albedo
	var n := _find(dir, "normal")
	if n:
		m.normal_enabled = true
		m.normal_texture = n
		m.normal_scale = 0.5 if no_albedo else 1.0
	var r := _find(dir, "roughness")
	if r:
		m.roughness = 1.0
		m.roughness_texture = r
	var ao := _find(dir, "ao")
	if ao:
		m.ao_enabled = true
		m.ao_texture = ao
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_scale = Vector3(uv, uv, uv)


static func _find(dir: String, key: String) -> Texture2D:
	for ext in ["png", "jpg", "webp"]:
		var p := "%s%s.%s" % [dir, key, ext]
		if ResourceLoader.exists(p):
			return load(p) as Texture2D
	return null
