# R4 Playtester review: v0.2 content build (main @ 1862ec4)

**Status: partial. The user paused windowed play.** The windowed runs took over the user's screen, so all windowed play on this machine was stopped partway through day 1. This report covers only what was captured before then:
- one English day 1 at human pace, stopped at 19:13;
- one English 3× "fast" day 1, stopped at 20:20;
- the headless interaction test and a 7-day bot run;
- a headless repro of the sleep button.

Not done: days 2–3, the Turkish (`--lang=tr`) run, the save/corrupt/sleep-at-00:30 tests, the street walk, perf toggles, and weather. The promotion, loan, staff-hire and expansion features were opened and looked at, but not used over several days.

**Test conditions.** The game received real input events in a 1920×1080 window. The machine was heavily shared: other agents' Godot tests were running at the same time, and frame rate averaged 9 fps. Treat throughput numbers (customers served, inputs per minute) as lower bounds.

## Verdict

This build is far richer than v0.2: a nine-app phone, staff, a weekly flyer, bank loans, 25 achievements, spills and a SupplyNet with a sidebar. The new UI is clean and readable at 1080p. The till and movement fixes from R2 held.

There are still two problems a new player hits on day 1:
1. **The sleep button still does nothing** (P0, reproduced on this commit).
2. **The new spill system punishes the player before telling them anything.** A spill gives no alert; the first message arrives only after a customer has already slipped.

## 1. R2 checks: replay on this build

R1 baselines in brackets, R2 (old tree) in parentheses.

| # | Check | Result | Numbers |
|---|---|---|---|
| 1 | Till: modal rects, belt on screen, Esc, movement | **PASS** | Payment panel (1420,294) 470×492; phone (717,70) 486×940; SupplyNet (320,160) 1280×760; price editor (680,268) 560×543, all inside 1920×1080 [(−500,−330)]. Belt items off-screen: 0 of 63. Esc with a payment open leaves the till and keeps the sale; re-entering brings the panel back. Movement over 1 s: 2.04 / 3.04 / 2.76 / 2.99 m, and jump works [0.00 m]. |
| 1b | Served ≥ 20 with ≤ 5 angry by 11:00 | **FAIL (load-affected)** | 9 served, 0 angry, queue max 6 at 11:03 (R2: 9–13). The first customer only reaches the till at 09:07, 67 minutes after opening. By 19:13: 46 served, 4 angry, 27 units lost to the queue. |
| 2 | Sleep works ≤ 30 min after close | **FAIL (P0)** | The button still does nothing, see P0-1. The save and corrupt-file tests were not run. |
| 3 | Street / falling | not run | The R2 result was a PASS. |
| 4 | Inputs per customer | **PARTIAL** | Cash 8.0 per customer (n=8) [≤8] at the limit. Card 6.0 (n=1) [≤4]: FAIL. A 4–6-item basket takes 10.6 s [≤12]: PASS. The till hint still reads "[Click] Scan items on the belt" and never teaches the hold-and-sweep. |
| 5 | Starter stock | **PARTIAL** | 4 pallet cases shelved, but the pallet was only cleared at 08:01 (47 game minutes) [08:30 target met; R2 07:46–07:51]. The phone's Stock app shows **Energy Drink "Shelf 543"** at 07:04 (`r4_03_phone_tabs.jpg`), and stacks still tower over the shelf lips (`r4_07_shelf_stacks.jpg`). |
| 6 | First 10 minutes | **PARTIAL** | At spawn, 0 of 4 pallet cases are on screen: you face two empty steel racks and a white wall (`r4_01_first_view.jpg`). First case shelved 26.7 s after New store [≤90 s]: PASS. Checklist ticks on the real events: PASS. |
| 7 | Prices | **PASS** | `1,59` and `1.59` both give $1.59. `1.599` and `1,000` are rejected with a message (but the big preview still shows $1.00 for `1,000`). ".99" on $1.49 gives $1.99. Tags are readable. |
| 8 | Demand / report | not reached | Price refusals by 19:13: 31 units, against 46 served. |
| 9 | Goals visible | **PASS** | "Level 1 → 2: $2,500 to go · unlocks Dairy & fridge" in the HUD and in Today. Locked fixtures float "Coming soon · unlocks at store level N". |
| 10 | Performance | inconclusive | Average 9.3 fps, worst process frame 1.67 s, while other agents' Godot runs shared the machine. Not a valid measurement. |
| 11 | Readability | **PASS** | Phone, SupplyNet, price editor and HUD chips are crisp at 1080p. No speech bubbles were seen in the till or aisle shots. |
| 12 | Weather / sound | not run | |
| — | `--itest` | **PASS** | 100 checks, 0 failed. Covers staff, flyer and cashier persisting through save and load. |
| — | `--bot --days=7` | **PASS (structure only)** | "PASS 7 reports acknowledged". At 1–8 fps headless the bot served only 2–6 per day, so its economics are meaningless. One oddity: at 22:05 on day 3 it reports `queue=7 in_store=0` (see P2-6). |

## 2. New problems

### P0

**P0-1 · Sleep: "Lock up and sleep until morning" fades the screen and does nothing.**
- **Owner:** lead.
- **Evidence (headless repro on 1862ec4):** with `can_sleep=true` and 0 in store, the fade goes 0.51 → 1.00 → 0.38 → gone, the day stays 1, and the time moves only 22:41 → 22:45. No toast appears (log `r4n/sleepprobe.log`).
- **Cause:** `scripts/ui/phone_app.gd:190-207`. `_sleep()` calls `ui.pop(self)`, which frees the PhoneApp. The tween callback is a lambda bound to the freed phone, so `Clock.try_sleep_until_morning()` never runs.
- **Why the tests miss it:** the bot calls `Clock` directly and the itest never presses this button.
- **Effect on the player:** sleep is the fifth step of the day-1 checklist, so a new player can never finish day 1 the intended way. They must wait out the night in real time.
- **Fix:** run the tween on `ui` (`ui.create_tween()`) or call `Clock.try_sleep_until_morning()` before `ui.pop(self)`. Add an itest step that clicks this button.

### P1

**P1-1 · Spills: no alert when a spill appears, and one puddle makes customer after customer slip.**
- **Owner:** codex (incidents) / lead (toast).
- **Evidence:**
  - Honest run: spill #1 appeared at 09:43. The first message the player sees is at 12:43, "A customer slipped…", three game hours later.
  - Fast run: spill #1 at 08:57 caused **5 slips** between 09:56 and 10:34 before it was mopped. 10 slips over 3 spills by 20:20.
  - `r4_04_spill.jpg`: a pale puddle on pale tile; only the wet-floor sign makes it visible.
- **Fix:**
  - Show a toast and a HUD marker when the spill spawns ("Spill in the drinks aisle").
  - Cap slips at one per spill (or add a cooldown).
  - Make the puddle darker or glossier.
- Mopping works well: 4–6.5 s from walking up to clean, with the clear prompt "[E] Mop up the spill".

**P1-2 · Strings built before the language is applied are stuck in the OS language.**
- **Owner:** lead.
- **Evidence:** in an English game (`--lang=en`), the back-room bin prompt reads **"[E] Boş koliyi çöpe at"** (`r4_02_bin_prompt_turkish.jpg`, log 08:01). On this Turkish-OS machine, at least the bin Interactable is created before `Settings.load_all()` sets the locale (`scripts/game/main.gd`: `StoreBuilder.build()` runs before `Settings.load_all()`). The reverse also applies: a player on an English OS who picks Türkçe gets English prompts on these objects.
- **Fix:**
  - Apply the language before `StoreBuilder.build()`, and keep Interactable prompts as keys translated at display time.
  - Also re-translate them on a language change in Settings.
  - Then check all Interactables (bin, computer, till, spill, pallet) in two locales.

**P1-3 · First hour after opening is dead.**
- **Owner:** codex.
- **Evidence:** in both runs the first paying customer reaches the till at 09:04–09:07. The bot shows `in_store=0` at 08:02. The "The store is open!" toast at 08:00 is followed by 60+ real seconds of nothing to do, because the pallet is already empty and there is nothing to order until a sale happens.
- **Fix:** have 1–2 shoppers waiting at the door at 08:00 on day 1, or start the ramp at 08:05.

**P1-4 · Card payments still cost 6 inputs; cash is exactly at the 8-input limit.**
- **Owner:** lead.
- **Evidence:** honest 11:00 line: `card_inputs_avg=6.00`, `cash_inputs_avg=8.00`, `pay_clicks=57` for 9 customers.
- **Fix:**
  - Card: pre-fill the total and confirm with one key.
  - Cash: add a "Suggested change" button that fills the change, with manual counting kept as an optional skill bonus.

### P2

- **P2-1 · Customer display text is cut off at the left edge** in the till view: "OTAL $21.05", "ANK YOU" (`r4_05_payment_cash.jpg`). This is unchanged since R2. **Owner:** lead (camera yaw or display placement).
- **P2-2 · The Promotions app puts the "Print flyer" button above the product list,** greyed out, with an empty selection row (`r4_03_phone_tabs.jpg`, 5th panel). The player reads it as broken before scrolling down. Put the selection summary and the button at the bottom, under the list. **Owner:** lead.
- **P2-3 · The SupplyNet cart shows 5 of 12 lines with no scrollbar cue and no per-line price** (`r4_06_supplynet_cart.jpg`). The last line is half cut. **Owner:** lead.
- **P2-4 · `1,000` is rejected but the big price preview shows $1.00.** Keep the previous value in the preview while there is an error. **Owner:** lead.
- **P2-5 · Theme error at every start:** "A type associated with a built-in class cannot be marked as a variation of another type (variation: "Button")" from `scripts/ui/ui_kit.gd:128` (`_btn_styles`). This is harmless but noisy. **Owner:** lead.
- **P2-6 · The bot reports `queue=7 in_store=0` at 22:05 on day 3, and `queue=3` at 07:16 on day 4.** The queue list seems to keep customers who already left. This was seen only at headless 1–8 fps; recheck at normal fps. **Owner:** codex.
- **P2-7 · One shopper model shows a white blob over the head** (the bald man at the till, honest shot `till_1200`, not attached). **Owner:** agy.
- **P2-8 · Team process risk, not player-facing:** `--autostart` with no other flag (and no `--bot`, `--itest` or `--shots`) creates a new game in slot 0, the player's real save, without asking. During this round one diagnostic launch overwrote the local `save_0.json`. The previous file survives as `save_0.json.bak`. Make `--autostart` default to a test slot. **Owner:** lead.

## 3. First impressions of the new features (light, day 1 only)

- **Phone (nine apps):** the best UI in the game so far: readable, consistent, and each app opens in one click (`r4_03_phone_tabs.jpg`). Achievements shows "0 of 25 unlocked" with clear goals; it should be pinned to the Today app so day-1 players see a target. One problem: the phone does not pause the clock, so a 10-tab browse cost 10 game minutes.
- **Staff:** four roles with daily wages ($85 cashier, $75 stocker, $55 cleaner, $95 guard) and one-line descriptions. Hiring and staff behaviour over days was not exercised.
- **Loan:** three offers ($2k at 6%, $5k at 9%, $15k at 12%) are clear. Interest per day is only shown after you borrow; show it on the offer.
- **Expansion:** needs store level 5 (about $17,500 cumulative revenue), so it is unreachable in a 3-day session. Only the SupplyNet tab exists for a new player.
- **Turkish:** not played. A read of `i18n/tr.po` (620 strings, 0 empty) looks fluent overall. Two wordings to fix:
  - "Bir müşteri kaydı!" is ambiguous (*kaydı* also means "recorded"); better: "Bir müşteri kayıp düştü!".
  - "Kaydet ve masaüstüne dön" would be more natural as "Kaydet ve masaüstüne çık".

## 4. What would make this 3× better

1. **A working end of day.** Fix sleep (P0-1) and test it with a real click. The day report and the "next day" moment are the reward loop, and right now the player cannot reach them.
2. **Tell the player before you punish them.** Every incident (spill, theft, stockout tomorrow) should get a toast and a world marker when it happens, not when it has already cost rating.
3. **A first hour with something to do.** Customers at the door at 08:00 on day 1, and a pallet that takes 10 minutes, not 47.
4. **One-tap card payment, assisted change.** This would cut the most repeated action in the game by about half.
5. **Surface goals on the Today app:** next unlock, next achievement and the flyer, so day 2 has a plan.

— Playtester
