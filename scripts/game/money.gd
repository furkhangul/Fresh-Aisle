class_name Money
extends RefCounted
## Formatting helpers. Money is always int cents (TECH §1).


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
	var t := text.strip_edges().replace("$", "").replace(",", "")
	if not t.is_valid_float():
		return -1
	return int(round(t.to_float() * 100.0))
