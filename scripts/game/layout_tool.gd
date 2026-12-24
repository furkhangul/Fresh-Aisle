class_name LayoutTool
extends ShotTool
## Headless layout QA (user arg --layout): opens every UI window in all 11 languages at the chosen
## UI scale and reports clipped or truncated text, controls smaller than their minimum size, controls
## outside the viewport and characters no font can draw (tofu). No window and no screenshots needed:
##   godot --headless --path . -- --autostart --layout [--uiscale=1.5] [--langs=de,ja]
## Results go to stdout and user://layout_report.txt. Exit code stays 0; read the "LAYOUT" lines.

const LANGS := ["en", "tr", "de", "fr", "es", "it", "pt_BR", "ru", "ja", "zh_CN", "ko"]
const FIRST_VIEW := 2
const LAST_VIEW := 27

var _langs: Array = LANGS.duplicate()
var _li := 0
var _k := FIRST_VIEW
var _settle := 0.0
var _issues: Array[String] = []
var _seen := {}
var _views_checked := 0
var _orig := {}   # settings this tool touches, restored at the end so a QA run never changes the player's file


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_orig = {"ui_scale": Settings.get_v("ui_scale", null)}
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--uiscale="):
			Settings.set_v("ui_scale", float(a.substr(10)))
		elif a.begins_with("--langs="):
			_langs = Array(a.substr(8).split(","))
	_apply(0)
	_open()


func _open() -> void:
	var lang: String = _langs[_li]
	TranslationServer.set_locale(lang)
	UIKit.set_language(lang)
	_apply_ui(_k)
	_settle = 0.8


func _process(delta: float) -> void:
	_settle -= delta
	if _settle > 0.0:
		return
	_check(main.ui, "%s/%s" % [_langs[_li], UI_SHOTS[_k]])
	_views_checked += 1
	_k += 1
	if _k > LAST_VIEW:
		_k = FIRST_VIEW
		_li += 1
		if _li >= _langs.size():
			_finish()
			return
	_open()


func _finish() -> void:
	if _orig["ui_scale"] == null:
		Settings._v.erase("ui_scale")
	else:
		Settings._v["ui_scale"] = _orig["ui_scale"]
	Settings.save()
	var f := FileAccess.open("user://layout_report.txt", FileAccess.WRITE)
	for line in _issues:
		print(line)
		if f:
			f.store_line(line)
	var summary := "LAYOUT views=%d issues=%d scale=%.2f" % [_views_checked, _issues.size(), Settings.ui_scale()]
	print(summary)
	if f:
		f.store_line(summary)
	get_tree().quit()


func _text_of(c: Control) -> String:
	if c is Label:
		return (c as Label).text
	if c is Button:
		return (c as Button).text
	if c is LineEdit:
		return (c as LineEdit).placeholder_text if (c as LineEdit).text == "" else (c as LineEdit).text
	return ""


func _note(view: String, kind: String, c: Control, extra := "") -> void:
	var key := "%s|%s|%s|%s" % [view, kind, c.name, _text_of(c).left(40)]
	if _seen.has(key):
		return
	_seen[key] = true
	_issues.append("LAYOUT %s %s \"%s\" %s" % [view, kind, _text_of(c).left(48).replace("\n", " "), extra])


func _check(n: Node, view: String) -> void:
	var vp := Rect2(Vector2.ZERO, UIKit.view_size())
	_walk(n, view, vp, false)


func _walk(n: Node, view: String, vp: Rect2, in_scroll: bool) -> void:
	var scrolled := in_scroll or n is ScrollContainer
	if n is Control:
		var c := n as Control
		if not c.is_visible_in_tree():
			return
		var text := _text_of(c)
		if text != "" and (c is Label or c is Button or c is LineEdit):
			_check_text(c, text, view)
		if not scrolled and c.size.x > 0.0 and c.size.y > 0.0 and not (c is ScrollContainer) and not (c is TutorialOverlay):
			var r := Rect2(c.global_position, c.size)
			if r.position.x < -2.0 or r.position.y < -2.0 or r.end.x > vp.size.x + 2.0 or r.end.y > vp.size.y + 2.0:
				if c.get_parent() is Container or c is PanelContainer:
					_note(view, "offscreen", c, "rect=%s" % str(r))
	for ch in n.get_children():
		_walk(ch, view, vp, scrolled)


func _check_text(c: Control, text: String, view: String) -> void:
	var font := c.get_theme_font("font")
	var fs := c.get_theme_font_size("font_size")
	if font == null:
		return
	# tofu: a printable character none of the fonts can draw
	for i in text.length():
		var ch := text.unicode_at(i)
		if ch > 32 and ch != 0xA0 and ch != 0x200B and not font.has_char(ch):
			_note(view, "tofu U+%04X" % ch, c)
			break
	var lines := text.split("\n")
	var widest := 0.0
	for ln in lines:
		widest = maxf(widest, font.get_string_size(ln, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x)
	var avail := c.size.x
	if c is Button:
		avail -= 16.0
	var wraps := (c is Label and (c as Label).autowrap_mode != TextServer.AUTOWRAP_OFF) or (c is Button and (c as Button).autowrap_mode != TextServer.AUTOWRAP_OFF)
	var clips := (c is Label and ((c as Label).clip_text or (c as Label).text_overrun_behavior != TextServer.OVERRUN_NO_TRIMMING)) \
		or (c is Button and ((c as Button).clip_text or (c as Button).text_overrun_behavior != TextServer.OVERRUN_NO_TRIMMING))
	if clips and not wraps and widest > avail + 1.0 and avail > 0.0:
		# ellipsis is by design for lists; flagged so the lead can decide (tooltip present on slim buttons)
		if (c as Control).tooltip_text == "":
			_note(view, "truncated", c, "need=%d have=%d" % [int(widest), int(avail)])
	if wraps:
		# a wrapped label must be tall enough for its wrapped lines
		var need := c.get_minimum_size().y
		if c.size.y + 1.0 < need:
			_note(view, "wrap-clipped", c, "need_h=%d have_h=%d" % [int(need), int(c.size.y)])
	elif not clips and c.size.x + 1.0 < c.get_minimum_size().x:
		_note(view, "undersized", c, "need=%d have=%d" % [int(c.get_minimum_size().x), int(c.size.x)])
