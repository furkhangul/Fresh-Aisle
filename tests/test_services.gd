extends "res://tests/test_case.gd"

const SaveTests := preload("res://tests/test_save.gd")
const PASTA := "pasta_500"


func test_wages_per_role_per_shift() -> void:
	var changes := []
	var track := func(role: String, hired: bool) -> void: changes.append([role, hired])
	Sim.staff.staff_changed.connect(track)
	assert_true(not Sim.staff.hire("manager"))
	assert_true(not Sim.staff.dismiss("guard"))
	var total := 0
	for role: String in ["stocker", "cleaner", "guard"]:
		assert_true(Sim.staff.hire(role))
		assert_true(not Sim.staff.hire(role))
		assert_true(Sim.achievements.is_unlocked("hire_" + role))
		total += Sim.staff.wage(role)
	assert_true(Sim.staff.dismiss("cleaner"))
	assert_true(Sim.staff.hire("cleaner"))
	Sim.staff.staff_changed.disconnect(track)
	assert_eq(changes, [["stocker", true], ["cleaner", true], ["guard", true],
		["cleaner", false], ["cleaner", true]])
	assert_eq(Economy.today().expenses.wages, total)
	assert_eq(Economy.cash_cents, 500000 - total)
	Clock.advance(1440 + 360 - Clock.minutes - 1)
	assert_eq(Economy.today().expenses.wages, 0)
	Clock.advance(1)
	assert_eq(Economy.today().expenses.wages, total)
	assert_true(Economy.pay_cashier(10000))
	assert_true(Economy.pay_cashier(10000))
	assert_eq(Economy.today().expenses.wages, total + 10000)


func test_insufficient_credit_blocks_hiring_and_ends_unpaid_shifts() -> void:
	assert_true(Sim.staff.hire("stocker"))
	assert_true(Economy.spend(Economy.cash_cents + 50000, "stock"))
	assert_true(not Sim.staff.hire("cleaner"))
	assert_true(not Sim.incidents.buy_camera())
	assert_true(not Sim.incidents.camera)
	assert_eq(Economy.cash_cents, -50000)
	Clock.advance(1440)
	assert_true(not Sim.staff.is_hired("stocker"))
	assert_eq(Economy.today().expenses.wages, 0)


func test_stocking_preserves_expiry_and_rechecks_case_on_arrival() -> void:
	Inventory.register_slot("milk", "fridge", Vector3.ONE)
	var milk := Inventory.create_case("milk_1l", 4, "backroom")
	assert_eq(Sim.staff.next_restock(), {})
	assert_true(Sim.staff.hire("stocker"))
	assert_eq(Sim.staff.next_restock(), {"case_id": milk, "slot_id": "milk"})
	Inventory.set_case_location(milk, "carried")
	assert_eq(Sim.staff.complete_restock(milk, "milk"), 0)
	assert_eq(Sim.staff.next_restock(), {})
	Inventory.set_case_location(milk, "backroom")
	var events := []
	Sim.staff.restocked.connect(func(box: String, slot: String, count: int) -> void:
		events.append([box, slot, count]), CONNECT_ONE_SHOT)
	Clock.advance(59)
	assert_eq(Inventory.units_on_shelves("milk_1l"), 0)
	Clock.advance(1)
	assert_eq(events, [[milk, "milk", 4]])
	assert_eq(Inventory.get_slot("milk").units, [7, 7, 7, 7])
	assert_eq(Inventory.get_case(milk).units, [])
	Sim.staff.world_driven = true
	var old := Inventory.create_case("milk_1l", 1, "dock")
	Clock.advance(7 * 1440)
	Sim.staff.world_driven = false
	assert_eq(Sim.staff.complete_restock(old, "milk"), 0)
	assert_eq(Inventory.expired_count(old), 1)


func test_spill_cost_slip_cooldown_and_cleaning() -> void:
	var position := Vector3(2, 0, -4)
	var events := []
	Sim.incidents.spill_spawned.connect(func(id: int, at: Vector3) -> void:
		events.append([id, at]), CONNECT_ONE_SHOT)
	Sim.incidents.spill_cleaned.connect(func(id: int) -> void: events.append(id), CONNECT_ONE_SHOT)
	assert_eq(Sim.incidents.spawn_spill(Vector3.INF), 0)
	Inventory.register_slot("dry", "shelf", Vector3.ONE)
	Inventory.place_from_case("dry", Inventory.create_case(PASTA, 1, "floor"), 1)
	_prime_roll("spills", Sim.incidents.DROP_CHANCE)
	var spill := Sim.incidents.try_spill("dry", position)
	assert_true(spill > 0)
	assert_eq(Inventory.units_on_shelves(PASTA), 0)
	assert_eq(Economy.today().waste_cents, Market.unit_cost(PASTA))
	assert_eq(Sim.incidents.spills(), [{"id": spill, "position": position}])
	var stars := Reputation.stars
	assert_true(Sim.incidents.slip(spill))
	assert_true(Reputation.stars < stars)
	stars = Reputation.stars
	assert_true(not Sim.incidents.slip(spill))
	assert_eq(Reputation.stars, stars)
	Clock.advance(Sim.incidents.SLIP_INTERVAL)
	assert_true(Sim.incidents.slip(spill))
	assert_true(Sim.staff.hire("cleaner"))
	Clock.advance(480 - Clock.minutes)
	assert_eq(events, [[spill, position], spill])
	assert_eq(Sim.incidents.spills(), [])
	assert_true(not Sim.incidents.clean_spill(spill))
	assert_true(not Sim.incidents.slip(spill))
	assert_true(Sim.achievements.is_unlocked("clean_spill"))


## Position the seeded stream just before a successful roll. The simulation
## still performs the draw, so incidental RNG changes cannot make tests flaky.
func _prime_roll(stream: String, chance: float) -> void:
	var rng := Sim.rng(stream)
	for i: int in 10000:
		var before := rng.state
		if rng.randf() < chance:
			rng.state = before
			return
	assert_true(false, "Could not find a qualifying roll for " + stream)


func test_theft_grace_period_guard_and_camera() -> void:
	Inventory.register_slot("dry", "shelf", Vector3.ONE)
	Inventory.place_from_case("dry", Inventory.create_case(PASTA, 3, "floor"), 3)
	var events := []
	var track := func(visit: String, product: String, stopped: bool) -> void:
		events.append([visit, product, stopped])
	Sim.incidents.theft_attempt.connect(track)
	_prime_roll("theft", Sim.incidents.THEFT_CHANCE)
	assert_true(not Sim.incidents.try_theft("early", "dry"))
	Clock.advance(14 * 1440)
	_prime_roll("theft", Sim.incidents.THEFT_CHANCE)
	assert_true(Sim.incidents.try_theft("lost", "dry"))
	assert_eq(Inventory.units_on_shelves(PASTA), 2)
	assert_true(not Sim.achievements.is_unlocked("stop_theft"))
	assert_true(Sim.staff.hire("guard"))
	_prime_roll("theft", Sim.incidents.THEFT_CHANCE)
	assert_true(not Sim.incidents.try_theft("guarded", "dry"))
	assert_true(Sim.achievements.is_unlocked("stop_theft"))
	assert_true(Sim.staff.dismiss("guard"))
	var cash := Economy.cash_cents
	assert_true(Sim.incidents.buy_camera())
	assert_true(not Sim.incidents.buy_camera())
	assert_eq(Economy.cash_cents, cash - Sim.incidents.CAMERA_COST)
	_prime_roll("theft", Sim.incidents.THEFT_CHANCE)
	assert_true(not Sim.incidents.try_theft("recorded", "dry"))
	Sim.incidents.theft_attempt.disconnect(track)
	assert_eq(events, [["lost", PASTA, false], ["guarded", PASTA, true], ["recorded", PASTA, true]])
	assert_eq(Inventory.units_on_shelves(PASTA), 2)
	assert_eq(Economy.today().waste_cents, Market.unit_cost(PASTA))


func test_loan_cash_flow_interest_and_repayment() -> void:
	var balances := []
	var track := func(balance: int) -> void: balances.append(balance)
	Sim.bank.loan_changed.connect(track)
	assert_true(not Sim.bank.borrow(-500))
	assert_true(not Sim.bank.borrow(1000))
	assert_true(Sim.bank.borrow(200000))
	assert_true(not Sim.bank.borrow(500000))
	assert_true(not Sim.bank.repay(0))
	assert_true(not Sim.bank.repay(200001))
	assert_eq(Sim.bank.daily_interest(), 214)
	assert_true(Sim.bank.repay(60000))
	assert_eq(Economy.cash_cents, 640000)
	assert_eq(Economy.xp, 0)
	assert_eq(Economy.today().net_profit, 0)
	assert_eq(Sim.bank.daily_interest(), 150)
	var reports := []
	Economy.day_report_ready.connect(func(report: Dictionary) -> void:
		reports.append(report), CONNECT_ONE_SHOT)
	Clock.advance(1439 - Clock.minutes)
	assert_eq(reports[0].expenses.interest, 150)
	assert_eq(reports[0].net_profit, -150 - reports[0].expenses.rent - reports[0].expenses.utilities)
	var cash := Economy.cash_cents
	Sim.bank.charge_interest(Clock.day())
	assert_eq(Economy.cash_cents, cash)
	Clock.advance(1)
	assert_true(Sim.bank.repay(140000))
	Sim.bank.loan_changed.disconnect(track)
	assert_eq(balances, [200000, 140000, 0])
	assert_eq(Sim.bank.daily_interest(), 0)
	assert_true(Sim.achievements.is_unlocked("repaid"))
	assert_true(Sim.bank.borrow(500000))
	assert_true(Economy.spend(Economy.cash_cents, "stock"))
	assert_true(not Sim.bank.repay(500000))
	assert_eq(Sim.bank.principal, 500000)


func test_achievements_unlock_once_for_sales_and_daily_report() -> void:
	var unlocked := []
	var track := func(id: String) -> void: unlocked.append(id)
	Sim.achievements.achievement_unlocked.connect(track)
	var rows := Sim.achievements.all()
	assert_eq(rows.size(), 25)
	for row: Dictionary in rows:
		assert_true(not row.name.is_empty() and not row.description.is_empty(), row.id)
	assert_eq(Sim.achievements.unlocked(), {})
	for i: int in 50:
		Economy.record_sale(PASTA, 2, 1000, 100)
		Economy.record_customer()
	assert_eq(unlocked.count("first_sale"), 1)
	assert_eq(Sim.achievements.unlocked().first_sale, Clock.minutes)
	assert_true(Sim.achievements.is_unlocked("sales_1000"))
	assert_true(not Sim.achievements.is_unlocked("sales_10000"))
	Clock.advance(1439 - Clock.minutes)
	Sim.achievements.achievement_unlocked.disconnect(track)
	for id: String in ["customers_50", "items_100", "profit", "no_waste"]:
		assert_eq(unlocked.count(id), 1, id)


func test_service_save_round_trip_and_invalid_payloads() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	assert_true(Sim.staff.hire("guard"))
	assert_true(Sim.incidents.buy_camera())
	var spill := Sim.incidents.spawn_spill(Vector3(1, 0, 2))
	assert_true(Sim.incidents.slip(spill))
	assert_true(Sim.bank.borrow(500000))
	assert_true(Sim.bank.repay(10000))
	var cash := Economy.cash_cents
	var before := [Sim.staff.to_save(), Sim.incidents.to_save(), Sim.bank.to_save(), Sim.achievements.to_save()]
	assert_true(SaveGame.save_game(slot))
	Sim.new_game(91)
	assert_true(not Sim.incidents.camera and Sim.incidents.spills().is_empty())
	assert_true(not Sim.staff.is_hired("guard"))
	assert_eq(Sim.bank.principal, 0)
	assert_eq(Sim.achievements.unlocked(), {})
	assert_true(SaveGame.load_game(slot))
	files._cleanup("user://save_%d.json" % slot)
	assert_eq([Sim.staff.to_save(), Sim.incidents.to_save(), Sim.bank.to_save(), Sim.achievements.to_save()], before)
	assert_true(not Sim.incidents.slip(spill))
	assert_true(Sim.incidents.spawn_spill(Vector3.ZERO) > spill)
	assert_true(Sim.staff.dismiss("guard"))
	assert_true(Sim.staff.hire("guard"))
	assert_eq(Economy.cash_cents, cash)
	assert_true(not Sim.staff.validate_save({"hired": {"invalid": true}}))
	assert_true(not Sim.incidents.validate_save({"camera": true, "next_id": 1, "spills": {1: {}}}))
	assert_true(not Sim.bank.validate_save({"principal": 500000, "apr_percent": 6, "charged_day": 0}))
	assert_true(not Sim.achievements.validate_save({"unlocked": {"invalid": 420}}))


func test_invalid_service_dates_are_atomic_and_legacy_saves_reset_services() -> void:
	var files := SaveTests.new()
	var slot := files._unused_slot()
	var path := "user://save_%d.json" % slot
	var legacy := files._snapshot()
	legacy.SaveGame = {}
	legacy.Economy.erase("paid_days")
	assert_true(Sim.staff.hire("guard"))
	assert_true(Sim.bank.borrow(200000))
	var spill := Sim.incidents.spawn_spill(Vector3.ONE)
	var before := files._snapshot()
	for defect: String in ["loan", "badge", "slip", "missing"]:
		var state := before.duplicate(true)
		state.Sim.seed = 100
		match defect:
			"loan": state.SaveGame.Bank.charged_day = Clock.day() + 1
			"badge": state.SaveGame.Achievements.unlocked.hire_guard = Clock.minutes + 1
			"slip": state.SaveGame.Incidents.spills[spill].next_slip = Clock.minutes + 100
			"missing": state.SaveGame.erase("Staff")
		files._write(path, {"systems": state, "providers": {}})
		assert_true(not SaveGame.load_game(slot), defect)
		assert_eq(files._snapshot(), before, defect)
	files._write(path, {"systems": legacy, "providers": {}})
	assert_true(SaveGame.load_game(slot))
	files._cleanup(path)
	assert_eq(Sim.bank.principal, 0)
	assert_true(not Sim.staff.is_hired("guard"))
	assert_true(Sim.incidents.spills().is_empty())
	assert_true(Sim.achievements.unlocked().is_empty())


func test_virtual_theft_releases_visit_without_checkout_or_review() -> void:
	Clock.advance(14 * Clock.DAY)
	var entry: Dictionary = Population.to_save().queue[0]
	var pid: String = entry.visit.list[0].product_id
	Inventory.register_slot("first", Catalog.get_product(pid).shelf_type, Vector3.ONE)
	Inventory.place_from_case("first", Inventory.create_case(pid, 1, "dock"), 1)
	_prime_roll("theft", Sim.incidents.THEFT_CHANCE)
	Clock.advance(entry.time - Clock.minutes)
	Population.resolve_virtual(entry.visit)
	Population.release_visit(entry.visit.visit_id)
	assert_true(not Population.is_active(entry.visit.visit_id))
	assert_eq(Population.in_store, 0)
	assert_eq(Inventory.units_on_shelves(pid), 0)
	assert_eq(Economy.today().waste_cents, Market.unit_cost(pid))
	assert_eq(Economy.today().customers, 0)
	assert_eq(Economy.today().revenue, 0)
	assert_eq(Reputation.reviews(), [])
