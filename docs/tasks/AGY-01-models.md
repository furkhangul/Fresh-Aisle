# AGY-01 — 3D models, textures, sky, characters

**Agent:** Antigravity (agy). **Branch:** `agy/models`. Read `AGENTS.md`, `docs/GDD.md §14`, `docs/TECH.md §6–7` first. Work only in `assets/` (except `assets/audio/`), `tools/blender/`, `tools/validate_assets.gd`, `docs/SOURCES.md`, `CREDITS.md` (+ append to `docs/LOG.md`).

## Goal
Every model, texture and sky the game needs for milestone M1, to the exact contracts in `docs/TECH.md §7`, looking warm, clean and believable. **Free sources only, every file credited** with source URL and licence in `docs/SOURCES.md`.

## Tools available
Blender 5.3 at `/Applications/Blender.app/Contents/MacOS/Blender` (run headless with `-b -P script.py -- args`), Python 3 with numpy and Pillow, curl, unzip, Godot 4.8 (`godot`). Internet access for downloads.

## Sources (use these first; all CC0 unless noted)
- **Kenney** (kenney.nl/assets — CC0): Food Kit, Furniture Kit, City Kit (Commercial/Suburban), Mini Characters, Prototype textures. Direct zip downloads from the asset pages.
- **Quaternius** (quaternius.com — CC0): Ultimate/Universal modular characters and the Universal Animation Library (rigged humans with walk/idle/interact). Prefer these for customers.
- **Poly Haven** (polyhaven.com — CC0): HDRIs (day/dusk/night urban), PBR textures, some models. Use the public API `https://api.polyhaven.com/` for file URLs.
- **ambientCG** (ambientcg.com — CC0): PBR textures (tiles, concrete, cardboard, metal).
If a source blocks automated download, pick another listed source; never use unlicensed files.

## Deliverables
1. **Products** (`assets/products/<id>.glb`) for **all 62 ids** in `data/products.json`. Build them procedurally in Blender (`tools/blender/make_products.py`): a mesh per `visual.kind` (box, tall box, can with rims, drink can, small and large bottles with caps, carton with gable top, jar with lid, chip bag with crimped ends, tub, big pack, chocolate bar, loaf, tray) at the exact unit size from TECH §6, and a **generated label texture** per product (Pillow: product `visual.color` background, the `visual.label` word in a bold font with an OFL/CC0 font you download and credit, a simple fictional logo shape, weight text, a nutrition-style back panel, barcode). Produce: use Kenney Food Kit models where available (apple, banana, orange, tomato, potato, onion, lettuce, carrot, watermelon, pumpkin, bread, baguette, croissant), rescaled to TECH sizes; otherwise model them. ≤ 1 200 triangles each, one material, label textures ≤ 512 px.
2. **Props** (`assets/props/`): every file in TECH §7 with the exact dimensions and named child nodes/empties. Clean bevelled shapes, PBR materials (brushed metal, painted steel, glass with transparency, wood, plastic). Shelves: white/grey painted steel with price-tag rails. Fridges: glass doors with metal frame, internal LED strip (emissive material).
3. **Building kit** (`assets/building/`) per TECH §7 + PBR texture sets in `assets/textures/` (store floor tiles, concrete, wall paint, cardboard, asphalt, sidewalk, brick, wood, brushed metal) from ambientCG / Poly Haven at 1k–2k.
4. **Sky**: `assets/hdri/day.hdr`, `dusk.hdr`, `night.hdr` (Poly Haven, 2k, urban/street if possible).
5. **Characters**: ≥ 6 visually distinct adults (different clothes/skin tones/hair, some elderly) sharing one skeleton, with idle, walk, pick (reach forward) and talk animations; `assets/characters/manifest.json` exactly as TECH §7. Test that Godot imports the animations (AnimationPlayer present with those names).
6. **`tools/validate_assets.gd`** (`extends SceneTree`, headless): loads every GLB under `assets/`, checks dimensions (AABB) against TECH §6/§7 (±5%), triangle counts, required child nodes, presence of all 62 products, that every file under `assets/` is listed in `docs/SOURCES.md` or marked generated. Prints a report, exits 1 on failure.
7. **`docs/SOURCES.md`** (table: asset, author, source URL, licence, licence URL, local paths) and **`CREDITS.md`** (human-readable credits for the in-game credits screen; CC-BY items need exact attribution text).
8. **Preview renders**: `assets/_previews/products_grid.png` (all products), `props.png`, `characters.png` rendered with Blender (Eevee), so the lead developer can review the look.

## Acceptance
- `godot --headless --path . --import` produces no errors for `assets/`.
- `godot --headless --path . -s tools/validate_assets.gd` exits 0.
- Preview renders exist and look good: products read clearly at a glance, consistent style.
- Append a summary to `docs/LOG.md`. Commit in small steps on `agy/models`. Do not merge.
