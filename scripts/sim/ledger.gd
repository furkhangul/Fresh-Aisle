class_name Ledger
extends RefCounted
## Accrual ledger. Purchases move cash into inventory, expensed at sale or disposal.

var revenue: int = 0
var cogs: int = 0
var waste: int = 0
var customers: int = 0
var items: int = 0
var expenses := {"rent": 0, "utilities": 0, "wages": 0, "delivery": 0, "stock": 0, "tax": 0}
var lost := {"stockout": 0, "price": 0, "queue": 0, "expired": 0}
var products := {}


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
		if reason != "stock":
			net -= expenses[reason]
	return net


func report(day: int, cash: int, delta: float) -> Dictionary:
	var top: Array = products.values().duplicate(true)
	top.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.qty > b.qty if a.qty != b.qty else a.id < b.id)
	return {
		"day": day, "revenue": revenue, "cogs": cogs, "gross_profit": revenue - cogs,
		"expenses": expenses.duplicate(), "net_profit": profit(), "customers": customers,
		"items_sold": items, "lost_sales": lost.duplicate(), "waste_cents": waste,
		"top_products": top, "reputation_delta": delta, "cash_end": cash
	}


func restore(report_data: Dictionary) -> void:
	revenue = report_data.revenue
	cogs = report_data.cogs
	items = report_data.items_sold
	waste = report_data.waste_cents
	customers = report_data.customers
	expenses = report_data.expenses.duplicate()
	lost = report_data.lost_sales.duplicate()
	products.clear()
	for row: Dictionary in report_data.top_products:
		products[row.id] = row.duplicate()
