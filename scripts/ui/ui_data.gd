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


const ROLES := ["stocker", "cleaner", "guard"]


static func role_name(role: String) -> String:
	return {"stocker": "Stocker", "cleaner": "Cleaner", "guard": "Security guard"}.get(role, role.capitalize())


static func role_desc(role: String) -> String:
	return {"stocker": "Fills shelves from the back-room cases.", "cleaner": "Cleans up spills before anyone slips.",
		"guard": "Stops shoplifters."}.get(role, "")


## [{name, on}] for the HUD staff chips. Cashier comes from the checkout, the rest from Staff.
static func staff_status(tree: SceneTree) -> Array:
	var out: Array = []
	var co: CheckoutCounter = tree.get_first_node_in_group("checkouts")
	if co:
		out.append({"name": "Cashier", "on": co.cashier != null})
	if has("Staff"):
		for r: String in ROLES:
			out.append({"name": role_name(r), "on": bool(call_sys("Staff", "is_hired", [r], false))})
	return out


## "" or the text of the running promotion banner.
static func promo_banner() -> String:
	var a: Dictionary = call_sys("Promotions", "active", [], {})
	if a.is_empty():
		return ""
	var best := 0
	for k: String in a:
		best = maxi(best, int(a[k]))
	var days := int(call_sys("Promotions", "days_left", [], 0))
	return TranslationServer.translate("Weekly flyer: up to %d%% off · %d days left") % [best, days]


## "" or a reminder like "Loan: $500.00 owed".
static func loan_reminder() -> String:
	var owed := int(sys("Loan").get("principal")) if has("Loan") else 0
	if owed <= 0:
		return ""
	var interest := int(call_sys("Loan", "daily_interest", [], 0))
	return TranslationServer.translate("Loan: %s owed · %s interest per day") % [Money.fmt(owed), Money.fmt(interest)]


## Hireable roles besides the cashier: [{id, name, desc, wage (cents/day), hired}].
static func staff_roles() -> Array:
	var out: Array = []
	if not has("Staff"):
		return out
	for r: String in ROLES:
		out.append({"id": r, "name": role_name(r), "desc": role_desc(r), "wage": int(call_sys("Staff", "wage", [r], 0)),
			"hired": bool(call_sys("Staff", "is_hired", [r], false))})
	return out


## "" on success, otherwise a player-readable reason.
static func hire_staff(id: String) -> String:
	if bool(call_sys("Staff", "hire", [id], false)):
		return ""
	return TranslationServer.translate("Not enough cash to pay the first day's wage (%s).") % Money.fmt(int(call_sys("Staff", "wage", [id], 0)))


static func fire_staff(id: String) -> void:
	call_sys("Staff", "dismiss", [id])


## Store extension stages: [{id, name, desc, price, min_level, bought, can_buy}].
static func expansion_stages() -> Array:
	var out: Array = []
	var rows: Array = call_sys("Expansion", "stages", [], [])
	var cur := int(sys("Expansion").get("stage")) if has("Expansion") else 0
	for r: Dictionary in rows:
		var n := int(r.get("stage", 0))
		var slots := 0
		var sl: Variant = r.get("slots", 0)
		if sl is Dictionary:
			for k: String in sl:
				slots += int(sl[k])
		else:
			slots = int(sl)
		var parts := PackedStringArray()
		if int(r.get("width_m", 0)) > 0:
			parts.append(TranslationServer.translate("%d m wider shop") % int(r.get("width_m", 0)))
		if slots > 0:
			parts.append(TranslationServer.translate("%d new shelf slots") % slots)
		if int(r.get("cold_appliances", 0)) > 0:
			parts.append(TranslationServer.translate("%d cold appliances") % int(r.get("cold_appliances", 0)))
		if int(r.get("extra_checkouts", 0)) > 0:
			parts.append(TranslationServer.translate("a second checkout lane"))
		out.append({"id": str(n), "name": r.get("name", ""), "desc": ", ".join(parts), "price": int(r.get("price", 0)),
			"min_level": int(r.get("min_level", 1)), "bought": n <= cur,
			"can_buy": bool(call_sys("Expansion", "can_buy", [n], false)) and Economy.can_afford(int(r.get("price", 0)))})
	return out


static func buy_expansion(id: String) -> String:
	if bool(call_sys("Expansion", "buy", [int(id)], false)):
		return ""
	return TranslationServer.translate("You can't build that yet.")


# ---------------- promotions ----------------
static func promo_active() -> Dictionary:
	return call_sys("Promotions", "active", [], {})


static func promo_publish(discounts: Dictionary) -> bool:
	return bool(call_sys("Promotions", "publish", [discounts], false))


# ---------------- loan ----------------
static func loan_principal() -> int:
	return int(sys("Loan").get("principal")) if has("Loan") else 0


static func loan_apr() -> int:
	return int(sys("Loan").get("apr_percent")) if has("Loan") else 0


## {cents: apr_percent}
static func loan_offers() -> Dictionary:
	var n := sys("Loan")
	if n == null:
		return {}
	var m: Dictionary = (n.get_script() as GDScript).get_script_constant_map()
	return m.get("OFFERS", {})


static func loan_borrow(cents: int) -> bool:
	return bool(call_sys("Loan", "borrow", [cents], false))


static func loan_repay(cents: int) -> bool:
	return bool(call_sys("Loan", "repay", [cents], false))


# ---------------- achievements ----------------
## [{id, name, description, unlocked}]
static func achievements() -> Array:
	var out: Array = []
	for r: Dictionary in call_sys("Achievements", "all", [], []):
		var d := r.duplicate()
		d["unlocked"] = bool(call_sys("Achievements", "is_unlocked", [r.get("id", "")], false))
		out.append(d)
	return out
