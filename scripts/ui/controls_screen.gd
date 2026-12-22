class_name ControlsScreen
extends RefCounted
## Controls reference with keyboard rebinding (saved in settings.cfg as "keys"), the gamepad layout
## and the photo-mode hint.

## [action, label] in display order. Labels go through translate() when shown.
const ACTIONS := [
	["move_forward", "Move forward"], ["move_back", "Move back"], ["move_left", "Move left"], ["move_right", "Move right"],
	["sprint", "Sprint"], ["jump", "Jump"], ["interact", "Use / pick up / stock"], ["drop", "Drop the case"],
	["rotate_left", "Rotate left"], ["rotate_right", "Rotate right"], ["open_phone", "Phone"], ["quick_save", "Quick save"],
	["quick_load", "Quick load"], ["pause", "Pause menu"],
]
## Gamepad layout (fixed): [button, what it does].
const PAD_ROWS := [["Left stick", "Move"], ["A", "Use / pick up / stock"], ["X", "Take items back"], ["Y", "Drop the case"],
	["B", "Jump · back in menus"], ["Back", "Phone"], ["Start", "Pause menu"], ["D-pad / A", "Move around menus"]]


class Capturer extends Node:
	signal captured(event: InputEventKey)
	signal cancelled
	var active := false

	func _input(event: InputEvent) -> void:
		if not active or not (event is InputEventKey) or not event.pressed or event.echo:
			return
		get_viewport().set_input_as_handled()
		var k := event as InputEventKey
		if k.physical_keycode == KEY_ESCAPE:
			cancelled.emit()
		else:
			captured.emit(k)


## Display text of the first key bound to an action ("W", "Tab", ...).
static func key_text(action: String) -> String:
	if InputMap.has_action(action):
		for e in InputMap.action_get_events(action):
			if e is InputEventKey:
				return (e as InputEventKey).as_text_physical_keycode()
	return "—"


static func open(ui: UIRoot) -> void:
	var w := UIKit.window(TranslationServer.translate("Controls"), Vector2(780, 0), func() -> void: ui.pop())
	var body: VBoxContainer = w["body"]
	var col := UIKit.vbox(UIKit.S2)
	body.add_child(UIKit.scroll(col, mini(560, int(UIKit.view_size().y) - 230)))
	col.add_child(UIKit.muted(TranslationServer.translate("Click a key, then press the new key. Esc cancels.")))
	var cap := Capturer.new()
	w["root"].add_child(cap)
	var buttons := {}
	var pending := [""]
	var status := UIKit.wrapl(UIKit.label("", UIKit.T_CAPTION + 1, UIKit.RED))
	var refresh := func() -> void:
		for a: String in buttons:
			(buttons[a] as Button).text = TranslationServer.translate("Press a key…") if pending[0] == a else key_text(a)
	cap.cancelled.connect(func() -> void:
		cap.active = false
		pending[0] = ""
		refresh.call())
	cap.captured.connect(func(e: InputEventKey) -> void:
		var action: String = pending[0]
		cap.active = false
		pending[0] = ""
		var other := Settings.rebind(action, e.physical_keycode)
		status.text = TranslationServer.translate("Swapped with: %s") % TranslationServer.translate(other) if other != "" else ""
		refresh.call())
	var card := UIKit.card(UIKit.S3)
	var rows := UIKit.vbox(UIKit.S1 + 1)
	card.add_child(rows)
	col.add_child(card)
	for a: Array in ACTIONS:
		var r := UIKit.hbox(UIKit.S3)
		var act: String = a[0]
		r.add_child(UIKit.wrapl(UIKit.label(TranslationServer.translate(str(a[1])), UIKit.T_BODY)))
		var b := UIKit.button("", func() -> void:
			pending[0] = act
			cap.active = true
			refresh.call(), 150, "secondary")
		b.custom_minimum_size = Vector2(150, 36)
		buttons[act] = b
		r.add_child(b)
		rows.add_child(r)
	col.add_child(status)
	col.add_child(UIKit.button(TranslationServer.translate("Reset to defaults"), func() -> void:
		Settings.reset_bindings()
		status.text = ""
		refresh.call(), 0, "secondary"))
	refresh.call()
	# fixed rows: mouse, photo mode, gamepad
	var more := UIKit.card(UIKit.S3)
	var mv := UIKit.vbox(UIKit.S1 + 1)
	more.add_child(mv)
	mv.add_child(UIKit.heading(TranslationServer.translate("Mouse and extras"), UIKit.T_BODY))
	mv.add_child(UIKit.kv(TranslationServer.translate("Left click"), TranslationServer.translate("Use / pick up / stock")))
	mv.add_child(UIKit.kv(TranslationServer.translate("Right click"), TranslationServer.translate("Take items back")))
	var photo := key_text("photo_mode") if InputMap.has_action("photo_mode") else "F2"
	mv.add_child(UIKit.kv(photo, TranslationServer.translate("Photo mode: free camera, hides the interface")))
	col.add_child(more)
	var pad := UIKit.card(UIKit.S3)
	var pv := UIKit.vbox(UIKit.S1 + 1)
	pad.add_child(pv)
	pv.add_child(UIKit.heading(TranslationServer.translate("Gamepad"), UIKit.T_BODY))
	for p: Array in PAD_ROWS:
		pv.add_child(UIKit.kv(TranslationServer.translate(str(p[0])), TranslationServer.translate(str(p[1]))))
	col.add_child(pad)
	ui.push(w["root"], false, func() -> void: open(ui))
