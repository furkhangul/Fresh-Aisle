#!/usr/bin/env python3
"""Patch all 12 existing Fresh Aisle shopper GLBs in assets/characters/ without
needing .downloads/, extract the 4 shared body maps to assets/characters/shared/,
build assets/characters/cashier.glb, and update assets/characters/manifest.json.

Fixes applied:
  1. Extract shared body_{female,male}_{nrm,rgh}.png (exact MD5 duplicates).
  2. Recover clean Quaternius T_Hair_1 / T_Hair_2 strand luminance maps from
     customer_04_arthur and regenerate salt-and-pepper hair/beard tiles for
     customer_10_david and customer_12_hassan using smooth anisotropic streaks.
  3. Regenerate all 12 procedural outfit atlases (out_alb, out_nrm, out_rgh)
     using the fixed make_characters.py fabric/normal generators (normalized
     UV frequencies, raised-cosine quilting, strength=1.35, no white noise).
  4. Fix UV seam wraps across all prim[1] outfit faces per tile bucket.
  5. Fix Dorothy's bun/scalp UV seam in prim[0] (body material).
  6. Add smoothstep calf_l/calf_r weights below knee (z < 0.60) on Dorothy's
     midi skirt, Chloe's sundress skirt, and Amara's trench coat hem.
  7. Seat Marcus's and Chloe's backpacks flush against outer back surface and
     replace rigid torus straps on Marcus, Chloe, Sofia, Maya, and Amara with
     body-hugging BVH-projected flat ribbon straps weighted via nearest garment
     vertex (KDTree).
  8. Set mat.use_backface_culling = True on all materials (doubleSided: false).
  9. Remove leftover glTF bone-shape Icosphere helper objects.
 10. Build assets/characters/cashier.glb (Fresh Aisle pine-green collared shirt,
     dark charcoal slacks, warm cream grocer apron with pine-green pocket/ties,
     gold trim, and chest name badge) on the clean patched male 65-bone rig.
 11. Update assets/characters/manifest.json with cashier, genders, and voices.

Run headless (Blender 5.3):
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
      tools/blender/patch_characters.py
"""

import bpy
import bmesh
import json
import math
import os
import struct
import sys
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
CHAR_DIR = os.path.join(REPO_ROOT, "assets", "characters")
SHARED_DIR = os.path.join(CHAR_DIR, "shared")

if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import make_characters as mc

OUTFIT_TILES = mc.OUTFIT_TILES
TILE_SCALES = {
    "top": 2.5,
    "bottom": 2.6,
    "inner": 2.6,
    "shoe": 3.5,
    "sole": 3.0,
    "bag": 2.8,
    "acc": 2.8,
    "frame": 2.8,
    "trim": 2.8,
}


# ---------------------------------------------------------------------------
# Step 1: Extract shared body NRM/RGH maps directly from raw GLB PNG bytes
# ---------------------------------------------------------------------------
def extract_glb_images(glb_path):
    with open(glb_path, "rb") as fh:
        data = fh.read()
    jlen = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20 : 20 + jlen])
    bin_off = 20 + jlen + 8
    out = {}
    for im in gltf.get("images", []):
        bv = gltf["bufferViews"][im["bufferView"]]
        start = bin_off + bv["byteOffset"]
        out[im["name"]] = data[start : start + bv["byteLength"]]
    return out


def extract_shared_body_maps():
    os.makedirs(SHARED_DIR, exist_ok=True)
    sources = {
        "female": os.path.join(CHAR_DIR, "customer_01_maya.glb"),
        "male": os.path.join(CHAR_DIR, "customer_02_marcus.glb"),
    }
    for gender, glb_path in sources.items():
        imgs = extract_glb_images(glb_path)
        for kind in ("nrm", "rgh"):
            matches = [v for k, v in imgs.items() if f"body_{kind}" in k]
            if not matches:
                raise RuntimeError(f"Could not find body_{kind} in {glb_path}")
            out_path = os.path.join(SHARED_DIR, f"body_{gender}_{kind}.png")
            with open(out_path, "wb") as fh:
                fh.write(matches[0])
            print(f"Extracted {os.path.relpath(out_path, REPO_ROOT)} ({len(matches[0])} bytes)")


# ---------------------------------------------------------------------------
# Step 2: Recover clean Quaternius T_Hair_1 / T_Hair_2 base luminance maps
# ---------------------------------------------------------------------------
def recover_clean_hair_bases(input_dir=CHAR_DIR):
    arthur_path = os.path.join(input_dir, "customer_04_arthur.glb")
    arthur_spec = next(c for c in mc.CHARACTERS if c["id"] == "customer_04_arthur")
    col = np.array(arthur_spec["hair_color"], dtype=np.float32)
    col_lum = float(0.299 * col[0] + 0.587 * col[1] + 0.114 * col[2])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=arthur_path)
    img = next(im for im in bpy.data.images if "body_alb" in im.name)
    w, h = img.size[0], img.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    arr = arr.reshape((h, w, 4))

    def _to_base_hair_rgba(tile):
        lum = 0.299 * tile[:, :, 0] + 0.587 * tile[:, :, 1] + 0.114 * tile[:, :, 2]
        # tint_hair_tex computes: out = col * clip(lum_src / 0.62, 0.18, 1.42)
        base_lum = np.clip((lum / max(1e-4, col_lum)) * 0.62, 0.05, 0.98)
        out = np.ones_like(tile)
        out[:, :, 0] = base_lum
        out[:, :, 1] = base_lum
        out[:, :, 2] = base_lum
        out[:, :, 3] = 1.0
        return out

    h1_base = _to_base_hair_rgba(arr[0:384, 0:384])
    h2_base = _to_base_hair_rgba(arr[0:384, 384:768])
    print(
        f"Recovered clean hair bases from customer_04_arthur: "
        f"h1 mean={h1_base[:,:,0].mean():.3f} h2 mean={h2_base[:,:,0].mean():.3f}"
    )
    return h1_base, h2_base


# ---------------------------------------------------------------------------
# Helpers for mesh inspection, tile classification, UVs, weights & straps
# ---------------------------------------------------------------------------
def classify_outfit_tile(u, v):
    best_k, best_d = "top", 1e9
    for k, (u0, v0, u1, v1) in OUTFIT_TILES.items():
        if u0 - 0.015 <= u <= u1 + 0.015 and v0 - 0.015 <= v <= v1 + 0.015:
            return k
        cx, cy = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        d = (u - cx) ** 2 + (v - cy) ** 2
        if d < best_d:
            best_d = d
            best_k = k
    return best_k


def smoothstep01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def build_img_from_np(name, arr, colorspace="sRGB"):
    old = bpy.data.images.get(name)
    if old is not None:
        old.name = name + "_old"
    img = bpy.data.images.new(name=name, width=arr.shape[1], height=arr.shape[0], alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(np.clip(arr, 0.0, 1.0).astype(np.float32).ravel())
    img.pack()
    return img


def get_image_np(img):
    w, h = img.size[0], img.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    return arr.reshape((h, w, 4))


def find_material_images(mat):
    """Find (alb_node, nrm_node, rgh_node) tex-image nodes in a Principled BSDF material."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    res = {}

    def _trace_img(sock):
        if not sock.is_linked:
            return None
        node = sock.links[0].from_node
        if node.type == "TEX_IMAGE":
            return node
        for inp in node.inputs:
            found = _trace_img(inp)
            if found is not None:
                return found
        return None

    res["alb"] = _trace_img(bsdf.inputs["Base Color"])
    res["rgh"] = _trace_img(bsdf.inputs["Roughness"])
    res["nrm"] = _trace_img(bsdf.inputs["Normal"])
    return res


def replace_material_image(tex_node, new_img):
    if tex_node is None:
        return
    old_img = tex_node.image
    tex_node.image = new_img
    if old_img is not None and old_img.users == 0:
        bpy.data.images.remove(old_img)


def regenerate_outfit_textures(spec, mat_outfit):
    """Regenerate out_alb/out_nrm/out_rgh from fixed make_characters.build_outfit_atlas()."""
    nodes = find_material_images(mat_outfit)
    cid = spec["id"]
    new_alb, new_nrm, new_rgh = mc.build_outfit_atlas(spec)
    # Keep deterministic image names matching existing GLB naming
    for img, suffix in ((new_alb, "out_alb"), (new_nrm, "out_nrm"), (new_rgh, "out_rgh")):
        target_name = f"{cid}_{suffix}"
        existing = bpy.data.images.get(target_name)
        if existing is not None and existing != img:
            existing.name = f"{target_name}_old"
        img.name = target_name
    replace_material_image(nodes["alb"], new_alb)
    replace_material_image(nodes["nrm"], new_nrm)
    replace_material_image(nodes["rgh"], new_rgh)


def recolor_hair_tiles(spec, mat_body, h1_base, h2_base, force_color=None, force_sp=None):
    nodes = find_material_images(mat_body)
    alb_node = nodes["alb"]
    arr = get_image_np(alb_node.image)
    seed = abs(hash(spec["id"])) % 10000
    col = force_color if force_color is not None else spec["hair_color"]
    sp = force_sp if force_sp is not None else bool(spec.get("hair_salt_pepper", False))
    arr[0:384, 0:384] = mc.tint_hair_tex(h1_base, col, sp, seed)
    arr[0:384, 384:768] = mc.tint_hair_tex(h2_base, col, sp, seed + 17)
    alb_node.image.pixels.foreach_set(np.clip(arr, 0.0, 1.0).astype(np.float32).ravel())
    alb_node.image.pack()


def build_garment_bvh_and_kdtree(obj, out_idx, tile_filter=("top", "inner", "bottom")):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv[0]
    to_del = []
    for f in bm.faces:
        if f.material_index != out_idx:
            to_del.append(f)
            continue
        cu = sum(l[uv_lay].uv.x for l in f.loops) / len(f.loops)
        cv = sum(l[uv_lay].uv.y for l in f.loops) / len(f.loops)
        if classify_outfit_tile(cu, cv) not in tile_filter:
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bvh = BVHTree.FromBMesh(bm)
    bm.verts.ensure_lookup_table()
    kd = KDTree(len(bm.verts))
    # Map filtered bm verts back to original object vertex indices via coordinate match
    orig_kd = KDTree(len(obj.data.vertices))
    for v in obj.data.vertices:
        orig_kd.insert(v.co, v.index)
    orig_kd.balance()
    bm_orig_idx = []
    for i, v in enumerate(bm.verts):
        kd.insert(v.co, i)
        _, oidx, _ = orig_kd.find(v.co)
        bm_orig_idx.append(oidx)
    kd.balance()
    bm.free()
    return bvh, kd, bm_orig_idx


def copy_vertex_weights_from_garment(obj, new_vert_indices, kd, bm_orig_idx):
    """Copy normalized bone weights from the nearest outer garment vertex."""
    # Pre-cache weights of referenced original vertices
    vg_count = len(obj.vertex_groups)
    for vi in new_vert_indices:
        co = obj.data.vertices[vi].co
        _, kidx, _ = kd.find(co)
        src_v = obj.data.vertices[bm_orig_idx[kidx]]
        weights = [(g.group, g.weight) for g in src_v.groups if g.weight > 0.001]
        if not weights:
            vg = obj.vertex_groups.get("spine_03") or obj.vertex_groups.new(name="spine_03")
            vg.add([vi], 1.0, "REPLACE")
            continue
        tot = sum(w for _, w in weights)
        for gi, w in weights:
            obj.vertex_groups[gi].add([vi], w / tot, "REPLACE")


def measure_back_y(obj, out_idx, bz, half_w=0.10, half_h=0.12, exclude_vert_set=None):
    ys = []
    uvl = obj.data.uv_layers[0]
    for p in obj.data.polygons:
        if p.material_index != out_idx:
            continue
        cu = sum(uvl.data[li].uv.x for li in p.loop_indices) / len(p.loop_indices)
        cv = sum(uvl.data[li].uv.y for li in p.loop_indices) / len(p.loop_indices)
        if classify_outfit_tile(cu, cv) not in ("top", "inner"):
            continue
        for vi in p.vertices:
            if exclude_vert_set and vi in exclude_vert_set:
                continue
            co = obj.data.vertices[vi].co
            if abs(co.z - bz) < half_h and abs(co.x) < half_w and co.y > 0.0:
                ys.append(co.y)
    if not ys:
        return 0.14
    ys.sort()
    return ys[int(len(ys) * 0.85)]


def fix_outfit_uv_wraps(obj, out_idx):
    """Re-project every prim[1] face inside its classified tile using per-face
    integer floor shift clamped to [0.005, 0.995] — zero backward seam wraps!"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    uv_lay = bm.loops.layers.uv[0]
    fixed_count = 0

    for f in bm.faces:
        if f.material_index != out_idx:
            continue
        us = [l[uv_lay].uv.x for l in f.loops]
        vs = [l[uv_lay].uv.y for l in f.loops]
        tile = classify_outfit_tile(sum(us) / len(us), sum(vs) / len(vs))
        u0, v0, u1, v1 = OUTFIT_TILES[tile]
        if (max(us) - min(us)) <= 0.45 * (u1 - u0) and (max(vs) - min(vs)) <= 0.45 * (v1 - v0):
            continue
        fixed_count += 1
        sc = TILE_SCALES.get(tile, 2.6)
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        coords = []
        for lp in f.loops:
            p = lp.vert.co
            if tile == "sole":
                coords.append((p.x * 3.0, p.y * 3.0))
            elif tile == "shoe":
                coords.append((p.x * 3.5 + p.y * 2.5, p.z * 3.5))
            elif az >= ax and az >= ay:
                coords.append((p.x * sc, p.y * sc))
            elif ay >= ax:
                coords.append((p.x * sc, p.z * sc))
            else:
                coords.append((p.y * sc, p.z * sc))
        mc._assign_face_uv_in_tile(uv_lay, f, coords, tile)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return fixed_count


def fix_dorothy_bun_uv(obj):
    """Unwrap Dorothy's hair bun and scalp faces in prim[0] with local center +
    per-face atan2 branch-cut fix and clamped v in [0.02, 0.98]."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_lay = bm.loops.layers.uv[0]
    hz_eye = 1.656 * (1.67 / 1.767) if False else 1.560
    # Measure actual eye height from eyes/hair bounds dynamically
    hair_faces = []
    for f in bm.faces:
        if f.material_index != 0:
            continue
        cu = sum(l[uv_lay].uv.x for l in f.loops) / len(f.loops)
        cv = sum(l[uv_lay].uv.y for l in f.loops) / len(f.loops)
        if 0.0 <= cu <= 0.375 and 0.0 <= cv <= 0.375:
            pts = [v.co for v in f.verts]
            cz = sum(p.z for p in pts) / len(pts)
            cy = sum(p.y for p in pts) / len(pts)
            # Exclude eyebrows (front face, low y)
            if cy < -0.055 and cz < 1.61:
                continue
            hair_faces.append(f)

    # Separate bun faces (posterior protruding sphere) from scalp faces
    bun_pts = []
    bun_faces = []
    scalp_faces = []
    for f in hair_faces:
        c = f.calc_center_median()
        if c.y > 0.072 and 1.54 < c.z < 1.66 and abs(c.x) < 0.06:
            bun_faces.append(f)
            bun_pts.extend(v.co for v in f.verts)
        else:
            scalp_faces.append(f)

    if bun_pts:
        bun_center = sum(bun_pts, Vector()) / len(bun_pts)
        bzs = [p.z for p in bun_pts]
        bv0, bv_span = min(bzs), max(0.02, max(bzs) - min(bzs))
    else:
        bun_center = Vector((0.0, 0.11, 1.59))
        bv0, bv_span = 1.55, 0.09

    s_pts = [v.co for f in scalp_faces for v in f.verts]
    if s_pts:
        scalp_center = Vector((0.0, 0.01, 0.5 * (min(p.z for p in s_pts) + max(p.z for p in s_pts))))
        sv0, sv_span = min(p.z for p in s_pts), max(0.05, max(p.z for p in s_pts) - min(p.z for p in s_pts))
    else:
        scalp_center = Vector((0.0, 0.0, 1.58))
        sv0, sv_span = 1.48, 0.22

    fixed = 0
    for f_group, center, v0, v_span in (
        (bun_faces, bun_center, bv0, bv_span),
        (scalp_faces, scalp_center, sv0, sv_span),
    ):
        for f in f_group:
            us = [l[uv_lay].uv.x for l in f.loops]
            vs = [l[uv_lay].uv.y for l in f.loops]
            if (max(us) - min(us)) <= 0.16 and (max(vs) - min(vs)) <= 0.16:
                continue
            fixed += 1
            raw_u = []
            raw_v = []
            for lp in f.loops:
                p = lp.vert.co - center
                raw_u.append((math.atan2(p.y, p.x) / (2.0 * math.pi)) + 0.5)
                raw_v.append(max(0.02, min(0.98, (lp.vert.co.z - v0) / v_span)))
            if max(raw_u) - min(raw_u) > 0.5:
                raw_u = [u + 1.0 if u < 0.5 else u for u in raw_u]
                shift = max(raw_u) - 0.98
                if shift > 0.0:
                    raw_u = [u - shift for u in raw_u]
            for lp, u, v in zip(f.loops, raw_u, raw_v):
                u = max(0.02, min(0.98, u))
                v = max(0.02, min(0.98, v))
                lp[uv_lay].uv = (0.008 + u * 0.360, 0.008 + v * 0.360)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    print(f"  Dorothy bun/scalp UV seam fixed: {fixed} wrapped faces unwrapped (bun_faces={len(bun_faces)})")


def add_skirt_calf_weights(obj, out_idx, tile_name="bottom", z_knee=0.60, z_full=0.43):
    """Smoothly blend calf_l/calf_r weights below knee on skirts / long coats."""
    uvl = obj.data.uv_layers[0]
    skirt_verts = set()
    for p in obj.data.polygons:
        if p.material_index != out_idx:
            continue
        cu = sum(uvl.data[li].uv.x for li in p.loop_indices) / len(p.loop_indices)
        cv = sum(uvl.data[li].uv.y for li in p.loop_indices) / len(p.loop_indices)
        if classify_outfit_tile(cu, cv) == tile_name:
            for vi in p.vertices:
                if obj.data.vertices[vi].co.z < z_knee:
                    skirt_verts.add(vi)

    if not skirt_verts:
        return 0

    vg_cl = obj.vertex_groups.get("calf_l") or obj.vertex_groups.new(name="calf_l")
    vg_cr = obj.vertex_groups.get("calf_r") or obj.vertex_groups.new(name="calf_r")
    idx_cl, idx_cr = vg_cl.index, vg_cr.index

    updated = 0
    for vi in skirt_verts:
        v = obj.data.vertices[vi]
        z, x = v.co.z, v.co.x
        t_calf = smoothstep01((z_knee - z) / max(0.01, z_knee - z_full))
        c_blend = 0.35 * t_calf
        if c_blend < 0.002:
            continue
        s_lr = smoothstep01((x + 0.11) / 0.22)
        w_cl = c_blend * s_lr
        w_cr = c_blend * (1.0 - s_lr)

        existing = {g.group: g.weight for g in v.groups if g.group not in (idx_cl, idx_cr) and g.weight > 0.0005}
        if not existing:
            continue
        rem = 1.0 - c_blend
        scale_rem = rem / sum(existing.values())
        new_w = {gi: w * scale_rem for gi, w in existing.items()}
        if w_cl > 0.001:
            new_w[idx_cl] = w_cl
        if w_cr > 0.001:
            new_w[idx_cr] = w_cr
        tot = sum(new_w.values())
        # Clear old weights and write normalized weights
        for g in list(v.groups):
            obj.vertex_groups[g.group].remove([vi])
        for gi, w in new_w.items():
            obj.vertex_groups[gi].add([vi], w / tot, "REPLACE")
        updated += 1
    return updated


def patch_bags_and_straps(obj, out_idx, spec):
    """Idempotently remove existing bag-tile geometry and build a clean, rounded,
    flush-seated bag + body-hugging outward-ray-projected flat ribbon strap(s)
    weighted via nearest outer garment vertex (KDTree)."""
    bag = spec.get("bag")
    if bag not in ("backpack", "backpack_small", "crossbody", "tote_shoulder"):
        return

    # 1. Remove ALL existing bag-tile faces (100% idempotent on re-run!)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_lay = bm.loops.layers.uv[0]
    bag_faces = []
    for f in bm.faces:
        if f.material_index != out_idx:
            continue
        cu = sum(l[uv_lay].uv.x for l in f.loops) / len(f.loops)
        cv = sum(l[uv_lay].uv.y for l in f.loops) / len(f.loops)
        if classify_outfit_tile(cu, cv) == "bag":
            bag_faces.append(f)
    old_bag_count = len(bag_faces)
    if bag_faces:
        bmesh.ops.delete(bm, geom=bag_faces, context="FACES")
        orphans = [v for v in bm.verts if not v.link_faces]
        if orphans:
            bmesh.ops.delete(bm, geom=orphans, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # 2. Build BVH & KDTree strictly from clean outer torso garment (top + inner)
    bvh_clean, kd_cur, bm_orig_idx_cur = build_garment_bvh_and_kdtree(obj, out_idx, tile_filter=("top", "inner"))
    # For backpacks, also clamp ray target away from wide sleeve arms using torso-only BVH
    is_m = spec["gender"] == "male"
    if bag in ("backpack", "backpack_small"):
        bm_t = bmesh.new()
        bm_t.from_mesh(obj.data)
        uv_t = bm_t.loops.layers.uv[0]
        del_t = []
        for f in bm_t.faces:
            if f.material_index != out_idx:
                del_t.append(f); continue
            cu = sum(l[uv_t].uv.x for l in f.loops) / len(f.loops)
            cv = sum(l[uv_t].uv.y for l in f.loops) / len(f.loops)
            if classify_outfit_tile(cu, cv) not in ("top", "inner"):
                del_t.append(f); continue
            if abs(f.calc_center_median().x) > (0.175 if is_m else 0.155):
                del_t.append(f)
        if del_t:
            bmesh.ops.delete(bm_t, geom=del_t, context="FACES")
        bvh_clean = BVHTree.FromBMesh(bm_t)
        bm_t.free()

    bm2 = bmesh.new()
    bm2.from_mesh(obj.data)
    prev_verts = set(bm2.verts)
    prev_faces = set(bm2.faces)

    if bag in ("backpack", "backpack_small"):
        sc = 0.74 if bag == "backpack_small" else 0.96
        w_bp = 0.27 * sc
        d_bp = 0.12 * sc
        h_bp = 0.35 * sc
        bz = 1.24 if is_m else 1.20
        y_back = measure_back_y(obj, out_idx, bz, half_w=max(0.08, w_bp * 0.45), half_h=0.12)
        by = y_back + 0.5 * d_bp - 0.018
        mc.add_bm_box(bm2, (0.0, by, bz), (w_bp, d_bp, h_bp), "bag", bevel=0.028)
        mc.add_bm_box(bm2, (0.0, by + 0.5 * d_bp + 0.010 * sc, bz - 0.055 * sc),
                      (0.20 * sc, 0.036 * sc, 0.14 * sc), "bag", bevel=0.012)
        sx_off = 0.096 if is_m else 0.092
        h_ratio = spec["height"] / (1.82 if is_m else 1.68)
        for side in (-1.0, 1.0):
            wps = [
                (side * sx_off * 0.85, y_back + 0.025, bz + 0.14 * sc),
                (side * sx_off * 0.95, 0.05, bz + 0.215 * h_ratio),
                (side * (sx_off + 0.008), -0.14, bz + 0.12 * h_ratio),
                (side * (sx_off + 0.018), -0.13, bz - 0.04 * h_ratio),
                (side * (sx_off + 0.018), 0.05, bz - 0.12 * sc),
                (side * sx_off * 0.90, y_back + 0.025, bz - 0.12 * sc),
            ]
            mc.add_bm_projected_ribbon_strap(
                bm2, wps, bvh_clean, "bag",
                half_width=0.017 * sc, thickness=0.007, offset=0.013, samples=34,
            )
        print(f"  {spec['id']}: rebuilt flush backpack (y_back={y_back:.3f}, by={by:.3f}) + 2 projected straps (removed {old_bag_count} old faces)")
    elif bag == "crossbody":
        mc.add_bm_box(bm2, (-0.190, 0.053, 0.915), (0.060, 0.160, 0.142), "bag", bevel=0.015)
        mc.add_bm_box(bm2, (-0.205, 0.053, 0.943), (0.036, 0.156, 0.062), "bag", bevel=0.009)
        wps = [
            (-0.18, 0.05, 0.97),
            (-0.14, -0.11, 1.11),
            (-0.01, -0.14, 1.26),
            (0.095, -0.03, 1.40),
            (0.085, 0.11, 1.35),
            (-0.03, 0.14, 1.18),
            (-0.16, 0.11, 1.01),
        ]
        mc.add_bm_projected_ribbon_strap(
            bm2, wps, bvh_clean, "bag",
            half_width=0.011, thickness=0.006, offset=0.012, samples=34,
        )
        print(f"  {spec['id']}: rebuilt crossbody satchel + projected strap (removed {old_bag_count} old faces)")
    elif bag == "tote_shoulder":
        bz = 1.12 if spec["id"] == "customer_01_maya" else 1.09
        d_tote = 0.082
        y_back = measure_back_y(obj, out_idx, bz, half_w=0.10, half_h=0.12)
        by = y_back + 0.5 * d_tote - 0.018
        mc.add_bm_box(bm2, (0.055, by, bz), (0.195, d_tote, 0.235), "bag", bevel=0.018,
                      rot_euler=(0.0, 0.0, -0.10))
        top_z = bz + 0.10
        sh_z = 1.40 if spec["id"] == "customer_01_maya" else 1.37
        wps = [
            (0.025, y_back + 0.02, top_z),
            (0.085, 0.11, sh_z),
            (0.115, -0.04, sh_z - 0.01),
            (0.125, -0.09, top_z + 0.02),
            (0.110, y_back + 0.02, top_z),
        ]
        mc.add_bm_projected_ribbon_strap(
            bm2, wps, bvh_clean, "bag",
            half_width=0.012, thickness=0.006, offset=0.014, samples=30,
        )
        print(f"  {spec['id']}: rebuilt flush tote (y_back={y_back:.3f}, by={by:.3f}) + projected strap (removed {old_bag_count} old faces)")

    for f in bm2.faces:
        if f not in prev_faces:
            f.material_index = out_idx
            f.smooth = True

    bm2.verts.index_update()
    bm2.verts.ensure_lookup_table()
    new_v_indices = [v.index for v in bm2.verts if v not in prev_verts]
    bm2.to_mesh(obj.data)
    bm2.free()
    obj.data.update()

    copy_vertex_weights_from_garment(obj, new_v_indices, kd_cur, bm_orig_idx_cur)


def cleanup_scene_and_export(arm, out_path):
    for o in list(bpy.data.objects):
        if o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o, do_unlink=True)

    for mat in bpy.data.materials:
        mat.use_backface_culling = True

    # Ensure glTF exports clean NLA tracks matching original action names
    if arm.animation_data:
        arm.animation_data.action = None
        for tr in arm.animation_data.nla_tracks:
            tr.mute = False

    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        export_yup=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_skins=True,
        export_texcoords=True,
        export_normals=True,
    )


def patch_one_customer(spec, h1_base, h2_base, input_dir=CHAR_DIR):
    cid = spec["id"]
    src_path = os.path.join(input_dir, f"{cid}.glb")
    glb_path = os.path.join(CHAR_DIR, f"{cid}.glb")
    print(f"\n--- Patching {cid} ---")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src_path)
    for o in list(bpy.data.objects):
        if o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o, do_unlink=True)

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    mat_names = [m.name for m in mesh_obj.data.materials]
    body_idx = next(i for i, m in enumerate(mat_names) if "body" in m)
    out_idx = next(i for i, m in enumerate(mat_names) if "outfit" in m)
    mat_body = mesh_obj.data.materials[body_idx]
    mat_outfit = mesh_obj.data.materials[out_idx]

    # 1. Regenerate outfit textures with fixed make_characters generators
    regenerate_outfit_textures(spec, mat_outfit)

    # 2. Regenerate salt-and-pepper hair/beard tiles cleanly for David & Hassan
    if spec.get("hair_salt_pepper", False):
        recolor_hair_tiles(spec, mat_body, h1_base, h2_base)
        print(f"  {cid}: regenerated smooth anisotropic salt-and-pepper hair tiles")

    # 3. Fix Dorothy's bun & scalp UV seam
    if cid == "customer_05_dorothy":
        fix_dorothy_bun_uv(mesh_obj)

    # 4. Fix backpacks & rigid torus straps
    patch_bags_and_straps(mesh_obj, out_idx, spec)

    # 5. Add calf_l/calf_r weights below knee on skirts & trench coat hem
    if cid in ("customer_05_dorothy", "customer_11_chloe"):
        n_upd = add_skirt_calf_weights(mesh_obj, out_idx, tile_name="bottom", z_knee=0.60, z_full=0.43)
        print(f"  {cid}: blended calf_l/calf_r weights on {n_upd} skirt verts")
    elif cid == "customer_09_amara":
        n_upd = add_skirt_calf_weights(mesh_obj, out_idx, tile_name="top", z_knee=0.60, z_full=0.43)
        print(f"  {cid}: blended calf_l/calf_r weights on {n_upd} coat-hem verts")

    # 6. Fix all wrapped UVs across outfit tiles
    n_wraps = fix_outfit_uv_wraps(mesh_obj, out_idx)
    print(f"  {cid}: fixed {n_wraps} wrapped outfit UV faces")

    # 7. Backface culling + export clean GLB
    cleanup_scene_and_export(arm, glb_path)
    sz = os.path.getsize(glb_path)
    print(f"  Exported {cid}.glb ({sz / 1024 / 1024:.2f} MB)")


# ---------------------------------------------------------------------------
# Step 3: Build Fresh Aisle Cashier (cashier.glb)
# ---------------------------------------------------------------------------
def build_cashier(h1_base, h2_base, input_dir=CHAR_DIR):
    print("\n--- Building cashier.glb ---")
    base_path = os.path.join(input_dir, "customer_10_david.glb")
    out_path = os.path.join(CHAR_DIR, "cashier.glb")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=base_path)
    for o in list(bpy.data.objects):
        if o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o, do_unlink=True)

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    mesh_obj.name = "cashier"
    mesh_obj.data.name = "cashier"

    mat_names = [m.name for m in mesh_obj.data.materials]
    body_idx = next(i for i, m in enumerate(mat_names) if "body" in m)
    out_idx = next(i for i, m in enumerate(mat_names) if "outfit" in m)
    mat_body = mesh_obj.data.materials[body_idx]
    mat_outfit = mesh_obj.data.materials[out_idx]
    mat_body.name = "cashier_body"
    mat_outfit.name = "cashier_outfit"

    # Give cashier clean dark-brown hair (no salt-and-pepper!)
    cashier_spec = {
        "id": "cashier",
        "gender": "male",
        "height": 1.76,
        "hair_color": (0.12, 0.08, 0.06),
        "hair_salt_pepper": False,
        "top_pattern": "heather_fleece",
        "top_color": (0.165, 0.420, 0.329),      # #2A6B54 Fresh Aisle pine-green polo/shirt
        "top_color2": (0.125, 0.335, 0.258),
        "bottom_pattern": "corduroy_chino",
        "bottom_color": (0.16, 0.18, 0.21),      # Clean dark charcoal slacks
        "bottom_color2": (0.12, 0.14, 0.17),
        "inner_pattern": "canvas",
        "inner_color": (0.949, 0.929, 0.886),    # #F2EDE2 warm cream grocer apron
        "inner_color2": (0.910, 0.885, 0.835),
        "shoe_style": "sneaker",
        "shoe_color": (0.15, 0.15, 0.16),        # Clean dark work shoes
        "sole_color": (0.09, 0.09, 0.10),
        "bag": "tote_shoulder",
        "bag_color": (0.949, 0.929, 0.886),      # Cream name badge interior
        "acc": "leather",
        "acc_color": (0.118, 0.322, 0.251),      # #1E5240 deep pine apron pocket & ties
        "glasses": "round_gold",                 # #E6A93A gold trim & badge border
    }

    # Update body texture: rename + clean dark brown hair
    b_nodes = find_material_images(mat_body)
    b_nodes["alb"].image.name = "cashier_body_alb"
    recolor_hair_tiles(cashier_spec, mat_body, h1_base, h2_base, force_color=(0.12, 0.08, 0.06), force_sp=False)

    # Build crisp Fresh Aisle uniform outfit atlas
    o_alb, o_nrm, o_rgh = mc.build_outfit_atlas(cashier_spec)
    # Override acc tile to smooth deep pine-green canvas & frame tile to rich gold #E6A93A
    # and bag tile to crisp white-cream badge face
    o_nodes = find_material_images(mat_outfit)
    alb_arr = get_image_np(o_alb)
    a_tile, a_h, a_r = mc.make_fabric_tile(256, "canvas", (0.118, 0.322, 0.251), (0.095, 0.265, 0.205), 31)
    f_tile, f_h, f_r = mc.make_fabric_tile(256, "metal_frame", (0.902, 0.663, 0.227), (0.85, 0.60, 0.18), 32)
    alb_arr[0:256, 0:256] = a_tile
    alb_arr[0:256, 256:512] = f_tile
    o_alb.pixels.foreach_set(np.clip(alb_arr, 0.0, 1.0).astype(np.float32).ravel())
    o_alb.pack()

    replace_material_image(o_nodes["alb"], o_alb)
    replace_material_image(o_nodes["nrm"], o_nrm)
    replace_material_image(o_nodes["rgh"], o_rgh)

    # Remove glasses (frame tile with z > 1.50) and front buttons behind apron (1.00 < z < 1.38)
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    uv_lay = bm.loops.layers.uv[0]
    to_del = []
    for f in bm.faces:
        if f.material_index != out_idx:
            continue
        cu = sum(l[uv_lay].uv.x for l in f.loops) / len(f.loops)
        cv = sum(l[uv_lay].uv.y for l in f.loops) / len(f.loops)
        if classify_outfit_tile(cu, cv) == "frame":
            cz = f.calc_center_median().z
            if cz > 1.50 or cz < 1.36:
                to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
        orph = [v for v in bm.verts if not v.link_faces]
        if orph:
            bmesh.ops.delete(bm, geom=orph, context="VERTS")
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    # Build BVH & KDTree of shirt + trousers to project crisp grocer apron flush!
    bvh_body, kd_body, bm_orig_idx = build_garment_bvh_and_kdtree(mesh_obj, out_idx, tile_filter=("top", "bottom"))

    bm_ap = bmesh.new()
    bm_ap.from_mesh(mesh_obj.data)
    prev_verts = set(bm_ap.verts)
    prev_faces = set(bm_ap.faces)
    uv_ap = bm_ap.loops.layers.uv[0]

    def _proj_front(x, z, extra=0.011):
        # Cast ray from in front (-Y) toward +Y so it lands cleanly on the front surface
        loc, nrm, _, _ = bvh_body.ray_cast(Vector((x, -0.55, z)), Vector((0.0, 1.0, 0.0)), 0.70)
        if loc is None:
            loc, nrm, _, _ = bvh_body.find_nearest(Vector((x, -0.15, z)))
            if loc is None:
                return Vector((x, -0.15 - extra, z)), Vector((0.0, -1.0, 0.0))
        n = nrm.normalized()
        if n.y > 0.0:
            n = -n
        return loc + n * extra, n

    def _add_projected_patch(z_lo, z_hi, x_half_fn, nx=14, nz=14, offset=0.012, thick=0.006, tile_key="inner", cx=0.0):
        f_grid = []
        b_grid = []
        for iz in range(nz + 1):
            tz = iz / float(nz)
            z = z_lo + tz * (z_hi - z_lo)
            xh = x_half_fn(tz)
            fr, br = [], []
            for ix in range(nx + 1):
                tx = ix / float(nx)
                x = cx - xh + tx * 2.0 * xh
                p_out, n = _proj_front(x, z, extra=offset + thick)
                p_in = p_out - n * thick
                fr.append(bm_ap.verts.new(p_out))
                br.append(bm_ap.verts.new(p_in))
            f_grid.append(fr)
            b_grid.append(br)
        pf = set(bm_ap.faces)
        for iz in range(nz):
            for ix in range(nx):
                bm_ap.faces.new((f_grid[iz][ix], f_grid[iz][ix + 1], f_grid[iz + 1][ix + 1], f_grid[iz + 1][ix]))
                bm_ap.faces.new((b_grid[iz][ix + 1], b_grid[iz][ix], b_grid[iz + 1][ix], b_grid[iz + 1][ix + 1]))
        # Stitch crisp apron border rim
        for ix in range(nx):
            bm_ap.faces.new((b_grid[0][ix], b_grid[0][ix + 1], f_grid[0][ix + 1], f_grid[0][ix]))
            bm_ap.faces.new((f_grid[nz][ix], f_grid[nz][ix + 1], b_grid[nz][ix + 1], b_grid[nz][ix]))
        for iz in range(nz):
            bm_ap.faces.new((b_grid[iz][0], f_grid[iz][0], f_grid[iz + 1][0], b_grid[iz + 1][0]))
            bm_ap.faces.new((f_grid[iz][nx], b_grid[iz][nx], b_grid[iz + 1][nx], f_grid[iz + 1][nx]))
        new_fs = [f for f in bm_ap.faces if f not in pf]
        bmesh.ops.recalc_face_normals(bm_ap, faces=new_fs)
        for f in new_fs:
            f.material_index = out_idx
            f.smooth = True
            coords = [(lp.vert.co.x * 2.4, lp.vert.co.z * 2.4) for lp in f.loops]
            mc._assign_face_uv_in_tile(uv_ap, f, coords, tile_key)

    # 1. Main warm cream grocer apron (tapers cleanly at bib, flares smoothly at waist to knee)
    def _apron_xh(tz):
        # z=0.68 -> tz=0, waist z=1.06 -> tz=0.56, chest bib z=1.36 -> tz=1.0
        if tz < 0.56:
            return 0.195 - 0.015 * tz
        u = (tz - 0.56) / 0.44
        return 0.185 - 0.072 * (u ** 1.15)

    _add_projected_patch(0.68, 1.36, _apron_xh, nx=10, nz=10, offset=0.011, thick=0.005, tile_key="inner")

    # 2. Gold trim stripe along top of bib & bottom hem of apron (cleanly proud of apron surface)
    _add_projected_patch(1.344, 1.364, lambda tz: 0.116, nx=8, nz=1, offset=0.020, thick=0.005, tile_key="frame")
    _add_projected_patch(0.678, 0.700, lambda tz: 0.196, nx=8, nz=1, offset=0.020, thick=0.005, tile_key="frame")

    # 3. Deep pine-green apron front pocket + gold top welt (cleanly outside curved apron)
    _add_projected_patch(0.89, 1.02, lambda tz: 0.105, nx=8, nz=3, offset=0.023, thick=0.005, tile_key="acc")
    _add_projected_patch(1.012, 1.027, lambda tz: 0.106, nx=8, nz=1, offset=0.028, thick=0.004, tile_key="frame")

    # 4. Crisp Fresh Aisle gold-bordered name badge on left chest (+X in Blender)
    _add_projected_patch(1.258, 1.292, lambda tz: 0.036, nx=2, nz=1, offset=0.022, thick=0.004, tile_key="frame", cx=0.056)
    _add_projected_patch(1.263, 1.287, lambda tz: 0.031, nx=2, nz=1, offset=0.026, thick=0.003, tile_key="bag", cx=0.056)

    # 5. Deep pine-green neck loop strap & waist wrap tie (projected cleanly onto shirt!)
    neck_wps = [
        (-0.105, -0.145, 1.352),
        (-0.095, -0.04, 1.495),
        (0.0, 0.08, 1.505),
        (0.095, -0.04, 1.495),
        (0.105, -0.145, 1.352),
    ]
    mc.add_bm_projected_ribbon_strap(bm_ap, neck_wps, bvh_body, "acc", half_width=0.013, thickness=0.005, offset=0.010, samples=16)

    waist_wps = [
        (-0.180, -0.11, 1.045),
        (-0.195, 0.03, 1.040),
        (0.0, 0.145, 1.035),
        (0.195, 0.03, 1.040),
        (0.180, -0.11, 1.045),
    ]
    mc.add_bm_projected_ribbon_strap(bm_ap, waist_wps, bvh_body, "acc", half_width=0.015, thickness=0.005, offset=0.010, samples=18)

    for f in bm_ap.faces:
        if f not in prev_faces:
            f.material_index = out_idx
            f.smooth = True

    bm_ap.verts.index_update()
    bm_ap.verts.ensure_lookup_table()
    new_v_indices = [v.index for v in bm_ap.verts if v not in prev_verts]
    bm_ap.to_mesh(mesh_obj.data)
    bm_ap.free()
    mesh_obj.data.update()

    copy_vertex_weights_from_garment(mesh_obj, new_v_indices, kd_body, bm_orig_idx)

    # Fix all UV wraps on cashier outfit
    n_wraps = fix_outfit_uv_wraps(mesh_obj, out_idx)

    # Ground and scale cleanly to 1.76 m (inside 1.75 m ±5%)
    zs = [v.co.z for v in mesh_obj.data.vertices]
    z_min, z_max = min(zs), max(zs)
    cur_h = z_max - z_min
    target_h = 1.76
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

    cleanup_scene_and_export(arm, out_path)
    sz = os.path.getsize(out_path)
    mesh_obj.data.calc_loop_triangles()
    print(
        f"  Exported cashier.glb ({sz / 1024 / 1024:.2f} MB) | "
        f"tris={len(mesh_obj.data.loop_triangles)} | fixed_uv_wraps={n_wraps} | h={target_h:.2f}m"
    )


# ---------------------------------------------------------------------------
# Step 4: Update assets/characters/manifest.json
# ---------------------------------------------------------------------------
def write_updated_manifest():
    models = [f"res://assets/characters/{c['id']}.glb" for c in mc.CHARACTERS]
    cashier_path = "res://assets/characters/cashier.glb"
    genders = {f"res://assets/characters/{c['id']}.glb": c["gender"] for c in mc.CHARACTERS}
    genders[cashier_path] = "male"
    manifest = {
        "models": models,
        "cashier": cashier_path,
        "genders": genders,
        "voices": {
            "female": {
                "happy": ["customer_happy_2"],
                "angry": ["customer_angry_1"],
                "hmm": ["customer_hmm_2", "customer_hmm_3"],
            },
            "male": {
                "happy": ["customer_happy_1"],
                "angry": ["customer_angry_2"],
                "hmm": ["customer_hmm_1"],
            },
        },
        "anims": {
            "idle": "idle",
            "walk": "walk",
            "pick": "pick",
            "talk": "talk",
        },
        "height_m": mc.MANIFEST_HEIGHT,
    }
    mpath = os.path.join(CHAR_DIR, "manifest.json")
    with open(mpath, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    print(f"\nUpdated {os.path.relpath(mpath, REPO_ROOT)}")


def main():
    extra = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    input_dir = CHAR_DIR
    if "--input-dir" in extra:
        idx = extra.index("--input-dir")
        input_dir = os.path.abspath(extra[idx + 1])
    only_cashier = "--only-cashier" in extra
    only_bags = "--only-bags" in extra

    if not only_cashier:
        # Always extract shared body maps from input_dir if present
        os.makedirs(SHARED_DIR, exist_ok=True)
        for gender, fn in (("female", "customer_01_maya.glb"), ("male", "customer_02_marcus.glb")):
            src = os.path.join(input_dir, fn)
            imgs = extract_glb_images(src)
            for kind in ("nrm", "rgh"):
                matches = [v for k, v in imgs.items() if f"body_{kind}" in k]
                out_path = os.path.join(SHARED_DIR, f"body_{gender}_{kind}.png")
                with open(out_path, "wb") as fh:
                    fh.write(matches[0])
                print(f"Extracted {os.path.relpath(out_path, REPO_ROOT)} ({len(matches[0])} bytes)")
    else:
        extract_shared_body_maps()

    h1_base, h2_base = recover_clean_hair_bases(input_dir)
    if only_bags:
        bag_ids = {"customer_02_marcus"} if "--marcus-only" in extra else {"customer_01_maya", "customer_02_marcus", "customer_07_sofia", "customer_09_amara", "customer_11_chloe"}
        for spec in mc.CHARACTERS:
            if spec["id"] in bag_ids:
                patch_one_customer(spec, h1_base, h2_base, input_dir)
    elif not only_cashier:
        for spec in mc.CHARACTERS:
            patch_one_customer(spec, h1_base, h2_base, input_dir)
        build_cashier(h1_base, h2_base, input_dir)
    else:
        build_cashier(h1_base, h2_base, input_dir)
    write_updated_manifest()


if __name__ == "__main__":
    main()
