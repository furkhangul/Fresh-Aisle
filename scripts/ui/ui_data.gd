class_name UIData
extends RefCounted
## Adapter between the UI and the optional v0.2 systems (Staff, Promotions, Loan, Achievements,
## Expansion). Each accessor returns empty data when the system is not in the project, so the
## UI never breaks. The only place that knows those autoload APIs.


static func sys(name: String) -> Node:
	var tree := Engine.get_main_loop() as SceneTree
	return tree.root.get_node_or_null("/root/" + name) if tree else null


static func has(name: String) -> bool:
	return sys(name) != null


## Calls a method on an optional autoload; returns `def` when the autoload or method is missing.
static func call_sys(name: String, method: String, args: Array = [], def: Variant = null) -> Variant:
	var n := sys(name)
	if n == null or not n.has_method(method):
		return def
	return n.callv(method, args)


## [{name, on}] for the HUD staff chips. Cashier comes from the checkout, the rest from Staff.
static func staff_status(tree: SceneTree) -> Array:
	var out: Array = []
	var co: CheckoutCounter = tree.get_first_node_in_group("checkouts")
	if co:
		out.append({"name": "Cashier", "on": co.cashier != null})
	return out + _extra_staff_status()


static func _extra_staff_status() -> Array:
	return []


## "" or the text of the running promotion banner.
static func promo_banner() -> String:
	return ""


## "" or a reminder like "Loan due: $500".
static func loan_reminder() -> String:
	return ""


## Hireable roles besides the cashier: [{id, name, desc, wage (cents/day), hired}].
static func staff_roles() -> Array:
	return []


## "" on success, otherwise a player-readable reason.
static func hire_staff(_id: String) -> String:
	return ""


static func fire_staff(_id: String) -> void:
	pass


## Store extension stages: [{id, name, desc, price, min_level, bought, can_buy}].
static func expansion_stages() -> Array:
	return []


## "" on success, otherwise a player-readable reason.
static func buy_expansion(_id: String) -> String:
	return ""
