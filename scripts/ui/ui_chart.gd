class_name UIChart
extends Control
## Small chart drawn with Control._draw: lines with markers, vertical bars or horizontal bars.
## Series differ by colour AND marker shape/dash so the chart still reads with the colour-blind palette.
## data: Array of {name:String, values:Array (numbers), color:Color}; labels: one per x position.

enum Kind { LINE, BARS, HBARS }

var kind := Kind.LINE
var series: Array = []
var labels: PackedStringArray = []
var money := false          # format values as money (cents)
var percent := false        # values 0..1 shown as percent
var empty_text := ""
var _hover := -1


func _init() -> void:
	custom_minimum_size = Vector2(300, 190)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	mouse_filter = Control.MOUSE_FILTER_PASS


func setup(p_kind: Kind, p_series: Array, p_labels: PackedStringArray, p_money := false, p_percent := false) -> UIChart:
	kind = p_kind
	series = p_series
	labels = p_labels
	money = p_money
	percent = p_percent
	queue_redraw()
	return self


func fmt_value(v: float) -> String:
	if money:
		return UIKit.dollars(int(round(v))) if absf(v) >= 10000.0 else Money.fmt(int(round(v)))
	if percent:
		return "%d%%" % roundi(v * 100.0)
	if absf(v) >= 1000.0:
		return "%.1fk" % (v / 1000.0)
	return str(roundi(v))


func _max_points() -> int:
	var n := 0
	for s: Dictionary in series:
		n = maxi(n, (s["values"] as Array).size())
	return n


func _range() -> Vector2:
	var lo := 0.0
	var hi := 0.0
	for s: Dictionary in series:
		for v: Variant in s["values"]:
			lo = minf(lo, float(v))
			hi = maxf(hi, float(v))
	if hi - lo < 0.0001:
		hi = lo + 1.0
	# round the top to a "nice" number so grid labels read well
	var span := hi - lo
	var mag := pow(10.0, floor(log(span) / log(10.0)))
	hi = ceil(hi / (mag * 0.5)) * (mag * 0.5)
	if lo < 0.0:
		lo = floor(lo / (mag * 0.5)) * (mag * 0.5)
	return Vector2(lo, hi)


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and kind != Kind.HBARS:
		var n := _max_points()
		var area := _plot_rect()
		if n > 0 and area.size.x > 0.0:
			var slot := area.size.x / float(n)
			var idx := clampi(int((event.position.x - area.position.x) / slot), 0, n - 1)
			if idx != _hover:
				_hover = idx
				queue_redraw()


func _notification(what: int) -> void:
	if what == NOTIFICATION_MOUSE_EXIT and _hover != -1:
		_hover = -1
		queue_redraw()


func _plot_rect() -> Rect2:
	var left := 56.0 if kind != Kind.HBARS else 8.0
	return Rect2(left, 10.0, maxf(10.0, size.x - left - 12.0), maxf(10.0, size.y - 10.0 - 26.0))


func _draw() -> void:
	var font := UIKit.font_regular()
	var fsz := UIKit.T_CAPTION - 1
	if series.is_empty() or _max_points() == 0:
		var msg: String = empty_text if empty_text != "" else TranslationServer.translate("No data yet")
		var w := font.get_string_size(msg, HORIZONTAL_ALIGNMENT_LEFT, -1, fsz + 1).x
		draw_string(font, Vector2((size.x - w) * 0.5, size.y * 0.5), msg, HORIZONTAL_ALIGNMENT_LEFT, -1, fsz + 1, UIKit.MUTED)
		return
	if kind == Kind.HBARS:
		_draw_hbars(font, fsz)
		return
	var area := _plot_rect()
	var rng := _range()
	var n := _max_points()
	# grid
	for g in 5:
		var t := float(g) / 4.0
		var y := area.end.y - t * area.size.y
		draw_line(Vector2(area.position.x, y), Vector2(area.end.x, y), UIKit.LINE, 1.0)
		var txt := fmt_value(lerpf(rng.x, rng.y, t))
		var tw := font.get_string_size(txt, HORIZONTAL_ALIGNMENT_RIGHT, 50, fsz).x
		draw_string(font, Vector2(area.position.x - 6.0 - tw, y + fsz * 0.35), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fsz, UIKit.MUTED)
	if rng.x < 0.0:
		var zy := area.end.y - (0.0 - rng.x) / (rng.y - rng.x) * area.size.y
		draw_line(Vector2(area.position.x, zy), Vector2(area.end.x, zy), UIKit.MUTED, 1.5)
	var slot := area.size.x / float(n)
	# x labels: thin out so they never collide
	var every := maxi(1, int(ceil(float(n) / maxf(1.0, area.size.x / 44.0))))
	for i in n:
		if i < labels.size() and (i % every == 0 or i == n - 1):
			var lx := area.position.x + (float(i) + 0.5) * slot
			var lw := font.get_string_size(labels[i], HORIZONTAL_ALIGNMENT_LEFT, -1, fsz).x
			draw_string(font, Vector2(clampf(lx - lw * 0.5, 0.0, size.x - lw), size.y - 6.0), labels[i], HORIZONTAL_ALIGNMENT_LEFT, -1, fsz, UIKit.MUTED)
	var ns := series.size()
	for si in ns:
		var s: Dictionary = series[si]
		var vals: Array = s["values"]
		var col: Color = s.get("color", UIKit.series_color(si))
		if kind == Kind.BARS:
			var bw := slot * 0.7 / float(ns)
			for i in vals.size():
				var v := float(vals[i])
				var x := area.position.x + float(i) * slot + slot * 0.15 + float(si) * bw
				var y0 := area.end.y - (0.0 - rng.x) / (rng.y - rng.x) * area.size.y
				var y1 := area.end.y - (v - rng.x) / (rng.y - rng.x) * area.size.y
				var r := Rect2(x, minf(y0, y1), maxf(1.0, bw - 1.0), absf(y1 - y0))
				draw_rect(r, col)
				if si == 1:   # second series gets a hatch so it differs without colour
					var yy := r.position.y + 4.0
					while yy < r.end.y:
						draw_line(Vector2(r.position.x, yy), Vector2(r.end.x, yy), Color(1, 1, 1, 0.55), 1.5)
						yy += 6.0
		else:
			var pts := PackedVector2Array()
			for i in vals.size():
				var v := float(vals[i])
				pts.append(Vector2(area.position.x + (float(i) + 0.5) * slot, area.end.y - (v - rng.x) / (rng.y - rng.x) * area.size.y))
			if pts.size() >= 2:
				if si == 1:
					for i in pts.size() - 1:
						_dashed(pts[i], pts[i + 1], col)
				else:
					draw_polyline(pts, col, 2.5, true)
			for i in pts.size():
				_marker(pts[i], si, col, 4.5 if i == pts.size() - 1 else 3.2)
	# hover read-out
	if _hover >= 0 and _hover < n:
		var hx := area.position.x + (float(_hover) + 0.5) * slot
		draw_line(Vector2(hx, area.position.y), Vector2(hx, area.end.y), Color(UIKit.INK, 0.25), 1.0)
		var lines: PackedStringArray = []
		if _hover < labels.size():
			lines.append(labels[_hover])
		for si in ns:
			var vv: Array = (series[si] as Dictionary)["values"]
			if _hover < vv.size():
				lines.append("%s  %s" % [str((series[si] as Dictionary).get("name", "")), fmt_value(float(vv[_hover]))])
		var bw2 := 0.0
		for ln in lines:
			bw2 = maxf(bw2, font.get_string_size(ln, HORIZONTAL_ALIGNMENT_LEFT, -1, fsz).x)
		var box := Rect2(clampf(hx + 8.0, 0.0, size.x - bw2 - 14.0), area.position.y + 4.0, bw2 + 12.0, lines.size() * (fsz + 5.0) + 6.0)
		draw_rect(box, Color(UIKit.INK, 0.92))
		for li in lines.size():
			draw_string(font, box.position + Vector2(6.0, 5.0 + fsz + li * (fsz + 5.0) - 3.0), lines[li], HORIZONTAL_ALIGNMENT_LEFT, -1, fsz, Color.WHITE)


func _draw_hbars(font: Font, fsz: int) -> void:
	var vals: Array = (series[0] as Dictionary)["values"]
	var col: Color = (series[0] as Dictionary).get("color", UIKit.series_color(0))
	var hi := 1.0
	for v: Variant in vals:
		hi = maxf(hi, float(v))
	var rows := vals.size()
	var rh := minf(30.0, (size.y - 4.0) / maxf(1.0, float(rows)))
	var label_w := minf(size.x * 0.42, 190.0)
	for i in rows:
		var y := 2.0 + float(i) * rh
		var name_txt := labels[i] if i < labels.size() else ""
		while name_txt.length() > 3 and font.get_string_size(name_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fsz).x > label_w - 8.0:
			name_txt = name_txt.left(name_txt.length() - 2)
			if not name_txt.ends_with("…"):
				name_txt += "…"
		draw_string(font, Vector2(4.0, y + rh * 0.65), name_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fsz, UIKit.INK)
		var bw := (size.x - label_w - 60.0) * float(vals[i]) / hi
		draw_rect(Rect2(label_w, y + 3.0, maxf(2.0, bw), rh - 7.0), col)
		draw_string(font, Vector2(label_w + bw + 6.0, y + rh * 0.65), fmt_value(float(vals[i])), HORIZONTAL_ALIGNMENT_LEFT, -1, fsz, UIKit.MUTED)


func _dashed(a: Vector2, b: Vector2, col: Color) -> void:
	var d := b - a
	var len := d.length()
	if len < 1.0:
		return
	var dir := d / len
	var t := 0.0
	while t < len:
		draw_line(a + dir * t, a + dir * minf(t + 7.0, len), col, 2.5, true)
		t += 12.0


## Distinct marker per series: circle, square, diamond, triangle.
func _marker(p: Vector2, si: int, col: Color, r: float) -> void:
	draw_marker(self, p, si, col, r)


static func draw_marker(ci: CanvasItem, p: Vector2, si: int, col: Color, r: float) -> void:
	match si % 4:
		0:
			ci.draw_circle(p, r, col)
		1:
			ci.draw_rect(Rect2(p - Vector2(r, r), Vector2(r, r) * 2.0), col)
		2:
			ci.draw_colored_polygon(PackedVector2Array([p + Vector2(0, -r * 1.3), p + Vector2(r * 1.3, 0), p + Vector2(0, r * 1.3), p + Vector2(-r * 1.3, 0)]), col)
		_:
			ci.draw_colored_polygon(PackedVector2Array([p + Vector2(0, -r * 1.3), p + Vector2(r * 1.2, r), p + Vector2(-r * 1.2, r)]), col)
