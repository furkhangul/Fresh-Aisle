extends Node
## Store-wide satisfaction and a bounded, chronological review feed.

signal changed(stars: float)
## Original template and item keys, so saved reviews follow language changes.
signal review_added(review: Dictionary)

const Writer := preload("res://scripts/sim/review_writer.gd")

var stars: float
var _reviews: Array[Dictionary] = []
var _cfg: Dictionary


func reset_new_game() -> void:
	_cfg = Sim.config.feedback
	stars = _cfg.start_stars
	_reviews.clear()


func add_satisfaction(value: float) -> void:
	Sim.stats.record_satisfaction(value)
	stars = lerpf(stars, 5.0 * clampf(value, 0.0, 1.0), _cfg.smoothing)
	changed.emit(stars)


func expired_seen(count: int) -> void:
	if count > 0:
		stars = maxf(0.0, stars - count * _cfg.expired_stars)
		changed.emit(stars)


func render_review(raw: Dictionary) -> Dictionary:
	var review := raw.duplicate(true)
	if review.has("item"):
		review.text = Writer.render(review.text, review.item)
		review.erase("item")
	else:
		review.text = tr(review.text)
	return review


func reviews() -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for review: Dictionary in _reviews:
		result.append(render_review(review))
	return result


func add_review(r: Dictionary) -> void:
	_reviews.append(r.duplicate(true))
	if _reviews.size() > _cfg.review_limit:
		_reviews.pop_front()
	review_added.emit(r.duplicate(true))


func to_save() -> Dictionary:
	return {"stars": stars, "reviews": _reviews.duplicate(true)}


func from_save(d: Dictionary) -> void:
	stars = d.stars
	_reviews.assign(d.reviews.duplicate(true))
