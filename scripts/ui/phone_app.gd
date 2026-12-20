class_name PhoneApp
extends Control
## The manager's phone: today's numbers, stock levels and prices, reviews, forecast, sleep.

var ui: UIRoot
var start_tab := 0
var _tabs: TabContainer


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var w := UIKit.window("Phone", Vector2(900, 640), func() -> void: ui.pop(self))
	add_child(w["root"])
	var body: VBoxContainer = w["body"]
	_tabs = TabContainer.new()
	_tabs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_tabs.custom_minimum_size = Vector2(860, 520)
	body.add_child(_tabs)
	_tabs.add_child(_today())
	_tabs.add_child(_stock())
	_tabs.add_child(_reviews())
	_tabs.add_child(_forecast())
	_tabs.current_tab = clampi(start_tab, 0, _tabs.get_tab_count() - 1)


func _page(title: String) -> VBoxContainer:
	var v := UIKit.vbox(8)
	v.name = title
	return v


func _today() -> Control:
	var v := _page("Today")
	var r := Economy.today()
	v.add_child(UIKit.label(Clock.format_date() + "   " + Clock.format_time(), 20, UIKit.GREEN_D, true))
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 30)
	for kv: Array in [["Revenue", Money.fmt(int(r.get("revenue", 0)))], ["Customers", str(r.get("customers", 0))],
			["Items sold", str(r.get("items_sold", 0))], ["Gross profit", Money.fmt(int(r.get("gross_profit", 0)))],
			["Cash", Money.fmt(Economy.cash_cents)], ["Store level", str(Economy.store_level)],
			["In store now", str(Population.in_store)], ["Reputation", "%.2f ★" % Reputation.stars]]:
		grid.add_child(UIKit.label(kv[0], 16, UIKit.MUTED))
		grid.add_child(UIKit.label(kv[1], 18, UIKit.INK, true))
	v.add_child(grid)
	var lp := Objectives.level_progress()
	var lvl := UIKit.hbox(12)
	var bar := ProgressBar.new()
	bar.show_percentage = false
	bar.max_value = 1.0
	bar.step = 0.001
	bar.value = float(lp["frac"])
	bar.custom_minimum_size = Vector2(220, 14)
	bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0.86, 0.85, 0.8)
	bg.set_corner_radius_all(7)
	var fg := StyleBoxFlat.new()
	fg.bg_color = UIKit.GOLD
	fg.set_corner_radius_all(7)
	bar.add_theme_stylebox_override("background", bg)
	bar.add_theme_stylebox_override("fill", fg)
	lvl.add_child(bar)
	lvl.add_child(UIKit.label(Objectives.level_text(), 17, UIKit.GREEN_D, true))
	v.add_child(lvl)
	var lost: Dictionary = r.get("lost_sales", {})
	if int(lost.get("stockout", 0)) > 0:
		v.add_child(UIKit.label("⚠ %d sales lost to empty shelves today." % int(lost.stockout), 17, UIKit.RED))
	if int(lost.get("price", 0)) > 0:
		v.add_child(UIKit.label("⚠ %d item%s put back because of the price." % [int(lost.price), "" if int(lost.price) == 1 else "s"], 17, UIKit.RED))
	var co: CheckoutCounter = ui.get_tree().get_first_node_in_group("checkouts")
	if co:
		var staff := UIKit.hbox(12)
		if co.cashier:
			staff.add_child(UIKit.label("Cashier on shift · %s / day" % Money.fmt(CheckoutCounter.CASHIER_WAGE), 17, UIKit.GREEN_D))
			staff.add_child(UIKit.button("Let them go", func() -> void:
				co.set_cashier(false)
				ui.pop(self)
				ui.hud.toast("You're on the till again.", UIKit.GOLD)))
		else:
			staff.add_child(UIKit.label("Stuck at the till? A cashier costs %s per day." % Money.fmt(CheckoutCounter.CASHIER_WAGE), 17))
			staff.add_child(UIKit.button("Hire a cashier", func() -> void:
				# Today's wage is paid up front (once per day); later days are paid each morning.
				if not Economy.pay_cashier(CheckoutCounter.CASHIER_WAGE):
					ui.hud.toast("Not enough cash to pay a cashier today (%s)." % Money.fmt(CheckoutCounter.CASHIER_WAGE), UIKit.RED, 4.0)
					return
				if co.till_active:
					co.exit_till()
				co.set_cashier(true)
				ui.pop(self)
				ui.hud.toast("Your new cashier starts right away. Today's wage is paid; after that, wages are paid each morning.", UIKit.GREEN)))
		v.add_child(staff)
	v.add_child(UIKit.spacer())
	var can_sleep := Clock.can_sleep()
	var sl := UIKit.button("Lock up and sleep until morning  ☾", _sleep)
	sl.custom_minimum_size.y = 50
	sl.disabled = not can_sleep
	v.add_child(sl)
	if not can_sleep:
		v.add_child(UIKit.label("You can sleep after closing time once every customer has left.", 15, UIKit.MUTED))
	return v


func _sleep() -> void:
	ui.pop(self)
	var fade := ColorRect.new()
	fade.color = Color(0, 0, 0, 0)
	fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	ui.add_child(fade)
	var tw := fade.create_tween()
	tw.tween_property(fade, "color:a", 1.0, 0.8)
	tw.tween_callback(func() -> void:
		if Sfx.inst:
			Sfx.inst.stop_radio()
		if not Clock.try_sleep_until_morning():
			ui.hud.toast("You can't sleep yet: wait until closing time and until every customer has left.", UIKit.GOLD, 4.0))
	tw.tween_interval(0.6)
	tw.tween_property(fade, "color:a", 0.0, 1.0)
	tw.tween_callback(fade.queue_free)


func _stock() -> Control:
	var v := _page("Stock & prices")
	var can_dispose := Inventory.has_method("dispose_expired")
	var all_expired := 0
	for id in Catalog.all_ids():
		all_expired += _expired(id)
	var top := UIKit.hbox(12)
	var tip := UIKit.label("Click a price to change it. Red = running low on the shelf.", 15, UIKit.MUTED)
	tip.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(tip)
	if can_dispose and all_expired > 0:
		top.add_child(UIKit.button("Throw out all expired (%d)" % all_expired, func() -> void:
			_dispose(PackedStringArray(Catalog.all_ids()))))
	v.add_child(top)
	var list := UIKit.vbox(3)
	var head := UIKit.hbox(10)
	for t: Array in [["Product", 250], ["Shelf", 60], ["Back", 60], ["Cost", 80], ["Market", 80], ["Your price", 110], ["Expired", 110]]:
		var l := UIKit.label(t[0], 15, UIKit.MUTED)
		l.custom_minimum_size.x = t[1]
		head.add_child(l)
	list.add_child(head)
	var ids := Array(Catalog.all_ids())
	ids = ids.filter(func(id: String) -> bool: return Catalog.is_unlocked(id))
	ids.sort_custom(func(a: String, b: String) -> bool:
		return Inventory.units_on_shelves(a) + Inventory.units_in_cases(a) > Inventory.units_on_shelves(b) + Inventory.units_in_cases(b))
	for id: String in ids:
		var shelf := Inventory.units_on_shelves(id)
		var back := Inventory.units_in_cases(id)
		var r := UIKit.hbox(10)
		var n := UIKit.label(str(Catalog.get_product(id).get("name", id)), 16, UIKit.INK if shelf + back > 0 else UIKit.MUTED)
		n.custom_minimum_size.x = 250
		n.clip_text = true
		r.add_child(n)
		var sl := UIKit.label(str(shelf), 16, UIKit.RED if shelf < 4 and back > 0 else UIKit.INK)
		sl.custom_minimum_size.x = 60
		r.add_child(sl)
		for t: Array in [[str(back), 60], [Money.fmt(Market.unit_cost(id)), 80], [Money.fmt(Market.reference_price(id)), 80]]:
			var c := UIKit.label(t[0], 16)
			c.custom_minimum_size.x = t[1]
			r.add_child(c)
		r.add_child(UIKit.button(Money.fmt(Inventory.get_price(id)), func() -> void:
			ui.pop(self)
			ui.open_price_editor(id), 110))
		var ex := _expired(id)
		if ex > 0 and can_dispose:
			r.add_child(UIKit.button("Bin %d" % ex, func() -> void: _dispose(PackedStringArray([id])), 110))
		elif ex > 0:
			r.add_child(UIKit.label("%d expired" % ex, 15, UIKit.RED))
		list.add_child(r)
	v.add_child(UIKit.scroll(list, 440))
	return v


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
	ui.pop(self)
	if n > 0:
		Sfx.play("box_flatten", Vector3.INF, -8.0, 0.0)
		ui.hud.toast("Threw out %d expired item%s." % [n, "" if n == 1 else "s"], UIKit.GOLD, 3.0)
	ui.open_phone(1)


func _reviews() -> Control:
	var v := _page("Reviews")
	var revs := Reputation.reviews()
	v.add_child(UIKit.label("%.2f ★ from your neighbourhood" % Reputation.stars, 20, UIKit.GREEN_D, true))
	var list := UIKit.vbox(10)
	if revs.is_empty():
		list.add_child(UIKit.label("No reviews yet. Serve some customers!", 16, UIKit.MUTED))
	for i in range(revs.size() - 1, maxi(-1, revs.size() - 40), -1):
		var rv: Dictionary = revs[i]
		var s := int(rv.get("stars", 3))
		var box := UIKit.vbox(2)
		box.add_child(UIKit.label("%s   %s   · day %d" % ["★".repeat(s) + "☆".repeat(5 - s), str(rv.get("name", "")), int(rv.get("day", 0))], 16, UIKit.GOLD if s >= 4 else (UIKit.RED if s <= 2 else UIKit.MUTED)))
		var t := UIKit.label("“%s”" % str(rv.get("text", "")), 16)
		t.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		t.custom_minimum_size.x = 780
		box.add_child(t)
		list.add_child(box)
	v.add_child(UIKit.scroll(list, 440))
	return v


func _forecast() -> Control:
	var v := _page("Weather & news")
	var h := UIKit.hbox(16)
	var icons := {"sunny": "☀", "cloudy": "☁", "rain": "☂", "heat": "🔥", "snow": "❄"}
	var today := Weather.today()
	var days := [today] + Weather.forecast(4)
	for i in days.size():
		var d: Dictionary = days[i]
		var c := UIKit.vbox(2)
		c.add_child(UIKit.label("Today" if i == 0 else Clock.DAYS[(Clock.weekday() + i) % 7], 16, UIKit.MUTED))
		c.add_child(UIKit.label(icons.get(d.get("kind", ""), "?"), 40))
		c.add_child(UIKit.label("%s %d°C" % [str(d.get("kind", "")).capitalize(), int(d.get("temp_c", 0))], 16))
		h.add_child(c)
	v.add_child(h)
	var tip := UIKit.label("Hot days sell cold drinks and ice cream. Rain sells umbrellas and soup. Paydays (1st & 15th) bring bigger baskets.", 16, UIKit.MUTED)
	tip.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	v.add_child(tip)
	v.add_child(UIKit.label("Market news", 20, UIKit.GREEN_D, true))
	for n in Market.news():
		v.add_child(UIKit.label("• " + n, 16))
	return v
