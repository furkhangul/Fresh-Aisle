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
var tutorial: TutorialOverlay
var hints: Hints


func _init() -> void:
	layer = 10


func _ready() -> void:
	hud = HUD.new()
	add_child(hud)
	hud.visible = false
	Economy.day_report_ready.connect(func(r: Dictionary) -> void: _pending_report = r)
	var st := UIData.sys("Stats")
	if st != null and st.has_signal("game_over"):
		st.connect("game_over", func(sum: Dictionary) -> void:
			_pending_report = {}
			open_game_over(sum))
		st.connect("bankruptcy_warning", func(n: int) -> void:
			hud.toast(tr("Bankruptcy warning: %d bad days in a row. One more and the bank closes your store.") % n, UIKit.bad(), 9.0))
	process_mode = Node.PROCESS_MODE_ALWAYS


func bind_player(p: Player) -> void:
	player = p
	hud.player = p
	p.request_price_editor.connect(open_price_editor)
	p.message.connect(func(t: String) -> void: hud.toast(t, UIKit.GOLD, 3.0))


## Language (or UI scale) changed: re-create the open windows and the main menu in the new language.
func relocalize() -> void:
	var again: Array[Callable] = []
	for w in _stack:
		if w.has_meta("reopen"):
			again.append(w.get_meta("reopen"))
	close_all()
	if in_menu:
		show_main_menu()
	for c in again:
		c.call()


func is_modal_open() -> bool:
	return not _stack.is_empty()


# ---------------- modal stack ----------------
func push(w: Control, pause_clock := false, reopen := Callable()) -> void:
	w.theme = UIKit.theme()
	w.set_meta("pause_clock", pause_clock)
	if reopen.is_valid():
		w.set_meta("reopen", reopen)
	add_child(w)
	_stack.append(w)
	_apply()
	if not Settings.reduced_motion():
		w.modulate.a = 0.0
		w.create_tween().tween_property(w, "modulate:a", 1.0, 0.12)
	_focus_modal.call_deferred(w)


## Gamepad and keyboard navigation: a new window focuses its first usable button.
func _focus_modal(w: Control) -> void:
	if not is_instance_valid(w) or not w.is_inside_tree():
		return
	var cur := get_viewport().gui_get_focus_owner()
	if cur != null and w.is_ancestor_of(cur):
		return
	var b := _first_focusable(w)
	if b:
		b.grab_focus()


func _first_focusable(n: Node) -> Control:
	for c in n.get_children():
		if c is BaseButton and not (c as BaseButton).disabled and (c as Control).focus_mode == Control.FOCUS_ALL and (c as Control).is_visible_in_tree():
			return c as Control
		if c is OptionButton or c is HSlider:
			continue
		var f := _first_focusable(c)
		if f:
			return f
	return null


## The tutorial arrows live just above the HUD, below every window.
func attach_tutorial(store: Dictionary) -> void:
	tutorial = TutorialOverlay.new().setup(self, player, store)
	add_child(tutorial)
	move_child(tutorial, hud.get_index() + 1)
	hints = Hints.new().bind(self, player)
	add_child(hints)
	move_child(hints, tutorial.get_index() + 1)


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
	# Gamepad B closes the top window (Esc / Start already do through "pause").
	if event is InputEventJoypadButton and event.pressed and (event as InputEventJoypadButton).button_index == JOY_BUTTON_B \
			and not _stack.is_empty() and not (_stack.back() is PaymentPanel):
		get_viewport().set_input_as_handled()
		pop()
		return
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
	var w := UIKit.window(tr("Price label · %s") % tr(str(prod.get("name", pid))), Vector2(560, 0), func() -> void: pop())
	var body: VBoxContainer = w["body"]
	var cost := Market.unit_cost(pid)
	var ref := Market.reference_price(pid)
	var price := [Inventory.get_price(pid)]
	var big := UIKit.label("", UIKit.T_DISPLAY, UIKit.GREEN_D, true)
	big.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var tiles := UIKit.hbox(UIKit.S2)
	var t_cost := UIKit.stat(tr("Unit cost"), Money.fmt(cost))
	var t_ref := UIKit.stat(tr("Market price"), Money.fmt(ref))
	var t_margin := UIKit.stat(tr("Margin"), "")
	var t_vs := UIKit.stat(tr("vs market"), "")
	for t: Control in [t_cost, t_ref, t_margin, t_vs]:
		tiles.add_child(t)
	var edit := LineEdit.new()
	edit.placeholder_text = tr("Type a price, e.g. 2.49")
	edit.alignment = HORIZONTAL_ALIGNMENT_CENTER
	var err := UIKit.wrapl(UIKit.label("", UIKit.T_CAPTION + 1, UIKit.RED))
	err.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	err.visible = false
	var apply := UIKit.button(tr("Print label  ✓"), func() -> void:
		Inventory.set_price(pid, price[0])
		Sfx.play("price_gun", Vector3.INF, -4.0, 0.0)
		pop())
	apply.custom_minimum_size.y = 48
	var set_error := func(msg: String) -> void:
		err.text = msg
		err.visible = msg != ""
		apply.disabled = msg != ""
	var refresh := func() -> void:
		set_error.call("")
		big.text = Money.fmt(price[0])
		var margin: float = (price[0] - cost) * 100.0 / maxf(1.0, float(price[0]))
		var vs: float = price[0] * 100.0 / maxf(1.0, float(ref)) - 100.0
		var bad: bool = vs > 25.0 or price[0] < cost
		_set_stat(t_margin, "%.0f%%" % margin, UIKit.bad() if margin < 0 else UIKit.GREEN_D)
		_set_stat(t_vs, "%s%.0f%%" % ["+" if vs >= 0 else "", vs], UIKit.bad() if bad else UIKit.INK)
	refresh.call()
	var head_card := UIKit.card(UIKit.S4)
	var hv := UIKit.vbox(UIKit.S2)
	head_card.add_child(hv)
	hv.add_child(big)
	hv.add_child(tiles)
	body.add_child(head_card)
	var row := UIKit.hbox(UIKit.S2)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	for d in [-100, -10, 10, 100]:
		row.add_child(UIKit.button(("+" if d > 0 else "−") + Money.fmt(absi(d)), func() -> void:
			price[0] = maxi(1, price[0] + d)
			refresh.call(), 90, "secondary"))
	body.add_child(row)
	var row2 := UIKit.hbox(UIKit.S2)
	row2.alignment = BoxContainer.ALIGNMENT_CENTER
	for pr: Array in [[tr("Market price"), func() -> void: price[0] = ref],
			[tr("End in .99"), func() -> void: price[0] = UIRoot.nearest_99(price[0])],
			[tr("Cost + 30%"), func() -> void: price[0] = int(round(cost * 1.3))]]:
		var act: Callable = pr[1]
		var b := UIKit.button(pr[0], func() -> void:
			act.call()
			refresh.call(), 150, "secondary")
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row2.add_child(b)
	body.add_child(row2)
	var sugg := Pricing.suggest(pid)
	if sugg > 0:
		var sb := UIKit.button(tr("Suggest price: %s") % Money.fmt(sugg), func() -> void:
			price[0] = sugg
			refresh.call(), 0, "secondary")
		sb.tooltip_text = tr("Market price plus a small margin. You can always ignore it.")
		body.add_child(sb)
	# Typed prices go through Money.parse_checked: an unclear amount is never printed.
	edit.text_changed.connect(func(t: String) -> void:
		if t.strip_edges() == "":
			refresh.call()
			return
		var r := Money.parse_checked(t)
		if not bool(r.get("ok", false)):
			set_error.call(tr(str(r.get("error", "That is not a price."))))
		elif int(r.get("cents", 0)) <= 0:
			set_error.call(tr("A price must be more than $0.00."))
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


## Sets the value text/colour of a tile made by UIKit.stat().
func _set_stat(tile: Control, text: String, col: Color) -> void:
	var v := tile.get_child(0) as VBoxContainer
	var val := v.get_child(1) as Label
	val.text = text
	val.add_theme_color_override("font_color", col)


## The x.99 price closest to `cents` (never more than 50¢ away; ties go up): 1.49 → 1.99, 1.20 → 0.99.
static func nearest_99(cents: int) -> int:
	return maxi(1, (cents + 51) / 100) * 100 - 1


func open_pause() -> void:
	var w := UIKit.window(tr("Paused"), Vector2(460, 0), func() -> void: pop())
	var body: VBoxContainer = w["body"]
	body.add_child(UIKit.button(tr("Resume"), func() -> void: pop()))
	body.add_child(UIKit.button(tr("Save game  [F5]"), func() -> void:
		_save()
		pop(), 0, "secondary"))
	body.add_child(UIKit.button(tr("Statistics"), func() -> void: StatsScreen.open(self), 0, "secondary"))
	body.add_child(UIKit.button(tr("Controls"), func() -> void: ControlsScreen.open(self), 0, "secondary"))
	body.add_child(UIKit.button(tr("Settings"), func() -> void: open_settings(), 0, "secondary"))
	body.add_child(UIKit.button(tr("Save & quit to main menu"), func() -> void:
		_save()
		close_all()
		quit_to_menu_requested.emit(), 0, "secondary"))
	body.add_child(UIKit.button(tr("Save & quit to desktop"), func() -> void:
		_save()
		get_tree().quit(), 0, "danger"))
	var photo := ControlsScreen.key_text("photo_mode") if InputMap.has_action("photo_mode") else "F2"
	body.add_child(UIKit.muted(tr("Tip: press [%s] for photo mode: a free camera that hides the interface.") % photo))
	push(w["root"], true, open_pause)


## Fade out, sleep until morning, fade in. Lives here (not in the phone) because the phone is
## freed the moment it closes, and a tween callback bound to a freed window never runs.
func start_sleep() -> void:
	var fade := ColorRect.new()
	fade.color = Color(0, 0, 0, 0)
	fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fade)
	var tw := fade.create_tween()
	tw.set_pause_mode(Tween.TWEEN_PAUSE_PROCESS)
	tw.tween_property(fade, "color:a", 1.0, 0.8)
	tw.tween_callback(_do_sleep)
	tw.tween_interval(0.6)
	tw.tween_property(fade, "color:a", 0.0, 1.0)
	tw.tween_callback(fade.queue_free)


func _do_sleep() -> void:
	if Sfx.inst:
		Sfx.inst.stop_radio()
	if not Clock.try_sleep_until_morning():
		hud.toast(tr("You can't sleep yet: wait until closing time and until every customer has left."), UIKit.GOLD, 4.0)


func _save() -> void:
	if SaveGame.save_game(UIRoot.slot):
		hud.toast(tr("Game saved."), UIKit.GREEN, 2.0)
	else:
		hud.toast(tr("Could not save the game!"), UIKit.RED, 4.0)


func open_settings() -> void:
	var w := UIKit.window(tr("Settings"), Vector2(720, 0), func() -> void: pop())
	# Saved however the window closes: the button, Esc, or close_all().
	(w["root"] as Control).tree_exiting.connect(Settings.save)
	var outer: VBoxContainer = w["body"]
	var col := UIKit.vbox(UIKit.S3)
	outer.add_child(UIKit.scroll(col, mini(640, int(UIKit.view_size().y) - 200)))
	var section := func(title: String) -> VBoxContainer:
		var c := UIKit.card(UIKit.S3 + 2)
		var v := UIKit.vbox(UIKit.S2 + 2)
		c.add_child(v)
		v.add_child(UIKit.heading(title, UIKit.T_BODY + 1))
		col.add_child(c)
		return v
	var add_slider := func(into: VBoxContainer, title: String, lo: float, hi: float, step: float, value: float, cb: Callable, fmt: Callable, live := true) -> void:
		var r := UIKit.hbox(UIKit.S3)
		var l := UIKit.wrapl(UIKit.label(title, UIKit.T_BODY), 150)
		l.size_flags_stretch_ratio = 0.9
		r.add_child(l)
		var val := UIKit.label(fmt.call(value), UIKit.T_BODY - 1, UIKit.GREEN_D, true)
		val.custom_minimum_size.x = 70
		val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		var s := HSlider.new()
		s.min_value = lo
		s.max_value = hi
		s.step = step
		s.value = value
		s.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		s.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		s.custom_minimum_size = Vector2(200, 24)
		var drag := [false]
		s.value_changed.connect(func(v: float) -> void:
			val.text = fmt.call(v)
			if live or not drag[0]:
				cb.call(v))
		if not live:
			s.drag_started.connect(func() -> void: drag[0] = true)
			s.drag_ended.connect(func(_c: bool) -> void:
				drag[0] = false
				cb.call(s.value))
		r.add_child(s)
		r.add_child(val)
		into.add_child(r)
	var pct := func(v: float) -> String: return "%d%%" % roundi(v * 100.0)
	var whole := func(v: float) -> String: return str(roundi(v))
	var dec := func(v: float) -> String: return "%.2f" % v
	# Language
	var lang := section.call(tr("Language")) as VBoxContainer
	var lp := OptionButton.new()
	var cur := Settings.language()
	for i in Settings.LANGUAGES.size():
		lp.add_item(Settings.LANGUAGES[i][1])
		if Settings.LANGUAGES[i][0] == cur:
			lp.selected = i
	lp.item_selected.connect(func(i: int) -> void:
		Settings.set_v("lang", Settings.LANGUAGES[i][0])
		_relocalize_later.call_deferred())
	lang.add_child(lp)
	# Interface
	var ifc := section.call(tr("Interface")) as VBoxContainer
	add_slider.call(ifc, tr("UI scale"), Settings.UI_SCALE_MIN, Settings.UI_SCALE_MAX, 0.05, Settings.ui_scale(),
		func(v: float) -> void:
			Settings.set_v("ui_scale", v)
			_relocalize_later.call_deferred(), pct, false)
	var sub := CheckBox.new()
	sub.text = tr("Speech-bubble subtitles")
	sub.button_pressed = Settings.subtitles()
	sub.toggled.connect(func(on: bool) -> void: Settings.set_v("subtitles", on))
	ifc.add_child(sub)
	var tips := CheckBox.new()
	tips.text = tr("Show tips")
	tips.button_pressed = bool(Settings.get_v("tips", true))
	tips.toggled.connect(func(on: bool) -> void: Settings.set_v("tips", on))
	ifc.add_child(tips)
	ifc.add_child(UIKit.button(tr("Replay all tips"), func() -> void:
		hints.replay_all()
		hud.toast(tr("All tips will show again the first time you meet them."), UIKit.GREEN, 3.0), 0, "secondary"))
	# Accessibility
	var acc := section.call(tr("Accessibility")) as VBoxContainer
	var ts_row := UIKit.hbox(UIKit.S3)
	ts_row.add_child(UIKit.wrapl(UIKit.label(tr("Text size"), UIKit.T_BODY), 150))
	var ts := OptionButton.new()
	for t in [tr("Normal"), tr("Large"), tr("Extra large")]:
		ts.add_item(t)
	ts.selected = Settings.text_size()
	ts.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	ts.item_selected.connect(func(i: int) -> void:
		Settings.set_v("text_size", i)
		_relocalize_later.call_deferred())
	ts_row.add_child(ts)
	acc.add_child(ts_row)
	var cb := CheckBox.new()
	cb.text = tr("Colour-blind safe colours")
	cb.button_pressed = UIKit.colorblind()
	cb.toggled.connect(func(on: bool) -> void:
		Settings.set_v("colorblind", on)
		_relocalize_later.call_deferred())
	acc.add_child(cb)
	var rm := CheckBox.new()
	rm.text = tr("Reduce motion")
	rm.button_pressed = Settings.reduced_motion()
	rm.toggled.connect(func(on: bool) -> void: Settings.set_v("reduced_motion", on))
	acc.add_child(rm)
	# Sound
	var snd := section.call(tr("Sound")) as VBoxContainer
	add_slider.call(snd, tr("Master volume"), 0.0, 1.0, 0.05, Settings.get_v("master", 0.9), func(v: float) -> void: Settings.set_v("master", v), pct)
	add_slider.call(snd, tr("Music & radio"), 0.0, 1.0, 0.05, Settings.get_v("music", 0.6), func(v: float) -> void: Settings.set_v("music", v), pct)
	add_slider.call(snd, tr("Sound effects"), 0.0, 1.0, 0.05, Settings.get_v("sfx", 0.9), func(v: float) -> void: Settings.set_v("sfx", v), pct)
	# Game
	var gm := section.call(tr("Game")) as VBoxContainer
	add_slider.call(gm, tr("Mouse sensitivity"), 0.4, 3.0, 0.1, Settings.get_v("mouse", 1.0), func(v: float) -> void: Settings.set_v("mouse", v), dec)
	add_slider.call(gm, tr("Field of view"), 60.0, 95.0, 1.0, Settings.get_v("fov", 72.0), func(v: float) -> void: Settings.set_v("fov", v), whole)
	add_slider.call(gm, tr("Game speed (sec / min)"), 0.5, 2.0, 0.25, Settings.get_v("speed", 1.0), func(v: float) -> void: Settings.set_v("speed", v), dec)
	gm.add_child(UIKit.button(tr("Controls"), func() -> void: ControlsScreen.open(self), 0, "secondary"))
	# Graphics
	var gfx := section.call(tr("Graphics")) as VBoxContainer
	var fs := CheckBox.new()
	fs.text = tr("Fullscreen")
	fs.button_pressed = Settings.get_v("fullscreen", false)
	fs.toggled.connect(func(on: bool) -> void: Settings.set_v("fullscreen", on))
	gfx.add_child(fs)
	var q := OptionButton.new()
	for t in [tr("Graphics: Performance"), tr("Graphics: Low"), tr("Graphics: Medium"), tr("Graphics: High")]:
		q.add_item(t)
	q.selected = Quality.ORDER.find(clampi(int(Settings.get_v("quality", 2)), 0, 3))
	q.item_selected.connect(func(i: int) -> void: Settings.set_v("quality", Quality.ORDER[i]))
	gfx.add_child(q)
	push(w["root"], true, open_settings)


func _relocalize_later() -> void:
	Settings.save()
	relocalize()


func open_day_report(r: Dictionary) -> void:
	var w := UIKit.window(tr("Day %d report") % int(r.get("day", 0)), Vector2(900, 0), func() -> void: pop())
	var body: VBoxContainer = w["body"]
	var net := int(r.get("net_profit", 0))
	var rd := float(r.get("reputation_delta", 0.0))
	var tiles := UIKit.hbox(UIKit.S2)
	tiles.add_child(UIKit.stat(tr("Net profit"), UIKit.signed(net), UIKit.good() if net >= 0 else UIKit.bad()))
	tiles.add_child(UIKit.stat(tr("Revenue"), Money.fmt(int(r.get("revenue", 0)))))
	tiles.add_child(UIKit.stat(tr("Customers served"), str(r.get("customers", 0))))
	tiles.add_child(UIKit.stat(tr("Reputation"), "%s%.2f ★" % ["+" if rd >= 0 else "−", absf(rd)], UIKit.good() if rd >= 0 else UIKit.bad()))
	body.add_child(tiles)
	var cols := UIKit.hbox(UIKit.S3)
	var make_grid := func(title: String) -> VBoxContainer:
		var c := UIKit.card(UIKit.S3 + 2)
		c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var v := UIKit.vbox(UIKit.S1 + 1)
		c.add_child(v)
		v.add_child(UIKit.heading(title, UIKit.T_BODY + 1))
		cols.add_child(c)
		return v
	var grid: VBoxContainer = make_grid.call(tr("Profit & loss"))
	grid.add_child(UIKit.kv(tr("Items sold"), str(r.get("items_sold", 0))))
	grid.add_child(UIKit.kv(tr("Revenue"), Money.fmt(int(r.get("revenue", 0)))))
	grid.add_child(UIKit.kv(tr("Cost of goods"), UIKit.minus(int(r.get("cogs", 0)))))
	grid.add_child(UIKit.kv(tr("Gross profit"), Money.fmt(int(r.get("gross_profit", 0)))))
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
			grid.add_child(UIKit.kv("  " + UIStrings.ledger(k), UIKit.minus(c)))
	if int(r.get("waste_cents", 0)) > 0:
		grid.add_child(UIKit.kv(tr("Expired & wasted stock"), UIKit.minus(int(r["waste_cents"])), UIKit.RED))
	grid.add_child(UIKit.kv(tr("Net profit"), UIKit.signed(net), UIKit.good() if net >= 0 else UIKit.bad(), true))
	# Cash bridge: where the money went. Opening cash is derived so the bridge always adds up.
	var cash: VBoxContainer = make_grid.call(tr("Cash"))
	var revenue := int(r.get("revenue", 0))
	var closing := int(r.get("cash_end", 0))
	var opening := closing - revenue + stock_buys + bills
	cash.add_child(UIKit.kv(tr("Opening cash"), Money.fmt(opening)))
	cash.add_child(UIKit.kv(tr("+ Sales"), UIKit.signed(revenue), UIKit.good() if revenue > 0 else UIKit.INK))
	cash.add_child(UIKit.kv(tr("− Stock purchases"), UIKit.minus(stock_buys)))
	cash.add_child(UIKit.kv(tr("− Wages & bills"), UIKit.minus(bills)))
	cash.add_child(UIKit.kv(tr("Closing cash"), Money.fmt(closing), UIKit.GREEN_D if closing >= 0 else UIKit.bad(), true))
	cash.add_child(UIKit.muted(Objectives.level_text()))
	body.add_child(cols)
	var lost: Dictionary = r.get("lost_sales", {})
	var lost_txt := PackedStringArray()
	for k: String in lost:
		if int(lost[k]) > 0:
			lost_txt.append("%d %s" % [int(lost[k]), UIStrings.lost_reason(k)])
	if not lost_txt.is_empty():
		body.add_child(UIKit.wrapl(UIKit.label(tr("Missed sales: %s") % ", ".join(lost_txt), UIKit.T_BODY, UIKit.RED)))
	var top: Array = r.get("top_products", [])
	if not top.is_empty():
		var names := PackedStringArray()
		for i in mini(5, top.size()):
			var t: Dictionary = top[i]
			names.append("%s ×%d" % [tr(str(Catalog.get_product(str(t.get("id", ""))).get("name", t.get("id", "")))), int(t.get("qty", 0))])
		body.add_child(UIKit.wrapl(UIKit.label(tr("Best sellers: %s") % ", ".join(names), UIKit.T_BODY, UIKit.GREEN_D)))
	_add_highlights(body)
	var go := UIKit.button(tr("Start the next day  →"), func() -> void:
		pop()
		SaveGame.save_game(UIRoot.slot))
	go.custom_minimum_size.y = 48
	body.add_child(go)
	Sfx.play("receipt_print", Vector3.INF, -8.0, 0.0)
	push(w["root"], true)


## "Today's highlights" card on the day report: best seller, busiest hour, biggest basket, reviews, profit change.
func _add_highlights(body: VBoxContainer) -> void:
	var hl := Sim.daily_highlights()
	if hl.is_empty():
		return
	var c := UIKit.card(UIKit.S3 + 2)
	var v := UIKit.vbox(UIKit.S1 + 1)
	c.add_child(v)
	v.add_child(UIKit.heading(tr("Today's highlights"), UIKit.T_BODY + 1))
	var bs: Dictionary = hl.get("best_seller", {})
	if not bs.is_empty():
		v.add_child(UIKit.kv(tr("Best seller"), "%s ×%d" % [tr(str(Catalog.get_product(str(bs.get("id", ""))).get("name", bs.get("id", "")))), int(bs.get("qty", 0))]))
	var bh: Dictionary = hl.get("busiest_hour", {})
	if not bh.is_empty():
		var hr := int(bh.get("hour", 0))
		v.add_child(UIKit.kv(tr("Busiest hour"), "%02d:00  (%s)" % [hr, tr("%d customers") % int(bh.get("customers", 0))]))
	var bb: Dictionary = hl.get("biggest_basket", {})
	if not bb.is_empty():
		v.add_child(UIKit.kv(tr("Biggest basket"), tr("%d items, %s") % [int(bb.get("qty", 0)), Money.fmt(int(bb.get("revenue", 0)))]))
	var pc: Variant = hl.get("profit_change")
	if pc != null:
		v.add_child(UIKit.kv(tr("Profit vs yesterday"), UIKit.signed(int(pc)), UIKit.good() if int(pc) >= 0 else UIKit.bad()))
	var happy: Dictionary = hl.get("happiest_review", {})
	var angry: Dictionary = hl.get("angriest_review", {})
	if not happy.is_empty():
		v.add_child(UIKit.wrapl(UIKit.label("★ " + _review_line(happy), UIKit.T_BODY - 1, UIKit.GREEN_D)))
	if not angry.is_empty() and angry != happy:
		v.add_child(UIKit.wrapl(UIKit.label("☆ " + _review_line(angry), UIKit.T_BODY - 1, UIKit.RED)))
	if v.get_child_count() > 1:
		body.add_child(c)


func _review_line(r: Dictionary) -> String:
	return "%s: “%s”" % [str(r.get("name", "")), tr(str(r.get("text", "")))]


## Shot-tool helpers: the New Game / Load windows with sample slots, and the credits.
func open_new_game_for_shot() -> void:
	UIV4.fake_slots = [{"slot": 0, "exists": true, "valid": true, "day": 23, "cash_cents": 1245000, "level": 4, "playtime_seconds": 9100,
		"difficulty": "hard", "sandbox": false, "store_name": "Corner Fresh"}, {"slot": 1, "exists": false}, {"slot": 2, "exists": true, "valid": false}]
	NewGameScreen.open_new(self)


func open_load_for_shot() -> void:
	NewGameScreen.open_load(self)


func open_credits_for_shot() -> void:
	_open_credits()


## End of the run (bankruptcy): a summary and a way to start again.
func open_game_over(sum: Dictionary) -> void:
	var w := UIKit.window(tr("Bankrupt"), Vector2(700, 0), func() -> void: pop())
	var body: VBoxContainer = w["body"]
	body.add_child(UIKit.wrapl(UIKit.label(tr("The bank has closed your store. Every run teaches something: here is how this one went."), UIKit.T_BODY + 1)))
	var tiles := UIKit.hbox(UIKit.S2)
	tiles.add_child(UIKit.stat(tr("Days survived"), str(int(sum.get("day", 0)))))
	tiles.add_child(UIKit.stat(tr("Revenue"), Money.fmt(int(sum.get("revenue", 0)))))
	tiles.add_child(UIKit.stat(tr("Customers served"), str(int(sum.get("customers", 0)))))
	tiles.add_child(UIKit.stat(tr("Profit"), UIKit.signed(int(sum.get("profit", 0))), UIKit.good() if int(sum.get("profit", 0)) >= 0 else UIKit.bad()))
	body.add_child(tiles)
	var row := UIKit.hbox(UIKit.S2)
	row.add_child(UIKit.button(tr("Start a new store"), func() -> void:
		pop()
		NewGameScreen.open_new(self), 0, ""))
	row.add_child(UIKit.button(tr("Statistics"), func() -> void: StatsScreen.open(self), 0, "secondary"))
	row.add_child(UIKit.button(tr("Main menu"), func() -> void:
		close_all()
		quit_to_menu_requested.emit(), 0, "secondary"))
	body.add_child(row)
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
		var bg := TextureRect.new()
		bg.texture = load(bg_path)
		bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		_menu.add_child(bg)
	var shade := ColorRect.new()
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.color = Color(0.03, 0.06, 0.05, 0.25)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_menu.add_child(shade)
	var card := PanelContainer.new()
	var csb := UIKit.dark_pill(0.55, 20)
	csb.set_content_margin_all(UIKit.S5 + 4)
	card.add_theme_stylebox_override("panel", csb)
	card.anchor_top = 0.5
	card.anchor_bottom = 0.5
	card.offset_left = 96
	card.grow_vertical = Control.GROW_DIRECTION_BOTH
	_menu.add_child(card)
	var col := UIKit.vbox(UIKit.S3 + 2)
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
	var sub := UIKit.wrapl(UIKit.label(tr("Run the corner supermarket. Every day, every season."), UIKit.T_LEAD, Color.WHITE), 380)
	sub.add_theme_constant_override("outline_size", 5)
	sub.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	col.add_child(sub)
	col.add_child(Control.new())
	var saved := UIV4.slots().filter(func(r: Dictionary) -> bool: return bool(r.get("valid", false)))
	if not saved.is_empty():
		col.add_child(_menu_btn(tr("Continue"), func() -> void:
			if saved.size() == 1:
				UIRoot.slot = int(saved[0]["slot"])
				continue_requested.emit()
			else:
				NewGameScreen.open_load(self)))
	col.add_child(_menu_btn(tr("New store"), func() -> void: NewGameScreen.open_new(self), saved.is_empty() == false))
	col.add_child(_menu_btn(tr("Settings"), func() -> void: open_settings(), true))
	col.add_child(_menu_btn(tr("Credits"), func() -> void: _open_credits(), true))
	col.add_child(_menu_btn(tr("Quit"), func() -> void: get_tree().quit(), true))
	var ver := UIKit.label(tr("v0.2.0 · Early prototype"), UIKit.T_CAPTION, Color(1, 1, 1, 0.6))
	ver.anchor_top = 1.0
	ver.anchor_bottom = 1.0
	ver.anchor_left = 1.0
	ver.anchor_right = 1.0
	ver.offset_left = -300
	ver.offset_top = -36
	ver.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	ver.offset_right = -20
	_menu.add_child(ver)
	_apply()
	Sfx.ambience("menu_theme", -8.0)
	if _menu.get_child_count() > 0:
		_focus_first(col)


func _focus_first(n: Node) -> void:
	for c in n.get_children():
		if c is Button and not c.disabled:
			(c as Button).grab_focus.call_deferred()
			return


func _menu_btn(t: String, cb: Callable, secondary := false) -> Button:
	var b := UIKit.button(t, cb, 320, "secondary" if secondary else "")
	b.custom_minimum_size = Vector2(320, 54)
	b.add_theme_font_size_override("font_size", 22)
	return b


func confirm(text: String, yes: Callable) -> void:
	var w := UIKit.window(tr("Are you sure?"), Vector2(500, 0), func() -> void: pop())
	w["body"].add_child(UIKit.wrapl(UIKit.label(text, UIKit.T_BODY + 1), 440))
	var r := UIKit.hbox()
	r.add_child(UIKit.button(tr("Yes"), func() -> void:
		pop()
		yes.call(), 120))
	r.add_child(UIKit.button(tr("No"), func() -> void: pop(), 120, "secondary"))
	w["body"].add_child(r)
	push(w["root"])


func _open_credits() -> void:
	var w := UIKit.window(tr("Credits"), Vector2(820, 600), func() -> void: pop())
	var rt := RichTextLabel.new()
	rt.bbcode_enabled = true
	rt.fit_content = false
	rt.add_theme_color_override("default_color", UIKit.INK)
	rt.add_theme_font_size_override("normal_font_size", 15)
	rt.add_theme_font_size_override("bold_font_size", 17)
	rt.custom_minimum_size = Vector2(760, 500)
	rt.size_flags_vertical = Control.SIZE_EXPAND_FILL
	rt.push_bold()
	rt.add_text("Fresh Aisle\n")
	rt.pop()
	rt.add_text(tr("A game by furkhangul.") + "\n\n")
	rt.push_bold()
	rt.add_text(tr("Languages") + "\n")
	rt.pop()
	var names := PackedStringArray()
	for l: Array in Settings.LANGUAGES:
		names.append(str(l[1]))
	rt.add_text("  ·  ".join(names) + "\n\n")
	var txt := ""
	for p in ["res://CREDITS.md", "res://docs/SOURCES.md", "res://assets/audio/SOURCES.md"]:
		var f := FileAccess.open(p, FileAccess.READ)
		if f:
			txt += f.get_as_text() + "\n\n"
	rt.add_text(txt)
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
