extends Node
## record_sale takes unit prices and credits the till. Count one customer per paid visit.

signal cash_changed(cash_cents: int, delta: int, reason: String)
signal day_report_ready(report: Dictionary)
signal level_up(level: int)
## One event per sale line, then one per paid basket (including pickups).
signal items_sold(product_id: String, qty: int)
signal customer_served()
signal stockout_recorded(product_id: String)

const Book := preload("res://scripts/sim/ledger.gd")

var cash_cents: int
var store_level: int
var xp: int
var cold_appliances: int
var _cfg: Dictionary
var _book: Book
var _opening_stars: float
var _week_profit: int
var _paid_days := {}


func _ready() -> void:
	Clock.day_ended.connect(_close_day)


func reset_new_game() -> void:
	_cfg = Sim.config.economy
	cash_cents = Sim.start_cash_cents
	cold_appliances = _cfg.starting_appliances
	store_level = 1
	xp = 0
	_week_profit = 0
	_paid_days.clear()
	_book = Book.new(cash_cents)
	_opening_stars = Sim.config.feedback.start_stars


func earn(cents: int, reason: String) -> void:
	if cents < 0:
		return
	_book.other_income += cents
	_credit(cents, reason)


func _credit(cents: int, reason: String) -> void:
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


## Call before putting a cashier on shift, both on hire and at each day start.
## A dismissal never reverses a worked shift, and rehiring that day is free.
func pay_cashier(wage_cents: int, lane: int = 0) -> bool:
	if lane < 0 or lane >= Sim.expansion.checkout_lanes():
		return false
	return pay_staff("cashier" if lane == 0 else "cashier_2", wage_cents)


func pay_staff(role: String, wage_cents: int) -> bool:
	if role not in ["cashier", "cashier_2", "stocker", "cleaner", "guard"] or wage_cents <= 0:
		return false
	if _paid_days.get(role, 0) == Clock.day():
		return true
	if not can_afford(wage_cents):
		return false
	_paid_days[role] = Clock.day()
	_charge(wage_cents, "wages")
	return true


## These rebates settle after payment on both the staffed and player tills.
func pay_rebate(cents: int) -> void:
	if cents > 0:
		_charge(cents, "loyalty")


func pay_contract_penalty(cents: int) -> void:
	if cents > 0:
		_charge(cents, "contract_penalty")


## The report UI translates these expense keys after capitalizing them.
func expense_labels() -> Dictionary:
	return {"loyalty": tr("Loyalty"), "contract_penalty": tr("Contract Penalty")}


func pay_interest(cents: int) -> void:
	if cents > 0:
		_charge(cents, "interest")


func _charge(cents: int, reason: String) -> void:
	cash_cents -= cents
	_book.expense(reason, cents)
	cash_changed.emit(cash_cents, -cents, reason)


func record_sale(product_id: String, qty: int, price_cents: int, cost_cents: int) -> void:
	if qty <= 0 or price_cents < 0 or cost_cents < 0:
		return
	_book.sale(product_id, qty, price_cents, cost_cents)
	_credit(qty * price_cents, "sales")
	items_sold.emit(product_id, qty)


## Negative errors are made good immediately, so short change is never spendable.
## Extra change already left the drawer, even if it took cash below the credit limit.
func record_change_error(change_error: int) -> void:
	if change_error < 0:
		_book.change_refunded -= change_error
	elif change_error > 0:
		_book.change_overpaid += change_error
		cash_cents -= change_error
		cash_changed.emit(cash_cents, -change_error, "till_shortage")


func record_customer() -> void:
	_book.customers += 1
	customer_served.emit()


## Save and report keys stay stable across locale changes.
func loss_label(reason: String) -> String:
	match reason:
		"stockout": return tr("Out of stock")
		"expired": return tr("Expired")
		"budget": return tr("Over budget")
		"freshness": return tr("Too close to expiry")
		"price": return tr("Price too high")
		"queue": return tr("Long checkout line")
		"denied": return tr("Store full")
		_: return tr("Other")


func record_pick(at_market: bool, refused: bool) -> void:
	_book.metrics.pick(at_market, refused)


## Preserve the four historical event counters separately from people and units.
func record_lost_sale(product_id: String, reason: String, visit_id: String = "", qty: int = 1) -> void:
	if qty <= 0 or reason not in Book.Metrics.REASONS:
		return
	if reason == "denied" and (visit_id.is_empty() or not product_id.is_empty()):
		return
	if (product_id.is_empty() and reason not in ["queue", "denied"]) or (
			not product_id.is_empty() and Catalog.get_product(product_id).is_empty()):
		return
	var summary := reason
	if reason in ["budget", "freshness"]:
		summary = "price"
	elif reason == "denied":
		summary = "queue"
	_book.lost[summary] += 1
	_book.metrics.record(visit_id, product_id, reason, qty)
	if reason == "stockout":
		stockout_recorded.emit(product_id)


## Unfilled units today, excluding price refusals and other losses.
func stockout_units(product_id: String) -> int:
	return _book.metrics.losses.by_product.get(product_id, {}).get("stockout", 0)


@warning_ignore("unused_parameter")
func record_waste(product_id: String, qty: int, cost_cents: int) -> void:
	if qty > 0 and cost_cents >= 0:
		_book.waste += qty * cost_cents


func today() -> Dictionary:
	return _book.report(Clock.day(), cash_cents, Reputation.stars - _opening_stars)


func _close_day(day: int) -> void:
	# Mandatory bills can overdraw the account. Only discretionary spending is capped.
	Sim.bank.charge_interest(day)
	Sim.trade.close_day(day)
	_charge(roundi(_cfg.rent * Sim.bill_multiplier()), "rent")
	var power: float = Sim.events.get(Weather.today().kind, {}).get("fridge_power", 1.0)
	_charge(int(_cfg.utilities) + roundi(cold_appliances * _cfg.cold_appliance * power), "utilities")
	_week_profit += _book.profit()
	if day % 7 == 0:
		_charge(roundi(maxi(0, _week_profit) * _cfg.tax_rate), "tax")
		_week_profit = 0
	var report := today()
	_book = Book.new(cash_cents)
	_opening_stars = Reputation.stars
	day_report_ready.emit(report)


func to_save() -> Dictionary:
	return {"cash": cash_cents, "level": store_level, "xp": xp, "cold": cold_appliances,
		"week": _week_profit, "opening": _opening_stars, "ledger": today(),
		"cashier_paid_day": _paid_days.get("cashier", 0), "paid_days": _paid_days.duplicate()}


func from_save(d: Dictionary) -> void:
	cash_cents = d.cash
	store_level = d.level
	xp = d.xp
	cold_appliances = d.cold
	_week_profit = d.week
	_opening_stars = d.opening
	_book.restore(d.ledger)
	# Before shift IDs, the scene charged a single cashier through spend() at 06:00.
	_paid_days = d.get("paid_days", {}).duplicate()
	var cashier_day: int = d.get("cashier_paid_day", Clock.day() if _book.expenses.wages > 0 else 0)
	if cashier_day > 0:
		_paid_days["cashier"] = cashier_day
