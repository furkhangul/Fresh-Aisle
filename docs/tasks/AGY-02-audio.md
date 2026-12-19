# AGY-02 — Audio: SFX, ambience, in-store radio

**Agent:** Antigravity (agy). **Branch:** `agy/audio`. Read `AGENTS.md`, `docs/GDD.md §14`, `docs/TECH.md §7` first. Work only in `assets/audio/` and `tools/audio/` (+ append to `docs/LOG.md`). Credit every file in **`assets/audio/SOURCES.md`** (same table format as docs/SOURCES.md; the lead developer merges it).

## Goal
A complete, polished soundscape for a supermarket day. **Free sources only** (CC0 preferred; CC-BY allowed with exact attribution; Sonniss GDC bundles allowed). Where no good free file exists, **synthesise** it with Python (numpy) in `tools/audio/` (e.g. scanner beeps, card terminal tones, door chime, fluorescent hum, fridge hum, radio jingle) — synthesised sounds must sound natural (envelopes, filtering, slight randomisation, room reverb).

## Sources
Kenney audio packs (CC0: Interface Sounds, UI Audio, Impact Sounds, RPG Audio), Freesound.org (filter CC0; note author and URL), OpenGameArt (CC0), Sonniss GameAudioGDC bundles (royalty-free licence), music: FreePD.com (public domain), Kevin MacLeod / incompetech (CC-BY 4.0 — attribution text required), OpenGameArt CC0 music.

## Files (exact names; `.ogg` Vorbis q6; SFX mono 44.1 kHz peak −3 dBFS; loops seamless stereo; music −16 LUFS)
**sfx/**: `scanner_beep`, `scanner_beep_error`, `till_open`, `till_close`, `coins_1..3`, `notes_1..2`, `card_key`, `card_approved`, `card_declined`, `receipt_print`, `door_chime`, `door_slide_open`, `door_slide_close`, `box_pickup_1..2`, `box_drop_1..3`, `box_open`, `box_flatten`, `item_place_1..4` (different materials: can, bottle, box, bag), `item_pick_1..2`, `basket_pickup`, `cart_roll_loop`, `footstep_tile_1..5`, `footstep_concrete_1..5`, `fridge_door_open`, `fridge_door_close`, `freezer_lid_slide`, `price_gun`, `ui_click`, `ui_hover`, `ui_back`, `phone_open`, `phone_close`, `notification`, `money_in`, `error_buzz`, `level_up`, `truck_arrive`, `truck_reverse_beep`, `mop`, `spill`, `customer_hmm_1..3` (non-verbal), `customer_happy_1..2`, `customer_angry_1..2`.
**amb/**: `store_hvac_loop`, `fluorescent_hum_loop`, `fridge_hum_loop`, `crowd_murmur_light_loop`, `crowd_murmur_busy_loop`, `rain_roof_loop`, `street_day_loop`, `street_night_loop`, `backroom_loop`.
**music/**: ≥ 8 in-store radio tracks (`radio_01..`), varied but store-appropriate (light jazz, lo-fi, acoustic, soft pop instrumental), each 2–4 min, plus `radio_jingle` (synthesised, fictional station "Aisle FM"), `menu_theme`.

## Deliverables
1. All files above with loops verified seamless (`tools/audio/check_loops.py` measures the seam discontinuity).
2. `tools/audio/` scripts used for synthesis and processing (normalisation, mono conversion, loudness, trimming silences).
3. `assets/audio/SOURCES.md` + attribution lines for CC-BY items.
4. `assets/audio/manifest.json`: `{ "<name>": {"path": "res://assets/audio/...ogg", "loop": bool, "volume_db": float} }` for every file.

## Acceptance
- `godot --headless --path . --import` imports all audio without errors.
- Every listed name exists; every file credited or marked synthesised.
- Append a summary to `docs/LOG.md`. Commit on `agy/audio`. Do not merge.
