class_name Customer
extends CharacterBody3D
## An in-store shopper driven by a Population visit (TECH §3.10). Walks with a NavigationAgent3D,
## picks products by price/expiry (Market.pick_reason per unit), queues, pays, and reports the outcome.

enum S { ENTER, SHOP, BROWSE, TO_QUEUE, QUEUE, UNLOAD, WAIT_SCAN, PAY, LEAVE, DONE, ASK }

static var _models: Array = []
static var _anims: Dictionary = {}
static var _manifest_loaded := false
static var _scenes: Dictionary = {}   # model path -> PackedScene, filled once by preload_models()

var visit: Dictionary
var store: Dictionary            # refs from StoreBuilder: entry, exit, checkout, fixtures
var state: S = S.ENTER
var basket: Array = []           # [{product_id, price, expiry}]
var missing := PackedStringArray()
var too_expensive := PackedStringArray()
var expired_seen := 0
var _list: Array = []
var _cur: Dictionary = {}
var _slot := ""
var _pause_t := 0.0               # frozen for a moment (slipped, caught by the guard)
var _theft_checked := false
var _thief := false
var _co: CheckoutCounter          # the lane this customer queues at (chosen when shopping ends)
var _fixture: Fixture
var _wait := 0.0
var _queue_start_min := -1
var _queue_minutes := 0.0
var _waited_s := 0.0            # real seconds spent queueing (not while being scanned)
const PATIENCE_SECONDS_PER_MIN := 8.0
## "teleports" counts stuck recoveries (replans); the key name is kept for the bot report.
static var stats := {"visits": 0, "angry": 0, "minutes": 0.0, "teleports": 0}
var _born_min := 0
var _paid := 0
var _agent: NavigationAgent3D
var _anim: AnimationPlayer
var _anim_names := {"idle": "", "walk": "", "pick": "", "talk": ""}
var _bubble: Label3D
var _stuck := 0.0
var _last_pos := Vector3.ZERO
var _speed := 1.2
var _left_angry := false
var _recover := 0                   # stuck recoveries for the current destination
var _resume := Vector3.INF          # real destination while side-stepping
var _hold := 0.0                    # seconds to stand still before retrying a blocked queue spot
var _ghost := 0.0                   # seconds left walking without crowd avoidance (stuck recovery)
const STUCK_SECONDS := 4.0
var _bubble_on := 0.0               # seconds left on the current speech bubble
var props: CustomerProps
var _ask_t := 0.0                   # >0 while waiting for the player to help
var _asked := false
var _ask_retarget := 0.0


func setup(p_visit: Dictionary, p_store: Dictionary) -> Customer:
	visit = p_visit
	store = p_store
	name = "Customer_%s" % str(visit.get("visit_id", randi()))
	_speed = float(visit.get("walk_speed", 1.2))
	for it: Dictionary in visit.get("list", []):
		_list.append(it.duplicate())
	collision_layer = 0
	collision_mask = 1
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.26
	cap.height = 1.7
	cs.shape = cap
	cs.position.y = 0.85
	add_child(cs)
	_agent = NavigationAgent3D.new()
	_agent.path_desired_distance = 0.45
	_agent.target_desired_distance = 0.4
	_agent.radius = 0.32
	_agent.avoidance_enabled = true
	_agent.max_speed = 1.6
	_agent.velocity_computed.connect(_on_velocity)
	add_child(_agent)
	_build_body()
	_bubble = Label3D.new()
	_bubble.position.y = 2.05
	_bubble.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_bubble.font_size = 40
	_bubble.pixel_size = 0.004
	_bubble.outline_size = 10
	_bubble.modulate = Color(1, 1, 1, 0)
	add_child(_bubble)
	props = CustomerProps.new().setup(self)
	add_child(props)
	return self


func _ready() -> void:
	_co = store["checkout"]
	_born_min = Clock.minutes
	_go(store["entry"])


# ---------- body & animation ----------
func _build_body() -> void:
	_load_manifest()
	if not _models.is_empty():
		var path: String = _models[abs(hash(visit.get("resident_id", 0))) % _models.size()]
		var ps := _scene(path)
		if ps:
			var m := ps.instantiate()
			m.rotation.y = 0.0
			add_child(m)
			_anim = _find_anim(m)
			if _anim:
				for k: String in _anim_names:
					_anim_names[k] = _anims.get(k, "")
				_play("idle")
			return
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(visit.get("resident_id", 0))
	var skin := Color.from_hsv(rng.randf_range(0.03, 0.09), rng.randf_range(0.25, 0.6), rng.randf_range(0.35, 0.92))
	var shirt := Color.from_hsv(rng.randf(), rng.randf_range(0.3, 0.7), rng.randf_range(0.35, 0.85))
	var pants := Color.from_hsv(rng.randf_range(0.55, 0.7), rng.randf_range(0.1, 0.5), rng.randf_range(0.12, 0.45))
	_part(CapsuleMesh.new(), Vector3(0, 1.12, 0), Vector3(0.42, 0.62, 0.3), shirt)
	_part(CapsuleMesh.new(), Vector3(0, 0.45, 0), Vector3(0.36, 0.9, 0.26), pants)
	_part(SphereMesh.new(), Vector3(0, 1.6, 0), Vector3(0.22, 0.26, 0.24), skin)
	var hair := Color.from_hsv(0.08, 0.5, rng.randf_range(0.05, 0.6)) if rng.randf() > 0.2 else Color(0.85, 0.85, 0.85)
	_part(SphereMesh.new(), Vector3(0, 1.66, 0.02), Vector3(0.235, 0.2, 0.25), hair)


func _part(mesh: PrimitiveMesh, pos: Vector3, scl: Vector3, col: Color) -> void:
	var mi := MeshInstance3D.new()
	mesh.set("radius", 0.5)
	mesh.set("height", 1.0)
	mi.mesh = mesh
	mi.position = pos
	mi.scale = scl
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.roughness = 0.8
	mi.material_override = m
	add_child(mi)


static func _load_manifest() -> void:
	if _manifest_loaded:
		return
	_manifest_loaded = true
	var f := FileAccess.open("res://assets/characters/manifest.json", FileAccess.READ)
	if f == null:
		return
	var d: Variant = JSON.parse_string(f.get_as_text())
	if d is Dictionary:
		_models = (d as Dictionary).get("models", [])
		_anims = (d as Dictionary).get("anims", {})


## Start loading every character scene in the background so the first shopper does not stall.
static func preload_models() -> void:
	_load_manifest()
	for path: String in _models:
		if not _scenes.has(path) and ResourceLoader.exists(path):
			ResourceLoader.load_threaded_request(path)
			_scenes[path] = null


static func release_models() -> void:
	for path: String in _scenes:
		if _scenes[path] == null and ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_LOADED:
			ResourceLoader.load_threaded_get(path)
	_scenes.clear()


static func _scene(path: String) -> PackedScene:
	var ps: PackedScene = _scenes.get(path)
	if ps:
		return ps
	if _scenes.has(path):
		ps = ResourceLoader.load_threaded_get(path) as PackedScene   # waits only if still loading
	elif ResourceLoader.exists(path):
		ps = load(path) as PackedScene
	_scenes[path] = ps
	return ps


func _find_anim(n: Node) -> AnimationPlayer:
	if n is AnimationPlayer:
		return n
	for c in n.get_children():
		var r := _find_anim(c)
		if r:
			return r
	return null


func _play(k: String) -> void:
	if _anim == null:
		return
	var a: String = _anim_names.get(k, "")
	if a == "" or not _anim.has_animation(a):
		return
	if _anim.current_animation != a:
		_anim.play(a, 0.25)


func say(t: String, secs: float = 2.5) -> void:
	if not Settings.subtitles():
		return
	_bubble.text = t
	_bubble_on = secs + 0.6
	var tw := create_tween()
	tw.tween_property(_bubble, "modulate:a", 1.0, 0.2)
	tw.tween_interval(secs)
	tw.tween_property(_bubble, "modulate:a", 0.0, 0.4)


## True while a speech bubble is up. CustomerDirector decides which bubbles are shown.
func is_speaking() -> bool:
	return _bubble_on > 0.0


func set_bubble_visible(on: bool) -> void:
	_bubble.visible = on


# ---------- movement ----------
func _go(p: Vector3, keep_recovery := false) -> void:
	_agent.target_position = p
	_stuck = 0.0
	_last_pos = global_position
	if not keep_recovery:
		_recover = 0
		_resume = Vector3.INF


func _arrived() -> bool:
	return _resume == Vector3.INF and _agent.is_navigation_finished()


## Stuck for a while: replan to the nearest reachable point and walk through the crowd
## (avoidance off for a moment), then side-step, then give up the stop. Never teleports.
func _unstick() -> void:
	stats["teleports"] += 1
	_recover += 1
	var map := get_world_3d().navigation_map
	var goal := _resume if _resume != Vector3.INF else _agent.target_position
	print_verbose("[customer] %s stuck in %s at %s -> %s (try %d)" % [name, S.keys()[state], global_position, goal, _recover])
	_ghost = 4.0
	_agent.avoidance_enabled = false
	if _recover == 1:
		_resume = Vector3.INF
		_go(NavigationServer3D.map_get_closest_point(map, goal), true)
	elif _recover == 2:
		var a := randf() * TAU
		var side := NavigationServer3D.map_get_closest_point(map, global_position + Vector3(cos(a), 0, sin(a)) * 0.9)
		_go(side, true)
		_resume = goal
	else:
		_resume = Vector3.INF
		_give_up_stop()


func _give_up_stop() -> void:
	_recover = 0
	match state:
		S.ENTER, S.SHOP:
			state = S.SHOP
			_next_item()
		S.LEAVE:
			state = S.DONE
			queue_free()
		S.TO_QUEUE, S.QUEUE:
			_go(global_position)
			_hold = 4.0
		_:
			# unload / pay: serve them from where they stand
			_go(global_position)


func _physics_process(delta: float) -> void:
	if Clock.paused:
		velocity = Vector3.ZERO
		return
	if _pause_t > 0.0:
		_pause_t -= delta
		_on_velocity(Vector3.ZERO)
		_bubble_on = maxf(_bubble_on - delta, 0.0)
		return
	if not _agent.is_navigation_finished():
		var next := _agent.get_next_path_position()
		var dir := next - global_position
		dir.y = 0
		var v := dir.normalized() * _speed if dir.length() > 0.01 else Vector3.ZERO
		if _agent.avoidance_enabled:
			_agent.velocity = v
		else:
			_on_velocity(v)
	else:
		_on_velocity(Vector3.ZERO)
	if _resume != Vector3.INF and _agent.is_navigation_finished():
		var r := _resume
		_resume = Vector3.INF
		_go(r, true)
	if _ghost > 0.0:
		_ghost -= delta
		if _ghost <= 0.0:
			_agent.avoidance_enabled = true
	_bubble_on = maxf(_bubble_on - delta, 0.0)
	_hold = maxf(_hold - delta, 0.0)
	props.tick(delta)
	_tick(delta)
	if state == S.DONE:
		return
	_stuck += delta
	if global_position.distance_to(_last_pos) > 0.3:
		_stuck = 0.0
		_last_pos = global_position
	if _stuck > STUCK_SECONDS and not _agent.is_navigation_finished():
		_unstick()


func _on_velocity(v: Vector3) -> void:
	velocity = Vector3(v.x, velocity.y - 9.8 * get_physics_process_delta_time(), v.z)
	if is_on_floor():
		velocity.y = 0.0
	move_and_slide()
	var flat := Vector2(v.x, v.z)
	if flat.length() > 0.1:
		rotation.y = lerp_angle(rotation.y, atan2(v.x, v.z), 0.15)
		_play("walk")
	elif state != S.BROWSE:
		_play("idle")


# ---------- behaviour ----------
func _tick(delta: float) -> void:
	match state:
		S.ENTER:
			if _arrived():
				Sfx.play("door_chime", global_position, -8.0, 0.0)
				state = S.SHOP
				_next_item()
		S.ASK:
			_tick_ask(delta)
		S.SHOP:
			if _arrived():
				state = S.BROWSE
				_wait = randf_range(1.0, 2.4)
				if randf() < 0.2:
					_wait += 1.6
					say(tr("Hmm, let me compare prices..."), 2.2)
				if _fixture:
					var c := _fixture.slot_global_center(_slot)
					rotation.y = atan2(c.x - global_position.x, c.z - global_position.z)
		S.BROWSE:
			_wait -= delta
			if _wait <= 0.6:
				_play("pick")
			if _wait <= 0.0:
				_pick_current()
				if state == S.BROWSE:
					_next_item()
		S.TO_QUEUE, S.QUEUE:
			_update_queue()
		S.UNLOAD:
			if _arrived():
				var co := _co
				if co.position_in_queue(self) == 0:
					co.start_unload(self, basket)
					state = S.WAIT_SCAN
					_queue_minutes = _waited_s / PATIENCE_SECONDS_PER_MIN
			_check_patience()
		S.WAIT_SCAN:
			_check_patience()
		S.PAY:
			_check_patience()
		S.LEAVE:
			if _arrived():
				state = S.DONE
				queue_free()


func _next_item() -> void:
	while not _list.is_empty():
		_cur = _list.pop_front()
		var pid: String = _cur["product_id"]
		var best := ""
		var best_f: Fixture = null
		var best_d := 1e9
		for sid in Inventory.slots_with(pid):
			var units: Array = Inventory.get_slot(sid).get("units", [])
			if units.is_empty():
				continue
			var f := _fixture_of(sid)
			if f == null:
				continue
			var d := global_position.distance_to(f.approach_point(sid))
			if d < best_d:
				best_d = d
				best = sid
				best_f = f
		if best == "":
			missing.append(pid)
			Economy.record_lost_sale(pid, "stockout", _vid(), int(_cur.get("qty", 1)))
			if randf() < 0.25:
				say(tr("No %s?") % _short(pid))
			continue
		_slot = best
		_fixture = best_f
		var pl := get_tree().get_first_node_in_group("player") as Node3D
		if not _asked and pl != null and randf() < 0.07 and global_position.distance_to(pl.global_position) < 14.0 and Clock.is_open():
			_asked = true
			state = S.ASK
			_ask_t = 14.0
			_ask_retarget = 0.0
			return
		_go(best_f.approach_point(best))
		state = S.SHOP
		return
	_finish_shopping()


## Walks up to the player and asks where a product is; [E] on the shopper helps (they buy one more).
func _tick_ask(delta: float) -> void:
	var pl := get_tree().get_first_node_in_group("player") as Node3D
	if pl == null:
		_end_ask(false)
		return
	var d := global_position.distance_to(pl.global_position)
	if d > 2.0:
		_ask_retarget -= delta
		if _ask_retarget <= 0.0:
			_ask_retarget = 0.8
			_go(pl.global_position, true)
		return
	_go(global_position)
	collision_layer = 2
	var to := pl.global_position - global_position
	rotation.y = lerp_angle(rotation.y, atan2(to.x, to.z), 0.2)
	_play("talk")
	_ask_t -= delta
	if not is_speaking():
		say(tr("Excuse me, where can I find %s?") % _short(String(_cur["product_id"])), 3.0)
	if _ask_t <= 0.0:
		_end_ask(false)


func is_asking() -> bool:
	return state == S.ASK and collision_layer == 2


func help() -> void:
	if state == S.ASK:
		_end_ask(true)


func _end_ask(helped: bool) -> void:
	collision_layer = 0
	_ask_t = 0.0
	if helped:
		_cur["qty"] = int(_cur.get("qty", 1)) + 1
		say(tr("Thank you so much!"), 2.2)
		Sfx.play_random("customer_happy", 2, global_position, -6.0)
	else:
		say(tr("Never mind, I'll look myself."), 2.0)
	_go(_fixture.approach_point(_slot))
	state = S.SHOP


func _fixture_of(sid: String) -> Fixture:
	var fname := sid.split(":")[0]
	return store["fixtures"].get(fname)


## Slipped on a spill: a short stumble.
func slip() -> void:
	_pause_t = 1.4
	say(tr("Whoa!"), 1.6)
	Sfx.play("slip", global_position, -4.0)


## Spotted by the guard or the camera: stands still for a moment, then carries on shopping honestly.
func caught(by_guard: bool) -> void:
	_pause_t = 3.0
	say(tr("Oops... I was just looking.") if by_guard else tr("Is that a camera?!"), 2.6)


## Pockets the item (the unit is already gone from the shelf) and walks out fast without paying.
func _flee_with_loot() -> void:
	_thief = true
	for it: Dictionary in basket:
		Inventory.return_unit(it["product_id"], int(it.get("expiry", 9999)))
	basket.clear()
	_list.clear()
	_speed *= 1.5
	_leave()


func _pick_current() -> void:
	if not _theft_checked:
		_theft_checked = true
		if Sim.incidents.try_theft(_vid(), _slot):
			_flee_with_loot()
			return
	var pid: String = _cur["product_id"]
	var qty: int = int(_cur.get("qty", 1))
	var took := 0
	var reason := ""
	var price := Inventory.get_price(pid)
	for _i in qty:
		var sl: Dictionary = Inventory.get_slot(_slot)
		var units: Array = sl.get("units", [])
		if units.is_empty() or sl.get("product_id", "") != pid:
			break
		var expiry := int(units[0])
		var days_left := 9999 if expiry == 9999 else expiry - Clock.day()
		# one decision per attempted unit; an empty reason means take it
		reason = Market.pick_reason(visit, pid, price, days_left, int(visit.get("budget", 1 << 30)) - _basket_total())
		if not reason.is_empty():
			break
		var fwd := global_transform.basis.z * 0.55
		if Sim.incidents.try_spill(_slot, Vector3(global_position.x + fwd.x, 0.0, global_position.z + fwd.z)) > 0:
			say(tr("Oops!"), 1.8)
			took += 1
			continue
		var u := Inventory.take_front_unit(_slot)
		if u.is_empty():
			break
		basket.append({"product_id": pid, "price": price, "expiry": u.get("expiry_day", 9999)})
		took += 1
	if took >= qty:
		return
	if reason.is_empty():
		reason = "stockout"
	Economy.record_lost_sale(pid, reason, _vid(), qty - took)
	match reason:
		"expired":
			expired_seen += 1
			say(tr("This is expired!"))
		"price", "budget", "freshness":
			too_expensive.append(pid)
			if randf() < 0.2:
				say(tr("%s for %s? No.") % [Money.fmt(price), _short(pid)])
		_:
			if took == 0:
				missing.append(pid)


func _vid() -> String:
	return str(visit.get("visit_id", ""))


func _basket_total() -> int:
	var t := 0
	for it: Dictionary in basket:
		t += int(it["price"])
	return t


## Spoken product name: the catalogue short_name if present, else the name without its pack size.
func _short(pid: String) -> String:
	var p := ProductVisuals.product(pid)
	if p.has("short_name"):
		return tr(String(p["short_name"])).to_lower()
	var words := PackedStringArray()
	for w in tr(String(p.get("name", pid))).split(" ", false):
		if w.begins_with("(") or w.begins_with("×") or w[0].is_valid_int() or w in ["g", "kg", "ml", "L", "bags"]:
			break
		words.append(w)
	return " ".join(words).to_lower() if not words.is_empty() else tr(String(p.get("name", pid))).to_lower()


func _finish_shopping() -> void:
	if basket.is_empty():
		if missing.size() > 0:
			say(tr("Nothing I need here..."))
		_leave()
		return
	_co = _pick_lane()
	var co := _co
	co.join_queue(self)
	_queue_start_min = Clock.minutes
	props.sync_visibility(true)
	state = S.QUEUE
	_update_queue()


## The shortest open lane; ties go to the nearer counter.
func _pick_lane(from := Vector3.INF) -> CheckoutCounter:
	if from == Vector3.INF:
		from = global_position
	var best: CheckoutCounter = store["checkout"]
	var best_load := 1 << 30
	var best_d := 1e9
	for c: CheckoutCounter in store.get("checkouts", [best]):
		var l := c.lane_load()
		var d := from.distance_to(c.unload_point())
		if l < best_load or (l == best_load and d < best_d):
			best = c
			best_load = l
			best_d = d
	return best


## Queue manager hook: leave this line and join a shorter one.
func switch_lane(lane: CheckoutCounter) -> void:
	_co.leave_queue(self)
	_co = lane
	lane.join_queue(self)
	say(tr("I'll try the other till."), 2.0)
	_hold = 0.0


func _update_queue() -> void:
	var co := _co
	var i := co.position_in_queue(self)
	if i < 0:
		return
	if i == 0:
		_go(co.unload_point())
		state = S.UNLOAD
	elif i - 1 < co.queue_capacity() and _hold <= 0.0:
		var p := co.queue_point(i - 1)
		if _agent.target_position.distance_to(p) > 0.2:
			_go(p)
	elif i - 1 >= co.queue_capacity() and _agent.target_position.distance_to(global_position) > 0.5 and _agent.is_navigation_finished() == false and _resume == Vector3.INF:
		# line is full: wait where you are until a spot frees up
		_go(global_position)
	_check_patience()


func _check_patience() -> void:
	if _queue_start_min < 0:
		return
	var co := _co
	if co.is_serving(self) and (co.till_active or co.cashier != null):
		return
	_waited_s += get_physics_process_delta_time() / maxf(Clock.seconds_per_minute, 0.01)
	var waited := _waited_s / PATIENCE_SECONDS_PER_MIN
	if waited > float(visit.get("patience_min", 6.0)):
		_left_angry = true
		_queue_minutes = waited
		say(tr("Forget it, I'm leaving!"))
		Sfx.play_random("customer_angry", 2, global_position, -4.0)
		for it: Dictionary in basket:
			Economy.record_lost_sale(it["product_id"], "queue", _vid(), 1)
			Inventory.return_unit(it["product_id"], int(it.get("expiry", 9999)))
		basket.clear()
		co.leave_queue(self)
		_leave()


## Called by the checkout when the belt is empty.
func go_pay() -> void:
	props.sync_visibility(false)
	state = S.PAY
	_go(_co.pay_point())


func pays_cash() -> bool:
	return bool(visit.get("pays_cash", false))


## Called by the checkout after payment. change_error: + customer got too much.
func checkout_done(total: int, change_error: int) -> void:
	SaleBook.commit(basket, total, change_error)
	if change_error < 0:
		say(tr("You owe me %s!") % Money.fmt(-change_error))
	elif randf() < 0.3:
		say(tr("Thanks!"))
		Sfx.play_random("customer_happy", 2, global_position, -8.0)
	_report(total, change_error)
	_leave(false)


func _leave(report: bool = true) -> void:
	state = S.LEAVE
	_go(store["exit"])
	if report:
		_report(0, 0)


func _report(paid: int, change_error: int) -> void:
	var bought := {}
	for it: Dictionary in basket:
		var k: String = it["product_id"]
		if not bought.has(k):
			bought[k] = {"product_id": k, "qty": 0, "price": it["price"]}
		bought[k]["qty"] += 1
	var outcome := {
		"bought": bought.values(),
		"missing": missing,
		"too_expensive": too_expensive,
		"expired_seen": expired_seen,
		"queue_minutes": _queue_minutes,
		"cleanliness": float(store.get("cleanliness", 1.0)),
		"paid": paid,
		"change_error": change_error,
		"left_angry": _left_angry,
	}
	Population.report_visit(str(visit.get("visit_id", "")), outcome)
	stats["visits"] += 1
	stats["angry"] += 1 if _left_angry else 0
	stats["minutes"] += float(Clock.minutes - _born_min)
