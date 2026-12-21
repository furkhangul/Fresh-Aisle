extends SceneTree
## Discover tests after autoload initialization. Script errors must also fail the run.

class ErrorCounter extends Logger:
	var errors: int = 0

	func _log_error(_function: String, _file: String, _line: int, _code: String,
			_rationale: String, _notify: bool, kind: int, _traces: Array[ScriptBacktrace]) -> void:
		if kind != Logger.ERROR_TYPE_WARNING:
			errors += 1


var _counter := ErrorCounter.new()
var _tests := 0
var _failed := 0
var _assertions := 0


func _initialize() -> void:
	TranslationServer.set_locale("en")  # tests assert English text, whatever the OS language is
	OS.add_logger(_counter)
	call_deferred("_run")


func _run() -> void:
	_scan("res://tests")
	OS.remove_logger(_counter)
	print("TESTS total=%d passed=%d failed=%d assertions=%d errors=%d" % [
		_tests, _tests - _failed, _failed, _assertions, _counter.errors])
	var unsuccessful := _tests == 0 or _failed > 0 or _counter.errors > 0
	quit(1 if unsuccessful else 0)


func _scan(path: String) -> void:
	for subdir: String in DirAccess.get_directories_at(path):
		_scan(path.path_join(subdir))
	for file: String in DirAccess.get_files_at(path):
		if not file.match("test_*.gd") or file == "test_case.gd":
			continue
		var script: GDScript = load(path.path_join(file))
		if script == null or not script.can_instantiate():
			_counter.errors += 1
			printerr("FAIL unable to load test suite %s" % path.path_join(file))
			continue
		for method: Dictionary in script.get_script_method_list():
			if String(method.name).begins_with("test_"):
				_execute(script, method.name)


func _execute(script: GDScript, method: StringName) -> void:
	_tests += 1
	var before := _counter.errors
	root.get_node("Sim").new_game(42)
	root.get_node("Clock").paused = true
	var suite: RefCounted = script.new()
	suite.call(method)
	_assertions += suite.assertions
	if not suite.failures.is_empty() or before != _counter.errors or suite.assertions == 0:
		_failed += 1
		printerr("FAIL %s %s %s" % [script.resource_path, method, suite.failures])
