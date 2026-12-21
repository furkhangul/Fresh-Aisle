class_name DayNight
extends Node3D
## Sun, sky, exposure, street lights, neon sign and weather particles driven by Clock + Weather.

var env: Environment
var sun: DirectionalLight3D
var sky_mat: ProceduralSkyMaterial
var store: Dictionary
var _rain: GPUParticles3D
var _hdri: Dictionary = {}
var _cur_hdri := ""
var _pano: PanoramaSkyMaterial


func setup(p_store: Dictionary) -> DayNight:
	store = p_store
	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"  # Settings finds it by name to apply quality
	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	sky_mat = ProceduralSkyMaterial.new()
	sky_mat.sky_curve = 0.12
	sky_mat.ground_bottom_color = Color(0.2, 0.19, 0.18)
	sky.sky_material = sky_mat
	env.sky = sky
	# The photo HDRIs show a real riverside that clashes with the street, so the
	# visible sky stays procedural (tinted per time of day and weather below).
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_sky_contribution = 0.6
	env.ambient_light_energy = 0.8
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.0
	env.ssao_enabled = true
	env.ssao_radius = 1.2
	env.ssao_intensity = 1.6
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_bloom = 0.05
	env.glow_hdr_threshold = 1.1
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.08
	env.adjustment_contrast = 1.04
	env.fog_enabled = false
	we.environment = env
	add_child(we)
	sun = DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 40.0
	sun.light_angular_distance = 0.5
	add_child(sun)
	_rain = GPUParticles3D.new()
	_rain.amount = 3000
	_rain.lifetime = 1.2
	_rain.visibility_aabb = AABB(Vector3(-20, -10, -6), Vector3(40, 20, 16))
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(18, 0.5, 6)
	pm.direction = Vector3(0.05, -1, 0)
	pm.spread = 2.0
	pm.initial_velocity_min = 12.0
	pm.initial_velocity_max = 14.0
	pm.gravity = Vector3(0, -9.8, 0)
	_rain.process_material = pm
	var drop := QuadMesh.new()
	drop.size = Vector2(0.012, 0.35)
	var dm := StandardMaterial3D.new()
	dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dm.albedo_color = Color(0.8, 0.85, 0.95, 0.35)
	dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dm.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	drop.material = dm
	_rain.draw_pass_1 = drop
	_rain.position = Vector3(0, 9, 12)
	_rain.emitting = false
	add_child(_rain)
	Weather.weather_changed.connect(_on_weather)
	return self


var _weather_kind := ""
func _sync_weather() -> void:
	# New game / load can change today's weather without a signal: keep visuals in step.
	var w := Weather.today()
	var k := str(w.get("kind", "sunny"))
	if k != _weather_kind:
		_weather_kind = k
		_on_weather(w)


func _process(_delta: float) -> void:
	_sync_weather()
	var p := Clock.day_progress()          # 0..1 across 24 h
	var elev := sin((p - 0.25) * TAU)       # -1 midnight .. +1 noon
	var day_k := clampf(elev * 3.0 + 0.25, 0.0, 1.0)
	var dusk_k := clampf(1.0 - absf(elev) * 4.0, 0.0, 1.0)
	sun.rotation = Vector3(-asin(clampf(elev, -1, 1)) if elev > -0.05 else 0.05, deg_to_rad(-35.0) + p * PI, 0)
	sun.light_energy = 1.35 * day_k
	sun.light_color = Color(1.0, 0.95, 0.88).lerp(Color(1.0, 0.62, 0.35), dusk_k)
	sun.visible = day_k > 0.01
	var w: Dictionary = Weather.today() if Weather.has_method("today") else {}
	var overcast := 0.55 if w.get("kind", "sunny") in ["rain", "snow", "cloudy"] else 0.0
	sun.light_energy *= 1.0 - overcast * 0.7
	var top_day := Color(0.33, 0.55, 0.86).lerp(Color(0.55, 0.58, 0.62), overcast)
	var hor_day := Color(0.76, 0.84, 0.92).lerp(Color(0.7, 0.72, 0.74), overcast)
	var top_night := Color(0.02, 0.03, 0.07)
	var hor_night := Color(0.08, 0.09, 0.14)
	sky_mat.sky_top_color = top_night.lerp(top_day, day_k)
	sky_mat.sky_horizon_color = hor_night.lerp(hor_day, day_k).lerp(Color(0.98, 0.6, 0.4), dusk_k * 0.6)
	sky_mat.ground_horizon_color = sky_mat.sky_horizon_color
	env.ambient_light_energy = lerpf(0.25, 0.9, day_k)
	_update_hdri(day_k, dusk_k)
	var night := day_k < 0.35
	for sl: SpotLight3D in store.get("lights_street", []):
		sl.light_energy = 2.2 if night else 0.0
	var open := Clock.is_open()
	# Work lights: the store stays lit while the player is awake (sleeping skips to morning).
	# After closing the panels drop to a cooler, dimmer work level instead of going dark.
	var work := 1.0 if open else 0.75
	for l: OmniLight3D in store.get("lights", []):
		l.visible = true
		if not l.has_meta("e0"):
			l.set_meta("e0", l.light_energy)
		l.light_energy = float(l.get_meta("e0")) * work
		l.light_color = Color(1.0, 0.97, 0.92) if open else Color(0.92, 0.96, 1.0)
	var neon_m := Mats.get_mat("neon") as StandardMaterial3D
	neon_m.emission_energy_multiplier = 3.0 if night else 0.0
	# Store sign: lit enough to read at night, below the glow threshold so letters stay crisp.
	for sm: StandardMaterial3D in store.get("sign_mats", []):
		sm.emission_energy_multiplier = lerpf(0.9, 0.35, day_k)
	var sign_l: Label3D = store.get("sign_label")
	if sign_l:
		var base: Color = sign_l.get_meta("base", Color(1, 0.98, 0.9))
		sign_l.modulate = base if not night else Color(base.r * 1.6, base.g * 1.55, base.b * 1.3)
	for win: MeshInstance3D in store.get("neon", []):
		var lit: float = win.get_meta("lit", 0.0)
		win.material_override = _lit_window() if (night and lit > 0.45) else Mats.get_mat("window_glass")
	var oc: Label3D = store.get("open_sign")
	if oc:
		oc.text = tr("OPEN") if open else tr("CLOSED")
		oc.modulate = Color(0.3, 1.0, 0.5) if open else Color(1, 0.3, 0.25)
	_update_poster()
	var wc: Label3D = store.get("wall_clock")
	if wc:
		wc.text = Clock.format_time()


var _lit_mat: StandardMaterial3D
func _lit_window() -> StandardMaterial3D:
	if _lit_mat == null:
		_lit_mat = StandardMaterial3D.new()
		_lit_mat.albedo_color = Color(1, 0.85, 0.55)
		_lit_mat.emission_enabled = true
		_lit_mat.emission = Color(1, 0.8, 0.5)
		_lit_mat.emission_energy_multiplier = 1.4
	return _lit_mat


func _update_hdri(day_k: float, dusk_k: float) -> void:
	if _pano == null:
		return
	var want := "night"
	if dusk_k > 0.5 and _hdri.has("dusk"):
		want = "dusk"
	elif day_k > 0.5:
		want = "day"
	if not _hdri.has(want):
		return
	if want != _cur_hdri:
		_cur_hdri = want
		_pano.panorama = _hdri[want]
		env.sky.sky_material = _pano
	env.background_energy_multiplier = lerpf(0.35, 1.0, day_k)


func _on_weather(today: Dictionary) -> void:
	var kind: String = today.get("kind", "sunny")
	_rain.emitting = kind in ["rain", "snow"]
	var pm := _rain.process_material as ParticleProcessMaterial
	if kind == "snow":
		pm.initial_velocity_min = 1.0
		pm.initial_velocity_max = 1.6
		pm.gravity = Vector3(0, -1.2, 0)
		_rain.lifetime = 8.0
		(_rain.draw_pass_1 as QuadMesh).size = Vector2(0.05, 0.05)
	else:
		pm.initial_velocity_min = 12.0
		pm.initial_velocity_max = 14.0
		pm.gravity = Vector3(0, -9.8, 0)
		_rain.lifetime = 1.2
		(_rain.draw_pass_1 as QuadMesh).size = Vector2(0.012, 0.35)
	Sfx.ambience("rain_roof_loop", -6.0 if kind == "rain" else -80.0)


var _poster_season := -1
func _update_poster() -> void:
	var n: Node3D = store.get("season_poster")
	if n == null or Clock.season() == _poster_season:
		return
	_poster_season = Clock.season()
	var file: String = ["spring", "summer", "autumn", "winter"][_poster_season]
	var path := "res://assets/art/posters/poster_%s.png" % file
	if not ResourceLoader.exists(path):
		return
	var tex: Texture2D = load(path)
	for q in n.get_children():
		var m := (q as MeshInstance3D).material_override as StandardMaterial3D
		m.albedo_texture = tex
		m.emission_texture = tex
