class_name SupplyApp
extends Control
## "SupplyNet" wholesaler app on the back-office computer: browse by department, search, sort,
## build a cart (or take a suggested order), order, and buy store expansions.

var ui: UIRoot
var _cart: Dictionary = {}        # product_id -> cases
var _express := false
var _cat := "all"
var _search := ""
var _sort := 0
var _page := 0                    # 0 catalogue, 1 expansion
var _list: VBoxContainer
var _side: VBoxContainer
var _main: VBoxContainer
var _cart_box: VBoxContainer
var _summary: Label
var _order_btn: Button
var _err: Label
var _exp_btn: Button
var _cat_btns := {}


func _sort_names() -> Array[String]:
	return [tr("Name"), tr("Case cost"), tr("Price trend"), tr("Low stock first")]


func _ready() -> void:
	var w := UIKit.window(tr("SupplyNet · Wholesale ordering"), Vector2(1280, 760), func() -> void: ui.pop(self))
	add_child(w["root"])
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var body: VBoxContainer = w["body"]
	var split := UIKit.hbox(UIKit.S4)
	split.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_child(split)
	# left: department sidebar
	var side_card := UIKit.card(UIKit.S2)
	side_card.custom_minimum_size.x = 190
	_side = UIKit.vbox(UIKit.S1)
	side_card.add_child(UIKit.scroll(_side, 100))
	split.add_child(side_card)
	# centre: toolbar + list
	_main = UIKit.vbox(UIKit.S2 + 2)
	_main.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_main.size_flags_stretch_ratio = 2.0
	split.add_child(_main)
	# right: cart
	var right := UIKit.card(UIKit.S3)
	right.custom_minimum_size.x = 330
	var rv := UIKit.vbox(UIKit.S2 + 2)
	right.add_child(rv)
	split.add_child(right)
	rv.add_child(UIKit.heading(tr("Your cart"), UIKit.T_H2 - 2))
	_cart_box = UIKit.vbox(UIKit.S1)
	var cs := UIKit.scroll(_cart_box, 150)
	rv.add_child(cs)
	var ex := CheckBox.new()
	ex.text = tr("Express delivery (2 h, store hours only)")
	ex.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	ex.toggled.connect(func(on: bool) -> void:
		_express = on
		_update_cart())
	rv.add_child(ex)
	_summary = UIKit.wrapl(UIKit.label("", UIKit.T_BODY - 1))
	rv.add_child(_summary)
	_err = UIKit.wrapl(UIKit.label("", UIKit.T_CAPTION + 1, UIKit.RED))
	rv.add_child(_err)
	_order_btn = UIKit.button(tr("Place order"), _place)
	_order_btn.custom_minimum_size.y = 48
	rv.add_child(_order_btn)
	rv.add_child(UIKit.heading(tr("On the way"), UIKit.T_BODY + 1))
	var pend := UIKit.vbox(2)
	for o: Dictionary in Orders.pending():
		var n := 0
		for l: Dictionary in o.get("lines", []):
			n += int(l.get("cases", 0))
		pend.add_child(UIKit.wrapl(UIKit.label(tr("%d cases · arrives %s") % [n, _eta(int(o.get("eta_minute", 0)))], UIKit.T_CAPTION + 1, UIKit.MUTED)))
	if Orders.pending().is_empty():
		pend.add_child(UIKit.muted(tr("No deliveries pending.")))
	rv.add_child(pend)
	var news := Market.news()
	if not news.is_empty():
		var nt := PackedStringArray()
		for n in news:
			nt.append(tr(str(n)))
		rv.add_child(UIKit.muted(tr("Market: %s") % " · ".join(nt)))
	_build_main()
	_update_cart()


## Departments present in the catalogue, in the standard order, then any extra ones.
func _categories() -> Array:
	var present := {}
	for id in Catalog.all_ids():
		present[str(Catalog.get_product(id).get("category", ""))] = true
	var out: Array = [["all", tr("All")]]
	for c: String in UIStrings.CATEGORY_ORDER:
		if present.has(c):
			out.append([c, UIStrings.category(c)])
			present.erase(c)
	for c: String in present:
		out.append([c, UIStrings.category(c)])
	return out


func _build_main() -> void:
	UIKit.clear(_main)
	UIKit.clear(_side)
	_cat_btns.clear()
	# page tabs
	var tabs := UIKit.hbox(UIKit.S2)
	tabs.add_child(UIKit.button(tr("Catalogue"), func() -> void:
		_page = 0
		_build_main(), 0, "nav_on" if _page == 0 else "nav"))
	tabs.add_child(UIKit.button(tr("Store expansion"), func() -> void:
		_page = 1
		_build_main(), 0, "nav_on" if _page == 1 else "nav"))
	_main.add_child(tabs)
	if _page == 1:
		_build_expansion()
		return
	for c: Array in _categories():
		var key: String = c[0]
		var b := UIKit.slim_button(c[1], func() -> void:
			_cat = key
			_mark_cats()
			_fill(), "nav_on" if _cat == key else "nav")
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		_cat_btns[key] = b
		_side.add_child(b)
	var bar := UIKit.hbox(UIKit.S2)
	var se := LineEdit.new()
	se.placeholder_text = tr("Search products")
	se.clear_button_enabled = true
	se.text = _search
	se.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	se.text_changed.connect(func(t: String) -> void:
		_search = t
		_fill())
	bar.add_child(se)
	var so := OptionButton.new()
	for n in _sort_names():
		so.add_item(tr("Sort: %s") % n)
	so.selected = _sort
	so.item_selected.connect(func(i: int) -> void:
		_sort = i
		_fill())
	bar.add_child(so)
	_main.add_child(bar)
	var quick := HFlowContainer.new()   # second row: wraps instead of widening the window in long languages
	quick.add_theme_constant_override("h_separation", UIKit.S2)
	quick.add_theme_constant_override("v_separation", UIKit.S1)
	_main.add_child(quick)
	var sug := UIKit.button(tr("Suggested order"), _suggest, 0, "secondary")
	sug.tooltip_text = tr("Adds cases for products that are running low or selling today.")
	quick.add_child(sug)
	var again := UIKit.button(tr("Reorder yesterday"), _reorder_yesterday, 0, "secondary")
	again.tooltip_text = tr("Fills the cart with what you ordered yesterday. You can still change it.")
	quick.add_child(again)
	_list = UIKit.vbox(UIKit.S1 + 1)
	_main.add_child(UIKit.scroll(_list, 400))
	_fill()


func _mark_cats() -> void:
	for k: String in _cat_btns:
		(_cat_btns[k] as Button).theme_type_variation = "NavButtonOn" if k == _cat else "NavButton"


func _eta(m: int) -> String:
	var d := m / 1440 + 1
	var t := m % 1440
	var when := tr("today") if d == Clock.day() else (tr("tomorrow") if d == Clock.day() + 1 else tr("day %d") % d)
	return "%s %02d:%02d" % [when, t / 60, t % 60]


func _fill() -> void:
	UIKit.clear(_list)
	var offers := Orders.offers()
	var q := _search.strip_edges().to_lower()
	offers = offers.filter(func(o: Dictionary) -> bool:
		var p := Catalog.get_product(o.product_id)
		if _cat != "all" and p.get("category", "") != _cat:
			return false
		var nm := str(p.get("name", o.product_id))
		return q == "" or q in nm.to_lower() or q in tr(nm).to_lower())
	offers.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		if a.unlocked != b.unlocked:
			return a.unlocked
		match _sort:
			1: return int(a.case_cost) < int(b.case_cost)
			2: return int(a.trend) > int(b.trend)
			3:
				var sa := Inventory.units_on_shelves(a.product_id) + Inventory.units_in_cases(a.product_id)
				var sb := Inventory.units_on_shelves(b.product_id) + Inventory.units_in_cases(b.product_id)
				if sa != sb:
					return sa < sb
		return tr(str(Catalog.get_product(a.product_id).get("name", ""))) < tr(str(Catalog.get_product(b.product_id).get("name", ""))))
	for o: Dictionary in offers:
		_list.add_child(_offer_row(o))
	if offers.is_empty():
		_list.add_child(UIKit.muted(tr("No products match.")))


func _offer_row(o: Dictionary) -> Control:
	var pid: String = o.product_id
	var p := Catalog.get_product(pid)
	var c := UIKit.card(UIKit.S2 + 2)
	var r := UIKit.hbox(UIKit.S3)
	c.add_child(r)
	var col := UIKit.vbox(0)
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var nm := UIKit.label(tr(str(p.get("name", pid))), UIKit.T_BODY, UIKit.INK if o.unlocked else UIKit.MUTED, true)
	nm.clip_text = true
	nm.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	col.add_child(nm)
	var cap := UIKit.label(tr("%d per case · Shelf %d / Back %d") % [int(o.case_units), Inventory.units_on_shelves(pid), Inventory.units_in_cases(pid)], UIKit.T_CAPTION, UIKit.MUTED)
	cap.clip_text = true
	cap.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	col.add_child(cap)
	r.add_child(col)
	var trend := int(o.trend)
	var tl := UIKit.label("▲" if trend > 0 else ("▼" if trend < 0 else "•"), UIKit.T_BODY, UIKit.bad() if trend > 0 else (UIKit.good() if trend < 0 else UIKit.MUTED), true)
	r.add_child(tl)
	var price := UIKit.label(Money.fmt(int(o.case_cost)), UIKit.T_BODY, UIKit.INK, true)
	price.custom_minimum_size.x = 84
	price.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	r.add_child(price)
	if o.unlocked:
		r.add_child(UIKit.slim_button(tr("+1 case"), func() -> void:
			_cart[pid] = int(_cart.get(pid, 0)) + 1
			_update_cart(), "", 140))
	else:
		var lk := UIKit.chip(tr("Level %d") % int(p.get("licence", 1)), Color(0.9, 0.88, 0.82), UIKit.MUTED)
		lk.custom_minimum_size.x = 140
		r.add_child(lk)
	return c


## Adds cases for unlocked products that are low (but stocked) or sold today, up to 12 lines.
func _suggest() -> void:
	var sold := {}
	for t: Variant in Economy.today().get("top_products", []):
		sold[str((t as Dictionary).get("id", ""))] = true
	var added := 0
	for o: Dictionary in Orders.offers():
		if not o.unlocked or added >= 12:
			continue
		var pid: String = o.product_id
		var have := Inventory.units_on_shelves(pid) + Inventory.units_in_cases(pid)
		var low := have > 0 and have * 2 < int(o.case_units)
		if (low or sold.has(pid)) and have < int(o.case_units) * 2 and not _cart.has(pid):
			_cart[pid] = 1
			added += 1
	if added == 0:
		ui.hud.toast(tr("Nothing needs restocking right now."), UIKit.GOLD, 3.0)
	_update_cart()


## Fills the cart with yesterday's order (nothing is bought until "Place order").
func _reorder_yesterday() -> void:
	var rows := Orders.reorder_yesterday()
	if rows.is_empty():
		ui.hud.toast(tr("There was no order yesterday to repeat."), UIKit.GOLD, 3.0)
		return
	for row: Dictionary in rows:
		_cart[str(row.product_id)] = int(row.cases)
	_update_cart()


# ---------------- expansion ----------------
func _build_expansion() -> void:
	var stages := UIData.expansion_stages()
	var info := UIKit.muted(tr("Extend the shop with more floor space, shelves and a second checkout lane."))
	_main.add_child(info)
	var list := UIKit.vbox(UIKit.S2 + 2)
	_main.add_child(UIKit.scroll(list, 400))
	if stages.is_empty():
		list.add_child(UIKit.muted(tr("No expansion is available yet.")))
	for st: Dictionary in stages:
		var c := UIKit.card(UIKit.S3)
		var v := UIKit.vbox(UIKit.S2)
		c.add_child(v)
		var top := UIKit.hbox(UIKit.S2)
		var t := UIKit.label(tr(str(st.get("name", st.get("id", "")))), UIKit.T_LEAD, UIKit.GREEN_D, true)
		t.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		top.add_child(t)
		var bought: bool = st.get("bought", false)
		if bought:
			top.add_child(UIKit.chip(tr("Built"), UIKit.GREEN_L, UIKit.GREEN_D))
		else:
			top.add_child(UIKit.label(Money.fmt(int(st.get("price", 0))), UIKit.T_LEAD, UIKit.INK, true))
		v.add_child(top)
		v.add_child(UIKit.muted(tr(str(st.get("desc", "")))))
		if not bought:
			var id: String = st.get("id", "")
			var can: bool = st.get("can_buy", false)
			var b := UIKit.button(tr("Build"), func() -> void:
				var msg := UIData.buy_expansion(id)
				if msg != "":
					Sfx.play("error_buzz", Vector3.INF, -8.0, 0.0)
					ui.hud.toast(msg, UIKit.RED, 4.0)
				else:
					Sfx.play("money_in", Vector3.INF, -10.0, 0.0)
				_build_main(), 160)
			b.disabled = not can
			v.add_child(b)
			if not can:
				v.add_child(UIKit.muted(tr("Needs store level %d.") % int(st.get("min_level", 1)) if int(st.get("min_level", 1)) > Economy.store_level else tr("Not enough cash.")))
		list.add_child(c)


func _lines() -> Array:
	var lines: Array = []
	for pid: String in _cart:
		if int(_cart[pid]) > 0:
			lines.append({"product_id": pid, "cases": int(_cart[pid])})
	return lines


func _update_cart() -> void:
	UIKit.clear(_cart_box)
	for pid: String in _cart:
		var r := UIKit.hbox(UIKit.S1 + 2)
		var l := UIKit.label("%d × %s" % [_cart[pid], tr(str(Catalog.get_product(pid).get("name", pid)))], UIKit.T_BODY - 1)
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		l.clip_text = true
		l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		r.add_child(l)
		r.add_child(UIKit.button("−", func() -> void:
			_cart[pid] = int(_cart[pid]) - 1
			if int(_cart[pid]) <= 0:
				_cart.erase(pid)
			_update_cart(), 0, "secondary"))
		r.add_child(UIKit.button("+", func() -> void:
			_cart[pid] = int(_cart[pid]) + 1
			_update_cart(), 0, "secondary"))
		_cart_box.add_child(r)
	var lines := _lines()
	if lines.is_empty():
		_summary.text = tr("Cart is empty. Orders before midnight arrive at 07:00.")
		_order_btn.disabled = true
		_err.text = ""
		return
	var q := Orders.quote(lines, _express)
	_summary.text = tr("Goods %s\nDelivery %s\nTotal %s   ·   arrives %s") % [Money.fmt(int(q.subtotal)),
		tr("FREE") if int(q.delivery_fee) == 0 else Money.fmt(int(q.delivery_fee)), Money.fmt(int(q.total)), _eta(int(q.eta_minute))]
	_err.text = tr(str(q.get("error", "")))
	if _err.text == "" and not Economy.can_afford(int(q.total)):
		_err.text = tr("Not enough cash (including your credit line).")
	if _err.text == "" and int(q.delivery_fee) > 0 and not _express:
		_summary.text += "\n" + tr("Free delivery from %s.") % Money.fmt(int(Sim.config.orders.free_at))
	_order_btn.disabled = _err.text != ""


func _place() -> void:
	var r := Orders.place_order(_lines(), _express)
	if r.get("ok", false):
		Sfx.play("money_in", Vector3.INF, -10.0, 0.0)
		ui.hud.toast(tr("Order placed: %s, arrives %s.") % [Money.fmt(int(r.total)), _eta(int(r.eta_minute))], UIKit.GREEN)
		ui.pop(self)
	else:
		Sfx.play("error_buzz", Vector3.INF, -8.0, 0.0)
		_err.text = tr(str(r.get("error", "Order failed")))
