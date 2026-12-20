#!/usr/bin/env python3
"""Generate 3 distinct Fresh Aisle staff character GLBs in assets/characters/
and update assets/characters/manifest.json with the `staff` map and genders.

Built directly on top of the clean patched customer rigs & shared skin maps
without modifying any existing customer GLB or cashier.glb:
  1. staff_stocker.glb — male rig (from customer_02_marcus.glb), 1.76 m.
     Forest-green work polo, BVH-projected high-vis amber safety vest (#E8B923)
     with crisp silver reflective stripes, dark navy cargo trousers, dark work
     boots, and small chest name badge.
  2. staff_cleaner.glb — female rig (from customer_01_maya.glb), 1.72 m.
     Sky-blue/teal housekeeping tunic (#2A7B9B) with BVH-projected utility apron
     and front pockets, charcoal trousers, light-grey slip-resistant sneakers,
     and gold name badge.
  3. staff_guard.glb   — male rig (from customer_02_marcus.glb), 1.79 m.
     Deep navy security uniform shirt (#1B2A4A) with shoulder epaulettes, dark
     tie, silver/gold chest shield badge, black duty belt with side pouch, black
     slacks, and black patrol boots.

Reuses make_characters.py and patch_characters.py helpers for clean rig
handling, BVH projection, fabric/normal generation, UV wrap repair, weight
copying, backface culling, and glTF export.

Run headless (Blender 5.3):
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
      tools/blender/make_staff.py
"""

import json
import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
CHAR_DIR = os.path.join(REPO_ROOT, "assets", "characters")
MANIFEST_PATH = os.path.join(CHAR_DIR, "manifest.json")

if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import make_characters as mc
import patch_characters as pc


# ---------------------------------------------------------------------------
# Color helpers & custom PBR outfit atlas builder
# ---------------------------------------------------------------------------
def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def darken(rgb, f):
    return tuple(max(0.0, min(1.0, c * f)) for c in rgb)


def build_staff_outfit_atlas(cid, tile_specs, seed=101):
    """Build 1024x1024 sRGB albedo + 512x512 NRM + 512x512 RGH from explicit
    per-tile (pattern, c1, c2[, roughness_override]) specs."""
    alb = np.ones((1024, 1024, 4), dtype=np.float32)
    hmap = np.full((512, 512), 0.5, dtype=np.float32)
    rgh = np.full((512, 512, 4), 0.80, dtype=np.float32)
    rgh[:, :, 3] = 1.0

    # Matches make_characters.OUTFIT_TILES pixel layout exactly
    layout = {
        "top": (512, 0, 512),
        "bottom": (512, 512, 512),
        "inner": (256, 0, 256),
        "shoe": (256, 256, 256),
        "sole": (256, 512, 256),
        "bag": (256, 768, 256),
        "acc": (0, 0, 256),
        "frame": (0, 256, 256),
        "trim": (0, 768, 256),
    }

    for i, (key, (y0, x0, sz)) in enumerate(layout.items()):
        cfg = tile_specs[key]
        pat, c1, c2 = cfg[0], cfg[1], cfg[2]
        rgh_ovr = cfg[3] if len(cfg) > 3 else None
        a, hm, rg = mc.make_fabric_tile(sz, pat, c1, c2, seed + i * 13)
        if rgh_ovr is not None:
            rg = np.full_like(rg, rgh_ovr)
        alb[y0 : y0 + sz, x0 : x0 + sz] = a
        hy0, hx0, hsz = y0 // 2, x0 // 2, sz // 2
        hmap[hy0 : hy0 + hsz, hx0 : hx0 + hsz] = mc.resize_np_box(hm[:, :, None], hsz, hsz)[:, :, 0]
        r_rs = mc.resize_np_box(rg[:, :, None], hsz, hsz)[:, :, 0]
        for c in range(3):
            rgh[hy0 : hy0 + hsz, hx0 : hx0 + hsz, c] = r_rs

    nrm = mc.height_to_normal(hmap, strength=1.35)
    return (
        mc.np_to_blender_image(f"{cid}_out_alb", alb, "sRGB"),
        mc.np_to_blender_image(f"{cid}_out_nrm", nrm, "Non-Color"),
        mc.np_to_blender_image(f"{cid}_out_rgh", rgh, "Non-Color"),
    )


# ---------------------------------------------------------------------------
# Scene prep, accessory removal, torso BVH, scaling
# ---------------------------------------------------------------------------
def load_base_character(base_glb_name, staff_id, gender):
    base_path = os.path.join(CHAR_DIR, base_glb_name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=base_path)
    for o in list(bpy.data.objects):
        if o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o, do_unlink=True)

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    mesh_obj.name = staff_id
    mesh_obj.data.name = staff_id

    mat_names = [m.name for m in mesh_obj.data.materials]
    body_idx = next(i for i, m in enumerate(mat_names) if "body" in m)
    out_idx = next(i for i, m in enumerate(mat_names) if "outfit" in m)
    mat_body = mesh_obj.data.materials[body_idx]
    mat_outfit = mesh_obj.data.materials[out_idx]
    mat_body.name = f"{staff_id}_body"
    mat_outfit.name = f"{staff_id}_outfit"

    # Keep exact shared body NRM/RGH maps from base GLB (identical to shared/)
    b_nodes = pc.find_material_images(mat_body)
    if b_nodes["alb"] is not None:
        b_nodes["alb"].image.name = f"{staff_id}_body_alb"
    if b_nodes["nrm"] is not None:
        b_nodes["nrm"].image.name = f"body_{gender}_nrm"
    if b_nodes["rgh"] is not None:
        b_nodes["rgh"].image.name = f"body_{gender}_rgh"

    return arm, mesh_obj, out_idx, mat_body, mat_outfit


def remove_outfit_tiles(mesh_obj, out_idx, tiles_to_remove):
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    uv_lay = bm.loops.layers.uv[0]
    to_del = []
    for f in bm.faces:
        if f.material_index != out_idx:
            continue
        cu = sum(l[uv_lay].uv.x for l in f.loops) / len(f.loops)
        cv = sum(l[uv_lay].uv.y for l in f.loops) / len(f.loops)
        if pc.classify_outfit_tile(cu, cv) in tiles_to_remove:
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
        orphans = [v for v in bm.verts if not v.link_faces]
        if orphans:
            bmesh.ops.delete(bm, geom=orphans, context="VERTS")
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()
    return len(to_del)


def build_torso_bvh(mesh_obj, out_idx, tile_filter=("top", "inner", "bottom"), x_clip=0.22):
    """Build a BVH clipped to |x| <= x_clip so outward/inward torso rays never
    accidentally land on outstretched sleeves."""
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    uv_lay = bm.loops.layers.uv[0]
    to_del = []
    for f in bm.faces:
        if f.material_index != out_idx:
            to_del.append(f)
            continue
        cu = sum(l[uv_lay].uv.x for l in f.loops) / len(f.loops)
        cv = sum(l[uv_lay].uv.y for l in f.loops) / len(f.loops)
        if pc.classify_outfit_tile(cu, cv) not in tile_filter:
            to_del.append(f)
            continue
        if abs(f.calc_center_median().x) > x_clip:
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def ground_and_scale(arm, mesh_obj, target_h):
    zs = [v.co.z for v in mesh_obj.data.vertices]
    z_min, z_max = min(zs), max(zs)
    cur_h = z_max - z_min
    sc = target_h / cur_h
    if abs(z_min) > 1e-5:
        for v in mesh_obj.data.vertices:
            v.co.z -= z_min
        mesh_obj.data.update()
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        for eb in arm.data.edit_bones:
            if eb.name != "root":
                eb.head.z -= z_min
                eb.tail.z -= z_min
        bpy.ops.object.mode_set(mode="OBJECT")
    arm.scale = (sc, sc, sc)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()


# ---------------------------------------------------------------------------
# BVH-projected uniform geometry builders
# ---------------------------------------------------------------------------
def build_faces_bvh(bm, faces):
    """Build a temporary BVHTree from a subset of faces inside an existing bmesh."""
    tmp = bmesh.new()
    vmap = {}
    for f in faces:
        if not f.is_valid:
            continue
        verts = []
        for v in f.verts:
            nv = vmap.get(v)
            if nv is None:
                nv = tmp.verts.new(v.co)
                vmap[v] = nv
            verts.append(nv)
        try:
            tmp.faces.new(verts)
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(tmp, faces=list(tmp.faces))
    tmp.normal_update()
    bvh = BVHTree.FromBMesh(tmp)
    tmp.free()
    return bvh


def _proj_front_smooth(bvh, x, z, extra=0.014, span_x=0.022, span_z=0.016):
    """Front projection that takes the foremost surface across a small kernel so
    aprons/vests bridge smoothly across bust valleys and open-jacket lapels."""
    samples = [
        (x, z),
        (x - span_x, z),
        (x + span_x, z),
        (x, z - span_z),
        (x, z + span_z),
    ]
    hits = []
    for sx, sz in samples:
        loc, nrm, _, _ = bvh.ray_cast(Vector((sx, -0.55, sz)), Vector((0.0, 1.0, 0.0)), 0.85)
        if loc is not None:
            n = nrm.normalized()
            if n.y > 0.0:
                n = -n
            hits.append((loc, n))
    if not hits:
        return _proj_front(bvh, x, z, extra=extra)
    center_loc, center_n = hits[0]
    if center_n.length < 1e-4:
        center_n = Vector((0.0, -1.0, 0.0))
    min_y = min(h[0].y for h in hits)
    # Blend slightly toward foremost hit so garment bridges cleanly without floating
    target_y = min(center_loc.y, center_loc.y * 0.45 + min_y * 0.55)
    p = Vector((x, target_y, z))
    return p + center_n * extra, center_n


def _proj_front(bvh, x, z, extra=0.011):
    loc, nrm, _, _ = bvh.ray_cast(Vector((x, -0.55, z)), Vector((0.0, 1.0, 0.0)), 0.85)
    if loc is None:
        loc, nrm, _, _ = bvh.find_nearest(Vector((x, -0.15, z)))
        if loc is None:
            return Vector((x, -0.15 - extra, z)), Vector((0.0, -1.0, 0.0))
    n = nrm.normalized() if nrm.length > 1e-4 else Vector((0.0, -1.0, 0.0))
    if n.y > 0.0:
        n = -n
    return loc + n * extra, n


def _proj_back(bvh, x, z, extra=0.011):
    loc, nrm, _, _ = bvh.ray_cast(Vector((x, 0.55, z)), Vector((0.0, -1.0, 0.0)), 0.85)
    if loc is None:
        loc, nrm, _, _ = bvh.find_nearest(Vector((x, 0.16, z)))
        if loc is None:
            return Vector((x, 0.16 + extra, z)), Vector((0.0, 1.0, 0.0))
    n = nrm.normalized() if nrm.length > 1e-4 else Vector((0.0, 1.0, 0.0))
    if n.y < 0.0:
        n = -n
    return loc + n * extra, n


def _proj_top(bvh, x, y, extra=0.008):
    loc, nrm, _, _ = bvh.ray_cast(Vector((x, y, 1.85)), Vector((0.0, 0.0, -1.0)), 0.65)
    if loc is None:
        loc, nrm, _, _ = bvh.find_nearest(Vector((x, y, 1.50)))
        if loc is None:
            return Vector((x, y, 1.50 + extra)), Vector((0.0, 0.0, 1.0))
    n = nrm.normalized() if nrm.length > 1e-4 else Vector((0.0, 0.0, 1.0))
    if n.z < 0.0:
        n = -n
    return loc + n * extra, n


def _proj_radial(bvh, angle, z, center_y=0.015, extra=0.010):
    """Cast a ray inward from outside a cylinder around (0, center_y, z)."""
    dx = math.cos(angle)
    dy = math.sin(angle)
    origin = Vector((dx * 0.45, center_y + dy * 0.45, z))
    direction = Vector((-dx, -dy, 0.0))
    loc, nrm, _, _ = bvh.ray_cast(origin, direction, 0.55)
    if loc is None:
        fallback = Vector((dx * 0.18, center_y + dy * 0.14, z))
        loc, nrm, _, _ = bvh.find_nearest(fallback)
        if loc is None:
            return fallback + Vector((dx, dy, 0.0)) * extra, Vector((dx, dy, 0.0))
    out_hint = Vector((dx, dy, 0.0))
    n = nrm.normalized() if nrm.length > 1e-4 else out_hint.copy()
    if n.dot(out_hint) < 0.0:
        n = -n
    # Blend slightly with radial vector to avoid sharp crease inversion
    n_blend = (n * 0.72 + out_hint * 0.28).normalized()
    return loc + n_blend * extra, n_blend


def _assign_new_faces(bm, uv_lay, prev_faces, out_idx, tile_key, uv_scale=2.6):
    new_fs = [f for f in bm.faces if f not in prev_faces]
    bmesh.ops.recalc_face_normals(bm, faces=new_fs)
    for f in new_fs:
        f.material_index = out_idx
        f.smooth = True
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        if az >= ax and az >= ay:
            coords = [(lp.vert.co.x * uv_scale, lp.vert.co.y * uv_scale) for lp in f.loops]
        elif ay >= ax:
            coords = [(lp.vert.co.x * uv_scale, lp.vert.co.z * uv_scale) for lp in f.loops]
        else:
            coords = [(lp.vert.co.y * uv_scale, lp.vert.co.z * uv_scale) for lp in f.loops]
        mc._assign_face_uv_in_tile(uv_lay, f, coords, tile_key)


def add_projected_patch(
    bm, uv_lay, bvh, out_idx,
    z_lo, z_hi, x_lo_fn, x_hi_fn,
    nx=6, nz=4, offset=0.011, thick=0.005,
    tile_key="inner", side="front", uv_scale=2.6, smooth_front=False,
):
    if side == "front":
        proj_fn = _proj_front_smooth if smooth_front else _proj_front
    else:
        proj_fn = _proj_back
    f_grid, b_grid = [], []
    for iz in range(nz + 1):
        tz = iz / float(nz)
        z = z_lo + tz * (z_hi - z_lo)
        x0 = x_lo_fn(tz)
        x1 = x_hi_fn(tz)
        fr, br = [], []
        for ix in range(nx + 1):
            tx = ix / float(nx)
            x = x0 + tx * (x1 - x0)
            p_out, n = proj_fn(bvh, x, z, extra=offset + thick)
            p_in = p_out - n * thick
            fr.append(bm.verts.new(p_out))
            br.append(bm.verts.new(p_in))
        f_grid.append(fr)
        b_grid.append(br)

    pf = set(bm.faces)
    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new((f_grid[iz][ix], f_grid[iz][ix + 1], f_grid[iz + 1][ix + 1], f_grid[iz + 1][ix]))
            bm.faces.new((b_grid[iz][ix + 1], b_grid[iz][ix], b_grid[iz + 1][ix], b_grid[iz + 1][ix + 1]))
    for ix in range(nx):
        bm.faces.new((b_grid[0][ix], b_grid[0][ix + 1], f_grid[0][ix + 1], f_grid[0][ix]))
        bm.faces.new((f_grid[nz][ix], f_grid[nz][ix + 1], b_grid[nz][ix + 1], b_grid[nz][ix]))
    for iz in range(nz):
        bm.faces.new((b_grid[iz][0], f_grid[iz][0], f_grid[iz + 1][0], b_grid[iz + 1][0]))
        bm.faces.new((f_grid[iz][nx], b_grid[iz][nx], b_grid[iz + 1][nx], f_grid[iz + 1][nx]))

    new_fs = [f for f in bm.faces if f not in pf]
    _assign_new_faces(bm, uv_lay, pf, out_idx, tile_key, uv_scale)
    return new_fs


def add_projected_rect(bm, uv_lay, bvh, out_idx, cx, z_lo, z_hi, half_w,
                       nx=4, nz=2, offset=0.011, thick=0.005, tile_key="inner",
                       side="front", uv_scale=2.6, smooth_front=False):
    return add_projected_patch(
        bm, uv_lay, bvh, out_idx, z_lo, z_hi,
        lambda tz: cx - half_w, lambda tz: cx + half_w,
        nx=nx, nz=nz, offset=offset, thick=thick,
        tile_key=tile_key, side=side, uv_scale=uv_scale, smooth_front=smooth_front,
    )


def add_wrap_band(
    bm, uv_lay, bvh, out_idx,
    z_lo, z_hi, n_seg=22, n_z=2,
    offset=0.009, thick=0.006, center_y=0.015,
    tile_key="inner", uv_scale=2.6,
):
    """Add a closed 360-degree BVH-projected torso/waist band (vest lower body,
    reflective bands, security duty belt)."""
    o_rings, i_rings = [], []
    for iz in range(n_z + 1):
        z = z_lo + (iz / float(n_z)) * (z_hi - z_lo)
        o_r, i_r = [], []
        for s in range(n_seg):
            ang = (s / float(n_seg)) * 2.0 * math.pi
            p_out, n = _proj_radial(bvh, ang, z, center_y=center_y, extra=offset + thick)
            p_in = p_out - n * thick
            o_r.append(bm.verts.new(p_out))
            i_r.append(bm.verts.new(p_in))
        o_rings.append(o_r)
        i_rings.append(i_r)

    pf = set(bm.faces)
    for iz in range(n_z):
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm.faces.new((o_rings[iz][s], o_rings[iz][sn], o_rings[iz + 1][sn], o_rings[iz + 1][s]))
            bm.faces.new((i_rings[iz][sn], i_rings[iz][s], i_rings[iz + 1][s], i_rings[iz + 1][sn]))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((i_rings[0][s], i_rings[0][sn], o_rings[0][sn], o_rings[0][s]))
        bm.faces.new((o_rings[n_z][s], o_rings[n_z][sn], i_rings[n_z][sn], i_rings[n_z][s]))

    new_fs = [f for f in bm.faces if f not in pf]
    _assign_new_faces(bm, uv_lay, pf, out_idx, tile_key, uv_scale)
    return new_fs


def add_shoulder_epaulette(bm, uv_lay, bvh, out_idx, side_sign,
                           tile_key="inner", btn_tile="bag",
                           offset=0.008, thick=0.006):
    """Add a tailored security epaulette strap projected onto the top shoulder."""
    x_in = 0.088 * side_sign
    x_out = 0.188 * side_sign
    x0, x1 = (x_in, x_out) if x_in < x_out else (x_out, x_in)
    y_c = 0.048
    half_y = 0.022
    nx, ny = 4, 2
    t_grid, b_grid = [], []
    for iy in range(ny + 1):
        y = (y_c - half_y) + (iy / float(ny)) * 2.0 * half_y
        tr, br = [], []
        for ix in range(nx + 1):
            x = x0 + (ix / float(nx)) * (x1 - x0)
            p_out, n = _proj_top(bvh, x, y, extra=offset + thick)
            p_in = p_out - n * thick
            tr.append(bm.verts.new(p_out))
            br.append(bm.verts.new(p_in))
        t_grid.append(tr)
        b_grid.append(br)

    pf = set(bm.faces)
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((t_grid[iy][ix], t_grid[iy][ix + 1], t_grid[iy + 1][ix + 1], t_grid[iy + 1][ix]))
            bm.faces.new((b_grid[iy][ix + 1], b_grid[iy][ix], b_grid[iy + 1][ix], b_grid[iy + 1][ix + 1]))
    for ix in range(nx):
        bm.faces.new((b_grid[0][ix], b_grid[0][ix + 1], t_grid[0][ix + 1], t_grid[0][ix]))
        bm.faces.new((t_grid[ny][ix], t_grid[ny][ix + 1], b_grid[ny][ix + 1], b_grid[ny][ix]))
    for iy in range(ny):
        bm.faces.new((b_grid[iy][0], t_grid[iy][0], t_grid[iy + 1][0], b_grid[iy + 1][0]))
        bm.faces.new((t_grid[iy][nx], b_grid[iy][nx], b_grid[iy + 1][nx], t_grid[iy + 1][nx]))
    _assign_new_faces(bm, uv_lay, pf, out_idx, tile_key, 3.0)

    # Small gold epaulette button near the inner collar end
    bx = 0.104 * side_sign
    p_btn, _ = _proj_top(bvh, bx, y_c, extra=offset + thick + 0.002)
    pf2 = set(bm.faces)
    mc.add_bm_box(bm, (p_btn.x, p_btn.y, p_btn.z), (0.014, 0.014, 0.006), btn_tile, bevel=0.002)
    _assign_new_faces(bm, uv_lay, pf2, out_idx, btn_tile, 3.0)


def add_shield_badge(bm, uv_lay, bvh, out_idx, cx, cz,
                     scale=1.0, outer_tile="frame", inner_tile="bag",
                     offset=0.014):
    """Add a crisp security shield badge projected flush onto the left chest."""
    # Shield profile in (dx, dz) CCW looking from front (-Y)
    pts_2d = [
        (0.0, -0.032),
        (0.019, -0.017),
        (0.023, 0.010),
        (0.018, 0.025),
        (0.0, 0.028),
        (-0.018, 0.025),
        (-0.023, 0.010),
        (-0.019, -0.017),
    ]

    def _extrude_shield(s, extra_off, thick, tile_k):
        f_ring, b_ring = [], []
        for dx, dz in pts_2d:
            p_out, n = _proj_front(bvh, cx + dx * s, cz + dz * s, extra=extra_off + thick)
            p_in = p_out - n * thick
            f_ring.append(bm.verts.new(p_out))
            b_ring.append(bm.verts.new(p_in))
        pf = set(bm.faces)
        bm.faces.new(f_ring)
        bm.faces.new(list(reversed(b_ring)))
        m = len(f_ring)
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((b_ring[i], b_ring[j], f_ring[j], f_ring[i]))
        _assign_new_faces(bm, uv_lay, pf, out_idx, tile_k, 4.0)

    _extrude_shield(scale, offset, 0.004, outer_tile)
    _extrude_shield(scale * 0.56, offset + 0.004, 0.003, inner_tile)


def add_duty_pouch(bm, uv_lay, bvh, out_idx, side_sign, z_lo, z_hi,
                   half_y=0.038, depth=0.034, tile_key="acc", btn_tile="frame",
                   center_y=0.018, angle_deg=0.0):
    """Add a rounded black duty-belt pouch seated flush against the side hip."""
    ang = (0.0 if side_sign > 0 else math.pi) + math.radians(angle_deg)
    zc = 0.5 * (z_lo + z_hi)
    p_hit, n = _proj_radial(bvh, ang, zc, center_y=center_y, extra=0.013)
    # Seat center slightly past hit so back face nests solidly inside the belt
    pos = p_hit + n * (depth * 0.36)
    h = z_hi - z_lo
    rot_z = math.atan2(n.y, n.x)
    pf = set(bm.faces)
    mc.add_bm_box(bm, (pos.x, pos.y, pos.z), (depth, half_y * 2.0, h), tile_key,
                  bevel=0.007, rot_euler=(0.0, 0.0, rot_z))
    # Snap button / flap accent on outer face
    p_snap = pos + n * (depth * 0.52) + Vector((0.0, 0.0, h * 0.14))
    mc.add_bm_box(bm, (p_snap.x, p_snap.y, p_snap.z), (0.006, 0.014, 0.012), btn_tile,
                  bevel=0.002, rot_euler=(0.0, 0.0, rot_z))
    # Assign per-face tile properly
    new_fs = [f for f in bm.faces if f not in pf]
    bmesh.ops.recalc_face_normals(bm, faces=new_fs)
    for f in new_fs:
        f.material_index = out_idx
        f.smooth = True
        tk = btn_tile if (f.calc_center_median() - pos).dot(n) > depth * 0.48 else tile_key
        coords = [(lp.vert.co.y * 3.0, lp.vert.co.z * 3.0) for lp in f.loops]
        mc._assign_face_uv_in_tile(uv_lay, f, coords, tk)


# ---------------------------------------------------------------------------
# Staff Builders
# ---------------------------------------------------------------------------
def build_stocker():
    sid = "staff_stocker"
    print(f"\n--- Building {sid}.glb ---")
    arm, mesh_obj, out_idx, mat_body, mat_outfit = load_base_character(
        "customer_02_marcus.glb", sid, "male"
    )
    removed = remove_outfit_tiles(mesh_obj, out_idx, {"bag", "inner", "trim"})
    print(f"  Removed {removed} backpack/drawstring/pocket faces from Marcus base")

    tile_specs = {
        "top": ("woven_cotton", hex_to_rgb("#195031"), hex_to_rgb("#133E26")),       # Forest-green work polo
        "bottom": ("corduroy_chino", hex_to_rgb("#1A2336"), hex_to_rgb("#141B2B")),  # Dark navy cargo trousers
        "inner": ("canvas", hex_to_rgb("#E8B923"), hex_to_rgb("#D4A517"), 0.68),     # High-vis amber safety vest
        "shoe": ("leather", hex_to_rgb("#211D1A"), hex_to_rgb("#181512"), 0.44),     # Dark work boots
        "sole": ("rubber", hex_to_rgb("#121214"), hex_to_rgb("#121214"), 0.72),      # Dark rubber sole
        "bag": ("canvas", hex_to_rgb("#F2EDE2"), hex_to_rgb("#E8E2D5"), 0.62),       # Name badge face
        "acc": ("canvas", hex_to_rgb("#161C26"), hex_to_rgb("#10151D"), 0.78),       # Dark vest binding / zipper
        "frame": ("metal_frame", hex_to_rgb("#DEE4EA"), hex_to_rgb("#CBD4DC"), 0.22),# Crisp silver reflective tape
        "trim": ("metal_frame", hex_to_rgb("#E6A93A"), hex_to_rgb("#D4962A"), 0.22), # Badge gold border
    }
    o_alb, o_nrm, o_rgh = build_staff_outfit_atlas(sid, tile_specs, seed=201)
    o_nodes = pc.find_material_images(mat_outfit)
    pc.replace_material_image(o_nodes["alb"], o_alb)
    pc.replace_material_image(o_nodes["nrm"], o_nrm)
    pc.replace_material_image(o_nodes["rgh"], o_rgh)

    bvh_torso = build_torso_bvh(mesh_obj, out_idx, tile_filter=("top", "bottom"), x_clip=0.195)
    _, kd_garment, bm_orig_idx = pc.build_garment_bvh_and_kdtree(mesh_obj, out_idx, tile_filter=("top", "bottom"))

    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    uv_lay = bm.loops.layers.uv[0]

    # 1. Lower wrap-around high-vis amber vest body (z=0.985..1.280)
    vest_faces = []
    vest_faces.extend(add_wrap_band(
        bm, uv_lay, bvh_torso, out_idx, 0.985, 1.280,
        n_seg=20, n_z=3, offset=0.010, thick=0.006, center_y=0.015,
        tile_key="inner", uv_scale=2.5,
    ))

    # 2. Front left/right V-neck upper chest panels (z=1.255..1.470, slight overlap)
    vest_faces.extend(add_projected_patch(
        bm, uv_lay, bvh_torso, out_idx, 1.255, 1.470,
        lambda tz: 0.016 + 0.068 * (tz ** 1.05),
        lambda tz: 0.160 - 0.016 * tz,
        nx=4, nz=3, offset=0.010, thick=0.006, tile_key="inner", side="front", uv_scale=2.5,
    ))
    vest_faces.extend(add_projected_patch(
        bm, uv_lay, bvh_torso, out_idx, 1.255, 1.470,
        lambda tz: -0.160 + 0.016 * tz,
        lambda tz: -0.016 - 0.068 * (tz ** 1.05),
        nx=4, nz=3, offset=0.010, thick=0.006, tile_key="inner", side="front", uv_scale=2.5,
    ))

    # 3. Upper back vest panel (z=1.250..1.460)
    vest_faces.extend(add_projected_patch(
        bm, uv_lay, bvh_torso, out_idx, 1.250, 1.460,
        lambda tz: -0.156 + 0.018 * tz,
        lambda tz: 0.156 - 0.018 * tz,
        nx=5, nz=3, offset=0.010, thick=0.006, tile_key="inner", side="back", uv_scale=2.5,
    ))

    # 4. Narrow, fitted over-the-shoulder amber vest straps (no overhang tabs!)
    pf_straps = set(bm.faces)
    for side in (-1.0, 1.0):
        wps = [
            (side * 0.114, -0.095, 1.452),
            (side * 0.114, -0.005, 1.518),
            (side * 0.114, 0.085, 1.512),
            (side * 0.114, 0.150, 1.440),
        ]
        mc.add_bm_projected_ribbon_strap(
            bm, wps, bvh_torso, "inner",
            half_width=0.025, thickness=0.006, offset=0.010, samples=9,
        )
    vest_faces.extend([f for f in bm.faces if f not in pf_straps])

    # Build BVH of the vest itself so stripes, zipper, and badge never z-fight or clip!
    bvh_vest = build_faces_bvh(bm, vest_faces)

    # 5. Dark navy front center zipper placket & bottom vest hem trim
    add_projected_rect(bm, uv_lay, bvh_vest, out_idx, 0.0, 0.985, 1.280, 0.011,
                       nx=1, nz=2, offset=0.004, thick=0.004, tile_key="acc", side="front")
    add_wrap_band(bm, uv_lay, bvh_vest, out_idx, 0.982, 0.998,
                  n_seg=20, n_z=1, offset=0.003, thick=0.004, center_y=0.015,
                  tile_key="acc", uv_scale=3.0)

    # 6. Crisp silver reflective stripes projected cleanly onto the vest outer surface
    add_wrap_band(bm, uv_lay, bvh_vest, out_idx, 1.058, 1.094,
                  n_seg=20, n_z=1, offset=0.003, thick=0.004, center_y=0.015,
                  tile_key="frame", uv_scale=3.0)
    add_wrap_band(bm, uv_lay, bvh_vest, out_idx, 1.182, 1.218,
                  n_seg=20, n_z=1, offset=0.003, thick=0.004, center_y=0.015,
                  tile_key="frame", uv_scale=3.0)
    for side in (-1.0, 1.0):
        add_projected_rect(bm, uv_lay, bvh_vest, out_idx, side * 0.124, 1.216, 1.448, 0.015,
                           nx=1, nz=2, offset=0.003, thick=0.004, tile_key="frame", side="front")
        add_projected_rect(bm, uv_lay, bvh_vest, out_idx, side * 0.105, 1.216, 1.445, 0.016,
                           nx=1, nz=2, offset=0.003, thick=0.004, tile_key="frame", side="back")

    # 7. Small chest name badge cleanly inside left front vest panel (clear of vertical stripe!)
    add_projected_rect(bm, uv_lay, bvh_vest, out_idx, 0.072, 1.298, 1.330, 0.026,
                       nx=1, nz=1, offset=0.004, thick=0.004, tile_key="trim", side="front")
    add_projected_rect(bm, uv_lay, bvh_vest, out_idx, 0.072, 1.303, 1.325, 0.021,
                       nx=1, nz=1, offset=0.008, thick=0.003, tile_key="bag", side="front")

    # Normalize newly created faces & copy bone weights
    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = out_idx
            f.smooth = True
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    new_v_indices = [v.index for v in bm.verts if v not in prev_verts]
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    pc.copy_vertex_weights_from_garment(mesh_obj, new_v_indices, kd_garment, bm_orig_idx)
    n_wraps = pc.fix_outfit_uv_wraps(mesh_obj, out_idx)
    ground_and_scale(arm, mesh_obj, 1.76)

    out_path = os.path.join(CHAR_DIR, f"{sid}.glb")
    pc.cleanup_scene_and_export(arm, out_path)
    return _collect_summary(sid, out_path, arm, mesh_obj, n_wraps)


def build_cleaner():
    sid = "staff_cleaner"
    print(f"\n--- Building {sid}.glb ---")
    arm, mesh_obj, out_idx, mat_body, mat_outfit = load_base_character(
        "customer_01_maya.glb", sid, "female"
    )
    removed = remove_outfit_tiles(mesh_obj, out_idx, {"bag"})
    print(f"  Removed {removed} tote bag/strap faces from Maya base")

    tile_specs = {
        "top": ("woven_cotton", hex_to_rgb("#2A7B9B"), hex_to_rgb("#20637E")),       # Sky-blue/teal tunic
        "inner": ("woven_cotton", hex_to_rgb("#246C89"), hex_to_rgb("#1C576F")),     # Matching teal tunic inner
        "bottom": ("corduroy_chino", hex_to_rgb("#2B3036"), hex_to_rgb("#21252B")),  # Charcoal trousers
        "shoe": ("canvas", hex_to_rgb("#A6AEB5"), hex_to_rgb("#969FA6"), 0.80),      # Light-grey slip-resistant sneakers
        "sole": ("rubber", hex_to_rgb("#23272C"), hex_to_rgb("#23272C"), 0.72),      # Dark grey non-slip sole
        "bag": ("canvas", hex_to_rgb("#E5EBEE"), hex_to_rgb("#DAE2E6"), 0.82),       # Utility apron main fabric
        "acc": ("canvas", hex_to_rgb("#195268"), hex_to_rgb("#134052"), 0.80),       # Deep teal pockets & ties
        "frame": ("metal_frame", hex_to_rgb("#E6A93A"), hex_to_rgb("#D2952A"), 0.22),# Gold name badge border
        "trim": ("canvas", hex_to_rgb("#F7F9FA"), hex_to_rgb("#EEF2F4"), 0.62),      # White badge face
    }
    o_alb, o_nrm, o_rgh = build_staff_outfit_atlas(sid, tile_specs, seed=307)
    o_nodes = pc.find_material_images(mat_outfit)
    pc.replace_material_image(o_nodes["alb"], o_alb)
    pc.replace_material_image(o_nodes["nrm"], o_nrm)
    pc.replace_material_image(o_nodes["rgh"], o_rgh)

    bvh_body = build_torso_bvh(mesh_obj, out_idx, tile_filter=("top", "inner", "bottom"), x_clip=0.195)
    _, kd_body, bm_orig_idx = pc.build_garment_bvh_and_kdtree(mesh_obj, out_idx, tile_filter=("top", "inner", "bottom"))

    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    uv_lay = bm.loops.layers.uv[0]

    # 1. Housekeeping utility apron (z=0.72..1.31, smooth front envelope bridges lapels/chest!)
    def _apron_xh(tz):
        # z=0.72 -> tz=0, waist z=1.02 -> tz=0.51, chest bib z=1.31 -> tz=1.0
        if tz < 0.51:
            return 0.172 - 0.012 * tz
        u = (tz - 0.51) / 0.49
        return 0.166 - 0.068 * (u ** 1.15)

    apron_faces = add_projected_patch(
        bm, uv_lay, bvh_body, out_idx, 0.72, 1.31,
        lambda tz: -_apron_xh(tz), lambda tz: _apron_xh(tz),
        nx=8, nz=7, offset=0.018, thick=0.005, tile_key="bag", side="front", uv_scale=2.5,
        smooth_front=True,
    )
    bvh_apron = build_faces_bvh(bm, apron_faces)

    # 2. Deep teal apron top bib trim & bottom hem accent (projected onto apron BVH -> zero clipping!)
    add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.0, 1.292, 1.310, 0.097,
                       nx=5, nz=1, offset=0.004, thick=0.004, tile_key="acc", side="front")
    add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.0, 0.720, 0.740, 0.171,
                       nx=5, nz=1, offset=0.004, thick=0.004, tile_key="acc", side="front")

    # 3. Two front utility pockets with crisp gold top welts (projected onto apron BVH!)
    for side in (-1.0, 1.0):
        px = side * 0.066
        add_projected_rect(bm, uv_lay, bvh_apron, out_idx, px, 0.855, 0.985, 0.054,
                           nx=3, nz=2, offset=0.004, thick=0.005, tile_key="acc", side="front")
        add_projected_rect(bm, uv_lay, bvh_apron, out_idx, px, 0.974, 0.989, 0.055,
                           nx=2, nz=1, offset=0.009, thick=0.004, tile_key="frame", side="front")

    # 4. Gold name badge on left chest (+X in Blender, projected onto apron BVH!)
    add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.044, 1.205, 1.237, 0.030,
                       nx=1, nz=1, offset=0.004, thick=0.004, tile_key="frame", side="front")
    add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.044, 1.210, 1.232, 0.025,
                       nx=1, nz=1, offset=0.008, thick=0.003, tile_key="trim", side="front")

    # 5. Deep teal neck loop strap anchored cleanly behind top corners of bib!
    p_nl, _ = _proj_front(bvh_apron, -0.088, 1.300, extra=0.000)
    p_nr, _ = _proj_front(bvh_apron, 0.088, 1.300, extra=0.000)
    neck_wps = [
        (p_nl.x, p_nl.y + 0.022, p_nl.z - 0.004),
        (-0.084, -0.032, 1.418),
        (0.0, 0.075, 1.425),
        (0.084, -0.032, 1.418),
        (p_nr.x, p_nr.y + 0.022, p_nr.z - 0.004),
    ]
    mc.add_bm_projected_ribbon_strap(
        bm, neck_wps, bvh_body, "acc",
        half_width=0.011, thickness=0.005, offset=0.011, samples=11,
    )
    waist_wps = [
        (-0.160, -0.095, 1.015),
        (-0.172, 0.030, 1.012),
        (0.0, 0.145, 1.010),
        (0.172, 0.030, 1.012),
        (0.160, -0.095, 1.015),
    ]
    mc.add_bm_projected_ribbon_strap(
        bm, waist_wps, bvh_body, "acc",
        half_width=0.013, thickness=0.005, offset=0.011, samples=12,
    )

    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = out_idx
            f.smooth = True
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    new_v_indices = [v.index for v in bm.verts if v not in prev_verts]
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    pc.copy_vertex_weights_from_garment(mesh_obj, new_v_indices, kd_body, bm_orig_idx)
    n_wraps = pc.fix_outfit_uv_wraps(mesh_obj, out_idx)
    ground_and_scale(arm, mesh_obj, 1.72)

    out_path = os.path.join(CHAR_DIR, f"{sid}.glb")
    pc.cleanup_scene_and_export(arm, out_path)
    return _collect_summary(sid, out_path, arm, mesh_obj, n_wraps)


def build_guard():
    sid = "staff_guard"
    print(f"\n--- Building {sid}.glb ---")
    arm, mesh_obj, out_idx, mat_body, mat_outfit = load_base_character(
        "customer_02_marcus.glb", sid, "male"
    )
    removed = remove_outfit_tiles(mesh_obj, out_idx, {"bag", "inner", "trim"})
    print(f"  Removed {removed} backpack/drawstring/pocket faces from Marcus base")

    tile_specs = {
        "top": ("woven_cotton", hex_to_rgb("#1B2A4A"), hex_to_rgb("#142038")),       # Deep navy security shirt
        "bottom": ("corduroy_chino", hex_to_rgb("#141518"), hex_to_rgb("#0F1013")),  # Black slacks
        "inner": ("woven_cotton", hex_to_rgb("#0F1218"), hex_to_rgb("#0A0C10"), 0.66),# Dark tie & epaulettes
        "shoe": ("leather", hex_to_rgb("#131416"), hex_to_rgb("#0D0E10"), 0.34),     # Black patrol boots
        "sole": ("rubber", hex_to_rgb("#0B0B0D"), hex_to_rgb("#0B0B0D"), 0.70),      # Black lug sole
        "bag": ("metal_frame", hex_to_rgb("#E6A93A"), hex_to_rgb("#D4962A"), 0.20),  # Gold shield accent & buttons
        "acc": ("leather", hex_to_rgb("#121316"), hex_to_rgb("#0B0C0E"), 0.36),      # Black leather duty belt & pouch
        "frame": ("metal_frame", hex_to_rgb("#C4CED8"), hex_to_rgb("#AEB9C4"), 0.20),# Silver shield badge & buckle
        "trim": ("woven_cotton", hex_to_rgb("#16233E"), hex_to_rgb("#101A2F")),      # Shirt button placket & collar
    }
    o_alb, o_nrm, o_rgh = build_staff_outfit_atlas(sid, tile_specs, seed=419)
    o_nodes = pc.find_material_images(mat_outfit)
    pc.replace_material_image(o_nodes["alb"], o_alb)
    pc.replace_material_image(o_nodes["nrm"], o_nrm)
    pc.replace_material_image(o_nodes["rgh"], o_rgh)

    bvh_torso = build_torso_bvh(mesh_obj, out_idx, tile_filter=("top", "bottom"), x_clip=0.215)
    _, kd_garment, bm_orig_idx = pc.build_garment_bvh_and_kdtree(mesh_obj, out_idx, tile_filter=("top", "bottom"))

    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    uv_lay = bm.loops.layers.uv[0]

    # 1. Subtle center shirt placket (z=1.03..1.48)
    add_projected_rect(bm, uv_lay, bvh_torso, out_idx, 0.0, 1.035, 1.480, 0.020,
                       nx=1, nz=4, offset=0.007, thick=0.004, tile_key="trim", side="front")

    # 1b. Crisp deep-navy shirt collar tabs bridging crewneck opening to tie knot
    for side in (-1.0, 1.0):
        add_projected_patch(
            bm, uv_lay, bvh_torso, out_idx, 1.458, 1.504,
            lambda tz, s=side: (0.012 if s > 0 else -0.078 + 0.008 * tz),
            lambda tz, s=side: (0.078 - 0.008 * tz if s > 0 else -0.012),
            nx=2, nz=2, offset=0.007, thick=0.005, tile_key="top", side="front", uv_scale=2.6,
            smooth_front=True,
        )

    # 2. Dark tie: tapered blade + raised knot tucked right into the collar
    def _tie_hw(tz):
        # z=1.10 (tip) -> tz=0, z=1.468 (under knot) -> tz=1
        if tz < 0.10:
            return 0.002 + 0.030 * (tz / 0.10)
        return 0.032 - 0.015 * ((tz - 0.10) / 0.90)

    add_projected_patch(
        bm, uv_lay, bvh_torso, out_idx, 1.10, 1.468,
        lambda tz: -_tie_hw(tz), lambda tz: _tie_hw(tz),
        nx=2, nz=6, offset=0.013, thick=0.006, tile_key="inner", side="front", uv_scale=3.0,
    )
    add_projected_patch(
        bm, uv_lay, bvh_torso, out_idx, 1.464, 1.500,
        lambda tz: -0.015 - 0.007 * tz, lambda tz: 0.015 + 0.007 * tz,
        nx=2, nz=2, offset=0.016, thick=0.007, tile_key="inner", side="front", uv_scale=3.0,
    )

    # 3. Shoulder epaulettes with gold collar buttons
    for side in (-1.0, 1.0):
        add_shoulder_epaulette(bm, uv_lay, bvh_torso, out_idx, side,
                               tile_key="inner", btn_tile="bag", offset=0.007, thick=0.006)

    # 4. Silver/gold security shield badge on left chest (+X in Blender)
    add_shield_badge(bm, uv_lay, bvh_torso, out_idx, cx=0.088, cz=1.320,
                     scale=1.18, outer_tile="frame", inner_tile="bag", offset=0.013)

    # 5. Black leather duty belt (360° wrap) + crisp silver front buckle projected onto belt!
    belt_faces = add_wrap_band(
        bm, uv_lay, bvh_torso, out_idx, 0.980, 1.036,
        n_seg=22, n_z=1, offset=0.008, thick=0.009, center_y=0.015,
        tile_key="acc", uv_scale=3.0,
    )
    bvh_belt = build_faces_bvh(bm, belt_faces)
    add_projected_rect(bm, uv_lay, bvh_belt, out_idx, 0.0, 0.977, 1.039, 0.030,
                       nx=1, nz=1, offset=0.003, thick=0.005, tile_key="frame", side="front")
    add_projected_rect(bm, uv_lay, bvh_belt, out_idx, 0.0, 0.987, 1.029, 0.017,
                       nx=1, nz=1, offset=0.007, thick=0.003, tile_key="acc", side="front")

    # 6. Duty belt side pouches (right hip main utility pouch + left hip compact radio pouch)
    add_duty_pouch(bm, uv_lay, bvh_torso, out_idx, side_sign=-1.0,
                   z_lo=0.945, z_hi=1.055, half_y=0.042, depth=0.036,
                   tile_key="acc", btn_tile="frame", center_y=0.015, angle_deg=-8.0)
    add_duty_pouch(bm, uv_lay, bvh_torso, out_idx, side_sign=1.0,
                   z_lo=0.955, z_hi=1.045, half_y=0.030, depth=0.028,
                   tile_key="acc", btn_tile="frame", center_y=0.015, angle_deg=12.0)

    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = out_idx
            f.smooth = True
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    new_v_indices = [v.index for v in bm.verts if v not in prev_verts]
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    pc.copy_vertex_weights_from_garment(mesh_obj, new_v_indices, kd_garment, bm_orig_idx)
    n_wraps = pc.fix_outfit_uv_wraps(mesh_obj, out_idx)
    ground_and_scale(arm, mesh_obj, 1.79)

    out_path = os.path.join(CHAR_DIR, f"{sid}.glb")
    pc.cleanup_scene_and_export(arm, out_path)
    return _collect_summary(sid, out_path, arm, mesh_obj, n_wraps)


def _collect_summary(sid, out_path, arm, mesh_obj, n_wraps):
    mesh_obj.data.calc_loop_triangles()
    tris = len(mesh_obj.data.loop_triangles)
    zs = [v.co.z for v in mesh_obj.data.vertices]
    h = max(zs) - min(zs)
    bones = len(arm.data.bones)
    mats = len(mesh_obj.data.materials)
    anims = sorted(t.name for t in arm.animation_data.nla_tracks) if arm.animation_data else []
    sz = os.path.getsize(out_path)
    print(
        f"  Exported {sid}.glb ({sz / 1024 / 1024:.2f} MB) | "
        f"h={h:.3f}m | tris={tris} | bones={bones} | mats={mats} | "
        f"anims={anims} | fixed_uv_wraps={n_wraps}"
    )
    if tris > 15000:
        raise RuntimeError(f"{sid}.glb exceeded 15,000 tris budget: {tris}")
    if not (1.663 <= h <= 1.838):
        raise RuntimeError(f"{sid}.glb height out of 1.75m +/- 5% range: {h:.3f}m")
    if bones != 65:
        raise RuntimeError(f"{sid}.glb expected 65 bones, got {bones}")
    return {
        "file": f"{sid}.glb",
        "height_m": round(h, 3),
        "tris": tris,
        "bones": bones,
        "mats": mats,
        "anims": anims,
        "size_mb": round(sz / 1024 / 1024, 2),
        "size_bytes": sz,
    }


def update_manifest():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as fh:
        manifest = json.load(fh)

    manifest["staff"] = {
        "cashier": "res://assets/characters/cashier.glb",
        "stocker": "res://assets/characters/staff_stocker.glb",
        "cleaner": "res://assets/characters/staff_cleaner.glb",
        "guard": "res://assets/characters/staff_guard.glb",
    }
    genders = manifest.setdefault("genders", {})
    genders["res://assets/characters/staff_stocker.glb"] = "male"
    genders["res://assets/characters/staff_cleaner.glb"] = "female"
    genders["res://assets/characters/staff_guard.glb"] = "male"

    with open(MANIFEST_PATH, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    print(f"\nUpdated {os.path.relpath(MANIFEST_PATH, REPO_ROOT)}")


def main():
    results = [
        build_stocker(),
        build_cleaner(),
        build_guard(),
    ]
    update_manifest()
    print("\n=== Staff Build Summary ===")
    for r in results:
        print(
            f"  {r['file']:20s} | h={r['height_m']:.3f}m | tris={r['tris']:5d} | "
            f"mats={r['mats']} | bones={r['bones']} | anims={r['anims']} | "
            f"{r['size_mb']:.2f} MB ({r['size_bytes']} B)"
        )


if __name__ == "__main__":
    main()
