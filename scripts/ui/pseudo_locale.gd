class_name PseudoLocale
extends Translation
## Test locale "xx" (user arg --pseudo): every string is about 40 % longer and mixes in
## Cyrillic, Greek and CJK letters, to prove layouts survive long text and fonts have the glyphs.

static var _word := RegEx.create_from_string("[A-Za-z]{3}")
const FILL := " ·дляпроверкиΩλπ界面文字"


func _get_message(src_message: StringName, _context: StringName) -> StringName:
	var s := String(src_message)
	if not _word.search(s):
		return src_message   # numbers, times and money are not translatable text
	var extra := int(ceil(s.length() * 0.4))
	var pad := ""
	for i in extra:
		pad += FILL[i % FILL.length()]
	return StringName("«" + s + pad + "»")


static func install() -> void:
	var t := PseudoLocale.new()
	t.locale = "xx"
	TranslationServer.add_translation(t)
