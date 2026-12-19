class_name SupplyApp
extends Control
## "SupplyNet" wholesaler app on the back-office computer: browse, build a cart, order.

var ui: UIRoot
var _cart: Dictionary = {}        # product_id -> cases
var _express := false
var _cat := "all"
var _list: VBoxContainer
var _cart_box: VBoxContainer
var _summary: Label
var _order_btn: Button
var _err: Label

const CATS := [["all", "All"], ["dry", "Pantry"], ["snacks", "Snacks"], ["drinks", "Drinks"], ["dairy", "Dairy"],
	["frozen", "Frozen"], ["produce", "Produce"], ["bakery", "Bakery"], ["household", "Household"]]


func _ready() -> void:
	var w := UIKit.window("SupplyNet · Wholesale ordering", Vector2(1180, 720), func() -> void: ui.pop(self))
	add_child(w["root"])
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var body: VBoxContainer = w["body"]
	var cats := UIKit.hbox(6)
	for c: Array in CATS:
		var b := UIKit.button(c[1], func() -> void:
			_cat = c[0]
			_fill())
		b.toggle_mode = false
		cats.add_child(b)
	body.add_child(cats)
	var split := UIKit.hbox(18)
	split.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_child(split)
	_list = UIKit.vbox(4)
	var sc := UIKit.scroll(_list, 520)
	sc.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sc.size_flags_stretch_ratio = 2.2
	split.add_child(sc)
	var right := UIKit.vbox(10)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.custom_minimum_size.x = 340
	split.add_child(right)
	right.add_child(UIKit.label("Your cart", 22, UIKit.GREEN_D, true))
	_cart_box = UIKit.vbox(4)
	right.add_child(UIKit.scroll(_cart_box, 250))
	var ex := CheckBox.new()
	ex.text = "Express delivery (2 h, store hours only)"
	ex.toggled.connect(func(on: bool) -> void:
		_express = on
		_update_cart())
	right.add_child(ex)
	_summary = UIKit.label("", 18)
	right.add_child(_summary)
	_err = UIKit.label("", 16, UIKit.RED)
	_err.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	right.add_child(_err)
	_order_btn = UIKit.button("Place order", _place)
	_order_btn.custom_minimum_size.y = 48
	right.add_child(_order_btn)
	right.add_child(UIKit.label("On the way", 20, UIKit.GREEN_D, true))
	var pend := UIKit.vbox(2)
	for o: Dictionary in Orders.pending():
		var n := 0
		for l: Dictionary in o.get("lines", []):
			n += int(l.get("cases", 0))
		pend.add_child(UIKit.label("%d cases · arrives %s" % [n, _eta(int(o.get("eta_minute", 0)))], 16, UIKit.MUTED))
	if Orders.pending().is_empty():
		pend.add_child(UIKit.label("No deliveries pending.", 16, UIKit.MUTED))
	right.add_child(pend)
	var news := Market.news()
	if not news.is_empty():
		var nl := UIKit.label("Market: " + " · ".join(news), 15, UIKit.MUTED)
		nl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		right.add_child(nl)
	_fill()
	_update_cart()


func _eta(m: int) -> String:
	var d := m / 1440 + 1
	var t := m % 1440
	var when := "today" if d == Clock.day() else ("tomorrow" if d == Clock.day() + 1 else "day %d" % d)
	return "%s %02d:%02d" % [when, t / 60, t % 60]


func _fill() -> void:
	UIKit.clear(_list)
	var head := UIKit.hbox(10)
	for t: Array in [["Product", 250], ["Case", 70], ["Case cost", 100], ["Trend", 60], ["Shelf / back", 110], ["", 150]]:
		var l := UIKit.label(t[0], 15, UIKit.MUTED)
		l.custom_minimum_size.x = t[1]
		head.add_child(l)
	_list.add_child(head)
	var offers := Orders.offers()
	offers.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		if a.unlocked != b.unlocked:
			return a.unlocked
		return str(Catalog.get_product(a.product_id).get("name", "")) < str(Catalog.get_product(b.product_id).get("name", "")))
	for o: Dictionary in offers:
		var pid: String = o.product_id
		var p := Catalog.get_product(pid)
		if _cat != "all" and p.get("category", "") != _cat:
			continue
		var row := UIKit.hbox(10)
		var nm := UIKit.label(str(p.get("name", pid)), 17, UIKit.INK if o.unlocked else UIKit.MUTED)
		nm.custom_minimum_size.x = 250
		nm.clip_text = true
		row.add_child(nm)
		_cell(row, "×%d" % int(o.case_units), 70)
		_cell(row, Money.fmt(int(o.case_cost)), 100)
		var tr := int(o.trend)
		var tl := _cell(row, "▲" if tr > 0 else ("▼" if tr < 0 else "•"), 60)
		tl.add_theme_color_override("font_color", UIKit.RED if tr > 0 else (UIKit.GREEN if tr < 0 else UIKit.MUTED))
		_cell(row, "%d / %d" % [Inventory.units_on_shelves(pid), Inventory.units_in_cases(pid)], 110)
		if o.unlocked:
			row.add_child(UIKit.button("+1 case", func() -> void:
				_cart[pid] = int(_cart.get(pid, 0)) + 1
				_update_cart(), 120))
		else:
			_cell(row, "Locked · level %d" % int(p.get("licence", 1)), 150)
		_list.add_child(row)


func _cell(row: HBoxContainer, t: String, w: int) -> Label:
	var l := UIKit.label(t, 16)
	l.custom_minimum_size.x = w
	row.add_child(l)
	return l


func _lines() -> Array:
	var lines: Array = []
	for pid: String in _cart:
		if int(_cart[pid]) > 0:
			lines.append({"product_id": pid, "cases": int(_cart[pid])})
	return lines


func _update_cart() -> void:
	UIKit.clear(_cart_box)
	for pid: String in _cart:
		var r := UIKit.hbox(6)
		var l := UIKit.label("%d × %s" % [_cart[pid], Catalog.get_product(pid).get("name", pid)], 16)
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		l.clip_text = true
		r.add_child(l)
		r.add_child(UIKit.button("−", func() -> void:
			_cart[pid] = int(_cart[pid]) - 1
			if int(_cart[pid]) <= 0:
				_cart.erase(pid)
			_update_cart()))
		r.add_child(UIKit.button("+", func() -> void:
			_cart[pid] = int(_cart[pid]) + 1
			_update_cart()))
		_cart_box.add_child(r)
	var lines := _lines()
	if lines.is_empty():
		_summary.text = "Cart is empty. Orders before midnight arrive at 07:00."
		_order_btn.disabled = true
		_err.text = ""
		return
	var q := Orders.quote(lines, _express)
	_summary.text = "Goods %s\nDelivery %s\nTotal %s   ·   arrives %s" % [Money.fmt(int(q.subtotal)),
		"FREE" if int(q.delivery_fee) == 0 else Money.fmt(int(q.delivery_fee)), Money.fmt(int(q.total)), _eta(int(q.eta_minute))]
	_err.text = str(q.get("error", ""))
	if _err.text == "" and not Economy.can_afford(int(q.total)):
		_err.text = "Not enough cash (including your credit line)."
	if _err.text == "" and int(q.delivery_fee) > 0 and not _express:
		_err.text = ""
		_summary.text += "\nFree delivery from %s." % Money.fmt(int(Sim.config.orders.free_at))
	_order_btn.disabled = _err.text != ""


func _place() -> void:
	var r := Orders.place_order(_lines(), _express)
	if r.get("ok", false):
		Sfx.play("money_in", Vector3.INF, -10.0, 0.0)
		ui.hud.toast("Order placed: %s, arrives %s." % [Money.fmt(int(r.total)), _eta(int(r.eta_minute))], UIKit.GREEN)
		ui.pop(self)
	else:
		Sfx.play("error_buzz", Vector3.INF, -8.0, 0.0)
		_err.text = str(r.get("error", "Order failed"))
