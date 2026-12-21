class_name NewGameScreen
extends RefCounted
## New Game window (store name, difficulty, sandbox, save slot) and the Load window (slot picker).

const SANDBOX_CASH := [500000, 2500000, 10000000, 50000000]


## One-line summary of a save slot row from SaveGame.slots().
static func slot_summary(row: Dictionary) -> String:
	if not bool(row.get("exists", false)):
		return TranslationServer.translate("Empty slot")
	if not bool(row.get("valid", false)):
		return TranslationServer.translate("Save file damaged")
	var parts := PackedStringArray()
	var nm := str(row.get("store_name", ""))
	if nm != "":
		parts.append(nm)
	parts.append(TranslationServer.translate("Day %d") % int(row.get("day", 1)))
	parts.append(Money.fmt(int(row.get("cash_cents", 0))))
	parts.append(TranslationServer.translate("Level %d") % int(row.get("level", 1)))
	parts.append(UIV4.playtime(int(row.get("playtime_seconds", 0))))
	var line := "  ·  ".join(parts)
	var tag := UIV4.difficulty_name(str(row.get("difficulty", "normal")))
	if bool(row.get("sandbox", false)):
		tag += " · " + TranslationServer.translate("Sandbox")
	return line + "\n" + tag


## A selectable card-button. `group` makes the set exclusive; the chosen one looks "on".
static func choice(text: String, group: ButtonGroup, on_pick: Callable, selected := false) -> Button:
	var b := Button.new()
	b.text = text
	b.toggle_mode = true
	b.button_group = group
	b.focus_mode = Control.FOCUS_ALL
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	b.custom_minimum_size = Vector2(0, 62)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	var restyle := func(on: bool) -> void: b.theme_type_variation = "NavButtonOn" if on else "NavButton"
	restyle.call(selected)
	b.toggled.connect(func(on: bool) -> void:
		restyle.call(on)
		if on:
			Sfx.play("ui_click", Vector3.INF, -8.0, 0.0)
			on_pick.call())
	b.button_pressed = selected
	return b


static func open_new(ui: UIRoot) -> void:
	var w := UIKit.window(TranslationServer.translate("New store"), Vector2(960, 0), func() -> void: ui.pop())
	var body: VBoxContainer = w["body"]
	var cols := UIKit.hbox(UIKit.S4)
	body.add_child(cols)
	var left := UIKit.vbox(UIKit.S3)
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.size_flags_stretch_ratio = 1.15
	var right := UIKit.vbox(UIKit.S3)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cols.add_child(left)
	cols.add_child(right)
	var state := {"difficulty": "normal", "sandbox": false, "cash": SANDBOX_CASH[1], "slot": clampi(UIRoot.slot, 0, UIV4.MAX_SLOTS - 1)}
	var slot_rows := UIV4.slots()
	for i in slot_rows.size():   # default to the first empty slot
		if not bool(slot_rows[i].get("exists", false)):
			state["slot"] = i
			break

	# --- store name
	var name_card := UIKit.card(UIKit.S3 + 2)
	var nv := UIKit.vbox(UIKit.S2)
	name_card.add_child(nv)
	nv.add_child(UIKit.heading(TranslationServer.translate("Store name"), UIKit.T_BODY + 1))
	var name_edit := LineEdit.new()
	name_edit.text = "Fresh Aisle"
	name_edit.max_length = 24
	name_edit.placeholder_text = TranslationServer.translate("Name your store")
	nv.add_child(name_edit)
	left.add_child(name_card)

	# --- difficulty
	var diff_card := UIKit.card(UIKit.S3 + 2)
	var dv := UIKit.vbox(UIKit.S2)
	diff_card.add_child(dv)
	dv.add_child(UIKit.heading(TranslationServer.translate("Difficulty"), UIKit.T_BODY + 1))
	var cash_note := UIKit.muted("")
	var group := ButtonGroup.new()
	var refresh_note := func() -> void:
		var cash: int = int(state["cash"]) if bool(state["sandbox"]) else UIV4.start_cash(str(state["difficulty"]))
		cash_note.text = TranslationServer.translate("You start with %s.") % Money.fmt(cash)
	for id: String in UIV4.DIFFICULTIES:
		var desc := ""
		match id:
			"relaxed": desc = TranslationServer.translate("More starting cash, 25% lower rent and bills.")
			"normal": desc = TranslationServer.translate("The intended experience.")
			"hard": desc = TranslationServer.translate("Less cash, 25% higher rent and bills.")
		var b := choice("%s\n%s" % [UIV4.difficulty_name(id), desc], group, func() -> void:
			state["difficulty"] = id
			refresh_note.call(), id == "normal")
		dv.add_child(b)
	dv.add_child(cash_note)
	left.add_child(diff_card)

	# --- sandbox
	var sb_card := UIKit.card(UIKit.S3 + 2)
	var sv := UIKit.vbox(UIKit.S2)
	sb_card.add_child(sv)
	var sandbox := CheckBox.new()
	sandbox.text = TranslationServer.translate("Sandbox: you cannot go bankrupt")
	sv.add_child(sandbox)
	var cash_row := UIKit.hbox(UIKit.S2)
	cash_row.add_child(UIKit.label(TranslationServer.translate("Start cash"), UIKit.T_BODY, UIKit.MUTED))
	var cash_pick := OptionButton.new()
	for c: int in SANDBOX_CASH:
		cash_pick.add_item(UIKit.dollars(c))
	cash_pick.selected = 1
	cash_pick.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cash_pick.item_selected.connect(func(i: int) -> void:
		state["cash"] = SANDBOX_CASH[i]
		refresh_note.call())
	cash_row.add_child(cash_pick)
	cash_row.visible = false
	sv.add_child(cash_row)
	sandbox.toggled.connect(func(on: bool) -> void:
		state["sandbox"] = on
		cash_row.visible = on
		refresh_note.call())
	left.add_child(sb_card)
	refresh_note.call()

	# --- slot picker
	var slot_card := UIKit.card(UIKit.S3 + 2)
	var slv := UIKit.vbox(UIKit.S2)
	slot_card.add_child(slv)
	slv.add_child(UIKit.heading(TranslationServer.translate("Save slot"), UIKit.T_BODY + 1))
	var warn := UIKit.wrapl(UIKit.label("", UIKit.T_CAPTION + 1, UIKit.RED))
	var sgroup := ButtonGroup.new()
	var update_warn := func() -> void:
		var occupied: bool = bool(slot_rows[int(state["slot"])].get("exists", false))
		warn.text = TranslationServer.translate("This slot already has a store. Starting here will replace it.") if occupied else ""
		warn.visible = occupied
	for i in slot_rows.size():
		var row: Dictionary = slot_rows[i]
		slv.add_child(choice("%s\n%s" % [TranslationServer.translate("Slot %d") % (i + 1), slot_summary(row)], sgroup, func() -> void:
			state["slot"] = i
			update_warn.call(), i == int(state["slot"])))
	slv.add_child(warn)
	update_warn.call()
	right.add_child(slot_card)
	right.add_child(UIKit.spacer_v())

	var start := UIKit.button(TranslationServer.translate("Open the store  →"), func() -> void:
		var go := func() -> void:
			UIRoot.slot = int(state["slot"])
			var opts := {"difficulty": state["difficulty"], "sandbox": state["sandbox"], "store_name": name_edit.text.strip_edges()}
			if bool(state["sandbox"]):
				opts["start_cash_cents"] = int(state["cash"])
			UIV4.configure_new_game(opts)
			ui.pop()
			ui.new_game_requested.emit()
		if bool(slot_rows[int(state["slot"])].get("exists", false)):
			ui.confirm(TranslationServer.translate("Start over? Your current store will be replaced when you next save."), go)
		else:
			go.call())
	start.custom_minimum_size.y = 52
	right.add_child(start)
	ui.push(w["root"], false, func() -> void: open_new(ui))
	name_edit.grab_focus.call_deferred()


## Load window: pick one of the three slots.
static func open_load(ui: UIRoot) -> void:
	var w := UIKit.window(TranslationServer.translate("Continue"), Vector2(640, 0), func() -> void: ui.pop())
	var body: VBoxContainer = w["body"]
	body.add_child(UIKit.muted(TranslationServer.translate("Choose a store to continue.")))
	var first: Button = null
	var rows := UIV4.slots()
	for i in rows.size():
		var row: Dictionary = rows[i]
		var ok := bool(row.get("valid", false))
		var b := UIKit.button("%s\n%s" % [TranslationServer.translate("Slot %d") % (i + 1), slot_summary(row)], func() -> void:
			UIRoot.slot = i
			ui.pop()
			ui.continue_requested.emit(), 0, "secondary")
		b.disabled = not ok
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size = Vector2(0, 66)
		b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		if ok and first == null:
			first = b
		body.add_child(b)
	ui.push(w["root"], false, func() -> void: open_load(ui))
	if first:
		first.grab_focus.call_deferred()
