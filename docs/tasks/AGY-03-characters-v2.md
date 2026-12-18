# AGY-03 — Characters v2: believable shoppers

**Agent:** Antigravity. **Branch:** `agy/characters`. Owns `assets/characters/**`, `tools/blender/**`, `docs/SOURCES.md`, `CREDITS.md`, previews in `assets/_previews/`.

## Problem
The current 8 customers (`assets/characters/*.glb`) are the Universal Animation Library *mannequin* with procedural clothes. In the preview they all share one muscular male body, faces are blank, clothes look painted on. They read as wooden dolls, not neighbours.

## Goal
At least **10 believable, varied adult shoppers** (mixed genders, ages 20–80, body types, skin tones), stylised-realistic, consistent with the warm grocery look.

## Sources (free only, credit everything in docs/SOURCES.md)
1. First choice: **Quaternius "Universal Base Characters"** (CC0; https://quaternius.com/packs/universalbasecharacter.html or its itch.io / GitHub mirror): real male/female bases with hair, same rig as the Universal Animation Library you already use, so its animations retarget directly. Also look for Quaternius modular outfit/hair packs that are CC0.
2. Alternatives if needed: Kenney character packs (CC0), other CC0 Quaternius packs. No paid, personal-use-only or unknown-licence assets.

Blender 5.3 is at `/Applications/Blender.app/Contents/MacOS/Blender` (use `--background --python`). Script everything in `tools/blender/make_characters.py` so it is reproducible.

## Contract (unchanged, see docs/TECH.md §7)
- GLB, metres, +Y up, faces +Z, origin at feet. Height 1.55–1.90 m. ≤ 15k triangles each, ≤ 2 materials, textures ≤ 1024².
- Each GLB contains an `AnimationPlayer` with at least: idle, walk, pick (reach forward to shelf, ~1.2 s), talk/gesture. Walk must loop cleanly at ~1.2 m/s.
- `assets/characters/manifest.json`: `{"models": ["res://assets/characters/<file>.glb", ...], "anims": {"idle": "<name>", "walk": "<name>", "pick": "<name>", "talk": "<name>"}}` (the animation names must exist in every model).
- Replace the old files (keep file names if you like, but every manifest path must exist).

## Verify
- Render `assets/_previews/characters.png` (all characters side by side, front 3/4 view, good lighting) and **look at it**: distinct people, no mannequin look, no clipping, faces readable.
- `godot --headless --path . --import` with zero errors; run `tools/validate_assets.gd` if it covers characters.
- Small Conventional Commits, no co-author trailers. Append to docs/LOG.md.
