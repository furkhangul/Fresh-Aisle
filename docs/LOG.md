# Dev log (append only)

## 2026-12-18 Claude — setup
Project skeleton, GDD, TECH contracts, task files, seed product catalogue (62 products). Godot 4.8 installed at ~/Applications/Godot.app.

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
