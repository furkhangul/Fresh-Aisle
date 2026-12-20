class_name DebugBot
extends Node
## Test driver (user arg --bot): fast clock, auto-serves the till, logs a summary per day and quits.
## Run: godot --headless --path . -- --autostart --bot [--days=N]

var main: Node
var co: CheckoutCounter
var days := 1
var _start_day := 0
var _served := 0
var _spawned := 0
var _max_in_store := 0
var _reports := 0
var _acknowledged := 0
var _deadline_ms: int
var _last_hour := -1
const DAY_TIMEOUT_MS := 120_000


func setup(p_main: Node, p_co: CheckoutCounter) -> DebugBot:
	main = p_main
	co = p_co
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--days="):
			days = int(a.substr(7))
	return self


func _ready() -> void:
	if days < 1:
		_fail("--days must be a positive integer")
		return
	# Keep the same 1/15 simulated second per physics step as the original bot.
	Engine.time_scale = 60.0
	Engine.physics_ticks_per_second = 900
	Engine.max_physics_steps_per_frame = 120
	process_mode = Node.PROCESS_MODE_ALWAYS
	_deadline_ms = Time.get_ticks_msec() + DAY_TIMEOUT_MS
	_start_day = Clock.day()
	Population.customer_due.connect(func(_v: Dictionary) -> void: _spawned += 1)
	Economy.day_report_ready.connect(_report)
	Clock.store_closed.connect(func() -> void: print("[bot] store closed at ", Clock.format_time(), " in_store=", Population.in_store))


func _process(_d: float) -> void:
	if Time.get_ticks_msec() > _deadline_ms:
		_fail("timeout after %d reports, %d acknowledged" % [_reports, _acknowledged])
		return
	if _reports > _acknowledged:
		_acknowledge_report()
		return
	if get_tree().paused or Clock.paused:
		return
	if Clock.hour() != _last_hour:
		_last_hour = Clock.hour()
		print("[bot] %s %s in_store=%d queue=%d fps=%d paused=%s" % [Clock.format_date(), Clock.format_time(), Population.in_store, co.queue.size(), Engine.get_frames_per_second(), Clock.paused])
	# scan everything on the belt like a cashier would
	if co._serving != null and not co._belt_items.is_empty():
		co._scan(co._belt_items[0])
	elif co._serving != null and co._paying:
		_served += 1
		co.complete_payment(0)
	_max_in_store = maxi(_max_in_store, Population.in_store)
	# once closed and empty, sleep through to the next morning
	Clock.try_sleep_until_morning()


func _fail(message: String) -> void:
	printerr("[bot] FAIL ", message)
	set_process(false)
	get_tree().quit(1)


func _acknowledge_report() -> void:
	var ui: UIRoot = main.ui
	if not get_tree().paused or not ui.is_modal_open():
		return
	# Only the day's report may be dismissed. A stray modal must trip the timeout.
	var window: Control = ui._stack.back()
	for button: Button in window.find_children("*", "Button", true, false):
		if button.text.begins_with("Start the next day") and button.is_visible_in_tree() and not button.disabled:
			button.pressed.emit()
			if get_tree().paused or ui.is_modal_open():
				_fail("report did not resume play")
				return
			_acknowledged += 1
			_deadline_ms = Time.get_ticks_msec() + DAY_TIMEOUT_MS
			if _acknowledged == days:
				print("[bot] PASS %d reports acknowledged" % _acknowledged)
				set_process(false)
				get_tree().quit()
			return


func _report(r: Dictionary) -> void:
	if int(r.day) != _start_day + _reports or _reports != _acknowledged or _reports >= days:
		_fail("unexpected report for day %d" % int(r.day))
		return
	_reports += 1
	print("[bot] DAY %d  customers=%d items=%d revenue=%s net=%s cash=%s stars=%.2f lost=%s spawned=%d served_till=%d max_in_store=%d" % [
		int(r.day), int(r.customers), int(r.items_sold), Money.fmt(int(r.revenue)), Money.fmt(int(r.net_profit)),
		Money.fmt(int(r.cash_end)), Reputation.stars, str(r.lost_sales), _spawned, _served, _max_in_store])
	var st: Dictionary = Customer.stats
	print("[bot]   visits=%d angry=%d avg_visit_min=%.1f teleports=%d" % [st.visits, st.angry, st.minutes / maxf(1, st.visits), st.teleports])
	Customer.stats = {"visits": 0, "angry": 0, "minutes": 0.0, "teleports": 0}
	_spawned = 0
	_served = 0
	_max_in_store = 0
