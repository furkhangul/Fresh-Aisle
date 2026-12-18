class_name ReviewWriter
extends RefCounted
## Prefer specific incidents over a general impression.

const TEMPLATES := {
	"change": [
		"I was shortchanged at the till.", "The change came up short.",
		"Check your change before you leave.", "I got less back than I was owed.",
		"Someone needs to count the change twice."
	],
	"expired": [
		"Found expired food on the shelf.", "Check the dates before you buy.",
		"Some of that food belongs in the bin.", "They need to rotate their stock.",
		"Past its date and still for sale!"
	],
	"queue": [
		"The wait spoiled my trip.", "They could use another cashier.",
		"I spent too long waiting to pay.", "The line barely moved.", "Allow extra time for checkout."
	],
	"dirty": [
		"The floor needs a mop.", "Someone should clean up those aisles.",
		"The place looked messy today.", "I wish they took cleaning more seriously.",
		"It could be tidier in there."
	],
	"missing": [
		"Out of %s today.", "I had to go elsewhere for %s.", "No %s on the shelf.",
		"I came for %s and left without it.", "Please restock %s soon."
	],
	"price": [
		"Too much for %s.", "I can get %s cheaper elsewhere.", "I left %s on the shelf at that price.",
		"The price of %s made me think twice.", "I had to skip %s this time."
	],
	"happy": [
		"Everything on my list in one stop!", "A very easy shopping trip.",
		"Glad to have this shop nearby.", "I'll be coming back.", "Found everything I needed."
	],
	"ordinary": [
		"A fairly ordinary shop.", "My visit went about as expected.", "A decent place for the basics.",
		"Fine for a quick stop.", "An uneventful trip today."
	]
}


static func write(outcome: Dictionary, score: float, item: String, rng: RandomNumberGenerator,
		cfg: Dictionary) -> String:
	var kind := "happy" if score >= cfg.review_positive else "ordinary"
	if outcome.change_error < 0:
		kind = "change"
	elif outcome.expired_seen > 0:
		kind = "expired"
	elif outcome.left_angry or outcome.queue_minutes > cfg.review_queue:
		kind = "queue"
	elif outcome.cleanliness < cfg.review_dirty:
		kind = "dirty"
	elif not outcome.missing.is_empty():
		kind = "missing"
	elif not outcome.too_expensive.is_empty():
		kind = "price"
	var options: Array = TEMPLATES[kind]
	var sentence: String = options[rng.randi() % options.size()]
	return sentence % item if "%s" in sentence else sentence
