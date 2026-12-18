extends RefCounted
## A fresh instance is used for each test. Collect failures so the full suite runs.
var failures: Array[String] = []
var assertions := 0


func assert_eq(actual: Variant, expected: Variant, message: String = "") -> void:
	assertions += 1
	if actual != expected:
		failures.append("%s expected %s, got %s" % [message, str(expected).left(240), str(actual).left(240)])


func assert_true(value: bool, message: String = "") -> void:
	assertions += 1
	if not value:
		failures.append("Expected true. " + message)


func assert_near(actual: float, expected: float, tolerance: float = 0.00001) -> void:
	assert_true(is_finite(actual) and absf(actual - expected) <= tolerance,
		"%s differs from %s by more than %s" % [actual, expected, tolerance])
