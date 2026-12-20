class_name HUD
extends Control
## Always-on overlay: date/time/cash/stars bar, crosshair, interaction prompt, toasts.

var player: Player
var _date: Label
var _time: Label
var _cash: Label
var _stars: Label
var _weather: Label
var _prompt: Label
var _cross: Control
var _toasts: VBoxContainer
var _hint: Label
var _hint_pill: PanelContainer
var _level: Label
var _level_bar: ProgressBar
var _level_key := ""
var _right: VBoxContainer
var _goals: PanelContainer
var _goal_list: VBoxContainer
var _goal_head: Label
var _cash_shown := -1


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	theme = UIKit.theme()


func _ready() -> void:
	var bar := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.07, 0.1, 0.09, 0.72)
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 18
	sb.content_margin_right = 18
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	bar.add_theme_stylebox_override("panel", sb)
	bar.position = Vector2(24, 20)
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bar)
	var h := UIKit.hbox(26)
	var bar_v := UIKit.vbox(6)
	bar.add_child(bar_v)
	bar_v.add_child(h)
	_time = UIKit.label("07:00", 30, Color.WHITE, true)
	_date = UIKit.label("", 17, Color(0.85, 0.9, 0.87))
	var tcol := UIKit.vbox(0)
	tcol.add_child(_time)
	tcol.add_child(_date)
	h.add_child(tcol)
	_weather = UIKit.label("", 17, Color(0.85, 0.9, 0.87))
	h.add_child(_weather)
	_cash = UIKit.label("$0.00", 28, Color("9be3b8"), true)
	h.add_child(_cash)
	_stars = UIKit.label("", 22, UIKit.GOLD)
	h.add_child(_stars)
	var lv := UIKit.hbox(10)
	_level_bar = ProgressBar.new()
	_level_bar.show_percentage = false
	_level_bar.custom_minimum_size = Vector2(120, 8)
	_level_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_level_bar.max_value = 1.0
	_level_bar.step = 0.001
	_level_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(1, 1, 1, 0.15)
	bg.set_corner_radius_all(4)
	var fg := StyleBoxFlat.new()
	fg.bg_color = UIKit.GOLD
	fg.set_corner_radius_all(4)
	_level_bar.add_theme_stylebox_override("background", bg)
	_level_bar.add_theme_stylebox_override("fill", fg)
	lv.add_child(_level_bar)
	_level = UIKit.label("", 15, Color(0.92, 0.94, 0.9))
	lv.add_child(_level)
	bar_v.add_child(lv)
	_cross = Control.new()
	_cross.set_anchors_preset(Control.PRESET_CENTER)
	_cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_cross.draw.connect(func() -> void:
		_cross.draw_circle(Vector2.ZERO, 3.0, Color(1, 1, 1, 0.9))
		_cross.draw_arc(Vector2.ZERO, 6.0, 0, TAU, 24, Color(0, 0, 0, 0.35), 1.5))
	add_child(_cross)
	_prompt = UIKit.label("", 22, Color.WHITE)
	_prompt.add_theme_constant_override("outline_size", 6)
	_prompt.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	_prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_prompt.set_anchors_preset(Control.PRESET_CENTER)
	_prompt.position += Vector2(-300, 34)
	_prompt.size = Vector2(600, 80)
	_prompt.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_prompt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_prompt)
	# right column: first-day checklist, then toasts flowing below it
	_right = UIKit.vbox(10)
	_right.anchor_left = 1.0
	_right.anchor_right = 1.0
	_right.offset_left = -440
	_right.offset_right = -24
	_right.offset_top = 20
	_right.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_right)
	_goals = PanelContainer.new()
	var gsb := UIKit.dark_pill(0.72, 12)
	gsb.content_margin_left = 16
	gsb.content_margin_right = 16
	gsb.content_margin_top = 10
	gsb.content_margin_bottom = 12
	_goals.add_theme_stylebox_override("panel", gsb)
	_goals.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_goals.visible = false
	_right.add_child(_goals)
	var gv := UIKit.vbox(4)
	_goals.add_child(gv)
	_goal_head = UIKit.label("First day", 17, UIKit.GOLD, true)
	gv.add_child(_goal_head)
	_goal_list = UIKit.vbox(3)
	gv.add_child(_goal_list)
	_toasts = UIKit.vbox(8)
	_toasts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_right.add_child(_toasts)
	_hint_pill = PanelContainer.new()
	_hint_pill.add_theme_stylebox_override("panel", UIKit.dark_pill(0.62, 16))
	_hint_pill.anchor_top = 1.0
	_hint_pill.anchor_bottom = 1.0
	_hint_pill.offset_left = 22
	_hint_pill.offset_top = -56
	_hint_pill.offset_bottom = -18
	_hint_pill.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_hint_pill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_hint_pill)
	_hint = UIKit.label("", 18, Color(1, 1, 1, 0.95))
	_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hint_pill.add_child(_hint)
	set_till_mode(false)
	Economy.cash_changed.connect(_on_cash)
	Orders.delivery_arrived.connect(func(_o: String, ids: PackedStringArray) -> void:
		toast("Delivery arrived: %d cases on the back-room pallet." % ids.size(), UIKit.GREEN))
	Clock.store_opened.connect(func() -> void: toast("The store is open! Customers are on their way.", UIKit.GREEN))
	Clock.store_closed.connect(func() -> void: toast("Closing time. Serve the last customers, then sleep from your phone [Tab].", UIKit.GOLD))
	Economy.level_up.connect(func(l: int) -> void:
		Sfx.play("level_up", Vector3.INF, -4.0, 0.0)
		toast("Store level %d! New products unlocked in SupplyNet." % l, UIKit.GOLD))


func set_till_mode(on: bool) -> void:
	_cross.visible = not on
	_hint.text = "[Click] Scan items on the belt    [Esc] Leave the till" if on else \
		"[Tab] Phone    [E] Use / stock    [RMB] Take back    [G] Drop case    [Esc] Menu"


func _process(_d: float) -> void:
	_time.text = Clock.format_time() + ("   OPEN" if Clock.is_open() else "   CLOSED")
	_date.text = Clock.format_date()
	var w := Weather.today()
	_weather.text = "%s  %d°C" % [String(w.get("kind", "")).capitalize(), int(w.get("temp_c", 0))]
	var s := Reputation.stars
	var full := clampi(int(round(s)), 0, 5)
	_stars.text = "★".repeat(full) + "☆".repeat(5 - full) + "  %.1f" % s
	if _cash_shown != Economy.cash_cents:
		_cash_shown = Economy.cash_cents
		_cash.text = Money.fmt(_cash_shown)
		_cash.add_theme_color_override("font_color", Color("9be3b8") if _cash_shown >= 0 else Color("ff8a7a"))
	var key := "%d:%d" % [Economy.store_level, Economy.xp]
	if key != _level_key:
		_level_key = key
		_level.text = Objectives.level_text()
		_level_bar.value = float(Objectives.level_progress()["frac"])
	if player and is_instance_valid(player) and player.input_enabled:
		_prompt.text = player.current_prompt()
	else:
		_prompt.text = ""


func _on_cash(_c: int, delta: int, reason: String) -> void:
	if reason == "sales":
		return
	if absi(delta) >= 100:
		toast("%s%s  (%s)" % ["+" if delta > 0 else "−", Money.fmt(absi(delta)), reason.replace("_", " ")], UIKit.GREEN if delta > 0 else UIKit.RED, 3.0)


## Checklist rows [{text, done}]; an empty list hides the panel.
func set_objectives(rows: Array) -> void:
	if _goals == null:
		return
	_goals.visible = not rows.is_empty()
	UIKit.clear(_goal_list)
	var n := 0
	for r: Dictionary in rows:
		var ok: bool = r.get("done", false)
		if ok:
			n += 1
		var row := UIKit.hbox(8)
		var box := UIKit.label("✓" if ok else "○", 17, Color("9be3b8") if ok else Color(1, 1, 1, 0.7), true)
		box.custom_minimum_size.x = 18
		row.add_child(box)
		row.add_child(UIKit.label(str(r.get("text", "")), 16, Color(1, 1, 1, 0.55) if ok else Color.WHITE))
		_goal_list.add_child(row)
	_goal_head.text = "First day  ·  %d/%d" % [n, rows.size()]


func toast(text: String, color: Color = UIKit.GREEN, secs := 4.5) -> void:
	var p := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.08, 0.1, 0.09, 0.85)
	sb.border_color = color
	sb.border_width_left = 5
	sb.set_corner_radius_all(8)
	sb.set_content_margin_all(12)
	p.add_theme_stylebox_override("panel", sb)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var l := UIKit.label(text, 17, Color.WHITE)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size.x = 380
	p.add_child(l)
	_toasts.add_child(p)
	Sfx.play("notification", Vector3.INF, -14.0, 0.0)
	while _toasts.get_child_count() > 5:
		_toasts.get_child(0).free()
	p.modulate.a = 0.0
	var tw := p.create_tween()
	tw.tween_property(p, "modulate:a", 1.0, 0.2)
	tw.tween_interval(secs)
	tw.tween_property(p, "modulate:a", 0.0, 0.5)
	tw.tween_callback(p.queue_free)
