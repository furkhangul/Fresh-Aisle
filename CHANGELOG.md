# Changelog

## v0.2.0 (2026-12-20): playtested and fixed

Built from three independent reviews (a first-time player, a systems/balance review and a look/sound review), a debate between them, and a replay. Reports are in `docs/review/`.

**Checkout**
- Payment window, phone and SupplyNet now open on screen (they were off-screen or pinned to the corner).
- Esc leaves the till, the player can no longer get stuck at the counter, the camera frames the whole belt.
- Hold the mouse and sweep across the belt to scan; long baskets keep feeding the belt.
- A customer left waiting with nobody at the till gives up instead of blocking closing time.

**World and saves**
- Street boundary and fall rescue; New Game and Continue fully reset the shift; an unreadable save is never overwritten and a verified backup is kept.
- Sleeping after midnight no longer skips a day; Sunday closing is respected.
- Weather visuals match the simulation after loading; quality settings now apply; ambience no longer restarts dozens of times per second and is silent in the main menu.

**Economy**
- Gentler first day: arrivals ramp up from 08:20, opening stock is about 1.5 days (it was about 4 days of chocolate) and fits the shelves.
- Fewer unfair refusals at market price (about 27% down to 7%); reviews match what happened; regulars come back after a price fix.
- Typing 1,59 means $1.59; the ".99" button picks the nearest .99; cashier wages are paid once per day; change is accounted for separately from profit.
- Perishables: returns keep their date, expired stock can be thrown out, baguettes last 3 days.

**Interface**
- First-day checklist with a correct first hint, progress to the next store level, day report with a cash bridge, Poppins font, readable hints and checkboxes, one menu logo.
- Shelf price tags are readable; fixtures match their models.
- Speech bubbles: nearest three, short range, full product names.

**Art and sound**
- Clear fridge glass with interior light, fixed character textures and backpacks, a new cashier model, more detailed counter, desk, ATM and street; lit windows at night.
- Replaced the harsh fluorescent hum, card sounds and street loops; trimmed silence; new foley.
- Models and textures shrank from 265 MB to 47 MB; the asset register covers every file.

**Tests:** 47 unit tests, an 89-check interaction test driven by real mouse and keyboard events, a 7-day bot.

## v0.1.0 (2026-12-19): first playable prototype

- First-person 3D store: sales floor, back room, office and street, with day/night lighting, rain and snow.
- Stocking: pick up cases, fill shelves, fridges and freezers, take items back, recycle empty cases.
- Pricing: price labels with cost, market price and margin.
- Checkout: scan items, card terminal and cash change, a hireable cashier.
- SupplyNet wholesale ordering with next-morning and express delivery.
- Phone: today's takings, stock and prices, reviews, weather and news, staff, sleep.
- Simulation: clock and seasons, inflation, supply and demand, 380 residents with loyalty and reviews, per-unit expiry, store levels.
- 62 products, 12 animated customer characters, 84 real-recorded sounds, 9 radio tracks.
- Save/load, settings, tutorial, end-of-day report.
- Tests: 26 unit tests, a 31-check interaction test, a day-playing bot.
- macOS and Windows builds.
