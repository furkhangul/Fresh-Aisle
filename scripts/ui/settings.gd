class_name Settings
extends RefCounted
## Player preferences in user://settings.cfg, applied live.

const PATH := "user://settings.cfg"
static var _v: Dictionary = {}
static var _loaded := false
static var _applied_lang := ""
static var player: Player

## The eleven game languages, each written in its own language: [locale, name].
const LANGUAGES := [["en", "English"], ["tr", "Türkçe"], ["de", "Deutsch"], ["fr", "Français"], ["es", "Español"],
	["it", "Italiano"], ["pt_BR", "Português (Brasil)"], ["ru", "Русский"], ["ja", "日本語"], ["zh_CN", "简体中文"], ["ko", "한국어"]]
const UI_SCALE_MIN := 0.8
const UI_SCALE_MAX := 1.5


static func load_all() -> void:
	_loaded = true
	var cf := ConfigFile.new()
	if cf.load(PATH) == OK and cf.has_section("s"):
		for k in cf.get_section_keys("s"):
			_v[k] = cf.get_value("s", k)
	apply()
	apply_bindings()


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


## The game language for this player: the saved one, else the OS language when supported, else English.
static func language() -> String:
	if OS.get_cmdline_user_args().has("--pseudo"):
		if TranslationServer.get_loaded_locales().find("xx") < 0:
			PseudoLocale.install()
		return "xx"
	var args := OS.get_cmdline_user_args()
	for a: String in args:
		if a.begins_with("--lang=") and _supported(a.substr(7)):
			return a.substr(7)
	# Automated runs (tests, bot, tours, trailer shots) default to English so they are reproducible.
	for a: String in args:
		if a in ["--itest", "--bot", "--wtest", "--layout"] or a.begins_with("--cine=") or a.begins_with("--shots="):
			return "en"
	var saved := str(get_v("lang", ""))
	if saved != "" and _supported(saved):
		return saved
	return from_os_locale(OS.get_locale())


static func _supported(code: String) -> bool:
	for l: Array in LANGUAGES:
		if l[0] == code:
			return true
	return false


## "tr_TR" -> "tr", "pt_PT" -> "pt_BR", "zh_Hans_CN" -> "zh_CN", unknown -> "en".
static func from_os_locale(loc: String) -> String:
	var code := loc.replace("-", "_")
	if _supported(code):
		return code
	var base := code.get_slice("_", 0).to_lower()
	if base == "pt":
		return "pt_BR"
	if base == "zh":
		return "zh_CN"
	return base if _supported(base) else "en"


static func subtitles() -> bool:
	return bool(get_v("subtitles", true))


static func ui_scale() -> float:
	return clampf(float(get_v("ui_scale", 1.0)), UI_SCALE_MIN, UI_SCALE_MAX)


## Text size preset: 0 normal, 1 large, 2 extra large. Multiplies the UI scale.
const TEXT_SCALES := [1.0, 1.15, 1.3]


static func text_size() -> int:
	return clampi(int(get_v("text_size", 0)), 0, TEXT_SCALES.size() - 1)


## Slow screen motion: no menu sway, no fades or bobbing arrows (the world track reads it for camera bob).
static func reduced_motion() -> bool:
	return bool(get_v("reduced_motion", false))


# ---------------- keyboard rebinding ----------------
## Replaces the key(s) of `action` with `keycode`. A key already used by another rebindable action is
## swapped onto it; returns that action's name ("" when nothing was swapped).
static func rebind(action: String, keycode: int) -> String:
	var keys: Dictionary = (get_v("keys", {}) as Dictionary).duplicate()
	var swapped := ""
	var mine := _action_keys(action)
	for pair: Array in ControlsScreen.ACTIONS:
		var other: String = pair[0]
		if other != action and keycode in _action_keys(other):
			swapped = str(pair[1])
			keys[other] = [mine[0]] if not mine.is_empty() else []
			_set_action_keys(other, keys[other])
	keys[action] = [keycode]
	_set_action_keys(action, keys[action])
	set_v("keys", keys)
	save()
	return swapped


static func reset_bindings() -> void:
	_v.erase("keys")
	for action: String in InputSetup.KEYS:
		_set_action_keys(action, InputSetup.KEYS[action])
	save()


## Applies saved bindings; called once at start-up after InputSetup.setup().
static func apply_bindings() -> void:
	var keys: Dictionary = get_v("keys", {})
	for action: String in keys:
		if InputMap.has_action(action):
			_set_action_keys(action, keys[action])


static func _action_keys(action: String) -> Array:
	var out: Array = []
	if InputMap.has_action(action):
		for e in InputMap.action_get_events(action):
			if e is InputEventKey:
				out.append((e as InputEventKey).physical_keycode)
	return out


static func _set_action_keys(action: String, codes: Array) -> void:
	if not InputMap.has_action(action):
		return
	for e in InputMap.action_get_events(action).duplicate():
		if e is InputEventKey:
			InputMap.action_erase_event(action, e)
	for k: Variant in codes:
		var ev := InputEventKey.new()
		ev.physical_keycode = int(k) as Key
		InputMap.action_add_event(action, ev)


static func apply() -> void:
	var lang := language()
	if lang != _applied_lang:
		_applied_lang = lang
		TranslationServer.set_locale(lang)
		UIKit.set_language(lang)
	var tree := Engine.get_main_loop() as SceneTree
	if tree and tree.root:
		tree.root.content_scale_factor = ui_scale() * float(TEXT_SCALES[text_size()])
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
