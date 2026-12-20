class_name BankSystem
extends Node
## One outstanding loan. Only interest affects profit. Principal is financing.

signal loan_changed(principal: int)

const OFFERS := {200000: 6, 500000: 9, 1500000: 12}

var principal: int = 0
var apr_percent: int = 0
var _charged_day: int = 0


func reset_new_game() -> void:
	principal = 0
	apr_percent = 0
	_charged_day = 0


func borrow(cents: int) -> bool:
	if principal != 0 or not OFFERS.has(cents):
		return false
	principal = cents
	apr_percent = OFFERS[cents]
	Economy.earn(cents, "loan")
	loan_changed.emit(principal)
	return true


func repay(cents: int) -> bool:
	if cents <= 0 or cents > principal or not Economy.can_afford(cents):
		return false
	principal -= cents
	if principal == 0:
		apr_percent = 0
	Economy.spend(cents, "loan_repayment")
	loan_changed.emit(principal)
	return true


func daily_interest() -> int:
	if principal == 0:
		return 0
	var year_days: int = 4 * int(Sim.config.clock.season_days)
	return maxi(1, roundi(float(principal * apr_percent) / (100 * year_days)))


## Economy calls this before calculating profit and publishing the daily report.
func charge_interest(day: int) -> void:
	if day != Clock.day() or day <= _charged_day:
		return
	_charged_day = day
	if principal > 0:
		Economy.pay_interest(daily_interest())


func to_save() -> Dictionary:
	return {"principal": principal, "apr_percent": apr_percent, "charged_day": _charged_day}


func validate_save(d: Dictionary) -> bool:
	if not d.get("principal") is int or not d.get("apr_percent") is int \
			or not d.get("charged_day") is int or d.charged_day < 0:
		return false
	if d.principal == 0:
		return d.apr_percent == 0
	var amount: Variant = OFFERS.find_key(d.apr_percent)
	return amount != null and d.principal > 0 and d.principal <= amount


func from_save(d: Dictionary) -> void:
	principal = d.principal
	apr_percent = d.apr_percent
	_charged_day = d.charged_day
