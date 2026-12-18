extends Node
## Store-wide satisfaction and a bounded, chronological review feed.

signal changed(stars: float)

var stars: float
var _reviews: Array[Dictionary] = []
var _cfg: Dictionary


func reset_new_game() -> void:
	_cfg = Sim.config.feedback
	stars = _cfg.start_stars
	_reviews.clear()


func add_satisfaction(value: float) -> void:
	stars = lerpf(stars, 5.0 * clampf(value, 0.0, 1.0), _cfg.smoothing)
	changed.emit(stars)


func expired_seen(count: int) -> void:
	if count > 0:
		stars = maxf(0.0, stars - count * _cfg.expired_stars)
		changed.emit(stars)


func reviews() -> Array[Dictionary]:
	return _reviews.duplicate(true)


func add_review(r: Dictionary) -> void:
	_reviews.append(r.duplicate(true))
	if _reviews.size() > _cfg.review_limit:
		_reviews.pop_front()


func to_save() -> Dictionary:
	return {"stars": stars, "reviews": reviews()}


func from_save(d: Dictionary) -> void:
	stars = d.stars
	_reviews.assign(d.reviews.duplicate(true))
