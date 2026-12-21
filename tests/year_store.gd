extends RefCounted
## A modest automated grocer. Buy one opening case per SKU, then use recent sales
## to target 1.5 days of stock. Clear expired units and mark down the front batch.

var _cfg: Dictionary
var _sales := {}
var _revenue := 0
var _profit := 0
var _customers := 0
var _days := 0
var _waste := 0
var _season_sales := [0, 0, 0, 0]


func run() -> bool:
	var start := Time.get_ticks_msec()
	Sim.new_game(42)
	_cfg = Sim.config.year_store
	Clock.paused = true
	Population.customer_due.connect(Population.resolve_virtual)
	Economy.day_report_ready.connect(_report)
	Economy.level_up.connect(func(level: int) -> void: print("LEVEL %d day=%d" % [level, Clock.day()]))
	Orders.delivery_arrived.connect(_receive)
	Clock.advance(Clock.opening_minute_of_day(1) - Clock.minutes)
	if not _order(true):
		return false
	for day: int in range(1, 57):
		_stock()
		Clock.advance((day - 1) * 1440 + Clock.closing_minute_of_day(day) - Clock.minutes)
		# One paid shift for checkout and restocking. Allow for extra cold fixtures
		# as chilled dairy and frozen ranges are introduced.
		Economy.cold_appliances = 1 + int(Economy.store_level >= 2) + int(Economy.store_level >= 5)
		if not Economy.spend(_cfg.daily_wages, "wages"):
			return false
		if not _order(false):
			return false
		Clock.advance(day * 1440 - 1 - Clock.minutes)
		if day < 56:
			Clock.sleep_until_morning()
	var elapsed := Time.get_ticks_msec() - start
	print("Season revenue (cents) | Spring %d | Summer %d | Autumn %d | Winter %d" % _season_sales)
	print("YEAR seed=42 days=%d customers=%d revenue=$%.2f profit=$%.2f cash=$%.2f waste=$%.2f stars=%.2f population=%d elapsed=%dms" % [
		_days, _customers, _revenue / 100.0, _profit / 100.0, Economy.cash_cents / 100.0,
		_waste / 100.0, Reputation.stars, Population.residents().size(), elapsed])
	# Reconcile both chart rollups with the independently accumulated reports.
	var totals := Sim.stats.summary()
	var weeks := Sim.stats.weekly()
	if Sim.stats.bankrupt or Sim.stats.daily().size() != 56 or weeks.size() != 8 \
			or totals.revenue != _revenue or totals.profit != _profit or totals.waste != _waste \
			or totals.customers != _customers or totals.cash_cents != Economy.cash_cents:
		printerr("Year totals disagree with daily reports")
		return false
	for metric: String in ["revenue", "profit", "customers", "waste"]:
		var sum := 0
		for week: Dictionary in weeks:
			sum += week[metric]
		if sum != totals[metric]:
			printerr("Weekly chart mismatch for ", metric)
			return false
	return _days == 56 and Economy.store_level >= 12 and _profit > 0 and elapsed < 60000


func _order(express: bool) -> bool:
	var lines: Array[Dictionary] = []
	for id: String in Catalog.all_ids():
		if not Orders.can_order(id):
			continue
		var p := Catalog.get_product(id)
		Inventory.register_slot(id, p.shelf_type, Vector3(0.65, 0.42, 0.50))
		var target: int = maxi(1, ceili(_sales.get(id, 1.0) * _cfg.stock_days))
		var need := target - Inventory.units_on_shelves(id) - Inventory.units_in_cases(id)
		if need > 0:
			lines.append({"product_id": id, "cases": ceili(float(need) / p.case_units)})
	if lines.is_empty():
		return true
	var order := Orders.place_order(lines, express)
	if not order.ok:
		printerr("Ordering failed on day %d: %s" % [Clock.day(), order.error])
	return order.ok


func _receive(_order_id: String, _ids: PackedStringArray) -> void:
	_stock()


func _stock() -> void:
	for id: String in Catalog.all_ids():
		Inventory.remove_expired(id)
	for key: String in Inventory.cases():
		var box := Inventory.get_case(key)
		Inventory.place_from_case(box.product_id, key, box.units.size())
		if Inventory.get_case(key).units.is_empty():
			Inventory.remove_case(key)
	for id: String in Catalog.all_ids():
		Inventory.remove_expired(id)
		var slot := Inventory.get_slot(id)
		if not slot.is_empty() and not slot.units.is_empty():
			var discount := 1.0
			if slot.units[0] - Clock.day() <= Sim.config.market.markdown_days:
				discount -= Sim.config.market.markdown
			Inventory.set_price(id, roundi(Market.reference_price(id) * discount))


func _report(report: Dictionary) -> void:
	_days += 1
	_revenue += report.revenue
	_profit += report.net_profit
	_customers += report.customers
	_waste += report.waste_cents
	_season_sales[Clock.season()] += report.revenue
	for id: String in _sales:
		_sales[id] *= 1.0 - _cfg.sales_smoothing
	for row: Dictionary in report.top_products:
		_sales[row.id] = _sales.get(row.id, 0.0) + _cfg.sales_smoothing * row.qty
	print("%02d %-26s %-6s customers=%3d revenue=$%7.2f profit=$%7.2f cash=$%8.2f stars=%.2f population=%d" % [
		report.day, Clock.format_date(), Weather.today().kind, report.customers, report.revenue / 100.0,
		report.net_profit / 100.0, report.cash_end / 100.0, Reputation.stars, Population.residents().size()])
