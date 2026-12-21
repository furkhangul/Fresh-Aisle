class_name TutorialOverlay
extends Control
## First-day tutorial: a tip card plus a bobbing arrow that points at the thing to use next
## (case, shelf, bin, till, computer). Off-screen targets get an arrow on the screen edge.
## F1 hides or shows it; Settings "Show tutorial tips" turns it off for good.

var player: Player
var store: Dictionary = {}
var ui: UIRoot
var step := -1
var _steps: Array = []
var _card: PanelContainer
var _count: Label
var _text: Label
var _t := 0.0
var _computer_used := false
var _price_seen := false
var _manual_hide := false


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false


func setup(p_ui: UIRoot, p_player: Player, p_store: Dictionary) -> TutorialOverlay:
	ui = p_ui
	player = p_player
	store = p_store
	theme = UIKit.theme()
	_card = PanelContainer.new()
	var sb := UIKit.dark_pill(0.82, 14)
	sb.set_content_margin_all(UIKit.S3 + 2)
	_card.add_theme_stylebox_override("panel", sb)
	_card.anchor_left = 0.5
	_card.anchor_right = 0.5
	_card.anchor_top = 1.0
	_card.anchor_bottom = 1.0
	_card.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_card.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_card.offset_top = -170
	_card.offset_bottom = -170
	_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var v := UIKit.vbox(UIKit.S1)
	_count = UIKit.label("", UIKit.T_CAPTION, UIKit.GOLD, true)
	_text = UIKit.wrapl(UIKit.label("", UIKit.T_BODY + 1, Color.WHITE), 520)
	_text.custom_minimum_size.x = 520
	var skip := UIKit.label("", UIKit.T_CAPTION - 1, Color(1, 1, 1, 0.6))
	skip.name = "Skip"
	v.add_child(_count)
	v.add_child(_text)
	v.add_child(skip)
	_card.add_child(v)
	add_child(_card)
	(store.get("computer") as Interactable).used.connect(func(_p: Node) -> void: _computer_used = true)
	ui.price_editor_opened.connect(func(_id: String) -> void: _price_seen = true)
	_build_steps()
	return self


func _nearest_case() -> Vector3:
	var best := Vector3.INF
	var bd := INF
	for n in get_tree().get_nodes_in_group("cases"):
		var c := n as CaseBox
		if c == null or c == player.carried:
			continue
		var d := c.global_position.distance_to(player.global_position)
		if d < bd:
			bd = d
			best = c.global_position + Vector3(0, 0.55, 0)
	return best


func _shelf_for_carried() -> Vector3:
	if player.carried == null:
		return Vector3.INF
	var st: String = Catalog.get_product(player.carried.product_id()).get("shelf_type", "")
	var best := Vector3.INF
	var bd := INF
	for f: Fixture in store["fixtures"].values():
		if str(f.def["shelf_type"]) != st or not f.visible:
			continue
		var d := f.global_position.distance_to(player.global_position)
		if d < bd:
			bd = d
			best = f.global_position + Vector3(0, f.def["size"].y + 0.35, 0)
	return best


func _spot(key: String, up := 1.6) -> Vector3:
	var n: Variant = store.get(key)
	if n is Node3D:
		return (n as Node3D).global_position + Vector3(0, up, 0)
	return Vector3.INF


func _build_steps() -> void:
	_steps = [
		{"text": "Your first cases are on the pallet ahead on your left, by the racks. Look at one and press [E] to pick it up.",
			"target": _nearest_case, "done": func() -> bool: return player.carried != null},
		{"text": "Walk to a matching shelf and hold [E] to stock it. Right-click takes items back into the case.",
			"target": _shelf_for_carried, "done": func() -> bool: return player.carried != null and player.carried.units_left() == 0},
		{"text": "Case empty! Throw it in the bin by the back-room door. Tip: look at a price tag and press [E] to change prices.",
			"target": func() -> Vector3: return _spot("trash", 1.4), "done": func() -> bool: return player.carried == null},
		{"text": "We're open. When customers queue, stand behind the till and press [E] to serve them.",
			"target": func() -> Vector3: return _spot("checkout", 1.7), "done": func() -> bool: return Clock.is_open() and int(Economy.today().get("customers", 0)) >= 1},
		{"text": "First sale! Order stock on the back-office computer before midnight; it arrives at 07:00.",
			"target": func() -> Vector3: return _spot("computer", 0.6), "done": func() -> bool: return _computer_used},
	]


func start() -> void:
	step = 0
	_manual_hide = false
	_apply_step()


func stop() -> void:
	step = -1
	visible = false


func active() -> bool:
	return step >= 0


func _apply_step() -> void:
	if step < 0 or step >= _steps.size():
		stop()
		return
	_count.text = TranslationServer.translate("Tip  %d / %d") % [step + 1, _steps.size()]
	_text.text = TranslationServer.translate(str(_steps[step]["text"]))
	(_card.find_child("Skip", true, false) as Label).text = TranslationServer.translate("[F1] hides the tips")
	_card.reset_size()


func _unhandled_input(event: InputEvent) -> void:
	if step >= 0 and event is InputEventKey and event.pressed and not event.echo and (event as InputEventKey).physical_keycode == KEY_F1 and not ui.in_menu:
		_manual_hide = not _manual_hide


func _process(delta: float) -> void:
	_t += delta
	if step < 0:
		return
	if not bool(Settings.get_v("tips", true)):
		stop()
		return
	visible = not ui.in_menu and not ui.is_modal_open() and not _manual_hide
	if not visible:
		return
	if (_steps[step]["done"] as Callable).call():
		step += 1
		if step >= _steps.size():
			stop()
			return
		Sfx.play("ui_click", Vector3.INF, -10.0, 0.0)
		_apply_step()
	queue_redraw()


func _draw() -> void:
	if step < 0 or step >= _steps.size() or player == null:
		return
	var target: Vector3 = (_steps[step]["target"] as Callable).call()
	if target == Vector3.INF:
		return
	var cam := player.camera
	var vp := get_viewport_rect().size
	var bob := 0.0 if Settings.reduced_motion() else sin(_t * 4.0) * 7.0
	var col := UIKit.GOLD
	var behind := cam.is_position_behind(target)
	var p := cam.unproject_position(target)
	var margin := 46.0
	var inside := not behind and p.x > margin and p.x < vp.x - margin and p.y > margin and p.y < vp.y - margin
	if inside:
		# arrow above the target pointing down, with a ring
		var tip := p + Vector2(0, -8 + bob)
		draw_colored_polygon(PackedVector2Array([tip, tip + Vector2(-16, -26), tip + Vector2(-6, -26), tip + Vector2(-6, -52),
			tip + Vector2(6, -52), tip + Vector2(6, -26), tip + Vector2(16, -26)]), col)
		draw_polyline(PackedVector2Array([tip, tip + Vector2(-16, -26), tip + Vector2(-6, -26), tip + Vector2(-6, -52),
			tip + Vector2(6, -52), tip + Vector2(6, -26), tip + Vector2(16, -26), tip]), Color(0.1, 0.12, 0.1, 0.9), 2.0)
	else:
		# off-screen: an arrow on the edge toward the target
		var centre := vp * 0.5
		var dir := p - centre
		if behind:
			dir = -dir
		if dir.length() < 1.0:
			dir = Vector2.DOWN
		dir = dir.normalized()
		var edge := centre + dir * (minf((vp.x * 0.5 - margin) / maxf(absf(dir.x), 0.001), (vp.y * 0.5 - margin) / maxf(absf(dir.y), 0.001)))
		var side := Vector2(-dir.y, dir.x)
		var tip2 := edge + dir * (20.0 + bob * 0.5)
		draw_colored_polygon(PackedVector2Array([tip2, tip2 - dir * 36 + side * 20, tip2 - dir * 36 - side * 20]), col)
		draw_polyline(PackedVector2Array([tip2, tip2 - dir * 36 + side * 20, tip2 - dir * 36 - side * 20, tip2]), Color(0.1, 0.12, 0.1, 0.9), 2.0)
