class_name UIRoot
extends CanvasLayer
## Owns the HUD and a modal stack. Opening a modal frees the mouse and freezes the player;
## closing the last one recaptures. Also hosts the small windows (price, pause, report, menu).

signal new_game_requested
signal continue_requested
signal quit_to_menu_requested

## Save slot; test runs use 9 so they never touch the player's save.
static var slot := 0
signal till_exit_requested
signal price_editor_opened(product_id: String)
var hud: HUD
var player: Player
var _stack: Array[Control] = []
var _menu: Control
var _pending_report: Dictionary = {}
var in_menu := true
var _till_open := false


func _init() -> void:
	layer = 10


func _ready() -> void:
	hud = HUD.new()
	add_child(hud)
	hud.visible = false
	Economy.day_report_ready.connect(func(r: Dictionary) -> void: _pending_report = r)
	process_mode = Node.PROCESS_MODE_ALWAYS


func bind_player(p: Player) -> void:
	player = p
	hud.player = p
	p.request_price_editor.connect(open_price_editor)
	p.message.connect(func(t: String) -> void: hud.toast(t, UIKit.GOLD, 3.0))


func is_modal_open() -> bool:
	return not _stack.is_empty()


# ---------------- modal stack ----------------
func push(w: Control, pause_clock := false) -> void:
	w.theme = UIKit.theme()
	w.set_meta("pause_clock", pause_clock)
	add_child(w)
	_stack.append(w)
	_apply()
	w.modulate.a = 0.0
	w.create_tween().tween_property(w, "modulate:a", 1.0, 0.12)


func pop(w: Control = null) -> void:
	if _stack.is_empty():
		return
	if w == null:
		w = _stack.back()
	_stack.erase(w)
	w.queue_free()
	Sfx.play("ui_back", Vector3.INF, -10.0, 0.0)
	_apply()


func close_all() -> void:
	for w in _stack:
		w.queue_free()
	_stack.clear()
	_apply()


func _apply() -> void:
	var any := not _stack.is_empty()
	var pause := false
	for w in _stack:
		if w.get_meta("pause_clock", false):
			pause = true
	Clock.paused = pause or in_menu
	get_tree().paused = pause and not in_menu
	if in_menu:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		return
	if player:
		player.input_enabled = not any and not _till_open
	if any or _till_open:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	else:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func set_till_mode(on: bool) -> void:
	_till_open = on
	if not on:
		for w in _stack.duplicate():
			if w is PaymentPanel:
				pop(w)
	hud.set_till_mode(on)
	_apply()


func _unhandled_input(event: InputEvent) -> void:
	if in_menu:
		# Esc closes main-menu windows (settings, credits, confirm) too.
		if event.is_action_pressed("pause") and not _stack.is_empty():
			get_viewport().set_input_as_handled()
			pop()
		return
	if event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		if _till_open and (_stack.is_empty() or _stack.back() is PaymentPanel):
			till_exit_requested.emit()
		elif _stack.is_empty():
			open_pause()
		else:
			pop()
	elif event.is_action_pressed("open_phone") and not _till_open:
		get_viewport().set_input_as_handled()
		var top: Control = _stack.back() if not _stack.is_empty() else null
		if top is PhoneApp:
			pop(top)
		elif _stack.is_empty():
			open_phone()
	elif event.is_action_pressed("quick_save") and _stack.is_empty():
		_save()


func _process(_d: float) -> void:
	if not _pending_report.is_empty() and not in_menu and not Clock.sleeping:
		var r := _pending_report
		_pending_report = {}
		open_day_report(r)


# ---------------- windows ----------------
func open_phone(tab := 0) -> void:
	Sfx.play("phone_open", Vector3.INF, -6.0, 0.0)
	var p := PhoneApp.new()
	p.ui = self
	p.start_tab = tab
	push(p)


func open_computer() -> void:
	var a := SupplyApp.new()
	a.ui = self
	push(a)


func open_payment(co: CheckoutCounter, total: int, pays_cash: bool, given: int) -> void:
	var p := PaymentPanel.new()
	p.setup(co, total, pays_cash, given, self)
	push(p)


func open_price_editor(pid: String) -> void:
	var prod := Catalog.get_product(pid)
	var w := UIKit.window("Price label · %s" % prod.get("name", pid), Vector2(520, 0), func() -> void: pop())
	var body: VBoxContainer = w["body"]
	var cost := Market.unit_cost(pid)
	var ref := Market.reference_price(pid)
	var price := [Inventory.get_price(pid)]
	var info := UIKit.label("", 17, UIKit.MUTED)
	var big := UIKit.label("", 54, UIKit.GREEN_D, true)
	big.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var edit := LineEdit.new()
	edit.placeholder_text = "Type a price, e.g. 2.49"
	edit.alignment = HORIZONTAL_ALIGNMENT_CENTER
	var err := UIKit.label("", 15, UIKit.RED)
	err.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	err.visible = false
	var apply := UIKit.button("Print label  ✓", func() -> void:
		Inventory.set_price(pid, price[0])
		Sfx.play("price_gun", Vector3.INF, -4.0, 0.0)
		pop())
	apply.custom_minimum_size.y = 46
	var set_error := func(msg: String) -> void:
		err.text = msg
		err.visible = msg != ""
		apply.disabled = msg != ""
	var refresh := func() -> void:
		set_error.call("")
		big.text = Money.fmt(price[0])
		var margin: float = (price[0] - cost) * 100.0 / maxf(1.0, float(price[0]))
		var vs: float = price[0] * 100.0 / maxf(1.0, float(ref)) - 100.0
		info.text = "Unit cost %s   ·   Market price %s\nMargin %.0f%%   ·   %s%.0f%% vs market" % [
			Money.fmt(cost), Money.fmt(ref), margin, "+" if vs >= 0 else "", vs]
		info.add_theme_color_override("font_color", UIKit.RED if vs > 25.0 or price[0] < cost else UIKit.MUTED)
	refresh.call()
	body.add_child(big)
	body.add_child(info)
	var row := UIKit.hbox(8)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	for d in [-100, -10, 10, 100]:
		row.add_child(UIKit.button(("+" if d > 0 else "−") + Money.fmt(absi(d)), func() -> void:
			price[0] = maxi(1, price[0] + d)
			refresh.call(), 90))
	body.add_child(row)
	var row2 := UIKit.hbox(8)
	row2.alignment = BoxContainer.ALIGNMENT_CENTER
	row2.add_child(UIKit.button("Market price", func() -> void:
		price[0] = ref
		refresh.call()))
	row2.add_child(UIKit.button("End in .99", func() -> void:
		price[0] = UIRoot.nearest_99(price[0])
		refresh.call()))
	row2.add_child(UIKit.button("Cost + 30%", func() -> void:
		price[0] = int(round(cost * 1.3))
		refresh.call()))
	body.add_child(row2)
	# Typed prices go through Money.parse_checked: an unclear amount is never printed.
	edit.text_changed.connect(func(t: String) -> void:
		if t.strip_edges() == "":
			refresh.call()
			return
		var r := Money.parse_checked(t)
		if not bool(r.get("ok", false)):
			set_error.call(str(r.get("error", "That is not a price.")))
		elif int(r.get("cents", 0)) <= 0:
			set_error.call("A price must be more than $0.00.")
		else:
			price[0] = int(r["cents"])
			refresh.call())
	body.add_child(edit)
	body.add_child(err)
	body.add_child(apply)
	push(w["root"])
	edit.text_submitted.connect(func(_t: String) -> void:
		if not apply.disabled:
			apply.pressed.emit())
	price_editor_opened.emit(pid)


## The x.99 price closest to `cents` (never more than 50¢ away; ties go up): 1.49 → 1.99, 1.20 → 0.99.
static func nearest_99(cents: int) -> int:
	return maxi(1, (cents + 51) / 100) * 100 - 1


func open_pause() -> void:
	var w := UIKit.window("Paused", Vector2(440, 0), func() -> void: pop())
	var body: VBoxContainer = w["body"]
	body.add_child(UIKit.button("Resume", func() -> void: pop()))
	body.add_child(UIKit.button("Save game  [F5]", func() -> void:
		_save()
		pop()))
	body.add_child(UIKit.button("Settings", func() -> void: open_settings()))
	body.add_child(UIKit.button("Save & quit to main menu", func() -> void:
		_save()
		close_all()
		quit_to_menu_requested.emit()))
	body.add_child(UIKit.button("Save & quit to desktop", func() -> void:
		_save()
		get_tree().quit()))
	push(w["root"], true)


func _save() -> void:
	if SaveGame.save_game(UIRoot.slot):
		hud.toast("Game saved.", UIKit.GREEN, 2.0)
	else:
		hud.toast("Could not save the game!", UIKit.RED, 4.0)


func open_settings() -> void:
	var w := UIKit.window("Settings", Vector2(620, 0), func() -> void: pop())
	# Saved however the window closes: the button, Esc, or close_all().
	(w["root"] as Control).tree_exiting.connect(Settings.save)
	var body: VBoxContainer = w["body"]
	var add_slider := func(title: String, lo: float, hi: float, step: float, value: float, cb: Callable) -> void:
		var r := UIKit.hbox(12)
		var l := UIKit.label(title, 18)
		l.custom_minimum_size.x = 230
		r.add_child(l)
		var val := UIKit.label("", 17, UIKit.GREEN_D, true)
		val.custom_minimum_size.x = 64
		val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		var show := func(v: float) -> void:
			val.text = ("%d%%" % roundi(v * 100.0)) if hi <= 1.0 else (str(roundi(v)) if step >= 1.0 else "%.2f" % v)
		show.call(value)
		var s := HSlider.new()
		s.min_value = lo
		s.max_value = hi
		s.step = step
		s.value = value
		s.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		s.custom_minimum_size.x = 260
		s.value_changed.connect(cb)
		s.value_changed.connect(show)
		r.add_child(s)
		r.add_child(val)
		body.add_child(r)
	add_slider.call("Master volume", 0.0, 1.0, 0.05, Settings.get_v("master", 0.9), func(v: float) -> void: Settings.set_v("master", v))
	add_slider.call("Music & radio", 0.0, 1.0, 0.05, Settings.get_v("music", 0.6), func(v: float) -> void: Settings.set_v("music", v))
	add_slider.call("Sound effects", 0.0, 1.0, 0.05, Settings.get_v("sfx", 0.9), func(v: float) -> void: Settings.set_v("sfx", v))
	add_slider.call("Mouse sensitivity", 0.4, 3.0, 0.1, Settings.get_v("mouse", 1.0), func(v: float) -> void: Settings.set_v("mouse", v))
	add_slider.call("Field of view", 60.0, 95.0, 1.0, Settings.get_v("fov", 72.0), func(v: float) -> void: Settings.set_v("fov", v))
	add_slider.call("Game speed (sec / min)", 0.5, 2.0, 0.25, Settings.get_v("speed", 1.0), func(v: float) -> void: Settings.set_v("speed", v))
	var fs := CheckBox.new()
	fs.text = "Fullscreen"
	fs.button_pressed = Settings.get_v("fullscreen", false)
	fs.toggled.connect(func(on: bool) -> void: Settings.set_v("fullscreen", on))
	body.add_child(fs)
	var q := OptionButton.new()
	for t in ["Graphics: Low", "Graphics: Medium", "Graphics: High"]:
		q.add_item(t)
	q.selected = int(Settings.get_v("quality", 2))
	q.item_selected.connect(func(i: int) -> void: Settings.set_v("quality", i))
	body.add_child(q)
	push(w["root"], true)


func open_day_report(r: Dictionary) -> void:
	var w := UIKit.window("Day %d report" % int(r.get("day", 0)), Vector2(860, 0), func() -> void: pop())
	var body: VBoxContainer = w["body"]
	var cols := UIKit.hbox(40)
	var make_grid := func(title: String) -> GridContainer:
		var v := UIKit.vbox(6)
		v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		v.add_child(UIKit.label(title, 19, UIKit.GREEN_D, true))
		var g := GridContainer.new()
		g.columns = 2
		g.add_theme_constant_override("h_separation", 24)
		g.add_theme_constant_override("v_separation", 5)
		g.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		v.add_child(g)
		cols.add_child(v)
		return g
	var grid: GridContainer = make_grid.call("Profit & loss")
	var line := func(g: GridContainer, k: String, v: String, col: Color = UIKit.INK, strong := false) -> void:
		g.add_child(UIKit.label(k, 17, UIKit.INK if strong else UIKit.MUTED, strong))
		var vl := UIKit.label(v, 17, col, true)
		vl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		vl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		g.add_child(vl)
	line.call(grid, "Customers served", str(r.get("customers", 0)))
	line.call(grid, "Items sold", str(r.get("items_sold", 0)))
	line.call(grid, "Revenue", Money.fmt(int(r.get("revenue", 0))))
	line.call(grid, "Cost of goods", UIKit.minus(int(r.get("cogs", 0))))
	line.call(grid, "Gross profit", Money.fmt(int(r.get("gross_profit", 0))))
	var expenses: Dictionary = r.get("expenses", {})
	var stock_buys := 0
	var bills := 0
	for k: String in expenses:
		var c := int(expenses[k])
		if k == "stock" or k == "delivery":
			stock_buys += c
		else:
			bills += c
		if c != 0 and k != "stock":
			line.call(grid, "  " + k.replace("_", " ").capitalize(), UIKit.minus(c))
	if int(r.get("waste_cents", 0)) > 0:
		line.call(grid, "Expired & wasted stock", UIKit.minus(int(r["waste_cents"])), UIKit.RED)
	var net := int(r.get("net_profit", 0))
	line.call(grid, "Net profit", UIKit.signed(net), UIKit.GREEN if net >= 0 else UIKit.RED, true)
	var rd := float(r.get("reputation_delta", 0.0))
	line.call(grid, "Reputation", "%s%.2f ★" % ["+" if rd >= 0 else "−", absf(rd)], UIKit.GREEN if rd >= 0 else UIKit.RED)
	# Cash bridge: where the money went. Opening cash is derived so the bridge always adds up.
	var cash := make_grid.call("Cash") as GridContainer
	var revenue := int(r.get("revenue", 0))
	var closing := int(r.get("cash_end", 0))
	var opening := closing - revenue + stock_buys + bills
	line.call(cash, "Opening cash", Money.fmt(opening))
	line.call(cash, "+ Sales", UIKit.signed(revenue), UIKit.GREEN if revenue > 0 else UIKit.INK)
	line.call(cash, "− Stock purchases", UIKit.minus(stock_buys))
	line.call(cash, "− Wages & bills", UIKit.minus(bills))
	line.call(cash, "Closing cash", Money.fmt(closing), UIKit.GREEN_D if closing >= 0 else UIKit.RED, true)
	var lvl := UIKit.label(Objectives.level_text(), 15, UIKit.MUTED)
	lvl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	lvl.custom_minimum_size.x = 300
	cash.get_parent().add_child(lvl)
	body.add_child(cols)
	var lost: Dictionary = r.get("lost_sales", {})
	var lost_txt := PackedStringArray()
	var why := {"stockout": "out of stock", "price": "too expensive", "expired": "expired on shelf", "queue": "gave up waiting"}
	for k: String in lost:
		if int(lost[k]) > 0:
			lost_txt.append("%d %s" % [int(lost[k]), why.get(k, k)])
	if not lost_txt.is_empty():
		var ll := UIKit.label("Missed sales: " + ", ".join(lost_txt), 17, UIKit.RED)
		ll.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		body.add_child(ll)
	var top: Array = r.get("top_products", [])
	if not top.is_empty():
		var names := PackedStringArray()
		for i in mini(5, top.size()):
			var t: Dictionary = top[i]
			names.append("%s ×%d" % [Catalog.get_product(str(t.get("id", ""))).get("name", t.get("id", "")), int(t.get("qty", 0))])
		var tl := UIKit.label("Best sellers: " + ", ".join(names), 17, UIKit.GREEN_D)
		tl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		body.add_child(tl)
	body.add_child(UIKit.button("Start the next day  →", func() -> void:
		pop()
		SaveGame.save_game(UIRoot.slot)))
	Sfx.play("receipt_print", Vector3.INF, -8.0, 0.0)
	push(w["root"], true)


# ---------------- main menu ----------------
func show_main_menu() -> void:
	in_menu = true
	hud.visible = false
	close_all()
	if _menu:
		_menu.queue_free()
	_menu = Control.new()
	_menu.theme = UIKit.theme()
	_menu.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(_menu)
	var bg_path := "res://assets/art/menu/menu_bg.png"
	var painted := ResourceLoader.exists(bg_path)   # the painting carries the store's fascia logo
	if painted:
		var tr := TextureRect.new()
		tr.texture = load(bg_path)
		tr.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		_menu.add_child(tr)
	var shade := ColorRect.new()
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.color = Color(0.03, 0.06, 0.05, 0.25)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_menu.add_child(shade)
	var card := PanelContainer.new()
	var csb := UIKit.dark_pill(0.5, 18)
	csb.set_content_margin_all(26)
	card.add_theme_stylebox_override("panel", csb)
	card.anchor_top = 0.5
	card.anchor_bottom = 0.5
	card.offset_left = 96
	card.offset_top = -230
	_menu.add_child(card)
	var col := UIKit.vbox(14)
	col.custom_minimum_size.x = 380
	card.add_child(col)
	var logo_path := "res://assets/art/logo/fresh_aisle_logo.png"
	if painted:
		pass   # one logo only: the painted sign
	elif ResourceLoader.exists(logo_path):
		var lg := TextureRect.new()
		lg.texture = load(logo_path)
		lg.custom_minimum_size = Vector2(440, 220)
		lg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		lg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		col.add_child(lg)
	else:
		var t := UIKit.label("FRESH AISLE", 76, Color.WHITE, true)
		t.add_theme_constant_override("outline_size", 14)
		t.add_theme_color_override("font_outline_color", UIKit.GREEN_D)
		col.add_child(t)
	var sub := UIKit.label("Run the corner supermarket. Every day, every season.", 20, Color.WHITE)
	sub.add_theme_constant_override("outline_size", 5)
	sub.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	col.add_child(sub)
	col.add_child(Control.new())
	if SaveGame.has_save(UIRoot.slot):
		col.add_child(_menu_btn("Continue", func() -> void: continue_requested.emit()))
	col.add_child(_menu_btn("New store", func() -> void:
		if SaveGame.has_save(UIRoot.slot):
			_confirm("Start over? Your current store will be replaced when you next save.", func() -> void: new_game_requested.emit())
		else:
			new_game_requested.emit()))
	col.add_child(_menu_btn("Settings", func() -> void: open_settings()))
	col.add_child(_menu_btn("Credits", func() -> void: _open_credits()))
	col.add_child(_menu_btn("Quit", func() -> void: get_tree().quit()))
	var ver := UIKit.label("v0.1 · Early prototype", 14, Color(1, 1, 1, 0.6))
	ver.anchor_top = 1.0
	ver.anchor_bottom = 1.0
	ver.anchor_left = 1.0
	ver.anchor_right = 1.0
	ver.offset_left = -220
	ver.offset_top = -36
	_menu.add_child(ver)
	_apply()
	Sfx.ambience("menu_theme", -8.0)


func _menu_btn(t: String, cb: Callable) -> Button:
	var b := UIKit.button(t, cb)
	b.custom_minimum_size = Vector2(320, 54)
	b.add_theme_font_size_override("font_size", 22)
	return b


func _confirm(text: String, yes: Callable) -> void:
	var w := UIKit.window("Are you sure?", Vector2(480, 0), func() -> void: pop())
	var l := UIKit.label(text, 18)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	w["body"].add_child(l)
	var r := UIKit.hbox()
	r.add_child(UIKit.button("Yes", func() -> void:
		pop()
		yes.call()))
	r.add_child(UIKit.button("No", func() -> void: pop()))
	w["body"].add_child(r)
	push(w["root"])


func _open_credits() -> void:
	var w := UIKit.window("Credits", Vector2(820, 600), func() -> void: pop())
	var txt := "Fresh Aisle\nA game by furkhangul.\n\n"
	for p in ["res://CREDITS.md", "res://docs/SOURCES.md", "res://assets/audio/SOURCES.md"]:
		var f := FileAccess.open(p, FileAccess.READ)
		if f:
			txt += f.get_as_text() + "\n\n"
	var rt := RichTextLabel.new()
	rt.text = txt
	rt.add_theme_color_override("default_color", UIKit.INK)
	rt.add_theme_font_size_override("normal_font_size", 15)
	rt.custom_minimum_size = Vector2(760, 500)
	rt.size_flags_vertical = Control.SIZE_EXPAND_FILL
	w["body"].add_child(rt)
	push(w["root"])


func leave_menu() -> void:
	in_menu = false
	if _menu:
		_menu.queue_free()
		_menu = null
	close_all()
	hud.visible = true
	Sfx.ambience("menu_theme", -80.0)
	_apply()
