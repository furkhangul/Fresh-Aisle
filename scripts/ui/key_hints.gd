class_name KeyHints
extends RefCounted
## What the buttons do right now. `rows()` looks at what the player is looking at and holding and
## returns up to three [key, action] pairs for the bottom hint bar. Keys follow the player's
## rebinding; mouse buttons are shown as LMB / RMB.

const SHORT := {"Escape": "Esc", "Space": "Space", "Tab": "Tab"}


## Display text of the first key bound to an action ("E", "Tab", "Esc").
static func key(action: String) -> String:
	if InputMap.has_action(action):
		for e in InputMap.action_get_events(action):
			if e is InputEventKey:
				var s := OS.get_keycode_string((e as InputEventKey).physical_keycode)
				return str(SHORT.get(s, s))
	return "?"


static func _r(action: String, text: String) -> Array:
	return [key(action), text]


## Pairs for the bar. `till` is true while standing at the till.
static func rows(p: Player, till: bool) -> Array:
	var t := TranslationServer
	if till:
		return [["LMB", t.translate("Scan item")], [key("pause"), t.translate("Leave till")]]
	if p == null:
		return []
	var target := p.target_node()
	var slot := p.target_slot()
	var phone := _r("open_phone", t.translate("Phone"))
	if target is Fixture and slot != "":
		if p.carried != null:
			return [_r("interact", t.translate("Stock shelf")), ["RMB", t.translate("Take back")], _r("drop", t.translate("Drop case"))]
		var pid: String = str(Inventory.get_slot(slot).get("product_id", ""))
		if pid == "":
			return [phone]
		if p.has_gun:
			return [_r("interact", t.translate("Label at market price")), ["RMB", t.translate("Set price")]]
		return [_r("interact", t.translate("Set price")), phone]
	if target is CaseBox:
		if p.carried != null and not p.can_take_more():
			return [_r("drop", t.translate("Drop case"))]
		return [_r("interact", t.translate("Pick up case")), phone]
	if target is Customer and (target as Customer).is_asking():
		return [_r("interact", t.translate("Help customer")), phone]
	if target is Interactable:
		return [_r("interact", t.translate((target as Interactable).prompt(p))), phone]
	if p.carried != null:
		var out: Array = [_r("drop", t.translate("Drop case"))]
		if p.cart.size() > 1:
			out.append([key("cycle_case"), t.translate("Next case")])
		return out
	return [phone, _r("pause", t.translate("Menu"))]


## The widest bar the game can show (three pairs), for layout checks.
static func rows_for_preview() -> Array:
	var t := TranslationServer
	return [_r("interact", t.translate("Label at market price")), ["RMB", t.translate("Take back")], _r("drop", t.translate("Drop case"))]
