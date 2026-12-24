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
const CARD := Color("fffdf8")
const LINE := Color("e0dac9")
const GREEN_L := Color("dcebe1")

# Spacing grid (px) and type scale. Every panel uses these, nothing ad hoc.
const S1 := 4
const S2 := 8
const S3 := 12
const S4 := 16
const S5 := 24
const T_CAPTION := 14
const T_BODY := 17
const T_LEAD := 20
const T_H2 := 24
const T_H1 := 32
const T_DISPLAY := 54

static var _theme: Theme
static var _fonts := {}
static var _lang := "en"

## Poppins ships in assets/fonts (game) with a copy in tools/blender/fonts (label baking).
const FONT_DIRS := ["res://assets/fonts/", "res://tools/blender/fonts/"]
## Keyword in a Noto file name that should win for a language (Han glyphs differ per language).
const LANG_FONT_KEY := {"ja": "JP", "zh_CN": "SC", "ko": "KR"}


## Poppins weight ("Regular", "SemiBold"...) as one persistent FontVariation whose fallbacks
## (Noto, for Cyrillic / Greek / CJK) follow the current language. Null when Poppins is missing.
static func _font(weight: String) -> Font:
	if _fonts.has(weight):
		return _fonts[weight]
	var base: Font = null
	for d: String in FONT_DIRS:
		var p := d + "Poppins-%s.ttf" % weight
		if ResourceLoader.exists(p):
			base = load(p) as Font
			if base:
				break
	var f: FontVariation = null
	if base:
		f = FontVariation.new()
		f.base_font = base
		f.fallbacks = _fallback_fonts(weight)
	_fonts[weight] = f
	return f


## Noto files found in assets/fonts (any name starting with "Noto"), the language's own first.
static func _fallback_fonts(weight: String) -> Array[Font]:
	var out: Array[Font] = []
	var files: Array[String] = []
	var da := DirAccess.open("res://assets/fonts")
	if da:
		for fn in da.get_files():
			var n := fn.trim_suffix(".import")
			if n.begins_with("Noto") and (n.ends_with(".ttf") or n.ends_with(".otf") or n.ends_with(".ttc")) and not files.has(n):
				files.append(n)
	files.sort()
	var key: String = LANG_FONT_KEY.get(_lang, "")
	var want_bold := weight != "Regular"
	var rank := func(n: String) -> int:
		var r := 0
		if key != "" and key in n:
			r -= 20
		if want_bold == ("Bold" in n or "SemiBold" in n):
			r -= 5
		if "Sans" in n and not ("JP" in n or "SC" in n or "KR" in n):
			r -= 1
		return r
	files.sort_custom(func(a: String, b: String) -> bool: return rank.call(a) < rank.call(b))
	for n in files:
		var path := "res://assets/fonts/" + n
		if ResourceLoader.exists(path):
			var f := load(path) as Font
			if f:
				out.append(f)
	return out


## Switches font fallbacks for a language ("ja" gets Japanese Han first...). Live: the same
## font objects are reused, so every label updates.
static func set_language(lang: String) -> void:
	_lang = lang
	for w: String in _fonts:
		var f := _fonts[w] as FontVariation
		if f:
			f.fallbacks = _fallback_fonts(w)


static func font_regular() -> Font:
	return _font("Regular")


static func font_bold() -> Font:
	var f := _font("SemiBold")
	return f if f else _font("Bold")


## Accessibility: with the colour-blind palette on, "good" is blue and "bad" orange (Okabe-Ito),
## so gains and losses never rely on a red/green difference. Charts use distinct markers too.
static func colorblind() -> bool:
	return bool(Settings.get_v("colorblind", false))


static func good() -> Color:
	return Color("0072b2") if colorblind() else GREEN


static func bad() -> Color:
	return Color("d55e00") if colorblind() else RED


## Chart series colours: [0] main, [1] second, [2], [3].
static func series_color(i: int) -> Color:
	var pal: Array = [Color("0072b2"), Color("e69f00"), Color("009e73"), Color("cc79a7")] if colorblind() \
		else [Color("2a6b54"), Color("e6a93a"), Color("4f7fbf"), Color("a8643c")]
	return pal[i % pal.size()]


## Viewport size in UI units (shrinks when the UI scale grows).
static func view_size() -> Vector2:
	var tree := Engine.get_main_loop() as SceneTree
	return tree.root.get_visible_rect().size if tree else Vector2(1920, 1080)


static func _flat(bg: Color, radius := 9, border := Color(0, 0, 0, 0), bw := 0) -> StyleBoxFlat:
	var b := StyleBoxFlat.new()
	b.bg_color = bg
	b.set_corner_radius_all(radius)
	if bw > 0:
		b.border_color = border
		b.set_border_width_all(bw)
	return b


static func _btn_styles(t: Theme, type: String, base: String, bg: Color, hover: Color, press: Color, fg: Color, radius := 9, border := Color(0, 0, 0, 0), bw := 0) -> void:
	if base != "":   # "Button" is a built-in type, not a variation of anything
		t.set_type_variation(type, base)
	for st in ["normal", "hover", "pressed", "disabled", "hover_pressed"]:
		var b := _flat(bg, radius, border, bw)
		b.content_margin_left = S3 + 2
		b.content_margin_right = S3 + 2
		b.content_margin_top = 7
		b.content_margin_bottom = 7
		match st:
			"hover", "hover_pressed": b.bg_color = hover
			"pressed": b.bg_color = press
			"disabled":
				b.bg_color = bg.lerp(Color(0.8, 0.8, 0.78), 0.55)
				b.border_color = border.lerp(Color(0.8, 0.8, 0.78), 0.5)
		t.set_stylebox(st, type, b)
	var fb := _flat(Color(0, 0, 0, 0), radius, GOLD, 3)
	fb.draw_center = false
	fb.content_margin_left = S3 + 2
	fb.content_margin_right = S3 + 2
	fb.content_margin_top = 7
	fb.content_margin_bottom = 7
	t.set_stylebox("focus", type, fb)
	for c in ["font_color", "font_hover_color", "font_pressed_color", "font_hover_pressed_color", "font_focus_color"]:
		t.set_color(c, type, fg)
	t.set_color("font_disabled_color", type, fg.lerp(Color(0.55, 0.57, 0.55), 0.55))


static func _dot_icon(d: int, col: Color, ring: Color) -> ImageTexture:
	var img := Image.create(d, d, false, Image.FORMAT_RGBA8)
	var c := Vector2(d, d) * 0.5
	for y in d:
		for x in d:
			var r := Vector2(x + 0.5, y + 0.5).distance_to(c)
			var cover := clampf(d * 0.5 - r, 0.0, 1.0)
			if cover > 0.0:
				var col2 := col if r < d * 0.5 - 2.5 else ring
				col2.a *= cover
				img.set_pixel(x, y, col2)
	return ImageTexture.create_from_image(img)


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
	_theme.default_font_size = T_BODY + 1
	var panel := _flat(CREAM, 18)
	panel.set_content_margin_all(S5 - 4)
	panel.shadow_color = Color(0, 0, 0, 0.35)
	panel.shadow_size = 18
	_theme.set_stylebox("panel", "PanelContainer", panel)
	_theme.set_color("font_color", "Label", INK)
	# Primary button (green) plus variations: secondary (outlined), danger, nav (list), nav-on.
	_btn_styles(_theme, "Button", "", GREEN, GREEN.lightened(0.12), GREEN_D, Color.WHITE)
	_theme.set_color("font_disabled_color", "Button", Color(1, 1, 1, 0.88))
	_btn_styles(_theme, "SecondaryButton", "Button", CARD, GREEN_L, GREEN_L.darkened(0.08), GREEN_D, 9, LINE.darkened(0.1), 1)
	_btn_styles(_theme, "DangerButton", "Button", RED, RED.lightened(0.12), RED.darkened(0.2), Color.WHITE)
	_btn_styles(_theme, "NavButton", "Button", Color(0, 0, 0, 0), GREEN_L, GREEN_L.darkened(0.06), INK, 9)
	_btn_styles(_theme, "NavButtonOn", "Button", GREEN, GREEN.lightened(0.08), GREEN_D, Color.WHITE, 9)
	_btn_styles(_theme, "IconButton", "Button", CARD, GREEN_L, GREEN_L.darkened(0.08), GREEN_D, 17, LINE.darkened(0.1), 1)
	for nv in ["NavButton", "NavButtonOn"]:
		for stn in ["normal", "hover", "pressed", "disabled", "hover_pressed"]:
			(_theme.get_stylebox(stn, nv) as StyleBoxFlat).content_margin_top = 6
			(_theme.get_stylebox(stn, nv) as StyleBoxFlat).content_margin_bottom = 6
		_theme.set_constant("h_separation", nv, 8)
	_theme.set_color("font_color", "LineEdit", INK)
	var le := _flat(Color.WHITE, 8, LINE.darkened(0.12), 1)
	le.set_content_margin_all(S2)
	_theme.set_stylebox("normal", "LineEdit", le)
	var lef := _flat(Color.WHITE, 8, GREEN, 2)
	lef.set_content_margin_all(S2)
	_theme.set_stylebox("focus", "LineEdit", lef)
	_theme.set_color("font_placeholder_color", "LineEdit", MUTED)
	_theme.set_color("caret_color", "LineEdit", GREEN_D)
	_theme.set_color("selection_color", "LineEdit", Color(GREEN, 0.3))
	# Check boxes
	_theme.set_color("font_color", "CheckBox", INK)
	for c in ["font_hover_color", "font_pressed_color", "font_hover_pressed_color", "font_focus_color"]:
		_theme.set_color(c, "CheckBox", INK)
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
	var cbh := _flat(Color(GREEN, 0.10), 6)
	cbh.set_content_margin_all(4)
	_theme.set_stylebox("hover", "CheckBox", cbh)
	var cbf := _flat(Color(0, 0, 0, 0), 6, GOLD, 2)
	cbf.draw_center = false
	_theme.set_stylebox("focus", "CheckBox", cbf)
	# Sliders and progress bars
	var track := _flat(Color(0.86, 0.85, 0.8), 4)
	track.content_margin_top = 4
	track.content_margin_bottom = 4
	_theme.set_stylebox("slider", "HSlider", track)
	_theme.set_stylebox("grabber_area", "HSlider", _flat(GREEN, 4))
	_theme.set_stylebox("grabber_area_highlight", "HSlider", _flat(GREEN.lightened(0.1), 4))
	_theme.set_icon("grabber", "HSlider", _dot_icon(24, GREEN_D, Color.WHITE))
	_theme.set_icon("grabber_highlight", "HSlider", _dot_icon(24, GOLD, Color.WHITE))
	_theme.set_icon("grabber_disabled", "HSlider", _dot_icon(24, MUTED, Color.WHITE))
	_theme.set_stylebox("background", "ProgressBar", _flat(Color(0.86, 0.85, 0.8), 7))
	_theme.set_stylebox("fill", "ProgressBar", _flat(GOLD, 7))
	# Dropdown popup (language, graphics)
	var pop := _flat(CARD, 10, LINE.darkened(0.15), 1)
	pop.set_content_margin_all(S2)
	_theme.set_stylebox("panel", "PopupMenu", pop)
	_theme.set_stylebox("hover", "PopupMenu", _flat(GREEN_L, 6))
	_theme.set_color("font_color", "PopupMenu", INK)
	_theme.set_color("font_hover_color", "PopupMenu", GREEN_D)
	_theme.set_color("font_disabled_color", "PopupMenu", MUTED)
	_theme.set_constant("v_separation", "PopupMenu", 8)
	_theme.set_constant("item_start_padding", "PopupMenu", 8)
	_theme.set_constant("item_end_padding", "PopupMenu", 8)
	# Scroll bars: slim
	for sb in ["VScrollBar", "HScrollBar"]:
		_theme.set_stylebox("scroll", sb, _flat(Color(0, 0, 0, 0.05), 6))
		_theme.set_stylebox("grabber", sb, _flat(Color(GREEN, 0.45), 6))
		_theme.set_stylebox("grabber_highlight", sb, _flat(GREEN, 6))
		_theme.set_stylebox("grabber_pressed", sb, _flat(GREEN_D, 6))
	# Tabs
	var tab_sel := _flat(GREEN, 8)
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
	_theme.set_stylebox("panel", "TabContainer", StyleBoxEmpty.new())
	return _theme


## A light "card" panel: the one surface used for grouped content inside windows.
static func card(pad := S3, bg := CARD) -> PanelContainer:
	var p := PanelContainer.new()
	var sb := _flat(bg, 12, LINE, 1)
	sb.set_content_margin_all(pad)
	p.add_theme_stylebox_override("panel", sb)
	return p


## Rounded tag, e.g. "OPEN", "Level 3", "Hired".
static func chip(text: String, bg := GREEN_L, fg := GREEN_D, size := T_CAPTION) -> PanelContainer:
	var p := PanelContainer.new()
	var sb := _flat(bg, 20)
	sb.content_margin_left = 10
	sb.content_margin_right = 10
	sb.content_margin_top = 2
	sb.content_margin_bottom = 2
	p.add_theme_stylebox_override("panel", sb)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(label(text, size, fg, true))
	return p


## Wraps long text instead of growing the window (survives +40 % longer languages).
static func wrapl(l: Label, min_w := 0) -> Label:
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if min_w > 0:
		l.custom_minimum_size.x = min_w
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return l


static func heading(text: String, size := T_LEAD, color := GREEN_D) -> Label:
	return label(text, size, color, true)


static func muted(text: String, size := T_CAPTION + 1) -> Label:
	return wrapl(label(text, size, MUTED))


## Label + value on one row ("Cash      $120.00"); the label wraps, the value stays on the right.
static func kv(k: String, v: String, vcol := INK, strong := false) -> HBoxContainer:
	var r := hbox(S3)
	var kl := wrapl(label(k, T_BODY, INK if strong else MUTED, strong))
	r.add_child(kl)
	var vl := label(v, T_BODY, vcol, true)
	vl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	r.add_child(vl)
	return r


## Big number with a caption above it: used for stat tiles.
static func stat(title: String, value: String, vcol := INK) -> PanelContainer:
	var c := card(S3)
	c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var v := vbox(0)
	c.add_child(v)
	var t := wrapl(label(title, T_CAPTION, MUTED))   # long captions wrap instead of being cut
	v.add_child(t)
	var val := label(value, T_LEAD, vcol, true)
	val.clip_text = true
	val.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	v.add_child(val)
	return c


static func progress(frac: float, h := 10, color := GOLD) -> ProgressBar:
	var bar := ProgressBar.new()
	bar.show_percentage = false
	bar.max_value = 1.0
	bar.step = 0.001
	bar.value = frac
	bar.custom_minimum_size = Vector2(120, h)
	bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bar.add_theme_stylebox_override("fill", _flat(color, h / 2))
	bar.add_theme_stylebox_override("background", _flat(Color(0.86, 0.85, 0.8), h / 2))
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return bar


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


## kind: "" primary, "secondary", "danger", "nav", "nav_on", "icon".
static func button(text: String, cb: Callable, min_w := 0, kind := "") -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_ALL
	b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	match kind:
		"secondary": b.theme_type_variation = "SecondaryButton"
		"danger": b.theme_type_variation = "DangerButton"
		"nav": b.theme_type_variation = "NavButton"
		"nav_on": b.theme_type_variation = "NavButtonOn"
		"icon": b.theme_type_variation = "IconButton"
	if min_w > 0:
		b.custom_minimum_size.x = min_w
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART   # width is known, so long words wrap
	b.pressed.connect(func() -> void:
		Sfx.play("ui_click", Vector3.INF, -8.0, 0.0)
		cb.call())
	return b


## Single-line button that trims with an ellipsis instead of growing (lists, sidebars).
static func slim_button(text: String, cb: Callable, kind := "secondary", min_w := 0) -> Button:
	var b := button(text, cb, 0, kind)
	b.clip_text = true
	b.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	b.tooltip_text = text
	if min_w > 0:
		b.custom_minimum_size.x = min_w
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


static func spacer_v() -> Control:
	var c := Control.new()
	c.size_flags_vertical = Control.SIZE_EXPAND_FILL
	return c


static func clear(n: Node) -> void:
	for c in n.get_children():
		c.queue_free()


## A centred modal window with a title and a close button. Returns {root, body, panel}.
## The window never grows past the screen: its minimum is clamped to the viewport.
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
	var vs := view_size()
	panel.custom_minimum_size = Vector2(minf(min_size.x, vs.x - 48), minf(min_size.y, vs.y - 48))
	center.add_child(panel)
	var v := vbox(S3 + 2)
	panel.add_child(v)
	var head := hbox(S3)
	var tl := label(title, T_H2 + 2, GREEN_D, true)
	tl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(tl)
	head.add_child(button("%s  [Esc]" % TranslationServer.translate("Close"), on_close, 0, "secondary"))
	v.add_child(head)
	var body := vbox(S3 - 2)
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
