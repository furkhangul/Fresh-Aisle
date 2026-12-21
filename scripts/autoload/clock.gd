extends Node
## All time paths use the same minute boundaries, including sleep and manual advances.

signal minute_tick(total_minutes: int)
signal hour_changed(hour: int)
signal day_started(day: int)
signal store_opened
signal store_closed
signal day_ended(day: int)
signal season_changed(season: int)

const DAYS := ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
const SEASONS := ["Spring", "Summer", "Autumn", "Winter"]
const DAY := 1440

var minutes: int
var seconds_per_minute: float = 1.0
var paused: bool = false
var sleeping: bool = false
var _elapsed: float = 0.0
var _cfg: Dictionary


func reset_new_game() -> void:
	_cfg = Sim.config.clock
	minutes = _cfg.start_minute
	seconds_per_minute = _cfg.seconds_per_minute
	paused = false
	sleeping = false
	_elapsed = 0.0


func _process(delta: float) -> void:
	if paused or Sim.stats.bankrupt:
		return
	_elapsed += delta
	var rate := clampf(seconds_per_minute, _cfg.min_rate, _cfg.max_rate)
	while _elapsed >= rate and not paused:
		_elapsed -= rate
		advance(1)


func day() -> int:
	return minutes / DAY + 1


func hour() -> int:
	return minutes % DAY / 60


func minute() -> int:
	return minutes % 60


func weekday() -> int:
	return (day() - 1) % 7


func season() -> int:
	return (day() - 1) / int(_cfg.season_days) % 4


func day_of_season() -> int:
	return (day() - 1) % int(_cfg.season_days) + 1


func year() -> int:
	return (day() - 1) / (4 * int(_cfg.season_days)) + 1


func opening_minute_of_day(day: int) -> int:
	return _cfg.sunday_open if day % 7 == 0 else _cfg.open


func closing_minute_of_day(day: int) -> int:
	return _cfg.sunday_close if day % 7 == 0 else _cfg.close


func is_open() -> bool:
	var t := minutes % DAY
	return t >= opening_minute_of_day(day()) and t < closing_minute_of_day(day())


func day_progress() -> float:
	return float(minutes % DAY) / DAY


## Use this for the phone button and recheck after its fade.
func can_sleep() -> bool:
	var t := minutes % DAY
	return not Sim.stats.bankrupt and not sleeping and Population.in_store == 0 and (
		t >= closing_minute_of_day(day()) or t < _cfg.start_minute)


func try_sleep_until_morning() -> bool:
	if not can_sleep():
		return false
	sleep_until_morning()
	return true


## Also used for deliberate full-day simulation, including a 07:00 start.
func sleep_until_morning() -> void:
	if sleeping or Sim.stats.bankrupt:
		return
	var until_morning := int(_cfg.start_minute) - minutes % DAY
	if until_morning <= 0:
		until_morning += DAY
	sleeping = true
	advance(until_morning)
	sleeping = false


func format_time() -> String:
	return "%02d:%02d" % [hour(), minute()]


func format_date() -> String:
	return tr("%s · %s %d · Year %d") % [tr(DAYS[weekday()]), tr(SEASONS[season()]), day_of_season(), year()]


func advance(minutes: int) -> void:
	for i: int in minutes:
		self.minutes += 1
		var t := self.minutes % DAY
		if t % 60 == 0:
			if t == 0 and day_of_season() == 1:
				season_changed.emit(season())
			hour_changed.emit(hour())
		if t == _cfg.day_start:
			day_started.emit(day())
		if t == opening_minute_of_day(day()):
			store_opened.emit()
		if t == closing_minute_of_day(day()):
			store_closed.emit()
		minute_tick.emit(self.minutes)
		if t == DAY - 1:
			day_ended.emit(day())
			# Stop a sleep skip at the final report. Explicit advance() remains
			# available for calendar simulations independent of real-time play.
			if sleeping and Sim.stats.bankrupt:
				break


func to_save() -> Dictionary:
	return {"minutes": minutes, "rate": seconds_per_minute, "paused": paused, "elapsed": _elapsed}


func from_save(d: Dictionary) -> void:
	minutes = d.minutes
	seconds_per_minute = d.rate
	paused = d.paused
	_elapsed = d.elapsed
