class_name UIStrings
extends RefCounted
## Names that the UI looks up at run time (weather kinds, departments, ledger lines, ...).
## `all_keys()` lists every one of them with a literal tr() so the string extractor finds them;
## the static helpers translate with TranslationServer, which reads the same catalogue.

const CATEGORY_NAMES := {"dry": "Pantry", "snacks": "Snacks", "drinks": "Drinks", "dairy": "Dairy & fridge",
	"produce": "Fresh produce", "bakery": "Bakery", "frozen": "Frozen food", "household": "Household",
	"meat_fish": "Meat & fish", "deli": "Deli & cheese", "personal_care": "Personal care", "baby": "Baby",
	"pet": "Pet", "home": "Home & stationery", "international": "International", "seasonal": "Seasonal"}
const CATEGORY_ORDER := ["dry", "snacks", "drinks", "dairy", "frozen", "produce", "bakery", "household",
	"meat_fish", "deli", "personal_care", "baby", "pet", "home", "international", "seasonal"]


static func tx(s: String) -> String:
	return TranslationServer.translate(s)


static func weather(kind: String) -> String:
	return tx(kind.capitalize())


static func category(cat: String) -> String:
	return tx(CATEGORY_NAMES.get(cat, cat.replace("_", " ").capitalize()))


## Ledger line key ("wages", "utilities") as a readable, translated name.
static func ledger(key: String) -> String:
	return tx(key.replace("_", " ").capitalize())


static func lost_reason(k: String) -> String:
	var map := {"stockout": "out of stock", "price": "too expensive", "expired": "expired on shelf", "queue": "gave up waiting"}
	return tx(map.get(k, k))


## Every dynamically looked-up name, for the extractor. Never called.
func all_keys() -> Array[String]:
	return [tr("Sunny"), tr("Cloudy"), tr("Rain"), tr("Heat"), tr("Snow"),
		tr("Pantry"), tr("Snacks"), tr("Drinks"), tr("Dairy & fridge"), tr("Fresh produce"), tr("Bakery"),
		tr("Frozen food"), tr("Household"), tr("Meat & fish"), tr("Deli & cheese"), tr("Personal care"),
		tr("Baby"), tr("Pet"), tr("Home & stationery"), tr("International"), tr("Seasonal"),
		tr("Wages"), tr("Rent"), tr("Utilities"), tr("Tax"), tr("Delivery"), tr("Stock"), tr("Interest"), tr("Loan"),
		tr("out of stock"), tr("too expensive"), tr("expired on shelf"), tr("gave up waiting"),
		tr("Level %d · top level reached"), tr("Level %d → %d: %s to go"), tr(" · unlocks %s"), tr("new products"), tr(" & "),
		tr("Mon"), tr("Tue"), tr("Wed"), tr("Thu"), tr("Fri"), tr("Sat"), tr("Sun"),
		tr("Cashier"), tr("Stocker"), tr("Cleaner"), tr("Security guard"),
		tr("Fills shelves from the back-room cases."), tr("Cleans up spills before anyone slips."), tr("Stops shoplifters."),
		# world prompts: Interactable stores the English text, the player translates it when shown
		tr("Use computer  (order stock)"), tr("Throw away empty case"), tr("Work the till"), tr("Mop up the spill"),
		# first-day tutorial steps (TutorialOverlay)
		tr("Your first cases are on the pallet ahead on your left, by the racks. Look at one and press [E] to pick it up."),
		tr("Walk to a matching shelf and hold [E] to stock it. Right-click takes items back into the case."),
		tr("Case empty! Throw it in the bin by the back-room door. Tip: look at a price tag and press [E] to change prices."),
		tr("We're open. When customers queue, stand behind the till and press [E] to serve them."),
		tr("First sale! Order stock on the back-office computer before midnight; it arrives at 07:00."),
		# controls reference (ControlsScreen)
		tr("Move forward"), tr("Move back"), tr("Move left"), tr("Move right"), tr("Sprint"), tr("Jump"),
		tr("Use / pick up / stock"), tr("Drop the case"), tr("Rotate left"), tr("Rotate right"), tr("Phone"),
		tr("Quick save"), tr("Quick load"), tr("Pause menu"), tr("Take items back"),
		tr("Left stick"), tr("Move"), tr("A"), tr("X"), tr("Y"), tr("B"), tr("Back"), tr("Start"),
		tr("Jump · back in menus"), tr("D-pad / A"), tr("Move around menus")]
