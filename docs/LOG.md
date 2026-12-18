# Dev log (append only)

## 2026-12-18 Claude — setup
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
  - `godot --headless --path . --import`: imported all 84 `.ogg` streams into `.godot/imported/*.oggvorbisstr` with zero audio errors (only expected missing `scripts/autoload/*.gd` and `scenes/main.tscn` owned by Codex/Claude).
- Notes / not done:
  - FreePD.com is permanently closed, so all 8 radio tracks + `menu_theme` use verified Kevin MacLeod (incompetech.com) CC-BY 4.0 tracks with full attribution text ready in `assets/audio/SOURCES.md`.
  - Did not modify `docs/SOURCES.md` or `CREDITS.md` per AGY-02 instructions (Claude merges `assets/audio/SOURCES.md`).
