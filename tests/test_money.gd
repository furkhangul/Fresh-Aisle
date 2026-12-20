extends "res://tests/test_case.gd"


func test_decimal_price_input() -> void:
	for text: String in ["1,59", "1.59", "$1.59", "   01,59  "]:
		assert_eq(Money.parse(text), 159)
		assert_eq(Money.parse_checked(text), {"ok": true, "cents": 159, "error": ""})
	assert_eq(Money.parse("0"), 0)
	assert_eq(Money.parse(".99"), 99)
	assert_eq(Money.parse("10,5"), 1050)
	assert_eq(Money.parse("159"), 15900)
	assert_eq(Money.parse("92233720368547758.07"), 9223372036854775807)
	for text: String in ["", "$", ".", "1.", "1,000", "1.000", "1,000.00", "1.000,00",
			"1.2.3", "1,,5", "1 00", "1e2", "+1", "-0.01", "1$2", "92233720368547758.08"]:
		assert_eq(Money.parse(text), -1, text)
		var result := Money.parse_checked(text)
		assert_true(not result.ok and not result.error.is_empty(), text)
