#!/usr/bin/env python3
"""Generate 4 store-extension modular building kit GLBs in assets/building/.

Reuses material, geometry, UV projection, and export helpers from
tools/blender/make_building.py so the new pieces match the existing kit exactly.

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/make_v3_building.py
"""
import os
import sys
import bmesh

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from make_building import (  # noqa: E402
    OUT_DIR,
    add_box,
    clear_scene,
    export_glb,
    finish_mesh,
    make_mat,
)


def _wall_materials():
    """Shared wall material palette matching wall.glb and facade_a.glb."""
    m_wall = make_mat(
        "wall_paint",
        (0.94, 0.92, 0.87, 1.0),
        roughness=0.82,
        tex_folder="wall_paint",
        uv_scale=0.5,
    )
    m_trim = make_mat(
        "wall_trim",
        (0.24, 0.26, 0.28, 1.0),
        roughness=0.55,
    )
    m_stripe = make_mat(
        "wall_accent",
        (0.16, 0.44, 0.28, 1.0),
        roughness=0.52,
    )
    return m_wall, m_trim, m_stripe


# 1. wall_opening.glb (2.0 x 3.2 x 0.2 m)
#    Open walk-through: 1.76 x 2.60 m (x: -0.88..+0.88, z: 0.00..2.60)
def make_wall_opening():
    clear_scene()
    m_wall, m_trim, m_stripe = _wall_materials()
    m_steel = make_mat(
        "portal_steel",
        (0.18, 0.20, 0.22, 1.0),
        metallic=0.78,
        roughness=0.34,
    )

    bm = bmesh.new()
    # Left & right wall piers outside the steel jamb lining (x: -1.00..-0.91 and +0.91..+1.00)
    # Kept above baseboard (z: 0.12..2.60) and below lintel (z: 2.60) to avoid coplanar overlap.
    add_box(bm, -0.955, 0.0, 1.36, 0.09, 0.18, 2.48, mat_idx=0)
    add_box(bm, 0.955, 0.0, 1.36, 0.09, 0.18, 2.48, mat_idx=0)
    # Baseboard skirting matching wall.glb (z: 0.00..0.12, full 0.20 m depth)
    add_box(bm, -0.955, 0.0, 0.06, 0.09, 0.20, 0.12, mat_idx=1)
    add_box(bm, 0.955, 0.0, 0.06, 0.09, 0.20, 0.12, mat_idx=1)

    # Top lintel header above steel soffit (z: 2.63..3.20, full 2.00 m width)
    add_box(bm, 0.0, 0.0, 2.915, 2.0, 0.18, 0.57, mat_idx=0)
    # Green accent rail on -Y interior front face matching wall.glb (z: 2.70..2.80)
    add_box(bm, 0.0, -0.095, 2.75, 2.0, 0.01, 0.10, mat_idx=2)

    # Dark steel portal casing lining the 1.76 x 2.60 m clear opening (full 0.20 m depth)
    add_box(bm, -0.895, 0.0, 1.30, 0.03, 0.20, 2.60, mat_idx=3)
    add_box(bm, 0.895, 0.0, 1.30, 0.03, 0.20, 2.60, mat_idx=3)
    add_box(bm, 0.0, 0.0, 2.615, 1.82, 0.20, 0.03, mat_idx=3)

    # Thin front & back steel architrave trim flanges (flush within y: -0.10..+0.10)
    for side_y in (-0.095, 0.095):
        add_box(bm, -0.9225, side_y, 1.375, 0.025, 0.01, 2.51, mat_idx=3)
        add_box(bm, 0.9225, side_y, 1.375, 0.025, 0.01, 2.51, mat_idx=3)
        add_box(bm, 0.0, side_y, 2.645, 1.87, 0.01, 0.03, mat_idx=3)

    finish_mesh("wall_opening", bm, [m_wall, m_trim, m_stripe, m_steel], uv_scale=0.5)
    export_glb("wall_opening.glb")


# 2. wall_extension.glb (4.0 x 3.2 x 0.2 m)
#    Interior (-Y Blender / +Z Godot): painted plaster + pine-green skirting & upper rail
#    Exterior (+Y Blender / -Z Godot): brick facade cladding
def make_wall_extension():
    clear_scene()
    m_wall, m_trim, m_stripe = _wall_materials()
    # box_project_uv uses 0.5; uv_scale=0.91 gives effective 0.455 matching facade_a.glb (0.65 * 0.70)
    m_brick = make_mat(
        "ext_brick",
        (0.62, 0.32, 0.24, 1.0),
        roughness=0.85,
        tex_folder="brick",
        uv_scale=0.91,
    )

    bm = bmesh.new()
    # Interior painted plaster half (y: -0.09..0.00, z: 0.12..3.12)
    add_box(bm, 0.0, -0.045, 1.62, 4.0, 0.09, 3.00, mat_idx=0)
    # Exterior brick half (y: 0.00..+0.09, z: 0.12..3.12)
    add_box(bm, 0.0, 0.045, 1.62, 4.0, 0.09, 3.00, mat_idx=3)

    # Bottom baseboard / exterior plinth matching wall.glb height & depth (z: 0.00..0.12)
    add_box(bm, 0.0, 0.0, 0.06, 4.0, 0.20, 0.12, mat_idx=1)
    # Upper trim cap / coping closing top seam between plaster and brick (z: 3.12..3.20)
    add_box(bm, 0.0, 0.0, 3.16, 4.0, 0.20, 0.08, mat_idx=1)

    # Pine-green skirting stripe directly above baseboard on interior face (z: 0.12..0.18)
    add_box(bm, 0.0, -0.095, 0.15, 4.0, 0.01, 0.06, mat_idx=2)
    # Upper pine-green accent rail matching wall.glb height & relief (z: 2.70..2.80)
    add_box(bm, 0.0, -0.095, 2.75, 4.0, 0.01, 0.10, mat_idx=2)

    finish_mesh("wall_extension", bm, [m_wall, m_trim, m_stripe, m_brick], uv_scale=0.5)
    export_glb("wall_extension.glb")


# 3. floor_extension.glb (4.0 x 0.10 x 4.0 m)
def make_floor_extension():
    clear_scene()
    m_floor = make_mat(
        "store_floor",
        (0.92, 0.90, 0.86, 1.0),
        roughness=0.45,
        tex_folder="floor_tiles_store",
        uv_scale=1.0,
    )
    m_joint = make_mat(
        "floor_joint",
        (0.72, 0.74, 0.76, 1.0),
        metallic=0.78,
        roughness=0.32,
        tex_folder="metal_brushed",
        uv_scale=1.5,
    )

    bm = bmesh.new()
    # Four tiled quadrants (each 1.95 x 1.95 x 0.10 m) separated by a 0.02 m expansion cross
    for qx in (-0.985, 0.985):
        for qy in (-0.985, 0.985):
            add_box(bm, qx, qy, 0.05, 1.95, 1.95, 0.10, mat_idx=0)

    # Outer brushed-metal expansion joint border (0.04 m wide, zero corner overlap)
    add_box(bm, 0.0, -1.98, 0.05, 4.00, 0.04, 0.10, mat_idx=1)
    add_box(bm, 0.0, 1.98, 0.05, 4.00, 0.04, 0.10, mat_idx=1)
    add_box(bm, -1.98, 0.0, 0.05, 0.04, 3.92, 0.10, mat_idx=1)
    add_box(bm, 1.98, 0.0, 0.05, 0.04, 3.92, 0.10, mat_idx=1)

    # Interior 2 m expansion joint cross matching floor_tile.glb module spacing
    add_box(bm, 0.0, 0.0, 0.05, 0.02, 3.92, 0.10, mat_idx=1)
    add_box(bm, -0.985, 0.0, 0.05, 1.95, 0.02, 0.10, mat_idx=1)
    add_box(bm, 0.985, 0.0, 0.05, 1.95, 0.02, 0.10, mat_idx=1)

    finish_mesh("floor_extension", bm, [m_floor, m_joint], uv_scale=0.5)
    export_glb("floor_extension.glb")


# 4. ceiling_extension.glb (4.0 x 0.10 x 4.0 m)
def make_ceiling_extension():
    clear_scene()
    m_tile = make_mat(
        "ceiling_tile",
        (0.94, 0.94, 0.92, 1.0),
        roughness=0.85,
        tex_folder="wall_paint",
        uv_scale=0.6,
    )
    m_grid = make_mat(
        "ceiling_grid",
        (0.76, 0.78, 0.80, 1.0),
        metallic=0.72,
        roughness=0.34,
        tex_folder="metal_brushed",
        uv_scale=1.5,
    )
    m_led = make_mat(
        "ceiling_led",
        (0.98, 0.99, 1.0, 1.0),
        roughness=0.18,
        emission=(0.98, 0.96, 0.90, 1.0),
        emission_strength=1.8,
    )

    bm = bmesh.new()
    # Solid upper backing plenum slab (z: 0.07..0.10)
    add_box(bm, 0.0, 0.0, 0.085, 4.00, 4.00, 0.03, mat_idx=0)

    # Acoustic tile layer (z: 0.02..0.07) with two clean cutouts for LED troffers:
    #   Troffer 1: x in [-1.32, -0.68], y in [-0.96, +0.96] (0.64 x 1.92 m)
    #   Troffer 2: x in [+0.68, +1.32], y in [-0.96, +0.96] (0.64 x 1.92 m)
    add_box(bm, 0.0, 1.48, 0.045, 4.00, 1.04, 0.05, mat_idx=0)
    add_box(bm, 0.0, -1.48, 0.045, 4.00, 1.04, 0.05, mat_idx=0)
    add_box(bm, -1.66, 0.0, 0.045, 0.68, 1.92, 0.05, mat_idx=0)
    add_box(bm, 0.0, 0.0, 0.045, 1.36, 1.92, 0.05, mat_idx=0)
    add_box(bm, 1.66, 0.0, 0.045, 0.68, 1.92, 0.05, mat_idx=0)

    # Two recessed aluminium troffer wells + LED diffuser panels
    for tx in (-1.0, 1.0):
        # Inner bezel walls (z: 0.00..0.07, 0.03 m thick, zero corner overlap)
        add_box(bm, tx, 0.945, 0.035, 0.64, 0.03, 0.07, mat_idx=1)
        add_box(bm, tx, -0.945, 0.035, 0.64, 0.03, 0.07, mat_idx=1)
        add_box(bm, tx - 0.305, 0.0, 0.035, 0.03, 1.86, 0.07, mat_idx=1)
        add_box(bm, tx + 0.305, 0.0, 0.035, 0.03, 1.86, 0.07, mat_idx=1)
        # Recessed LED diffuser panel (set 5 cm up inside the well: z: 0.05..0.07)
        add_box(bm, tx, 0.0, 0.06, 0.58, 1.86, 0.02, mat_idx=2)
        # Center cross-baffle bar just below diffuser (z: 0.038..0.050)
        add_box(bm, tx, 0.0, 0.044, 0.58, 0.02, 0.012, mat_idx=1)

    # Underside aluminium T-bar grid ribs (z: 0.00..0.02, 0.03 m wide, zero overlaps)
    # Outer perimeter matching ceiling.glb edge ribs
    add_box(bm, 0.0, -1.985, 0.01, 4.00, 0.03, 0.02, mat_idx=1)
    add_box(bm, 0.0, 1.985, 0.01, 4.00, 0.03, 0.02, mat_idx=1)
    add_box(bm, -1.985, 0.0, 0.01, 0.03, 3.94, 0.02, mat_idx=1)
    add_box(bm, 1.985, 0.0, 0.01, 0.03, 3.94, 0.02, mat_idx=1)

    # Continuous Y-ribs framing the troffer rows (y: -0.99..-0.96 and +0.96..+0.99)
    add_box(bm, 0.0, -0.975, 0.01, 3.94, 0.03, 0.02, mat_idx=1)
    add_box(bm, 0.0, 0.975, 0.01, 3.94, 0.03, 0.02, mat_idx=1)

    # Center Y-rib segments outside the two troffers (y: -0.015..+0.015)
    add_box(bm, -1.645, 0.0, 0.01, 0.65, 0.03, 0.02, mat_idx=1)
    add_box(bm, 0.0, 0.0, 0.01, 1.36, 0.03, 0.02, mat_idx=1)
    add_box(bm, 1.645, 0.0, 0.01, 0.65, 0.03, 0.02, mat_idx=1)

    # Center X-rib segments at x=0.0 (avoiding overlaps with Y-ribs)
    add_box(bm, 0.0, -1.48, 0.01, 0.03, 0.98, 0.02, mat_idx=1)
    add_box(bm, 0.0, -0.4875, 0.01, 0.03, 0.945, 0.02, mat_idx=1)
    add_box(bm, 0.0, 0.4875, 0.01, 0.03, 0.945, 0.02, mat_idx=1)
    add_box(bm, 0.0, 1.48, 0.01, 0.03, 0.98, 0.02, mat_idx=1)

    # 1 m grid X-ribs at x=-1.0 and +1.0 in front/back bands matching ceiling.glb
    for rx in (-1.0, 1.0):
        add_box(bm, rx, -1.48, 0.01, 0.03, 0.98, 0.02, mat_idx=1)
        add_box(bm, rx, 1.48, 0.01, 0.03, 0.98, 0.02, mat_idx=1)

    finish_mesh("ceiling_extension", bm, [m_tile, m_grid, m_led], uv_scale=0.5)
    export_glb("ceiling_extension.glb")


def main():
    make_wall_opening()
    make_wall_extension()
    make_floor_extension()
    make_ceiling_extension()
    print("Done! Generated 4 store-extension building kit pieces in", OUT_DIR)


if __name__ == "__main__":
    main()
