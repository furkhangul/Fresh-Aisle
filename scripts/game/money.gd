class_name Money
extends RefCounted
## Formatting helpers. Money is always int cents (TECH §1).

static var _amount := RegEx.create_from_string(r"^\$?([0-9]*)(?:[.,]([0-9]{1,2}))?$")


static func fmt(cents: int) -> String:
	var neg := cents < 0
	var c := absi(cents)
	var dollars := c / 100
	var s := str(dollars)
	var out := ""
	while s.length() > 3:
		out = "," + s.substr(s.length() - 3) + out
		s = s.substr(0, s.length() - 3)
	out = s + out
	return "%s$%s.%02d" % ["-" if neg else "", out, c % 100]


static func parse(text: String) -> int:
	return parse_checked(text).cents


## Keep parse()'s -1 sentinel for existing callers. Editors can display this error
## and disable confirmation until the player enters an unambiguous amount.
static func parse_checked(text: String) -> Dictionary:
	var amount := _amount.search(text.strip_edges())
	if amount == null or (amount.get_string(1).is_empty() and amount.get_string(2).is_empty()):
		return {"ok": false, "cents": -1, "error": "Use 1.59 or 1,59 without thousands separators."}
	var digits := (amount.get_string(1) + amount.get_string(2).rpad(2, "0")).lstrip("0")
	if digits.length() > 19 or (digits.length() == 19 and digits > "9223372036854775807"):
		return {"ok": false, "cents": -1, "error": "Amount is too large."}
	return {"ok": true, "cents": digits.to_int(), "error": ""}
