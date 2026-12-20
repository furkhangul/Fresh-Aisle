class_name Settings
extends RefCounted
## Player preferences in user://settings.cfg, applied live.

const PATH := "user://settings.cfg"
static var _v: Dictionary = {}
static var _loaded := false
static var player: Player


static func load_all() -> void:
	_loaded = true
	var cf := ConfigFile.new()
	if cf.load(PATH) == OK and cf.has_section("s"):
		for k in cf.get_section_keys("s"):
			_v[k] = cf.get_value("s", k)
	apply()


static func get_v(k: String, def: Variant) -> Variant:
	if not _loaded:
		load_all()
	return _v.get(k, def)


static func set_v(k: String, v: Variant) -> void:
	_v[k] = v
	apply()


static func save() -> void:
	var cf := ConfigFile.new()
	for k: String in _v:
		cf.set_value("s", k, _v[k])
	cf.save(PATH)


static func apply() -> void:
	_bus("Master", float(_v.get("master", 0.9)))
	_bus("Music", float(_v.get("music", 0.6)))
	_bus("SFX", float(_v.get("sfx", 0.9)))
	_bus("UI", float(_v.get("sfx", 0.9)))
	_bus("Ambience", float(_v.get("sfx", 0.9)))
	var fs: bool = _v.get("fullscreen", false)
	var want := DisplayServer.WINDOW_MODE_FULLSCREEN if fs else DisplayServer.WINDOW_MODE_MAXIMIZED
	if DisplayServer.get_name() != "headless" and (DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN) != fs:
		DisplayServer.window_set_mode(want)
	Clock.seconds_per_minute = float(_v.get("speed", 1.0))
	if player and is_instance_valid(player):
		player.mouse_sensitivity = 0.0022 * float(_v.get("mouse", 1.0))
		player.camera.fov = float(_v.get("fov", 72.0))
	var q := int(_v.get("quality", 2))
	var vp := Engine.get_main_loop() as SceneTree
	if vp and vp.root:
		vp.root.msaa_3d = [Viewport.MSAA_DISABLED, Viewport.MSAA_2X, Viewport.MSAA_4X][q]
		vp.root.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if q == 0 else Viewport.SCREEN_SPACE_AA_DISABLED  # no FXAA blur over MSAA
		vp.root.scaling_3d_scale = [0.75, 0.9, 1.0][q]
		var we := vp.root.find_child("WorldEnvironment", true, false) as WorldEnvironment
		if we and we.environment:
			we.environment.ssao_enabled = q >= 1
			we.environment.ssil_enabled = q >= 2
			we.environment.sdfgi_enabled = false


static func _bus(n: String, lin: float) -> void:
	var i := AudioServer.get_bus_index(n)
	if i >= 0:
		AudioServer.set_bus_volume_db(i, linear_to_db(maxf(lin, 0.0001)))
		AudioServer.set_bus_mute(i, lin <= 0.001)
