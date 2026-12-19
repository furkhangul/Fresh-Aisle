# R1 — Playtester review of Fresh Aisle v0.1.0

**Angle:** first-time player, minute by minute. **Build:** `review/rv-play` @ `2ac6fee`, Godot 4.8, Apple M1 (7-core GPU), 1920×1080 windowed, Metal/Forward+.

## How I played

I did not use sim shortcuts. I wrote a throwaway driver (not committed) that plays through the **real input paths**: `InputEventAction` taps and holds for E, G, Esc and Tab, `Input.action_press` for WASD walking along the navmesh, mouse-button events at the projected screen position of belt items, mouse clicks on the centre of UI buttons, and key events for the card keypad. It screenshotted every step at 1920×1080. I read every screenshot.

| Run | What it did | Log (scratch) |
|---|---|---|
| `--play` ×3 days | Read toasts, stocked the 4 starter cases, opened the price editor, phone tabs, worked the till from 08:00, served customers (card and cash, one deliberate 25¢ short-change), ordered on SupplyNet at 16:00, slept, read the report. Days 2–3 ran at `time_scale 2`. | `run7.log` |
| `--play --honest` | Same start, but **no fallback when a click does nothing**: only what a player can see and click. Also a "can I walk away from the till" test. | `honest.log` |
| Probe | Opened the payment panel and printed its rect. | `probe` |
| `--itest` | 31 checks, 0 failed. It passes because it calls methods directly, not through the screen (see #1). | `itest.log` |
| `--bot --days=7` | Hangs after day 1 (see #30). With a local two-line patch it runs 7 days. | `bot7b.log` |

**Important:** in the main run, whenever a real click did nothing, the driver logged it and then emitted the button's `pressed` signal anyway, so I could see the rest of the game. A human cannot do that. Without the fallback, the **honest run served 0 customers** (see #1–#4).

---

## Verdict

**Yes, refund, and within 20 minutes, not 2 hours.** The opening looks promising. The store is warm and readable, the product art is good, and stocking a shelf is snappy: hold E and a 12-unit case is on the shelf in 1.6 s. Then the game breaks at the till, which is its core verb:
- the payment window opens **off-screen**, so cash sales cannot be finished;
- **Esc does not leave the till**, even though the HUD says it does;
- after you leave with G, you are **stuck inside the counter for good**: 0.00 m of movement in every direction, jump included;
- the belt items you must click are partly **off-screen**, and you cannot look around.

In my honest run, a player who does everything right serves **0 customers**, the queue grows to 8–9, the store hits its 14-shopper cap, and 55 sales are lost to the queue by 11:00 (`honest.log`).

Fix the till and the next problem shows up: there is little game around it.
- The starter shelves hold 4 days of stock (750 chocolate bars in towers 20 high).
- There are no goals and no visible progress.
- A day is 14 real minutes of nonstop clicking: about 103 customers and 550 belt clicks on day 1. Over 3 days that added up to 716 cash-denomination clicks and 264 keypad presses.
- On a normal (untouched) price, customers say "No" to 1 item in 4, with nothing telling you why.

The bones are good and most fixes are small. Right now, though, this is not a game a Steam player could finish day 1 in.

---

## Findings

### The till (P0 cluster: the core verb is broken)

1. **[P0] Checkout / payment UI — the payment window renders off-screen, so a cash sale can never be finished. A card sale only goes through by blindly typing the total.**
   - **Evidence:**
     - Probe: `PaymentPanel rect=(0,0) size (0,0)`. Its PanelContainer sits at **(-500,-330)**, size 470×476, in a 1920×1080 viewport.
     - `honest.log`: `HONEST: payment panel cash rect=[P: (-500.0, -330.0) …]`, then every denomination click lands at a negative coordinate: `click on '=$20' at [P: (-266.0, -76.0)…] did nothing`.
     - Result by 11:00: `angry=13 served=0 lost={ "queue": 55 }`.
     - Screenshot: no panel on screen while paying, [media/playtester/03_payment_window_missing.jpg](media/playtester/03_payment_window_missing.jpg).
     - Cause: `scripts/ui/payment_panel.gd:27` calls `set_anchors_preset(PRESET_FULL_RECT)` in `_ready()` after being added to a CanvasLayer. That keeps the zero rect, and the panel's right/centre anchors then resolve to the top-left corner.
   - **Fix:**
     - Use `set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)`, or set it before `add_child`.
     - Add an itest check that every modal's `get_global_rect()` lies inside the viewport.
     - Drive the itest through screen clicks, not `_finish_cash()`.
   - **Owner:** lead.

2. **[P0] Checkout / controls — after you leave the till you are trapped inside the counter. W/A/S/D and jump move you 0.00 m.**
   - **Evidence:**
     - `honest.log`: `STUCK-TEST after G: … pos=(3.35, 0.00094, 2.318)`, then `hold move_back 1s: moved 0.00 m`, the same for left, right and forward, and `jump+back: pos=(3.35, 0.00094, 2.318)`.
     - Main run: the same position appears every time the till is left: `WALK TIMEOUT … from (3.35, 0.00094, 2.318)` ×7 over 3 days. The driver had to teleport.
     - Cause: `enter_till()` puts the player at `cashier_point()`, local (0.35, 0, −0.75) (`checkout.gd:339`). That point is **inside** the till `Interactable`'s solid box (`checkout.gd:72-73`: 0.9×1.6×0.6 at (0.3, 0, −0.85), collision layer 1|2, `interactable.gd:14`). Depenetration pushes the player into the counter body.
     - Saving and loading keeps the position, so the store is soft-locked.
   - **Fix:**
     - Put the interactable on layer 2 only (interaction, not physics).
     - Stand the cashier 0.3 m behind it.
     - On `exit_till()`, place the player at a known free point (for example `to_global(0.35, 0, −1.4)`) and verify with a shape query.
   - **Owner:** lead.

3. **[P0] Checkout / input — "[Esc] Leave the till" does nothing. Only G works, and nothing on screen says so.**
   - **Evidence:**
     - Every till exit in `run7.log`: `ESC x3 did not leave the till (till_active still true); trying [G]` → `after [G]: till_active=false`, 6 times.
     - `honest.log`: `after Esc: till_active=true modal=false`.
     - Cause: `UIRoot._unhandled_input` runs before the checkout, because it is later in the tree. It calls `set_input_as_handled()` on every Esc (`ui_root.gd:101-102`), even when it does nothing because `_till_open` is true. `checkout.gd:239` never sees the event.
     - The HUD hint says `[Click] Scan items on the belt    [Esc] Leave the till`.
   - **Fix:**
     - When `_till_open`, let UIRoot forward Esc to the checkout, or exit the till itself.
     - Mark the event handled only when it was used.
   - **Owner:** lead.

4. **[P0] Checkout / camera — the belt you must click is mostly off-screen, a black display pole fills the lower-left quarter, and mouse-look is disabled in till mode.**
   - **Evidence:**
     - Over 3 days the driver logged items it could not click at **x = 1913, 2173, 2246, 2383, 2390, 2598, 2602 px** on a 1920-px screen.
     - 69 of 550 item clicks on day 1 missed (12.5 %).
     - Screenshot: chocolate and cola cut off at the right edge, "4 ITEMS" pole dominating the view: [media/playtester/04_till_view_belt_offscreen.jpg](media/playtester/04_till_view_belt_offscreen.jpg).
     - Code: `checkout.gd:338-341` sets `input_enabled=false` and a fixed pitch of −0.62. The yaw faces the bagging area and the street, not the belt. The belt runs from local x −1.2 to 0, to the cashier's right.
   - **Fix:**
     - Aim the till camera at the belt centre (about 35° to the right, pitch −0.8).
     - Allow clamped mouse-look (±60° yaw) while at the till.
     - Move the price pole to the customer's side of the scanner.
     - Show a scan cursor and highlight on hover.
   - **Owner:** lead.

5. **[P1] Checkout / state — a customer got stuck in "paying" with no payment window. The store then never empties, so you cannot sleep, and the day ends by force at 23:59.**
   - **Evidence:**
     - `run7.log` day 3: `19:02 SERVED #173` is immediately followed by `no payment panel (serving=Customer_3_335 … paying=true)`. That line repeats **527 times** until 23:31.
     - The customer stood at the dark counter all night ([media/playtester/14_night_store_dark_stuck_customer.jpg](media/playtester/14_night_store_dark_stuck_customer.jpg)).
     - "Lock up and sleep" needs `Population.in_store == 0` (`phone_app.gd` `_today()`), so it stayed disabled. The clock ran to 23:59 and the day report was forced while awake.
     - `customer.gd` `_check_patience()` returns early in `S.PAY`, so this customer never gives up.
     - A related path: Esc at the till pops the (invisible) payment panel (`ui_root.gd:103-106`) and leaves `_paying=true`.
   - **Fix:**
     - Watchdog in `CheckoutCounter._process`: if `_paying and till_active` and no PaymentPanel is open, re-emit `payment_requested`.
     - Give `S.PAY` a 2-minute timeout (pay by card automatically and leave).
     - Do not let Esc close a payment; make it "cancel sale" with a confirmation.
   - **Owner:** lead.

6. **[P1] Checkout / pacing — the checkout is pure click-tedium at a pace no human can sustain, and it eats the whole day.**
   - **Evidence:**
     - Day 1: 103 customers, 550 items, 71 cash and 32 card payments (`run7.log`).
     - Customers arrive every **6 real seconds** (median gap 6 game minutes at 1 s per minute).
     - Even my superhuman driver needed 2.5–8 s per customer.
     - Measured over 3 days (173 customers): 765 belt clicks (119 missed), 716 cash-denomination clicks and 264 keypad presses, about 10 inputs per customer. At day-1 traffic that is about 1,000 clicks per 14-minute day.
     - Nothing gets faster with skill: no scan streaks, no auto-change suggestion, no upgrades.
   - **Fix:**
     - Scan by holding the mouse and sweeping across items.
     - Card payments: one click, or auto-fill the amount.
     - Cash: a "suggested change" button that the player confirms, with the counting kept as an optional bonus (tips for exact counting).
     - Fewer, bigger baskets on day 1.
     - Unlock a self-checkout or scanner upgrade early.
   - **Owner:** lead (UI), codex (traffic curve).

### First ten minutes

7. **[P1] Tutorial — the very first instruction is wrong: "Cases are waiting on the pallet behind you."**
   - **Evidence:**
     - You spawn facing empty back-room racks ([media/playtester/01_spawn_view.jpg](media/playtester/01_spawn_view.jpg)).
     - Turning 180° shows a blank wall and a doorway ([media/playtester/02_behind_you_is_a_wall.jpg](media/playtester/02_behind_you_is_a_wall.jpg)).
     - The pallet is front-left: start (3.0, −6.6) with `rotation.y = 0` (`main.gd:127`), pallet at (1.4, −7.4). Text at `main.gd:130`.
   - **Fix:**
     - Spawn facing the pallet.
     - Pulse an outline or floating arrow on the next tutorial target (pallet, matching shelf, bin, till, computer, phone).
   - **Owner:** lead.

8. **[P1] Tutorial — only 5 one-shot toasts; key systems are never taught.**
   - **Evidence:**
     - `main.gd` `_tutorial()` has 5 states.
     - Never explained: shelf types (water on a fridge gives an error toast), why customers say "No", what "Coming soon / unlocks at store level 3" means, hiring a cashier, that sleeping needs 22:00 plus an empty store, that the clock keeps running inside SupplyNet and the phone, and that G is the real "leave till" key.
     - Toasts disappear after 9 s and there is no log to reread them.
   - **Fix:**
     - A persistent objective tracker (top-left, under the clock) with a checklist for day 1, then day 2 goals.
     - A "Help" tab on the phone.
     - A toast history (F1).
   - **Owner:** lead.

9. **[P1] Stocking / content — the starter shelves are absurdly full, so the stocking loop has nothing to do for days and then falls off a cliff.**
   - **Evidence:**
     - Phone stock list on day 1 at 07:58: Milk Chocolate **750** on shelves, Energy Drink 618, Sweet Corn 275, Baked Beans 251 ([media/playtester/09_phone_stock_overfull.jpg](media/playtester/09_phone_stock_overfull.jpg)).
     - One slot holds **148 chocolate bars in towers about 20 high** ([media/playtester/08_chocolate_towers.jpg](media/playtester/08_chocolate_towers.jpg)).
     - The day-1 job is 4 cases (46 s of real play).
     - Bot without restocking: stockouts 1 → 17 → 44 → 90 → 252 → 265 over days 1–6. The shelves are only really empty on day 5.
     - Welcome toast: "a half-empty store".
   - **Fix:**
     - Cap a slot at facings × depth × max 2–3 stack levels (about 12–24 units).
     - Starter stock about 1 day of demand.
     - Make stocking matter from the first hour.
   - **Owner:** codex (capacities, starter stock data), lead (`_starter_stock` in `main.gd`).

10. **[P1] Morning loop — deliveries arrive at 07:00 and the doors open at 08:00, which leaves 60 real seconds to stock 12–16 cases. That is not possible, so the first hours of every day are lost.**
   - **Evidence:**
     - Day 2: 12 cases took from 07:01 to 09:59 game time.
     - Day 3: 16 cases, still stocking at 11:42.
     - Each case takes about 11–12 real seconds (walk, hold, bin), see the `stocked … in Xs hold (walk Ys)` lines.
     - Nobody is on the till meanwhile: day 2 lost **34 sales to the queue**, and 8 shoppers left angry (`run7.log` day 2 report).
   - **Fix:**
     - Deliver at 06:00, or let the player choose the time.
     - Let "Lock up and sleep" wake you at a chosen hour.
     - Add a hand truck or trolley that carries 4–6 cases.
     - Let the player open the doors manually ("Open store" switch), as in genre leaders.
   - **Owner:** codex (delivery time), lead (open switch, trolley).

11. **[P1] Stocking / physics — cases pile up on a 1.2 m pallet. Deliveries stack 3 high and block the walkway, so the player gets wedged.**
    - **Evidence:**
      - Day 3: `WALK TIMEOUT … from (1.616, …, −6.698)`, `(0.689, …, −6.301)`, `(1.489, …, −6.829)`, all next to the pallet.
      - `store_state.gd` `dock_slot()` stacks 6 per layer.
    - **Fix:**
      - Spread deliveries over the back-room floor and racks.
      - Make cases pushable, or let the player walk through stacked cases on the pallet (player mask).
    - **Owner:** lead.

12. **[P2] Stocking / feel — fast and readable, but weightless.**
    - **Evidence:**
      - Placing is 0.11 s per unit (`player.gd` `PLACE_REPEAT`); a 12-unit case takes 1.6 s, 6 water bottles 0.9 s.
      - The held case is a floating box with no hands or arms that covers about 25 % of the bottom-right of the screen ([media/playtester/15_carrying_case.jpg](media/playtester/15_carrying_case.jpg)).
      - No placement animation: units pop into the multimesh.
      - The case label is the best UI in the game: big, clear, and reads "EMPTY (take to the bin)".
    - **Fix:**
      - Move the hold point lower and further right.
      - Add simple arms or gloves.
      - Tween each unit from the case to its slot (0.12 s).
      - Small camera dip on pickup.
    - **Owner:** lead (agy: gloves mesh).

13. **[P2] Interaction — the interaction ray ignores walls. You can pick up, bin or stock through walls.**
    - **Evidence:**
      - `player.gd:47` `_ray.collision_mask = 2`; walls are layer 1 only (`store_builder.gd:53`).
      - Run 2 got the bin prompt `[E] Throw away empty case` while standing on the sales-floor side of the back wall.
    - **Fix:** ray mask 1|2 and treat a layer-1 hit as blocking.
    - **Owner:** lead.

### UI readability at 1080p

14. **[P1] UI layout — the phone and SupplyNet open pinned to the top-left corner, not centred. They cover the clock, cash and stars, and only dim their own rectangle.**
    - **Evidence:**
      - Screenshots: [media/playtester/06_phone_top_left.jpg](media/playtester/06_phone_top_left.jpg), [media/playtester/07_supplynet_top_left.jpg](media/playtester/07_supplynet_top_left.jpg). The repo's own `docs/media/screenshots/13_supply_order.jpg` shows the same.
      - Same root cause as #1: `phone_app.gd:10`, `supply_app.gd:22`.
    - **Fix:** the same one-line anchor fix. Then make the phone a phone: a portrait device frame on the right third of the screen.
    - **Owner:** lead.

15. **[P1] Customer speech bubbles — unreadable and confusing.**
    - **Evidence:**
      - Bare black 3D text (no bubble background) floats 2 m up. Several bubbles overlap in a queue: `Forget it, I'm leaving!` on top of `$2.29 for …` ([media/playtester/05_queue_backs_up.jpg](media/playtester/05_queue_backs_up.jpg)). Bubbles also show dimly behind the shop glass ([media/playtester/10_bubbles_behind_glass.jpg](media/playtester/10_bubbles_behind_glass.jpg)).
      - Product nouns are the first word of the name, lower-cased (`customer.gd:330-331`). Day-1 bubbles included "$0.69 for **still**? No.", "**sea**", "**white**", "**ground**", "**mixed**", "**sweet**", "**rolled**", "**baked**" (44 price-refusal bubbles on day 1).
    - **Fix:**
      - A rounded bubble sprite with an icon: product thumbnail plus "too expensive", "out of stock" or "waiting" icons.
      - At most one visible bubble per 1.5 m.
      - A `short_name` field per product in `products.json`.
      - Hide bubbles that are occluded.
    - **Owner:** lead (bubble), codex (`short_name` data), agy (bubble sprite and icons).

16. **[P2] HUD — the controls hint line is 16 px at 75 % alpha and unreadable over bright floors. The interaction prompt is white text over shelves, readable only thanks to its outline. The toast stack can show 5 boxes at once.**
    - **Evidence:**
      - `hud.gd` `_hint` (16 px, alpha 0.75).
      - Screenshots 008/010: the prompt overlaps product labels.
      - Day-2 wake-up showed 3 toasts plus the report at once ([media/playtester/11_day_report.jpg](media/playtester/11_day_report.jpg)).
    - **Fix:**
      - 18 px hint text on a dark pill.
      - Prompt in a small panel under the crosshair.
      - Merge rent and utilities into the report instead of toasting them.
    - **Owner:** lead.

17. **[P2] Phone — inactive tabs are grey on grey. The Weather tab is mostly empty ("Market news • Price index 100.00%"). Reviews are one-liners. There is no "Goals", "Bank" or "Staff" app from the GDD.**
    - **Evidence:** [media/playtester/06_phone_top_left.jpg](media/playtester/06_phone_top_left.jpg); `phone_app.gd` has 4 tabs.
    - **Fix:**
      - High-contrast tabs with icons.
      - Merge weather into Today.
      - Add a Goals tab (see #21).
    - **Owner:** lead.

18. **[P2] Settings — no key rebinding, invert-Y, resolution, V-sync, frame cap, language, UI scale or subtitles. Sliders show no values. "Fullscreen" looks like a green button, not a checkbox.**
    - **Evidence:** run screenshot `006_settings`; `ui_root.gd` `open_settings()`.
    - **Fix:**
      - Add value labels.
      - Add a rebind list (the actions already exist in `InputSetup.KEYS`).
      - Add UI scale.
    - **Owner:** lead.

### Prices, customers, ordering

19. **[P1] Prices — customers refuse about 1 item in 4 at the game's own default "market" price, and the game never says what a good price is.**
    - **Evidence:**
      - Day-1 report: **196 "too expensive" vs 550 sold**, untouched prices.
      - Bot: 206 vs 514 and 230 vs 517.
      - Phone at 12:21: "⚠ 60 customers put items back because of price" after 33 served ([media/playtester/06_phone_top_left.jpg](media/playtester/06_phone_top_left.jpg)).
      - Bubbles like "$1.19 for baked? No." and "$0.69 for still? No." (water at exactly the market price).
    - **Fix:**
      - Tune so that market price gets about 5–8 % refusals.
      - Show a per-product "refusals today" count and a green/amber/red price-health dot on the tag and in the stock list.
    - **Owner:** codex (curve), lead (UI).

20. **[P2] Price editor — "End in .99" silently cuts prices.**
    - **Evidence:**
      - $1.49 → **$0.99** (−34 %) in run 3 (`SHOT 012 … $0.99`); $1.79 → $1.99 in run 5.
      - Code `ui_root.gd:182`: `int(price/100.0 + 0.5) * 100 - 1` rounds to the nearest dollar, then subtracts 1¢.
      - The editor itself is clear and good-looking: cost, market and margin on one line ([media/playtester/12_price_editor.jpg](media/playtester/12_price_editor.jpg)).
    - **Fix:**
      - Round up to the next .99 ($1.49 → $1.99), or offer both ".49/.99".
      - Show refusals at this price.
    - **Owner:** lead.

21. **[P1] Progression — nothing to aim for: no goals, no XP bar, and level progress is not shown anywhere.**
    - **Evidence:**
      - `grep -ri goal scripts/` returns nothing.
      - The HUD has no level.
      - The phone shows only "Store level 1".
      - Level 2 needs $2,500 lifetime revenue (`config.json level_revenue`); nothing tells the player. The GDD promises "3 rolling goals".
      - The 3 locked fixtures say "Coming soon / unlocks at store level 3/4" with no progress ([media/playtester/13_locked_fixtures.jpg](media/playtester/13_locked_fixtures.jpg)).
    - **Fix:**
      - A level bar under the cash ("Level 1 → 2: $1,198 / $2,500").
      - 3 rolling goals ("Serve 50 customers", "Sell 20 drinks", "Earn 4★").
      - A level-up ceremony with a confetti toast and a camera pan to the unlocked fixture.
    - **Owner:** lead (UI), codex (goal generator).

22. **[P2] SupplyNet — only "+1 case" buttons, no quantity field, no search, no "reorder what sold today", no retail price or margin column. The cart is a tiny scroll list. The clock keeps running while you shop.**
    - **Evidence:**
      - 12 and 16 single clicks for two modest orders (`SupplyNet: 16 '+1 case' clicks in 6.2s`).
      - Products with 704 or 741 units on the shelf are offered with no hint ([media/playtester/07_supplynet_top_left.jpg](media/playtester/07_supplynet_top_left.jpg)).
      - `ui_root.push(…)` without `pause_clock` for the phone and SupplyNet.
    - **Fix:**
      - A "Restock to target" button that fills each product to N days of cover.
      - Shift-click = +5.
      - A search box.
      - A sold-today column.
      - Pause the clock while ordering, or slow it to ×0.25.
    - **Owner:** lead (UI), codex (`Orders` suggestion).

23. **[P2] Day report — accurate but not useful.**
    - **Evidence:**
      - It says "196 too expensive" but not *which* products. No comparison with yesterday, no tip, no level progress, no review highlight.
      - It appears at 07:00 the next morning under the rent, utilities and delivery toasts ([media/playtester/11_day_report.jpg](media/playtester/11_day_report.jpg)).
    - **Fix:**
      - Top 3 problem products with a one-click "fix price" or "order" action.
      - A delta vs yesterday.
      - A progress bar.
      - Show it at lock-up, before the fade.
    - **Owner:** lead.

24. **[P2] Customers — believability.**
    - **Evidence:**
      - Stuck-customer teleports: 27 on day 1 and 13 on day 2 in my run (`Customer.stats teleports`); 5–29 per day in the bot.
      - Customers pay with their backs to the cashier (screenshot 030: the customer faces the window at the pay point).
      - The queue snakes between the counter and the window glass and clips through other customers ([media/playtester/05_queue_backs_up.jpg](media/playtester/05_queue_backs_up.jpg)).
      - Customers still in the store at 23:00 (bot: `23:00 in_store=1 queue=1`).
    - **Fix:**
      - Face the cashier at the pay point.
      - Route the queue into the store, not along the glass.
      - Fade or walk instead of teleporting.
      - At closing, send browsing customers straight to the queue.
    - **Owner:** lead.

25. **[P2] Cash feedback — works.**
    - **Evidence:** a deliberate 25¢ short-change gave the toast "Change was off by $0.25", the bubble "You owe me $0.25!", and a day-1 review "Someone needs to count the change twice" (2★).
    - **Fix:** keep it. Add a visible coin tray and a cash-drawer animation so it is diegetic.
    - **Owner:** lead, agy.

### Visual polish seen while playing

26. **[P2] Back room — bare, and the seams are visible.**
    - **Evidence:**
      - The exterior brick strip shows through the inside corner by the bin.
      - The bin is a featureless grey box with no icon (run screenshot `009_after_stocking_all`).
      - The computer is a flat blue screen on an empty desk with no chair.
      - The yellow mop bucket clips into the wall (screenshot 033).
    - **Fix:**
      - Bin model with a recycling sign.
      - A SupplyNet logo on the monitor.
      - A chair, a clipboard, and a cork board with the delivery schedule.
    - **Owner:** agy (models), lead (placement).

27. **[P2] Performance — 35–47 fps on the README's minimum spec (Apple M1) at 1080p in a 12×10 m store, with 5–15 fps dips when a UI window opens.**
    - **Evidence:**
      - `run7.log` `fps=` field.
      - Opening the phone: `fps=17/18/9`.
      - Maximised on the Retina panel (2880×1502) it ran at 24–27 fps (`run1`).
      - Caveat: other reviewers' Godot instances were sometimes running on the same machine.
    - **Fix:**
      - Default to a 0.75 render scale with FSR on Retina.
      - A "Medium" preset without SSR and SDFGI on M1.
      - Build UI windows once and show/hide them instead of re-instancing.
    - **Owner:** lead, agy.

28. **[P2] Night — after about 23:00 the sales floor is almost black inside, yet the GDD says night is when you restock, clean and rearrange.**
    - **Evidence:**
      - [media/playtester/14_night_store_dark_stuck_customer.jpg](media/playtester/14_night_store_dark_stuck_customer.jpg) at 23:31.
      - Compare run screenshot `035_d1_after_close` at 22:30, still lit.
    - **Fix:**
      - Keep the work lights on (dimmer, cooler) while the player is inside.
      - Add a light switch interactable.
    - **Owner:** lead.

29. **[P2] Main menu and customers — small immersion breaks.**
    - **Evidence:**
      - The menu shows the logo twice: the overlay logo sits on top of the painted sign in `menu_bg.png` (shot tour `16_main_menu`).
      - The painted two-storey storefront looks nothing like the in-game one-storey store.
      - Customers walk straight through the player's camera: a face fills the left third of [media/playtester/10_bubbles_behind_glass.jpg](media/playtester/10_bubbles_behind_glass.jpg). The customer avoidance does not include the player.
    - **Fix:**
      - Drop the overlay logo, or crop the art.
      - Use the in-engine fly-by (already coded in `main.gd` `_process`) behind a lighter vignette.
      - Add the player as an avoidance obstacle.
    - **Owner:** lead (agy: menu art crop).

### Tooling

30. **[P2] `--bot --days=N` (N>1) never finishes.**
    - **Evidence:**
      - `bot3.log` and `bot7.log` stop after `DAY 1`.
      - The day report modal pauses the tree (`push(…, true)`) and `DebugBot` uses the default process mode, so it freezes.
      - Patching `process_mode = ALWAYS` plus `ui.close_all()` locally made 7 days run (not committed).
    - **Fix:** make that change in `debug_bot.gd`.
    - **Owner:** lead.

---

## Numbers from my 3 days

| | Day 1 (Mon, sunny, 1×) | Day 2 (Tue, rain, 2×) | Day 3 (Wed, 2×) |
|---|---|---|---|
| Customers served | 103 | 37 | 33 (until 19:02, see #5) |
| Items sold | 550 | 160 | 150 |
| Revenue | $1,198.50 | $373.00 | not reported: the day never closed normally |
| Net profit | $484.56 | $65.27 | — |
| Lost: too expensive / queue / stockout | 196 / 5 / 9 | 72 / 34 / 1 | ~20 "Forget it, I'm leaving!" bubbles during the 07:00–13:00 stocking alone |
| Cash at end | $5,891.31 | $5,910.67 | $6,028.78 (23:31) |
| Stars | 3.0 → 3.83 | 3.79 | 3.2 |

Other counts:
- Stocking the first 4 cases took 46.8 s real (46 game minutes).
- First customer reached the till at 08:36, 36 minutes after opening.
- Day 1 lasts 14 real minutes from opening to closing.
- Clicks to stock one case: 1 E-tap to pick up, 1 E-hold (or 2 when the slot fills), 1 E-tap at the bin, plus about 8–12 s of walking.
- Honest run (no hidden help): **0 served, 13 angry, 55 sales lost to the queue by 11:00.**
- Driver totals over 3 days:
  - 173 customers and 860 items;
  - 765 belt clicks, of which 119 missed;
  - 716 cash-denomination clicks and 264 keypad keys;
  - Esc failed to leave the till 9 out of 9 times.
- Money curve: $5,000 → $5,891 → $5,911 → $6,029 in 3 days.
  - No level-up was reached: $1,198 + $373 + about $350 is below $2,500.
  - So in 3 days nothing unlocked and nothing new happened.

---

## Top 5

1. **Make the till work for a human:**
   - on-screen payment window (#1);
   - Esc leaves the till (#3);
   - never trap the player in the counter (#2);
   - till camera aimed at the belt, with clamped mouse-look (#4);
   - a payment watchdog and timeout, so no customer can block closing time (#5);
   - an itest that clicks through the screen instead of calling methods.
2. **Cut the clicking and the speed of the checkout:**
   - sweep-scan;
   - one-click card;
   - suggested change for cash;
   - fewer, bigger day-1 baskets;
   - a manual "open store" switch and an earlier delivery, so mornings are for stocking (#6, #10).
3. **Make stocking the heart of day 1:**
   - realistic slot capacities (no 20-high towers);
   - about 1 day of starter stock;
   - a trolley for several cases;
   - pallet cases that do not wall you in (#9, #11, #12).
4. **Give the player a reason to come back tomorrow:**
   - visible level bar;
   - 3 rolling goals;
   - level-up ceremony;
   - an actionable day report naming the problem products;
   - prices that do not get refused 25 % of the time at "market" (#19, #21, #23).
5. **A real first-time-user experience:**
   - correct first instruction;
   - spawn facing the pallet;
   - outlined targets;
   - objective tracker;
   - centred phone and SupplyNet;
   - readable customer bubbles with icons (#7, #8, #14, #15).

---

## Ideas

- **"Regulars" you recognise.** The sim already has 380 named residents with memories. Show a name tag over a returning shopper ("Musa Rahman, 5★ regular, buys cola every evening"). Let them greet you at the till by name and comment on what changed since last week ("Oh, oat milk is back!"). Bubbles plus the existing review writer are enough.
- **Morning newspaper on the counter.** A diegetic day report: a folded paper with yesterday's numbers, the weather, one resident quote and the "price index" headline. Click it to read. It replaces the modal.
- **Scanner combo.** Consecutive clean scans within 0.6 s build a combo with rising beep pitch. An exact-change payment gives a little "ding" and a tip. This turns the most tedious verb into a skill toy.
- **Price-tag gun as a physical tool.** Hold a price gun (key 2) and scroll the mouse wheel to change the price on the tag you look at, with live customer-mood emojis floating over the aisle. No modal window.
- **"Closing time" mini-ritual.** At 22:00 you flip the door sign, the lights dim aisle by aisle, the radio plays a closing song, and a time-lapse camera shows the street at night while the day's numbers count up. This is the screenshot moment players share.
- **Shop-window display.** One window slot where the player places any product. Passers-by stop and look, and the product sells +30 % the next day. Cheap to build and immediately visible.
- **Day 1 rush event.** Grand opening on day 1: a ribbon on the door, balloons, and a small crowd waiting at 08:00. It gives the first morning a goal ("Stock 6 cases before the ribbon is cut") and teaches the open-store switch.

— Playtester
