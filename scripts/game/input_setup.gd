class_name InputSetup
extends RefCounted
## Creates the game's input actions at runtime (TECH §5), so project.godot stays small.

const KEYS := {
	"move_forward": [KEY_W, KEY_UP],
	"move_back": [KEY_S, KEY_DOWN],
	"move_left": [KEY_A, KEY_LEFT],
	"move_right": [KEY_D, KEY_RIGHT],
	"jump": [KEY_SPACE],
	"sprint": [KEY_SHIFT],
	"interact": [KEY_E],
	"drop": [KEY_G],
	"open_phone": [KEY_TAB],
	"pause": [KEY_ESCAPE],
	"rotate_left": [KEY_Q],
	"rotate_right": [KEY_R],
	"cycle_case": [KEY_C],
	"photo_mode": [KEY_F2],
	"quick_save": [KEY_F5],
	"quick_load": [KEY_F9],
}
const MOUSE := {"interact": MOUSE_BUTTON_LEFT, "secondary": MOUSE_BUTTON_RIGHT}
const PAD_BUTTONS := {"interact": JOY_BUTTON_A, "secondary": JOY_BUTTON_X, "drop": JOY_BUTTON_Y, "open_phone": JOY_BUTTON_BACK, "pause": JOY_BUTTON_START, "jump": JOY_BUTTON_B}


static func setup() -> void:
	for action: String in KEYS:
		_ensure(action)
		for k: int in KEYS[action]:
			var e := InputEventKey.new()
			e.physical_keycode = k as Key
			InputMap.action_add_event(action, e)
	for action: String in MOUSE:
		_ensure(action)
		var m := InputEventMouseButton.new()
		m.button_index = MOUSE[action] as MouseButton
		InputMap.action_add_event(action, m)
	for action: String in PAD_BUTTONS:
		_ensure(action)
		var b := InputEventJoypadButton.new()
		b.button_index = PAD_BUTTONS[action] as JoyButton
		InputMap.action_add_event(action, b)
	_axis("move_left", JOY_AXIS_LEFT_X, -1.0)
	_axis("move_right", JOY_AXIS_LEFT_X, 1.0)
	_axis("move_forward", JOY_AXIS_LEFT_Y, -1.0)
	_axis("move_back", JOY_AXIS_LEFT_Y, 1.0)


static func _ensure(action: String) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.25)


static func _axis(action: String, axis: JoyAxis, value: float) -> void:
	_ensure(action)
	var a := InputEventJoypadMotion.new()
	a.axis = axis
	a.axis_value = value
	InputMap.action_add_event(action, a)
