class_name UIKit
extends RefCounted
## Theme and small widget helpers shared by every UI panel.

const GREEN := Color("2a6b54")
const GREEN_D := Color("1d4d3c")
const CREAM := Color("f6f2e8")
const INK := Color("1f2421")
const MUTED := Color("6b706c")
const RED := Color("c8452f")
const GOLD := Color("e6a93a")

static var _theme: Theme


static func theme() -> Theme:
	if _theme:
		return _theme
	_theme = Theme.new()
	var font: Font = null
	for p in ["res://assets/fonts/Poppins-Medium.ttf", "res://assets/fonts/Poppins-Regular.ttf"]:
		if ResourceLoader.exists(p):
			font = load(p)
			break
	if font == null:
		var dir := DirAccess.open("res://assets/fonts")
		if dir:
			for f in dir.get_files():
				if f.ends_with(".ttf") or f.ends_with(".otf"):
					font = load("res://assets/fonts/" + f)
					break
	if font:
		_theme.default_font = font
	_theme.default_font_size = 18
	var panel := StyleBoxFlat.new()
	panel.bg_color = CREAM
	panel.set_corner_radius_all(14)
	panel.set_content_margin_all(18)
	panel.shadow_color = Color(0, 0, 0, 0.35)
	panel.shadow_size = 18
	_theme.set_stylebox("panel", "PanelContainer", panel)
	_theme.set_color("font_color", "Label", INK)
	for st in ["normal", "hover", "pressed", "disabled", "focus"]:
		var b := StyleBoxFlat.new()
		b.set_corner_radius_all(9)
		b.content_margin_left = 14
		b.content_margin_right = 14
		b.content_margin_top = 7
		b.content_margin_bottom = 7
		match st:
			"normal": b.bg_color = GREEN
			"hover": b.bg_color = GREEN.lightened(0.12)
			"pressed": b.bg_color = GREEN_D
			"disabled": b.bg_color = Color(0.75, 0.76, 0.74)
			"focus":
				b.bg_color = Color(0, 0, 0, 0)
				b.draw_center = false
				b.border_color = GOLD
				b.set_border_width_all(2)
		_theme.set_stylebox(st, "Button", b)
	_theme.set_color("font_color", "Button", Color.WHITE)
	_theme.set_color("font_hover_color", "Button", Color.WHITE)
	_theme.set_color("font_pressed_color", "Button", Color.WHITE)
	_theme.set_color("font_disabled_color", "Button", Color(1, 1, 1, 0.7))
	var le := StyleBoxFlat.new()
	le.bg_color = Color.WHITE
	le.border_color = Color(0.8, 0.8, 0.78)
	le.set_border_width_all(1)
	le.set_corner_radius_all(7)
	le.set_content_margin_all(8)
	_theme.set_stylebox("normal", "LineEdit", le)
	_theme.set_color("font_color", "LineEdit", INK)
	_theme.set_color("font_color", "CheckBox", INK)
	_theme.set_color("font_hover_color", "CheckBox", INK)
	_theme.set_color("font_pressed_color", "CheckBox", INK)
	var tab_sel := StyleBoxFlat.new()
	tab_sel.bg_color = GREEN
	tab_sel.set_corner_radius_all(8)
	tab_sel.set_content_margin_all(8)
	var tab_un := tab_sel.duplicate() as StyleBoxFlat
	tab_un.bg_color = Color(0.86, 0.85, 0.8)
	_theme.set_stylebox("tab_selected", "TabBar", tab_sel)
	_theme.set_stylebox("tab_unselected", "TabBar", tab_un)
	_theme.set_stylebox("tab_hovered", "TabBar", tab_un)
	_theme.set_color("font_selected_color", "TabBar", Color.WHITE)
	_theme.set_color("font_unselected_color", "TabBar", INK)
	_theme.set_color("font_hovered_color", "TabBar", INK)
	var tc_panel := StyleBoxFlat.new()
	tc_panel.bg_color = Color(0, 0, 0, 0)
	_theme.set_stylebox("panel", "TabContainer", tc_panel)
	return _theme


static func label(text: String, size := 18, color := INK, bold := false) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	if bold:
		l.add_theme_constant_override("outline_size", 1)
		l.add_theme_color_override("font_outline_color", color)
	return l


static func button(text: String, cb: Callable, min_w := 0) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_ALL
	if min_w > 0:
		b.custom_minimum_size.x = min_w
	b.pressed.connect(func() -> void:
		Sfx.play("ui_click", Vector3.INF, -8.0, 0.0)
		cb.call())
	return b


static func hbox(sep := 10) -> HBoxContainer:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", sep)
	return h


static func vbox(sep := 10) -> VBoxContainer:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", sep)
	return v


static func spacer() -> Control:
	var c := Control.new()
	c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return c


static func clear(n: Node) -> void:
	for c in n.get_children():
		c.queue_free()


## A centred modal window with a title and a close button. Returns {root, body}.
static func window(title: String, min_size: Vector2, on_close: Callable) -> Dictionary:
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_STOP
	var dim := ColorRect.new()
	dim.color = Color(0.05, 0.07, 0.06, 0.45)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(center)
	var panel := PanelContainer.new()
	panel.custom_minimum_size = min_size
	center.add_child(panel)
	var v := vbox(14)
	panel.add_child(v)
	var head := hbox()
	head.add_child(label(title, 26, GREEN_D, true))
	head.add_child(spacer())
	head.add_child(button("Close  [Esc]", on_close))
	v.add_child(head)
	var body := vbox(10)
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(body)
	return {"root": root, "body": body, "panel": panel}


static func scroll(child: Control, min_h := 360) -> ScrollContainer:
	var s := ScrollContainer.new()
	s.custom_minimum_size.y = min_h
	s.size_flags_vertical = Control.SIZE_EXPAND_FILL
	s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	child.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	s.add_child(child)
	return s
