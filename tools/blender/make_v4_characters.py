#!/usr/bin/env python3
"""Generate 20 NEW visually distinct Fresh Aisle V4 shopper character GLBs
(customer_13_* .. customer_32_*, 32 shoppers total) and update
assets/characters/manifest.json with the new models, genders, heights, and groups.

Groups generated:
  - 4 Children (1.24–1.34 m) with ALL action location F-curves scaled by rig scale
    factor so pelvis/root height matches the child rig and feet stay planted at y=0.
  - 4 Elderly (1.66–1.74 m)
  - 5 Uniforms / Professions (1.68–1.82 m) with BVH-projected aprons, vests, stripes,
    double-breasted chef buttons, and ID badges.
  - 7 Diverse Everyday Adults (1.66–1.83 m)

Texture budgets (lean GLBs ~0.8–1.4 MB each):
  - body_alb: 512x512 sRGB (skin/hair/eye recolored from base GLB)
  - body_{female,male}_{nrm,rgh}: loaded from assets/characters/shared/ with exact
    shared image names so optimize_glb.py externalizes them cleanly.
  - out_alb: 512x512 sRGB
  - out_nrm: 256x256 Non-Color
  - out_rgh: 256x256 Non-Color

Run headless (Blender 5.3):
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
      tools/blender/make_v4_characters.py
"""

import json
import math
import os
import struct
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
CHAR_DIR = os.path.join(REPO_ROOT, "assets", "characters")
SHARED_DIR = os.path.join(CHAR_DIR, "shared")
MANIFEST_PATH = os.path.join(CHAR_DIR, "manifest.json")

if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import make_characters as mc
import patch_characters as pc
import make_staff as ms

BASE_SPECS_BY_ID = {c["id"]: c for c in mc.CHARACTERS}

# ---------------------------------------------------------------------------
# Color & Image Helpers
# ---------------------------------------------------------------------------
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def dk(rgb, f=0.80):
    return tuple(max(0.0, min(1.0, c * f)) for c in rgb)


def load_shared_body_image(gender, kind):
    """Load exact shared PNG from assets/characters/shared/ with canonical name."""
    name = f"body_{gender}_{kind}"
    existing = bpy.data.images.get(name)
    if existing is not None:
        existing.name = f"{name}_old"
    path = os.path.join(SHARED_DIR, f"{name}.png")
    img = bpy.data.images.load(path, check_existing=False)
    img.name = name
    img.colorspace_settings.name = "Non-Color"
    img.pack()
    return img


def build_lean_outfit_atlas(cid, tile_specs, seed=500):
    """Build lean 512x512 sRGB albedo + 256x256 NRM + 256x256 RGH outfit atlas.
    UV coordinates are normalized so they match mc.OUTFIT_TILES exactly."""
    alb = np.ones((512, 512, 4), dtype=np.float32)
    hmap = np.full((256, 256), 0.5, dtype=np.float32)
    rgh = np.full((256, 256, 4), 0.80, dtype=np.float32)
    rgh[:, :, 3] = 1.0

    # Half of make_staff.build_staff_outfit_atlas pixel layout
    layout = {
        "top": (256, 0, 256),
        "bottom": (256, 256, 256),
        "inner": (128, 0, 128),
        "shoe": (128, 128, 128),
        "sole": (128, 256, 128),
        "bag": (128, 384, 128),
        "acc": (0, 0, 128),
        "frame": (0, 128, 128),
        "trim": (0, 384, 128),
    }

    for i, (key, (y0, x0, sz)) in enumerate(layout.items()):
        cfg = tile_specs[key]
        pat, c1, c2 = cfg[0], cfg[1], cfg[2]
        rgh_ovr = cfg[3] if len(cfg) > 3 else None
        a, hm, rg = mc.make_fabric_tile(sz, pat, c1, c2, seed + i * 17)
        if rgh_ovr is not None:
            rg = np.full_like(rg, rgh_ovr)
        alb[y0 : y0 + sz, x0 : x0 + sz] = a
        hy0, hx0, hsz = y0 // 2, x0 // 2, sz // 2
        hmap[hy0 : hy0 + hsz, hx0 : hx0 + hsz] = mc.resize_np_box(hm[:, :, None], hsz, hsz)[:, :, 0]
        r_rs = mc.resize_np_box(rg[:, :, None], hsz, hsz)[:, :, 0]
        for c in range(3):
            rgh[hy0 : hy0 + hsz, hx0 : hx0 + hsz, c] = r_rs

    nrm = mc.height_to_normal(hmap, strength=1.25)
    return (
        mc.np_to_blender_image(f"{cid}_out_alb", alb, "sRGB"),
        mc.np_to_blender_image(f"{cid}_out_nrm", nrm, "Non-Color"),
        mc.np_to_blender_image(f"{cid}_out_rgh", rgh, "Non-Color"),
    )


def build_recolored_body_alb_512(mat_body, base_id, cid, spec):
    """Downsample base body_alb to 512x512 and cleanly vary skin, hair, eyes, and
    optional elderly face creases using exact UV tile regions."""
    b_nodes = pc.find_material_images(mat_body)
    src_img = b_nodes["alb"].image
    arr_full = pc.get_image_np(src_img)
    arr = mc.resize_np_box(arr_full, 512, 512)
    base_spec = BASE_SPECS_BY_ID[base_id]
    seed = abs(hash(cid)) % 10000

    # 1. Skin region: [192:512, 0:320]
    skin = arr[192:512, 0:320].copy()
    skin_gamma = float(spec.get("skin_gamma", 1.0))
    skin_tint = np.array(spec.get("skin_tint", (1.0, 1.0, 1.0)), dtype=np.float32)
    rgb = np.clip(skin[:, :, :3], 1e-4, 1.0)
    if abs(skin_gamma - 1.0) > 1e-3:
        rgb = np.power(rgb, skin_gamma)
    rgb = np.clip(rgb * skin_tint[None, None, :], 0.0, 1.0)
    skin[:, :, :3] = rgb
    skin[:, :, 3] = 1.0
    if spec.get("age", 30) >= 55:
        skin = mc.apply_face_age_detail(skin, spec["age"])
    arr[192:512, 0:320] = skin

    # 2. Eye region: [320:448, 320:448]
    if spec.get("eye_style"):
        arr[320:448, 320:448] = mc.recolor_eye(arr[320:448, 320:448], spec["eye_style"])

    # 3. Hair regions: [0:192, 0:192] and [0:192, 192:384]
    if spec.get("hair_color") is not None:
        base_hcol = np.array(base_spec["hair_color"], dtype=np.float32)
        base_lum = max(0.06, float(0.299 * base_hcol[0] + 0.587 * base_hcol[1] + 0.114 * base_hcol[2]))
        sp = bool(spec.get("hair_salt_pepper", False))
        for x0, x1, soff in ((0, 192, 0), (192, 384, 17)):
            tile = arr[0:192, x0:x1]
            lum = 0.299 * tile[:, :, 0] + 0.587 * tile[:, :, 1] + 0.114 * tile[:, :, 2]
            norm_base = np.clip((lum / base_lum) * 0.62, 0.08, 0.98)
            h_rgba = np.ones_like(tile)
            h_rgba[:, :, 0] = norm_base
            h_rgba[:, :, 1] = norm_base
            h_rgba[:, :, 2] = norm_base
            arr[0:192, x0:x1] = mc.tint_hair_tex(h_rgba, spec["hair_color"], sp, seed + soff)

    new_alb = mc.np_to_blender_image(f"{cid}_body_alb", arr, "sRGB")
    pc.replace_material_image(b_nodes["alb"], new_alb)
    new_alb.name = f"{cid}_body_alb"


# ---------------------------------------------------------------------------
# Blender 5.3 Action F-Curve Scaling & Grounding
# ---------------------------------------------------------------------------
def iter_action_fcurves(action):
    """Yield every FCurve in an action, supporting Blender 5.x layered actions
    (action.layers -> strips -> channelbags -> fcurves) and legacy action.fcurves."""
    legacy = getattr(action, "fcurves", None)
    if legacy is not None and len(legacy) > 0:
        for fc in legacy:
            yield fc
        return
    layers = getattr(action, "layers", None)
    if layers is not None:
        for layer in layers:
            for strip in getattr(layer, "strips", []):
                for cb in getattr(strip, "channelbags", []):
                    for fc in cb.fcurves:
                        yield fc


def scale_all_action_locations(scale_factor):
    """Scale ALL .location F-curve keyframe values and handles across ALL actions
    so scaled rigs (especially children!) keep pelvis/root height planted at y=0."""
    n_actions = 0
    n_fcurves = 0
    n_keys = 0
    for action in bpy.data.actions:
        n_actions += 1
        for fc in iter_action_fcurves(action):
            dp = fc.data_path
            if dp == "location" or dp.endswith(".location"):
                n_fcurves += 1
                for kp in fc.keyframe_points:
                    kp.co.y *= scale_factor
                    kp.handle_left.y *= scale_factor
                    kp.handle_right.y *= scale_factor
                    n_keys += 1
                fc.update()
    return n_actions, n_fcurves, n_keys


def ground_and_scale_with_anims(arm, mesh_obj, target_h, scale_anims=True):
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

    # Exact post-apply Z grounding so minY == 0.000
    zs2 = [v.co.z for v in mesh_obj.data.vertices]
    if abs(min(zs2)) > 1e-5:
        dz = min(zs2)
        for v in mesh_obj.data.vertices:
            v.co.z -= dz
        mesh_obj.data.update()

    anim_info = (0, 0, 0)
    if scale_anims and abs(sc - 1.0) > 1e-4:
        anim_info = scale_all_action_locations(sc)
    return sc, anim_info


# ---------------------------------------------------------------------------
# Custom Modular Garment / Accessory Builders
# ---------------------------------------------------------------------------
def remove_outfit_tiles_conditional(mesh_obj, out_idx, tiles, z_min=None, z_max=None):
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    uv_lay = bm.loops.layers.uv[0]
    to_del = []
    for f in bm.faces:
        if f.material_index != out_idx:
            continue
        cu = sum(l[uv_lay].uv.x for l in f.loops) / len(f.loops)
        cv = sum(l[uv_lay].uv.y for l in f.loops) / len(f.loops)
        tile = pc.classify_outfit_tile(cu, cv)
        if tile not in tiles:
            continue
        cz = f.calc_center_median().z
        if z_min is not None and cz < z_min:
            continue
        if z_max is not None and cz > z_max:
            continue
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


def add_glasses_to_head(mesh_obj, out_idx, tile_key="frame"):
    """Build slim eyeglasses seated cleanly in front of the eyes and weighted 100% to `head`."""
    # Find eye height from mesh vertices or fallback relative to head top
    z_max = max(v.co.z for v in mesh_obj.data.vertices)
    # Eyes sit roughly ~0.115 m below crown on 1.67 m adult base
    eye_z = z_max - 0.116
    # Measure foremost face surface at bridge
    front_ys = [
        v.co.y for v in mesh_obj.data.vertices
        if abs(v.co.z - eye_z) < 0.025 and abs(v.co.x) < 0.055 and v.co.y < -0.02
    ]
    y_front = (min(front_ys) if front_ys else -0.095) - 0.011
    y_ear = 0.015

    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    uv_lay = bm.loops.layers.uv[0]

    # Left & right slim rounded-rectangular rims
    lens_cx = 0.031
    rx, rz = 0.022, 0.015
    thick = 0.004
    segs = 14
    for side in (-1.0, 1.0):
        cx = side * lens_cx
        pts = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            # slightly squared oval
            ca, sa = math.cos(a), math.sin(a)
            px = cx + math.copysign(abs(ca) ** 0.85, ca) * rx
            pz = eye_z + math.copysign(abs(sa) ** 0.85, sa) * rz
            pts.append(Vector((px, y_front, pz)))
        for i in range(segs):
            p0 = pts[i]
            p1 = pts[(i + 1) % segs]
            mid = (p0 + p1) * 0.5
            seg_len = (p1 - p0).length
            ang_y = math.atan2(p1.z - p0.z, p1.x - p0.x)
            mc.add_bm_box(bm, (mid.x, mid.y, mid.z), (seg_len + 0.002, thick, thick),
                          tile_key, bevel=0.0, rot_euler=(0.0, -ang_y, 0.0))
        # Temple arm back to ear
        tx = cx + side * (rx + 0.003)
        t_len = y_ear - y_front
        mc.add_bm_box(bm, (tx, y_front + t_len * 0.5, eye_z + 0.005), (thick, t_len, thick),
                      tile_key, bevel=0.0)
        # End-piece connector from rim to temple
        mc.add_bm_box(bm, (cx + side * rx, y_front, eye_z + 0.004), (0.010, thick, thick),
                      tile_key, bevel=0.0)

    # Nose bridge
    mc.add_bm_box(bm, (0.0, y_front - 0.002, eye_z + 0.004), (0.020, thick, thick),
                  tile_key, bevel=0.0)

    new_fs = [f for f in bm.faces if f not in prev_faces]
    bmesh.ops.recalc_face_normals(bm, faces=new_fs)
    for f in new_fs:
        f.material_index = out_idx
        f.smooth = True
        coords = [(lp.vert.co.x * 4.0, lp.vert.co.z * 4.0) for lp in f.loops]
        mc._assign_face_uv_in_tile(uv_lay, f, coords, tile_key)

    bm.verts.index_update()
    new_v_indices = [v.index for v in bm.verts if v not in prev_verts]
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    vg_head = mesh_obj.vertex_groups.get("Head") or mesh_obj.vertex_groups.get("head")
    if vg_head is None:
        raise RuntimeError("Could not find 'Head' vertex group on character mesh")
    if new_v_indices:
        vg_head.add(new_v_indices, 1.0, "REPLACE")


def add_kid_backpack(mesh_obj, out_idx, is_male=True):
    """Build a compact rounded backpack seated flush on the back + BVH-projected straps."""
    bvh_clean, kd_cur, bm_orig_idx_cur = pc.build_garment_bvh_and_kdtree(mesh_obj, out_idx, tile_filter=("top", "inner"))
    bm_t = bmesh.new()
    bm_t.from_mesh(mesh_obj.data)
    uv_t = bm_t.loops.layers.uv[0]
    del_t = []
    for f in bm_t.faces:
        if f.material_index != out_idx:
            del_t.append(f); continue
        cu = sum(l[uv_t].uv.x for l in f.loops) / len(f.loops)
        cv = sum(l[uv_t].uv.y for l in f.loops) / len(f.loops)
        if pc.classify_outfit_tile(cu, cv) not in ("top", "inner"):
            del_t.append(f); continue
        if abs(f.calc_center_median().x) > (0.175 if is_male else 0.155):
            del_t.append(f)
    if del_t:
        bmesh.ops.delete(bm_t, geom=del_t, context="FACES")
    bvh_torso = ms.BVHTree.FromBMesh(bm_t)
    bm_t.free()

    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    uv_lay = bm.loops.layers.uv[0]

    sc = 0.88
    w_bp, d_bp, h_bp = 0.25 * sc, 0.115 * sc, 0.32 * sc
    bz = 1.24 if is_male else 1.20
    y_back = pc.measure_back_y(mesh_obj, out_idx, bz, half_w=0.10, half_h=0.12)
    by = y_back + 0.5 * d_bp - 0.018
    mc.add_bm_box(bm, (0.0, by, bz), (w_bp, d_bp, h_bp), "bag", bevel=0.026)
    mc.add_bm_box(bm, (0.0, by + 0.5 * d_bp + 0.010 * sc, bz - 0.05 * sc),
                  (0.18 * sc, 0.032 * sc, 0.13 * sc), "acc", bevel=0.010)
    sx_off = 0.095 if is_male else 0.088
    for side in (-1.0, 1.0):
        wps = [
            (side * sx_off * 0.85, y_back + 0.025, bz + 0.13 * sc),
            (side * sx_off * 0.95, 0.05, bz + 0.205),
            (side * (sx_off + 0.008), -0.14, bz + 0.11),
            (side * (sx_off + 0.018), -0.13, bz - 0.04),
            (side * (sx_off + 0.018), 0.05, bz - 0.11 * sc),
            (side * sx_off * 0.90, y_back + 0.025, bz - 0.11 * sc),
        ]
        mc.add_bm_projected_ribbon_strap(
            bm, wps, bvh_torso, "acc",
            half_width=0.015, thickness=0.007, offset=0.013, samples=26,
        )

    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = out_idx
            f.smooth = True
    bm.verts.index_update()
    new_v_indices = [v.index for v in bm.verts if v not in prev_verts]
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()
    pc.copy_vertex_weights_from_garment(mesh_obj, new_v_indices, kd_cur, bm_orig_idx_cur)


def add_uniform_detail(mesh_obj, out_idx, mode):
    """Add BVH-projected professional uniform details on the unscaled base rig."""
    bvh_torso = ms.build_torso_bvh(mesh_obj, out_idx, tile_filter=("top", "inner", "bottom"), x_clip=0.205)
    _, kd_garment, bm_orig_idx = pc.build_garment_bvh_and_kdtree(mesh_obj, out_idx, tile_filter=("top", "inner", "bottom"))

    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    uv_lay = bm.loops.layers.uv[0]

    if mode == "nurse":
        # Chest ID badge + thin lanyard cord on Sofia base (female 1.71 m)
        ms.add_projected_rect(bm, uv_lay, bvh_torso, out_idx, 0.068, 1.255, 1.318, 0.024,
                              nx=1, nz=1, offset=0.012, thick=0.004, tile_key="trim", side="front", smooth_front=True)
        ms.add_projected_rect(bm, uv_lay, bvh_torso, out_idx, 0.068, 1.261, 1.312, 0.019,
                              nx=1, nz=1, offset=0.016, thick=0.003, tile_key="bag", side="front", smooth_front=True)
        ms.add_projected_rect(bm, uv_lay, bvh_torso, out_idx, 0.068, 1.298, 1.310, 0.016,
                              nx=1, nz=1, offset=0.019, thick=0.002, tile_key="acc", side="front", smooth_front=True)
        # Badge clip / lanyard strip up toward shoulder
        ms.add_projected_rect(bm, uv_lay, bvh_torso, out_idx, 0.068, 1.318, 1.430, 0.006,
                              nx=1, nz=2, offset=0.012, thick=0.003, tile_key="acc", side="front", smooth_front=True)
        # Left chest scrub pocket outline
        ms.add_projected_rect(bm, uv_lay, bvh_torso, out_idx, 0.072, 1.165, 1.235, 0.042,
                              nx=2, nz=2, offset=0.007, thick=0.004, tile_key="inner", side="front", smooth_front=True)

    elif mode == "courier":
        # Royal-blue polo with crisp orange chest/shoulder trim & silver reflective stripe (Marcus base 1.82 m)
        # Horizontal orange band around torso
        band_faces = ms.add_wrap_band(
            bm, uv_lay, bvh_torso, out_idx, 1.215, 1.285,
            n_seg=22, n_z=1, offset=0.008, thick=0.005, center_y=0.015,
            tile_key="acc", uv_scale=2.8,
        )
        bvh_band = ms.build_faces_bvh(bm, band_faces)
        # Silver reflective stripe centered inside orange band
        ms.add_wrap_band(
            bm, uv_lay, bvh_band, out_idx, 1.235, 1.265,
            n_seg=22, n_z=1, offset=0.003, thick=0.004, center_y=0.015,
            tile_key="frame", uv_scale=3.0,
        )
        # Orange lower chest trim stripes on front & back
        ms.add_wrap_band(
            bm, uv_lay, bvh_torso, out_idx, 1.070, 1.095,
            n_seg=22, n_z=1, offset=0.007, thick=0.004, center_y=0.015,
            tile_key="acc", uv_scale=3.0,
        )
        # Courier name/logo patch on left chest
        ms.add_projected_rect(bm, uv_lay, bvh_torso, out_idx, 0.078, 1.320, 1.352, 0.030,
                              nx=1, nz=1, offset=0.010, thick=0.004, tile_key="acc", side="front")
        ms.add_projected_rect(bm, uv_lay, bvh_torso, out_idx, 0.078, 1.325, 1.347, 0.025,
                              nx=1, nz=1, offset=0.014, thick=0.003, tile_key="bag", side="front")

    elif mode == "chef":
        # Double-breasted chef jacket front panel + 2x4 dark buttons + mandarin collar (David base 1.80 m)
        panel_faces = ms.add_projected_patch(
            bm, uv_lay, bvh_torso, out_idx, 1.00, 1.46,
            lambda tz: -0.092, lambda tz: 0.092,
            nx=4, nz=4, offset=0.010, thick=0.005, tile_key="top", side="front", uv_scale=2.5,
            smooth_front=True,
        )
        bvh_panel = ms.build_faces_bvh(bm, panel_faces)
        # Subtle overlap seam edge along the right side of double-breasted flap
        ms.add_projected_rect(bm, uv_lay, bvh_panel, out_idx, 0.078, 1.005, 1.455, 0.005,
                              nx=1, nz=3, offset=0.003, thick=0.003, tile_key="inner", side="front")
        # 2 columns x 4 rows of crisp dark chef buttons
        for bx in (-0.048, 0.048):
            for bz in (1.12, 1.21, 1.30, 1.39):
                ms.add_projected_rect(bm, uv_lay, bvh_panel, out_idx, bx, bz - 0.010, bz + 0.010, 0.010,
                                      nx=1, nz=1, offset=0.004, thick=0.006, tile_key="acc", side="front")
        # Crisp mandarin collar trim
        ms.add_wrap_band(bm, uv_lay, bvh_torso, out_idx, 1.455, 1.495,
                         n_seg=18, n_z=1, offset=0.008, thick=0.007, center_y=0.022,
                         tile_key="top", uv_scale=2.8)

    elif mode == "barista":
        # Espresso-brown cafe bistro apron over cream tee (Maya base 1.69 m)
        def _apron_xh(tz):
            if tz < 0.50:
                return 0.172 - 0.012 * tz
            u = (tz - 0.50) / 0.50
            return 0.166 - 0.068 * (u ** 1.15)

        apron_faces = ms.add_projected_patch(
            bm, uv_lay, bvh_torso, out_idx, 0.72, 1.30,
            lambda tz: -_apron_xh(tz), lambda tz: _apron_xh(tz),
            nx=8, nz=6, offset=0.018, thick=0.005, tile_key="bag", side="front", uv_scale=2.5,
            smooth_front=True,
        )
        bvh_apron = ms.build_faces_bvh(bm, apron_faces)
        # Cream trim band at top bib & bottom hem
        ms.add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.0, 1.284, 1.300, 0.097,
                              nx=4, nz=1, offset=0.004, thick=0.004, tile_key="trim", side="front")
        ms.add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.0, 0.720, 0.738, 0.171,
                              nx=4, nz=1, offset=0.004, thick=0.004, tile_key="trim", side="front")
        # Front espresso pocket with gold/cream welt
        ms.add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.0, 0.870, 0.990, 0.088,
                              nx=3, nz=2, offset=0.004, thick=0.005, tile_key="acc", side="front")
        ms.add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.0, 0.980, 0.994, 0.089,
                              nx=3, nz=1, offset=0.009, thick=0.003, tile_key="frame", side="front")
        # Small barista badge on chest
        ms.add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.044, 1.198, 1.228, 0.028,
                              nx=1, nz=1, offset=0.004, thick=0.004, tile_key="frame", side="front")
        ms.add_projected_rect(bm, uv_lay, bvh_apron, out_idx, 0.044, 1.203, 1.223, 0.023,
                              nx=1, nz=1, offset=0.008, thick=0.003, tile_key="trim", side="front")
        # Neck loop & waist ties
        p_nl, _ = ms._proj_front(bvh_apron, -0.086, 1.292, extra=0.0)
        p_nr, _ = ms._proj_front(bvh_apron, 0.086, 1.292, extra=0.0)
        neck_wps = [
            (p_nl.x, p_nl.y + 0.022, p_nl.z - 0.004),
            (-0.084, -0.032, 1.415),
            (0.0, 0.075, 1.422),
            (0.084, -0.032, 1.415),
            (p_nr.x, p_nr.y + 0.022, p_nr.z - 0.004),
        ]
        mc.add_bm_projected_ribbon_strap(bm, neck_wps, bvh_torso, "acc",
                                         half_width=0.011, thickness=0.005, offset=0.011, samples=11)
        waist_wps = [
            (-0.160, -0.095, 1.015),
            (-0.172, 0.030, 1.012),
            (0.0, 0.145, 1.010),
            (0.172, 0.030, 1.012),
            (0.160, -0.095, 1.015),
        ]
        mc.add_bm_projected_ribbon_strap(bm, waist_wps, bvh_torso, "acc",
                                         half_width=0.013, thickness=0.005, offset=0.011, samples=12)

    elif mode == "builder":
        # Hi-vis neon-yellow construction vest w/ silver reflective bands (Viktor base 1.83 m)
        # Keep segment counts lean so Viktor + vest stays comfortably under 15,000 tris.
        vest_faces = []
        vest_faces.extend(ms.add_wrap_band(
            bm, uv_lay, bvh_torso, out_idx, 0.990, 1.290,
            n_seg=12, n_z=1, offset=0.012, thick=0.006, center_y=0.015,
            tile_key="inner", uv_scale=2.5,
        ))
        vest_faces.extend(ms.add_projected_patch(
            bm, uv_lay, bvh_torso, out_idx, 1.265, 1.480,
            lambda tz: 0.016 + 0.068 * (tz ** 1.05),
            lambda tz: 0.162 - 0.016 * tz,
            nx=2, nz=2, offset=0.012, thick=0.006, tile_key="inner", side="front", uv_scale=2.5,
            smooth_front=True,
        ))
        vest_faces.extend(ms.add_projected_patch(
            bm, uv_lay, bvh_torso, out_idx, 1.265, 1.480,
            lambda tz: -0.162 + 0.016 * tz,
            lambda tz: -0.016 - 0.068 * (tz ** 1.05),
            nx=2, nz=2, offset=0.012, thick=0.006, tile_key="inner", side="front", uv_scale=2.5,
            smooth_front=True,
        ))
        vest_faces.extend(ms.add_projected_patch(
            bm, uv_lay, bvh_torso, out_idx, 1.260, 1.470,
            lambda tz: -0.158 + 0.018 * tz,
            lambda tz: 0.158 - 0.018 * tz,
            nx=3, nz=2, offset=0.012, thick=0.006, tile_key="inner", side="back", uv_scale=2.5,
        ))
        pf_straps = set(bm.faces)
        for side in (-1.0, 1.0):
            wps = [
                (side * 0.118, -0.095, 1.462),
                (side * 0.118, -0.005, 1.528),
                (side * 0.118, 0.085, 1.522),
                (side * 0.118, 0.150, 1.450),
            ]
            mc.add_bm_projected_ribbon_strap(
                bm, wps, bvh_torso, "inner",
                half_width=0.025, thickness=0.006, offset=0.012, samples=6,
            )
        vest_faces.extend([f for f in bm.faces if f not in pf_straps])
        bvh_vest = ms.build_faces_bvh(bm, vest_faces)

        # Dark front zipper & bottom hem binding
        ms.add_projected_rect(bm, uv_lay, bvh_vest, out_idx, 0.0, 0.990, 1.290, 0.012,
                              nx=1, nz=1, offset=0.004, thick=0.004, tile_key="trim", side="front")
        ms.add_wrap_band(bm, uv_lay, bvh_vest, out_idx, 0.986, 1.002,
                         n_seg=12, n_z=1, offset=0.003, thick=0.004, center_y=0.015,
                         tile_key="trim", uv_scale=3.0)
        # Double silver reflective horizontal bands
        ms.add_wrap_band(bm, uv_lay, bvh_vest, out_idx, 1.062, 1.098,
                         n_seg=12, n_z=1, offset=0.003, thick=0.004, center_y=0.015,
                         tile_key="frame", uv_scale=3.0)
        ms.add_wrap_band(bm, uv_lay, bvh_vest, out_idx, 1.186, 1.222,
                         n_seg=12, n_z=1, offset=0.003, thick=0.004, center_y=0.015,
                         tile_key="frame", uv_scale=3.0)
        for side in (-1.0, 1.0):
            ms.add_projected_rect(bm, uv_lay, bvh_vest, out_idx, side * 0.124, 1.220, 1.456, 0.016,
                                  nx=1, nz=1, offset=0.003, thick=0.004, tile_key="frame", side="front")
            ms.add_projected_rect(bm, uv_lay, bvh_vest, out_idx, side * 0.106, 1.220, 1.452, 0.017,
                                  nx=1, nz=1, offset=0.003, thick=0.004, tile_key="frame", side="back")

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


# ---------------------------------------------------------------------------
# 20 Distinct V4 Shopper Specifications
# ---------------------------------------------------------------------------
def _tiles(top, bottom, inner=None, shoe=None, sole=None, bag=None, acc=None, frame=None, trim=None):
    return {
        "top": top,
        "bottom": bottom,
        "inner": inner or ("woven_cotton", hx("#F0ECE2"), hx("#E2DDD0")),
        "shoe": shoe or ("canvas", hx("#ECECE8"), hx("#DCDCD6"), 0.78),
        "sole": sole or ("rubber", hx("#26282C"), hx("#202226"), 0.72),
        "bag": bag or ("canvas", hx("#D8CEB8"), hx("#C8BDA6"), 0.84),
        "acc": acc or ("leather", hx("#3A2A20"), hx("#2C1F17"), 0.42),
        "frame": frame or ("metal_frame", hx("#C8CFD6"), hx("#B0B8C0"), 0.22),
        "trim": trim or ("woven_cotton", dk(top[1], 0.82), dk(top[1], 0.70)),
    }


SHOPPERS = [
    # --- 4 CHILDREN (1.24–1.34 m) ---
    {
        "id": "customer_13_leo_child",
        "group": "children",
        "base": "customer_06_kenji",
        "gender": "male",
        "height": 1.28,
        "age": 9,
        "skin_gamma": 1.04,
        "skin_tint": (1.03, 0.96, 0.88),
        "hair_color": (0.28, 0.17, 0.09),
        "eye_style": "hazel_green",
        "add_backpack": True,
        "tiles": _tiles(
            top=("breton_stripe", hx("#2A68C8"), hx("#F2F4F8")),
            bottom=("denim", hx("#3A5B8C"), hx("#4C70A2")),
            shoe=("canvas", hx("#D43B32"), hx("#B82D25"), 0.78),
            sole=("rubber", hx("#F2F2EE"), hx("#E6E6E0"), 0.72),
            bag=("canvas", hx("#F2C230"), hx("#DAA91E"), 0.78),
            acc=("canvas", hx("#1D7A72"), hx("#165E58"), 0.78),
        ),
    },
    {
        "id": "customer_14_mia_child",
        "group": "children",
        "base": "customer_03_elena",
        "gender": "female",
        "height": 1.24,
        "age": 8,
        "skin_gamma": 1.00,
        "skin_tint": (1.03, 0.96, 0.91),
        "hair_color": (0.19, 0.11, 0.06),
        "eye_style": "dark_brown",
        "remove_tiles": {"acc"},
        "tiles": _tiles(
            top=("heather_fleece", hx("#EFC432"), hx("#D9AE1E")),
            inner=("woven_cotton", hx("#F8F6F0"), hx("#ECEAE2")),
            bottom=("denim", hx("#345484"), hx("#48699A")),
            shoe=("canvas", hx("#F08CA0"), hx("#DE7488"), 0.76),
            sole=("rubber", hx("#F2F2EE"), hx("#E8E8E4"), 0.72),
        ),
    },
    {
        "id": "customer_15_sam_child",
        "group": "children",
        "base": "customer_02_marcus",
        "gender": "male",
        "height": 1.34,
        "age": 10,
        "skin_gamma": 0.92,
        "skin_tint": (1.04, 0.95, 0.88),
        "hair_color": (0.06, 0.05, 0.05),
        "eye_style": "dark_brown",
        "remove_tiles": {"bag"},
        "tiles": _tiles(
            top=("heather_fleece", hx("#C8302E"), hx("#A82220")),
            inner=("woven_cotton", hx("#F2F2F0"), hx("#E0E0DC")),
            bottom=("corduroy_chino", hx("#2A2E36"), hx("#20242B")),
            shoe=("canvas", hx("#ECEEE8"), hx("#D8DBD4"), 0.76),
            sole=("rubber", hx("#26282C"), hx("#1D1F22"), 0.72),
            trim=("woven_cotton", hx("#962220"), hx("#7C1B19")),
        ),
    },
    {
        "id": "customer_16_zara_child",
        "group": "children",
        "base": "customer_01_maya",
        "gender": "female",
        "height": 1.30,
        "age": 9,
        "skin_gamma": 1.08,
        "skin_tint": (1.02, 0.93, 0.85),
        "hair_color": (0.09, 0.06, 0.05),
        "eye_style": "warm_amber",
        "tiles": _tiles(
            top=("cable_knit", hx("#9B7BC8"), hx("#8263B0")),
            inner=("woven_cotton", hx("#F7F3EA"), hx("#EBE5D8")),
            bottom=("denim", hx("#22345C"), hx("#324774")),
            shoe=("canvas", hx("#F0EFF2"), hx("#DEDCE4"), 0.78),
            sole=("rubber", hx("#9B7BC8"), hx("#8263B0"), 0.72),
            bag=("canvas", hx("#70B8A8"), hx("#5CA090"), 0.82),
        ),
    },

    # --- 4 ELDERLY (1.66–1.74 m) ---
    {
        "id": "customer_17_evelyn_elderly",
        "group": "elderly",
        "base": "customer_03_elena",
        "gender": "female",
        "height": 1.66,
        "age": 74,
        "skin_gamma": 1.02,
        "skin_tint": (1.01, 0.96, 0.93),
        "hair_color": (0.80, 0.81, 0.84),
        "hair_salt_pepper": False,
        "eye_style": "grey_blue",
        "remove_tiles": {"acc"},
        "add_glasses": True,
        "tiles": _tiles(
            top=("cable_knit", hx("#24747A"), hx("#1A5A60")),
            inner=("floral_blouse", hx("#F4EFE6"), hx("#2F8A90")),
            bottom=("corduroy_chino", hx("#363A42"), hx("#2A2E34")),
            shoe=("leather", hx("#262426"), hx("#1B191B"), 0.42),
            sole=("rubber", hx("#141416"), hx("#101012"), 0.70),
            frame=("metal_frame", hx("#C8A85A"), hx("#B09246"), 0.22),
        ),
    },
    {
        "id": "customer_18_walter_elderly",
        "group": "elderly",
        "base": "customer_04_arthur",
        "gender": "male",
        "height": 1.72,
        "age": 75,
        "skin_gamma": 1.02,
        "skin_tint": (1.02, 0.94, 0.90),
        "hair_color": (0.83, 0.84, 0.86),
        "eye_style": "steel_blue",
        "tiles": _tiles(
            top=("cable_knit", hx("#505A3C"), hx("#3C442B")),
            inner=("woven_cotton", hx("#EDE8DA"), hx("#E0D9C8")),
            bottom=("corduroy_chino", hx("#6E5438"), hx("#58422B")),
            shoe=("leather", hx("#3E2514"), hx("#2E1A0E"), 0.40),
            sole=("rubber", hx("#161412"), hx("#100E0C"), 0.72),
            frame=("metal_frame", hx("#4A321F"), hx("#382416"), 0.28),
        ),
    },
    {
        "id": "customer_19_fatima_elderly",
        "group": "elderly",
        "base": "customer_05_dorothy",
        "gender": "female",
        "height": 1.67,
        "age": 70,
        "skin_gamma": 1.48,
        "skin_tint": (0.98, 0.86, 0.76),
        "hair_color": (0.42, 0.40, 0.40),
        "hair_salt_pepper": True,
        "eye_style": "dark_brown",
        "remove_tiles": {"frame"},
        "tiles": _tiles(
            top=("woven_cotton", hx("#6F2234"), hx("#561826")),
            inner=("floral_blouse", hx("#F2EBDF"), hx("#8E3C4C")),
            bottom=("woven_cotton", hx("#23262E"), hx("#1A1C22")),
            shoe=("leather", hx("#1C1A1C"), hx("#121012"), 0.40),
            sole=("rubber", hx("#121214"), hx("#0D0D0F"), 0.72),
            bag=("leather", hx("#4A2622"), hx("#381B18"), 0.42),
        ),
    },
    {
        "id": "customer_20_george_elderly",
        "group": "elderly",
        "base": "customer_04_arthur",
        "gender": "male",
        "height": 1.74,
        "age": 68,
        "skin_gamma": 1.18,
        "skin_tint": (1.02, 0.94, 0.86),
        "hair_color": (0.50, 0.49, 0.48),
        "hair_salt_pepper": True,
        "eye_style": "dark_brown",
        "remove_tiles": {"frame"},
        "tiles": _tiles(
            top=("cable_knit", hx("#1F304E"), hx("#16233A")),
            inner=("woven_cotton", hx("#C2DAF0"), hx("#B0CBE4")),
            bottom=("corduroy_chino", hx("#B49E78"), hx("#9E8864")),
            shoe=("leather", hx("#462B19"), hx("#341E11"), 0.38),
            sole=("rubber", hx("#161412"), hx("#100E0C"), 0.70),
        ),
    },

    # --- 5 UNIFORMS / PROFESSIONS (1.68–1.82 m) ---
    {
        "id": "customer_21_nina_nurse",
        "group": "uniforms",
        "base": "customer_07_sofia",
        "gender": "female",
        "height": 1.69,
        "age": 31,
        "skin_gamma": 1.12,
        "skin_tint": (1.02, 0.94, 0.86),
        "hair_color": (0.11, 0.07, 0.05),
        "eye_style": "dark_brown",
        "remove_tiles": {"bag"},
        "uniform": "nurse",
        "tiles": _tiles(
            top=("woven_cotton", hx("#1E7D86"), hx("#16626A")),
            inner=("woven_cotton", hx("#17646C"), hx("#114E54")),
            bottom=("woven_cotton", hx("#1C757E"), hx("#155C64")),
            shoe=("canvas", hx("#F0F2F4"), hx("#DFE4E8"), 0.76),
            sole=("rubber", hx("#D4D8DC"), hx("#C2C8CE"), 0.72),
            bag=("canvas", hx("#F7F9FA"), hx("#E9EEF0"), 0.60),
            acc=("canvas", hx("#174C8C"), hx("#113A6B"), 0.68),
            trim=("metal_frame", hx("#2A8C96"), hx("#1E727C"), 0.28),
        ),
    },
    {
        "id": "customer_22_omar_courier",
        "group": "uniforms",
        "base": "customer_02_marcus",
        "gender": "male",
        "height": 1.79,
        "age": 28,
        "skin_gamma": 0.72,
        "skin_tint": (1.10, 0.96, 0.82),
        "hair_color": (0.06, 0.05, 0.05),
        "eye_style": "dark_brown",
        "remove_tiles": {"bag", "inner", "trim"},
        "uniform": "courier",
        "tiles": _tiles(
            top=("woven_cotton", hx("#1E4EB0"), hx("#163B8A")),
            bottom=("corduroy_chino", hx("#222836"), hx("#191E29")),
            inner=("woven_cotton", hx("#183E92"), hx("#122F72")),
            shoe=("leather", hx("#1E2024"), hx("#14161A"), 0.48),
            sole=("rubber", hx("#101214"), hx("#0A0C0E"), 0.72),
            bag=("canvas", hx("#F4F6F8"), hx("#E4E8EC"), 0.62),
            acc=("canvas", hx("#E86A1A"), hx("#CE5610"), 0.74),
            frame=("metal_frame", hx("#E0E6EC"), hx("#CBD4DC"), 0.20),
            trim=("woven_cotton", hx("#1A3E8C"), hx("#122E6B")),
        ),
    },
    {
        "id": "customer_23_chef_bruno",
        "group": "uniforms",
        "base": "customer_10_david",
        "gender": "male",
        "height": 1.77,
        "age": 42,
        "skin_gamma": 0.96,
        "skin_tint": (1.03, 0.95, 0.88),
        "hair_color": (0.14, 0.09, 0.06),
        "hair_salt_pepper": False,
        "eye_style": "dark_brown",
        "remove_tiles": {"frame"},
        "uniform": "chef",
        "tiles": _tiles(
            top=("woven_cotton", hx("#F4F3EF"), hx("#E6E4DE")),
            inner=("woven_cotton", hx("#E4E2DC"), hx("#D6D3CC")),
            bottom=("corduroy_chino", hx("#2A2D32"), hx("#1F2226")),
            shoe=("leather", hx("#161719"), hx("#0E0F11"), 0.36),
            sole=("rubber", hx("#0D0D0F"), hx("#08080A"), 0.70),
            acc=("leather", hx("#1A1B1E"), hx("#101113"), 0.35),
        ),
    },
    {
        "id": "customer_24_priya_barista",
        "group": "uniforms",
        "base": "customer_01_maya",
        "gender": "female",
        "height": 1.68,
        "age": 25,
        "skin_gamma": 1.45,
        "skin_tint": (0.98, 0.86, 0.74),
        "hair_color": (0.06, 0.05, 0.05),
        "eye_style": "dark_brown",
        "remove_tiles": {"bag"},
        "uniform": "barista",
        "tiles": _tiles(
            top=("woven_cotton", hx("#F0E8D8"), hx("#E2D8C6")),
            inner=("woven_cotton", hx("#EAE1CF"), hx("#DCD2BE")),
            bottom=("denim", hx("#1E2C4A"), hx("#2B3D60")),
            shoe=("leather", hx("#3C261A"), hx("#2C1B12"), 0.42),
            sole=("rubber", hx("#151311"), hx("#0E0D0B"), 0.72),
            bag=("canvas", hx("#42281A"), hx("#321D12"), 0.82),
            acc=("canvas", hx("#2C1A10"), hx("#20120B"), 0.82),
            frame=("metal_frame", hx("#E0B252"), hx("#C89B3E"), 0.22),
            trim=("canvas", hx("#F4EDE0"), hx("#E6DDD0"), 0.72),
        ),
    },
    {
        "id": "customer_25_derek_builder",
        "group": "uniforms",
        "base": "customer_08_viktor",
        "gender": "male",
        "height": 1.82,
        "age": 39,
        "skin_gamma": 1.06,
        "skin_tint": (1.03, 0.94, 0.87),
        "hair_color": (0.28, 0.18, 0.11),
        "eye_style": "steel_blue",
        "uniform": "builder",
        "tiles": _tiles(
            top=("heather_fleece", hx("#5A6068"), hx("#4A4F56")),
            bottom=("corduroy_chino", hx("#2C2E32"), hx("#202226")),
            inner=("canvas", hx("#DDF227"), hx("#C8DC18"), 0.68),
            shoe=("leather", hx("#684220"), hx("#503116"), 0.46),
            sole=("rubber", hx("#181512"), hx("#100E0C"), 0.74),
            acc=("cable_knit", hx("#E06D1C"), hx("#C65B12"), 0.86),
            frame=("metal_frame", hx("#E2E8EE"), hx("#CED6DE"), 0.20),
            trim=("canvas", hx("#1E2228"), hx("#14181C"), 0.78),
        ),
    },

    # --- 7 DIVERSE EVERYDAY ADULTS (1.66–1.83 m) ---
    {
        "id": "customer_26_yuna",
        "group": "adults",
        "base": "customer_03_elena",
        "gender": "female",
        "height": 1.66,
        "age": 27,
        "skin_gamma": 0.98,
        "skin_tint": (1.02, 0.97, 0.88),
        "hair_color": (0.06, 0.06, 0.08),
        "eye_style": "dark_brown",
        "remove_tiles": {"acc"},
        "tiles": _tiles(
            top=("cable_knit", hx("#84CCB4"), hx("#6AB49C")),
            inner=("woven_cotton", hx("#F5F1E6"), hx("#E8E2D4")),
            bottom=("denim", hx("#3A5B82"), hx("#4D7098")),
            shoe=("canvas", hx("#F2F2EE"), hx("#E0E0DA"), 0.76),
            sole=("rubber", hx("#D8E6DF"), hx("#C4D6CC"), 0.72),
        ),
    },
    {
        "id": "customer_27_mateo",
        "group": "adults",
        "base": "customer_10_david",
        "gender": "male",
        "height": 1.78,
        "age": 35,
        "skin_gamma": 1.18,
        "skin_tint": (1.04, 0.93, 0.82),
        "hair_color": (0.10, 0.07, 0.05),
        "hair_salt_pepper": False,
        "eye_style": "warm_amber",
        "remove_tiles": {"frame"},
        "tiles": _tiles(
            top=("plaid_flannel", hx("#B85034"), hx("#3A2B28")),
            inner=("woven_cotton", hx("#ECE8DF"), hx("#DCD6CA")),
            bottom=("denim", hx("#2A2E34"), hx("#3A3E46")),
            shoe=("leather", hx("#502F1B"), hx("#3B2112"), 0.42),
            sole=("rubber", hx("#161412"), hx("#0E0C0A"), 0.72),
        ),
    },
    {
        "id": "customer_28_aisha",
        "group": "adults",
        "base": "customer_09_amara",
        "gender": "female",
        "height": 1.71,
        "age": 33,
        "skin_gamma": 1.04,
        "skin_tint": (1.02, 0.93, 0.88),
        "hair_color": (0.05, 0.04, 0.04),
        "eye_style": "dark_brown",
        "tiles": _tiles(
            top=("trench_gabardine", hx("#166246"), hx("#0F4A34")),
            inner=("woven_cotton", hx("#ECE6DA"), hx("#DDD5C6")),
            bottom=("corduroy_chino", hx("#C8B698"), hx("#B4A282")),
            shoe=("leather", hx("#42281A"), hx("#301C12"), 0.40),
            sole=("rubber", hx("#161210"), hx("#0E0C0A"), 0.70),
            bag=("leather", hx("#683D22"), hx("#4E2C18"), 0.40),
            acc=("leather", hx("#124D37"), hx("#0C3828"), 0.42),
        ),
    },
    {
        "id": "customer_29_liam",
        "group": "adults",
        "base": "customer_02_marcus",
        "gender": "male",
        "height": 1.83,
        "age": 24,
        "skin_gamma": 0.48,
        "skin_tint": (1.16, 1.06, 0.96),
        "hair_color": (0.58, 0.44, 0.25),
        "eye_style": "steel_blue",
        "remove_tiles": {"bag"},
        "tiles": _tiles(
            top=("heather_fleece", hx("#1E52A8"), hx("#163E82")),
            inner=("woven_cotton", hx("#ECEFF2"), hx("#D8DEE4")),
            bottom=("corduroy_chino", hx("#181A1F"), hx("#111317")),
            shoe=("canvas", hx("#F2F2F0"), hx("#E0E0DC"), 0.76),
            sole=("rubber", hx("#D0D4D8"), hx("#BFC4C8"), 0.72),
            trim=("woven_cotton", hx("#163E82"), hx("#102E62")),
        ),
    },
    {
        "id": "customer_30_hannah",
        "group": "adults",
        "base": "customer_01_maya",
        "gender": "female",
        "height": 1.70,
        "age": 37,
        "skin_gamma": 0.88,
        "skin_tint": (1.03, 0.97, 0.93),
        "hair_color": (0.40, 0.19, 0.10),
        "eye_style": "bright_green",
        "remove_tiles": {"bag"},
        "tiles": _tiles(
            top=("woven_cotton", hx("#5E2A4A"), hx("#461E36")),
            inner=("woven_cotton", hx("#F5F0E6"), hx("#E8E1D4")),
            bottom=("corduroy_chino", hx("#1E283E"), hx("#161E30")),
            shoe=("leather", hx("#1E1A1E"), hx("#141014"), 0.38),
            sole=("rubber", hx("#100E10"), hx("#0A080A"), 0.70),
        ),
    },
    {
        "id": "customer_31_tariq",
        "group": "adults",
        "base": "customer_12_hassan",
        "gender": "male",
        "height": 1.80,
        "age": 34,
        "skin_gamma": 0.98,
        "skin_tint": (1.04, 0.95, 0.86),
        "hair_color": (0.08, 0.06, 0.05),
        "hair_salt_pepper": False,
        "eye_style": "dark_brown",
        "remove_tiles": {"frame"},
        "tiles": _tiles(
            top=("quilted", hx("#4B5A36"), hx("#384428")),
            inner=("woven_cotton", hx("#D8CEB8"), hx("#C6BBA4")),
            bottom=("corduroy_chino", hx("#C8B694"), hx("#B2A07E")),
            shoe=("leather", hx("#4B2E1A"), hx("#382112"), 0.38),
            sole=("rubber", hx("#181410"), hx("#100D0A"), 0.72),
        ),
    },
    {
        "id": "customer_32_claire",
        "group": "adults",
        "base": "customer_01_maya",
        "gender": "female",
        "height": 1.69,
        "age": 30,
        "skin_gamma": 0.84,
        "skin_tint": (1.03, 0.97, 0.92),
        "hair_color": (0.64, 0.46, 0.24),
        "eye_style": "hazel_green",
        "tiles": _tiles(
            top=("cable_knit", hx("#DC6A58"), hx("#C05242")),
            inner=("woven_cotton", hx("#F4EFE6"), hx("#E6DFD2")),
            bottom=("denim", hx("#1B2842"), hx("#28395A")),
            shoe=("leather", hx("#6E4A2D"), hx("#563820"), 0.44),
            sole=("rubber", hx("#221A14"), hx("#18120E"), 0.72),
            bag=("canvas", hx("#E0D6C0"), hx("#CFC3AA"), 0.84),
        ),
    },
]


# ---------------------------------------------------------------------------
# Build Pipeline
# ---------------------------------------------------------------------------
def build_one(spec, seed_idx):
    cid = spec["id"]
    base_glb = f"{spec['base']}.glb"
    gender = spec["gender"]
    target_h = spec["height"]
    print(f"\n--- [{seed_idx + 1:02d}/20] {cid} (base={spec['base']}, h={target_h:.2f}m, group={spec['group']}) ---")

    arm, mesh_obj, out_idx, mat_body, mat_outfit = ms.load_base_character(base_glb, cid, gender)

    # Replace body NRM/RGH with exact shared PNG files & canonical names
    b_nodes = pc.find_material_images(mat_body)
    pc.replace_material_image(b_nodes["nrm"], load_shared_body_image(gender, "nrm"))
    pc.replace_material_image(b_nodes["rgh"], load_shared_body_image(gender, "rgh"))

    # Recolor & downsample body_alb to 512x512
    build_recolored_body_alb_512(mat_body, spec["base"], cid, spec)

    # Remove unwanted base accessories BEFORE building new outfit/uniform geometry
    if spec.get("remove_tiles"):
        rem = remove_outfit_tiles_conditional(mesh_obj, out_idx, spec["remove_tiles"])
        print(f"  Removed {rem} faces for tiles {sorted(spec['remove_tiles'])}")

    # Build lean PBR outfit atlas (512x512 alb, 256x256 nrm/rgh)
    o_alb, o_nrm, o_rgh = build_lean_outfit_atlas(cid, spec["tiles"], seed=600 + seed_idx * 31)
    o_nodes = pc.find_material_images(mat_outfit)
    pc.replace_material_image(o_nodes["alb"], o_alb)
    pc.replace_material_image(o_nodes["nrm"], o_nrm)
    pc.replace_material_image(o_nodes["rgh"], o_rgh)

    # Optional additive accessories / uniforms (on unscaled base rig coordinates!)
    if spec.get("add_backpack"):
        add_kid_backpack(mesh_obj, out_idx, is_male=(gender == "male"))
    if spec.get("add_glasses"):
        add_glasses_to_head(mesh_obj, out_idx, tile_key="frame")
    if spec.get("uniform"):
        add_uniform_detail(mesh_obj, out_idx, spec["uniform"])

    # Repair any wrapped UVs in outfit tiles
    n_wraps = pc.fix_outfit_uv_wraps(mesh_obj, out_idx)

    # Ground, scale to target height, AND scale ALL action location F-curves!
    sc, (n_act, n_fc, n_kp) = ground_and_scale_with_anims(arm, mesh_obj, target_h, scale_anims=True)
    if spec["group"] == "children":
        print(f"  Child rig scale={sc:.4f} -> scaled {n_fc} loc fcurves ({n_kp} keys) across {n_act} actions")

    # Sanity-check pose grounding during idle_loop & walk_loop mid/start frames
    min_pose_z = None
    if arm.animation_data and arm.animation_data.nla_tracks:
        deps = bpy.context.evaluated_depsgraph_get()
        orig_act = arm.animation_data.action
        for track_name in ("idle_loop", "walk_loop"):
            tr = arm.animation_data.nla_tracks.get(track_name)
            if tr and tr.strips:
                act = tr.strips[0].action
                if act:
                    arm.animation_data.action = act
                    fr = act.frame_range
                    f0 = int(fr[0])
                    fm = int(0.5 * (fr[0] + fr[1]))
                    for f in (f0, fm):
                        bpy.context.scene.frame_set(f)
                        bpy.context.view_layer.update()
                        eval_obj = mesh_obj.evaluated_get(deps)
                        em = eval_obj.to_mesh()
                        fz = min(v.co.z for v in em.vertices)
                        eval_obj.to_mesh_clear()
                        min_pose_z = fz if min_pose_z is None else min(min_pose_z, fz)
        arm.animation_data.action = orig_act
        bpy.context.scene.frame_set(0)
        bpy.context.view_layer.update()

    out_path = os.path.join(CHAR_DIR, f"{cid}.glb")
    pc.cleanup_scene_and_export(arm, out_path)

    # Verify GLB header & stats
    mesh_obj.data.calc_loop_triangles()
    tris = len(mesh_obj.data.loop_triangles)
    zs = [v.co.z for v in mesh_obj.data.vertices]
    z_min, z_max = min(zs), max(zs)
    h = z_max - z_min
    bones = len(arm.data.bones)
    mats = len(mesh_obj.data.materials)
    sz = os.path.getsize(out_path)

    with open(out_path, "rb") as fh:
        raw = fh.read()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + jlen])
    ds_mats = [m.get("name") for m in gltf.get("materials", []) if m.get("doubleSided", False)]
    anims = sorted(a.get("name", "") for a in gltf.get("animations", []))
    img_names = [im.get("name", "") for im in gltf.get("images", [])]
    skins = [len(s.get("joints", [])) for s in gltf.get("skins", [])]

    assert tris <= 15000, f"{cid}: tris={tris} > 15000"
    assert bones == 65 and skins == [65], f"{cid}: bones={bones}, skins={skins}"
    assert mats == 2, f"{cid}: mats={mats}"
    assert not ds_mats, f"{cid}: doubleSided materials: {ds_mats}"
    assert abs(z_min) < 0.005, f"{cid}: minY={z_min:.4f}"
    assert abs(h - target_h) < 0.015, f"{cid}: h={h:.3f} != {target_h:.3f}"
    assert f"body_{gender}_nrm" in img_names and f"body_{gender}_rgh" in img_names, f"{cid}: missing shared img names: {img_names}"
    assert len(anims) == 4, f"{cid}: anims={anims}"

    print(
        f"  OK {cid}.glb | {sz/1024/1024:.2f}MB | h={h:.3f}m | minY={z_min:.4f} | "
        f"poseMinZ={min_pose_z if min_pose_z is not None else 0:.3f} | tris={tris} | "
        f"mats={mats} | bones={bones} | anims={anims} | uvFix={n_wraps}"
    )
    return {
        "file": f"{cid}.glb",
        "group": spec["group"],
        "gender": gender,
        "height_m": round(h, 3),
        "min_y": round(z_min, 4),
        "pose_min_y": round(min_pose_z, 3) if min_pose_z is not None else 0.0,
        "tris": tris,
        "mats": mats,
        "bones": bones,
        "anims": anims,
        "double_sided": ds_mats,
        "size_bytes": sz,
        "size_mb": round(sz / 1024 / 1024, 2),
        "scale_factor": round(sc, 4),
    }


def update_manifest(results):
    with open(MANIFEST_PATH, "r", encoding="utf-8") as fh:
        manifest = json.load(fh)

    # Keep the original 12 shoppers first, append the 20 new shoppers -> 32 total
    existing_12 = [m for m in manifest["models"] if not any(m.endswith(r["file"]) for r in results)]
    new_paths = [f"res://assets/characters/{r['file']}" for r in results]
    manifest["models"] = existing_12 + new_paths

    # Update genders
    genders = manifest.setdefault("genders", {})
    for r in results:
        genders[f"res://assets/characters/{r['file']}"] = r["gender"]

    # Populate heights for all 32 shoppers + 4 staff
    heights = manifest.setdefault("heights", {})
    for c in mc.CHARACTERS:
        heights[f"res://assets/characters/{c['id']}.glb"] = c["height"]
    for r in results:
        heights[f"res://assets/characters/{r['file']}"] = r["height_m"]
    heights["res://assets/characters/cashier.glb"] = 1.76
    heights["res://assets/characters/staff_stocker.glb"] = 1.76
    heights["res://assets/characters/staff_cleaner.glb"] = 1.72
    heights["res://assets/characters/staff_guard.glb"] = 1.79

    # Populate groups
    groups = {
        "children": [],
        "elderly": [],
        "uniforms": [],
        "adults": [],
    }
    # Include existing 12 adults/elderly neatly alongside the 20 new shoppers
    existing_elderly = {
        "customer_04_arthur.glb",
        "customer_05_dorothy.glb",
        "customer_12_hassan.glb",
    }
    for mp in existing_12:
        bn = os.path.basename(mp)
        if bn in existing_elderly:
            groups["elderly"].append(mp)
        else:
            groups["adults"].append(mp)
    for r in results:
        groups[r["group"]].append(f"res://assets/characters/{r['file']}")
    manifest["groups"] = groups

    with open(MANIFEST_PATH, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    print(f"\nUpdated {os.path.relpath(MANIFEST_PATH, REPO_ROOT)}: models={len(manifest['models'])}, "
          f"heights={len(manifest['heights'])}, groups={ {k: len(v) for k, v in groups.items()} }")


def main():
    start_idx = 0
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1 :]
        if "--from-idx" in argv:
            start_idx = int(argv[argv.index("--from-idx") + 1])

    results = []
    for idx, spec in enumerate(SHOPPERS):
        if idx < start_idx:
            out_path = os.path.join(CHAR_DIR, f"{spec['id']}.glb")
            if os.path.exists(out_path):
                sz = os.path.getsize(out_path)
                results.append({
                    "file": f"{spec['id']}.glb",
                    "group": spec["group"],
                    "gender": spec["gender"],
                    "height_m": spec["height"],
                    "min_y": 0.0,
                    "pose_min_y": 0.0,
                    "tris": 0,
                    "mats": 2,
                    "bones": 65,
                    "anims": [],
                    "double_sided": [],
                    "size_bytes": sz,
                    "size_mb": round(sz / 1024 / 1024, 2),
                    "scale_factor": 1.0,
                })
                continue
        results.append(build_one(spec, idx))
    update_manifest(results)

    print("\n=== V4 Character Build Summary (20 new shoppers) ===")
    total_b = 0
    for r in results:
        total_b += r["size_bytes"]
        print(
            f"  {r['file']:30s} | {r['group']:8s} | {r['gender']:6s} | h={r['height_m']:.3f}m | "
            f"poseMinZ={r['pose_min_y']:+.3f} | tris={r['tris']:5d} | mats={r['mats']} | "
            f"bones={r['bones']} | {r['size_mb']:.2f} MB"
        )
    print(f"Total new character bytes: {total_b/1024/1024:.2f} MB ({total_b} B)")


if __name__ == "__main__":
    main()
