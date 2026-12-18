class_name InteractionTest
extends Node
## End-to-end check of the player's verbs through the real raycast, player and UI code.
## Run: godot --headless --path . -- --autostart --itest     (exit code = number of failures)

class FakeShopper extends Node:
	var cash := false
	var done_total := -1
	var change_error := 0
	var basket: Array = []
	func pays_cash() -> bool:
		return cash
	func go_pay() -> void:
		pass
	func checkout_done(total: int, err: int) -> void:
		SaleBook.commit(basket, total, err)   # same booking the real Customer does
		done_total = total
		change_error = err


var main: Node
var fails := 0
var checks := 0


func setup(p_main: Node) -> InteractionTest:
	main = p_main
	return self


func _ready() -> void:
	_run.call_deferred()


func _ok(cond: bool, what: String) -> void:
	checks += 1
	if cond:
		print("[itest] PASS ", what)
	else:
		fails += 1
		print("[itest] FAIL ", what)


func _frames(n: int) -> void:
	for i in n:
		await get_tree().physics_frame


func _look_at(p: Player, stand: Vector3, target: Vector3) -> void:
	p.global_position = Vector3(stand.x, 0.05, stand.z)
	p.velocity = Vector3.ZERO
	var eye := p.camera.global_position
	var flat := Vector3(target.x - stand.x, 0, target.z - stand.z)
	p.rotation.y = atan2(-flat.x, -flat.z)
	await _frames(2)
	eye = p.camera.global_position
	var d := target - eye
	p.camera.rotation.x = atan2(d.y, Vector2(d.x, d.z).length())
	await _frames(3)


## Point on the slot's front face (what the player actually looks at).
func _front(f: Fixture, sid: String) -> Vector3:
	var r := f.slot_rect(sid)
	var c := r.get_center()
	return f.to_global(Vector3(c.x, c.y, r.end.z - 0.01))


func _run() -> void:
	var p: Player = main.player
	var ui: UIRoot = main.ui
	Clock.paused = true
	await _frames(10)
	# --- pick up a case from the pallet
	var cases := get_tree().current_scene.find_children("*", "CaseBox", true, false)
	_ok(cases.size() > 0, "starter cases exist on the pallet (%d)" % cases.size())
	if cases.is_empty():
		_finish()
		return
	var c: CaseBox = cases[0]
	var cp := c.global_position + Vector3(0, 0.15, 0)
	await _look_at(p, cp + Vector3(0, 0, 1.3), cp)
	_ok(p.current_prompt().contains("Pick up"), "prompt offers pick up: '%s'" % p.current_prompt().replace("\n", " | "))
	p._primary()
	await _frames(3)
	_ok(p.carried == c, "player carries the case")
	var pid := c.product_id()
	var before := c.units_left()
	# --- stock it on a matching empty or same-product slot
	var st: String = Catalog.get_product(pid).shelf_type
	var target_sid := ""
	var target_f: Fixture = null
	for f: Fixture in main.store["fixtures"].values():
		if f.def["shelf_type"] != st:
			continue
		for sid in f.slot_ids():
			var s := Inventory.get_slot(sid)
			if s.get("product_id", "") in ["", pid] and Inventory.slot_capacity(sid, pid) > (s.get("units", []) as Array).size():
				target_sid = sid
				target_f = f
				break
		if target_f:
			break
	_ok(target_f != null, "found a %s slot for %s" % [st, pid])
	if target_f:
		await _look_at(p, target_f.approach_point(target_sid), _front(target_f, target_sid))
		_ok(p._target_slot == target_sid, "raycast targets slot %s (got '%s')" % [target_sid, p._target_slot])
		for i in 3:
			p._primary(i > 0)
		await _frames(2)
		_ok(c.units_left() == before - 3, "3 units stocked (%d -> %d)" % [before, c.units_left()])
		p._secondary()
		await _frames(1)
		_ok(c.units_left() == before - 2, "right click takes one back")
		# --- price editor via the tag
		p.drop_case()
		await _frames(3)
		_ok(p.carried == null, "case dropped")
		await _look_at(p, target_f.approach_point(target_sid), _front(target_f, target_sid))
		p._primary()
		await _frames(2)
		_ok(ui.is_modal_open(), "price editor opens from the shelf tag")
		ui.close_all()
		Inventory.set_price(pid, 777)
		await _frames(2)
		_ok(Inventory.get_price(pid) == 777, "price set")
	# --- every window opens and closes without script errors
	for name: String in ["open_phone", "open_computer", "open_pause", "open_settings"]:
		ui.call(name)
		await _frames(2)
		_ok(ui.is_modal_open(), name)
		ui.close_all()
	ui.open_day_report(Economy.today())
	await _frames(2)
	_ok(ui.is_modal_open(), "day report")
	ui.close_all()
	# --- the till: card then cash
	var co: CheckoutCounter = main.store["checkout"]
	co.player = p
	co.enter_till()
	await _frames(2)
	_ok(co.till_active and not p.input_enabled, "till mode on")
	for cash in [false, true]:
		var cash0 := Economy.cash_cents
		var fake := FakeShopper.new()
		fake.cash = cash
		add_child(fake)
		fake.basket = [{"product_id": "pasta_500", "price": 249}, {"product_id": "milk_1l", "price": 129}]
		co.join_queue(fake)
		co.start_unload(fake, fake.basket)
		await _frames(2)
		_ok(co._belt_items.size() == 2, "items on the belt")
		while not co._belt_items.is_empty():
			co._scan(co._belt_items[0])
		await _frames(3)
		var panels := ui.find_children("*", "PaymentPanel", true, false)
		_ok(panels.size() == 1, "payment panel open (%s)" % ("cash" if cash else "card"))
		if panels.size() == 1:
			var pp: PaymentPanel = panels[0]
			if cash:
				pp._change = pp.given - pp.total
				pp._finish_cash()
			else:
				for ch in str(pp.total):
					pp._key(ch)
				pp._key("OK")
			await _frames(3)
			_ok(fake.done_total == 378 and fake.change_error == 0, "customer paid 378, no change error")
			_ok(Economy.cash_cents - cash0 == 378, "cash rose by exactly the sale (%d)" % (Economy.cash_cents - cash0))
	co.exit_till()
	await _frames(2)
	_ok(p.input_enabled, "till mode off")
	# --- hired cashier serves a queue on their own
	co.set_cashier(true)
	var cash1 := Economy.cash_cents
	var fake2 := FakeShopper.new()
	add_child(fake2)
	fake2.basket = [{"product_id": "pasta_500", "price": 249}]
	co.join_queue(fake2)
	co.start_unload(fake2, fake2.basket)
	for i in 50:
		await get_tree().create_timer(0.1).timeout
		if fake2.done_total >= 0:
			break
	_ok(fake2.done_total == 249 and Economy.cash_cents - cash1 == 249, "cashier scanned and took payment alone")
	_ok(ui.find_children("*", "PaymentPanel", true, false).is_empty(), "no payment UI while the cashier works")
	# --- save and load round trip keeps cash and loose cases
	var cash_before := Economy.cash_cents
	_ok(SaveGame.save_game(UIRoot.slot), "save")
	Economy.earn(12345, "test")
	main._continue()
	await _frames(5)
	_ok(Economy.cash_cents == cash_before, "load restores cash")
	_ok(get_tree().current_scene.find_children("*", "CaseBox", true, false).size() >= 1, "cases respawned after load")
	_ok(co.cashier != null, "cashier still hired after load")
	_finish()


func _finish() -> void:
	print("[itest] %d checks, %d failed" % [checks, fails])
	get_tree().quit(fails)
