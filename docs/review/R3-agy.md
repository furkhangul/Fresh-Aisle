# Fresh Aisle v0.2 — Round 3 Fix Report (Antigravity)

**Branch:** `fix/agy`  
**Scope:** Strictly owned paths (`assets/**` excluding `assets/art/**`, `tools/blender/**`, `tools/audio/**`, `CREDITS.md`, `docs/SOURCES.md`, plus this report). Zero edits to `scripts/**`, `scenes/**`, `data/**`, `project.godot`, `assets/art/**`, or `tools/validate_assets.gd`. Zero renames of existing GLB files, required child node names, texture folders, or audio manifest keys.

---

## 1. Summary of Changes

1. **Fridge Glass, Hero Props & Street Kit (`tools/blender/make_props.py`, `make_building.py`)**
   - `fridge_upright.glb`: cleared milky glass (`alpha=0.26` → `0.06`, `roughness=0.04`, kept `doubleSided=true`), added cool-white interior LED strips (`(0.86, 0.95, 1.0)`, emission `1.5`), kept `door_0/1` and `level_0..4` at exact heights (`0.34, 0.66, 0.98, 1.30, 1.62`).
   - `checkout_counter.glb`: ribbed conveyor cleats + guide rails + divider bar (belt top exact `Y = 0.894 m`), recessed scanner glass with red laser accent, tilted card terminal + 4×3 keypad, stainless bag-rack frame in `bag_area`, corner trim. Preserved all required child nodes (`belt`, `scanner`, `drawer`, `card_terminal`, `bag_area`).
   - `computer_desk.glb`: generated `assets/textures/ui_screens/supplynet_screen.png` (512×256 dashboard texture mapped to `screen` UV `0..1`), refined monitor bezel/stand, keyboard keybank + mouse, vented PC tower, compact office chair inside `(1.40, 1.25, 0.75)`.
   - `mop_bucket.glb`: tapered bucket, rim, wringer basket/lever, angled mop handle + cotton head, 4 casters.
   - `trash_bin.glb`: rubber plinth, brushed-steel body, domed swinging-lid hood, green recycling emblem.
   - `atm.glb`: rear sheet-metal casing with louvered vents and maintenance door; recessed keypad/bezel to fix Z drift.
   - Fixed all remaining drifted props within `±5%`: `case_box_open.glb`, `plant_pot.glb`, `price_tag.glb`, `wall_clock.glb`, `wet_floor_sign.glb`.
   - `store_sign.glb`: reduced text curve resolution to drop triangles `3,480 → 664` (`< 1,200`), capped `neon` emission at `1.2`, preserved `neon` node.
   - `facade_a.glb` & `facade_b.glb`: fixed Z depth `0.640 → 0.600 m`, pulled glass proud of frames/mullions, added warm-lit night-window emissive atlas (`emission=1.1`, `2/6` upper + `1` ground lit on `facade_a`, `5/12` upper + `1` café on `facade_b`) while staying at `4` materials each.
   - `street_lamp.glb`: widened lantern X `0.380 → 0.400 m`, lowered `lamp_glow` emission `5.0 → 1.4`.
   - Added `assets/building/roller_door.glb` (`1.60 × 2.40 × 0.08 m`, 24 corrugated slats, rails, gasket, handle, lock) and `assets/building/street_tree.glb` (`2.21 × 3.82 × 2.22 m`, `348` tris, forked trunk + layered double-sided leaf cards).

2. **Characters & Cashier (`tools/blender/make_characters.py`, `patch_characters.py`, `assets/characters/**`)**
   - Fixed `tint_hair_tex()` (replaced 4×4 block `np.repeat` noise with smooth strand-aligned anisotropic streaks), `_assign_face_uv_in_tile()` (eliminated per-loop `% 1.0` wrap seams; ~9,300 faces fixed across 12 shoppers), `make_fabric_tile()` (normalized frequencies on `cable_knit`/`corduroy_chino`, raised-cosine quilting, removed white-noise bloat), Dorothy's bun UV seam (`30` faces unwrapped), skirt `calf_l`/`calf_r` vertex weight blends (`z < 0.60`) on Dorothy, Chloe, and Amara, and backface culling (`doubleSided=false`).
   - Replaced floating backpacks & rigid torus straps on Marcus, Chloe, Maya, Sofia, and Amara with flush rounded bags and BVH-projected torso-hugging flat ribbon straps.
   - Extracted 4 exact duplicate 512×512 body maps to `assets/characters/shared/body_{female,male}_{nrm,rgh}.png`.
   - Created `assets/characters/cashier.glb` (65-bone rig, `idle`/`walk`/`pick`/`talk`, `1.76 m`, 2 materials, green polo + cream grocer apron with pine pocket and gold trim).
   - Updated `assets/characters/manifest.json` (kept 12 shopper paths in `"models"`, `"anims"`, `"height_m": 1.75`; added `"cashier"`, `"genders"` for all 13 characters, and `"voices"` mapping female/male SFX keys).

3. **Fonts, Icons, Product Thumbnails, PBR Textures, Products & HDRI**
   - Copied `Poppins-{Regular,SemiBold,Bold,ExtraBold}.ttf` + `OFL.txt` from `tools/blender/fonts/` to `assets/fonts/`.
   - Authored 26 monochrome white (`#FFFFFF`, `viewBox="0 0 24 24"`) SVGs in `assets/icons/`.
   - Rendered 62 `128×128` RGBA product thumbnails (`assets/thumbs/<product_id>.png`) via `tools/blender/render_thumbs.py` (Cycles CPU, transparent background, 3-point lighting).
   - Upgraded `assets/textures/floor_tiles_store/` to bright glossy ceramic tile (mean roughness `0.318`, grout `0.660`, new `ao.png`), fixed `assets/textures/metal_brushed/` (mean roughness `0.034 → 0.325`, new `orm.png`), added `assets/textures/cardboard/ao.png`, and created `assets/textures/particles/{rain_drop,snow_flake}.png`.
   - Stripped ONLY the 2 unsupported header lines (`GAMMA=1`, `PRIMARIES=0 0 0 0 0 0 0 0`, exact 34 bytes) from `assets/hdri/night.hdr`; scanline bytes untouched; `day.hdr` and `dusk.hdr` untouched.
   - Updated `tools/blender/make_product_labels.py` and `make_products.py` to generate per-kind `512×512` tangent normal maps, enable backface culling, and calibrate produce/bakery roughness across all 62 products. The 11 Kenney Food Kit GLBs were patched in-place to preserve their exact meshes and `kenney_food_colormap_512` albedo.

4. **Audio Fixes, Replacements, New Foley & Loop Gate (`tools/audio/**`, `assets/audio/**`)**
   - Migrated `audio_utils.py`, `check_loops.py`, and `generate_manifest.py` off uninstalled `soundfile`/`pyloudnorm` to bundled `imageio_ffmpeg` (`ffmpeg` 7.1) + `scipy`.
   - Tightened `check_loops.py` to enforce `d50 <= 2.5 dB`, `d500 <= 2.5 dB`, sample continuity, and `Rng1s <= 6.0 dB` across `amb/` and `sfx/` loops (`menu_theme.ogg` exempt from `d500`/`Rng1s`).
   - Replaced/reshaped harsh clips (`fluorescent_hum_loop`, `card_approved`, `card_declined`, `door_slide_open`, `till_open`, `rain_roof_loop`, `street_day_loop`, `street_night_loop`, `crowd_murmur_busy_loop`, `radio_jingle`, `radio_01`), trimmed silences (`box_drop_1`, `notification`, `radio_02..08`), removed `ui_click` DC offset, normalized `box_open` and `item_pick_2`, added `bag_rustle.ogg` and `shutter_clunk.ogg`, trimmed `scanner_beep` `volume_db` (`-4.0 → -8.0`), and added `min_interval_ms`, `unit_size`, and `max_distance` hints per entry in `assets/audio/manifest.json`.
   - Updated `assets/audio/SOURCES.md` (86 rows; removed unused *Local Forecast - Elevator*).

5. **GLB Optimization, Backface Culling & Attribution Gate**
   - Created `tools/blender/optimize_glb.py`: externalized 102 shared texture refs (`assets/textures/*` and `assets/characters/shared/*`) into relative glTF URIs, compacted GLB binary chunks, enforced `doubleSided: false` on all opaque materials (allowlist of 12 glass/leaf/label/thin-plane materials kept double-sided), switched all 111 `.glb.import` files to `gltf/embedded_image_handling=2`, and removed all 254 extracted PNG sidecars.
   - Rebuilt `docs/SOURCES.md` (142 valid 6-column rows, 226 `assets/...` tokens, merging all 86 audio + 27 art + manifests + new R3 assets) and updated `CREDITS.md` (added `## 2D Art & Signage`, reconciled Kevin MacLeod / Sonniss / Freesound credits).

---

## 2. Before / After Numbers

| Metric | Before | After |
|---|---|---|
| `assets/{products,props,building,characters}` GLBs | 109 GLBs (`139.72 MB`) | 112 GLBs (`46.67 MB`) |
| Extracted GLB PNG sidecars | 255 (`125.82 MB`) | **0 (`0.00 MB`)** |
| Combined GLB + sidecar disk size | `265.53 MB` | **`46.67 MB` (−218.86 MB / −82.4%)** |
| `props` GLB total | `32.53 MB` (post-reexport) | `0.80 MB` (−97.5%) |
| `building` GLB total | `57.62 MB` (post-reexport) | `0.32 MB` (−99.4%) |
| `doubleSided: true` materials | `183 / 183` (100%) | **`12 / 194`** (`0 / 182` opaque) |
| `validate_assets.gd` errors / warnings | `114` errors / `0` warnings | **`0` errors / `0` warnings** (`372/372` covered) |
| `godot --import` HDR warnings | `2` (`GAMMA=1`, `PRIMARIES=...`) | **`0`** (`night.hdr` −34 bytes) |
| `store_sign.glb` triangles | `3,480` | **`664`** (−80.9%) |
| Drifted props (all 6 vs `TECH.md §7 ±5%`) | 6 out of spec (+5.2%..+13.3% / −8.9%) | **0 out of spec** (all `±5%`) |
| `facade_a` / `facade_b` Z depth | `0.640 m` (+6.7%) | **`0.600 m`** (exact) |
| `street_lamp.glb` X width | `0.380 m` (−5.0%) | **`0.400 m`** (exact) |
| Product GLBs with `normalTexture` | `0 / 62` | **`62 / 62`** |
| `metal_brushed/roughness.png` mean | `0.034` (mirror) | **`0.325`** (range `0.282–0.369`) |
| `floor_tiles_store/roughness.png` mean | `0.513` (no `ao.png`) | **`0.318`** (tile `0.285`, grout `0.660` + `ao.png`) |
| Hair 4 px checkerboard ratio (`david` / `hassan`) | `(16.82, 24.48)` / `(11.84, 17.90)` | **`(0.95, 1.00)` / `(0.98, 1.01)`** (`cashier`: `(1.01, 1.01)`) |
| `fluorescent_hum_loop.ogg` | `1.22 MB`, `4,850 Hz`, 2–6k `75.3%` | **`173 KB`, `120 Hz`, 2–6k `0.0%`** |
| `street_day_loop.ogg` `Rng1s` | `14.63 dB` | **`1.82 dB`** |
| `street_night_loop.ogg` 2–6 kHz energy | `26.4%` | **`0.0%`** |
| `box_drop_1.ogg` leading silence | `263 ms` | **`4 ms`** |
| `notification.ogg` trailing silence | `395 ms` | **`32 ms`** |
| `ui_click.ogg` DC offset | `-0.0299` | **`+0.0007`** |
| `radio_01..08.ogg` trailing silence | `533–2,089 ms` | **`20–132 ms`** (all `-16.00 LUFS`) |
| `radio_jingle.ogg` duration | `5.10 s` | **`2.60 s`** (`-16.0 LUFS`) |
| `door_slide_open.ogg` RMS | `-33.44 dBFS` | **`-21.31 dBFS`** |
| `generate_manifest.py` / `check_loops.py` | broken (missing deps) | **PASSED `86/86`** / **PASSED `11/11`** |

### Verification Runs
- `godot --headless --path . --import` → exit `0`, **0 errors, 0 warnings, 0 HDR warnings**.
- `godot --headless --path . -s tools/validate_assets.gd` → **`VALIDATION PASSED`** (`109` GLBs checked, `372` asset files vs `226` `SOURCES.md` path entries, `0` uncovered, `0` warnings, `0` errors).
- Headless Godot load check on `cashier.glb`, `roller_door.glb`, `street_tree.glb`, `checkout_counter.glb`, `fridge_upright.glb`, `computer_desk.glb`, `facade_b.glb`, `store_sign.glb` → all loaded OK with `0` null materials.
- Cycles CPU visual inspections performed on characters (Hassan, David, cashier, Marcus, Chloe, Maya, Sofia, Amara, Dorothy), props/building (`fridge_upright`, `checkout_counter`, `computer_desk`, `roller_door`, `street_tree`, `store_sign`, `facade_a/b`, `atm_rear`), sample thumbnails, particles, and upgraded textures.

---

## 3. New Assets for Lead to Wire (Exact Paths)

- **Cashier model & gendered voices:**
  - `res://assets/characters/cashier.glb`
  - `res://assets/characters/manifest.json` — new keys: `"cashier"`, `"genders"` (`"female"`/`"male"` for all 13 models), `"voices"` (`female`/`male` arrays for `happy`, `angry`, `hmm`). Existing `"models"`, `"anims"`, `"height_m"` unchanged.
- **Runtime fonts (`UIKit`):**
  - `res://assets/fonts/Poppins-Regular.ttf`
  - `res://assets/fonts/Poppins-SemiBold.ttf`
  - `res://assets/fonts/Poppins-Bold.ttf`
  - `res://assets/fonts/Poppins-ExtraBold.ttf`
  - `res://assets/fonts/OFL.txt`
- **Monochrome SVG icons (26):**
  - Weather: `res://assets/icons/weather_sunny.svg`, `weather_cloudy.svg`, `weather_rain.svg`, `weather_heat.svg`, `weather_snow.svg`
  - UI/HUD: `res://assets/icons/icon_cash.svg`, `icon_card.svg`, `icon_cart.svg`, `icon_phone.svg`, `icon_clock.svg`, `icon_star.svg`, `icon_warning.svg`, `icon_check.svg`, `icon_trash.svg`, `icon_box.svg`, `icon_tag.svg`, `icon_settings.svg`, `icon_speaker.svg`, `icon_speaker_mute.svg`, `icon_trend_up.svg`, `icon_trend_down.svg`, `icon_trend_flat.svg`
  - Speech bubbles: `res://assets/icons/bubble_expensive.svg`, `bubble_missing.svg`, `bubble_happy.svg`, `bubble_angry.svg`
- **Product thumbnails (62, `128×128` RGBA):**
  - `res://assets/thumbs/<product_id>.png` (matching every ID in `data/products.json`)
- **Building & street GLBs:**
  - `res://assets/building/roller_door.glb` (`1.60 × 2.40 × 0.08 m`, replaces black backroom slab)
  - `res://assets/building/street_tree.glb` (`2.21 × 3.82 × 2.22 m`, replaces procedural sphere tree)
- **Weather particle textures:**
  - `res://assets/textures/particles/rain_drop.png` (`64×128` RGBA)
  - `res://assets/textures/particles/snow_flake.png` (`64×64` RGBA)
- **Additional PBR / UI textures:**
  - `res://assets/textures/floor_tiles_store/ao.png`
  - `res://assets/textures/cardboard/ao.png`
  - `res://assets/textures/metal_brushed/orm.png` (already referenced by `metal_brushed` GLBs)
  - `res://assets/textures/ui_screens/supplynet_screen.png` (already referenced by `computer_desk.glb`)
- **New audio SFX & manifest metadata:**
  - `res://assets/audio/sfx/bag_rustle.ogg` (manifest key `"bag_rustle"`)
  - `res://assets/audio/sfx/shutter_clunk.ogg` (manifest key `"shutter_clunk"`)
  - Per-entry `"min_interval_ms"`, `"unit_size"`, and `"max_distance"` hints in `res://assets/audio/manifest.json` (plus `"scanner_beep"` trimmed to `volume_db: -8.0`).

---

## 4. Not Done / Deferred

- **HDRIs not replaced:** Per `docs/review/BACKLOG.md`, `day.hdr`, `dusk.hdr`, and `night.hdr` were kept; only the 2 unsupported header lines in `night.hdr` were stripped.
- **Script wiring (Lead's branches):** `cashier.glb`, gender/voice tags, Poppins weights, SVG icons, product thumbs, `roller_door.glb`, `street_tree.glb`, particle sprites, `bag_rustle`/`shutter_clunk`, and manifest cooldown/distance hints are ready on disk and await Lead wiring in `scripts/**`.
- **Optional polish:** `cashier.glb` apron bottom hem shows a minor dark shadow sliver in Cycles CPU close-up; `customer_02_marcus` retains a subtle knit diagonal weave texture that reads cleanly as fabric. Full `.downloads/` source packs are absent from the worktree, so Kenney product meshes and Quaternius character rigs were patched in-place rather than rebuilt from external packs.
