class_name Icons
extends RefCounted
## Loads UI icons by name through one small helper. The pack lives in assets/ui/icons/ with a
## manifest icons.json ({"name": "file.png"}, optionally under an "icons" key). While an icon is
## missing, a plain text badge is shown instead, so callers never care whether the art has landed.

const DIR := "res://assets/ui/icons/"
const MANIFEST := "res://assets/ui/icons/icons.json"
## Fallback badge text per icon name (ASCII only, every font has it).
const FALLBACK := {"tip": "i", "case": "#", "shelf": "=", "price": "$", "order": "+", "delivery": ">", "till": "$",
	"scan": "|", "payment": "$", "change": "$", "sale": "$", "spill": "!", "expiry": "!", "hire": "+", "level": "^",
	"loan": "%", "holiday": "*", "rain": "~", "day": "z", "alert": "!", "challenge": "*", "theft": "!", "open": ">",
	"season": "*", "flyer": "*", "expand": "+", "wish": "?", "highlight": "*"}
static var _map: Dictionary = {}
static var _loaded := false
static var _cache: Dictionary = {}


static func _load() -> void:
	if _loaded:
		return
	_loaded = true
	if not FileAccess.file_exists(MANIFEST):
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(MANIFEST))
	if data is Dictionary:
		var d := data as Dictionary
		_map = d["icons"] if d.get("icons") is Dictionary else d


## The texture for an icon name, or null while the art is missing.
static func tex(name: String) -> Texture2D:
	_load()
	if _cache.has(name):
		return _cache[name]
	var t: Texture2D = null
	var v: Variant = _map.get(name)
	var file := ""
	if v is String:
		file = v
	elif v is Dictionary:
		file = str((v as Dictionary).get("file", ""))
	if file != "":
		var path := file if file.begins_with("res://") else DIR + file
		if ResourceLoader.exists(path):
			t = load(path) as Texture2D
	_cache[name] = t
	return t


## A square control showing the icon (or a text badge). Never takes mouse input.
static func rect(name: String, size := 40) -> Control:
	var t := tex(name)
	if t != null:
		var tr_ := TextureRect.new()
		tr_.texture = t
		tr_.custom_minimum_size = Vector2(size, size)
		tr_.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr_.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		tr_.mouse_filter = Control.MOUSE_FILTER_IGNORE
		return tr_
	var p := PanelContainer.new()
	var sb := UIKit._flat(UIKit.GOLD, size / 2)
	sb.set_content_margin_all(0)
	p.add_theme_stylebox_override("panel", sb)
	p.custom_minimum_size = Vector2(size, size)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var l := UIKit.label(str(FALLBACK.get(name, "i")), int(size * 0.55), UIKit.INK, true)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	p.add_child(l)
	return p
