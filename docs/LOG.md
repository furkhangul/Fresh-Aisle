# Dev log (append only)

## 2026-12-18 Claude — setup
Project skeleton, GDD, TECH contracts, task files, seed product catalogue (62 products). Godot 4.8 installed at ~/Applications/Godot.app.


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
