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
static var _fonts := {}

## Poppins ships in assets/fonts (game) with a copy in tools/blender/fonts (label baking).
const FONT_DIRS := ["res://assets/fonts/", "res://tools/blender/fonts/"]


## Loads a Poppins weight ("Regular", "SemiBold", "Bold"...) or returns null (engine default).
static func _font(weight: String) -> Font:
	if _fonts.has(weight):
		return _fonts[weight]
	var f: Font = null
	for d: String in FONT_DIRS:
		var p := d + "Poppins-%s.ttf" % weight
		if ResourceLoader.exists(p):
			f = load(p) as Font
			if f:
				break
	_fonts[weight] = f
	return f


static func font_regular() -> Font:
	return _font("Regular")


static func font_bold() -> Font:
	var f := _font("SemiBold")
	return f if f else _font("Bold")


static func theme() -> Theme:
	if _theme:
		return _theme
	_theme = Theme.new()
	var font := font_regular()
	if font:
		_theme.default_font = font
	var bold := font_bold()
	if bold:
		_theme.set_font("font", "Button", bold)
		_theme.set_font("font", "TabBar", bold)
		_theme.set_font("font", "CheckBox", font)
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
			"disabled": b.bg_color = Color(0.6, 0.63, 0.61)
			"focus":
				b.bg_color = Color(0, 0, 0, 0)
				b.draw_center = false
				b.border_color = GOLD
				b.set_border_width_all(2)
		_theme.set_stylebox(st, "Button", b)
	_theme.set_color("font_color", "Button", Color.WHITE)
	_theme.set_color("font_hover_color", "Button", Color.WHITE)
	_theme.set_color("font_pressed_color", "Button", Color.WHITE)
	_theme.set_color("font_disabled_color", "Button", Color(1, 1, 1, 0.88))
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
	_theme.set_color("font_hover_pressed_color", "CheckBox", INK)
	_theme.set_color("font_focus_color", "CheckBox", INK)
	_theme.set_color("font_disabled_color", "CheckBox", MUTED)
	_theme.set_icon("checked", "CheckBox", _check_icon(true, false))
	_theme.set_icon("unchecked", "CheckBox", _check_icon(false, false))
	_theme.set_icon("checked_disabled", "CheckBox", _check_icon(true, true))
	_theme.set_icon("unchecked_disabled", "CheckBox", _check_icon(false, true))
	_theme.set_constant("h_separation", "CheckBox", 10)
	for st in ["normal", "pressed", "disabled", "hover_pressed"]:
		var cb := StyleBoxEmpty.new()
		cb.set_content_margin_all(4)
		_theme.set_stylebox(st, "CheckBox", cb)
	var cbh := StyleBoxFlat.new()
	cbh.bg_color = Color(GREEN, 0.10)
	cbh.set_corner_radius_all(6)
	cbh.set_content_margin_all(4)
	_theme.set_stylebox("hover", "CheckBox", cbh)
	var cbf := StyleBoxFlat.new()
	cbf.draw_center = false
	cbf.border_color = GOLD
	cbf.set_border_width_all(2)
	cbf.set_corner_radius_all(6)
	_theme.set_stylebox("focus", "CheckBox", cbf)
	_theme.set_color("font_placeholder_color", "LineEdit", MUTED)
	var tab_sel := StyleBoxFlat.new()
	tab_sel.bg_color = GREEN
	tab_sel.set_corner_radius_all(8)
	tab_sel.set_content_margin_all(8)
	tab_sel.content_margin_left = 16
	tab_sel.content_margin_right = 16
	var tab_un := tab_sel.duplicate() as StyleBoxFlat
	tab_un.bg_color = Color(0.86, 0.85, 0.8)
	var tab_hov := tab_sel.duplicate() as StyleBoxFlat
	tab_hov.bg_color = Color(0.78, 0.82, 0.77)
	for tt in ["TabBar", "TabContainer"]:
		_theme.set_stylebox("tab_selected", tt, tab_sel)
		_theme.set_stylebox("tab_unselected", tt, tab_un)
		_theme.set_stylebox("tab_hovered", tt, tab_hov)
		_theme.set_stylebox("tab_focus", tt, StyleBoxEmpty.new())
		_theme.set_color("font_selected_color", tt, Color.WHITE)
		_theme.set_color("font_unselected_color", tt, INK)
		_theme.set_color("font_hovered_color", tt, INK)
		if bold:
			_theme.set_font("font", tt, bold)
	_theme.set_constant("side_margin", "TabContainer", 0)
	_theme.set_constant("h_separation", "TabContainer", 6)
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
		var bf := font_bold()
		if bf:
			l.add_theme_font_override("font", bf)
		else:
			l.add_theme_constant_override("outline_size", 1)
			l.add_theme_color_override("font_outline_color", color)
	return l


## "−$1.20" for a cost line, but never "−$0.00".
static func minus(cents: int) -> String:
	return Money.fmt(cents) if cents == 0 else "−" + Money.fmt(absi(cents))


## Signed amount for bridges: "+$1.20", "−$3.00", "$0.00".
static func signed(cents: int) -> String:
	if cents == 0:
		return Money.fmt(0)
	return ("+" if cents > 0 else "−") + Money.fmt(absi(cents))


## Whole dollars, rounded up so "$1" still shows when a few cents remain: "$2,500".
static func dollars(cents: int) -> String:
	var up := (maxi(0, cents) + 99) / 100 * 100
	return Money.fmt(up).trim_suffix(".00")


## A dark rounded pill used behind HUD text over the 3D view.
static func dark_pill(alpha := 0.62, radius := 10) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.06, 0.08, 0.07, alpha)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = 14
	sb.content_margin_right = 14
	sb.content_margin_top = 6
	sb.content_margin_bottom = 6
	return sb


## Checkbox glyph drawn in code so it reads on the cream panels (the engine's is for dark themes).
static func _check_icon(on: bool, disabled: bool) -> ImageTexture:
	var n := 24
	var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
	var fill := GREEN if on else Color.WHITE
	var border := GREEN_D if on else Color(0.42, 0.45, 0.43)
	if disabled:
		fill = fill.lerp(Color(0.85, 0.85, 0.83), 0.6)
		border = border.lerp(Color(0.8, 0.8, 0.78), 0.6)
	var half := Vector2(10.0, 10.0)
	var c := Vector2(n, n) * 0.5
	var a := Vector2(6.5, 12.5)
	var b := Vector2(10.5, 16.5)
	var e := Vector2(17.5, 7.5)
	for y in n:
		for x in n:
			var p := Vector2(x + 0.5, y + 0.5)
			var q := (p - c).abs() - half + Vector2(4, 4)
			var sd := Vector2(maxf(q.x, 0), maxf(q.y, 0)).length() + minf(maxf(q.x, q.y), 0.0) - 4.0
			var cover := clampf(0.5 - sd, 0.0, 1.0)
			if cover <= 0.0:
				continue
			var col := fill if sd < -2.0 else border
			if sd >= -2.0 and sd < -1.0:
				col = border.lerp(fill, -1.0 - sd)
			if on:
				var dt := minf(Geometry2D.get_closest_point_to_segment(p, a, b).distance_to(p), Geometry2D.get_closest_point_to_segment(p, b, e).distance_to(p))
				col = col.lerp(Color.WHITE, clampf(2.4 - dt, 0.0, 1.0))
			col.a *= cover
			img.set_pixel(x, y, col)
	return ImageTexture.create_from_image(img)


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
