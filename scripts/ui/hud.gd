class_name HUD
extends Control
## Always-on overlay: status card (time, weather, cash, stars, level), staff chips, promotion
## banner, loan reminder, crosshair, interaction prompt, checklist and toasts.

var player: Player
var _date: Label
var _time: Label
var _open_chip: PanelContainer
var _open_lbl: Label
var _cash: Label
var _cash_delta: Label
var _money: PanelContainer
var _delta_acc := 0
var _delta_t := 0.0
var _keys: HBoxContainer
var _keys_key := ""
var _keys_frozen := false
var _stars: Label
var _weather: Label
var _prompt: Label
var _cross: Control
var _toasts: VBoxContainer
var _hint_pill: PanelContainer
var _level: Label
var _level_bar: ProgressBar
var _level_key := ""
var _right: VBoxContainer
var _goals: PanelContainer
var _goal_list: VBoxContainer
var _goal_head: Label
var _goal_rows: Array = []
var _staff_row: HFlowContainer
var _staff_key := ""
var _promo: PanelContainer
var _promo_lbl: Label
var _loan: PanelContainer
var _loan_lbl: Label
var _low: PanelContainer
var _low_lbl: Label
var _cash_shown := -1
var _till_on := false
var _slow := 0.0


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	theme = UIKit.theme()


func _ready() -> void:
	var left := UIKit.vbox(UIKit.S2)
	left.position = Vector2(24, 20)
	left.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(left)
	# Quiet status card: time, open/closed, date and weather. Money has its own pill, top centre.
	var bar := PanelContainer.new()
	var sb := UIKit.dark_pill(0.6, 14)
	sb.content_margin_left = 16
	sb.content_margin_right = 16
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	bar.add_theme_stylebox_override("panel", sb)
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	left.add_child(bar)
	var bar_v := UIKit.vbox(UIKit.S1)
	bar.add_child(bar_v)
	_time = UIKit.label("07:00", 28, Color.WHITE, true)
	_date = UIKit.label("", UIKit.T_CAPTION, Color(0.85, 0.9, 0.87))
	var trow := UIKit.hbox(UIKit.S3)
	trow.add_child(_time)
	_open_chip = UIKit.chip("", Color("2f8f63"), Color.WHITE, UIKit.T_CAPTION - 2)
	_open_lbl = _open_chip.get_child(0) as Label
	_open_chip.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	trow.add_child(_open_chip)
	_weather = UIKit.label("", UIKit.T_CAPTION, Color(0.85, 0.9, 0.87))
	_weather.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_weather.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	trow.add_child(_weather)
	bar_v.add_child(trow)
	bar_v.add_child(_date)
	var lv := UIKit.hbox(UIKit.S3)
	_level_bar = UIKit.progress(0.0, 6)
	_level_bar.custom_minimum_size = Vector2(80, 6)
	_level_bar.size_flags_horizontal = Control.SIZE_FILL
	_level_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_level_bar.add_theme_stylebox_override("background", UIKit._flat(Color(1, 1, 1, 0.15), 3))
	lv.add_child(_level_bar)
	_level = UIKit.wrapl(UIKit.label("", UIKit.T_CAPTION, Color(0.92, 0.94, 0.9)), 200)
	lv.add_child(_level)
	bar_v.add_child(lv)
	# Money pill, top centre: the number the player watches most.
	_money = PanelContainer.new()
	var msb := UIKit.dark_pill(0.74, 16)
	msb.content_margin_left = 20
	msb.content_margin_right = 20
	msb.content_margin_top = 6
	msb.content_margin_bottom = 6
	_money.add_theme_stylebox_override("panel", msb)
	_money.anchor_left = 0.5
	_money.anchor_right = 0.5
	_money.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_money.offset_top = 16
	_money.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mv := UIKit.vbox(0)
	var mrow := UIKit.hbox(UIKit.S3)
	_cash = UIKit.label("$0.00", 30, Color("9be3b8"), true)
	_cash.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	mrow.add_child(_cash)
	_cash_delta = UIKit.label("", UIKit.T_CAPTION + 1, Color("9be3b8"), true)
	_cash_delta.custom_minimum_size.x = 100
	_cash_delta.modulate.a = 0.0
	mrow.add_child(_cash_delta)
	mv.add_child(mrow)
	_stars = UIKit.label("", UIKit.T_CAPTION, UIKit.GOLD)
	_stars.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	mv.add_child(_stars)
	_money.add_child(mv)
	add_child(_money)
	# staff chips + loan reminder under the status card
	_staff_row = HFlowContainer.new()   # wraps under the status card instead of running past it
	_staff_row.add_theme_constant_override("h_separation", UIKit.S2)
	_staff_row.add_theme_constant_override("v_separation", UIKit.S1)
	_staff_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	left.add_child(_staff_row)
	_loan = PanelContainer.new()
	_loan.add_theme_stylebox_override("panel", UIKit.dark_pill(0.74, 12))
	_loan.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_loan.visible = false
	_loan_lbl = UIKit.wrapl(UIKit.label("", UIKit.T_CAPTION + 1, Color("ffd9a0")), 300)
	_loan.add_child(_loan_lbl)
	left.add_child(_loan)
	# low-stock alert: a few products nearly out on the shelf that you can still restock
	_low = PanelContainer.new()
	_low.add_theme_stylebox_override("panel", UIKit.dark_pill(0.74, 12))
	_low.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_low.visible = false
	var lrow := UIKit.hbox(UIKit.S2)
	lrow.add_child(Icons.rect("alert", 24))
	_low_lbl = UIKit.wrapl(UIKit.label("", UIKit.T_CAPTION + 1, Color("ffd9a0")), 240)
	lrow.add_child(_low_lbl)
	_low.add_child(lrow)
	left.add_child(_low)
	Sim.low_stock_changed.connect(_refresh_low)
	_refresh_low()
	# promotion banner, top centre
	_promo = PanelContainer.new()
	var psb := UIKit._flat(Color(UIKit.GOLD, 0.95), 14)
	psb.content_margin_left = 20
	psb.content_margin_right = 20
	psb.content_margin_top = 8
	psb.content_margin_bottom = 8
	_promo.add_theme_stylebox_override("panel", psb)
	_promo.anchor_left = 0.5
	_promo.anchor_right = 0.5
	_promo.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_promo.offset_top = 92
	_promo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_promo.visible = false
	_promo_lbl = UIKit.label("", UIKit.T_BODY, UIKit.INK, true)
	_promo.add_child(_promo_lbl)
	add_child(_promo)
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
	var gsb := UIKit.dark_pill(0.74, 14)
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
	_goal_head = UIKit.label("", UIKit.T_BODY, UIKit.GOLD, true)
	gv.add_child(_goal_head)
	_goal_list = UIKit.vbox(3)
	gv.add_child(_goal_list)
	_toasts = UIKit.vbox(8)
	_toasts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_right.add_child(_toasts)
	# Key hint bar, bottom centre: what the buttons do for what you are looking at.
	_hint_pill = PanelContainer.new()
	_hint_pill.add_theme_stylebox_override("panel", UIKit.dark_pill(0.6, 16))
	_hint_pill.anchor_left = 0.5
	_hint_pill.anchor_right = 0.5
	_hint_pill.anchor_top = 1.0
	_hint_pill.anchor_bottom = 1.0
	_hint_pill.offset_top = -50
	_hint_pill.offset_bottom = -14
	_hint_pill.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_hint_pill.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_hint_pill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_hint_pill)
	_keys = UIKit.hbox(UIKit.S4)
	_keys.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hint_pill.add_child(_keys)
	set_till_mode(false)
	Economy.cash_changed.connect(_on_cash)
	Orders.delivery_arrived.connect(func(_o: String, ids: PackedStringArray) -> void:
		toast(tr("Delivery arrived: %d cases on the back-room pallet.") % ids.size(), UIKit.GREEN))
	Clock.store_opened.connect(func() -> void: toast(tr("The store is open! Customers are on their way."), UIKit.GREEN))
	Clock.store_closed.connect(func() -> void: toast(tr("Closing time. Serve the last customers, then sleep from your phone [Tab]."), UIKit.GOLD))
	Economy.level_up.connect(func(l: int) -> void:
		Sfx.play("level_up", Vector3.INF, -4.0, 0.0)
		toast(tr("Store level %d! New products unlocked in SupplyNet.") % l, UIKit.GOLD))
	var ach := UIData.sys("Achievements")
	if ach and ach.has_signal("achievement_unlocked"):
		ach.connect("achievement_unlocked", _on_achievement)
	_slow = 0.0


func _notification(what: int) -> void:
	if what == NOTIFICATION_TRANSLATION_CHANGED and is_node_ready():
		set_till_mode(_till_on)
		set_objectives(_goal_rows)
		_level_key = ""
		_staff_key = ""


func set_till_mode(on: bool) -> void:
	_till_on = on
	_cross.visible = not on
	_keys_key = ""


## Rebuilds the key bar when the rows change (a few times a second at most, never per frame).
func _refresh_keys() -> void:
	if _keys_frozen:
		return
	var rows := KeyHints.rows(player, _till_on) if player != null and is_instance_valid(player) and player.input_enabled or _till_on else []
	var key := str(rows)
	if key == _keys_key:
		return
	_keys_key = key
	UIKit.clear(_keys)
	_hint_pill.visible = not rows.is_empty()
	for r: Array in rows:
		var item := UIKit.hbox(UIKit.S2)
		item.add_child(_keycap(str(r[0])))
		var l := UIKit.label(str(r[1]), UIKit.T_BODY - 1, Color(1, 1, 1, 0.95))
		l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		item.add_child(l)
		_keys.add_child(item)


## Layout tool: show these rows instead of the live ones.
func preview_keys(rows: Array) -> void:
	_keys_frozen = true
	_keys_key = str(rows)
	UIKit.clear(_keys)
	_hint_pill.visible = true
	for r: Array in rows:
		var item := UIKit.hbox(UIKit.S2)
		item.add_child(_keycap(str(r[0])))
		item.add_child(UIKit.label(str(r[1]), UIKit.T_BODY - 1, Color(1, 1, 1, 0.95)))
		_keys.add_child(item)


func _keycap(text: String) -> Control:
	var c := PanelContainer.new()
	var sb := UIKit._flat(Color(0.95, 0.94, 0.88), 6)
	sb.content_margin_left = 7
	sb.content_margin_right = 7
	sb.content_margin_top = 1
	sb.content_margin_bottom = 1
	c.add_theme_stylebox_override("panel", sb)
	c.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.add_child(UIKit.label(text, UIKit.T_CAPTION, UIKit.INK, true))
	return c


func _process(d: float) -> void:
	_time.text = Clock.format_time()
	var open := Clock.is_open()
	_open_lbl.text = tr("OPEN") if open else tr("CLOSED")
	(_open_chip.get_theme_stylebox("panel") as StyleBoxFlat).bg_color = Color("2f8f63") if open else Color("a2473a")
	_date.text = Clock.format_date()
	var w := Weather.today()
	_weather.text = "%s  %d°C" % [UIStrings.weather(String(w.get("kind", ""))), int(w.get("temp_c", 0))]
	_tick_delta(d)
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
	_slow -= d
	if _slow <= 0.0:
		_slow = 0.25
		_refresh_status()
		_refresh_keys()


## Staff chips, promotion banner and loan reminder (changes slowly, so twice a second).
func _refresh_status() -> void:
	var rows := UIData.staff_status(get_tree())
	var key := str(rows)
	if key != _staff_key:
		_staff_key = key
		UIKit.clear(_staff_row)
		for r: Dictionary in rows:
			var on: bool = r.get("on", false)
			var c := UIKit.chip(tr(str(r.get("name", ""))) + ("" if on else "  ·  " + tr("off")),
				Color(0.07, 0.1, 0.09, 0.74), Color("9be3b8") if on else Color(1, 1, 1, 0.5))
			_staff_row.add_child(c)
	var pt := UIData.promo_banner()
	_promo.visible = pt != ""
	_promo_lbl.text = pt
	var lt := UIData.loan_reminder()
	_loan.visible = lt != ""
	_loan_lbl.text = lt


## Small "+$4.20" next to the money that fades after two seconds (sums changes that come close together).
func _tick_delta(d: float) -> void:
	if _delta_t > 0.0:
		_delta_t -= d
		_cash_delta.modulate.a = clampf(_delta_t / 0.6, 0.0, 1.0)
		if _delta_t <= 0.0:
			_delta_acc = 0


func _refresh_low() -> void:
	var rows := Sim.low_stock()
	_low.visible = not rows.is_empty()
	if rows.is_empty():
		return
	var names := PackedStringArray()
	for r in rows.slice(0, 3):
		names.append(tr(str(Catalog.get_product(str(r.product_id)).get("name", r.product_id))))
	var more := rows.size() - names.size()
	_low_lbl.text = tr("Running low: %s") % ", ".join(names) + ("  +%d" % more if more > 0 else "")


func _on_cash(_c: int, delta: int, reason: String) -> void:
	if delta != 0 and _cash_delta != null:
		_delta_acc = _delta_acc + delta if _delta_t > 0.0 else delta
		_delta_t = 2.4
		_cash_delta.text = UIKit.signed(_delta_acc)
		_cash_delta.add_theme_color_override("font_color", UIKit.good() if _delta_acc > 0 else UIKit.bad())
		_cash_delta.modulate.a = 1.0
	if reason == "sales":
		return
	if absi(delta) >= 100:
		toast("%s%s  (%s)" % ["+" if delta > 0 else "−", Money.fmt(absi(delta)), reason.replace("_", " ")], UIKit.good() if delta > 0 else UIKit.bad(), 3.0)


## Checklist rows [{text, done}]; an empty list hides the panel.
func set_objectives(rows: Array) -> void:
	if _goals == null:
		return
	_goal_rows = rows
	_goals.visible = not rows.is_empty()
	UIKit.clear(_goal_list)
	var n := 0
	for r: Dictionary in rows:
		var ok: bool = r.get("done", false)
		if ok:
			n += 1
		var row := UIKit.hbox(8)
		var box := UIKit.label("✓" if ok else "○", UIKit.T_BODY, Color("9be3b8") if ok else Color(1, 1, 1, 0.7), true)
		box.custom_minimum_size.x = 18
		box.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		row.add_child(box)
		row.add_child(UIKit.wrapl(UIKit.label(str(r.get("text", "")), UIKit.T_BODY - 1, Color(1, 1, 1, 0.55) if ok else Color.WHITE), 300))
		_goal_list.add_child(row)
	_goal_head.text = tr("First day  ·  %d/%d") % [n, rows.size()]


func _on_achievement(id: Variant) -> void:
	var info := {}
	for r: Dictionary in UIData.achievements():
		if r.get("id", "") == str(id):
			info = r
	toast("%s\n%s" % [tr(str(info.get("name", str(id)))), tr(str(info.get("description", "")))], UIKit.GOLD, 6.0, tr("Achievement unlocked"))
	Sfx.play("level_up", Vector3.INF, -4.0, 0.0)


func toast(text: String, color: Color = UIKit.GREEN, secs := 4.5, title := "") -> void:
	var p := PanelContainer.new()
	var sb := UIKit._flat(Color(0.08, 0.1, 0.09, 0.88), 10)
	sb.border_color = color
	sb.border_width_left = 5
	sb.set_content_margin_all(12)
	p.add_theme_stylebox_override("panel", sb)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var col := UIKit.vbox(2)
	if title != "":
		col.add_child(UIKit.wrapl(UIKit.label(title, UIKit.T_CAPTION, color, true), 380))
	col.add_child(UIKit.wrapl(UIKit.label(text, UIKit.T_BODY, Color.WHITE), 380))
	p.add_child(col)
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
