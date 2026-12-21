class_name PerfTool
extends Node
## Frame-time probe (user arg --perf=<out.txt>): measures average frame time at a few views for a quality tier.
## Run windowed: godot --path . --resolution 1920x1080 -- --autostart --perf=/abs/out.txt [--quality=N]

var main: Node
var out := ""
var _i := 0
var _t := 0.0
var _frames := 0
var _gpu := 0.0
var _cpu := 0.0
var _warm := 1.5
var _lines: Array[String] = []
const VIEWS := [
	["entrance_morning", 600, Vector3(-2.4, 1.65, 3.6), Vector3(0.5, 1.2, -4.0)],
	["aisle", 640, Vector3(-2.3, 1.62, 1.8), Vector3(-2.3, 1.0, -4.5)],
	["street_day", 820, Vector3(4.0, 1.7, 12.5), Vector3(-1.0, 2.0, 5.0)],
	["inside_night", 1300, Vector3(5.0, 1.65, 4.0), Vector3(-3.0, 1.0, -3.0)],
]


func setup(p_main: Node, p_out: String, quality: int) -> PerfTool:
	main = p_main
	out = p_out
	if quality >= 0:
		Settings.set_v("quality", quality)
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--tweak="):
			_tweak(a.substr(8))
	return self


## Experiment switches to find what costs frame time (e.g. --tweak=nossao).
func _tweak(t: String) -> void:
	var env: Environment = (main.get_node("DayNight/WorldEnvironment") as WorldEnvironment).environment
	match t:
		"nossao": env.ssao_enabled = false
		"nossil": env.ssil_enabled = false
		"noglow": env.glow_enabled = false
		"noshadow": main.day_night.sun.shadow_enabled = false
		"nomsaa": get_tree().root.msaa_3d = Viewport.MSAA_DISABLED
		"half": get_tree().root.scaling_3d_scale = 0.5
		"nolights":
			for l: Light3D in main.store.get("lights", []):
				l.visible = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	Engine.max_fps = 0
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	_apply(0)


func _apply(i: int) -> void:
	var v: Array = VIEWS[i]
	Clock.minutes = (Clock.day() - 1) * 1440 + int(v[1])
	Clock.paused = true
	var cam: Camera3D = main.player.camera
	main.player.input_enabled = false
	main.player.set_physics_process(false)
	main.player.global_position = Vector3(v[2].x, 0.0, v[2].z)
	cam.global_position = v[2]
	cam.look_at(v[3])
	_t = 0.0
	_frames = 0
	_gpu = 0.0
	_cpu = 0.0
	_warm = 1.5


func _process(delta: float) -> void:
	if _warm > 0.0:
		_warm -= delta
		return
	_t += delta
	_frames += 1
	var rid := get_viewport().get_viewport_rid()
	_gpu += RenderingServer.viewport_get_measured_render_time_gpu(rid)
	_cpu += RenderingServer.viewport_get_measured_render_time_cpu(rid)
	if _t < 4.0:
		return
	var ms := _t / float(_frames) * 1000.0
	_lines.append("%s q=%d  frame %.2f ms (%.1f fps)  gpu %.2f ms  render-cpu %.2f ms" % [VIEWS[_i][0], int(Settings.get_v("quality", 2)), ms, 1000.0 / ms, _gpu / _frames, _cpu / _frames])
	print("[perf] ", _lines[-1])
	_i += 1
	if _i >= VIEWS.size():
		var f := FileAccess.open(out, FileAccess.WRITE)
		f.store_string("\n".join(_lines) + "\n")
		f.close()
		get_tree().quit()
		return
	_apply(_i)
