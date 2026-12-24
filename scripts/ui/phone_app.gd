class_name PhoneApp
extends Control
## The manager's phone: a vertical device with nine apps (tabs): Today, Stock, Prices, Staff,
## Promotions, Finance, Achievements, Reviews, News & weather.

const TAB_TODAY := 0
const TAB_STOCK := 1
const TAB_PRICES := 2
const TAB_STAFF := 3
const TAB_PROMOS := 4
const TAB_FINANCE := 5
const TAB_ACHIEVEMENTS := 6
const TAB_REVIEWS := 7
const TAB_NEWS := 8

var ui: UIRoot
var start_tab := 0
var _tab := 0
var _content: VBoxContainer
var _title: Label
var _tab_btns: Array[Button] = []
var _search := ""
var _view_h := 900.0


func _tab_names() -> Array[String]:
	return [tr("Today"), tr("Stock"), tr("Prices"), tr("Staff"), tr("Promotions"), tr("Finance"),
		tr("Achievements"), tr("Reviews"), tr("News")]


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	var dim := ColorRect.new()
	dim.color = Color(0.05, 0.07, 0.06, 0.5)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dim)
	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(center)
	var vs := UIKit.view_size()
	_view_h = minf(940.0, vs.y - 28.0)
	var bezel := PanelContainer.new()
	var bsb := UIKit._flat(Color("171c1a"), 46)
	bsb.set_content_margin_all(11)
	bsb.shadow_color = Color(0, 0, 0, 0.5)
	bsb.shadow_size = 26
	bezel.add_theme_stylebox_override("panel", bsb)
	bezel.custom_minimum_size = Vector2(minf(486.0, vs.x - 20.0), _view_h)
	center.add_child(bezel)
	var screen := PanelContainer.new()
	var ssb := UIKit._flat(UIKit.CREAM, 36)
	ssb.set_content_margin_all(UIKit.S4)
	ssb.content_margin_top = UIKit.S3
	screen.add_theme_stylebox_override("panel", ssb)
	bezel.add_child(screen)
	var v := UIKit.vbox(UIKit.S2 + 2)
	screen.add_child(v)
	# status bar
	var status := UIKit.hbox(UIKit.S2)
	status.add_child(UIKit.label(Clock.format_time(), UIKit.T_CAPTION, UIKit.MUTED, true))
	status.add_child(UIKit.spacer())
	status.add_child(UIKit.label("★ %.1f   %s" % [Reputation.stars, Money.fmt(Economy.cash_cents)], UIKit.T_CAPTION, UIKit.MUTED, true))
	v.add_child(status)
	# header: title + close
	var head := UIKit.hbox(UIKit.S2)
	_title = UIKit.label("", UIKit.T_H2, UIKit.GREEN_D, true)
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_title.clip_text = true
	_title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	head.add_child(_title)
	head.add_child(UIKit.button("×  Esc", func() -> void: ui.pop(self), 0, "icon"))
	v.add_child(head)
	_content = UIKit.vbox(UIKit.S2 + 2)
	_content.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(_content)
	# bottom tab grid (3 x 3)
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", UIKit.S1)
	grid.add_theme_constant_override("v_separation", UIKit.S1)
	v.add_child(grid)
	var names := _tab_names()
	for i in names.size():
		var b := UIKit.slim_button(names[i], func() -> void: _show(i), "nav")
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.add_theme_font_size_override("font_size", UIKit.T_CAPTION)
		b.alignment = HORIZONTAL_ALIGNMENT_CENTER
		_tab_btns.append(b)
		grid.add_child(b)
	var home := ColorRect.new()
	home.color = Color(0.1, 0.12, 0.11, 0.35)
	home.custom_minimum_size = Vector2(120, 4)
	home.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	v.add_child(home)
	_show(clampi(start_tab, 0, 8))


## Gamepad: shoulder buttons flip through the apps.
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventJoypadButton and event.pressed:
		var b := (event as InputEventJoypadButton).button_index
		if b == JOY_BUTTON_RIGHT_SHOULDER or b == JOY_BUTTON_LEFT_SHOULDER:
			get_viewport().set_input_as_handled()
			_show((_tab + (1 if b == JOY_BUTTON_RIGHT_SHOULDER else _tab_btns.size() - 1)) % _tab_btns.size())


func _show(i: int) -> void:
	_tab = i
	_search = ""
	var names := _tab_names()
	_title.text = names[i]
	for k in _tab_btns.size():
		_tab_btns[k].theme_type_variation = "NavButtonOn" if k == i else "NavButton"
	_rebuild()


func _rebuild() -> void:
	UIKit.clear(_content)
	var page: Control
	match _tab:
		TAB_TODAY: page = _today()
		TAB_STOCK: page = _stock()
		TAB_PRICES: page = _prices()
		TAB_STAFF: page = _staff()
		TAB_PROMOS: page = _promos()
		TAB_FINANCE: page = _finance()
		TAB_ACHIEVEMENTS: page = _achievements()
		TAB_REVIEWS: page = _reviews()
		_: page = _news()
	page.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_content.add_child(page)


func _scroll_of(list: VBoxContainer) -> ScrollContainer:
	var s := UIKit.scroll(list, 100)
	s.size_flags_vertical = Control.SIZE_EXPAND_FILL
	return s


## A search box that filters a list tab: on change it re-runs `refill` (keeps the focus).
func _search_box(refill: Callable) -> LineEdit:
	var e := LineEdit.new()
	e.placeholder_text = tr("Search products")
	e.clear_button_enabled = true
	e.text = _search
	e.text_changed.connect(func(t: String) -> void:
		_search = t
		refill.call())
	return e


func _matches(id: String) -> bool:
	if _search.strip_edges() == "":
		return true
	var q := _search.strip_edges().to_lower()
	var p := Catalog.get_product(id)
	return q in str(p.get("name", id)).to_lower() or q in tr(str(p.get("name", id))).to_lower()


# ---------------- Today ----------------
func _today() -> Control:
	var v := UIKit.vbox(UIKit.S2 + 2)
	var r := Economy.today()
	v.add_child(UIKit.label(Clock.format_date() + "   " + Clock.format_time(), UIKit.T_LEAD, UIKit.GREEN_D, true))
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", UIKit.S2)
	grid.add_theme_constant_override("v_separation", UIKit.S2)
	for kv: Array in [[tr("Revenue"), Money.fmt(int(r.get("revenue", 0)))], [tr("Customers"), str(r.get("customers", 0))],
			[tr("Items sold"), str(r.get("items_sold", 0))], [tr("Gross profit"), Money.fmt(int(r.get("gross_profit", 0)))],
			[tr("Cash"), Money.fmt(Economy.cash_cents)], [tr("Store level"), str(Economy.store_level)],
			[tr("In store now"), str(Population.in_store)], [tr("Reputation"), "%.2f ★" % Reputation.stars]]:
		grid.add_child(UIKit.stat(kv[0], kv[1]))
	v.add_child(grid)
	var lp := Objectives.level_progress()
	var lc := UIKit.card()
	var lv := UIKit.vbox(UIKit.S2)
	lc.add_child(lv)
	lv.add_child(UIKit.progress(float(lp["frac"]), 12))
	lv.add_child(UIKit.wrapl(UIKit.label(Objectives.level_text(), UIKit.T_BODY - 1, UIKit.GREEN_D, true)))
	v.add_child(lc)
	_add_challenges(v)
	_add_wishes(v)
	# next goals: the open first-day steps, then the achievements closest to done
	var todo: Array = (ui.hud._goal_rows as Array).filter(func(g: Dictionary) -> bool: return not bool(g.get("done", false)))
	if not todo.is_empty():
		var gc := UIKit.card()
		var gv := UIKit.vbox(UIKit.S1 + 1)
		gc.add_child(gv)
		gv.add_child(UIKit.heading(tr("Next goals"), UIKit.T_BODY))
		for g: Dictionary in todo.slice(0, 3):
			gv.add_child(UIKit.wrapl(UIKit.label("○  " + str(g.get("text", "")), UIKit.T_BODY - 1, UIKit.INK)))
		v.add_child(gc)
	var lost: Dictionary = r.get("lost_sales", {})
	if int(lost.get("stockout", 0)) > 0:
		v.add_child(UIKit.wrapl(UIKit.label(tr("⚠ %d sales lost to empty shelves today.") % int(lost.stockout), UIKit.T_BODY - 1, UIKit.RED)))
	if int(lost.get("price", 0)) > 0:
		v.add_child(UIKit.wrapl(UIKit.label(tr("⚠ %d items put back because of the price.") % int(lost.price), UIKit.T_BODY - 1, UIKit.RED)))
	# the two actions stay pinned under the scrolling summary so they never need scrolling to reach
	var page := UIKit.vbox(UIKit.S2 + 2)
	page.add_child(_scroll_of(v))
	page.add_child(UIKit.button(tr("Statistics  →"), func() -> void: StatsScreen.open(ui), 300, "secondary"))
	var can_sleep := Clock.can_sleep()
	var sl := UIKit.button(tr("Lock up and sleep until morning  ☾").replace("  ☾", ""), _sleep, 300)
	sl.custom_minimum_size.y = 50
	sl.disabled = not can_sleep
	page.add_child(sl)
	if not can_sleep:
		page.add_child(UIKit.muted(tr("You can sleep after closing time once every customer has left.")))
	return page


## Three small daily goals with progress and a streak.
func _add_challenges(v: VBoxContainer) -> void:
	var rows := Sim.challenges.today()
	if rows.is_empty():
		return
	var c := UIKit.card()
	var cv := UIKit.vbox(UIKit.S1 + 1)
	c.add_child(cv)
	var head := UIKit.hbox(UIKit.S2)
	head.add_child(Icons.rect("challenge", 28))
	var hl := UIKit.heading(tr("Challenges"), UIKit.T_BODY)
	hl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(hl)
	if int(Sim.challenges.streak) > 0:
		head.add_child(UIKit.chip(tr("Streak: %d") % int(Sim.challenges.streak), UIKit.GREEN_L, UIKit.GREEN_D))
	cv.add_child(head)
	for g: Dictionary in rows:
		var done := bool(g.get("done", false))
		var row := UIKit.hbox(UIKit.S2)
		var mark := UIKit.label("✓" if done else "○", UIKit.T_BODY - 1, UIKit.GREEN if done else UIKit.MUTED, true)
		mark.custom_minimum_size.x = 18
		row.add_child(mark)
		var txt := UIKit.wrapl(UIKit.label(str(g.get("label", "")), UIKit.T_BODY - 1, UIKit.MUTED if done else UIKit.INK))
		row.add_child(txt)
		var tail := "+%s" % Money.fmt(int(g.get("reward_cents", 0))) if done else "%d/%d" % [int(g.get("progress", 0)), int(g.get("target", 0))]
		row.add_child(UIKit.label(tail, UIKit.T_BODY - 1, UIKit.GREEN_D, true))
		cv.add_child(row)
	v.add_child(c)


## What shoppers asked for and you do not sell yet.
func _add_wishes(v: VBoxContainer) -> void:
	var rows := Sim.wishes.top(3)
	if rows.is_empty():
		return
	var c := UIKit.card()
	var cv := UIKit.vbox(UIKit.S1 + 1)
	c.add_child(cv)
	var head := UIKit.hbox(UIKit.S2)
	head.add_child(Icons.rect("wish", 28))
	head.add_child(UIKit.heading(tr("Customer wish list"), UIKit.T_BODY))
	cv.add_child(head)
	for w: Dictionary in rows:
		var nm := tr(str(Catalog.get_product(str(w.get("product_id", ""))).get("name", w.get("product_id", ""))))
		cv.add_child(UIKit.kv(nm, "×%d" % int(w.get("count", 0))))
	cv.add_child(UIKit.muted(tr("Unlock these products as you level up to make shoppers happy.")))
	v.add_child(c)


func _sleep() -> void:
	var u := ui
	u.pop(self)
	u.start_sleep()


# ---------------- Stock ----------------
func _stock() -> Control:
	var v := UIKit.vbox(UIKit.S2)
	var can_dispose := Inventory.has_method("dispose_expired")
	var all_expired := 0
	for id in Catalog.all_ids():
		all_expired += _expired(id)
	var list := UIKit.vbox(UIKit.S1 + 1)
	var fill := func() -> void:
		UIKit.clear(list)
		var ids := Array(Catalog.all_ids())
		ids = ids.filter(func(id: String) -> bool: return Catalog.is_unlocked(id) and _matches(id))
		ids.sort_custom(func(a: String, b: String) -> bool:
			return Inventory.units_on_shelves(a) + Inventory.units_in_cases(a) > Inventory.units_on_shelves(b) + Inventory.units_in_cases(b))
		for id: String in ids:
			list.add_child(_stock_row(id, can_dispose))
		if ids.is_empty():
			list.add_child(UIKit.muted(tr("No products match.")))
	v.add_child(_search_box(fill))
	v.add_child(UIKit.muted(tr("Red = running low on the shelf.")))
	if can_dispose and all_expired > 0:
		v.add_child(UIKit.button(tr("Throw out all expired (%d)") % all_expired, func() -> void:
			_dispose(PackedStringArray(Catalog.all_ids())), 0, "secondary"))
	fill.call()
	v.add_child(_scroll_of(list))
	return v


func _stock_row(id: String, can_dispose: bool) -> Control:
	var shelf := Inventory.units_on_shelves(id)
	var back := Inventory.units_in_cases(id)
	var c := UIKit.card(UIKit.S2 + 2)
	var r := UIKit.hbox(UIKit.S2)
	c.add_child(r)
	var col := UIKit.vbox(0)
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var n := UIKit.label(tr(str(Catalog.get_product(id).get("name", id))), UIKit.T_BODY - 1, UIKit.INK if shelf + back > 0 else UIKit.MUTED, true)
	n.clip_text = true
	n.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	col.add_child(n)
	var low := shelf < 4 and back > 0
	col.add_child(UIKit.label(tr("Shelf %d · Back %d") % [shelf, back], UIKit.T_CAPTION, UIKit.bad() if low else UIKit.MUTED))
	r.add_child(col)
	var ex := _expired(id)
	if ex > 0 and can_dispose:
		r.add_child(UIKit.slim_button(tr("Bin %d") % ex, func() -> void: _dispose(PackedStringArray([id])), "secondary", 84))
	elif ex > 0:
		r.add_child(UIKit.label(tr("%d expired") % ex, UIKit.T_CAPTION, UIKit.RED))
	return c


## Shelf slots and cases that hold this product.
func _containers(id: String) -> PackedStringArray:
	var out := Inventory.slots_with(id)
	for cid in Inventory.cases():
		if str(Inventory.get_case(cid).get("product_id", "")) == id:
			out.append(cid)
	return out


## Expired units of a product on shelves and in cases.
func _expired(id: String) -> int:
	var n := 0
	for sid in _containers(id):
		n += Inventory.expired_count(sid)
	return n


## Throws out expired units of these products through the sim (books the waste), then refreshes.
func _dispose(ids: PackedStringArray) -> void:
	if not Inventory.has_method("dispose_expired"):
		return
	var n := 0
	for id in ids:
		for sid in _containers(id):
			if Inventory.expired_count(sid) > 0:
				n += int(Inventory.call("dispose_expired", sid))
	if n > 0:
		Sfx.play("box_flatten", Vector3.INF, -8.0, 0.0)
		ui.hud.toast((tr("Threw out %d expired item.") if n == 1 else tr("Threw out %d expired items.")) % n, UIKit.GOLD, 3.0)
	_rebuild()


# ---------------- Prices ----------------
func _prices() -> Control:
	var v := UIKit.vbox(UIKit.S2)
	var list := UIKit.vbox(UIKit.S1 + 1)
	var fill := func() -> void:
		UIKit.clear(list)
		var ids := Array(Catalog.all_ids())
		ids = ids.filter(func(id: String) -> bool: return Catalog.is_unlocked(id) and _matches(id))
		ids.sort_custom(func(a: String, b: String) -> bool:
			return tr(str(Catalog.get_product(a).get("name", a))) < tr(str(Catalog.get_product(b).get("name", b))))
		for id: String in ids:
			list.add_child(_price_row(id))
		if ids.is_empty():
			list.add_child(UIKit.muted(tr("No products match.")))
	v.add_child(_search_box(fill))
	v.add_child(UIKit.muted(tr("Tap a price to change it.")))
	fill.call()
	v.add_child(_scroll_of(list))
	return v


func _price_row(id: String) -> Control:
	var price := Inventory.get_price(id)
	var cost := Market.unit_cost(id)
	var ref := Market.reference_price(id)
	var vs := price * 100.0 / maxf(1.0, float(ref)) - 100.0
	var bad := vs > 25.0 or price < cost
	var c := UIKit.card(UIKit.S2 + 2)
	var r := UIKit.hbox(UIKit.S2)
	c.add_child(r)
	var col := UIKit.vbox(0)
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var n := UIKit.label(tr(str(Catalog.get_product(id).get("name", id))), UIKit.T_BODY - 1, UIKit.INK, true)
	n.clip_text = true
	n.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	col.add_child(n)
	var cap := UIKit.label(tr("Cost %s · Market %s") % [Money.fmt(cost), Money.fmt(ref)], UIKit.T_CAPTION, UIKit.MUTED)
	cap.clip_text = true
	cap.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	col.add_child(cap)
	r.add_child(col)
	var b := UIKit.slim_button(Money.fmt(price), func() -> void:
		ui.pop(self)
		ui.open_price_editor(id), "danger" if bad else "secondary", 92)
	r.add_child(b)
	return c


# ---------------- Staff ----------------
func _staff() -> Control:
	var v := UIKit.vbox(UIKit.S2 + 2)
	var co: CheckoutCounter = ui.get_tree().get_first_node_in_group("checkouts")
	if co:
		var hired := co.cashier != null
		v.add_child(_staff_card(tr("Cashier"), tr("Runs the till so you can stock shelves."), CheckoutCounter.CASHIER_WAGE, hired,
			func() -> void:
				# Today's wage is paid up front (once per day); later days are paid each morning.
				if not Economy.pay_cashier(CheckoutCounter.CASHIER_WAGE):
					ui.hud.toast(tr("Not enough cash to pay a cashier today (%s).") % Money.fmt(CheckoutCounter.CASHIER_WAGE), UIKit.RED, 4.0)
					return
				if co.till_active:
					co.exit_till()
				co.set_cashier(true)
				ui.hud.toast(tr("Your new cashier starts right away. Today's wage is paid; after that, wages are paid each morning."), UIKit.GREEN)
				_rebuild(),
			func() -> void:
				co.set_cashier(false)
				ui.hud.toast(tr("You're on the till again."), UIKit.GOLD)
				_rebuild()))
	for role: Dictionary in UIData.staff_roles():
		var rid: String = role.get("id", "")
		v.add_child(_staff_card(tr(str(role.get("name", rid))), tr(str(role.get("desc", ""))), int(role.get("wage", 0)), bool(role.get("hired", false)),
			func() -> void:
				var msg := UIData.hire_staff(rid)
				if msg != "":
					ui.hud.toast(msg, UIKit.RED, 4.0)
				_rebuild(),
			func() -> void:
				UIData.fire_staff(rid)
				_rebuild()))
	v.add_child(UIKit.muted(tr("Wages are paid every morning. Staff cost money even on slow days.")))
	return _scroll_of(v)


func _staff_card(title: String, desc: String, wage: int, hired: bool, on_hire: Callable, on_fire: Callable) -> Control:
	var c := UIKit.card(UIKit.S3)
	var col := UIKit.vbox(UIKit.S2)
	c.add_child(col)
	var top := UIKit.hbox(UIKit.S2)
	var t := UIKit.label(title, UIKit.T_BODY + 1, UIKit.GREEN_D, true)
	t.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(t)
	top.add_child(UIKit.chip(tr("On shift") if hired else tr("Not hired"), UIKit.GREEN_L if hired else Color(0.9, 0.88, 0.82), UIKit.GREEN_D if hired else UIKit.MUTED))
	col.add_child(top)
	col.add_child(UIKit.muted(desc))
	var row := UIKit.hbox(UIKit.S2)
	row.add_child(UIKit.wrapl(UIKit.label(tr("%s / day") % Money.fmt(wage), UIKit.T_BODY - 1, UIKit.INK, true)))
	row.add_child(UIKit.button(tr("Let them go") if hired else tr("Hire"), on_fire if hired else on_hire, 130, "secondary" if hired else ""))
	col.add_child(row)
	return c


# ---------------- Promotions ----------------
var _promo_sel := {}      # product_id -> percent off, being drafted


func _promos() -> Control:
	var v := UIKit.vbox(UIKit.S2 + 2)
	if not UIData.has("Promotions"):
		v.add_child(UIKit.muted(tr("Weekly promotions are not available in this save.")))
		return _scroll_of(v)
	var act := UIData.promo_active()
	if not act.is_empty():
		var c := UIKit.card(UIKit.S3)
		var col := UIKit.vbox(UIKit.S2)
		c.add_child(col)
		col.add_child(UIKit.heading(tr("Flyer is running"), UIKit.T_BODY + 1, UIKit.GOLD.darkened(0.25)))
		col.add_child(UIKit.muted(tr("%d days left. Prices are cut automatically and shoppers react.") % int(UIData.call_sys("Promotions", "days_left", [], 0))))
		for id: String in act:
			col.add_child(UIKit.kv(tr(str(Catalog.get_product(id).get("name", id))), "−%d%%" % int(act[id]), UIKit.GREEN_D, true))
		v.add_child(c)
		v.add_child(UIKit.muted(tr("A new flyer can be printed once this one ends.")))
		return _scroll_of(v)
	v.add_child(UIKit.muted(tr("Print a weekly flyer: pick up to three products and a discount. Demand and traffic rise while it runs.")))
	var sel := UIKit.vbox(UIKit.S1 + 2)
	var list := UIKit.vbox(UIKit.S1 + 1)
	var pub := UIKit.button(tr("Print flyer"), func() -> void:
		if UIData.promo_publish(_promo_sel):
			Sfx.play("money_in", Vector3.INF, -10.0, 0.0)
			ui.hud.toast(tr("The weekly flyer is out!"), UIKit.GOLD)
			_promo_sel = {}
		else:
			ui.hud.toast(tr("The flyer could not be printed."), UIKit.RED)
		_rebuild())
	var refresh_sel := func() -> void:
		UIKit.clear(sel)
		for id: String in _promo_sel:
			var r := UIKit.hbox(UIKit.S2)
			var l := UIKit.label(tr(str(Catalog.get_product(id).get("name", id))), UIKit.T_BODY - 1, UIKit.INK, true)
			l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			l.clip_text = true
			l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
			r.add_child(l)
			r.add_child(UIKit.button("−", func() -> void:
				_promo_sel[id] = maxi(5, int(_promo_sel[id]) - 5)
				_rebuild(), 0, "secondary"))
			r.add_child(UIKit.label("%d%%" % int(_promo_sel[id]), UIKit.T_BODY - 1, UIKit.GREEN_D, true))
			r.add_child(UIKit.button("+", func() -> void:
				_promo_sel[id] = mini(30, int(_promo_sel[id]) + 5)
				_rebuild(), 0, "secondary"))
			r.add_child(UIKit.button("×", func() -> void:
				_promo_sel.erase(id)
				_rebuild(), 0, "secondary"))
			sel.add_child(r)
		pub.disabled = _promo_sel.is_empty()
	var sc := UIKit.card(UIKit.S3)
	sc.add_child(sel)
	v.add_child(sc)
	v.add_child(pub)
	var fill := func() -> void:
		UIKit.clear(list)
		var ids := Array(Catalog.all_ids()).filter(func(id: String) -> bool: return Catalog.is_unlocked(id) and _matches(id) and not _promo_sel.has(id))
		ids.sort_custom(func(a: String, b: String) -> bool: return tr(str(Catalog.get_product(a).get("name", a))) < tr(str(Catalog.get_product(b).get("name", b))))
		for id: String in ids.slice(0, 40):
			var r := UIKit.hbox(UIKit.S2)
			var l := UIKit.label(tr(str(Catalog.get_product(id).get("name", id))), UIKit.T_BODY - 1)
			l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			l.clip_text = true
			l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
			r.add_child(l)
			var b := UIKit.slim_button(tr("Add"), func() -> void:
				if _promo_sel.size() < 3:
					_promo_sel[id] = 10
					_rebuild(), "secondary", 80)
			b.disabled = _promo_sel.size() >= 3
			r.add_child(b)
			list.add_child(r)
	v.add_child(_search_box(fill))
	refresh_sel.call()
	fill.call()
	v.add_child(list)
	return _scroll_of(v)


# ---------------- Finance ----------------
func _finance() -> Control:
	var v := UIKit.vbox(UIKit.S2 + 2)
	var r := Economy.today()
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", UIKit.S2)
	grid.add_theme_constant_override("v_separation", UIKit.S2)
	grid.add_child(UIKit.stat(tr("Cash"), Money.fmt(Economy.cash_cents), UIKit.GREEN_D if Economy.cash_cents >= 0 else UIKit.bad()))
	grid.add_child(UIKit.stat(tr("Gross profit"), Money.fmt(int(r.get("gross_profit", 0)))))
	v.add_child(grid)
	var c := UIKit.card()
	var col := UIKit.vbox(UIKit.S1 + 1)
	c.add_child(col)
	col.add_child(UIKit.heading(tr("Today's bills"), UIKit.T_BODY))
	var expenses: Dictionary = r.get("expenses", {})
	var any := false
	for k: String in expenses:
		if int(expenses[k]) != 0:
			any = true
			col.add_child(UIKit.kv(UIStrings.ledger(k), UIKit.minus(int(expenses[k]))))
	if not any:
		col.add_child(UIKit.muted(tr("Nothing paid yet today.")))
	v.add_child(c)
	if UIData.has("Loan"):
		v.add_child(_loan_card())
	return _scroll_of(v)


func _loan_card() -> Control:
	var c := UIKit.card(UIKit.S3)
	var col := UIKit.vbox(UIKit.S2)
	c.add_child(col)
	col.add_child(UIKit.heading(tr("Bank loan"), UIKit.T_BODY + 1))
	var owed := UIData.loan_principal()
	if owed > 0:
		col.add_child(UIKit.kv(tr("You owe"), Money.fmt(owed), UIKit.RED, true))
		col.add_child(UIKit.kv(tr("Interest rate"), "%d%% / %s" % [UIData.loan_apr(), tr("year")]))
		col.add_child(UIKit.kv(tr("Interest per day"), Money.fmt(int(UIData.call_sys("Loan", "daily_interest", [], 0)))))
		var row := UIKit.hbox(UIKit.S2)
		for amt: int in [10000, 50000, owed]:
			var pay := mini(amt, owed)
			var label := tr("Repay all") if amt == owed else tr("Repay %s") % Money.fmt(pay)
			var b := UIKit.slim_button(label, func() -> void:
				if UIData.loan_repay(pay):
					Sfx.play("money_in", Vector3.INF, -10.0, 0.0)
				else:
					ui.hud.toast(tr("Not enough cash to repay."), UIKit.RED)
				_rebuild(), "secondary")
			b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			row.add_child(b)
			if amt == owed:
				break
		col.add_child(row)
	else:
		col.add_child(UIKit.muted(tr("Borrow money for stock or an expansion. Interest is charged daily.")))
		var offers := UIData.loan_offers()
		var keys := offers.keys()
		keys.sort()
		for cents: int in keys:
			var apr := int(offers[cents])
			col.add_child(UIKit.button(tr("Borrow %s at %d%% a year") % [Money.fmt(cents), apr], func() -> void:
				if UIData.loan_borrow(cents):
					Sfx.play("money_in", Vector3.INF, -10.0, 0.0)
				_rebuild(), 0, "secondary"))
	return c


# ---------------- Achievements ----------------
func _achievements() -> Control:
	var v := UIKit.vbox(UIKit.S2 + 2)
	if not UIData.has("Achievements"):
		v.add_child(UIKit.muted(tr("Achievements are not available in this save.")))
		return _scroll_of(v)
	var rows := UIData.achievements()
	var done := 0
	for r: Dictionary in rows:
		if r.unlocked:
			done += 1
	v.add_child(UIKit.label(tr("%d of %d unlocked") % [done, rows.size()], UIKit.T_LEAD, UIKit.GREEN_D, true))
	v.add_child(UIKit.progress(float(done) / maxf(1.0, float(rows.size())), 12))
	rows.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return bool(a.unlocked) and not bool(b.unlocked))
	for r: Dictionary in rows:
		var c := UIKit.card(UIKit.S2 + 2)
		var h := UIKit.hbox(UIKit.S3)
		c.add_child(h)
		h.add_child(UIKit.label("★" if r.unlocked else "○", UIKit.T_H2, UIKit.GOLD if r.unlocked else UIKit.MUTED, true))
		var col := UIKit.vbox(0)
		col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		col.add_child(UIKit.wrapl(UIKit.label(tr(str(r.name)), UIKit.T_BODY, UIKit.INK if r.unlocked else UIKit.MUTED, true)))
		col.add_child(UIKit.muted(tr(str(r.description))))
		h.add_child(col)
		v.add_child(c)
	return _scroll_of(v)


# ---------------- Reviews ----------------
func _reviews() -> Control:
	var v := UIKit.vbox(UIKit.S2 + 2)
	var revs := Reputation.reviews()
	v.add_child(UIKit.wrapl(UIKit.label(tr("%.2f ★ from your neighbourhood") % Reputation.stars, UIKit.T_LEAD, UIKit.GREEN_D, true)))
	if revs.is_empty():
		v.add_child(UIKit.muted(tr("No reviews yet. Serve some customers!")))
	for i in range(revs.size() - 1, maxi(-1, revs.size() - 40), -1):
		var rv: Dictionary = revs[i]
		var s := int(rv.get("stars", 3))
		var c := UIKit.card(UIKit.S2 + 2)
		var box := UIKit.vbox(2)
		c.add_child(box)
		var head := UIKit.wrapl(UIKit.label("%s   %s   · %s" % ["★".repeat(s) + "☆".repeat(5 - s), str(rv.get("name", "")), tr("day %d") % int(rv.get("day", 0))],
			UIKit.T_CAPTION + 1, UIKit.GOLD if s >= 4 else (UIKit.RED if s <= 2 else UIKit.MUTED)))
		box.add_child(head)
		box.add_child(UIKit.wrapl(UIKit.label("“%s”" % tr(str(rv.get("text", ""))), UIKit.T_BODY - 1)))
		v.add_child(c)
	return _scroll_of(v)


# ---------------- News & weather ----------------
func _news() -> Control:
	var v := UIKit.vbox(UIKit.S2 + 2)
	var icons := {"sunny": "☀", "cloudy": "☁", "rain": "☂", "heat": "♨", "snow": "❄"}
	var today := Weather.today()
	var days := [today] + Weather.forecast(4)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", UIKit.S1)
	for i in days.size():
		var d: Dictionary = days[i]
		var c := UIKit.card(UIKit.S2)
		c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var col := UIKit.vbox(2)
		c.add_child(col)
		var dn := UIKit.label(tr("Today") if i == 0 else tr(str(Clock.DAYS[(Clock.weekday() + i) % 7])), UIKit.T_CAPTION - 1, UIKit.MUTED)
		dn.clip_text = true
		dn.tooltip_text = dn.text
		col.add_child(dn)
		col.add_child(UIKit.label(icons.get(d.get("kind", ""), "?"), 28))
		col.add_child(UIKit.label("%d°" % int(d.get("temp_c", 0)), UIKit.T_BODY - 1, UIKit.INK, true))
		c.tooltip_text = UIStrings.weather(str(d.get("kind", "")))
		h.add_child(c)
	v.add_child(h)
	v.add_child(UIKit.muted(tr("Hot days sell cold drinks and ice cream. Rain sells umbrellas and soup. Paydays (1st & 15th) bring bigger baskets.")))
	v.add_child(UIKit.heading(tr("Market news"), UIKit.T_LEAD))
	for n in Market.news():
		var c := UIKit.card(UIKit.S2 + 2)
		c.add_child(UIKit.wrapl(UIKit.label(tr(str(n)), UIKit.T_BODY - 1)))
		v.add_child(c)
	return _scroll_of(v)
