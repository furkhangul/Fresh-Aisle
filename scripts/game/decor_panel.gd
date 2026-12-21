class_name DecorPanel
extends RefCounted
## The decoration catalogue window (design board in the back room).


func open(ui: UIRoot, decor: StoreDecor) -> void:
	var w := UIKit.window(tr("Decorate the store"), Vector2(640, 0), func() -> void: ui.pop())
	var body: VBoxContainer = w["body"]
	body.add_child(UIKit.muted(tr("Changes are free and saved with your game.")))
	var edit := LineEdit.new()
	edit.text = decor.store_name
	edit.max_length = StoreDecor.MAX_NAME
	edit.placeholder_text = tr("Store name")
	edit.text_changed.connect(func(t: String) -> void: decor.set_name_text(t))
	body.add_child(_row(tr("Store name"), edit))
	body.add_child(_picker(tr("Sign style"), StoreDecor.SIGNS, decor.sign_style, func(i: int) -> void:
		decor.sign_style = i
		decor.apply()))
	body.add_child(_picker(tr("Wall paint"), StoreDecor.WALLS, decor.wall, func(i: int) -> void:
		decor.wall = i
		decor.apply()))
	body.add_child(_picker(tr("Floor tiles"), StoreDecor.FLOORS, decor.floor_i, func(i: int) -> void:
		decor.floor_i = i
		decor.apply()))
	var posters: Array = []
	for n: String in StoreDecor.POSTER_NAMES:
		posters.append([n])
	body.add_child(_picker(tr("Poster by the entrance"), posters, decor.poster_b, func(i: int) -> void:
		decor.poster_b = i
		decor.apply()))
	body.add_child(_picker(tr("Poster on the east wall"), posters, decor.poster_a, func(i: int) -> void:
		decor.poster_a = i
		decor.apply()))
	ui.push(w["root"], true)


func _row(title: String, c: Control) -> Control:
	var h := UIKit.hbox(UIKit.S3)
	var l := UIKit.label(title, UIKit.T_BODY, UIKit.INK, true)
	l.custom_minimum_size.x = 200
	h.add_child(l)
	c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(c)
	return h


func _picker(title: String, options: Array, current: int, on_pick: Callable) -> Control:
	var ob := OptionButton.new()
	for o: Array in options:
		ob.add_item(tr(String(o[0])))
	ob.selected = current
	ob.item_selected.connect(func(i: int) -> void:
		Sfx.play("item_pick_1", Vector3.INF, -8.0)
		on_pick.call(i))
	return _row(title, ob)


## Never called: gives the string extractor the literals that are looked up dynamically above.
func _i18n_keys() -> Array[String]:
	return [tr("Cream"), tr("Mint"), tr("Sky"), tr("Peach"), tr("Sand"), tr("Soft grey"),
			tr("Classic white"), tr("Warm sand"), tr("Slate"), tr("Fresh mint"), tr("Terracotta"),
			tr("Fresh green"), tr("Navy"), tr("Cherry"), tr("Charcoal & gold"),
			tr("Fresh produce"), tr("Low prices"), tr("We're hiring"), tr("Spring"), tr("Summer"), tr("Autumn"), tr("Winter")]
