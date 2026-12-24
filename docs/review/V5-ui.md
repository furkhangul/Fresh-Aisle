# V5 Lead-UI report

Branch `feat/v5-ui`, merged with `feat/v5-codex`.

## What was added
- **First-time tips** (`scripts/ui/hints.gd`, `Hints`): 26 tips, each triggered by an existing game signal (case picked up, shelf stocked, price changed, order placed, delivery, store open, till, scan, card/cash payment, first sale, spill, expiry, theft, hire, level-up, loan, holiday, rain, new season, flyer, expansion, day end, and from Track A: low stock, challenge done, wish list). One card at a time, the rest wait in a queue (1.5 s gap). Nothing shows in a menu or while any window (including the payment panel) is open; an open window pauses the card and it returns. The card sits left of centre, auto-hides after 6-14 s, "Got it" button or Enter dismisses it, clicks pass through to the till. Seen tips are saved in settings (`tips_seen`). Settings: **Show tips** and **Replay all tips**. The two tips the first-day tutorial already covers (first case, first shelf) are marked seen silently while the tutorial runs. Automated runs (`--autostart`) never read or write the player's seen list.
- **Icons helper** (`scripts/ui/icons.gd`): `Icons.rect(name, size)` loads `assets/ui/icons/icons.json` entries when present, else shows a small text badge. Icons are used by tips, the Challenges and wish-list cards and the low-stock alert; nothing else needs changing when the pack lands.
- **Key hint bar** (`scripts/ui/key_hints.gd`, bottom centre of the HUD): up to three key/action pairs for what the player looks at and holds (pick up case, stock shelf, take back, drop case, set price, label with the price gun, help customer, interactable prompts, till: scan / leave). Keys follow rebinding.
- **HUD cleanup**: quiet top-left card (time, open/closed, date, weather, level bar), a money pill top centre (large cash, stars, a fading "+$x" change), promotion banner moved under it, the low-stock alert under the left card. Right column unchanged.
- **Track A features shown**: highlights card on the day report (best seller, busiest hour, biggest basket, profit vs yesterday, happiest and angriest review); Challenges card with streak and a Customer wish list card on the phone Today tab; low-stock alert on the HUD (`Sim.low_stock()`); "Suggest price" button in the price editor (`Pricing.suggest`); "Reorder yesterday" button in SupplyNet (fills the cart, nothing is bought until Place order).
- Small fix: `UIKit._btn_styles` no longer calls `set_type_variation("Button", "")` (an engine error printed at every start, and counted as a failure by the test runner once the theme is built in a test).
- i18n: 59 new strings in all 10 languages; `check.py` 0 missing, 0 untranslated, 0 placeholder mismatches (841 entries).

## How it was verified (all headless)
- `--import`: 0 SCRIPT ERROR. `tests/run_tests.gd`: 111/111 (new `tests/test_hints.gd`: catalogue, queue, one card at a time, blocking, tips off, replay, saved list, real game signals, key rows).
- `--itest`: 120 checks, 0 failed (new: tip card appears after a price change, hides while a window is open, returns, never repeats; key bar shows Phone/Menu when idle; Today tab Challenges card; price editor suggestion; SupplyNet Reorder button; day report opens).
- `--wtest`: 45/0. `--bot --days=7`: 7 DAY lines. `tools/validate_assets.gd`: 0 errors, 0 warnings.
- `--layout`, all 11 languages at 1.0 (new view `39_hud_tips`: tip card, widest key bar, toast): only the 14 known zh_CN tofu characters (font owned by the assets track) and one 2 px `undersized "11:30"` on the pt_BR phone status clock. At scale 1.5 for de, ru, ja, pt_BR: one near-miss (ru supply cart row, 355 vs 351 px, truncated by design with ellipsis). The first 1.5 run caught the SupplyNet window widening because of the new button; the toolbar buttons now sit in a wrapping second row.

## Not verified
- Nothing has been looked at by eye: no screenshots, so tip card position/contrast, HUD spacing and overlap with the tutorial card, the money pill and the right-hand toast column are only checked by the layout tool's rectangle tests at 1280x720-ish logical sizes (and 1.5 scale), not at 1920x1080 visually.
- Icons and the `tip_pop` sound are not in yet: text badges and the existing `ui_click` are used.
- Hints that need real play to fire (holiday, rain, theft, expansion, flyer, loan, low stock, wish) are covered by signal-level tests, not by a full playthrough.
- Gamepad: the card can only be dismissed by Enter or time (no pad button); key bar shows keyboard keys.
