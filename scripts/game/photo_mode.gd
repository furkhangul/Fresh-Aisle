class_name PhotoMode
extends Node
## Photo mode (F2): free camera, interface hidden, [Space] or left click saves a PNG to
## user://photos/, wheel changes the field of view, Shift is faster, [F2] or [Esc] returns.

var main: Node
var active := false
var cam: Camera3D
var _yaw := 0.0
var _pitch := 0.0
var _flash: ColorRect
var _layer: CanvasLayer
var _last_path := ""


func setup(p_main: Node) -> PhotoMode:
	main = p_main
	name = "PhotoMode"
	process_mode = Node.PROCESS_MODE_ALWAYS
	return self


func _ready() -> void:
	_layer = CanvasLayer.new()
	_layer.layer = 128
	add_child(_layer)
	_flash = ColorRect.new()
	_flash.color = Color(1, 1, 1, 0)
	_flash.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_layer.add_child(_flash)


func _unhandled_input(e: InputEvent) -> void:
	if e.is_action_pressed("photo_mode"):
		if active:
			stop()
		elif can_start():
			start()
		get_viewport().set_input_as_handled()
		return
	if not active:
		return
	if e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var m := e as InputEventMouseMotion
		_yaw -= m.relative.x * 0.0022
		_pitch = clampf(_pitch - m.relative.y * 0.0022, -1.5, 1.5)
		cam.rotation = Vector3(_pitch, _yaw, 0)
	elif e is InputEventMouseButton and e.pressed:
		var b := e as InputEventMouseButton
		if b.button_index == MOUSE_BUTTON_WHEEL_UP:
			cam.fov = clampf(cam.fov - 3.0, 20.0, 100.0)
		elif b.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			cam.fov = clampf(cam.fov + 3.0, 20.0, 100.0)
		elif b.button_index == MOUSE_BUTTON_LEFT:
			capture()
	elif e.is_action_pressed("pause"):
		stop()
		get_viewport().set_input_as_handled()
	elif e is InputEventKey and e.pressed and not e.echo and (e as InputEventKey).physical_keycode == KEY_SPACE:
		capture()


func can_start() -> bool:
	return not main.ui.in_menu and not main.ui.is_modal_open() and not active


func start() -> void:
	active = true
	var pc: Camera3D = main.player.camera
	cam = Camera3D.new()
	cam.fov = pc.fov
	cam.near = 0.03
	main.add_child(cam)
	cam.global_transform = pc.global_transform
	_yaw = cam.rotation.y
	_pitch = cam.rotation.x
	cam.current = true
	main.player.input_enabled = false
	main.ui.visible = false
	main.ui.set_process_unhandled_input(false)
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func stop() -> void:
	if not active:
		return
	active = false
	main.player.camera.current = true
	cam.queue_free()
	cam = null
	main.player.input_enabled = true
	main.ui.visible = true
	main.ui.set_process_unhandled_input(true)
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _process(delta: float) -> void:
	if _flash.color.a > 0.0:
		_flash.color.a = maxf(0.0, _flash.color.a - delta * 3.0)
	if not active:
		return
	var v := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var up := (1.0 if Input.is_key_pressed(KEY_E) else 0.0) - (1.0 if Input.is_key_pressed(KEY_Q) else 0.0)
	var speed := 1.6 * (3.0 if Input.is_key_pressed(KEY_SHIFT) else 1.0)
	var move := cam.global_transform.basis * Vector3(v.x, 0, v.y) + Vector3(0, up, 0)
	cam.global_position += move * speed * delta


func capture() -> void:
	var img := get_viewport().get_texture().get_image()
	if img == null:
		return          # headless: nothing to render
	DirAccess.make_dir_recursive_absolute("user://photos")
	var t := Time.get_datetime_dict_from_system()
	_last_path = "user://photos/freshaisle_%04d%02d%02d_%02d%02d%02d.png" % [t.year, t.month, t.day, t.hour, t.minute, t.second]
	img.save_png(_last_path)
	_flash.color.a = 0.7
	Sfx.play("card_key", Vector3.INF, -6.0)
	print("[photo] ", ProjectSettings.globalize_path(_last_path))
