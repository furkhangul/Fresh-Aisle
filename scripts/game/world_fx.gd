class_name WorldFx
extends Node3D
## Look extras that depend on time of day, weather and the quality tier: an interior reflection
## probe, light shafts through the shop window, wet streets with puddles, and the glow that the
## lit shop window throws on the pavement at night.

var day_night: DayNight
var probe: ReflectionProbe
var wetness := 0.0                  # 0 dry .. 1 soaked; rises in rain, dries slowly
var _shafts: Array[MeshInstance3D] = []
var _shaft_mat: StandardMaterial3D
var _puddles: Array[MeshInstance3D] = []
var _puddle_mat: StandardMaterial3D
var _night_glow: OmniLight3D
var _probe_timer := -1
var _asphalt: StandardMaterial3D
var _sidewalk: StandardMaterial3D
var _dry := {}
var _last_q := -99


func setup(p_dn: DayNight) -> WorldFx:
	day_night = p_dn
	_build_probe()
	_build_shafts()
	_build_puddles()
	_night_glow = OmniLight3D.new()
	_night_glow.position = Vector3(-1.5, 2.2, 6.6)
	_night_glow.omni_range = 8.0
	_night_glow.light_color = Color(1.0, 0.85, 0.6)
	_night_glow.light_energy = 0.0
	_night_glow.shadow_enabled = false
	add_child(_night_glow)
	_asphalt = Mats.get_mat("asphalt") as StandardMaterial3D
	_sidewalk = Mats.get_mat("sidewalk") as StandardMaterial3D
	_dry = {"a_r": _asphalt.roughness, "a_c": _asphalt.albedo_color, "s_r": _sidewalk.roughness, "s_c": _sidewalk.albedo_color}
	Clock.hour_changed.connect(func(_h: int) -> void: refresh_probe())
	return self


# ---------------- reflection probe ----------------
func _build_probe() -> void:
	probe = ReflectionProbe.new()
	probe.name = "InteriorProbe"
	probe.position = Vector3(0, 1.6, 0)
	probe.size = Vector3(12.4, 3.2, 10.4)
	probe.origin_offset = Vector3.ZERO
	probe.interior = true
	probe.box_projection = true
	probe.intensity = 0.8
	probe.max_distance = 20.0
	probe.cull_mask = 1                      # layer 1 only: skips the street dressing
	probe.update_mode = ReflectionProbe.UPDATE_ONCE
	add_child(probe)


func refresh_probe() -> void:
	if probe == null or not probe.visible:
		return
	probe.update_mode = ReflectionProbe.UPDATE_ALWAYS
	_probe_timer = 3


# ---------------- light shafts ----------------
func _build_shafts() -> void:
	_shaft_mat = StandardMaterial3D.new()
	_shaft_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_shaft_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_shaft_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_shaft_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_shaft_mat.vertex_color_use_as_albedo = true
	_shaft_mat.albedo_color = Color(1.0, 0.93, 0.78, 0.0)
	_shaft_mat.albedo_texture = _shaft_gradient()
	_shaft_mat.disable_receive_shadows = true
	var xs := [-5.2, -3.9, 0.2, 1.7, 3.2, 4.8]
	for x: float in xs:
		var mi := MeshInstance3D.new()
		var q := QuadMesh.new()
		q.size = Vector2(0.9, 1.0)
		mi.mesh = q
		mi.material_override = _shaft_mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.set_meta("x", x)
		mi.visible = false
		add_child(mi)
		_shafts.append(mi)


func _shaft_gradient() -> Texture2D:
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 0.0))
	g.set_color(1, Color(1, 1, 1, 0.0))
	g.add_point(0.5, Color(1, 1, 1, 1.0))
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_LINEAR
	t.fill_from = Vector2(0.5, 0.0)
	t.fill_to = Vector2(0.5, 1.0)
	t.width = 8
	t.height = 64
	return t


func _update_shafts(day_k: float) -> void:
	var sun := day_night.sun
	var dir := -sun.global_transform.basis.z          # direction the light travels
	var clear := 1.0
	var w := Weather.today()
	if str(w.get("kind", "sunny")) in ["rain", "snow", "cloudy"]:
		clear = 0.15
	var inward := clampf((-dir.z - 0.1) * 3.0, 0.0, 1.0)  # light must travel into the store (-Z)
	var amount := day_k * clear * inward * (1.0 if Quality.fancy() else 0.0)
	_shaft_mat.albedo_color.a = 0.08 * amount
	for mi in _shafts:
		mi.visible = amount > 0.02
		if not mi.visible:
			continue
		# a beam from the glass at (x, 2.4, 5.1) along the light to the floor
		var x: float = mi.get_meta("x")
		var top := Vector3(x, 2.5, 5.0)
		var t := top.y / maxf(-dir.y, 0.05)
		t = minf(t, 7.5)
		var bottom := top + dir * t
		var mid := (top + bottom) * 0.5
		var len := top.distance_to(bottom)
		(mi.mesh as QuadMesh).size = Vector2(0.9, len)
		var up := (bottom - top).normalized()
		var side := up.cross(Vector3.UP)
		if side.length() < 0.01:
			side = Vector3.RIGHT
		side = side.normalized()
		var face := side.cross(up).normalized()
		mi.global_transform = Transform3D(Basis(side, up, face), mid)


# ---------------- wet street ----------------
func _build_puddles() -> void:
	var noise := FastNoiseLite.new()
	noise.frequency = 0.02
	noise.seed = 11
	var nt := NoiseTexture2D.new()
	nt.noise = noise
	nt.width = 128
	nt.height = 128
	# blobby alpha: fade the noise out toward the edges so each quad reads as an irregular puddle
	var img := Image.create(128, 128, false, Image.FORMAT_RGBA8)
	for y in 128:
		for x in 128:
			var d := Vector2(x - 63.5, y - 63.5).length() / 64.0
			var n := noise.get_noise_2d(x * 1.7, y * 1.7) * 0.5 + 0.5
			var a := clampf((0.95 - d - n * 0.45) * 5.0, 0.0, 1.0)
			img.set_pixel(x, y, Color(1, 1, 1, a))
	_puddle_mat = StandardMaterial3D.new()
	_puddle_mat.albedo_texture = ImageTexture.create_from_image(img)
	_puddle_mat.albedo_color = Color(0.07, 0.08, 0.1, 0.0)
	_puddle_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_puddle_mat.roughness = 0.03
	_puddle_mat.metallic = 0.0
	_puddle_mat.metallic_specular = 1.0
	_puddle_mat.disable_receive_shadows = true
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	for i in 16:
		var mi := MeshInstance3D.new()
		var q := QuadMesh.new()
		var s := rng.randf_range(1.4, 3.4)
		q.size = Vector2(s, s * rng.randf_range(0.6, 1.0))
		mi.mesh = q
		mi.material_override = _puddle_mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var on_road := i % 3 != 0
		mi.position = Vector3(rng.randf_range(-13.0, 13.0), 0.012, rng.randf_range(10.0, 16.5) if on_road else rng.randf_range(6.0, 8.3))
		if not on_road:
			mi.position.y = 0.151
			q.size *= 0.6
		mi.rotation = Vector3(-PI * 0.5, rng.randf() * TAU, 0)
		mi.visible = false
		add_child(mi)
		_puddles.append(mi)


func _update_wet(delta: float) -> void:
	var kind := str(Weather.today().get("kind", "sunny"))
	var raining := kind == "rain" and not Clock.sleeping
	if raining:
		wetness = minf(1.0, wetness + delta * 0.04)
	else:
		wetness = maxf(0.0, wetness - delta * 0.004)
	var w := wetness
	_asphalt.roughness = lerpf(_dry["a_r"], 0.28, w)
	_asphalt.albedo_color = (_dry["a_c"] as Color).darkened(0.35 * w)
	_sidewalk.roughness = lerpf(_dry["s_r"], 0.4, w)
	_sidewalk.albedo_color = (_dry["s_c"] as Color).darkened(0.25 * w)
	_puddle_mat.albedo_color.a = clampf(w * 1.4 - 0.2, 0.0, 0.85)
	var show := w > 0.15
	for p in _puddles:
		p.visible = show
	# Screen-space reflections make the wet street shine; only on the High tier and only when wet.
	day_night.env.ssr_enabled = Quality.level == 2 and w > 0.3
	day_night.env.ssr_max_steps = 48
	day_night.env.ssr_fade_in = 0.15
	day_night.env.ssr_fade_out = 2.0
	day_night.env.ssr_depth_tolerance = 0.3


func _process(delta: float) -> void:
	if _probe_timer > 0:
		_probe_timer -= 1
		if _probe_timer == 0:
			probe.update_mode = ReflectionProbe.UPDATE_ONCE
	if Quality.level != _last_q:
		_last_q = Quality.level
		probe.visible = Quality.fancy()
		refresh_probe()
	var p := Clock.day_progress()
	var elev := sin((p - 0.25) * TAU)
	var day_k := clampf(elev * 3.0 + 0.25, 0.0, 1.0)
	_update_shafts(day_k)
	_update_wet(delta)
	# the lit shop window throws a warm pool on the pavement after dark
	var night := 1.0 - day_k
	_night_glow.light_energy = (0.9 if Clock.is_open() else 0.35) * night
