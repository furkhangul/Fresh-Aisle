class_name CineTool
extends Node
## Scripted camera shots for trailers (user arg --cine=<shot>). Record with Godot's movie maker:
##   godot --path . --write-movie out.avi --fixed-fps 30 --resolution 1920x1080 -- --autostart --cine=timelapse
## Each shot quits by itself. The first WARMUP seconds (customers arriving) are trimmed afterwards.

const WARMUP := 6.0
var main: Node
var shot := ""
var t := -WARMUP
var cam: Camera3D
var length := 12.0
var _stock_timer := 0.0
var _case: CaseBox
var _sid := ""
var _fix: Fixture


func setup(p_main: Node, p_shot: String) -> CineTool:
	main = p_main
	shot = p_shot
	return self


func _ready() -> void:
	var p: Player = main.player
	p.input_enabled = false
	p.set_physics_process(false)
	main.ui.hud.visible = shot == "stocking"
	main.ui.tutorial.stop()   # no tutorial card or arrows in clips
	main.ui.hints.force_blocked = true   # no tip cards in clips
	main.ui.set_process_input(false)           # stray keys must not open the phone or menus mid-clip
	main.ui.set_process_unhandled_input(false)
	cam = Camera3D.new()
	cam.fov = 60
	main.add_child(cam)
	cam.current = shot != "stocking"
	var day := (Clock.day() - 1) * 1440
	if shot != "stocking":
		(main.store["checkout"] as CheckoutCounter).set_cashier(true)   # nobody storms out on camera
	match shot:
		"timelapse":
			Clock.minutes = day + 16 * 60 + 30
			length = 14.0
		"store":
			Clock.minutes = day + 9 * 60
			length = 16.0
		"checkout":
			Clock.minutes = day + 9 * 60 + 20
			(main.store["checkout"] as CheckoutCounter).set_cashier(true)
			length = 14.0
		"stocking":
			Clock.minutes = day + 7 * 60 + 20
			length = 8.0
			_prepare_stocking()
	Clock.paused = false
	Engine.time_scale = 6.0          # warm-up: let customers come in quickly


func _prepare_stocking() -> void:
	var cases := get_tree().current_scene.find_children("*", "CaseBox", true, false)
	if cases.is_empty():
		return
	cases.sort_custom(func(a: CaseBox, b: CaseBox) -> bool: return a.units_left() > b.units_left())
	_case = cases[0]
	var pid := _case.product_id()
	var st: String = Catalog.get_product(pid).shelf_type
	for f: Fixture in main.store["fixtures"].values():
		if f.def["shelf_type"] != st:
			continue
		for sid in f.slot_ids():
			if Inventory.get_slot(sid).get("units", []).is_empty():
				_fix = f
				_sid = sid
				break
		if _fix:
			break


func _process(delta: float) -> void:
	if t < 0.0:
		t += delta / maxf(Engine.time_scale, 0.001)
		if t >= 0.0:
			Engine.time_scale = 1.0
			if shot == "timelapse":
				Clock.seconds_per_minute = 1.0 / 30.0   # 30 game minutes per second
			if shot == "stocking":
				_begin_stocking()
		return
	t += delta
	var k := clampf(t / length, 0.0, 1.0)
	var e := k * k * (3.0 - 2.0 * k)   # smoothstep
	match shot:
		"timelapse":
			cam.global_position = Vector3(lerpf(9.0, -7.0, e), 2.0 + e * 0.8, 16.0)
			cam.look_at(Vector3(lerpf(2.0, -1.0, e), 2.4, 4.0))
		"store":
			var a := Vector3(5.2, 1.75, 4.2)
			var b := Vector3(-4.8, 1.6, 3.6)
			cam.global_position = a.lerp(b, e) + Vector3(0, sin(t * 0.8) * 0.03, 0)
			cam.look_at(Vector3(lerpf(-2.5, 1.5, e), 1.0, -2.5))
		"checkout":
			cam.global_position = Vector3(lerpf(5.6, 4.4, e), 2.55, lerpf(4.7, 4.4, e))
			cam.look_at(Vector3(lerpf(2.6, 2.0, e), 0.9, 2.2))
		"stocking":
			_stock_timer += delta
			if _stock_timer > 0.55 and _case and _fix:
				_stock_timer = 0.0
				main.player._primary(true)
	if t >= length:
		get_tree().quit()


func _begin_stocking() -> void:
	var p: Player = main.player
	if _case == null or _fix == null:
		return
	for c in main.ui.hud._toasts.get_children():
		c.queue_free()
	p.pick_up(_case)
	p.set_physics_process(true)
	var r := _fix.slot_rect(_sid)
	var c := r.get_center()
	var front := _fix.to_global(Vector3(c.x, c.y, r.end.z - 0.01))
	var stand := _fix.approach_point(_sid) + (_fix.global_transform.basis.z * 0.35)
	p.global_position = Vector3(stand.x, 0.05, stand.z)
	var flat := Vector3(front.x - stand.x, 0, front.z - stand.z)
	p.rotation.y = atan2(-flat.x, -flat.z)
	await get_tree().physics_frame
	var d := front - p.camera.global_position
	p.camera.rotation.x = atan2(d.y, Vector2(d.x, d.z).length())
	p.input_enabled = true
	p.set_process_unhandled_input(false)
