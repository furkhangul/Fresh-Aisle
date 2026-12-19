# Fresh Aisle v0.1.0 · Round 2 · Playtester

My question for every finding in R1-codex and R1-agy: would someone who bought this on Steam notice it in their first three evenings, and would it change whether they keep playing? I checked claims against the code at the `3548809` tree. Where I reference my own round, "PT#n" means R1-playtester finding n, "CX#n" means R1-codex and "AG#n" means R1-agy.

Short version: the three reviews agree on the important part. **The till, the save and the street can each end a session. Until those three are fixed, nothing else matters.** After that, the biggest player-facing gap is that **difficulty sits in the wrong place**. Day 1 is hard because of clicking, and easy because of free stock. v0.2 should move the pressure from mechanical input to decisions.

## 1. Duplicates (one root cause each)

| # | Merged item | Seen as | Root cause (verified) |
|---|---|---|---|
| D1 | **Modals placed off-screen or in the corner** | PT#1 (payment window at (−500,−330)), PT#14 (phone/SupplyNet top-left), AG#6 | `set_anchors_preset(PRESET_FULL_RECT)` is called in `_ready` on a Control already under a CanvasLayer, so the rect stays zero. `payment_panel.gd:27`, `phone_app.gd:10`, `supply_app.gd:22`. One helper using `set_anchors_and_offsets_preset` fixes all three. |
| D2 | **Till trap** | PT#2 (stuck after G), PT#3 (Esc dead), PT#4 (belt off-screen, pole in view), CX#1, CX#2, AG#15 (duplicate display pole) | (a) The station collider is on layer 1\|2 (`interactable.gd:14`) and overlaps the cashier point (`checkout.gd:72-73,338-341`). It pushes the player to Z=2.318. **Codex measured exactly the same 2.318 that my stuck test logged at (3.35, 0, 2.318).** (b) `ui_root.gd:101-106` handles Esc and calls `set_input_as_handled()` before `checkout.gd:236-244` sees it. (c) A fixed −0.62 pitch with no look, plus a second pole built at `checkout.gd:55-57` that blocks the belt. |
| D3 | **Phantom shoppers block sleep** | PT#5 (customer stuck in "paying" from 19:02 with no panel), CX#4 (orphan visits after Continue), CX#5 (old queue survives New Game) | The visit state and the body/queue state are never reconciled. `customer.gd` `_check_patience` returns early in `S.PAY`, so a lost payment never times out. The sleep check uses `Population.in_store == 0` (`phone_app.gd:68`), which counts visits, not bodies. |
| D4 | **Shelf count ≠ what you see** | PT#9 (750 chocolate, towers 20 high, phone stock "overfull"), CX#7 (free stock hides failure), CX#24 (9,894 stored vs 7,876 drawn) | The starter fill uses `Inventory.slot_capacity × 0.4–0.8` (`main.gd:198-218`). That capacity is volumetric and ignores the gaps that `fixture.gd:164-175` draws. One packing function should serve both. |
| D5 | **Price entry** | PT#20 (".99" turns $1.49 into $0.99, `ui_root.gd:182`), CX#12 + CX#25 (`"1,59"` → $159, `money.gd:20`) | The price editor has no validation. **This team's own players type commas**, so CX#25 will happen on the first evening. |
| D6 | **Speech bubbles** | PT#15 (unreadable, first-word nouns), AG#17 (through walls, first word) | `customer.gd:66-72`: pixel_size 0.004 × font 40 gives letters about 16 cm tall with no distance limit. `_short()` takes the first word (`customer.gd:330`). Correction to AG#17: the code never sets `no_depth_test`, so bubbles are not drawn through walls. You see them through the glass storefront. The fix is `visibility_range_end`, not depth testing. |
| D7 | **Customer teleports** | PT#24 (2–29 teleports a day), CX#23 (32/50/111 recoveries) | `customer.gd:187-194` nudges a body 0.6 m after 7 s stuck. |
| D8 | **Frame rate** | PT#27 (35–47 fps on M1), CX#22 (58 ms stall per arrival), CX#29 + AG#8 (crowd tweens every frame), AG#7 (quality settings are dead code), AG#20 (FXAA on top of MSAA) | `customer_director.gd:54-55` calls `Sfx.ambience` every frame. `sfx.gd:147-148` starts a new tween each time. `day_night.gd:17` creates an unnamed WorldEnvironment, so `settings.gd:57` finds nothing. Bodies are built synchronously at `customer_director.gd:15-22`. |
| D9 | **Day report / money story** | PT#23, CX#7 (no cash bridge), CX#14 (more "customers" than visitors), AG#19 (`-$0.00`) | The report mixes events, units and visits. Stock purchases are missing from the cash explanation (`ui_root.gd:282-295`). |
| D10 | **No goal** | PT#21, CX#20 | The next unlock and the revenue gap are never shown. |
| D11 | **Bot hangs after day 1** | PT#30, CX#28 | The report modal pauses the tree (`ui_root.gd:73-80`), and `debug_bot.gd` never dismisses it. |
| D12 | **Main menu logo twice** | PT#29, AG#18 | `ui_root.gd:339-346` draws a logo over `menu_bg.png`, which already has one. |
| D13 | **Validator red** | CX#30, AG#26 | 114 uncovered files. This is a release gate, not a player issue. |

## 2. Disagreements

**R1-agy.** Its look and sound audit is excellent. Its severity scale is not a player's scale: 11 P0s, and five of them nobody would refund over.

| AG# | Their pri | Mine | Why |
|---|---|---|---|
| 1 cashier UV checkerboard | P0 | **P2** | I cropped their own shot at 2× ([r2_01_cashier_crop_2x.jpg](media/playtester/r2_01_cashier_crop_2x.jpg)). At 1080p it reads as salt-and-pepper hair and a quilted vest. The cashier also only exists after you hire one. The floating `CASHIER` label is the real eyesore, and it is a one-line fix. |
| 2 price tags buried | P0 | **P1, top 12** | Underrated in their framing, which is about geometry. The player problem is that **you cannot read a single price on a shelf** ([r2_02_shelf_tags_no_price.jpg](media/playtester/r2_02_shelf_tags_no_price.jpg)). `fixture.gd:60` centres the two-line `"$X.XX\nName"` label 2.5 cm below the shelf lip, so the price line sits inside the rail. In a pricing game this matters more than any texture. The fridge/freezer/produce height table is a good catch and belongs in the same fix. |
| 3 floating backpack | P0 | P2 | Visible if you stare. It doesn't stop play. |
| 4 rack through roller door | P0 | P2 | Seen once per delivery in a room that is a corridor. Move the rack 0.5 m. |
| 5 weather not shown | P0 | **P1** | Real: `weather.gd:16-20` never emits on new game, and `DayNight.setup` never applies it. I rank it for a gameplay reason the audit missed: rain cut my day 2 to 37 served, from 103. The player sees sun and thinks they did something wrong. Only the emit and initial apply belong in v0.2. Puddles and wet asphalt do not. |
| 7 WorldEnvironment + GI | P0 | split | The naming bug is a cheap and valuable P1: a player with 35–47 fps changes the preset and nothing happens. LightmapGI/VoxelGI/SDFGI/fog in the same item goes the wrong way: **the game already misses 60 fps on an M1**. See the cut list. |
| 8 crowd tweens | P0 | P1 | Real (D8). It is not audible, but it costs frames. |
| 9 ambience under menu | P0 | P2 | Annoying but harmless. Fix it with the tweens. |
| 10 no audio DSP | P0 | **P2** | No one refunds a grocery game for missing reverb. Add a master limiter and stop there. |
| 11 125 MB of PNG duplicates | P0 | **P2** | The whole game is 265 MB, smaller than any store sim on Steam. Backface culling is worth checking as a performance item. The deduplication can wait for packaging. |
| 14 street tree, void | P1 | cut | You are inside the store 95% of the time. |
| 16 floor, ceiling, billboards | P1 | P2 | The "Coming soon" billboards are the useful part. They were also my PT#13 (locked fixtures read as goals, but say nothing about how far away the goal is). |
| 19 fonts, `-$0.00` | P1 | **P1, top 12** | Underrated. Poppins already sits in `tools/blender/fonts/`, unused. Wiring it costs about 10 minutes and every screen gets better. |
| 21 product normal maps | P1 | cut | Invisible at shelf distance next to buried prices. |
| 22 Esc drops settings | P1 | **P1** | Verified. Only the window's close callback calls `Settings.save()` (`ui_root.gd:230-232`). The Esc path is `ui_root.gd:105-106` → `pop()`, which does not save. Your settings are gone on the next launch, and players notice that. |
| 24 harsh recordings | P1 | partial | Two of the eight matter because you hear them constantly: `card_approved` plays on every card payment (`checkout.gd:301`), dozens of times a day, and the 4.85 kHz fluorescent hum is always on. Replace those two and cut the other six. |
| 28 stocking juice | P2 | cut for v0.2 | Reduce stocking clicks first (PT#12). Then animate. |

**R1-codex.** Its findings are almost all real. I reran the logic for #3, #9 and #10 in code and agree. My disagreements are about severity for a player and about some of the fixes.

| CX# | Their pri | Mine | Why |
|---|---|---|---|
| 3 fall off street | P0 | **P0, agree** | Day 1, the doors are open, and curious players walk outside. Sidewalk collision ends at Z=8.75 and the road has no collider (`store_builder.gd:164-171`). A save that keeps falling after Continue is a refund. |
| 4, 5 orphans, stale queue | P0 | **P0, agree** | Players do save and quit mid-shift. This is the same "cannot sleep" dead end I hit through a different door (D3). |
| 6 corrupt save overwritten | P0 | P1 | It needs a damaged file, which is rare. Keep the fix, which is small. |
| 8 day-1 difficulty | P1 | **P0 for the player** | Codex wrote "actual player timing remains unmeasured". It is measured. With honest clicks and no fallbacks, my run served **0 customers with 13 angry by 11:00** (the payment panel was off-screen). With a superhuman driver it served 103, using 765 belt clicks, 716 denomination clicks and 264 keypad presses. Their slow profile (55 paid, 55 angry) is the optimistic case for a human. Also verified: **day 1 is a payday** (`visit_planner.gd:9`, `(day-1) % interval == 0`), so the tutorial day gets 1.35× traffic and 1.2× baskets. |
| 9 free payroll | P1 | P1 | A real exploit. Most players hire a cashier precisely because the till hurts, so fix PT#6 first or the exploit becomes the meta. |
| 10 sleep after midnight | P1 | **P1, top 12** | Verified: `clock.gd:88-91` adds `DAY - minutes%DAY + 420`, so at 00:30 you wake on day N+2. A player who stays up late "to finish stocking" loses a day. That is a rage-quit, not an exploit. |
| 11 overpaid change kept | P1 | P2 | Codex's fix (a drawer reconciliation ledger) is too much. The customer should say "You gave me too little" or "too much" on the spot, with a loyalty hit that scales with the error. |
| 12 one comma kills regulars | P1 | fold into D5 | Fix the parser and the permanent damage cannot happen. The perception decay is still worth having for real price mistakes. |
| 13 pricing everyone out raises stars | P1 | P2 | Correct, but a new player never prices at 1.6×. My problem is the opposite: about 25% refusals at **market** price (PT#19). |
| 14 loss counts > visitors | P1 | P1 | Agree. I saw "206 customers put items back" on a 119-visit day and stopped trusting the phone. |
| 15, 16 spoilage, baguette | P1 | P1, next in line | Real from week 2. It is ranked #13: it just missed the cut. |
| 17, 18, 21 assortment, 100-case dock, insolvency | P1 | P2 | Late-game or edge cases. For #18, cap the order quantity to free dock cells, a one-line guard. |
| 19 year test is optimistic | P1 | tooling | Right. Rerun it with service rates from my round-3 replay, not from guesses. |
| 20 competitor event | P1 | cut for v0.2 | Day-30 content. Nobody reaches day 30 in v0.1. "Show the next goal" (D10) is the v0.2 part. |
| 22 58 ms per arrival | P1 | **P1, underrated** | With an arrival roughly every 6 s, that is a visible hitch all day. Together with D8 this explains my 35–47 fps. |

## 3. Conflicts between proposals

**C1. "Remove free starter stock / harder economy" (CX#7) vs "less clicking, gentler day 1" (PT#6, #9, #10).** These are not opposites. Both reviews show day 1 with the **pressure in the wrong place and the slack in the wrong place**:
- Too hard: mechanical input (about 10 inputs per customer, a customer every ~6 s, payday traffic on the tutorial day).
- Too easy: money ($8,689 of free retail stock, so a store that never orders still ends 14 days at $8,018).

Resolution, in this order:
1. **Make the till humane first** (top 12 #1 and #4). Then measure real service time in my round-3 replay.
2. **Day 1 is not a payday.** Shift paydays so the first lands on day 3 or later. Ramp day-1 traffic: about 50% before 11:00, normal after.
3. **Starter stock = about 1.5 days of forecast demand** (Codex's number) in honest slot quantities (D4). **4–6 cases on the pallet** keep a hands-on stocking lesson in the first 10 minutes. No product is above 1.5 days.
4. Fix the 07:00 delivery / 08:00 open squeeze (PT#10). Deliver at 06:00, or give a "receive order" mode that shelves at 1 input per case on day 1.
5. **The economy gets harder through needing to order**, not through stricter refusals. By the day-2 evening, an un-ordered store must show stockouts and a red "tomorrow you will run out of: …" list (Codex's idea). Lower the market-price refusal rate to ≤10% so the player isn't punished for prices they didn't choose.
6. Show a cash bridge in the day report (D9), so a losing week reads as losing.

**C2. "More fidelity" (AG#7 GI/reflections/fog, AG#17 baskets and talk animations) vs the frame budget (PT#27, CX#22).** Fix D8 first and set a gate: 60 fps at 1080p, Medium, 14 shoppers on an M1. Spend visual budget only where it stays above the gate. One interior ReflectionProbe may fit. GI does not, for v0.2.

**C3. "More customer feedback" (bubbles, CX#14 per-product losses) vs "less noise" (PT#15, AG#6 bubbles behind modals).**
- Bubbles: only for shoppers within about 8 m, at most 3 at a time, with the full short product name. Hide them while a modal is open.
- Exact per-product loss reasons go in the phone and the day report as a table, not floating text.

**C4. Manual cash counting (genre staple, CX#11 strictness) vs click tedium (PT#6).** Keep counting change: it is the genre's minigame. Make it fast:
- Denomination buttons at least 64 px.
- The "Give change" total shown live.
- Card is about 70% of day-1 payments.
- Customers react instantly to wrong change instead of using ledger reconciliation.

The cashier is the mid-game upgrade with a real wage (CX#9 fixed), not the escape from a broken till.

**C5. Esc semantics.** Mine: leave the till. Codex's: keep the pending payment. Do both. Esc closes the payment panel but keeps the transaction; a second Esc leaves the till. The customer waits at the counter with a patience timer (D3) instead of being stuck forever.

## 4. v0.2 Top 12 (ranked, all areas)

| # | What | Why (player view) | Owner |
|---|---|---|---|
| 1 | **Human-usable till**: one anchor helper for every modal (D1). Ray-only station collider and a free exit point. Esc closes payment, then leaves the till (C5). The till camera frames the whole belt with mouse-look. Remove the duplicate pole (D2). An itest that uses real screen clicks and key events. | Today the first customer cannot be served by a human. | lead |
| 2 | **Never lose progress**: restore visits with bodies, queue and payment on Continue. Fully reset on New Game. Never overwrite an unreadable save. Stay in the menu when a save fails. Paying customers time out. Sleep after midnight wakes the next morning, not the day after. | Save → Continue → "you can't sleep" ends the game. Losing a day to sleep feels like a bug, because it is one. | lead |
| 3 | **Street boundary and fall rescue**: collide the road edge, respawn at the last safe floor, sanitise the loaded Y. | Five seconds of walking can ruin the save. | lead |
| 4 | **Checkout pace**: click-and-hold to scan the next item, larger belt hit areas, card as the default on day 1, live change total, large denomination buttons. Day 1 is not a payday, and traffic ramps up. | ~10 inputs per customer every ~6 s is not a game. | lead (input) + codex (traffic) |
| 5 | **Honest starter store**: ~1.5 days of stock in real slot quantities (D4), 4–6 cases on the pallet, delivery before opening, a "tomorrow you will run out" list. | It fixes the 20-high towers and gives day 1 a stocking task and day 2 a reason to order. | codex (numbers) + lead (fill/packing) |
| 6 | **First 10 minutes**: a correct first hint (the pallet is in the back room, not "behind you"), plus an on-screen objectives checklist: stock a case, check a price, serve 3 customers, place an order, sleep. Each step is ticked by the real event. | Five toasts and a wrong direction are the whole tutorial today. | lead |
| 7 | **Prices you can read and type**: the price line visible on every fixture type (AG#2 heights). The parser accepts `1,59` and rejects ambiguous input. ".99" never lowers below the market price by more than $0.50. | It's a pricing game, and you can't see or safely type a price. | lead |
| 8 | **Fair, legible demand**: ≤10% refusals at market price. Loss counts as distinct visits plus units per product. Reviews that match the score. A cash bridge and no `-$0.00` in the day report. | Today the phone shows numbers the player can't believe, so they stop reading it. | codex |
| 9 | **A visible next goal**: HUD/phone "Level 2: $1,312 to go → unlocks Bakery". First-week goals in the checklist from #6. Locked fixtures show their level. | It gives the player a reason to start day 4. | codex (numbers) + lead (UI) |
| 10 | **60 fps gate**: preload and stagger customer bodies. Change the crowd mix only when the count changes. Name the WorldEnvironment so presets work. No FXAA when MSAA is on. Settings saved on Esc. | 35–47 fps plus a hitch at every arrival; quality presets that do nothing. | lead |
| 11 | **Readability pass**: Poppins wired through UIKit. Bubbles get a distance cull, full names and a cap of 3. A backdrop pill for the HUD hints. The floating `CASHIER` label and the menu's second logo removed. | Every screen gets easier to read for little effort. | agy (fonts, icons) + lead |
| 12 | **What you see and hear matches the simulation**: apply the weather on new game or load (AG#5, emit and apply only). Replace `card_approved` and the fluorescent hum. Stop ambience at the menu. | Rain halves traffic under a sunny sky. The two sounds you hear dozens of times a day grate. | lead + agy (2 audio files) |

Just below the line: #13 spoilage disposal and baguette shelf life (CX#15, #16); #14 customer unstick replan (D7); #15 cashier wage settled at hire (CX#9).

## 5. What I will verify in round 3 (replay, not code)

I own no code. In round 3 I replay with the same harness approach as R1: a throwaway driver that sends **real `InputEvent`s**, a 1920×1080 window, and screenshots I look at. It is not committed. I run two modes:
- "honest": no fallback shortcuts, about 0.8 s between clicks, close to human speed;
- "fast": the R1 driver, for comparison.

R1 baselines are in brackets.

| Top # | Exact check | Pass |
|---|---|---|
| 1 | New game → walk to the till → E. Probe the PaymentPanel/Phone/SupplyNet `get_global_rect()`. Project all belt item AABBs at the default FOV. Press Esc once, then twice. Hold W/A/S/D/Space for 1 s each. Honest day 1 until 11:00. | All modal rects inside 1920×1080 [(−500,−330)]. Every belt item on-screen [first item at x=2,415+]. Esc #1 closes payment with the transaction kept; Esc #2 gives `input_enabled=true` [9/9 failed]. ≥1 m moved in each direction [0.00 m]. Honest run: **served ≥ 20, angry ≤ 5 by 11:00** [0 / 13]. Screenshots matching R1 03/04/06/07. |
| 2 | Save at the first arrival → menu → Continue, ×5. New Game right after a mid-scan save. Write `{bad` into slot 9 → Continue. Sleep at 00:30. Play to 22:00 and check sleep. | Live bodies == `Population.in_store` each time [1/0 … 14/0]. The first new customer is served at index 0. The slot file is byte-identical, with an error shown [overwritten]. Wake on day N+1 at 07:00 [N+2]. The sleep button is enabled ≤ 30 game min after close on 3 consecutive days [day 3: stuck from 19:02]. |
| 3 | From the entrance, hold W for 10 s at 0°, ±45°, 90° and 180°, plus jump spam. F5 at the curb → Continue. | Y ≥ −0.3 at all times [−50.97 at tick 300]. Y ≥ 0 after Continue. |
| 4 | Honest day 1: count inputs per customer for 20 customers (belt + payment), wall time per 5-item basket, max queue length. | Card ≤ 4 inputs, cash ≤ 8 [~10 average; 765 belt + 716 denomination + 264 keypad for 103]. 5-item basket ≤ 12 s. Queue ≤ 5 [8–9]. Day-1 visits < day-3 visits (payday moved). |
| 5 | Day 1 08:00 screenshot of the snacks aisle (R1 08). Phone stock vs drawn units for 10 slots. Stock every pallet case, then sleep with no order; day 2. | No stack above its fixture level; phone count == drawn count [750 / 20-high]. Pallet cleared by 08:30 game time [3+ game hours for 12–16 cases]. The day-2 report lists stockouts and the "tomorrow you run out" list is non-empty [stockouts 1 → 17 → 44 with no warning]. |
| 6 | Fresh profile, new game, no keys for 3 s, then follow only on-screen text. | The first hint's target is in view or arrowed [a wall, R1 02]. Each checklist step ticks on its real event. First case shelved ≤ 90 s real. First paid customer ≤ 4 min real. |
| 7 | Close-ups at 1.5 m of dry, fridge, freezer, produce and bakery tags. Price editor: type `1,59`, `1.59`, `1.599`, `1,000`; press ".99" on $1.49. | `$X.XX` readable on all 5 [names only]. `1,59` → $1.59; ambiguous input rejected with a message [$159]. ".99" gives $1.49 or $1.99 [$0.99]. |
| 8 | Day 1 at market prices with no edits. Read the phone and the report. Day 2 at 1.6× on one staple. | Price refusals ≤ 10% of visits [~206 events on ~119 visits]. No count exceeds visitors. The report shows open cash → receipts → stock spend → bills → close cash, with no `-$0.00`. Stars fall at 1.6× [rose]. |
| 9 | Screenshots of the HUD and phone at 08:00 on day 1 and day 3. | The next unlock and the $ gap are visible on both. The locked fixture shows its level. |
| 10 | Windowed 1080p, Medium, 2 min at the 14-shopper cap, frame times logged. Toggle Low/High. Esc out of Settings → relaunch. | Average ≥ 55 fps [35–47]. Worst frame at arrival ≤ 33 ms [58 ms per CX#22]. Low vs High differ by ≥ 10% fps (proves the env is found). The setting persists after the relaunch. |
| 11 | Screenshots: bubbles at 3 m and from the street, phone, SupplyNet, HUD hints on the floor, main menu. | No bubble beyond 8 m. ≤ 3 bubbles at once. Full names [first words like "wildflower?"]. Poppins visible. One logo [two]. Hints readable on bright tile. |
| 12 | Seed with day-1 rain: screenshot at 08:00. Count `card_approved` plays per day. Quit to menu and query the `Sfx._amb` players. | Rain and overcast visible on load [sunny]. The chime is replaced. 0 ambience players running at the menu. |

Also, every round: `--itest` (must include a real-click checkout), `--bot --days=7` (must print 7 reports without a hang [hung after day 1]), and the `--shots` tour sheet compared with R1.

## 6. Cut list (not for v0.2)

| Cut | Source | Why |
|---|---|---|
| LightmapGI / VoxelGI / SDFGI, fog, box-projected probes everywhere | AG#7 | It breaks the 60 fps gate on the hardware we tested. Revisit after #10 passes. |
| Product normal maps, produce roughness tuning, prop size drift, sign triangle count | AG#21, #30 | Invisible at play distance. |
| Full audio DSP chain (room reverb, PA EQ, exterior occlusion LPF) | AG#10 | A master limiter only. |
| Six of the eight "harsh" recordings, radio rework (distributed speakers, new jingle, track replacement) | AG#23, #24 | Keep the two you hear constantly. For the radio, shuffle and apply the manifest volume (two lines). |
| Street dressing: new trees, skyline, cars, crosswalk, seasonal curbside | AG#14, ideas | Outside the play space. |
| Character retexture across 12 GLBs, rigid skirt | AG#1, #3 | Not visible at 1080p. Only a backpack offset if it is one transform. |
| Phone redesign as a vertical smartphone with an icon grid | AG#6 | Centring and dimming fix the player problem. |
| Live 3D menu background | AG#18 | Remove the second logo and stop rendering the hidden fly-by. That's all. |
| Animated case flaps, fly-to-shelf tweens, stacking jitter | AG#28 | Cut stocking inputs first. Animation on a tedious action is still tedious. |
| GLB/PNG deduplication of 125 MB | AG#11 | Not player-facing. Do it at packaging time. Backface culling only if profiling shows it. |
| Competitor / price-war events | CX#20 | Day-30 content. The v0.2 job is getting players to day 4. |
| Insolvency bailout mode, extra fixtures per unlock, dock overflow truck | CX#17, #18, #21 | Edge cases. Add a one-line order-size guard against dock cells instead. |
| Drawer reconciliation ledger for wrong change | CX#11 | Replace with an instant customer reaction (C4). |
| Second constrained year simulation | CX#19 | Valuable once round 3 has measured human service rates. Not before. |

Not cut, but outside the ranking: the asset validator and credits (D13) are a **legal release gate**. They have to be green before any public build, whatever the gameplay rank.

— Playtester
