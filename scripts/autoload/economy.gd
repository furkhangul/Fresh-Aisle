extends Node
## record_sale takes unit prices and credits the till. Count one customer per paid visit.

signal cash_changed(cash_cents: int, delta: int, reason: String)
signal day_report_ready(report: Dictionary)
signal level_up(level: int)

const Book := preload("res://scripts/sim/ledger.gd")

var cash_cents: int
var store_level: int
var xp: int
var cold_appliances: int
var _cfg: Dictionary
var _book: Book
var _opening_stars: float
var _week_profit: int


func _ready() -> void:
	Clock.day_ended.connect(_close_day)


func reset_new_game() -> void:
	_cfg = Sim.config.economy
	cash_cents = _cfg.start_cash
	cold_appliances = _cfg.starting_appliances
	store_level = 1
	xp = 0
	_week_profit = 0
	_book = Book.new()
	_opening_stars = Sim.config.feedback.start_stars


func earn(cents: int, reason: String) -> void:
	if cents < 0:
		return
	cash_cents += cents
	if reason == "sales":
		xp += cents
		while store_level < _cfg.level_revenue.size() and xp >= _cfg.level_revenue[store_level]:
			store_level += 1
			level_up.emit(store_level)
	cash_changed.emit(cash_cents, cents, reason)


func can_afford(cents: int) -> bool:
	return cents >= 0 and cash_cents - cents >= -_cfg.credit_limit


func spend(cents: int, reason: String) -> bool:
	if not can_afford(cents):
		return false
	_charge(cents, reason)
	return true


func _charge(cents: int, reason: String) -> void:
	cash_cents -= cents
	_book.expense(reason, cents)
	cash_changed.emit(cash_cents, -cents, reason)


func record_sale(product_id: String, qty: int, price_cents: int, cost_cents: int) -> void:
	if qty <= 0 or price_cents < 0 or cost_cents < 0:
		return
	_book.sale(product_id, qty, price_cents, cost_cents)
	earn(qty * price_cents, "sales")


func record_customer() -> void:
	_book.customers += 1


@warning_ignore("unused_parameter")
func record_lost_sale(product_id: String, reason: String) -> void:
	if _book.lost.has(reason):
		_book.lost[reason] += 1


@warning_ignore("unused_parameter")
func record_waste(product_id: String, qty: int, cost_cents: int) -> void:
	if qty > 0 and cost_cents >= 0:
		_book.waste += qty * cost_cents


func today() -> Dictionary:
	return _book.report(Clock.day(), cash_cents, Reputation.stars - _opening_stars)


func _close_day(day: int) -> void:
	# Mandatory bills can overdraw the account. Only discretionary spending is capped.
	_charge(_cfg.rent, "rent")
	var power: float = Sim.events.get(Weather.today().kind, {}).get("fridge_power", 1.0)
	_charge(int(_cfg.utilities) + roundi(cold_appliances * _cfg.cold_appliance * power), "utilities")
	_week_profit += _book.profit()
	if day % 7 == 0:
		_charge(roundi(maxi(0, _week_profit) * _cfg.tax_rate), "tax")
		_week_profit = 0
	var report := today()
	_book = Book.new()
	_opening_stars = Reputation.stars
	day_report_ready.emit(report)


func to_save() -> Dictionary:
	return {"cash": cash_cents, "level": store_level, "xp": xp, "cold": cold_appliances,
		"week": _week_profit, "opening": _opening_stars, "ledger": today()}


func from_save(d: Dictionary) -> void:
	cash_cents = d.cash
	store_level = d.level
	xp = d.xp
	cold_appliances = d.cold
	_week_profit = d.week
	_opening_stars = d.opening
	_book.restore(d.ledger)
