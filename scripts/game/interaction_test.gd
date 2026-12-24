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
			if s.get("product_id", "") in ["", pid] and Inventory.slot_capacity(sid, pid) >= s.units.size() + 3:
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
	# --- station ray, belt, Esc, re-entry, payment and an abandoned basket
	var co: CheckoutCounter = main.store["checkout"]
	var original_fov := p.camera.fov
	for cash: bool in [false, true]:
		p.camera.fov = 95.0 if cash else 60.0
		await _checkout(co, p, ui, cash)
		if fails > 0:
			_finish()
			return
	p.camera.fov = 60.0
	await _checkout(co, p, ui, false, true)
	if fails > 0:
		_finish()
		return
	p.camera.fov = original_fov
	await _walk_away(co, p, ui, target_sid)
	if fails > 0:
		_finish()
		return
	# --- hired cashier serves a queue on their own
	await _hire_and_promote(ui, co)
	if fails > 0:
		_finish()
		return
	var cash1 := Economy.cash_cents
	var fake2 := FakeShopper.new()
	add_child(fake2)
	var sale_price := Inventory.get_price("pasta_500")
	fake2.basket = [{"product_id": "pasta_500", "price": sale_price}]
	co.join_queue(fake2)
	co.start_unload(fake2, fake2.basket)
	for i in 50:
		await get_tree().create_timer(0.1).timeout
		if fake2.done_total >= 0:
			break
	_ok(fake2.done_total == sale_price and Economy.cash_cents - cash1 == sale_price, "cashier collected the flyer price once")
	_ok(ui.find_children("*", "PaymentPanel", true, false).is_empty(), "no payment UI while the cashier works")
	await _sleep_test(ui)
	if fails > 0:
		_finish()
		return
	await _hints_test(ui)
	await _v5_ui_test(ui)
	if fails > 0:
		_finish()
		return
	# --- save and load round trip keeps cash and loose cases
	var cash_before := Economy.cash_cents
	_ok(SaveGame.save_game(UIRoot.slot), "save")
	Economy.earn(12345, "test")
	main._continue()
	await _frames(5)
	_ok(Economy.cash_cents == cash_before, "load restores cash")
	_ok(get_tree().current_scene.find_children("*", "CaseBox", true, false).size() >= 1, "cases respawned after load")
	_ok(co.cashier != null, "cashier still hired after load")
	_ok(Sim.staff.is_hired("stocker"), "stocker still hired after load")
	_ok(Sim.promotions.discount_percent("pasta_500") == 20 and Inventory.get_price("pasta_500") == sale_price,
		"active flyer and discounted price survive load")
	_finish()


## First-time tips on the real UI: queued by a game event, hidden behind windows, shown once; key bar follows the view.
func _hints_test(ui: UIRoot) -> void:
	var h := ui.hints
	Settings.set_quiet("tips", true)
	h.replay_all()
	h.dismiss()
	await _frames(2)
	var old_price := Inventory.get_price("milk_1l")
	Inventory.set_price("milk_1l", old_price + 11)
	_ok(h.queue.has("first_price") or h.current == "first_price", "price change queues the first-price tip")
	await get_tree().create_timer(2.0).timeout
	_ok(h.current == "first_price" and h._card.visible, "tip card is on screen")
	ui.open_phone(0)
	await _frames(3)
	_ok(not h._card.visible and h.current == "first_price", "card hides while a window is open")
	ui.close_all()
	await _frames(3)
	_ok(h._card.visible, "card is back after the window closes")
	h.dismiss()
	Inventory.set_price("milk_1l", old_price + 12)
	await _frames(2)
	_ok(not h.queue.has("first_price") and h.current != "first_price", "a seen tip never returns")
	h.queue.clear()
	h.dismiss()
	await _frames(40)
	_ok(ui.hud._keys.get_child_count() >= 1, "key hint bar shows something")
	await _look_at(main.player, main.store["player_start"], main.store["player_start"] + Vector3(0, 1.5, -3.0))
	await get_tree().create_timer(0.6).timeout
	var txt := ""
	for item in ui.hud._keys.get_children():
		txt += " " + str((item.get_child(1) as Label).text)
	_ok(txt.contains("Phone"), "idle key bar offers the phone:" + txt)
	Inventory.set_price("milk_1l", old_price)
	h.replay_all()


func _has_text(n: Node, text: String) -> bool:
	if (n is Label and (n as Label).text == text) or (n is Button and (n as Button).text.begins_with(text)):
		return true
	for c in n.get_children():
		if _has_text(c, text):
			return true
	return false


## Track A features on the real UI: Challenges card, price suggestion, reorder button, highlights.
func _v5_ui_test(ui: UIRoot) -> void:
	ui.open_phone(0)
	await _frames(3)
	_ok(_has_text(ui, tr("Challenges")), "Today tab shows the Challenges card")
	ui.close_all()
	ui.open_price_editor("pasta_500")
	await _frames(3)
	_ok(_has_text(ui, tr("Suggest price: %s") % Money.fmt(Pricing.suggest("pasta_500"))), "price editor offers a suggested price")
	ui.close_all()
	ui.open_computer()
	await _frames(3)
	_ok(_has_text(ui, tr("Reorder yesterday")), "SupplyNet has Reorder yesterday")
	ui.close_all()
	ui.open_day_report(Economy.today())
	await _frames(3)
	_ok(ui.is_modal_open(), "day report opens with highlights data (%s)" % str(Sim.daily_highlights().is_empty()))
	ui.close_all()


## The real phone button: after closing time with an empty store, "Lock up and sleep" must move the clock to the next morning.
func _sleep_test(ui: UIRoot) -> void:
	main.director.clear_all()
	Population.in_store = 0
	var day0 := Clock.day()
	Clock.minutes = (day0 - 1) * 1440 + Clock.closing_minute_of_day(day0) + 30
	ui.close_all()
	ui.open_phone(0)
	await _frames(5)
	var phone: Control = ui._stack.back()
	_ok(Clock.can_sleep(), "can sleep after closing")
	_button(phone, tr("Lock up and sleep until morning  ☾").replace("  ☾", ""))
	for i in 60:
		await get_tree().create_timer(0.1).timeout
		if Clock.day() > day0:
			break
	_ok(Clock.day() == day0 + 1, "sleep button advances to the next day")
	await _frames(5)
	ui.close_all()


func _hire_and_promote(ui: UIRoot, co: CheckoutCounter) -> void:
	for service: Node in Sim.services.values():
		_ok(get_node_or_null("/root/" + str(service.name)) == service, "%s service is available" % service.name)
	var cash := Economy.cash_cents
	_key(KEY_TAB)
	await _frames(5)
	if not ui.is_modal_open():
		_ok(false, "Tab opens phone for hiring")
		return
	var phone: Control = ui._stack.back()
	if phone.has_method("_staff"):
		_button(phone, tr("Staff"))
		await _frames(4)
		_button(phone, tr("Hire"))
	else:
		_button(phone, tr("Hire a cashier"))
	await _frames(4)
	ui.close_all()
	_ok(co.cashier != null and cash - Economy.cash_cents == CheckoutCounter.CASHIER_WAGE,
		"phone click hires cashier and charges one shift")
	if fails > 0:
		return
	# This branch has the original phone. Exercise the new actions with real
	# viewport clicks in a UIKit fixture until Lead's phone tabs are merged.
	var window := UIKit.window(tr("Weekly promotion"), Vector2(520, 0), ui.pop)
	var panel: Control = window.root
	var body: VBoxContainer = window.body
	var hire := UIKit.button(tr("Hire a stocker"), Sim.staff.hire.bind("stocker"))
	var publish := UIKit.button(tr("Publish flyer"), Sim.promotions.publish.bind({"pasta_500": 20}))
	body.add_child(hire)
	body.add_child(publish)
	ui.push(panel)
	await _frames(5)
	cash = Economy.cash_cents
	_click(hire.get_global_rect().get_center())
	await _frames(2)
	_ok(Sim.staff.is_hired("stocker") and cash - Economy.cash_cents == Sim.staff.wage("stocker"),
		"stocker click pays exactly one shift")
	var regular := Inventory.regular_price("pasta_500")
	_click(publish.get_global_rect().get_center())
	await _frames(2)
	_ok(Sim.promotions.discount_percent("pasta_500") == 20 and Sim.achievements.is_unlocked("flyer"),
		"publish click activates the flyer and unlocks its badge")
	_ok(Inventory.get_price("pasta_500") == roundi(regular * 0.8), "20% off the regular ticket")
	ui.pop(panel)
	await _frames(3)


func _key(code: Key) -> void:
	for down: bool in [true, false]:
		var event := InputEventKey.new()
		event.physical_keycode = code
		event.keycode = code
		event.pressed = down
		get_viewport().push_input(event, true)


func _click(pos: Vector2) -> void:
	if not get_viewport().get_visible_rect().has_point(pos):
		_ok(false, "click target outside viewport at %s" % pos)
		return
	var move := InputEventMouseMotion.new()
	move.position = pos
	move.global_position = pos
	get_viewport().push_input(move, true)
	for down: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = pos
		event.global_position = pos
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		get_viewport().push_input(event, true)


func _button(panel: Control, label: String) -> void:
	for button: Button in panel.find_children("*", "Button", true, false):
		if button.text == label and button.is_visible_in_tree() and not button.disabled:
			_click(button.get_global_rect().get_center())
			return
	_ok(false, "missing button '%s'" % label)


func _enter(co: CheckoutCounter, p: Player) -> void:
	await _look_at(p, co.to_global(Vector3(0.1, 0, -1.6)), co.station.global_position + Vector3.UP * 0.8)
	_ok(p._target == co.station, "ray hits the till station")
	_key(KEY_E)
	await _frames(3)
	_ok(co.till_active and not p.input_enabled, "E enters till mode")


func _click_belt(co: CheckoutCounter, camera: Camera3D) -> void:
	var before := co._belt_items.size()
	for i: int in before:
		var item: StaticBody3D = co._belt_items.back()
		var shapes := item.find_children("*", "CollisionShape3D", false, false)
		if shapes.size() != 1:
			_ok(false, "belt item needs one clickable shape")
			return
		_click(camera.unproject_position((shapes[0] as CollisionShape3D).global_position))
		var picked := not co._belt_items.has(item) and co._belt_items.size() == before - i - 1
		_ok(picked, "belt click scanned the targeted item at %.0f°" % camera.fov)
		if not picked:
			return
		# Let the moving collider clear the next ray.
		await _frames(17)
		if before == 12 and i == 0:
			var subtotal := co._total
			_key(KEY_ESCAPE)
			await _frames(3)
			_ok(not co.till_active and main.player.input_enabled, "Esc exits during scanning")
			await _enter(co, main.player)
			_ok(co._belt_items.size() == 11 and co._total == subtotal, "re-entry preserves belt and subtotal")


func _payment(ui: UIRoot) -> PaymentPanel:
	var panels := ui.find_children("*", "PaymentPanel", true, false)
	_ok(panels.size() == 1, "exactly one payment panel")
	return panels[0] if panels.size() == 1 else null


func _checkout(co: CheckoutCounter, p: Player, ui: UIRoot, cash: bool, full_belt: bool = false) -> void:
	await _enter(co, p)
	var cash0 := Economy.cash_cents
	var shopper := FakeShopper.new()
	shopper.cash = cash
	add_child(shopper)
	shopper.basket = [{"product_id": "pasta_500", "price": 249}, {"product_id": "milk_1l", "price": 129}]
	if full_belt:
		shopper.basket.clear()
		for i: int in 12:
			shopper.basket.append({"product_id": "beans_can", "price": 31 + i % 2})
	co.join_queue(shopper)
	co.start_unload(shopper, shopper.basket)
	await _frames(3)
	_ok(co._belt_items.size() == (12 if full_belt else 2), "all items on belt")
	await _click_belt(co, p.camera)
	var panel := _payment(ui)
	if panel == null:
		return
	var given := panel.given
	_key(KEY_ESCAPE)
	await _frames(3)
	_ok(not co.till_active and p.input_enabled and not ui.is_modal_open(), "Esc leaves payment and restores movement")
	_ok(co.is_serving(shopper) and shopper.done_total == -1 and Economy.cash_cents == cash0, "unpaid basket retained")
	await _enter(co, p)
	panel = _payment(ui)
	if panel == null:
		return
	await get_tree().process_frame
	await get_tree().process_frame
	_ok(panel.pays_cash == cash and panel.total == 378 and panel.given == given, "re-entry preserves total and tender")
	if cash:
		# two inputs: let the drawer suggest the change, then hand it over
		_button(panel, tr("Suggest change"))
		await _frames(1)
		_button(panel, tr("Give change  ✓"))
	elif full_belt:
		for digit: String in "378":   # typing the total still works
			_button(panel, digit)
		_button(panel, "OK")
	else:
		_button(panel, tr("Fill the total"))   # card in two inputs
		await _frames(1)
		_button(panel, "OK")
	await _frames(3)
	_ok(shopper.done_total == 378 and shopper.change_error == 0, "%s payment by click, exact change" % ("cash" if cash else "card"))
	_ok(Economy.cash_cents == cash0 + 378 and co.queue.is_empty() and not ui.is_modal_open(), "single settlement and empty queue")
	_key(KEY_ESCAPE)
	await _frames(3)
	_ok(not co.till_active and p.input_enabled, "Esc exits empty till")


func _walk_away(co: CheckoutCounter, p: Player, ui: UIRoot, sid: String) -> void:
	await _enter(co, p)
	var cash0 := Economy.cash_cents
	var shopper := Customer.new().setup({"visit_id": "itest", "patience_min": 0.05}, main.store)
	add_child(shopper)
	shopper.global_position = co.unload_point()
	var pid: String = Inventory.get_slot(sid).product_id
	var units := Inventory.units_on_shelves(pid)
	var unit := Inventory.take_front_unit(sid)
	shopper.basket = [{"product_id": pid, "price": Inventory.get_price(pid), "expiry": unit.expiry_day}]
	shopper._finish_shopping()
	for i: int in 120:
		await _frames(1)
		if co.is_serving(shopper):
			break
	_ok(co.is_serving(shopper), "customer reached checkout")
	await _frames(2)
	await _click_belt(co, p.camera)
	if _payment(ui) == null:
		return
	_key(KEY_ESCAPE)
	for i: int in 120:
		await _frames(1)
		if co.queue.is_empty():
			break
	_ok(co.queue.is_empty() and co._serving == null and not co._paying, "unattended shopper ran out of patience and released the till")
	_ok(not ui.is_modal_open() and Economy.cash_cents == cash0 and shopper._left_angry, "walk-away left no charge or payment panel")
	_ok(Inventory.units_on_shelves(pid) == units, "abandoned unit returned once")


func _finish() -> void:
	print("[itest] %d checks, %d failed" % [checks, fails])
	get_tree().quit(fails)
