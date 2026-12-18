extends SceneTree
## Run from a cold checkout without preloaded scenes or an editor class cache.

func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var script: GDScript = load("res://tests/year_store.gd")
	if script == null or not script.can_instantiate():
		quit(1)
		return
	var store: RefCounted = script.new()
	var ok: Variant = store.run()
	quit(0 if ok == true else 1)
