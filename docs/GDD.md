# Fresh Aisle — Game Design Document

**Genre:** first-person 3D supermarket simulator with a living time dimension ("3D + time").
**Platforms:** Steam (Windows, macOS, Linux, Steam Deck). **Engine:** Godot 4.8.
**Pitch:** Run a neighbourhood supermarket through years of changing seasons, prices and people. Every resident remembers you.

What makes it deeper than existing supermarket sims (the "4th dimension" is time):
1. **Persistent residents, not random shoppers.** ~400 named residents with homes, jobs, incomes, habits and memories. They notice empty shelves, high prices, long queues, dirty floors and expired milk, and they tell their neighbours.
2. **Time changes everything.** Hours (rush hours), weekdays (Saturday crowds, Sunday short hours), paydays, seasons (watermelon in summer, soup in winter), weather (rain = umbrellas and fewer walk-ins), years (inflation, wage growth, neighbourhood growth).
3. **Food is alive.** Fresh products spoil on a real schedule. FIFO stocking, markdowns and waste are real decisions.
4. **Markets move.** Supplier prices follow inflation plus seasonal supply; a competitor opens and starts a price war.

---

## 1. Core loops
- **Second to second:** walk, carry boxes, stock shelves, scan items, give change.
- **Hour to hour:** watch the store: queues, empty slots, spills; react (open the second till, restock milk before the 17:00 rush).
- **Day to day:** order stock for tomorrow, set prices, read the day report, pay bills.
- **Week to month:** hire staff, buy furniture, expand the store, unlock categories, plan for the season and for the competitor.
- **Year to year:** grow from one aisle to a full supermarket; the neighbourhood itself grows (or shrinks) with your reputation.

## 2. Time model
| Unit | Value |
|---|---|
| Real time per game minute (store open) | 1.0 s (settings: 0.5–2.0 s) |
| Opening hours | Mon–Sat 08:00–22:00, Sun 10:00–18:00 |
| Night | Store closed. The player can restock, clean, order and rearrange. "Go home" skips to 07:00. |
| Week | 7 days; day 1 is a Monday |
| Season | 14 days (Spring → Summer → Autumn → Winter) |
| Year | 56 days |
| Paydays | days 1 and 15 of each 28-day month: +35% traffic, +20% basket size |

Visible time: the sun moves through the windows (day/night sky), store lights turn on at dusk, the neon sign glows at night, rain on the glass, snow outside in winter. A wall clock, a calendar and the phone UI show date, time, weather and forecast.

## 3. Products
- ~60 products at launch in 8 categories (see `data/products.json`): Dry goods, Snacks, Drinks, Dairy, Frozen, Produce, Bakery, Household.
- Every product: wholesale cost, reference retail price, case size, shelf type (shelf / fridge / freezer / produce / bakery), shelf life in days (0 = never spoils), seasonal demand weights, popularity, licence level.
- **Licences** unlock categories with store level: L1 Dry goods + Snacks + Drinks, L2 Dairy (needs a fridge), L3 Produce, L4 Bakery, L5 Frozen (needs a freezer), L6 Household.
- **Freshness:** each unit carries an expiry day. Customers take the front unit. Customers check expiry: ≤ 1 day left → buy only with ≥ 30% markdown. Expired units on a shelf: reputation −0.05 each time a customer sees one; health inspection fine.
- **Markdowns:** the price gun sets a per-product price; markdown stickers (−30% / −50%) on near-expiry units.

## 4. Prices and demand
- Market reference price `P_ref(product, day) = base_price × inflation_index(day) × seasonal_supply(product, season)`.
- Inflation: 0.15–0.45% per week random walk (≈ 8–25% per year), shown in the news ticker.
- A customer buys an item on their list with probability `p = popularity_mod / (1 + e^{k·(r − 1.15)})`, where `r = shelf_price / P_ref` and `k` = price sensitivity (Bargain hunter 9, Family 6, Young worker 4, Retiree 7, Student 10, Health-conscious 3, Night-shift 5). Above 1.6× nobody buys.
- They remember: each visit updates `price_perception` (EMA of r), which affects visit frequency.

## 5. Residents (the population model)
- Start: 380 residents in 150 households. Archetypes: Student, Young worker, Family, Retiree, Bargain hunter, Health-conscious, Night-shift.
- Each resident: name, archetype, household, home distance, weekly budget (grows with the wage index), preferred shopping hours, frequency (visits/week), basket template, **loyalty (0–1)**, memory of the last 10 visits (stockouts, price perception, queue minutes, cleanliness, expired seen).
- Daily: each resident decides whether to shop today and when (frequency × loyalty × weather × weekday × payday), and builds a list from their template + season + household "running out".
- After a visit: satisfaction 0–1 → loyalty update; 5% leave a review (phone app, with their name and a sentence built from what happened).
- Word of mouth: very happy or very angry residents shift 2–3 neighbours' loyalty.
- Population growth: monthly −2% … +4% from average reputation.

## 6. Customers in the store (agents)
States: Enter → (take basket if list > 3 items) → Walk to shelf → Look (1–3 s) → Pick / skip (remember stockout) → … → Queue → Unload on belt → Pay (cash 60% / card 40%; retirees 80% cash) → Leave.
- Queue patience 3–9 min by archetype; leaving the queue drops the basket (mess) and loyalty −0.1.
- Shoplifting from week 3: 1–2% try; cameras and staff reduce it.
- Messes: dropped items, spills, trash. Cleanliness affects satisfaction.

## 7. Checkout
- Customer places items on the belt → the player clicks/scans each item (beep, item slides to the bagging area).
- **Card:** type the total on the card terminal keypad.
- **Cash:** the customer hands notes; the till opens; the player clicks notes and coins to make change. Too much = money lost; too little = complaint, loyalty −0.15.
- Hired cashiers run a till automatically (speed and error rate from skill).

## 8. Stock and logistics
- Ordering on the office computer ("SupplyNet"): catalogue with current wholesale price and trend arrow, cart, delivery options: **Next morning (07:00)** free above $150 else $15; **Express (2 h)** +$25 during store hours.
- Deliveries arrive as cardboard cases at the back door. The player carries a case, opens it at a shelf and places units (hold to fill).
- Backroom racks hold cases (capacity upgradeable).
- Slot capacity = how many units physically fit (product size vs shelf space).
- Stock view on the phone: on shelf / in backroom / sold today / days of cover / waste this week.

## 9. Store and building
- Start: 12 × 10 m shop, 2 shelves, 1 checkout, 1 drinks fridge, backroom, office corner.
- Furniture shop ("FixturePro"): shelf $350, end-cap $180, fridge $900, freezer $1 100, produce stand $400, bread rack $250, checkout $1 200, storage rack $200, security camera $300, decor, lighting upgrades.
- Build mode: move, rotate (15° snap), sell (60% refund).
- Expansions: +6 m ($6 000), +6 m ($12 000), parking lot ($9 000), storage loft ($15 000).

## 10. Staff
- "Staffly" app: candidates with name, wage/day, skills (speed, accuracy, friendliness), shift preference.
- Roles: Cashier, Stocker, Cleaner, Night stocker. Morale from wages and overtime; very low morale → quits.

## 11. Finance
- Daily: rent (by store size), utilities (lights + fridges/freezers + AC in summer / heating in winter), wages.
- Weekly: tax 18% of profit (Sunday night).
- Bank: loans ($2k / $5k / $15k) 6–12% APR; below −$500 for 3 days → game over (Career) / bailout (Relaxed).
- Day report at closing: revenue, COGS, waste, wages, bills, profit, customers served, lost sales by reason (stockout / price / queue), reputation change, top and worst products, tomorrow's weather.

## 12. Events
| Event | Trigger | Effect |
|---|---|---|
| Heatwave | summer, 20%/day | drinks ×2.2, ice cream ×3, fridge power +40% |
| Rain | weather table | −25% walk-ins, umbrellas ×6, soup ×1.5 |
| Snow | winter | −35% traffic, hot drinks/soup ×2 |
| Harvest Fair | autumn day 10 | +60% traffic, pumpkins ×8, baking ×2 |
| Winter Lights | winter day 12 | +80% traffic, chocolate ×3 |
| Competitor opens | day 30 | residents' loyalty shifts unless your prices ≤ theirs |
| Price war | random after day 30 | competitor −10% on 8 products for 7 days |
| Supplier strike | 3%/week | one category unavailable 2 days |
| Power outage | 2%/week | dairy/frozen spoil in 3 h unless generator |
| Health inspection | ≥ once/season | cleanliness, expired items, cold chain → fine or "A" certificate |

## 13. Progression
- Store level 1–20 from lifetime revenue; unlocks licences, furniture, expansions.
- 3 rolling goals. Modes: **Career**, **Relaxed**, **Sandbox**.

## 14. Presentation
- **Look:** warm, clean, slightly stylised realism. PBR materials, SDFGI on desktop / baked lightmaps on Deck, fluorescent + spot lighting, SSR floor reflections, glass fridges.
- **Audio:** store ambience (HVAC hum, chatter scaled with customer count), fridge hum zones, scanner beeps, till drawer, coins and notes, door chime, cardboard handling, footsteps per surface, rain on the roof, in-store radio with free-licensed music.
- **UI:** phone (Tab) with apps (Stock, Prices, Reviews, Bank, Staff, Goals, Settings) and the office computer (SupplyNet, FixturePro, Staffly).

## 15. Milestones
| M | Content | Gate |
|---|---|---|
| **M1 — Playable day** | Store, player, carry/stock/price, order + delivery, customers shop and queue, checkout (card + cash), clock/day/night, economy, day report, save/load, audio | One full in-game day playable; exported macOS app runs |
| M2 — Living neighbourhood | Residents, loyalty, reviews, weather, seasons, spoilage, markdowns, events | A simulated year (headless) stays stable |
| M3 — Growth | Build mode, furniture shop, expansions, licences, staff | Store grows to full size |
| M4 — Polish | Menus, settings, tutorial, accessibility, en+tr, Deck performance | 10 playtesters |
| M5 — Steam | GodotSteam, achievements, cloud saves, store page, demo | Release candidate |
