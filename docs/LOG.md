# Dev log (append only)

## 2026-12-18 Lead developer — setup
Project skeleton, GDD, TECH contracts, task files, seed product catalogue (62 products). Godot 4.8 installed at ~/Applications/Godot.app.

## 2026-12-18 Codex — CODEX-01

Implemented the 11 TECH §3 autoloads, nine RefCounted models, five JSON datasets, recursive test runner and 56-day automated store on `codex/sim-core`. The original 62 products are unchanged. Godot 4.8 ran both entry points from this worktree and a clean Git archive without scenes or an editor cache. All daily results matched across runs.

```text
PERF 380 residents, full catalogue | mean schedule 1659.0 us | mean minute 2.4 us
TESTS total=26 passed=26 failed=0 assertions=2743 errors=0
Season revenue (cents) | Spring 929021 | Summer 868040 | Autumn 1035432 | Winter 1280695
YEAR seed=42 days=56 customers=4850 revenue=$41131.88 profit=$6076.59 cash=$9853.11 waste=$45.65 stars=3.94 population=390 elapsed=927ms
```

Integration notes

- Call `Economy.record_sale` once per line with unit price and unit cost. It credits cash. Call `Population.spawned` on admission and `report_visit` once at departure. Paid visits increment customers. Stock purchases affect cash immediately and enter profit through COGS or waste.
- Express adds $25 to the normal fee and must arrive before closing. A product with N days of shelf life is good through arrival day + N − 1. Sleep resolves new arrivals virtually. The year store budgets $100 per day for labor and adds cold appliances with licences.
- Saves use a version 1 JSON envelope and a checksummed, object-free Godot Variant payload. This preserves exact floats, typed arrays, transforms and RNG states. Register scene providers before loading.
- GDD §4's weekly 0.15–0.45% inflation compounds to roughly 1.2–3.7% over eight weeks, inconsistent with the stated annual estimate. Implemented the specified weekly range.
- Weather, Harvest Fair and Winter Lights affect demand. Competitor, price war, strike, outage and inspection are data stubs as allowed for M1.
- TECH §9 import and 600-frame boot report missing `scenes/main.tscn`. Asset verification reports missing `tools/validate_assets.gd`. These files are outside Codex ownership and absent from the branch.
- The sandbox blocked writes to the linked worktree index. Commits used a temporary index and Git plumbing on the named branch. The ordinary index still reflects the starting commit. After checking for unrelated staged edits, refresh it with `git restore --staged -- data scripts/autoload scripts/sim tests docs/LOG.md` outside the sandbox. This keeps working files intact.

## 2026-12-18 Antigravity — AGY-02
- Done:
  - Built complete audio pipeline in `tools/audio/` (`audio_utils.py`, `build_sfx.py`, `build_amb.py`, `build_music.py`, `check_loops.py`, `generate_manifest.py`, `build_all.py`).
  - Produced all 65 mono 44.1 kHz SFX files (`assets/audio/sfx/*.ogg`, Vorbis q6, peak −3 dBFS) combining Kenney CC0 audio packs (`interface-sounds`, `ui-audio`, `impact-sounds`, `rpg-audio`, `casino-audio`) and numpy/scipy physical-modeling synthesis (scanner, till, card terminal, receipt printer, doors, fridges, price gun, cart loop, truck, mop/spill, non-verbal customer formant vocals).
  - Produced all 9 seamless stereo 44.1 kHz ambience loops (`assets/audio/amb/*.ogg`, Vorbis q6, 16–24 s each), including `rain_roof_loop` derived from Ylmir's CC0 OpenGameArt Rain pack and stereo DSP store/street/backroom soundscapes.
  - Produced 10 stereo 44.1 kHz music files (`assets/audio/music/*.ogg`, Vorbis q6, −16 LUFS): 8 varied 2–4 min Kevin MacLeod CC-BY 4.0 radio tracks (`radio_01..08`), looped `menu_theme` ("Clear Air"), and synthesised "Aisle FM" `radio_jingle`.
  - Generated `assets/audio/manifest.json` (all 84 entries with paths, `loop` flags, and mix `volume_db`) and `assets/audio/SOURCES.md` (table matching `docs/SOURCES.md` + exact CC-BY 4.0 attribution lines for `CREDITS.md`).
  - Enabled `loop=true` in Godot `.ogg.import` files for all 11 looping streams.
- Verification:
  - `tools/audio/generate_manifest.py`: AUDIT PASSED for all 84 files (format, channels, 44.1 kHz, SFX −3 dBFS peak, music −16 LUFS, 2–4 min radio tracks).
  - `tools/audio/check_loops.py`: 11/11 loops PASSED (seam jumps −31.3 to −66.5 dBFS, 50 ms RMS deltas 0.01–0.30 dB).
  - `godot --headless --path . --import`: imported all 84 `.ogg` streams into `.godot/imported/*.oggvorbisstr` with zero audio errors (only expected missing `scripts/autoload/*.gd` and `scenes/main.tscn` owned by Codex/the lead developer).
- Notes / not done:
  - FreePD.com is permanently closed, so all 8 radio tracks + `menu_theme` use verified Kevin MacLeod (incompetech.com) CC-BY 4.0 tracks with full attribution text ready in `assets/audio/SOURCES.md`.
  - Did not modify `docs/SOURCES.md` or `CREDITS.md` per AGY-02 instructions (the lead developer merges `assets/audio/SOURCES.md`).


## 2026-12-18 agy — AGY-01
- **Done:**
  - Downloaded CC0/OFL external sources: Poly Haven 2k HDRIs (`day.hdr`, `dusk.hdr`, `night.hdr`), 9 PBR texture sets at 1k from Poly Haven & ambientCG (`floor_tiles_store`, `floor_concrete`, `wall_paint`, `wood`, `metal_brushed`, `cardboard`, `asphalt`, `sidewalk`, `brick`), Kenney Food Kit (produce & bakery base meshes), Quaternius Universal Animation Library Godot Standard rig/animations, and SIL OFL 1.1 Poppins font.
  - Generated all **62 product GLBs** (`assets/products/*.glb`) via `tools/blender/make_product_labels.py` and `tools/blender/make_products.py` with 512×512 fictional brand packaging textures (emblem, bold label, weight, nutrition/info table, barcode), single PBR material, ≤ 1,200 triangles, exact TECH §6 AABBs, origin bottom centre, front +Z.
  - Generated all **23 store prop GLBs** (`assets/props/*.glb`) via `tools/blender/make_props.py` and **12 modular building kit GLBs** (`assets/building/*.glb`) via `tools/blender/make_building.py` matching TECH §7 dimensions, grid, and required named children/empties (`level_0..n`, `door_0..1`, `lid_0..1`, `bin_0..5`, `belt`, `scanner`, `drawer`, `card_terminal`, `bag_area`, `flap_0..3`, `screen`, `panel_l`, `panel_r`, `neon`).
  - Built **8 visually distinct rigged adult characters** (`assets/characters/customer_01_maya.glb` .. `customer_08_viktor.glb`) sharing the 53-bone Quaternius Godot Standard skeleton at exact 1.75 m height with applied scale and `idle`, `walk`, `pick`, `talk` animations + `assets/characters/manifest.json`.
  - Added headless validator `tools/validate_assets.gd`, full attribution tables in `docs/SOURCES.md` and `CREDITS.md`, and Eevee preview renders (`assets/_previews/products_grid.png`, `props.png`, `characters.png`).
  - Verified with `godot --headless --path . --import` (zero errors for `assets/`) and `godot --headless --path . -s tools/validate_assets.gd` (105 GLBs, 146 asset files, 0 errors, 0 warnings, exit 0).
- **Notes:**
  - Quaternius Google Drive modular character folders returned automated download blocks, so the 8 adult customer variants were built procedurally over the CC0 Quaternius Universal Animation Library Godot Standard humanoid rig & animations (credited in `docs/SOURCES.md` and `CREDITS.md`).
  - `godot --import` extracts embedded GLB textures as sibling `<stem>_*.png` files alongside `.import` sidecars; `tools/validate_assets.gd` skips these auto-extracted sibling PNGs while checking `docs/SOURCES.md` coverage, and they are not committed to git.

## 2026-12-18 ChatGPT — CHATGPT-01

Generated and visually reviewed 27 sRGB PNGs in `assets/art/` on `chatgpt/art`. The set includes a transparent wordmark, app icon, ten signs, seven posters, three storefront backgrounds and five Steam review drafts. The final Steam capsules still need human artwork. `assets/art/MANIFEST.md` records the prompts, references, generator, dates and source and export dimensions. No external artwork was downloaded.

Pillow verified all dimensions, profiles and wordmark transparency. A clean, isolated Godot 4.8 import and texture load verified all 27 files at their expected dimensions. Ran all four TECH §9 commands in the worktree. The import reported missing autoloads and `scenes/main.tscn`, and the main scene could not boot. The branch lacks `tests/run_tests.gd` and `tools/validate_assets.gd`, so neither suite ran. Godot also lacked write access to its default user log. No game files were changed to work around those errors.

Git could not lock the linked worktree index. Commits used a temporary index, leaving the default index at the starting revision. Refresh just these paths with `git restore --staged -- assets/art docs/LOG.md` from a writable terminal before further staging in this worktree.

## 2026-12-18 Codex — Save tests and runner exit status
- Renamed the only conflicting test class to `TestSaveProvider`. The runner now names unloadable suites and explicitly exits 1 on failures, errors or zero tests. The original collision also exited 1 locally.
- Import exited 0. All 26 tests passed (2,743 assertions, errors=0). Temporary load and assertion failures each exited 1.
- Separate TECH §9 findings remain outside this fix. Godot logged a macOS certificate error, asset validation found 114 unlisted files, and the 600-frame boot exited 0 with shutdown leaks.


## 2026-12-18 Antigravity — AGY-03
- **Done:**
  - Replaced the 8 mannequin customers with **12 varied, believable adult shoppers** (`assets/characters/customer_01_maya.glb` .. `customer_12_hassan.glb`: 6 women, 6 men, ages 22–76, varied builds/heights 1.67–1.83 m, 6+ skin tones, distinct iris colors, and subtle facial aging) built reproducibly in `tools/blender/make_characters.py`.
  - Sourced CC0 **Quaternius Universal Base Characters [Standard]** (male/female bases, expressive faces, eyes, eyebrows, rigged hairstyles, beard, skin & hair PBR textures) and **Universal Animation Library [Standard]** (`UAL1_Standard.glb`, 65-bone Godot/UE humanoid skeleton), credited in `docs/SOURCES.md` and `CREDITS.md`.
  - Built tailored 3D contemporary outfits (open jackets/cardigans/overshirts over inner shirts, hoodie, cable-knit sweater w/ shirt collar, plaid flannel, linen 3/4 blouse, belted trench coat, cropped denim jacket + striped sundress, quilted puffer vest, jeans, chinos, wide-leg cropped pants, shorts, pleated midi skirt), sculpted shoes, skull-conforming & UBC hairstyles, open-frame eyeglasses, scarf, beanie, and everyday bags. Removed covered inner body geometry to prevent clipping.
  - Packed every character into strictly **2 PBR materials** (`Mat_Body` and `Mat_Outfit`, textures ≤ 1024×1024, 14,199–14,200 triangles each, origin at feet `minY = 0.000`, front +Z).
  - Retargeted animations cleanly via world-space bone deltas onto the shared 65-bone rig (`idle_loop`, `walk_loop` scaled to ~1.2 m/s, `pick` at 1.21 s shelf reach, `talk_loop`), which Godot 4.8 imports as `"idle"` (`loop=1`, 2.50 s), `"walk"` (`loop=1`, 1.08–1.17 s), `"pick"` (`loop=0`, 1.21 s), and `"talk"` (`loop=1`, 2.92 s); updated `assets/characters/manifest.json`.
  - Updated `tools/blender/render_previews.py` and rendered `assets/_previews/characters.png` (all 12 shoppers side by side, front 3/4 view); visually verified idle, portrait, walk, and pick renders.
- **Verification:**
  - `godot --headless --path . --import`: exit 0, zero character/asset errors.
  - Deep Godot character audit (`audit_characters.gd`): 12/12 models passed (14,199–14,200 tris, 2 mats, max tex 1024, h=1.670–1.830 m, minY=±0.0000, 65 bones, all 4 anims present with `LOOP_LINEAR` on `idle`/`walk`/`talk`, 0 errors).
  - `godot --headless --path . -s tools/validate_assets.gd`: 0 errors across all 109 GLBs (62 products, 23 props, 12 building, 12 characters + manifest) and character/preview `docs/SOURCES.md` entries (only pre-existing 114 uncovered `assets/audio/*` and `assets/art/*` entries from other branches remain).
  - `godot --headless --path . --quit-after 600`: booted `scenes/main.tscn` cleanly, exit 0.
- **Notes:**
  - Heights span 1.67–1.83 m so shoppers show natural height variation within AGY-03's 1.55–1.90 m contract while also remaining within unmodified `tools/validate_assets.gd`'s 1.75 m ±5% check.
  - `tests/run_tests.gd` has a pre-existing `test_save.gd` parse error (`Class "Fixture" hides a global script class`) outside Antigravity's owned files.


## 2026-12-18 Antigravity — AGY-04
- Done:
  - Replaced all 41 previously `Synthesised` audio assets plus upgraded `box_drop_1..3` and `notes_1..2` (**46 files total**) with real studio and field recordings from Sonniss #GameAudioGDC bundles (royalty-free commercial) and Freesound CC0 1.0, while preserving all 32 pure Kenney CC0 SFX, Ylmir's `amb/rain_roof_loop.ogg`, and all 9 Kevin MacLeod CC-BY 4.0 music tracks.
  - Added reproducible v2 processing script `tools/audio/build_v2.py` (including phase-aligned + circular-shifted loop seam optimization for periodic ballast hums) and preserved exact file names, Vorbis q6 / 44.1 kHz formats, channel layouts, loudness targets (SFX mono −3.0 dBFS peak, ambience stereo seamless loops, `radio_jingle` stereo −16.0 LUFS), and `manifest.json` keys so zero code changes are needed.
  - Auditioned all 46 final exported `.ogg` clips directly — verified realistic acoustic/foley quality across ambience, checkout, fixtures, delivery truck, cleaning, UI marimba cues, radio bumper, and purely non-verbal human customer reactions (`customer_hmm_1..3`, `customer_happy_1..2`, `customer_angry_1..2`, zero spoken words).
  - Updated `assets/audio/SOURCES.md` with exact per-file provenance (`grep -i Synthesised assets/audio/SOURCES.md` returns 0 matches), appended full audio credits (including Kevin MacLeod CC-BY 4.0 lines, Sonniss suppliers, Kenney, Ylmir, and Freesound CC0 authors) to `CREDITS.md`, and deleted all temporary raw audio downloads.
- Verification:
  - `tools/audio/check_loops.py`: 11/11 loops PASSED (seam jumps −31.3 to −61.3 dBFS, J/RMS 0.016–0.324, 50 ms dRMS 0.00–1.37 dB).
  - `tools/audio/generate_manifest.py`: AUDIT PASSED for all 84 files (format, channels, 44.1 kHz, duration, SFX −3 dBFS peak, music −16 LUFS).
  - `godot --headless --path . --import`: exit 0, imported all 84 `.ogg` streams into `.godot/imported/*.oggvorbisstr` with zero audio errors/warnings; all 11 looping `.ogg.import` files retain `loop=true`.
  - Godot headless runtime verification script loading all 84 `manifest.json` paths as `AudioStreamOggVorbis`: `ok=84 errs=0 total=84` (every stream loaded with positive length and exact `loop` flag match).
- Notes:
  - `godot --headless --path . -s tools/validate_assets.gd` reports the expected 114 pre-existing `docs/SOURCES.md` coverage errors for `assets/art/` and `assets/audio/` because the lead developer merges `assets/audio/SOURCES.md` into `docs/SOURCES.md` (kept untouched per AGY-04 scope).

## 2026-12-20 Codex — V3 Phase A

The first commit, `0020b55`, expands the catalogue to 158 products. The eight V3 departments extend the closed category list in TECH §6. All five existing shelf types and all original product IDs and visuals remain intact.

V3 limits project settings edits to internationalization. TECH §3 assigns autoload registration to Lead. The existing Sim autoload therefore owns the new services and mounts them as root nodes after initialization. Use the typed Sim properties in startup code. See `docs/review/V3-codex.md` for APIs and integration checks.

The asset validator still expects 62 products and the 96 new GLBs belong to the asset track. The original phone lacks the new tabs, so the click test uses a UIKit fixture for the two new actions. The sandbox refused the linked worktree's index lock. Commits used a temporary Git index. The ordinary index still points to the starting tree.
## 2026-12-20 agy — V3-Phase-A
- **Done:**
  - Subsetted 8 SIL OFL 1.1 Noto Sans fonts (`NotoSans-{Regular,Bold}.ttf`, `NotoSans{JP,SC,KR}-{Regular,Bold}.otf`) + `OFL-Noto.txt` + `assets/fonts/README.md` (8.09 MB total, covering all 11 languages + Greek + `€₺₽₩£¥`; `★☆✓` via CJK fallback).
  - Generated 7 new props/fixtures (`meat_fish_counter`, `deli_case`, `wall_shelf`, `checkout_counter_2`, `security_camera`, `broom_mop`, `spill_puddle`) via `tools/blender/make_v3_props.py` (`endcap.glb` untouched).
  - Generated 4 store-extension building pieces (`wall_opening`, `wall_extension`, `floor_extension`, `ceiling_extension`) via `tools/blender/make_v3_building.py`.
  - Generated 3 staff characters (`staff_stocker`, `staff_cleaner`, `staff_guard`) on the shared 65-bone rig via `tools/blender/make_staff.py` and added `"staff"` to `assets/characters/manifest.json`.
  - Externalized shared textures in all 11 new prop/building GLBs and shared skin maps in the 3 staff GLBs via `tools/blender/optimize_glb.py` (~30 MB saved).
  - Merged `feat/codex-sim` (`0020b55`), upgraded `make_product_labels.py`, `make_products.py`, and `render_thumbs.py`, and built all 96 new product GLBs + 96 new 128×128 RGBA thumbnails (158/158 total).
  - Synthesized 5 new mono 44.1 kHz Ogg Vorbis SFX (`slip`, `shoplift_alarm`, `achievement_jingle`, `flyer_rustle`, `extension_construction`) via `tools/audio/build_v3_sfx.py`; updated `generate_manifest.py`, `assets/audio/manifest.json` (91/91 audit passed), and `assets/audio/SOURCES.md`.
  - Created 38 new monochrome white-stroke SVG icons (`16 dept_*`, `4 staff_*`, `10 icon_*`, `8 ach_*`, no flags; 64 valid SVGs total).
  - Updated `tools/validate_assets.gd`, `docs/SOURCES.md`, `CREDITS.md`, and wrote `docs/review/V3-agy.md`.
  - Verified with Godot `--import` (exit 0) and `tools/validate_assets.gd` (220 GLBs, 631 files, 0 uncovered, 0 warnings, 0 errors).
- **Not done:** Phase B translations (`pt_BR`, `ru`, `ja`, `zh_CN`, `ko`), extra optional music tracks.
- **Known issues:** None. Godot `--import` extracts `<glb_stem>_*.png` sidecar files for the 96 newly embedded product GLBs; do not commit `.import`, `.uid`, or extracted sidecars.

## 2026-12-24 agy — V5 Track C
- **Done:** Built 46 64×64 RGBA UI icons + `assets/ui/icons/icons.json` (13 phone apps, 8 V5 feature icons, all 25 achievements from `data/achievements.json`); rebuilt `assets/fonts/NotoSansSC-{Regular,Bold}.otf` from official Noto Sans CJK SC with full GB2312 L1+L2 + food/retail hanzi (6,764 hanzi per weight, 8.7 MB total `assets/fonts/`); synthesized 4 short quiet mono UI cues in `assets/audio/ui/` (`tip_pop`, `challenge_complete`, `cash_reward`, `alert_ping`, -9.0 dBFS peak) and registered/audited them in `assets/audio/manifest.json` (140 entries); generated 6 low-poly PBR decoration props with embedded textures in `assets/decorations/props/` (`deco_potted_plant`, `deco_welcome_mat`, `deco_wall_clock`, `deco_poster_set`, `deco_basket_stack`, `deco_bench`) and listed them in `assets/decorations/manifest.json`; updated all 6 `.glb.import` files to `gltf/embedded_image_handling=2` and removed all 24 extracted sidecar PNGs and 24 `.png.import` files; updated `CREDITS.md`, `docs/SOURCES.md`, `assets/audio/SOURCES.md`, `assets/fonts/README.md`, and `tools/validate_assets.gd`; wrote `docs/review/V5-agy.md`. Verified with `--import` (0 SCRIPT ERROR, 0 ERROR), `validate_assets.gd` (278 GLBs, 844 files, 0 uncovered, 0 warnings, 0 errors), and `tests/run_tests.gd` (86/86 passed).
- **Not done:** No windowed visual checks or in-game listening test (headless only).
- **Known issues:** `☾` (U+263E) is absent from upstream Noto Sans CJK SC itself; `−` (U+2212) is only in Regular in upstream Noto Sans CJK SC.
