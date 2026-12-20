class_name Ledger
extends RefCounted
## Accrual ledger. Purchases move cash into inventory, expensed at sale or disposal.

const Metrics := preload("res://scripts/sim/loss_metrics.gd")
var metrics := Metrics.new()
var revenue: int = 0
var cogs: int = 0
var waste: int = 0
var customers: int = 0
var items: int = 0
var cash_start: int
var other_income: int = 0
var change_refunded: int = 0
var change_overpaid: int = 0
var expenses := {"rent": 0, "utilities": 0, "wages": 0, "delivery": 0, "stock": 0, "tax": 0}
var lost := {"stockout": 0, "price": 0, "queue": 0, "expired": 0}
var products := {}


func _init(opening_cash: int = 0) -> void:
	cash_start = opening_cash


func sale(id: String, qty: int, price: int, cost: int) -> void:
	revenue += price * qty
	cogs += cost * qty
	items += qty
	if not products.has(id):
		products[id] = {"id": id, "qty": 0, "revenue": 0}
	products[id].qty += qty
	products[id].revenue += price * qty


func expense(reason: String, cents: int) -> void:
	expenses[reason] = expenses.get(reason, 0) + cents


func profit() -> int:
	var net := revenue - cogs - waste
	for reason: String in expenses:
		if reason not in ["stock", "loan_repayment"]:
			net -= expenses[reason]
	return net


func report(day: int, cash: int, delta: float) -> Dictionary:
	var top: Array = products.values().duplicate(true)
	top.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.qty > b.qty if a.qty != b.qty else a.id < b.id)
	return {
		"day": day, "revenue": revenue, "cogs": cogs, "gross_profit": revenue - cogs,
		"expenses": expenses.duplicate(), "net_profit": profit(), "customers": customers,
		"losses": metrics.losses.duplicate(true), "picks": metrics.picks.duplicate(),
		"items_sold": items, "lost_sales": lost.duplicate(), "waste_cents": waste,
		"top_products": top, "reputation_delta": delta, "cash_end": cash,
		"cash_start": cash_start, "other_income": other_income,
		"change_refunded": change_refunded, "change_overpaid": change_overpaid
	}


func restore(report_data: Dictionary) -> void:
	revenue = report_data.revenue
	cogs = report_data.cogs
	items = report_data.items_sold
	waste = report_data.waste_cents
	customers = report_data.customers
	expenses = report_data.expenses.duplicate()
	other_income = report_data.get("other_income", 0)
	change_refunded = report_data.get("change_refunded", 0)
	change_overpaid = report_data.get("change_overpaid", 0)
	if report_data.has("cash_start"):
		cash_start = report_data.cash_start
	else:
		# Legacy reports only kept ending cash and the day's purchases/bills.
		cash_start = report_data.cash_end - revenue
		for amount: int in expenses.values():
			cash_start += amount
	lost = report_data.lost_sales.duplicate()
	metrics = Metrics.new()
	if report_data.has("losses"):
		metrics.losses = report_data.losses.duplicate(true)
	if report_data.has("picks"):
		metrics.picks = report_data.picks.duplicate()
	products.clear()
	for row: Dictionary in report_data.top_products:
		products[row.id] = row.duplicate()
