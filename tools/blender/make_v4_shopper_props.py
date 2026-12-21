#!/usr/bin/env python3
"""Generate 4 Fresh Aisle V4 shopper prop GLBs in assets/props/:
  - basket_hand.glb     (0.42 x 0.36 x 0.30 m, empties: grip, contents)
  - basket_full.glb     (0.42 x 0.36 x 0.30 m, empty: grip)
  - trolley_shopper.glb (0.58 x 0.98 x 0.90 m, empties: handle_l, handle_r, contents)
  - trolley_mini.glb    (0.44 x 0.72 x 0.62 m, empties: handle_l, handle_r, contents)

Conventions:
  - Metres, +Y up (Blender +Z), front +Z (Blender -Y), origin at bottom centre (minY ≈ 0)
  - <= 4 materials per GLB, all opaque with doubleSided: false, textures <= 1024 px

Run headless (Blender 5.3):
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
      tools/blender/make_v4_shopper_props.py
"""

import json
import math
import os
import struct
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "props")

if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import make_props as mp


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def add_tube_segment(bm, p0, p1, r, segs=10, mat_idx=0):
    v0 = Vector(p0)
    v1 = Vector(p1)
    d = v1 - v0
    length = d.length
    if length < 1e-5:
        return
    mid = (v0 + v1) * 0.5
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(d.normalized())
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r, radius2=r, depth=length,
    )
    verts = res["verts"]
    bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=quat.to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=mid, verts=verts)
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            f.smooth = True


def add_sphere_uv(bm, center, scale_xyz, segs=12, rings=8, mat_idx=0, uv_box=(0.0, 0.0, 1.0, 1.0), rot_euler=None):
    prev_faces = set(bm.faces)
    res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=scale_xyz, verts=verts)
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    uv_lay = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = mat_idx
            f.smooth = True
            for lp in f.loops:
                lp[uv_lay].uv = (uc, vc)


def add_box_uv(bm, cx, cy, cz, sx, sy, sz, mat_idx=0, bevel=0.0, rot_euler=None, uv_box=None):
    prev_faces = set(bm.faces)
    mp.add_box(bm, cx, cy, cz, sx, sy, sz, mat_idx=mat_idx, bevel=bevel, rot_euler=rot_euler)
    if uv_box is not None:
        uv_lay = bm.loops.layers.uv.verify()
        u0, v0, u1, v1 = uv_box
        uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        for f in bm.faces:
            if f not in prev_faces:
                for lp in f.loops:
                    lp[uv_lay].uv = (uc, vc)


def add_cyl_uv(bm, cx, cy, cz, r, h, segs=12, mat_idx=0, rot_euler=None, uv_box=None):
    prev_faces = set(bm.faces)
    mp.add_cyl(bm, cx, cy, cz, r, h, segs=segs, mat_idx=mat_idx, rot_euler=rot_euler)
    if uv_box is not None:
        uv_lay = bm.loops.layers.uv.verify()
        u0, v0, u1, v1 = uv_box
        uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        for f in bm.faces:
            if f not in prev_faces:
                f.smooth = True
                for lp in f.loops:
                    lp[uv_lay].uv = (uc, vc)


def make_goods_atlas():
    """256x256 4x2 swatch atlas for stylized groceries in basket_full.glb."""
    img = bpy.data.images.new("basket_goods_atlas", width=256, height=256)
    arr = np.ones((256, 256, 4), dtype=np.float32)
    swatches = [
        # (x0, y0, x1, y1, rgb)
        (0, 0, 64, 128, (0.76, 0.52, 0.24)),      # 0: warm golden bread crust
        (64, 0, 128, 128, (0.94, 0.92, 0.86)),    # 1: milk carton cream-white
        (128, 0, 192, 128, (0.18, 0.48, 0.78)),   # 2: carton/box blue band
        (192, 0, 256, 128, (0.86, 0.22, 0.18)),   # 3: red apple / tomato
        (0, 128, 64, 256, (0.94, 0.54, 0.14)),    # 4: orange citrus
        (64, 128, 128, 256, (0.24, 0.62, 0.26)),  # 5: fresh greens / broccoli / lime
        (128, 128, 192, 256, (0.88, 0.72, 0.24)), # 6: golden pasta/cereal box
        (192, 128, 256, 256, (0.58, 0.34, 0.18)), # 7: paper bag / kraft wrapper
    ]
    for x0, y0, x1, y1, (r, g, b) in swatches:
        arr[y0:y1, x0:x1, 0] = r
        arr[y0:y1, x0:x1, 1] = g
        arr[y0:y1, x0:x1, 2] = b
    img.pixels.foreach_set(arr.ravel())
    img.pack()
    return img


SWATCH_UV = {
    "bread":  (0.02, 0.02, 0.23, 0.48),
    "milk":   (0.27, 0.02, 0.48, 0.48),
    "blue":   (0.52, 0.02, 0.73, 0.48),
    "apple":  (0.77, 0.02, 0.98, 0.48),
    "orange": (0.02, 0.52, 0.23, 0.98),
    "greens": (0.27, 0.52, 0.48, 0.98),
    "cereal": (0.52, 0.52, 0.73, 0.98),
    "kraft":  (0.77, 0.52, 0.98, 0.98),
}


def build_basket_shell_bm(bm, green_idx=0, handle_idx=1, accent_idx=2):
    """Build tapered supermarket hand basket (0.42 x 0.30 x 0.36 m with upright handles)."""
    # Bottom deck (z: 0.000..0.018, 0.36 x 0.24)
    add_box_uv(bm, 0.0, 0.0, 0.009, 0.36, 0.24, 0.018, mat_idx=green_idx, bevel=0.003)

    # Corner flared posts (4 corners from bottom 0.175x0.115 to rim 0.200x0.140, z=0.015..0.215)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            p_bot = (sx * 0.172, sy * 0.112, 0.012)
            p_top = (sx * 0.198, sy * 0.138, 0.215)
            add_tube_segment(bm, p_bot, p_top, 0.011, segs=8, mat_idx=green_idx)

    # Tapered horizontal slatted wall bands (front/back & left/right)
    for t in (0.18, 0.44, 0.70, 0.92):
        z = 0.02 + t * 0.195
        hx = 0.172 + t * 0.026
        hy = 0.112 + t * 0.026
        thick = 0.010
        band_h = 0.022 if t < 0.8 else 0.028
        for sy in (-1.0, 1.0):
            add_box_uv(bm, 0.0, sy * hy, z, hx * 2.0, thick, band_h, mat_idx=green_idx, bevel=0.002)
        for sx in (-1.0, 1.0):
            add_box_uv(bm, sx * hx, 0.0, z, thick, hy * 2.0, band_h, mat_idx=green_idx, bevel=0.002)

    # Vertical ventilation ribs along front/back & sides
    for fx in (-0.12, -0.06, 0.0, 0.06, 0.12):
        for sy in (-1.0, 1.0):
            add_tube_segment(bm, (fx * 0.92, sy * 0.112, 0.015), (fx, sy * 0.138, 0.215), 0.006, segs=6, mat_idx=green_idx)
    for fy in (-0.07, 0.0, 0.07):
        for sx in (-1.0, 1.0):
            add_tube_segment(bm, (sx * 0.172, fy * 0.90, 0.015), (sx * 0.198, fy, 0.215), 0.006, segs=6, mat_idx=green_idx)

    # Rolled top rim (exact outer footprint: 0.42 x 0.30 m, z=0.210..0.232)
    add_box_uv(bm, 0.0, -0.140, 0.221, 0.420, 0.020, 0.022, mat_idx=green_idx, bevel=0.004)
    add_box_uv(bm, 0.0, 0.140, 0.221, 0.420, 0.020, 0.022, mat_idx=green_idx, bevel=0.004)
    add_box_uv(bm, -0.200, 0.0, 0.221, 0.020, 0.264, 0.022, mat_idx=green_idx, bevel=0.004)
    add_box_uv(bm, 0.200, 0.0, 0.221, 0.020, 0.264, 0.022, mat_idx=green_idx, bevel=0.004)

    # Handle pivot lugs on left/right rims
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_box_uv(bm, sx * 0.194, sy * 0.078, 0.226, 0.024, 0.024, 0.026, mat_idx=accent_idx, bevel=0.003)

    # Twin upright arched carry handles meeting near top (exact max z = 0.360!)
    # Slight V-angle outward from rim to comfortable twin central grip bars
    for side in (-1.0, 1.0):
        grip_y = side * 0.015
        grip_z = 0.348
        # Left & right curved upright arms
        for sx in (-1.0, 1.0):
            p0 = (sx * 0.194, side * 0.078, 0.228)
            p1 = (sx * 0.165, side * 0.044, 0.308)
            p2 = (sx * 0.125, grip_y, grip_z)
            add_tube_segment(bm, p0, p1, 0.0085, segs=8, mat_idx=handle_idx)
            add_tube_segment(bm, p1, p2, 0.0085, segs=8, mat_idx=handle_idx)
        # Central ergonomic grip bar (max z = 0.348 + 0.012 = 0.360!)
        add_cyl_uv(bm, 0.0, grip_y, grip_z, 0.012, 0.256, segs=12,
                   mat_idx=handle_idx, rot_euler=(0.0, math.pi * 0.5, 0.0))


def populate_basket_goods(bm, goods_idx=2):
    """Fill basket interior with crisp stylized groceries kept safely under handles."""
    # 1. Paper kraft bag peeking slightly on right-back
    add_box_uv(bm, 0.095, 0.042, 0.145, 0.115, 0.088, 0.235,
               mat_idx=goods_idx, bevel=0.005, rot_euler=(0.04, -0.06, 0.10), uv_box=SWATCH_UV["kraft"])
    # 2. Golden baguette / crusty loaf tucked diagonally out of bag
    add_cyl_uv(bm, 0.105, 0.048, 0.215, 0.032, 0.195, segs=12,
               mat_idx=goods_idx, rot_euler=(0.24, 0.32, 0.22), uv_box=SWATCH_UV["bread"])
    # 3. Milk carton (cream white body + blue top band)
    add_box_uv(bm, -0.105, 0.045, 0.118, 0.072, 0.072, 0.195,
               mat_idx=goods_idx, bevel=0.004, rot_euler=(0.0, 0.04, -0.12), uv_box=SWATCH_UV["milk"])
    add_box_uv(bm, -0.102, 0.045, 0.188, 0.074, 0.074, 0.034,
               mat_idx=goods_idx, bevel=0.002, rot_euler=(0.0, 0.04, -0.12), uv_box=SWATCH_UV["blue"])
    # 4. Cereal / pasta box standing in left-center
    add_box_uv(bm, -0.015, 0.055, 0.128, 0.110, 0.052, 0.212,
               mat_idx=goods_idx, bevel=0.004, rot_euler=(-0.05, 0.02, 0.08), uv_box=SWATCH_UV["cereal"])
    add_box_uv(bm, -0.015, 0.028, 0.155, 0.088, 0.006, 0.048,
               mat_idx=goods_idx, bevel=0.001, rot_euler=(-0.05, 0.02, 0.08), uv_box=SWATCH_UV["blue"])
    # 5. Fresh produce nestled across the front interior
    add_sphere_uv(bm, (-0.110, -0.048, 0.095), (0.040, 0.039, 0.038), mat_idx=goods_idx, uv_box=SWATCH_UV["apple"])
    add_sphere_uv(bm, (-0.050, -0.062, 0.090), (0.038, 0.038, 0.036), mat_idx=goods_idx, uv_box=SWATCH_UV["orange"])
    add_sphere_uv(bm, (0.018, -0.052, 0.100), (0.044, 0.041, 0.039), mat_idx=goods_idx, uv_box=SWATCH_UV["greens"])
    add_sphere_uv(bm, (0.075, -0.060, 0.092), (0.036, 0.036, 0.035), mat_idx=goods_idx, uv_box=SWATCH_UV["apple"])
    add_sphere_uv(bm, (0.120, -0.042, 0.098), (0.037, 0.037, 0.036), mat_idx=goods_idx, uv_box=SWATCH_UV["orange"])
    # Second layer peeking cleanly above front rim
    add_sphere_uv(bm, (-0.072, -0.040, 0.156), (0.036, 0.035, 0.034), mat_idx=goods_idx, uv_box=SWATCH_UV["greens"])
    add_sphere_uv(bm, (-0.008, -0.034, 0.160), (0.034, 0.034, 0.032), mat_idx=goods_idx, uv_box=SWATCH_UV["orange"])
    add_sphere_uv(bm, (0.048, -0.036, 0.152), (0.035, 0.034, 0.033), mat_idx=goods_idx, uv_box=SWATCH_UV["apple"])


# ---------------------------------------------------------------------------
# Prop 1: basket_hand.glb (0.42 x 0.36 x 0.30 m)
# ---------------------------------------------------------------------------
def make_basket_hand():
    mp.clear_scene()
    m_green = mp.make_mat("basket_green", (0.14, 0.48, 0.27, 1.0), roughness=0.38)
    m_handle = mp.make_mat("basket_handle", (0.16, 0.18, 0.20, 1.0), roughness=0.44)
    m_accent = mp.make_mat("basket_accent", (0.10, 0.34, 0.20, 1.0), roughness=0.42)

    bm = bmesh.new()
    build_basket_shell_bm(bm, green_idx=0, handle_idx=1, accent_idx=2)
    root = mp.finish_mesh("basket_hand", bm, [m_green, m_handle, m_accent], uv_scale=2.0)

    # Godot (0, 0.35, 0) -> Blender (0, 0, 0.35)
    # Godot (0, 0.04, 0) -> Blender (0, 0, 0.04)
    mp.add_empty("grip", (0.0, 0.0, 0.35), parent=root)
    mp.add_empty("contents", (0.0, 0.0, 0.04), parent=root)
    return _export_and_verify("basket_hand.glb", (0.42, 0.36, 0.30), ["grip", "contents"])


# ---------------------------------------------------------------------------
# Prop 2: basket_full.glb (0.42 x 0.36 x 0.30 m)
# ---------------------------------------------------------------------------
def make_basket_full():
    mp.clear_scene()
    m_green = mp.make_mat("basket_green", (0.14, 0.48, 0.27, 1.0), roughness=0.38)
    m_handle = mp.make_mat("basket_handle", (0.16, 0.18, 0.20, 1.0), roughness=0.44)
    m_goods = mp.make_mat("basket_goods", (1.0, 1.0, 1.0, 1.0), roughness=0.52,
                          packed_image=make_goods_atlas())

    bm = bmesh.new()
    build_basket_shell_bm(bm, green_idx=0, handle_idx=1, accent_idx=1)
    mp.box_project_uv(bm, scale=2.0)
    populate_basket_goods(bm, goods_idx=2)
    root = mp.finish_mesh("basket_full", bm, [m_green, m_handle, m_goods], auto_uv=False)

    # Godot (0, 0.35, 0) -> Blender (0, 0, 0.35)
    mp.add_empty("grip", (0.0, 0.0, 0.35), parent=root)
    return _export_and_verify("basket_full.glb", (0.42, 0.36, 0.30), ["grip"])


# ---------------------------------------------------------------------------
# Prop 3: trolley_shopper.glb (0.58 x 0.98 x 0.90 m)
# ---------------------------------------------------------------------------
def make_trolley_shopper():
    mp.clear_scene()
    m_chrome = mp.make_mat("cart_chrome", (0.82, 0.84, 0.86, 1.0), metallic=0.88, roughness=0.20)
    m_green = mp.make_mat("cart_green", (0.14, 0.48, 0.28, 1.0), roughness=0.38)
    m_wheel = mp.make_mat("cart_wheel", (0.12, 0.12, 0.14, 1.0), roughness=0.72)

    bm = bmesh.new()
    # 4 caster wheels (r=0.055, bottom EXACTLY at z=0.0)
    for sx in (-0.23, 0.23):
        for sy in (-0.36, 0.35):
            mp.add_cyl(bm, sx, sy, 0.055, 0.055, 0.032, segs=12, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
            mp.add_cyl(bm, sx, sy, 0.055, 0.022, 0.036, segs=10, mat_idx=0, rot_euler=(0.0, math.pi * 0.5, 0.0))
            # Fork bracket
            mp.add_box(bm, sx, sy + 0.008, 0.108, 0.036, 0.044, 0.068, mat_idx=0, bevel=0.002)

    # Lower tubular chassis rails + lower tray (z=0.148..0.172)
    for sx in (-0.23, 0.23):
        add_tube_segment(bm, (sx, -0.41, 0.155), (sx, 0.41, 0.155), 0.015, segs=10, mat_idx=0)
    add_tube_segment(bm, (-0.23, -0.41, 0.155), (0.23, -0.41, 0.155), 0.015, segs=10, mat_idx=0)
    add_tube_segment(bm, (-0.23, 0.41, 0.155), (0.23, 0.41, 0.155), 0.015, segs=10, mat_idx=0)
    # Lower slatted tray wires
    for lx in (-0.16, -0.08, 0.0, 0.08, 0.16):
        add_tube_segment(bm, (lx, -0.39, 0.158), (lx, 0.37, 0.158), 0.006, segs=6, mat_idx=0)
    for ly in (-0.28, -0.10, 0.08, 0.26):
        add_tube_segment(bm, (-0.23, ly, 0.162), (0.23, ly, 0.162), 0.006, segs=6, mat_idx=0)

    # Angled chrome front A-frame struts & rear upright handle posts (max y = +0.45, max z = 0.98!)
    for sx in (-1.0, 1.0):
        # Rear upright slightly swept back to handle at y=+0.428, z=0.958
        add_tube_segment(bm, (sx * 0.23, 0.39, 0.155), (sx * 0.265, 0.365, 0.46), 0.015, segs=10, mat_idx=0)
        add_tube_segment(bm, (sx * 0.265, 0.365, 0.46), (sx * 0.265, 0.428, 0.958), 0.015, segs=10, mat_idx=0)
        # Front diagonal support up to basket bottom
        add_tube_segment(bm, (sx * 0.23, -0.33, 0.155), (sx * 0.235, -0.26, 0.47), 0.013, segs=8, mat_idx=0)
        # Handle end-cap brackets (green polymer)
        mp.add_box(bm, sx * 0.265, 0.428, 0.958, 0.036, 0.044, 0.044, mat_idx=1, bevel=0.006)

    # Green ergonomic push handle bar (y=+0.428, z=0.958, r=0.022 => max y=0.450, max z=0.980!)
    mp.add_cyl(bm, 0.0, 0.428, 0.958, 0.022, 0.54, segs=14, mat_idx=1, rot_euler=(0.0, math.pi * 0.5, 0.0))

    # Tapered chrome wire basket (bottom z=0.47, rim z=0.87; y: -0.442..+0.365)
    # Bottom floor perimeter + slats
    bot_hx, bot_y0, bot_y1 = 0.238, -0.405, 0.345
    top_hx, top_y0, top_y1 = 0.282, -0.442, 0.365
    for lx in (-0.18, -0.10, -0.02, 0.06, 0.14):
        add_tube_segment(bm, (lx, bot_y0, 0.47), (lx, bot_y1, 0.47), 0.006, segs=6, mat_idx=0)
    for ly in (-0.36, -0.24, -0.12, 0.0, 0.12, 0.24, 0.33):
        add_tube_segment(bm, (-bot_hx, ly, 0.474), (bot_hx, ly, 0.474), 0.006, segs=6, mat_idx=0)

    # Horizontal wire rings rising from bottom to rim
    for t in (0.0, 0.22, 0.46, 0.72, 1.0):
        z = 0.47 + t * 0.40
        hx = bot_hx + t * (top_hx - bot_hx)
        y0 = bot_y0 + t * (top_y0 - bot_y0)
        y1 = bot_y1 + t * (top_y1 - bot_y1)
        rad = 0.010 if t in (0.0, 1.0) else 0.0065
        add_tube_segment(bm, (-hx, y0, z), (hx, y0, z), rad, segs=8, mat_idx=0)
        add_tube_segment(bm, (-hx, y1, z), (hx, y1, z), rad, segs=8, mat_idx=0)
        add_tube_segment(bm, (-hx, y0, z), (-hx, y1, z), rad, segs=8, mat_idx=0)
        add_tube_segment(bm, (hx, y0, z), (hx, y1, z), rad, segs=8, mat_idx=0)

    # Vertical wire ribs around all 4 basket faces
    for fy in (0.0, 0.18, 0.36, 0.54, 0.72, 0.90, 1.0):
        yb = bot_y0 + fy * (bot_y1 - bot_y0)
        yt = top_y0 + fy * (top_y1 - top_y0)
        for sx in (-1.0, 1.0):
            add_tube_segment(bm, (sx * bot_hx, yb, 0.47), (sx * top_hx, yt, 0.87), 0.0055, segs=6, mat_idx=0)
    for fx in (-0.8, -0.4, 0.0, 0.4, 0.8):
        add_tube_segment(bm, (fx * bot_hx, bot_y0, 0.47), (fx * top_hx, top_y0, 0.87), 0.0055, segs=6, mat_idx=0)
        add_tube_segment(bm, (fx * bot_hx, bot_y1, 0.47), (fx * top_hx, top_y1, 0.87), 0.0055, segs=6, mat_idx=0)

    # Green front corner bumpers (exact X span ±0.290 => 0.580 m, front Y = -0.450 => 0.900 m!)
    for sx in (-1.0, 1.0):
        mp.add_box(bm, sx * 0.278, -0.438, 0.868, 0.024, 0.024, 0.056, mat_idx=1, bevel=0.005)
        mp.add_box(bm, sx * 0.240, -0.415, 0.470, 0.024, 0.024, 0.040, mat_idx=1, bevel=0.004)

    # Fold-down green polymer child seat inside rear of basket (y=+0.19..+0.34, z=0.64..0.85)
    mp.add_box(bm, 0.0, 0.270, 0.642, 0.49, 0.16, 0.018, mat_idx=1, bevel=0.004)
    # Angled backrest panel (with leg openings represented by slatted rails)
    mp.add_box(bm, 0.0, 0.200, 0.785, 0.49, 0.018, 0.12, mat_idx=1, bevel=0.004, rot_euler=(0.14, 0.0, 0.0))
    for sx in (-0.21, -0.09, 0.09, 0.21):
        add_tube_segment(bm, (sx, 0.210, 0.645), (sx, 0.195, 0.735), 0.007, segs=6, mat_idx=0)
    # Seat strap buckle accent
    mp.add_box(bm, 0.0, 0.265, 0.654, 0.055, 0.040, 0.010, mat_idx=2, bevel=0.002)

    root = mp.finish_mesh("trolley_shopper", bm, [m_chrome, m_green, m_wheel], uv_scale=2.0)

    # Empties (Blender -> Godot: (x, y, z) -> (x, z, -y))
    mp.add_empty("handle_l", (-0.20, 0.428, 0.958), parent=root)
    mp.add_empty("handle_r", (0.20, 0.428, 0.958), parent=root)
    mp.add_empty("contents", (0.0, -0.05, 0.48), parent=root)
    return _export_and_verify("trolley_shopper.glb", (0.58, 0.98, 0.90), ["handle_l", "handle_r", "contents"])


# ---------------------------------------------------------------------------
# Prop 4: trolley_mini.glb (0.44 x 0.72 x 0.62 m)
# ---------------------------------------------------------------------------
def make_trolley_mini():
    mp.clear_scene()
    m_chrome = mp.make_mat("cart_chrome", (0.82, 0.84, 0.86, 1.0), metallic=0.88, roughness=0.20)
    m_green = mp.make_mat("cart_green", (0.16, 0.54, 0.31, 1.0), roughness=0.36)
    m_wheel = mp.make_mat("cart_wheel", (0.13, 0.13, 0.15, 1.0), roughness=0.72)

    bm = bmesh.new()
    # 4 compact caster wheels (r=0.042, bottom EXACTLY at z=0.0)
    for sx in (-0.175, 0.175):
        for sy in (-0.23, 0.23):
            mp.add_cyl(bm, sx, sy, 0.042, 0.042, 0.026, segs=12, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
            mp.add_cyl(bm, sx, sy, 0.042, 0.017, 0.030, segs=10, mat_idx=0, rot_euler=(0.0, math.pi * 0.5, 0.0))
            mp.add_box(bm, sx, sy + 0.006, 0.088, 0.030, 0.036, 0.052, mat_idx=0, bevel=0.002)

    # Compact tubular chrome chassis (z=0.12)
    for sx in (-0.175, 0.175):
        add_tube_segment(bm, (sx, -0.27, 0.122), (sx, 0.27, 0.122), 0.013, segs=8, mat_idx=0)
    add_tube_segment(bm, (-0.175, -0.27, 0.122), (0.175, -0.27, 0.122), 0.013, segs=8, mat_idx=0)
    add_tube_segment(bm, (-0.175, 0.27, 0.122), (0.175, 0.27, 0.122), 0.013, segs=8, mat_idx=0)
    # Cross brace on lower frame
    add_tube_segment(bm, (-0.175, 0.0, 0.122), (0.175, 0.0, 0.122), 0.010, segs=8, mat_idx=0)

    # Angled chrome upright handle posts (max y = +0.310, max z = 0.720!)
    for sx in (-1.0, 1.0):
        add_tube_segment(bm, (sx * 0.175, 0.26, 0.122), (sx * 0.198, 0.245, 0.34), 0.013, segs=8, mat_idx=0)
        add_tube_segment(bm, (sx * 0.198, 0.245, 0.34), (sx * 0.198, 0.292, 0.702), 0.013, segs=8, mat_idx=0)
        # Front basket cradle struts
        add_tube_segment(bm, (sx * 0.175, -0.22, 0.122), (sx * 0.180, -0.19, 0.31), 0.011, segs=8, mat_idx=0)
        # Green handle end brackets
        mp.add_box(bm, sx * 0.198, 0.292, 0.702, 0.030, 0.036, 0.036, mat_idx=1, bevel=0.005)

    # Green polymer push handle (y=+0.292, z=0.702, r=0.018 => max y=0.310, max z=0.720!)
    mp.add_cyl(bm, 0.0, 0.292, 0.702, 0.018, 0.405, segs=14, mat_idx=1, rot_euler=(0.0, math.pi * 0.5, 0.0))

    # Moulded green polymer express basket (outer footprint: 0.44 x 0.56 m, z: 0.30..0.58)
    # Bottom floor (z=0.30..0.32)
    mp.add_box(bm, 0.0, -0.028, 0.310, 0.37, 0.49, 0.020, mat_idx=1, bevel=0.006)
    # Tapered corner pillars
    for sx in (-1.0, 1.0):
        for sy, y_b, y_t in ((-1.0, -0.270, -0.302), (1.0, 0.214, 0.244)):
            add_tube_segment(bm, (sx * 0.182, y_b, 0.310), (sx * 0.208, y_t, 0.575), 0.013, segs=8, mat_idx=1)

    # Polymer slatted side bands & vertical ribs
    for t in (0.16, 0.42, 0.68, 0.94):
        z = 0.32 + t * 0.255
        hx = 0.182 + t * 0.028
        y0 = -0.270 - t * 0.032
        y1 = 0.214 + t * 0.030
        bh = 0.030 if t > 0.8 else 0.024
        mp.add_box(bm, 0.0, y0, z, hx * 2.0, 0.014, bh, mat_idx=1, bevel=0.003)
        mp.add_box(bm, 0.0, y1, z, hx * 2.0, 0.014, bh, mat_idx=1, bevel=0.003)
        mp.add_box(bm, -hx, 0.5 * (y0 + y1), z, 0.014, y1 - y0, bh, mat_idx=1, bevel=0.003)
        mp.add_box(bm, hx, 0.5 * (y0 + y1), z, 0.014, y1 - y0, bh, mat_idx=1, bevel=0.003)

    for fy in (-0.18, -0.09, 0.0, 0.09, 0.16):
        for sx in (-1.0, 1.0):
            add_tube_segment(bm, (sx * 0.182, fy, 0.315), (sx * 0.210, fy * 1.06, 0.572), 0.008, segs=6, mat_idx=1)
    for fx in (-0.12, -0.04, 0.04, 0.12):
        add_tube_segment(bm, (fx, -0.270, 0.315), (fx * 1.12, -0.302, 0.572), 0.008, segs=6, mat_idx=1)
        add_tube_segment(bm, (fx, 0.214, 0.315), (fx * 1.12, 0.244, 0.572), 0.008, segs=6, mat_idx=1)

    # Rolled green polymer top lip (exact X span ±0.220 => 0.440 m, front Y = -0.310 => 0.620 m!)
    mp.add_box(bm, 0.0, -0.299, 0.578, 0.440, 0.022, 0.022, mat_idx=1, bevel=0.005)
    mp.add_box(bm, 0.0, 0.238, 0.578, 0.440, 0.022, 0.022, mat_idx=1, bevel=0.005)
    mp.add_box(bm, -0.209, -0.030, 0.578, 0.022, 0.520, 0.022, mat_idx=1, bevel=0.005)
    mp.add_box(bm, 0.209, -0.030, 0.578, 0.022, 0.520, 0.022, mat_idx=1, bevel=0.005)

    # Chrome accent rim rail just above basket lip
    add_tube_segment(bm, (-0.212, -0.302, 0.592), (0.212, -0.302, 0.592), 0.007, segs=8, mat_idx=0)
    add_tube_segment(bm, (-0.212, -0.302, 0.592), (-0.212, 0.242, 0.592), 0.007, segs=8, mat_idx=0)
    add_tube_segment(bm, (0.212, -0.302, 0.592), (0.212, 0.242, 0.592), 0.007, segs=8, mat_idx=0)

    root = mp.finish_mesh("trolley_mini", bm, [m_chrome, m_green, m_wheel], uv_scale=2.0)

    # Empties (Blender -> Godot: (x, y, z) -> (x, z, -y))
    mp.add_empty("handle_l", (-0.15, 0.292, 0.702), parent=root)
    mp.add_empty("handle_r", (0.15, 0.292, 0.702), parent=root)
    mp.add_empty("contents", (0.0, -0.03, 0.33), parent=root)
    return _export_and_verify("trolley_mini.glb", (0.44, 0.72, 0.62), ["handle_l", "handle_r", "contents"])


# ---------------------------------------------------------------------------
# Export & Verification
# ---------------------------------------------------------------------------
def _export_and_verify(filename, target_dims, required_nodes):
    for mat in bpy.data.materials:
        mat.use_backface_culling = True

    mp.export_glb(filename)
    path = os.path.join(OUT_DIR, filename)

    xs, ys, zs = [], [], []
    tris = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
            mw = o.matrix_world
            for v in o.data.vertices:
                wco = mw @ v.co
                xs.append(wco.x)
                ys.append(wco.z)
                zs.append(-wco.y)
    dims = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    min_y = min(ys)

    with open(path, "rb") as fh:
        raw = fh.read()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + jlen])
    node_names = {n.get("name", ""): n for n in gltf.get("nodes", [])}
    mats = [(m.get("name"), m.get("doubleSided", False)) for m in gltf.get("materials", [])]
    ds_mats = [m[0] for m in mats if m[1]]

    for req in required_nodes:
        assert req in node_names, f"{filename} missing empty '{req}' (found: {list(node_names)})"
    assert len(mats) <= 4, f"{filename} too many materials: {len(mats)}"
    assert not ds_mats, f"{filename} doubleSided materials: {ds_mats}"
    assert abs(min_y) < 0.005, f"{filename} minY={min_y:.4f}"
    for ax, act, exp in zip("XYZ", dims, target_dims):
        err = abs(act - exp) / exp
        assert err <= 0.05, f"{filename} {ax}={act:.3f}m differs from {exp:.3f}m by {err*100:.1f}%"

    empty_pos = {
        rn: [round(x, 3) for x in node_names[rn].get("translation", [0.0, 0.0, 0.0])]
        for rn in required_nodes
    }
    sz = os.path.getsize(path)
    print(
        f"  VERIFIED {filename:20s} | dims=({dims[0]:.3f}, {dims[1]:.3f}, {dims[2]:.3f}) | "
        f"minY={min_y:.4f} | tris={tris} | mats={len(mats)} | {sz/1024:.1f} KB | empties={empty_pos}"
    )
    return {
        "file": filename,
        "dims": tuple(round(d, 3) for d in dims),
        "target": target_dims,
        "min_y": round(min_y, 4),
        "tris": tris,
        "mats": len(mats),
        "double_sided": ds_mats,
        "empties_godot": empty_pos,
        "size_bytes": sz,
    }


def main():
    results = [
        make_basket_hand(),
        make_basket_full(),
        make_trolley_shopper(),
        make_trolley_mini(),
    ]
    print("\n=== V4 Shopper Props Summary ===")
    for r in results:
        print(
            f"  {r['file']:20s} | dims={r['dims']} (target {r['target']}) | "
            f"minY={r['min_y']:.4f} | tris={r['tris']:5d} | mats={r['mats']} | "
            f"{r['size_bytes']/1024:.1f} KB | empties={r['empties_godot']}"
        )


if __name__ == "__main__":
    main()
