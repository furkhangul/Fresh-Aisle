# AGY-04 — Audio v2: real recordings instead of synthesis

**Agent:** Antigravity. **Branch:** `agy/audio-v2`. Owns `assets/audio/**`, `tools/audio/**`, `CREDITS.md` (append), `assets/audio/SOURCES.md`.

## Problem
42 of 84 sounds (all ambience loops, customer voices, scanner, till, door, receipt, phone, UI etc.) are numpy synthesis. They will sound artificial next to the real Kevin MacLeod music and Kenney foley. The game must sound like a real neighbourhood supermarket.

## Goal
Replace every `Synthesised` row in `assets/audio/SOURCES.md` with **real recordings** (processed/edited is fine), keeping the exact same file names, formats, loudness and loop rules as AGY-02 so no code changes are needed. Keep Kenney sounds and the Kevin MacLeod music unless you find something clearly better.

Priority (most audible first): `crowd_murmur_light_loop`, `crowd_murmur_busy_loop`, `store_hvac_loop`, `fridge_hum_loop`, `street_day_loop`, `street_night_loop`, `scanner_beep`, `door_slide_open/close`, `door_chime`, `till_open/close`, `receipt_print`, `card_approved`, `customer_happy_*`, `customer_angry_*`, `customer_hmm_*` (non-verbal or walla, no words), `truck_arrive`, `truck_reverse_beep`, `notes_*`.

## Allowed sources (free, commercial use; credit every file)
- **Sonniss GDC Game Audio Bundles** (royalty-free, commercial, no attribution required; https://sonniss.com/gameaudiogdc). Download only the specific archives you need; keep total downloads under ~4 GB and delete archives afterwards (never commit them).
- **Freesound** sounds licensed **CC0** (or CC-BY 4.0 with attribution). No CC-BY-NC, no Sampling+.
- **Kenney** audio packs (CC0), **OpenGameArt** CC0/CC-BY, **BBC Sound Effects** is NOT allowed (non-commercial licence).

## Rules
- Same names, formats and loudness targets as AGY-02 / docs/TECH.md §7. Loops must pass `tools/audio/check_loops.py`; run the audit (`tools/audio/generate_manifest.py`) and Godot headless import with zero errors.
- Update `assets/audio/SOURCES.md` rows (author, source URL, licence, licence URL, path) and `CREDITS.md`.
- Small Conventional Commits, no co-author trailers. Append to docs/LOG.md.
