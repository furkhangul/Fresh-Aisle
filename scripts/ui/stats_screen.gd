class_name StatsScreen
extends RefCounted
## Statistics window: daily and weekly charts (revenue and profit, customers, satisfaction, waste)
## and a best-sellers bar chart, drawn by UIChart from the Stats autoload series.


static func _chart_card(title: String, chart: UIChart, note := "") -> PanelContainer:
	var c := UIKit.card(UIKit.S3)
	c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var v := UIKit.vbox(UIKit.S1 + 2)
	c.add_child(v)
	v.add_child(UIKit.heading(title, UIKit.T_BODY))
	if note != "":
		v.add_child(UIKit.muted(note))
	chart.custom_minimum_size = Vector2(300, 170)
	v.add_child(chart)
	return c


## Small legend: marker shape + colour + name, so it reads without colour.
static func _legend(items: Array) -> HBoxContainer:
	var h := UIKit.hbox(UIKit.S3)
	for i in items.size():
		var sw := Control.new()
		sw.custom_minimum_size = Vector2(16, 16)
		var col: Color = UIKit.series_color(i)
		sw.draw.connect(func() -> void: UIChart.draw_marker(sw, Vector2(8, 8), i, col, 5.0))
		h.add_child(sw)
		h.add_child(UIKit.label(str(items[i]), UIKit.T_CAPTION, UIKit.MUTED))
	return h


static func open(ui: UIRoot, sample := false) -> void:
	var w := UIKit.window(TranslationServer.translate("Statistics"), Vector2(1000, 0), func() -> void: ui.pop())
	var body: VBoxContainer = w["body"]
	var weekly := [false]
	var holder := UIKit.vbox(UIKit.S3)
	var rebuild := func() -> void: pass
	rebuild = func() -> void:
		UIKit.clear(holder)
		var rows: Array = UIV4.weekly(12) if weekly[0] else UIV4.daily(14)
		if rows.is_empty() and sample:
			rows = UIV4.sample_days(14)
		_fill(holder, rows, weekly[0])
	var toggle := UIKit.hbox(UIKit.S2)
	var g := ButtonGroup.new()
	for opt: Array in [[TranslationServer.translate("Daily"), false], [TranslationServer.translate("Weekly"), true]]:
		var b := NewGameScreen.choice(str(opt[0]), g, func() -> void:
			weekly[0] = opt[1]
			rebuild.call(), not bool(opt[1]))
		b.custom_minimum_size = Vector2(130, 40)
		b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		toggle.add_child(b)
	body.add_child(toggle)
	body.add_child(UIKit.scroll(holder, mini(600, int(UIKit.view_size().y) - 230)))
	rebuild.call()
	ui.push(w["root"], true, func() -> void: open(ui, sample))


static func _fill(into: VBoxContainer, rows: Array, weekly: bool) -> void:
	if rows.is_empty():
		into.add_child(UIKit.muted(TranslationServer.translate("Nothing to chart yet. Close your first day and the numbers appear here.")))
		return
	var labels := PackedStringArray()
	var rev: Array = []
	var prof: Array = []
	var cust: Array = []
	var sat: Array = []
	var waste: Array = []
	var tot_rev := 0
	var tot_prof := 0
	var tot_cust := 0
	var sat_sum := 0.0
	var sellers := {}
	for r: Dictionary in rows:
		labels.append(str(int(r.get("week", 0))) if weekly else str(int(r.get("day", 0))))
		rev.append(int(r.get("revenue", 0)))
		prof.append(int(r.get("profit", 0)))
		cust.append(int(r.get("customers", 0)))
		sat.append(float(r.get("satisfaction", 0.0)))
		waste.append(int(r.get("waste", 0)))
		tot_rev += int(r.get("revenue", 0))
		tot_prof += int(r.get("profit", 0))
		tot_cust += int(r.get("customers", 0))
		sat_sum += float(r.get("satisfaction", 0.0))
		for t: Dictionary in r.get("top_sellers", []):
			sellers[str(t.get("id", ""))] = int(sellers.get(str(t.get("id", "")), 0)) + int(t.get("qty", 0))
	var tiles := UIKit.hbox(UIKit.S2)
	tiles.add_child(UIKit.stat(TranslationServer.translate("Revenue"), Money.fmt(tot_rev)))
	tiles.add_child(UIKit.stat(TranslationServer.translate("Profit"), UIKit.signed(tot_prof), UIKit.good() if tot_prof >= 0 else UIKit.bad()))
	tiles.add_child(UIKit.stat(TranslationServer.translate("Customers served"), str(tot_cust)))
	tiles.add_child(UIKit.stat(TranslationServer.translate("Satisfaction"), "%d%%" % roundi(sat_sum / float(rows.size()) * 100.0)))
	into.add_child(tiles)
	var per := TranslationServer.translate("Week") if weekly else TranslationServer.translate("Day")
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", UIKit.S3)
	grid.add_theme_constant_override("v_separation", UIKit.S3)
	grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	into.add_child(grid)
	var n_rev := TranslationServer.translate("Revenue")
	var n_prof := TranslationServer.translate("Profit")
	var c1 := UIChart.new().setup(UIChart.Kind.LINE, [
		{"name": n_rev, "values": rev, "color": UIKit.series_color(0)},
		{"name": n_prof, "values": prof, "color": UIKit.series_color(1)}], labels, true)
	var card1 := _chart_card("%s · %s" % [TranslationServer.translate("Revenue & profit"), per], c1)
	(card1.get_child(0) as VBoxContainer).add_child(_legend([n_rev, n_prof]))
	grid.add_child(card1)
	grid.add_child(_chart_card("%s · %s" % [TranslationServer.translate("Customers served"), per],
		UIChart.new().setup(UIChart.Kind.BARS, [{"name": TranslationServer.translate("Customers served"), "values": cust, "color": UIKit.series_color(0)}], labels)))
	grid.add_child(_chart_card("%s · %s" % [TranslationServer.translate("Satisfaction"), per],
		UIChart.new().setup(UIChart.Kind.LINE, [{"name": TranslationServer.translate("Satisfaction"), "values": sat, "color": UIKit.series_color(2)}], labels, false, true)))
	grid.add_child(_chart_card("%s · %s" % [TranslationServer.translate("Expired & wasted stock"), per],
		UIChart.new().setup(UIChart.Kind.BARS, [{"name": TranslationServer.translate("Expired & wasted stock"), "values": waste, "color": UIKit.bad()}], labels, true)))
	# best sellers
	var ids: Array = sellers.keys()
	ids.sort_custom(func(a: Variant, b: Variant) -> bool: return int(sellers[a]) > int(sellers[b]))
	var names := PackedStringArray()
	var qtys: Array = []
	for i in mini(6, ids.size()):
		var pid := str(ids[i])
		names.append(TranslationServer.translate(str(Catalog.get_product(pid).get("name", pid))))
		qtys.append(int(sellers[pid]))
	var hb := UIChart.new().setup(UIChart.Kind.HBARS, [{"name": "", "values": qtys, "color": UIKit.series_color(3)}], names)
	hb.custom_minimum_size = Vector2(300, maxi(60, 30 * qtys.size() + 8))
	var tcard := _chart_card(TranslationServer.translate("Best sellers"), hb)
	into.add_child(tcard)
