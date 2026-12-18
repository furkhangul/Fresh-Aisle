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
var _stuck_checks := 0


func setup(p_main: Node, p_co: CheckoutCounter) -> DebugBot:
	main = p_main
	co = p_co
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--days="):
			days = int(a.substr(7))
	return self


func _ready() -> void:
	# speed up the whole world (walking included), not just the clock
	Engine.time_scale = 10.0
	Engine.physics_ticks_per_second = 150
	Engine.max_physics_steps_per_frame = 40
	_start_day = Clock.day()
	co.payment_requested.connect(func(_t: int, _c: bool, _g: int) -> void:
		_served += 1
		co.call_deferred("complete_payment", 0))
	Population.customer_due.connect(func(_v: Dictionary) -> void: _spawned += 1)
	Economy.day_report_ready.connect(_report)
	Clock.store_closed.connect(func() -> void: print("[bot] store closed at ", Clock.format_time(), " in_store=", Population.in_store))


var _last_hour := -1
func _process(_d: float) -> void:
	if Clock.hour() != _last_hour:
		_last_hour = Clock.hour()
		print("[bot] %s %s in_store=%d queue=%d fps=%d paused=%s" % [Clock.format_date(), Clock.format_time(), Population.in_store, co.queue.size(), Engine.get_frames_per_second(), Clock.paused])
	# scan everything on the belt like a cashier would
	if co._serving != null and not co._belt_items.is_empty():
		co._scan(co._belt_items[0])
	_max_in_store = maxi(_max_in_store, Population.in_store)
	# once closed and empty, sleep through to the next morning
	if not Clock.is_open() and Clock.hour() >= 22 and Population.in_store == 0 and not Clock.sleeping:
		Clock.sleep_until_morning()


func _report(r: Dictionary) -> void:
	print("[bot] DAY %d  customers=%d items=%d revenue=%s net=%s cash=%s stars=%.2f lost=%s spawned=%d served_till=%d max_in_store=%d" % [
		int(r.day), int(r.customers), int(r.items_sold), Money.fmt(int(r.revenue)), Money.fmt(int(r.net_profit)),
		Money.fmt(int(r.cash_end)), Reputation.stars, str(r.lost_sales), _spawned, _served, _max_in_store])
	var st: Dictionary = Customer.stats
	print("[bot]   visits=%d angry=%d avg_visit_min=%.1f teleports=%d" % [st.visits, st.angry, st.minutes / maxf(1, st.visits), st.teleports])
	Customer.stats = {"visits": 0, "angry": 0, "minutes": 0.0, "teleports": 0}
	_spawned = 0
	_served = 0
	_max_in_store = 0
	if int(r.day) - _start_day + 1 >= days:
		get_tree().call_deferred("quit")
