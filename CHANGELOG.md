# Changelog

## v0.3.0 (2026-12-24): first-time tips and friendlier play

- **First-time tips:** a small card the first time you do something (26 tips: first shelf, first price, first order, first sale, first spill, first hire and more). One at a time, never over a window; Settings has "Show tips" and "Replay all tips".
- **Key hint bar** at the bottom: what the buttons do for what you are looking at; follows rebinding.
- **HUD cleanup:** quieter status card, a money pill with a fading "+$x" change, a low-stock chip.
- **Daily highlights** on the day report: best seller, busiest hour, biggest basket, best and worst review, profit change.
- **Daily challenges:** three small goals a day with cash rewards and a streak.
- **Smart helpers:** low-stock alerts, "Reorder yesterday" in SupplyNet, "Suggest price" in the price editor.
- **Wish list:** what residents ask for and you do not sell yet.
- **Assets:** 93 UI icons, four short UI sounds, six decoration props, and a Chinese font with the missing food characters.
- Fixed a theme error printed on every start.

- **Media:** new screenshots, GIFs and a 52-second trailer recorded from this version. Fixed the clip recorder (stale tutorial field, tip cards in clips).

Known gaps: the new look and interface were checked by eye in English only; the other 10 languages passed the automated layout check. Gamepad cannot dismiss tip cards. The Windows build has not been run on a real Windows machine.

## v0.2.0 (2026-12-22): content, languages and polish

**Content**
- 158 products (from 62) with new aisles, including Turkish goods; store expansion stages and a second checkout lane.
- Staff: stocker, cleaner and security guard besides the cashier.
- Holiday and event calendar with news headlines, seasonal decorations, sales campaigns, rival chain campaigns, supplier contracts, a loyalty card and phone orders.
- Spills, shoplifting, bank loans and bankruptcy; 25 achievements and weekly statistics charts.
- Trolley, pallet jack and price gun; decoration mode; photo mode (F2).
- 30+ shopper models, adaptive music and surface-aware footsteps.

**Languages and interface**
- 11 languages: English, Turkish, German, French, Spanish, Italian, Brazilian Portuguese, Russian, Japanese, Simplified Chinese and Korean.
- New Game screen (store name, difficulty, sandbox, 3 save slots), statistics screen, arrow-guided tutorial, gamepad support, colour-blind palette, text size and key rebinding.
- Fixed: the phone's sleep button did not advance the day; card payment now takes fewer clicks; interaction prompts follow the chosen language.

**Look and performance**
- Reflections, light shafts, wet streets with puddles, and a "Performance" quality tier.

**Known gaps**
- The new lighting, decoration and the 11 language screens were checked by automated tests only; a visual review is pending.
- The Chinese font lacks a few characters (some product names were reworded).
- The Windows build has not been run on a real Windows machine.

**Earlier v0.2 fixes (2026-12-20): playtested and fixed**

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
