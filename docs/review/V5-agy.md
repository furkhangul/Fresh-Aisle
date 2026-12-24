# V5 Track C Asset Report (`feat/v5-agy`)

All V5 Track C deliverables are built inside Track C's owned folders (`assets/**` excluding `assets/art/**`, `tools/blender/**`, `tools/audio/**`, `CREDITS.md`, `docs/SOURCES.md`, plus `tools/validate_assets.gd` per `docs/TECH.md §2`). No scripts under `scripts/**`, scenes under `scenes/**`, data under `data/**`, translations under `i18n/**`, or `project.godot` were modified.

## Deliverables

### 1. UI Icon Pack (`assets/ui/icons/` + `assets/ui/icons/icons.json`)
- Generator: `tools/blender/make_v5_ui_icons.py` (Python + Pillow, 4× supersampled 256×256 → 64×64 RGBA PNG with transparent background and 4 px safe margin, aligned with the `UIKit` forest/cream/gold/coral palette).
- Manifest: `assets/ui/icons/icons.json` (46 canonical keys → `res://assets/ui/icons/*.png`).
  - **13 phone app icons:** `app_today`, `app_stock`, `app_prices`, `app_staff`, `app_promotions`, `app_finance`, `app_achievements`, `app_reviews`, `app_news`, `app_orders`, `app_settings`, `app_decor`, `app_stats`.
  - **8 V5 feature icons:** `tip_card`, `challenges`, `alert`, `wish_list`, `highlights`, `low_stock`, `reorder`, `suggest_price`.
  - **25 achievement icons** (keyed by exact `id` from `data/achievements.json`, stored as `ach_<id>.png`): `first_sale`, `sales_1000`, `sales_10000`, `customers_50`, `items_100`, `profit`, `no_waste`, `level_3`, `level_6`, `level_9`, `level_12`, `stars_4`, `stars_45`, `order`, `express`, `hire_stocker`, `hire_cleaner`, `hire_guard`, `clean_spill`, `stop_theft`, `repaid`, `flyer`, `expansion`, `week`, `year`.

### 2. Fuller Simplified Chinese Font (`assets/fonts/NotoSansSC-{Regular,Bold}.otf`)
- Source: Official Noto Sans CJK SC OTFs (Google & Adobe, SIL Open Font License 1.1) from `https://github.com/notofonts/noto-cjk/tree/main/Sans/OTF/SimplifiedChinese`.
- Builder: `tools/blender/build_v5_zh_font.py` (`fontTools.subset`, CFF subroutinization retained for compact size).
- Included codepoints: full GB2312 Level 1 + Level 2 hanzi (6,764 CJK unified hanzi, up from ~3,755 Level 1), curated food/grocery/produce/seafood/bakery/beverage/household/UI vocabulary, every non-ASCII character in `i18n/zh_CN.po`, plus ASCII, Latin-1, punctuation, currency, arrows/math/shapes/dingbats, CJK symbols, and fullwidth forms.
- Results:
  - `assets/fonts/NotoSansSC-Regular.otf`: **1.77 MB** (1,860,472 B), **7,536 glyphs**, **6,764 CJK unified hanzi**.
  - `assets/fonts/NotoSansSC-Bold.otf`: **1.81 MB** (1,897,912 B), **7,536 glyphs**, **6,764 CJK unified hanzi**.
  - Total `assets/fonts/` size: **8.7 MB** (budget < 25 MB).
  - Explicitly verified present in both weights: `莓`, `橄`, `榄`, `鳕`, `鲑`, `鳄`, `梨`, `猕`, `猴`, `芦`, `笋`, `芝`, `士`, `酪`, `拿`, `铁`, `抹`, `咖`, `喱`, `吐`, `司`, `可`, `颂`, `曲`, `奇`, `芥`, `末`, `蚝`, `孜`, `呃`, `嗯`, `★`, `☆`, `✓` (`−` is present in Regular; `☾` U+263E does not exist in upstream Noto Sans CJK SC).
- Updated `assets/fonts/README.md`.

### 3. Four Short Quiet UI Sounds (`assets/audio/ui/`)
- Builder: `tools/audio/build_v5_ui_audio.py` (mono, 44.1 kHz, Ogg Vorbis q6, mastered to a quiet peak of **-9.0 dBFS**).
- Files:
  - `assets/audio/ui/tip_pop.ogg` — 0.180 s, 4,770 B, peak -9.00 dBFS (soft upward bubble/marimba pop).
  - `assets/audio/ui/challenge_complete.ogg` — 0.480 s, 8,054 B, peak -9.00 dBFS (warm 3-note Rhodes + bell chord).
  - `assets/audio/ui/cash_reward.ogg` — 0.320 s, 7,149 B, peak -9.00 dBFS (light double coin clink + airy chime).
  - `assets/audio/ui/alert_ping.ogg` — 0.240 s, 5,129 B, peak -9.00 dBFS (gentle 2-tone attention ping).
- Registered in `assets/audio/manifest.json` (140 total entries) via updated `tools/audio/generate_manifest.py`, with UI-specific validation rules added to `audit_audio()`.
- Credited in `assets/audio/SOURCES.md`, `docs/SOURCES.md`, and `CREDITS.md`.

### 4. Six Low-Poly PBR Decoration Props (`assets/decorations/props/`)
- Texture generator: `tools/blender/make_v5_deco_textures.py` (procedural oak, fluted ceramic, veined leaf, woven coir welcome mat, printed clock dial, and 3-panel grocery poster triptych).
- Blender builder: `tools/blender/make_v5_deco_props.py` (Blender 5.3.1 headless; metres, +Y up, front +Z, origin bottom centre `minY = 0.0`, applied transforms, ≤ 4 materials, textures ≤ 1024 px, `doubleSided: false` on opaque solids and `true` only on `deco_leaf_mat`, **all textures embedded inside each GLB**).
- All 6 `.glb.import` files use `gltf/embedded_image_handling=2`; all 24 extracted sidecar PNGs and 24 sidecar `.png.import` files were deleted.
- Listed under `"deco_props"` in `assets/decorations/manifest.json`.

| File | Dims (W × H × D, m) | Mount | Tris | Mats | Embedded Imgs | Size |
|---|---|---|---:|---:|---:|---:|
| `deco_potted_plant.glb` | 0.48 × 1.15 × 0.48 | floor | 556 | 4 | 8 | 1.93 MB |
| `deco_welcome_mat.glb` | 1.10 × 0.025 × 0.70 | floor | 54 | 2 | 3 | 2.71 MB |
| `deco_wall_clock.glb` | 0.42 × 0.42 × 0.065 | wall | 350 | 4 | 4 | 843.7 KB |
| `deco_poster_set.glb` | 1.60 × 0.72 × 0.04 | wall | 570 | 4 | 6 | 889.4 KB |
| `deco_basket_stack.glb` | 0.46 × 0.78 × 0.34 | floor | 2,216 | 3 | 0 | 161.6 KB |
| `deco_bench.glb` | 1.40 × 0.48 × 0.44 | floor | 572 | 2 | 3 | 851.3 KB |

### 5. Credits, Sources & Validator
- Updated `CREDITS.md` with the fuller Noto Sans CJK SC note and all V5 Track C procedural assets (icons, UI audio cues, decoration props).
- Updated `docs/SOURCES.md` covering all 57 new asset files (`0 uncovered` across 844 total files).
- Extended `tools/validate_assets.gd` with `_check_ui_icons()`, `_check_ui_audio()`, and `deco_props` checks inside `_check_decorations()` (dimensions, origin, material/texture limits, `gltf/embedded_image_handling=2`, and zero sidecar PNGs/imports).

## Verification

| Command | Result |
|---|---|
| `python3 tools/blender/make_v5_ui_icons.py` | Generated 46 verified 64×64 RGBA PNG icons + `assets/ui/icons/icons.json` |
| `python3 tools/blender/build_v5_zh_font.py` | Built both `NotoSansSC-{Regular,Bold}.otf` (6,764 hanzi each, 0 dropped from `i18n/zh_CN.po` or food list) |
| `python3 tools/audio/build_v5_ui_audio.py && python3 tools/audio/generate_manifest.py` | `AUDIT PASSED: All 140 audio files match format, channel, sample rate, duration, and loudness contracts.` |
| `godot --headless --path . --import` (final pass) | Exit 0, **0 `SCRIPT ERROR`**, **0 `ERROR`** |
| `godot --headless --path . -s tools/validate_assets.gd` | Exit 0, **Checked GLBs: 278, Warnings: 0, Errors: 0, VALIDATION PASSED** (844 asset files, 0 uncovered) |
| `godot --headless --path . -s tests/run_tests.gd` | Exit 0, **TESTS total=86 passed=86 failed=0 assertions=7797 errors=0** |
| Orphan/sidecar/import audit | `orphans: 0`, `deco sidecars: 0`, `non-embedded glb.import: 0` |

## Not Verified
- Visual inspection of the 6 decoration props inside a windowed Godot scene and full contact-sheet review of all 46 icons at UI scale (headless-only requirement for this round; `tip_card.png` and `ach_year.png` were spot-checked directly).
- Human listening test of the 4 UI audio cues in-game over ambience/music (verified mathematically for duration, mono 44.1 kHz Ogg Vorbis format, and -9.0 dBFS peak level).
- Note: `☾` (U+263E) does not exist in upstream Noto Sans CJK SC; `−` (U+2212) exists in Regular only in the upstream source.
