class_name PaymentPanel
extends Control
## Card: type the total on the terminal keypad. Cash: count out the right change from the drawer.

var co: CheckoutCounter
var ui: UIRoot
var total := 0
var given := 0
var pays_cash := false
var _entry := ""
var _change := 0
var _display: Label
var _sub: Label

const DENOMS := [10000, 5000, 2000, 1000, 500, 200, 100, 50, 25, 10, 5, 1]


func setup(p_co: CheckoutCounter, p_total: int, p_cash: bool, p_given: int, p_ui: UIRoot) -> void:
	co = p_co
	total = p_total
	pays_cash = p_cash
	given = p_given
	ui = p_ui


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var panel := PanelContainer.new()
	# Right-hand side of the screen, vertically centred: the belt stays visible on the left.
	panel.anchor_left = 1.0
	panel.anchor_right = 1.0
	panel.anchor_top = 0.5
	panel.anchor_bottom = 0.5
	panel.offset_left = -500
	panel.offset_right = -30
	panel.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	add_child(panel)
	var v := UIKit.vbox(10)
	panel.add_child(v)
	v.add_child(UIKit.label(tr("CASH PAYMENT") if pays_cash else tr("CARD PAYMENT"), 24, UIKit.GREEN_D, true))
	var tot := UIKit.label(tr("Total  %s") % Money.fmt(total), 30, UIKit.INK, true)
	v.add_child(tot)
	_display = UIKit.label("", 40, UIKit.GREEN, true)
	_display.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_sub = UIKit.label("", 17, UIKit.MUTED)
	_sub.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_sub.custom_minimum_size.x = 380
	if pays_cash:
		Sfx.play("till_open", co.global_position, -4.0, 0.0)
		v.add_child(UIKit.label(tr("Customer gave  %s") % Money.fmt(given), 22, UIKit.INK))
		v.add_child(_sub)
		v.add_child(_display)
		var grid := GridContainer.new()
		grid.columns = 4
		grid.add_theme_constant_override("h_separation", 8)
		grid.add_theme_constant_override("v_separation", 8)
		for d: int in DENOMS:
			var b := UIKit.button(Money.fmt(d).replace(".00", ""), func() -> void:
				_change += d
				Sfx.play_random("coins" if d < 500 else "notes", 3 if d < 500 else 2, Vector3.INF, -10.0)
				_refresh(), 100)
			b.custom_minimum_size.y = 46
			if d >= 500:
				b.add_theme_stylebox_override("normal", _note_style())
			grid.add_child(b)
		v.add_child(grid)
		var r := UIKit.hbox()
		r.add_child(UIKit.button(tr("Clear"), func() -> void:
			_change = 0
			_refresh()))
		r.add_child(UIKit.button(tr("Suggest change"), _suggest_change, 0, "secondary"))
		r.add_child(UIKit.spacer())
		r.add_child(UIKit.button(tr("Give change  ✓"), _finish_cash, 200))
		v.add_child(r)
	else:
		v.add_child(_sub)
		v.add_child(_display)
		var grid := GridContainer.new()
		grid.columns = 3
		grid.add_theme_constant_override("h_separation", 8)
		grid.add_theme_constant_override("v_separation", 8)
		for k in ["7", "8", "9", "4", "5", "6", "1", "2", "3", "C", "0", "OK"]:
			var b := UIKit.button(k, func() -> void: _key(k), 130)
			b.custom_minimum_size.y = 58
			b.add_theme_font_size_override("font_size", 24)
			grid.add_child(b)
		v.add_child(grid)
		var fill := UIKit.button(tr("Fill the total"), _fill_total, 0, "secondary")
		fill.tooltip_text = tr("[Enter] fills the total, [Enter] again confirms.")
		v.add_child(fill)
	_refresh()


func _note_style() -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = Color("3f7f5f")
	s.set_corner_radius_all(6)
	s.set_content_margin_all(6)
	return s


## Card: put the exact total on the keypad (the player may still type something else).
func _fill_total() -> void:
	_entry = str(total)
	_sub.text = ""
	_sub.remove_theme_color_override("font_color")
	Sfx.play("card_key", Vector3.INF, -10.0)
	_refresh()


## Cash: put the right change into the drawer count.
func _suggest_change() -> void:
	_change = maxi(0, given - total)
	Sfx.play_random("coins", 3, Vector3.INF, -10.0)
	_refresh()


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey) or not event.pressed or (event as InputEventKey).echo:
		return
	var k := event as InputEventKey
	if pays_cash:
		if k.keycode == KEY_ENTER or k.keycode == KEY_KP_ENTER:
			if _change == given - total:
				_finish_cash()
			else:
				_suggest_change()
			get_viewport().set_input_as_handled()
		return
	if k.keycode >= KEY_0 and k.keycode <= KEY_9:
		_key(str(k.keycode - KEY_0))
	elif k.keycode >= KEY_KP_0 and k.keycode <= KEY_KP_9:
		_key(str(k.keycode - KEY_KP_0))
	elif k.keycode == KEY_BACKSPACE:
		_entry = _entry.substr(0, maxi(0, _entry.length() - 1))
		_refresh()
	elif k.keycode == KEY_ENTER or k.keycode == KEY_KP_ENTER:
		if _entry == "":
			_fill_total()
		else:
			_key("OK")
	else:
		return
	get_viewport().set_input_as_handled()


func _key(k: String) -> void:
	Sfx.play("card_key", Vector3.INF, -10.0)
	match k:
		"C":
			_entry = ""
		"OK":
			var amount := int(_entry) if _entry != "" else 0
			if amount == total:
				_done(0)
				return
			Sfx.play("card_declined", Vector3.INF, -6.0, 0.0)
			_sub.text = tr("Amount doesn't match the total. Try again.")
			_sub.add_theme_color_override("font_color", UIKit.RED)
			_entry = ""
		_:
			if _entry.length() < 7:
				_entry += k
	_refresh()


func _refresh() -> void:
	if pays_cash:
		var due := given - total
		_sub.text = tr("Change due: count it out from the drawer.") if due > 0 else tr("Exact money, no change needed.")
		_display.text = tr("Change  %s") % Money.fmt(_change)
		_display.add_theme_color_override("font_color", UIKit.good() if _change <= due else UIKit.bad())
	else:
		if _sub.text == "":
			_sub.text = tr("Type the total on the terminal (cents, e.g. 1249 = $12.49).")
		_display.text = Money.fmt(int(_entry) if _entry != "" else 0)


func _finish_cash() -> void:
	var due := given - total
	_done(_change - due)


func _done(change_error: int) -> void:
	if change_error != 0:
		ui.hud.toast(tr("Change was off by %s.") % Money.fmt(absi(change_error)), UIKit.RED, 3.5)
	co.complete_payment(change_error)
	ui.pop(self)
