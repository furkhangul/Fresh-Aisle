# V4 Lead-World report (`feat/v4-world`)

All work was verified headless only (windowed runs were blocked mid-task). Items marked "unverified visually" need the batch below.

## What changed
- **Look** (`world_fx.gd`, `quality.gd`): interior `ReflectionProbe` (box projection, refreshed each hour), fake volumetric light shafts through the shop window that follow the sun (fade with overcast and night), wet street (asphalt/sidewalk roughness and darkening, 16 puddle quads, High tier adds SSR while wet), warm window glow on the pavement at night. Frame-time work: SSIL now half-res/very-low (it cost ~10 ms of ~60 in a loaded measurement), SSAO quality per tier, soft-shadow filter per tier.
- **Quality tiers**: stored values 0 Low, 1 Medium, 2 High (unchanged), 3 new **Performance** (FSR1 at 0.67, no MSAA, no SSAO/SSIL/glow, hard shadows, no probe/shafts). The menu lists Performance, Low, Medium, High (`Quality.ORDER`).
- **Handling** (`carry_tool.gd`, `player.gd`): trolley (3 cases), pallet jack (6 cases, slower), price-label gun (E on a shelf labels at market price, RMB opens the editor) in the back room. Wheel or [C] switches the selected case. Carry weight lowers speed and raises camera bob and sway. Stocking feedback: highlight pulse (green ok, red error, blue pick-up), camera dip, existing sounds. Uses `cart.glb`/`pallet.glb`; `pallet_jack.glb` and `price_gun.glb` are looked up and fall back to box models (agy models not yet present).
- **Living store** (`customer.gd`, `customer_props.gd`, `customer_director.gd`): shoppers carry a basket or push a cart (cart for lists of 5+), ~14% bring a child who follows, price comparison pauses, 7% walk up to the player to ask for a product (press E on them: thanks and one extra item bought), queue manager moves the last shopper of a long line to a much shorter lane.
- **Decoration mode** (`store_decor.gd`, `decor_panel.gd`): design board in the back room: store name sign (own board when renamed), 4 sign styles, 6 wall paints, 5 floor tints, 2 poster slots with 7 posters. Saved as the `decor` save provider (also resets on new game and old saves).
- **Seasonal dressing** (`season_dressing.gd`): reads `Market.calendar()` (Codex API, guarded) and maps events to sets (winter, spring, lantern, halloween, school, sale). Loads `assets/props/season_<set>.glb` when agy delivers one, else a garland and caption banner.
- **Photo mode** (`photo_mode.gd`): F2 free camera, UI hidden, Space/LMB saves PNG to `user://photos/`, wheel = FOV, Shift = fast, F2/Esc exits.
- Perf probe (`perf_tool.gd`): `--perf=<file> [--quality=N] [--tweak=nossao|nossil|noglow|noshadow|nomsaa|half|nolights]` records frame ms, fps, GPU ms, render-CPU ms at 4 views.

## Public API
`Quality.apply(q, root, env)`, `Quality.level`, `Quality.fancy()`; `WorldFx.wetness`, `.refresh_probe()`; `Player.tool/cart/has_gun`, `take_tool()`, `release_tool()`, `cycle_case()`, `carry_speed_factor()`; `CarryTool.build(kind,pos,rot)`; `StoreDecor.to_save()/from_save()/apply()/reset()`; `SeasonDressing.force(set, caption)`; `PhotoMode.start()/stop()/capture()`; `Customer.help()/switch_lane()`. New input actions `cycle_case` (C), `photo_mode` (F2).

## Verification (headless, worktree)
import 0 SCRIPT ERROR; `tests/run_tests.gd` 62/62 (the timing test failed once under load); `--itest` 100 checks 0 failed; `--wtest` 45 checks 0 failed (21 new: trolley, jack, gun, decor save round-trip, season, photo, props); `--bot --days=7` PASS 7 reports; `validate_assets` 0 errors; `tools/i18n/check.py` 0 untranslated in 10 languages (48 new strings).

## Numbers
A pre-block baseline at 1920x1080 on a heavily loaded machine (load average 8 to 15 from the other tracks) gave: High 50-61 ms, Medium 29-37 ms, Low 18-23 ms per frame. These are noisy and not valid as M1 results. After-numbers for the new tiers (including Performance) were **not measured**: run `tools/v4_visual_batch.sh <dir>` on an idle machine.

## Unverified visually
Light shafts (look in the first run: visible but slightly hard-edged, alpha later lowered to 0.08), puddles and wet street (looked fine in the first run), night window glow, reflection probe, trolley/jack/gun placement and cart facing, decoration sign/paint/floor, seasonal garland, customer baskets, carts and children, Performance tier look. All shot views exist (`30..44` in `shot_tool.gd`).

## Not done
- Windowed screenshots of the last two rounds and all fps targets (60 fps on M1 not confirmed).
- agy assets (pallet jack, price gun, seasonal GLBs, child models, floor/wall PBR sets) and Codex merge not integrated; adapters fall back safely. Children reuse a shopper model at 0.62 scale.
- Trolley/jack/gun state is not saved (cases return to the floor on load); no outline shader on the target (highlight box pulse used instead).
