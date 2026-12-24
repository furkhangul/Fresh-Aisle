class_name Hints
extends Control
## First-time tips. The first time the player does something new, one small card slides in on the
## left (icon, one or two short sentences, "Got it"). Tips are triggered by game signals, never by
## timers alone. Rules: one card at a time, extra tips wait in a queue, nothing shows while a window
## is open or in a menu, and every tip is shown once per player (saved in settings as "tips_seen").
## Settings: "Show tips" turns the whole system off, "Replay all tips" forgets what was seen.

signal shown(id: String)
signal dismissed(id: String)

const MIN_GAP := 1.5            # seconds between two cards
const FADE := 0.2
## Tips the first-day tutorial already explains: marked as seen without showing a card while it runs.
const TUTORIAL_COVERED := ["first_case", "first_shelf"]

var ui: UIRoot
var player: Player
## Tests set this to false so a test run never writes the player's settings file.
var persist := true
## Tests can force "a window is open".
var force_blocked := false
var seen: Dictionary = {}
var queue: Array[String] = []
var current := ""
var _card: PanelContainer
var _icon_slot: Control
var _text: Label
var _gap := 0.0
var _left := 0.0


## Every tip in the order it is likely to be met: {id, icon, text}. The texts go through
## TranslationServer so the string extractor sees them.
static func catalog() -> Array[Dictionary]:
	var t := TranslationServer
	return [
		{"id": "first_case", "icon": "case", "text": t.translate("Cases hold your stock. Carry one to a shelf of the same kind. [G] drops it.")},
		{"id": "first_shelf", "icon": "shelf", "text": t.translate("Shelf stocked! Hold [E] to keep placing items. [RMB] takes one back.")},
		{"id": "first_price", "icon": "price", "text": t.translate("The price you set is what customers pay. Too high and they walk away, too low and you earn less. The market price is a fair start.")},
		{"id": "first_order", "icon": "order", "text": t.translate("Order placed! It arrives on the back-room pallet at 07:00 the next day. Express costs extra.")},
		{"id": "first_delivery", "icon": "delivery", "text": t.translate("A delivery arrived. Pick up the cases on the back-room pallet and stock your shelves.")},
		{"id": "first_open", "icon": "open", "text": t.translate("The store is open. Customers fill their baskets and queue at the till. Stand behind it and press [E] to serve them.")},
		{"id": "first_till", "icon": "till", "text": t.translate("At the till: click each item on the belt to scan it, then take the payment. [Esc] leaves the till.")},
		{"id": "first_scan", "icon": "scan", "text": t.translate("Scanned! Keep clicking items until the belt is empty.")},
		{"id": "first_payment", "icon": "payment", "text": t.translate("Card payments only need the total confirmed. Customers do not like to wait.")},
		{"id": "first_change", "icon": "change", "text": t.translate("Cash payments need change. \"Suggest change\" fills it in for you, then give it to finish.")},
		{"id": "first_sale", "icon": "sale", "text": t.translate("Your first sale! Your money is at the top of the screen. Bills are paid when the day ends.")},
		{"id": "first_spill", "icon": "spill", "text": t.translate("A spill! Customers can slip on it. Walk up to it and press [E] to clean it.")},
		{"id": "first_expiry", "icon": "expiry", "text": t.translate("Some food went off. Fresh items expire, so sell older stock first or lower its price.")},
		{"id": "first_theft", "icon": "theft", "text": t.translate("Someone tried to steal! A security camera makes thieves think twice.")},
		{"id": "first_hire", "icon": "hire", "text": t.translate("You hired someone. Wages are paid every day, so keep an eye on your cash.")},
		{"id": "first_level", "icon": "level", "text": t.translate("Level up! New products unlock as your store grows. Order them in SupplyNet.")},
		{"id": "first_loan", "icon": "loan", "text": t.translate("A loan gives you cash now but costs interest every day. Repay it from your phone when you can.")},
		{"id": "first_holiday", "icon": "holiday", "text": t.translate("A holiday! Shoppers want different things on special days. Check what sells and stock up.")},
		{"id": "first_rain", "icon": "rain", "text": t.translate("Rainy day! Fewer shoppers come, but umbrellas and soup sell better.")},
		{"id": "first_season", "icon": "season", "text": t.translate("A new season. What people buy changes with the season and the weather.")},
		{"id": "first_flyer", "icon": "flyer", "text": t.translate("Your flyer is out. The discounted products bring in more shoppers until it expires.")},
		{"id": "first_expand", "icon": "expand", "text": t.translate("The store got bigger! There is room for more shelves now.")},
		{"id": "first_day_end", "icon": "day", "text": t.translate("Day over! Sleep from your phone [Tab] to start the next morning. [F5] saves the game.")},
		{"id": "first_low_stock", "icon": "alert", "text": t.translate("A shelf is almost empty. Restock it from the back room before customers walk away.")},
		{"id": "first_challenge", "icon": "challenge", "text": t.translate("Daily challenge complete! Each one pays a small reward. Check them on the Today tab of your phone.")},
		{"id": "first_wish", "icon": "wish", "text": t.translate("Customers asked for something you do not sell. Your phone keeps a short wish list.")},
	]


static func ids() -> PackedStringArray:
	var out := PackedStringArray()
	for e in catalog():
		out.append(str(e["id"]))
	return out


static func entry(id: String) -> Dictionary:
	for e in catalog():
		if e["id"] == id:
			return e
	return {}


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _ready() -> void:
	if ui != null:
		theme = UIKit.theme()
	process_mode = Node.PROCESS_MODE_ALWAYS
	if OS.get_cmdline_user_args().has("--autostart"):
		persist = false   # automated runs (tests, bot, layout) never read or write the player's seen tips
	else:
		_load_seen()
	_build_card()
	_connect_signals()


func bind(p_ui: UIRoot, p_player: Player) -> Hints:
	ui = p_ui
	player = p_player
	return self


func _load_seen() -> void:
	seen.clear()
	for id: Variant in (Settings.get_v("tips_seen", []) as Array):
		seen[str(id)] = true


func _save_seen() -> void:
	if not persist:
		return
	Settings.set_quiet("tips_seen", seen.keys())
	Settings.save()


# ---------------- logic ----------------
func enabled() -> bool:
	return bool(Settings.get_v("tips", true))


func is_seen(id: String) -> bool:
	return seen.has(id)


## Ask for a tip. Ignored when tips are off, in a menu, already seen or already waiting.
func trigger(id: String) -> void:
	if not enabled() or seen.has(id) or queue.has(id) or current == id or entry(id).is_empty():
		return
	if ui != null and ui.in_menu:
		return
	if id in TUTORIAL_COVERED and ui != null and ui.tutorial != null and ui.tutorial.active():
		seen[id] = true
		_save_seen()
		return
	queue.append(id)


## True when no card may be on screen right now (a window is open, a menu, or tips are off).
func blocked() -> bool:
	if force_blocked or not enabled():
		return true
	return ui != null and (ui.in_menu or ui.is_modal_open())


## Advance by `delta` seconds: show the next queued tip when allowed, hide the current one when its time is up.
func pump(delta: float) -> void:
	if not enabled():
		queue.clear()
		if current != "":
			_hide_current()
		return
	var is_blocked := blocked()
	if current != "":
		_card.visible = not is_blocked
		if not is_blocked:
			_left -= delta
			if _left <= 0.0:
				dismiss()
		return
	_gap = maxf(0.0, _gap - delta)
	if is_blocked or queue.is_empty() or _gap > 0.0:
		return
	_show(queue.pop_front())


func dismiss() -> void:
	if current == "":
		return
	var id := current
	_hide_current()
	_gap = MIN_GAP
	dismissed.emit(id)


func _hide_current() -> void:
	current = ""
	if _card:
		_card.visible = false


func _show(id: String) -> void:
	var e := entry(id)
	current = id
	seen[id] = true
	_save_seen()
	_left = reading_time(str(e["text"]))
	_text.text = str(e["text"])
	UIKit.clear(_icon_slot)
	_icon_slot.add_child(Icons.rect(str(e["icon"]), 44))
	_card.visible = true
	_card.reset_size()
	if not Settings.reduced_motion() and is_inside_tree():
		_card.modulate.a = 0.0
		_card.create_tween().tween_property(_card, "modulate:a", 1.0, FADE)
	else:
		_card.modulate.a = 1.0
	if Sfx.has("tip_pop"):
		Sfx.play("tip_pop", Vector3.INF, -8.0, 0.0)
	else:
		Sfx.play("ui_click", Vector3.INF, -10.0, 0.0)
	shown.emit(id)


## Seconds a card stays: long enough to read, never less than 6.
static func reading_time(text: String) -> float:
	return clampf(3.0 + float(text.length()) * 0.07, 6.0, 14.0)


## "Replay all tips": forget everything that was seen and drop anything waiting.
func replay_all() -> void:
	seen.clear()
	queue.clear()
	if current != "":
		_hide_current()
	_save_seen()


## Screenshot and layout tools: show a tip right now, whatever is queued.
func preview(id: String) -> void:
	if current != "":
		_hide_current()
	force_blocked = false
	_show(id)


func seen_count() -> int:
	return seen.size()


func _process(delta: float) -> void:
	pump(delta)


func _unhandled_input(event: InputEvent) -> void:
	if current != "" and _card.visible and event is InputEventKey and event.pressed and not event.echo:
		var k := (event as InputEventKey).keycode
		if k == KEY_ENTER or k == KEY_KP_ENTER:
			get_viewport().set_input_as_handled()
			dismiss()


# ---------------- card ----------------
func _build_card() -> void:
	_card = PanelContainer.new()
	var sb := UIKit.dark_pill(0.86, 14)
	sb.set_content_margin_all(UIKit.S3)
	sb.border_color = UIKit.GOLD
	sb.border_width_left = 5
	_card.add_theme_stylebox_override("panel", sb)
	_card.anchor_top = 0.45
	_card.anchor_bottom = 0.45
	_card.offset_left = 24
	_card.grow_vertical = Control.GROW_DIRECTION_END
	_card.mouse_filter = Control.MOUSE_FILTER_IGNORE   # clicks reach the till; only "Got it" takes the mouse
	_card.visible = false
	var row := UIKit.hbox(UIKit.S3)
	_icon_slot = Control.new()
	_icon_slot.custom_minimum_size = Vector2(44, 44)
	_icon_slot.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	_icon_slot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(_icon_slot)
	var col := UIKit.vbox(UIKit.S2)
	col.add_child(UIKit.label(tr("Tip"), UIKit.T_CAPTION, UIKit.GOLD, true))
	_text = UIKit.wrapl(UIKit.label("", UIKit.T_BODY - 1, Color.WHITE), 270)
	col.add_child(_text)
	var foot := UIKit.hbox(UIKit.S2)
	var ok := UIKit.button(tr("Got it"), dismiss, 0, "secondary")
	ok.focus_mode = Control.FOCUS_NONE
	foot.add_child(ok)
	foot.add_child(UIKit.label("[Enter]", UIKit.T_CAPTION - 1, Color(1, 1, 1, 0.6)))
	col.add_child(foot)
	row.add_child(col)
	_card.add_child(row)
	add_child(_card)


func _notification(what: int) -> void:
	if what == NOTIFICATION_TRANSLATION_CHANGED and is_node_ready() and current != "":
		_text.text = str(entry(current).get("text", ""))


# ---------------- triggers (existing game signals) ----------------
func _connect_signals() -> void:
	Inventory.case_changed.connect(func(id: String) -> void:
		if str(Inventory.get_case(id).get("location", "")) == "carried":
			trigger("first_case"))
	Inventory.slot_changed.connect(func(_s: String) -> void:
		if player != null and is_instance_valid(player) and player.carried != null:
			trigger("first_shelf"))
	Inventory.price_changed.connect(func(_p: String, _c: int) -> void: trigger("first_price"))
	Orders.order_placed.connect(func(_o: Dictionary) -> void: trigger("first_order"))
	Orders.delivery_arrived.connect(func(_o: String, _ids: PackedStringArray) -> void: trigger("first_delivery"))
	Clock.store_opened.connect(func() -> void: trigger("first_open"))
	Clock.season_changed.connect(func(_s: int) -> void: trigger("first_season"))
	Clock.day_started.connect(func(_d: int) -> void:
		if not Market.calendar().is_empty():
			trigger("first_holiday"))
	Economy.cash_changed.connect(func(_c: int, _d: int, reason: String) -> void:
		if reason == "sales":
			trigger("first_sale"))
	Economy.level_up.connect(func(_l: int) -> void: trigger("first_level"))
	Economy.day_report_ready.connect(func(r: Dictionary) -> void:
		if int(r.get("waste_cents", 0)) > 0:
			trigger("first_expiry")
		trigger("first_day_end"))
	Weather.weather_changed.connect(func(w: Dictionary) -> void:
		if str(w.get("kind", "")) == "rain":
			trigger("first_rain"))
	Sim.staff.staff_changed.connect(func(_r: String, hired: bool) -> void:
		if hired:
			trigger("first_hire"))
	Sim.bank.loan_changed.connect(func(p: int) -> void:
		if p > 0:
			trigger("first_loan"))
	Sim.promotions.flyer_published.connect(func(_d: Dictionary) -> void: trigger("first_flyer"))
	Sim.expansion.stage_bought.connect(func(_s: int) -> void: trigger("first_expand"))
	Sim.low_stock_changed.connect(func() -> void:
		if not Sim.low_stock().is_empty():
			trigger("first_low_stock"))
	Sim.challenges.completed.connect(func(_i: String, _c: int) -> void: trigger("first_challenge"))
	Sim.wishes.changed.connect(func() -> void:
		if not Sim.wishes.top(1).is_empty():
			trigger("first_wish"))
	Sim.incidents.spill_spawned.connect(func(_i: int, _p: Vector3) -> void: trigger("first_spill"))
	Sim.incidents.theft_attempt.connect(func(_v: String, _p: String, _s: bool) -> void: trigger("first_theft"))


## Till signals come from the checkout counter, which main.gd owns.
func connect_checkout(co: CheckoutCounter) -> void:
	co.till_mode_changed.connect(func(on: bool) -> void:
		if on:
			trigger("first_till"))
	co.scanned.connect(func(_p: String, _pr: int, _t: int) -> void: trigger("first_scan"))
	co.payment_requested.connect(func(_t: int, cash: bool, _g: int) -> void:
		trigger("first_change" if cash else "first_payment"))
