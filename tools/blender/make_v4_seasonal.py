#!/usr/bin/env python3
"""Generate 20 modular seasonal dressing GLBs + poster_frame.glb in assets/seasonal/
plus assets/seasonal/manifest.json with exact measured sizes.

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/make_v4_seasonal.py

Conventions:
  - Metres, Blender +Z up / -Y front -> glTF +Y up / +Z front (export_yup=True)
  - Origin at bottom centre (minY == 0.0 in glTF)
  - <= 4 materials per GLB, <= 2,500 triangles per GLB
  - Modular garlands/buntings/arches exact 2.00 m width
  - Thin/translucent materials marked double_sided=True:
      bunting_fabric, cobweb_mat, foliage_leaf, lantern_glass,
      poster_canvas, ribbon_thin, banner_fabric
"""
import bpy
import bmesh
import json
import math
import os
import struct
import tempfile
from mathutils import Euler, Matrix, Vector

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_ROOT = os.path.join(REPO_ROOT, "assets", "seasonal")
CHALKBOARD_TEX_DEFAULT = os.path.join(tempfile.gettempdir(), "v4_chalkboard_bts.png")

DOUBLE_SIDED_MATS = {
    "bunting_fabric",
    "cobweb_mat",
    "foliage_leaf",
    "lantern_glass",
    "poster_canvas",
    "ribbon_thin",
    "banner_fabric",
}

MANIFEST_META = {
    "winter_christmas": {
        "label": "Winter & Christmas",
        "poster": "res://assets/seasonal/posters/poster_winter_christmas.png",
    },
    "spring_easter": {
        "label": "Spring & Easter",
        "poster": "res://assets/seasonal/posters/poster_spring_easter.png",
    },
    "halloween": {
        "label": "Halloween",
        "poster": "res://assets/seasonal/posters/poster_halloween.png",
    },
    "eid_ramadan": {
        "label": "Eid & Ramadan",
        "poster": "res://assets/seasonal/posters/poster_eid_ramadan.png",
    },
    "back_to_school": {
        "label": "Back to School",
        "poster": "res://assets/seasonal/posters/poster_back_to_school.png",
    },
}

COLLECTED_PROPS = {k: [] for k in MANIFEST_META}


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def srgb(hex_str, a=1.0):
    """Convert hex sRGB color to linear RGBA for Blender shader sockets."""
    h = hex_str.lstrip("#")
    vals = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        lin = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        vals.append(lin)
    return (vals[0], vals[1], vals[2], a)


def srgb_byte(hex_str, a=1.0):
    """Convert hex sRGB color to sRGB 0..1 RGBA (for sRGB image pixel arrays)."""
    h = hex_str.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
        a,
    )


def make_mat(name, color=(0.8, 0.8, 0.8, 1.0), metallic=0.0, roughness=0.55,
             alpha=1.0, emission=None, emission_strength=0.0, double_sided=False,
             packed_image=None, emit_image=None, emit_image_strength=0.0,
             metallic_image=None, roughness_image=None, image_path=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 0.99:
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    direct_img = packed_image
    if direct_img is None and image_path and os.path.exists(image_path):
        direct_img = bpy.data.images.load(image_path, check_existing=True)
        direct_img.pack()

    if direct_img is not None:
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = direct_img
        if packed_image is not None:
            ti.interpolation = "Closest"
        nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])
        if emit_image is None and emit_image_strength > 0.0:
            nt.links.new(ti.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emit_image_strength

    if emit_image is not None and emit_image_strength > 0.0:
        te = nt.nodes.new("ShaderNodeTexImage")
        te.image = emit_image
        te.interpolation = "Closest"
        nt.links.new(te.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit_image_strength

    if metallic_image is not None:
        tm = nt.nodes.new("ShaderNodeTexImage")
        tm.image = metallic_image
        tm.interpolation = "Closest"
        nt.links.new(tm.outputs["Color"], bsdf.inputs["Metallic"])

    if roughness_image is not None:
        tr = nt.nodes.new("ShaderNodeTexImage")
        tr.image = roughness_image
        tr.interpolation = "Closest"
        nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])

    return mat


def make_zone_atlas(prefix, zones):
    """Build tiny packed 8x8-per-zone horizontal strip images (albedo, metallic, roughness).
    zones: list of (hex_color, metallic_float, roughness_float)
    Returns (alb_img, met_img, rgh_img, n_zones)
    """
    zw = 8
    w = zw * len(zones)
    h = 8
    alb = bpy.data.images.new(f"{prefix}_alb", width=w, height=h)
    met = bpy.data.images.new(f"{prefix}_met", width=w, height=h)
    rgh = bpy.data.images.new(f"{prefix}_rgh", width=w, height=h)
    alb.colorspace_settings.name = "sRGB"
    met.colorspace_settings.name = "Non-Color"
    rgh.colorspace_settings.name = "Non-Color"
    pa, pm, pr = [], [], []
    for _y in range(h):
        for z_hex, z_met, z_rgh in zones:
            col = srgb_byte(z_hex)
            for _x in range(zw):
                pa.extend(col)
                pm.extend([z_met, z_met, z_met, 1.0])
                pr.extend([z_rgh, z_rgh, z_rgh, 1.0])
    alb.pixels.foreach_set(pa)
    met.pixels.foreach_set(pm)
    rgh.pixels.foreach_set(pr)
    alb.pack()
    met.pack()
    rgh.pack()
    return alb, met, rgh, len(zones)


def make_atlas_mat(name, zones, double_sided=False, emission=None, emission_strength=0.0, alpha=1.0):
    alb, met, rgh, n = make_zone_atlas(name, zones)
    mat = make_mat(name, packed_image=alb, metallic_image=met, roughness_image=rgh,
                   double_sided=double_sided, emission=emission,
                   emission_strength=emission_strength, alpha=alpha)
    return mat, n


def set_faces_zone(faces, bm, zone_idx, n_zones):
    uv_layer = bm.loops.layers.uv.verify()
    u = (zone_idx + 0.5) / float(n_zones)
    for f in faces:
        for loop in f.loops:
            loop[uv_layer].uv = (u, 0.5)


def set_box_uv(faces, bm, scale=1.0):
    uv_layer = bm.loops.layers.uv.verify()
    for f in faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def _tag_faces(faces, bm, mat_idx, zone=None, n_zones=1, smooth=False):
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    if zone is not None:
        set_faces_zone(faces, bm, zone, n_zones)
    return faces


def add_box(bm, cx, cy, cz, sx, sy, sz, mat_idx=0, zone=None, n_zones=1,
            bevel=0.0, rot_euler=None, smooth=False):
    prev_v = set(bm.verts)
    prev_f = set(bm.faces)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(sx, sy, sz) * 0.25),
                        segments=1, affect="EDGES", clamp_overlap=True)
    new_v = [v for v in bm.verts if v not in prev_v]
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=new_v)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=new_v)
    new_f = [f for f in bm.faces if f not in prev_f]
    return _tag_faces(new_f, bm, mat_idx, zone, n_zones, smooth=smooth)


def add_cyl(bm, cx, cy, cz, r, h, segs=12, mat_idx=0, zone=None, n_zones=1,
            rot_euler=None, r2=None, cap_ends=True, smooth=True):
    if r2 is None:
        r2 = r
    prev_f = set(bm.faces)
    res = bmesh.ops.create_cone(bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
                                radius1=r, radius2=r2, depth=h)
    verts = res["verts"]
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    new_f = [f for f in bm.faces if f not in prev_f]
    return _tag_faces(new_f, bm, mat_idx, zone, n_zones, smooth=smooth)


def add_sphere(bm, cx, cy, cz, rx, ry=None, rz=None, segs=10, rings=7,
               mat_idx=0, zone=None, n_zones=1, rot_euler=None, smooth=True):
    if ry is None:
        ry = rx
    if rz is None:
        rz = rx
    prev_f = set(bm.faces)
    res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=(rx, ry, rz), verts=verts)
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    new_f = [f for f in bm.faces if f not in prev_f]
    return _tag_faces(new_f, bm, mat_idx, zone, n_zones, smooth=smooth)


def add_tube_along(bm, pts, r, segs=6, mat_idx=0, zone=None, n_zones=1, closed=False, cap=True, smooth=True):
    """Sweep a circular cross-section along 3D polyline pts."""
    if len(pts) < 2:
        return []
    n_pts = len(pts)
    rings = []
    for i, p in enumerate(pts):
        p_vec = Vector(p)
        if closed:
            t = (Vector(pts[(i + 1) % n_pts]) - Vector(pts[(i - 1) % n_pts])).normalized()
        elif i == 0:
            t = (Vector(pts[1]) - p_vec).normalized()
        elif i == n_pts - 1:
            t = (p_vec - Vector(pts[-2])).normalized()
        else:
            t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        rr = r(i / max(1, n_pts - 1)) if callable(r) else r
        ring = []
        for s in range(segs):
            a = s * 2.0 * math.pi / segs
            pos = p_vec + (u * math.cos(a) + v * math.sin(a)) * rr
            ring.append(bm.verts.new(pos))
        rings.append(ring)

    faces = []
    lim = n_pts if closed else n_pts - 1
    for i in range(lim):
        r0 = rings[i]
        r1 = rings[(i + 1) % n_pts]
        for s in range(segs):
            sn = (s + 1) % segs
            faces.append(bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])))
    if cap and not closed:
        faces.append(bm.faces.new(rings[0][::-1]))
        faces.append(bm.faces.new(rings[-1]))
    return _tag_faces(faces, bm, mat_idx, zone, n_zones, smooth=smooth)


def add_extruded_poly_y(bm, pts_xz, cy, thickness, mat_idx=0, zone=None, n_zones=1, rot_euler=None, shift=(0, 0, 0)):
    """Extrude a 2D polygon in XZ plane along Y (thickness centered on cy)."""
    hy = thickness * 0.5
    v_f = [bm.verts.new((x, cy - hy, z)) for (x, z) in pts_xz]
    v_b = [bm.verts.new((x, cy + hy, z)) for (x, z) in pts_xz]
    verts = v_f + v_b
    faces = []
    faces.append(bm.faces.new(v_f))
    faces.append(bm.faces.new(v_b[::-1]))
    n = len(pts_xz)
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((v_f[i], v_b[i], v_b[j], v_f[j])))
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0, cy, 0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=verts)
    if shift != (0, 0, 0):
        bmesh.ops.translate(bm, vec=shift, verts=verts)
    return _tag_faces(faces, bm, mat_idx, zone, n_zones, smooth=False)


def add_thin_tri_y(bm, p0, p1, p2, cy, mat_idx=0, zone=None, n_zones=1):
    """Single thin triangle in XZ plane facing -Y (for pennants with doubleSided fabric)."""
    vs = [bm.verts.new((p[0], cy + (p[2] if len(p) > 2 else 0.0), p[1])) for p in (p0, p1, p2)]
    f = bm.faces.new(vs)
    return _tag_faces([f], bm, mat_idx, zone, n_zones, smooth=False)


def add_star_3d(bm, cx, cy, cz, r_out, r_in, points, thickness, mat_idx=0, zone=None, n_zones=1, rot_y=0.0):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.pi * 0.5 + rot_y + i * math.pi / points
        pts.append((cx + math.cos(a) * r, cz + math.sin(a) * r))
    return add_extruded_poly_y(bm, pts, cy, thickness, mat_idx=mat_idx, zone=zone, n_zones=n_zones)


def add_crescent_3d(bm, cx, cy, cz, r_out, thickness, mat_idx=0, zone=None, n_zones=1, segs=12, tilt=0.35):
    outer = []
    inner = []
    for i in range(segs + 1):
        t = i / segs
        a = -math.pi * 0.78 + t * math.pi * 1.56 + tilt
        ox = cx + math.cos(a) * r_out
        oz = cz + math.sin(a) * r_out
        outer.append((ox, oz))
        # Taper inner crescent smoothly from tips to widest middle
        mid_fac = math.sin(t * math.pi)
        r_cur = r_out * (1.0 - 0.36 * mid_fac)
        ix = cx + math.cos(a) * r_cur + math.cos(tilt) * (r_out * 0.24 * mid_fac)
        iz = cz + math.sin(a) * r_cur + math.sin(tilt) * (r_out * 0.24 * mid_fac)
        inner.append((ix, iz))
    pts = outer + inner[::-1]
    return add_extruded_poly_y(bm, pts, cy, thickness, mat_idx=mat_idx, zone=zone, n_zones=n_zones)


def normalize_bm(bm, target_w, target_h, target_d, fit_mode="exact"):
    """Center X/Y around 0, ground minZ at 0.0, and scale to target (W, H, D)."""
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    w, d, h = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    bmesh.ops.translate(bm, vec=(-cx, -cy, -min(zs)), verts=bm.verts)
    if fit_mode == "exact":
        sx = target_w / max(w, 1e-6)
        sy = target_d / max(d, 1e-6)
        sz = target_h / max(h, 1e-6)
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    elif fit_mode == "width_exact":
        s = target_w / max(w, 1e-6)
        bmesh.ops.scale(bm, vec=(s, s, s), verts=bm.verts)


def finish_mesh(name, bm, mats, parent=None, loc=(0, 0, 0)):
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    obj.location = loc
    if parent:
        obj.parent = parent
    return obj


def export_glb_and_record(rel_path, season_key=None, placement=None):
    full_path = os.path.join(OUT_ROOT, rel_path)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=full_path,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
    )
    # Inspect real exported GLB bytes for exact bounds, tris, materials, nodes
    with open(full_path, "rb") as fp:
        fp.read(12)
        clen, _ = struct.unpack("<II", fp.read(8))
        j = json.loads(fp.read(clen).decode("utf-8"))
    size_bytes = os.path.getsize(full_path)

    xs_min, xs_max = [], []
    ys_min, ys_max = [], []
    zs_min, zs_max = [], []
    tris = 0
    for mesh in j.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos_acc = j["accessors"][prim["attributes"]["POSITION"]]
            mn, mx = pos_acc["min"], pos_acc["max"]
            xs_min.append(mn[0]); xs_max.append(mx[0])
            ys_min.append(mn[1]); ys_max.append(mx[1])
            zs_min.append(mn[2]); zs_max.append(mx[2])
            if "indices" in prim:
                tris += j["accessors"][prim["indices"]]["count"] // 3
            else:
                tris += pos_acc["count"] // 3
    w = round(max(xs_max) - min(xs_min), 4)
    h = round(max(ys_max) - min(ys_min), 4)
    d = round(max(zs_max) - min(zs_min), 4)
    min_y = round(min(ys_min), 4)
    mat_names = [m["name"] for m in j.get("materials", [])]
    print(f"GLB {rel_path}: {w:.3f}x{h:.3f}x{d:.3f}m minY={min_y:.3f} tris={tris} mats={len(mat_names)}{mat_names} {size_bytes}B")
    if season_key and placement:
        COLLECTED_PROPS[season_key].append({
            "path": f"res://assets/seasonal/{rel_path}",
            "placement": placement,
            "size": [round(w, 2), round(h, 2), round(d, 2)],
        })


def add_bow(bm, cx, cy, cz, scale, mat_idx, zone, n_zones, rot_y=0.0):
    """Add a cute 3D ribbon bow centered at (cx, cy, cz) facing -Y."""
    s = scale
    # Knot
    add_sphere(bm, cx, cy, cz, 0.032 * s, 0.025 * s, 0.030 * s, segs=8, rings=5,
               mat_idx=mat_idx, zone=zone, n_zones=n_zones)
    # Left & right loops
    for side in (-1.0, 1.0):
        pts = [
            (cx, cz),
            (cx + side * 0.075 * s, cz + 0.055 * s),
            (cx + side * 0.120 * s, cz + 0.020 * s),
            (cx + side * 0.095 * s, cz - 0.032 * s),
        ]
        add_extruded_poly_y(bm, pts, cy, 0.028 * s, mat_idx=mat_idx, zone=zone, n_zones=n_zones)
        # Hanging tail
        tail = [
            (cx + side * 0.010 * s, cz - 0.012 * s),
            (cx + side * 0.042 * s, cz - 0.018 * s),
            (cx + side * 0.072 * s, cz - 0.145 * s),
            (cx + side * 0.044 * s, cz - 0.122 * s),
            (cx + side * 0.016 * s, cz - 0.140 * s),
        ]
        add_extruded_poly_y(bm, tail, cy - 0.008 * s, 0.012 * s, mat_idx=mat_idx, zone=zone, n_zones=n_zones)


# =====================================================================
# 1. WINTER & CHRISTMAS (4 GLBs)
# =====================================================================
def make_winter_tree():
    clear_scene()
    m_pine = make_mat("winter_foliage", srgb("#1D5E41"), roughness=0.80)
    m_base, n_base = make_atlas_mat("winter_planter", [
        ("#5A3B28", 0.0, 0.85),  # 0 bark
        ("#A62C2E", 0.0, 0.45),  # 1 red planter
        ("#D8AB46", 0.82, 0.28), # 2 gold rim
        ("#3B2B22", 0.0, 0.95),  # 3 soil
    ])
    m_orn, n_orn = make_atlas_mat("holiday_ornament", [
        ("#D63532", 0.65, 0.22), # 0 red bauble
        ("#E9BE4E", 0.88, 0.20), # 1 gold bauble/garland
        ("#3E8BC7", 0.68, 0.22), # 2 blue bauble
        ("#E5EDF0", 0.72, 0.20), # 3 silver bauble
    ])
    m_glow = make_mat("warm_glow", srgb("#FFE48A"), roughness=0.25,
                      emission=srgb("#FFCA55"), emission_strength=2.8)

    bm = bmesh.new()
    # Planter + gold rim + soil + trunk
    add_cyl(bm, 0, 0, 0.19, 0.20, 0.38, segs=12, r2=0.26, mat_idx=1, zone=1, n_zones=n_base, smooth=False)
    add_cyl(bm, 0, 0, 0.385, 0.275, 0.04, segs=12, r2=0.275, mat_idx=1, zone=2, n_zones=n_base)
    add_cyl(bm, 0, 0, 0.37, 0.23, 0.02, segs=12, mat_idx=1, zone=3, n_zones=n_base, smooth=False)
    add_cyl(bm, 0, 0, 0.48, 0.068, 0.24, segs=10, mat_idx=1, zone=0, n_zones=n_base)

    # 4 layered solid pine tiers
    tiers = [
        (0.76, 0.54, 0.22, 0.50),
        (1.10, 0.46, 0.18, 0.46),
        (1.42, 0.36, 0.12, 0.42),
        (1.72, 0.25, 0.02, 0.38),
    ]
    for zc, r1, r2, hh in tiers:
        add_cyl(bm, 0, 0, zc, r1, hh, segs=14, r2=r2, mat_idx=0, smooth=False)

    # Spiral golden garland around lower 3 tiers
    gar_pts = []
    for i in range(44):
        t = i / 43.0
        z = 0.58 + t * 1.12
        ang = t * math.pi * 6.0
        rad = (0.50 * (1.0 - t) + 0.18 * t) + 0.032
        gar_pts.append((math.cos(ang) * rad, math.sin(ang) * rad, z))
    add_tube_along(bm, gar_pts, 0.015, segs=5, mat_idx=2, zone=1, n_zones=n_orn)

    # Colorful baubles & tiny warm fairy lights
    for idx in range(20):
        t = idx / 19.0
        z = 0.60 + t * 1.06
        ang = idx * 2.39996
        rad = (0.51 * (1.0 - t) + 0.17 * t) + 0.024
        bx, by = math.cos(ang) * rad, math.sin(ang) * rad
        if idx % 3 == 0:
            add_sphere(bm, bx, by, z, 0.022, segs=6, rings=4, mat_idx=3)
        else:
            add_sphere(bm, bx, by, z, 0.038, segs=8, rings=5, mat_idx=2, zone=idx % 4, n_zones=n_orn)

    # Glowing 3D star finial
    add_star_3d(bm, 0, 0, 1.98, 0.125, 0.052, 5, 0.045, mat_idx=3)

    normalize_bm(bm, 1.10, 2.10, 1.10, fit_mode="exact")
    finish_mesh("winter_tree", bm, [m_pine, m_base, m_orn, m_glow])
    export_glb_and_record("winter/winter_tree.glb", "winter_christmas", "floor")


def make_winter_wreath():
    clear_scene()
    m_pine = make_mat("winter_foliage", srgb("#1E6142"), roughness=0.78)
    m_orn, n_orn = make_atlas_mat("holiday_ornament", [
        ("#C92D30", 0.12, 0.45), # 0 red bow/berries
        ("#E9BE4E", 0.85, 0.24), # 1 gold berries
    ])
    m_glow = make_mat("warm_glow", srgb("#FFE48A"), roughness=0.25,
                      emission=srgb("#FFC94D"), emission_strength=2.6)

    bm = bmesh.new()
    R = 0.25
    cz = 0.325
    # Chunky evergreen ring built from overlapping faceted segments
    n_seg = 18
    for i in range(n_seg):
        a = i * 2.0 * math.pi / n_seg
        px = math.cos(a) * R
        pz = cz + math.sin(a) * R
        add_box(bm, px, 0.0, pz, 0.105, 0.092, 0.095, mat_idx=0, bevel=0.015,
                rot_euler=(0.0, a + 0.35, 0.0))
    # Berries & fairy lights facing -Y (front +Z)
    for i in range(12):
        a = i * 2.0 * math.pi / 12.0 + 0.15
        px = math.cos(a) * (R + (0.02 if i % 2 == 0 else -0.02))
        pz = cz + math.sin(a) * (R + (0.02 if i % 2 == 0 else -0.02))
        if i % 3 == 0:
            add_sphere(bm, px, -0.055, pz, 0.016, segs=6, rings=4, mat_idx=2)
        else:
            add_sphere(bm, px, -0.055, pz, 0.019, segs=6, rings=4, mat_idx=1,
                       zone=i % 2, n_zones=n_orn)
    # Festive top bow
    add_bow(bm, 0.0, -0.056, cz + R + 0.005, 1.05, mat_idx=1, zone=0, n_zones=n_orn)

    normalize_bm(bm, 0.65, 0.65, 0.14, fit_mode="exact")
    finish_mesh("winter_wreath", bm, [m_pine, m_orn, m_glow])
    export_glb_and_record("winter/winter_wreath.glb", "winter_christmas", "wall")


def make_winter_garland():
    clear_scene()
    m_pine = make_mat("winter_foliage", srgb("#1D6040"), roughness=0.80)
    m_orn, n_orn = make_atlas_mat("holiday_ornament", [
        ("#C92D30", 0.12, 0.45), # 0 red bow
        ("#E9BE4E", 0.85, 0.24), # 1 gold berry
    ])
    m_glow = make_mat("warm_glow", srgb("#FFE48A"), roughness=0.25,
                      emission=srgb("#FFC94D"), emission_strength=2.8)

    bm = bmesh.new()
    n = 18
    for i in range(n):
        t = i / (n - 1)
        x = -0.96 + t * 1.92
        sag = 0.19 * math.sin(t * math.pi)
        z = 0.30 - sag
        thick = 0.115 + 0.045 * math.sin(t * math.pi)
        add_box(bm, x, 0.0, z, 0.15, thick, thick * 0.92, mat_idx=0, bevel=0.022,
                rot_euler=(0.0, (t - 0.5) * 0.6, 0.0))
        if i % 2 == 1:
            add_sphere(bm, x, -thick * 0.55, z - 0.02, 0.019, segs=6, rings=4, mat_idx=2)
        if i % 3 == 0:
            add_sphere(bm, x, -thick * 0.55, z + 0.02, 0.020, segs=6, rings=4, mat_idx=1, zone=1, n_zones=n_orn)
    # Center & side bows
    for bx, bz, sc in [(-0.90, 0.28, 0.72), (0.0, 0.13, 0.95), (0.90, 0.28, 0.72)]:
        add_bow(bm, bx, -0.075, bz, sc, mat_idx=1, zone=0, n_zones=n_orn)

    normalize_bm(bm, 2.00, 0.38, 0.18, fit_mode="exact")
    finish_mesh("winter_garland", bm, [m_pine, m_orn, m_glow])
    export_glb_and_record("winter/winter_garland.glb", "winter_christmas", "ceiling_2m")


def make_winter_gift_stack():
    clear_scene()
    m_wrap, n_wrap = make_atlas_mat("gift_wrap", [
        ("#C63232", 0.0, 0.48),  # 0 red
        ("#226845", 0.0, 0.48),  # 1 green
        ("#F0E4CC", 0.0, 0.52),  # 2 cream
        ("#234F80", 0.0, 0.48),  # 3 navy
    ])
    m_rib, n_rib = make_atlas_mat("ribbon_thin", [
        ("#E9BE4E", 0.80, 0.28), # 0 gold
        ("#C63232", 0.05, 0.40), # 1 red
        ("#F4ECDC", 0.05, 0.42), # 2 cream
    ], double_sided=True)

    bm = bmesh.new()

    def add_gift(cx, cy, z_bot, sx, sy, sz, wrap_z, rib_z, yaw=0.0, with_bow=True):
        zc = z_bot + sz * 0.5
        add_box(bm, cx, cy, zc, sx, sy, sz, mat_idx=0, zone=wrap_z, n_zones=n_wrap, bevel=0.012, rot_euler=(0, 0, yaw))
        # Lid
        add_box(bm, cx, cy, z_bot + sz - 0.025, sx + 0.024, sy + 0.024, 0.055, mat_idx=0, zone=wrap_z,
                n_zones=n_wrap, bevel=0.008, rot_euler=(0, 0, yaw))
        # Crossed ribbons
        add_box(bm, cx, cy, zc + 0.004, sx + 0.032, 0.044, sz + 0.014, mat_idx=1, zone=rib_z,
                n_zones=n_rib, rot_euler=(0, 0, yaw))
        add_box(bm, cx, cy, zc + 0.004, 0.044, sy + 0.032, sz + 0.014, mat_idx=1, zone=rib_z,
                n_zones=n_rib, rot_euler=(0, 0, yaw))
        if with_bow:
            top_z = z_bot + sz + 0.02
            add_sphere(bm, cx, cy, top_z, 0.024, segs=7, rings=5, mat_idx=1, zone=rib_z, n_zones=n_rib)
            for ang in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
                lx = cx + math.cos(ang + yaw) * 0.045
                ly = cy + math.sin(ang + yaw) * 0.045
                add_sphere(bm, lx, ly, top_z + 0.018, 0.042, 0.022, 0.022, segs=7, rings=4,
                           mat_idx=1, zone=rib_z, n_zones=n_rib, rot_euler=(0, 0, ang + yaw))

    add_gift(-0.15, 0.02, 0.0, 0.36, 0.34, 0.32, 0, 0, yaw=0.08, with_bow=False)
    add_gift(0.20, -0.05, 0.0, 0.28, 0.28, 0.26, 1, 2, yaw=-0.16, with_bow=True)
    add_gift(-0.14, 0.02, 0.32, 0.26, 0.25, 0.19, 2, 1, yaw=-0.12, with_bow=False)
    add_gift(-0.14, 0.01, 0.51, 0.16, 0.16, 0.12, 3, 0, yaw=0.28, with_bow=True)

    normalize_bm(bm, 0.75, 0.65, 0.60, fit_mode="exact")
    finish_mesh("winter_gift_stack", bm, [m_wrap, m_rib])
    export_glb_and_record("winter/winter_gift_stack.glb", "winter_christmas", "floor")


# =====================================================================
# 2. SPRING & EASTER (4 GLBs)
# =====================================================================
def make_spring_flower_arch():
    clear_scene()
    m_wood = make_mat("arch_wood", srgb("#F0EAE0"), roughness=0.58)
    m_leaf = make_mat("foliage_leaf", srgb("#4D9A62"), roughness=0.72, double_sided=True)
    m_flw, n_flw = make_atlas_mat("spring_blossom", [
        ("#F288A8", 0.0, 0.55), # 0 pink
        ("#F7CF58", 0.0, 0.55), # 1 yellow
        ("#BFA2EB", 0.0, 0.55), # 2 lavender
        ("#F5A462", 0.0, 0.55), # 3 peach
    ])

    bm = bmesh.new()
    # Twin side trellis columns with grounded plinth feet
    for side in (-1.0, 1.0):
        px = side * 0.90
        add_box(bm, px, 0.0, 0.06, 0.20, 0.30, 0.12, mat_idx=0, bevel=0.01)
        for dy in (-0.11, 0.11):
            add_box(bm, px, dy, 0.88, 0.055, 0.055, 1.62, mat_idx=0, bevel=0.006)
        for rz in (0.42, 0.78, 1.14, 1.50):
            add_box(bm, px, 0.0, rz, 0.032, 0.22, 0.032, mat_idx=0)
        # Foliage & blossoms climbing columns
        for k in range(6):
            fz = 0.55 + k * 0.21
            add_sphere(bm, px + side * 0.03, (0.09 if k % 2 == 0 else -0.09), fz,
                       0.095, 0.085, 0.095, segs=6, rings=3, mat_idx=1)
            add_sphere(bm, px - side * 0.01, (-0.12 if k % 2 == 0 else 0.12), fz + 0.05,
                       0.062, 0.062, 0.062, segs=5, rings=3, mat_idx=2, zone=k % n_flw, n_zones=n_flw)

    # Overhead arch rails (front/back)
    n_arc = 13
    for dy in (-0.11, 0.11):
        pts = [(math.cos(math.pi - i * math.pi / (n_arc - 1)) * 0.90,
                dy,
                1.66 + math.sin(i * math.pi / (n_arc - 1)) * 0.76) for i in range(n_arc)]
        add_tube_along(bm, pts, 0.028, segs=5, mat_idx=0)
    # Cross slats & lush arch garland
    for i in range(n_arc):
        t = i / (n_arc - 1)
        a = math.pi - t * math.pi
        ax = math.cos(a) * 0.90
        az = 1.66 + math.sin(a) * 0.76
        if i % 2 == 0:
            add_box(bm, ax, 0.0, az, 0.028, 0.24, 0.028, mat_idx=0)
        add_sphere(bm, ax, (0.04 if i % 2 == 0 else -0.04), az + 0.02, 0.11, 0.12, 0.095, segs=6, rings=3, mat_idx=1)
        if i % 2 == 1 or i == n_arc // 2:
            add_sphere(bm, ax, -0.11, az + 0.03, 0.072, 0.068, 0.072, segs=5, rings=3,
                       mat_idx=2, zone=i % n_flw, n_zones=n_flw)
            add_sphere(bm, ax, 0.11, az + 0.01, 0.062, 0.058, 0.062, segs=5, rings=3,
                       mat_idx=2, zone=(i + 2) % n_flw, n_zones=n_flw)

    normalize_bm(bm, 2.00, 2.50, 0.35, fit_mode="exact")
    finish_mesh("spring_flower_arch", bm, [m_wood, m_leaf, m_flw])
    export_glb_and_record("spring/spring_flower_arch.glb", "spring_easter", "floor")


def make_spring_planter():
    clear_scene()
    m_wood, n_wood = make_atlas_mat("wood_slat", [
        ("#B98450", 0.0, 0.80), # 0 cedar slats
        ("#8B5F38", 0.0, 0.85), # 1 dark trim/posts
        ("#3E2D20", 0.0, 0.96), # 2 dark soil
    ])
    m_leaf = make_mat("foliage_leaf", srgb("#4B9C5D"), roughness=0.70, double_sided=True)
    m_flw, n_flw = make_atlas_mat("spring_blossom", [
        ("#EE6D92", 0.0, 0.50), # 0 pink tulip
        ("#F5C83B", 0.0, 0.50), # 1 yellow daffodil
        ("#F28A49", 0.0, 0.50), # 2 coral tulip
        ("#B48CE6", 0.0, 0.50), # 3 purple tulip
    ])

    bm = bmesh.new()
    # Planter box + corner posts + trim + soil
    add_box(bm, 0, 0, 0.18, 0.84, 0.36, 0.36, mat_idx=0, zone=0, n_zones=n_wood, bevel=0.01)
    for sx in (-0.42, 0.42):
        for sy in (-0.18, 0.18):
            add_box(bm, sx, sy, 0.20, 0.055, 0.055, 0.40, mat_idx=0, zone=1, n_zones=n_wood, bevel=0.006)
    add_box(bm, 0, 0, 0.38, 0.90, 0.42, 0.04, mat_idx=0, zone=1, n_zones=n_wood, bevel=0.008)
    add_box(bm, 0, 0, 0.36, 0.80, 0.32, 0.04, mat_idx=0, zone=2, n_zones=n_wood)

    # 8 tulips & daffodils with stems and strap leaves
    spots = [
        (-0.30, -0.06, 0.28, 0), (-0.18, 0.06, 0.34, 1), (-0.06, -0.07, 0.30, 2),
        (0.06, 0.06, 0.36, 3), (0.18, -0.06, 0.31, 0), (0.30, 0.05, 0.33, 1),
        (-0.24, 0.02, 0.25, 3), (0.24, 0.01, 0.26, 2),
    ]
    for fx, fy, fh, fz in spots:
        add_cyl(bm, fx, fy, 0.38 + fh * 0.5, 0.010, fh, segs=6, mat_idx=1)
        # Strap leaves
        for side in (-1, 1):
            add_box(bm, fx + side * 0.026, fy, 0.46, 0.032, 0.008, 0.16, mat_idx=1,
                    rot_euler=(0.0, side * 0.35, 0.0))
        # Flower cup
        add_cyl(bm, fx, fy, 0.38 + fh + 0.03, 0.028, 0.085, segs=7, r2=0.052, mat_idx=2, zone=fz, n_zones=n_flw)

    normalize_bm(bm, 0.90, 0.75, 0.42, fit_mode="exact")
    finish_mesh("spring_planter", bm, [m_wood, m_leaf, m_flw])
    export_glb_and_record("spring/spring_planter.glb", "spring_easter", "floor")


def _make_bunting(filename, season_key, colors, target_h, bat_alternating=False):
    clear_scene()
    m_rope = make_mat("rope_cord", srgb("#59493C" if not bat_alternating else "#2B2430"), roughness=0.90)
    m_fab, n_fab = make_atlas_mat("bunting_fabric", [(c, 0.0, 0.78) for c in colors], double_sided=True)

    bm = bmesh.new()
    n_flags = 9
    rope_pts = [(-1.0 + (i / 24.0) * 2.0, 0.0, target_h - 0.11 * math.sin((i / 24.0) * math.pi)) for i in range(25)]
    add_tube_along(bm, rope_pts, 0.011, segs=5, mat_idx=0)
    for k in range(n_flags):
        t0 = 0.04 + k * (0.92 / n_flags)
        t1 = t0 + (0.92 / n_flags) * 0.88
        tm = 0.5 * (t0 + t1)
        x0, z0 = -1.0 + t0 * 2.0, target_h - 0.11 * math.sin(t0 * math.pi)
        x1, z1 = -1.0 + t1 * 2.0, target_h - 0.11 * math.sin(t1 * math.pi)
        xm, zm = -1.0 + tm * 2.0, target_h - 0.11 * math.sin(tm * math.pi) - 0.25
        if bat_alternating and k % 2 == 1:
            # Cute stylized bat silhouette
            y_b = -0.006
            pts = [
                (xm, z0 - 0.02), (xm - 0.035, z0 - 0.07), (xm - 0.095, z0 - 0.08),
                (xm - 0.11, z0 - 0.15), (xm - 0.055, z0 - 0.14), (xm - 0.028, z0 - 0.19),
                (xm, z0 - 0.155),
                (xm + 0.028, z0 - 0.19), (xm + 0.055, z0 - 0.14), (xm + 0.11, z0 - 0.15),
                (xm + 0.095, z0 - 0.08), (xm + 0.035, z0 - 0.07),
            ]
            add_extruded_poly_y(bm, pts, y_b, 0.014, mat_idx=1, zone=0, n_zones=n_fab)
        else:
            add_thin_tri_y(bm, (x0, z0), (x1, z1), (xm, zm), 0.0, mat_idx=1, zone=k % n_fab, n_zones=n_fab)

    normalize_bm(bm, 2.00, target_h, 0.08, fit_mode="exact")
    finish_mesh(os.path.splitext(os.path.basename(filename))[0], bm, [m_rope, m_fab])
    export_glb_and_record(filename, season_key, "ceiling_2m")


def make_spring_bunting():
    _make_bunting("spring/spring_bunting.glb", "spring_easter",
                  ["#F49CB5", "#F9D66B", "#7ED6B2", "#BFA6E8", "#8DC8F2"], 0.36)


def make_spring_easter_display():
    clear_scene()
    m_wood, n_wood = make_atlas_mat("wicker_wood", [
        ("#C99052", 0.0, 0.78), # 0 wicker basket
        ("#9A6533", 0.0, 0.85), # 1 dark wicker rim / stand
        ("#DFBA8A", 0.0, 0.82), # 2 crate legs
    ])
    m_straw = make_mat("foliage_leaf", srgb("#63B06B"), roughness=0.85, double_sided=True)
    m_egg, n_egg = make_atlas_mat("easter_egg", [
        ("#F49CB5", 0.0, 0.34), # 0 pink
        ("#F9D66B", 0.0, 0.34), # 1 yellow
        ("#8DC8F2", 0.0, 0.34), # 2 sky blue
        ("#BFA6E8", 0.0, 0.34), # 3 lavender
        ("#7ED6B2", 0.0, 0.34), # 4 mint
    ])
    m_rib = make_mat("ribbon_thin", srgb("#EE6E8F"), roughness=0.45, double_sided=True)

    bm = bmesh.new()
    # Small wooden display stool/crate
    add_box(bm, 0, 0, 0.14, 0.56, 0.44, 0.28, mat_idx=0, zone=2, n_zones=n_wood, bevel=0.014)
    # Woven wicker basket on top
    add_cyl(bm, 0, 0, 0.41, 0.21, 0.26, segs=14, r2=0.29, mat_idx=0, zone=0, n_zones=n_wood, smooth=False)
    add_cyl(bm, 0, 0, 0.545, 0.30, 0.045, segs=14, mat_idx=0, zone=1, n_zones=n_wood)
    # Green straw mound
    add_sphere(bm, 0, 0, 0.53, 0.26, 0.22, 0.08, segs=10, rings=5, mat_idx=1)
    # Overhead arched wicker handle
    h_pts = [(math.cos(math.pi - i * math.pi / 12) * 0.27, 0.0,
              0.54 + math.sin(i * math.pi / 12) * 0.30) for i in range(13)]
    add_tube_along(bm, h_pts, 0.022, segs=6, mat_idx=0, zone=1, n_zones=n_wood)
    # 7 painted Easter eggs nestled in straw
    eggs = [
        (0.0, 0.0, 0.62, 0.068, 0.095, 0, (0.08, -0.06, 0.0)),
        (-0.12, -0.06, 0.60, 0.062, 0.085, 1, (0.20, 0.18, 0.0)),
        (0.12, -0.05, 0.60, 0.062, 0.086, 2, (-0.18, 0.12, 0.0)),
        (-0.10, 0.09, 0.59, 0.060, 0.082, 3, (0.14, -0.22, 0.0)),
        (0.10, 0.08, 0.59, 0.060, 0.084, 4, (-0.16, -0.18, 0.0)),
        (-0.02, -0.13, 0.58, 0.056, 0.078, 3, (0.28, 0.05, 0.0)),
        (0.04, 0.13, 0.58, 0.056, 0.076, 1, (-0.24, 0.08, 0.0)),
    ]
    for ex, ey, ez, rx, rz, ez_i, erot in eggs:
        add_sphere(bm, ex, ey, ez, rx, rx, rz, segs=9, rings=6, mat_idx=2, zone=ez_i, n_zones=n_egg, rot_euler=erot)
    # Big front coral ribbon bow
    add_bow(bm, 0.0, -0.29, 0.54, 1.05, mat_idx=3, zone=0, n_zones=1)

    normalize_bm(bm, 0.70, 0.85, 0.55, fit_mode="exact")
    finish_mesh("spring_easter_display", bm, [m_wood, m_straw, m_egg, m_rib])
    export_glb_and_record("spring/spring_easter_display.glb", "spring_easter", "floor")


# =====================================================================
# 3. HALLOWEEN (4 GLBs)
# =====================================================================
def _add_jack_o_lantern(bm, cx, cy, z_bot, r, h, rind_mat, rind_z, n_rind, stem_mat, stem_z, n_stem,
                        glow_mat, yaw=0.0):
    zc = z_bot + h * 0.5
    # Ribbed pumpkin body (flattened sphere)
    add_sphere(bm, cx, cy, zc, r, r, h * 0.5, segs=12, rings=7, mat_idx=rind_mat, zone=rind_z,
               n_zones=n_rind, rot_euler=(0, 0, yaw))
    # Stem
    add_cyl(bm, cx, cy, z_bot + h + 0.025 * (h / 0.3), r * 0.16, 0.09 * (h / 0.3),
            segs=7, r2=r * 0.11, mat_idx=stem_mat, zone=stem_z, n_zones=n_stem,
            rot_euler=(0.15, 0.1, yaw), smooth=False)
    # Glowing carved triangular eyes & grin on front (-Y rotated by yaw)
    fy = -r * 0.96
    c, s = math.cos(yaw), math.sin(yaw)

    def place_tri(lx, lz, w, hh):
        pts = [(lx - w * 0.5, lz - hh * 0.4), (lx + w * 0.5, lz - hh * 0.4), (lx, lz + hh * 0.6)]
        add_extruded_poly_y(bm, pts, fy, 0.03 * (r / 0.2), mat_idx=glow_mat,
                            rot_euler=(0, 0, yaw), shift=(cx, cy, zc))

    place_tri(-r * 0.34, h * 0.12, r * 0.30, h * 0.22)
    place_tri(r * 0.34, h * 0.12, r * 0.30, h * 0.22)
    place_tri(0.0, -h * 0.01, r * 0.18, h * 0.14)
    # Grin bar
    gx = cx - (-fy) * s
    gy = cy + fy * c
    add_box(bm, gx, gy, zc - h * 0.18, r * 0.72, 0.032, h * 0.14, mat_idx=glow_mat, rot_euler=(0, 0, yaw))


def make_halloween_pumpkin_cluster():
    clear_scene()
    m_base, n_base = make_atlas_mat("halloween_base", [
        ("#6E4F33", 0.0, 0.88), # 0 weathered crate
        ("#D4A843", 0.0, 0.92), # 1 hay tufts
        ("#3B6334", 0.0, 0.82), # 2 pumpkin stems
    ])
    m_rind, n_rind = make_atlas_mat("pumpkin_rind", [
        ("#EB6B15", 0.0, 0.58), # 0 bright orange
        ("#CC500E", 0.0, 0.60), # 1 deep orange
        ("#F28529", 0.0, 0.56), # 2 amber orange
    ])
    m_glow = make_mat("pumpkin_glow", srgb("#FFE375"), roughness=0.35,
                      emission=srgb("#FFB829"), emission_strength=3.6)

    bm = bmesh.new()
    # Rustic wooden crate base + golden hay layer
    add_box(bm, 0, 0, 0.09, 0.78, 0.62, 0.18, mat_idx=0, zone=0, n_zones=n_base, bevel=0.012)
    add_box(bm, 0, 0, 0.19, 0.82, 0.66, 0.045, mat_idx=0, zone=1, n_zones=n_base, bevel=0.01)

    _add_jack_o_lantern(bm, 0.0, 0.04, 0.21, 0.22, 0.34, 1, 0, n_rind, 0, 2, n_base, 2, yaw=0.0)
    _add_jack_o_lantern(bm, -0.25, -0.10, 0.21, 0.15, 0.24, 1, 1, n_rind, 0, 2, n_base, 2, yaw=-0.35)
    _add_jack_o_lantern(bm, 0.24, -0.08, 0.21, 0.14, 0.22, 1, 2, n_rind, 0, 2, n_base, 2, yaw=0.38)

    normalize_bm(bm, 0.85, 0.58, 0.70, fit_mode="exact")
    finish_mesh("halloween_pumpkin_cluster", bm, [m_base, m_rind, m_glow])
    export_glb_and_record("halloween/halloween_pumpkin_cluster.glb", "halloween", "floor")


def make_halloween_bunting():
    _make_bunting("halloween/halloween_bunting.glb", "halloween",
                  ["#1F1926", "#EB6E1A", "#562E75", "#EB6E1A"], 0.40, bat_alternating=True)


def make_halloween_arch_pillar():
    clear_scene()
    m_hay, n_hay = make_atlas_mat("hay_bale", [
        ("#D2A442", 0.0, 0.94), # 0 golden straw
        ("#5C3F28", 0.0, 0.88), # 1 twine / post
        ("#3B6334", 0.0, 0.82), # 2 stem
    ])
    m_rind, n_rind = make_atlas_mat("pumpkin_rind", [
        ("#EB6B15", 0.0, 0.58),
        ("#C94E0B", 0.0, 0.60),
    ])
    m_iron = make_mat("iron_dark", srgb("#232226"), metallic=0.82, roughness=0.42)
    m_glow = make_mat("pumpkin_glow", srgb("#FFE375"), roughness=0.30,
                      emission=srgb("#FFA824"), emission_strength=3.6)

    bm = bmesh.new()
    # Stacked twin hay bales with dark twine bands
    add_box(bm, 0, 0, 0.20, 0.52, 0.48, 0.40, mat_idx=0, zone=0, n_zones=n_hay, bevel=0.03)
    add_box(bm, 0, 0, 0.56, 0.46, 0.42, 0.34, mat_idx=0, zone=0, n_zones=n_hay, bevel=0.025, rot_euler=(0, 0, 0.14))
    for sx in (-0.14, 0.14):
        add_box(bm, sx, 0, 0.20, 0.022, 0.49, 0.41, mat_idx=0, zone=1, n_zones=n_hay)
        add_box(bm, sx * 0.9, 0, 0.56, 0.022, 0.43, 0.35, mat_idx=0, zone=1, n_zones=n_hay, rot_euler=(0, 0, 0.14))

    # Stacked pumpkins on top of bales
    _add_jack_o_lantern(bm, 0.0, 0.0, 0.72, 0.20, 0.31, 1, 0, n_rind, 0, 2, n_hay, 3, yaw=0.0)
    _add_jack_o_lantern(bm, 0.0, 0.0, 1.02, 0.145, 0.23, 1, 1, n_rind, 0, 2, n_hay, 3, yaw=-0.18)

    # Rear wrought-iron post + overhanging lantern hook
    add_cyl(bm, 0.0, 0.18, 1.25, 0.026, 1.12, segs=8, mat_idx=2)
    add_tube_along(bm, [(0.0, 0.18, 1.78), (0.0, 0.05, 1.84), (0.0, -0.10, 1.78)], 0.018, segs=6, mat_idx=2)
    # Hanging amber lantern
    add_cyl(bm, 0.0, -0.10, 1.72, 0.01, 0.10, segs=6, mat_idx=2)
    add_cyl(bm, 0.0, -0.10, 1.65, 0.075, 0.05, segs=6, r2=0.02, mat_idx=2, smooth=False)
    add_cyl(bm, 0.0, -0.10, 1.54, 0.068, 0.17, segs=6, mat_idx=3, smooth=False)
    add_cyl(bm, 0.0, -0.10, 1.44, 0.080, 0.035, segs=6, mat_idx=2, smooth=False)

    normalize_bm(bm, 0.55, 1.85, 0.55, fit_mode="exact")
    finish_mesh("halloween_arch_pillar", bm, [m_hay, m_rind, m_iron, m_glow])
    export_glb_and_record("halloween/halloween_arch_pillar.glb", "halloween", "floor")


def make_halloween_cobweb_corner():
    clear_scene()
    m_web = make_mat("cobweb_mat", srgb("#ECE7F2"), roughness=0.85, alpha=0.88, double_sided=True)
    m_spi, n_spi = make_atlas_mat("spider_black", [
        ("#1E1A22", 0.05, 0.35), # 0 glossy dark spider
        ("#F57A20", 0.0, 0.30),  # 1 tiny orange eyes
    ])

    bm = bmesh.new()
    ox, oz = -0.37, 0.74
    rad = 0.68
    n_spokes = 6
    angles = [-(math.pi * 0.5) * (i / (n_spokes - 1)) for i in range(n_spokes)]
    for a in angles:
        add_tube_along(bm, [(ox, 0.0, oz), (ox + math.cos(a) * rad, 0.0, oz + math.sin(a) * rad)],
                       0.008, segs=4, mat_idx=0)
    for frac in (0.24, 0.46, 0.68, 0.90):
        pts = []
        for i in range(n_spokes - 1):
            a0, a1 = angles[i], angles[i + 1]
            am = 0.5 * (a0 + a1)
            pts.append((ox + math.cos(a0) * rad * frac, 0.0, oz + math.sin(a0) * rad * frac))
            pts.append((ox + math.cos(am) * rad * (frac * 0.88), 0.0, oz + math.sin(am) * rad * (frac * 0.88)))
        pts.append((ox + math.cos(angles[-1]) * rad * frac, 0.0, oz + math.sin(angles[-1]) * rad * frac))
        add_tube_along(bm, pts, 0.007, segs=4, mat_idx=0)

    # Silk thread + cute chunky low-poly spider
    sx, sz = 0.08, 0.22
    add_tube_along(bm, [(sx, 0.0, 0.56), (sx, -0.005, sz + 0.05)], 0.005, segs=4, mat_idx=0)
    add_sphere(bm, sx, -0.01, sz + 0.025, 0.042, 0.032, 0.048, segs=8, rings=5, mat_idx=1, zone=0, n_zones=n_spi)
    add_sphere(bm, sx, -0.012, sz - 0.028, 0.028, 0.024, 0.028, segs=7, rings=5, mat_idx=1, zone=0, n_zones=n_spi)
    for side in (-1, 1):
        add_sphere(bm, sx + side * 0.011, -0.032, sz - 0.030, 0.007, segs=5, rings=3, mat_idx=1, zone=1, n_zones=n_spi)
        for li in range(4):
            a_leg = -0.5 + li * 0.36
            p0 = (sx + side * 0.022, -0.01, sz - 0.01 + li * 0.012)
            p1 = (sx + side * 0.068, -0.018, sz + math.sin(a_leg) * 0.045)
            p2 = (sx + side * 0.092, -0.01, sz + math.sin(a_leg) * 0.075 - 0.025)
            add_tube_along(bm, [p0, p1, p2], 0.006, segs=4, mat_idx=1, zone=0, n_zones=n_spi)

    normalize_bm(bm, 0.75, 0.75, 0.06, fit_mode="exact")
    finish_mesh("halloween_cobweb_corner", bm, [m_web, m_spi])
    export_glb_and_record("halloween/halloween_cobweb_corner.glb", "halloween", "wall")


# =====================================================================
# 4. EID & RAMADAN (4 GLBs)
# =====================================================================
def _add_fanous_body(bm, cx, cy, z_bot, scale, brass_m, glass_m, teal_m):
    s = scale
    # Stepped pedestal base
    add_cyl(bm, cx, cy, z_bot + 0.025 * s, 0.115 * s, 0.05 * s, segs=8, r2=0.088 * s, mat_idx=teal_m, smooth=False)
    add_cyl(bm, cx, cy, z_bot + 0.065 * s, 0.100 * s, 0.03 * s, segs=8, mat_idx=brass_m, smooth=False)
    # Glowing octagonal glass body
    add_cyl(bm, cx, cy, z_bot + 0.19 * s, 0.082 * s, 0.22 * s, segs=8, r2=0.112 * s, mat_idx=glass_m, smooth=False)
    # 8 slender brass corner struts
    for i in range(8):
        a = i * 2.0 * math.pi / 8.0
        p0 = (cx + math.cos(a) * 0.086 * s, cy + math.sin(a) * 0.086 * s, z_bot + 0.08 * s)
        p1 = (cx + math.cos(a) * 0.116 * s, cy + math.sin(a) * 0.116 * s, z_bot + 0.30 * s)
        add_tube_along(bm, [p0, p1], 0.008 * s, segs=4, mat_idx=brass_m)
    # Crown rim + teal dome + crescent finial
    add_cyl(bm, cx, cy, z_bot + 0.315 * s, 0.132 * s, 0.035 * s, segs=8, mat_idx=brass_m, smooth=False)
    add_cyl(bm, cx, cy, z_bot + 0.37 * s, 0.112 * s, 0.085 * s, segs=8, r2=0.048 * s, mat_idx=teal_m, smooth=False)
    add_cyl(bm, cx, cy, z_bot + 0.425 * s, 0.038 * s, 0.03 * s, segs=8, mat_idx=brass_m)
    add_crescent_3d(bm, cx, cy, z_bot + 0.49 * s, 0.050 * s, 0.016 * s, mat_idx=brass_m)


def make_eid_lantern_hanging():
    clear_scene()
    m_brass = make_mat("brass_gold", srgb("#DFB24C"), metallic=0.88, roughness=0.26)
    m_glass = make_mat("lantern_glass", srgb("#FFD970"), roughness=0.22,
                       emission=srgb("#FFB93B"), emission_strength=2.8, double_sided=True)
    m_teal = make_mat("teal_accent", srgb("#0E5B66"), metallic=0.25, roughness=0.38)

    bm = bmesh.new()
    # Bottom finial tassel
    add_sphere(bm, 0, 0, 0.025, 0.022, 0.022, 0.032, segs=7, rings=5, mat_idx=0)
    _add_fanous_body(bm, 0, 0, 0.055, 0.92, brass_m=0, glass_m=1, teal_m=2)
    # Hanging chain up to 0.68 m
    for k in range(4):
        cz = 0.56 + k * 0.032
        add_cyl(bm, 0, 0, cz, 0.012, 0.028, segs=6, mat_idx=0,
                rot_euler=(math.pi * 0.5 if k % 2 == 0 else 0, math.pi * 0.5 if k % 2 == 1 else 0, 0))

    normalize_bm(bm, 0.32, 0.68, 0.32, fit_mode="exact")
    finish_mesh("eid_lantern_hanging", bm, [m_brass, m_glass, m_teal])
    export_glb_and_record("eid_ramadan/eid_lantern_hanging.glb", "eid_ramadan", "ceiling_2m")


def make_eid_lantern_stand():
    clear_scene()
    m_brass = make_mat("brass_gold", srgb("#DFB24C"), metallic=0.88, roughness=0.26)
    m_glass = make_mat("lantern_glass", srgb("#FFD970"), roughness=0.22,
                       emission=srgb("#FFB93B"), emission_strength=2.8, double_sided=True)
    m_teal = make_mat("teal_accent", srgb("#0E5B66"), metallic=0.25, roughness=0.38)

    bm = bmesh.new()
    # Stepped hexagonal pedestal
    add_cyl(bm, 0, 0, 0.04, 0.21, 0.08, segs=6, r2=0.18, mat_idx=2, smooth=False)
    add_cyl(bm, 0, 0, 0.10, 0.16, 0.045, segs=6, mat_idx=0, smooth=False)
    # Slender brass column with decorative collars
    add_cyl(bm, 0, 0, 0.39, 0.032, 0.56, segs=10, r2=0.026, mat_idx=0)
    add_sphere(bm, 0, 0, 0.28, 0.050, 0.050, 0.036, segs=8, rings=5, mat_idx=0)
    add_sphere(bm, 0, 0, 0.52, 0.046, 0.046, 0.034, segs=8, rings=5, mat_idx=2)
    # Large ornate fanous lantern crowned with crescent
    _add_fanous_body(bm, 0, 0, 0.65, 1.12, brass_m=0, glass_m=1, teal_m=2)

    normalize_bm(bm, 0.42, 1.25, 0.42, fit_mode="exact")
    finish_mesh("eid_lantern_stand", bm, [m_brass, m_glass, m_teal])
    export_glb_and_record("eid_ramadan/eid_lantern_stand.glb", "eid_ramadan", "floor")


def make_eid_crescent_garland():
    clear_scene()
    m_brass = make_mat("brass_gold", srgb("#E8BE54"), metallic=0.88, roughness=0.24)
    m_teal = make_mat("teal_accent", srgb("#116C78"), metallic=0.35, roughness=0.40)
    m_glow = make_mat("warm_glow", srgb("#FFE999"), roughness=0.22,
                      emission=srgb("#FFCA4A"), emission_strength=3.0)

    bm = bmesh.new()
    rope_pts = [(-1.0 + (i / 24.0) * 2.0, 0.0, 0.42 - 0.14 * math.sin((i / 24.0) * math.pi)) for i in range(25)]
    add_tube_along(bm, rope_pts, 0.009, segs=5, mat_idx=0)

    n = 9
    for k in range(n):
        t = 0.06 + k * (0.88 / (n - 1))
        x = -1.0 + t * 2.0
        z_top = 0.42 - 0.14 * math.sin(t * math.pi)
        drop = 0.12 if k % 2 == 0 else 0.18
        z_bot = z_top - drop
        add_tube_along(bm, [(x, 0.0, z_top), (x, 0.0, z_bot + 0.04)], 0.006, segs=4, mat_idx=0)
        if k % 2 == 0:
            add_crescent_3d(bm, x, 0.0, z_bot, 0.072, 0.018, mat_idx=0)
        else:
            add_star_3d(bm, x, 0.0, z_bot, 0.062, 0.028, 8, 0.018, mat_idx=1 if k % 4 == 1 else 0)
        if k < n - 1:
            tm = t + 0.5 * (0.88 / (n - 1))
            xm = -1.0 + tm * 2.0
            zm = 0.42 - 0.14 * math.sin(tm * math.pi) - 0.02
            add_sphere(bm, xm, 0.0, zm, 0.020, segs=6, rings=4, mat_idx=2)

    normalize_bm(bm, 2.00, 0.44, 0.10, fit_mode="exact")
    finish_mesh("eid_crescent_garland", bm, [m_brass, m_teal, m_glow])
    export_glb_and_record("eid_ramadan/eid_crescent_garland.glb", "eid_ramadan", "ceiling_2m")


def make_eid_arch_banner():
    clear_scene()
    m_fab, n_fab = make_atlas_mat("banner_fabric", [
        ("#0D5662", 0.0, 0.72), # 0 royal teal
        ("#073842", 0.0, 0.76), # 1 deep teal accent
    ], double_sided=True)
    m_brass = make_mat("brass_gold", srgb("#E6BC52"), metallic=0.86, roughness=0.26)
    m_glow = make_mat("warm_glow", srgb("#FFE894"), roughness=0.24,
                      emission=srgb("#FFC94A"), emission_strength=2.2)

    bm = bmesh.new()
    # Brass mounting rod & finials
    add_cyl(bm, 0, 0, 0.50, 0.018, 1.96, segs=8, mat_idx=1, rot_euler=(0, math.pi * 0.5, 0))
    for sx in (-0.99, 0.99):
        add_sphere(bm, sx, 0, 0.50, 0.032, segs=8, rings=5, mat_idx=1)

    # Scalloped valance banner polygon (arched higher at center, deeper at sides)
    n_sc = 8
    top_pts = [(-0.96, 0.485), (0.96, 0.485)]
    bot_pts = []
    for i in range(n_sc * 4 + 1):
        t = i / (n_sc * 4)
        x = 0.96 - t * 1.92
        arch = 0.14 * math.sin(t * math.pi)
        scallop = 0.055 * abs(math.sin(t * n_sc * math.pi))
        z = 0.09 + arch + scallop
        bot_pts.append((x, z))
    add_extruded_poly_y(bm, top_pts + bot_pts, 0.0, 0.022, mat_idx=0, zone=0, n_zones=n_fab)

    # Golden lower scalloped trim + dangling tassels
    trim_pts = [(x, -0.014, z) for (x, z) in bot_pts]
    add_tube_along(bm, trim_pts, 0.012, segs=5, mat_idx=1)
    for k in range(n_sc + 1):
        t = k / n_sc
        x = -0.96 + t * 1.92
        arch = 0.14 * math.sin(t * math.pi)
        z = 0.09 + arch
        add_cyl(bm, x, -0.01, z - 0.045, 0.012, 0.065, segs=6, r2=0.024, mat_idx=1, smooth=False)

    # Center crescent & glowing star emblem on both faces
    for side_y in (-0.024, 0.024):
        add_crescent_3d(bm, 0.0, side_y, 0.36, 0.088, 0.014, mat_idx=1)
        add_star_3d(bm, 0.04, side_y, 0.39, 0.030, 0.013, 5, 0.014, mat_idx=2)

    normalize_bm(bm, 2.00, 0.52, 0.12, fit_mode="exact")
    finish_mesh("eid_arch_banner", bm, [m_fab, m_brass, m_glow])
    export_glb_and_record("eid_ramadan/eid_arch_banner.glb", "eid_ramadan", "ceiling_2m")


# =====================================================================
# 5. BACK TO SCHOOL (4 GLBs)
# =====================================================================
def make_school_pencil_display():
    clear_scene()
    m_body, n_body = make_atlas_mat("pencil_body", [
        ("#F4B93B", 0.0, 0.42), # 0 yellow
        ("#E0453A", 0.0, 0.42), # 1 red
        ("#2A6EB5", 0.0, 0.42), # 2 blue
        ("#35965E", 0.0, 0.42), # 3 green
        ("#F07C42", 0.0, 0.42), # 4 coral
        ("#1F3F6B", 0.0, 0.52), # 5 caddy navy
    ])
    m_trim, n_trim = make_atlas_mat("pencil_trim", [
        ("#E6BE8E", 0.0, 0.72), # 0 sharpened wood
        ("#F094A4", 0.0, 0.68), # 1 pink eraser
        ("#2B3038", 0.1, 0.48), # 2 dark graphite
    ])
    m_metal = make_mat("metal_ferrule", srgb("#C9CFD6"), metallic=0.88, roughness=0.28)

    bm = bmesh.new()
    # Cylindrical caddy base
    add_cyl(bm, 0, 0, 0.22, 0.24, 0.44, segs=16, r2=0.27, mat_idx=0, zone=5, n_zones=n_body)
    add_cyl(bm, 0, 0, 0.45, 0.28, 0.04, segs=16, mat_idx=2)

    # 5 giant hexagonal pencils leaning playfully outward
    specs = [
        (0.0, 0.0, 1.18, 0, (0.0, 0.0, 0.0)),
        (-0.10, -0.07, 1.06, 1, (0.14, -0.16, 0.0)),
        (0.11, -0.06, 1.10, 2, (0.12, 0.18, 0.0)),
        (-0.08, 0.10, 1.02, 3, (-0.16, -0.10, 0.0)),
        (0.09, 0.09, 0.98, 4, (-0.14, 0.14, 0.0)),
    ]
    for px, py, plen, cz_idx, rot in specs:
        # Build pencil along local Z around center then rotate/translate
        r = 0.062
        body_z = 0.34 + plen * 0.5
        mat_rot = Euler(rot, "XYZ").to_matrix()

        def place_part(local_z, r1, r2, h, segs, mi, zi=None, nz=1, sm=False):
            p = Vector((0, 0, local_z - body_z))
            wp = mat_rot @ p + Vector((px, py, body_z))
            add_cyl(bm, wp.x, wp.y, wp.z, r1, h, segs=segs, r2=r2, mat_idx=mi,
                    zone=zi, n_zones=nz, rot_euler=rot, smooth=sm)

        place_part(body_z, r, r, plen, 6, 0, cz_idx, n_body, sm=False)
        place_part(body_z + plen * 0.5 + 0.09, r, 0.018, 0.18, 6, 1, 0, n_trim, sm=False)
        place_part(body_z + plen * 0.5 + 0.21, 0.018, 0.002, 0.06, 6, 1, 2, n_trim, sm=False)
        place_part(body_z - plen * 0.5 - 0.045, r * 1.02, r * 1.02, 0.09, 10, 2, sm=True)
        place_part(body_z - plen * 0.5 - 0.115, r * 0.95, r * 0.95, 0.07, 10, 1, 1, n_trim, sm=True)

    normalize_bm(bm, 0.65, 1.65, 0.65, fit_mode="exact")
    finish_mesh("school_pencil_display", bm, [m_body, m_trim, m_metal])
    export_glb_and_record("back_to_school/school_pencil_display.glb", "back_to_school", "floor")


def make_school_chalkboard_easel():
    clear_scene()
    m_wood = make_mat("easel_wood", srgb("#B88349"), roughness=0.68)
    m_metal = make_mat("metal_ferrule", srgb("#CFA74B"), metallic=0.82, roughness=0.32)
    chalk_path = CHALKBOARD_TEX_DEFAULT
    if not os.path.exists(chalk_path):
        raise FileNotFoundError(f"Missing chalkboard texture: {chalk_path}. Run make_v4_posters.py first.")
    m_chalk = make_mat("chalkboard_art", image_path=chalk_path, roughness=0.88)

    bm = bmesh.new()
    tilt = 0.19
    h = 1.22
    w = 0.68
    board_h = 0.72
    board_z = 0.78

    # Helper to build angled A-frame panel
    def add_leg_panel(sign_y):
        rot = (sign_y * tilt, 0.0, 0.0)
        y_off = sign_y * 0.16
        # Left & right stiles
        for sx in (-w * 0.5 + 0.03, w * 0.5 - 0.03):
            add_box(bm, sx, y_off, h * 0.5, 0.052, 0.044, h, mat_idx=0, bevel=0.005, rot_euler=rot)
        # Top & bottom crossbars
        add_box(bm, 0.0, y_off + sign_y * (-0.095), h - 0.06, w, 0.044, 0.055, mat_idx=0, bevel=0.005, rot_euler=rot)
        add_box(bm, 0.0, y_off + sign_y * 0.038, 0.42, w, 0.044, 0.052, mat_idx=0, bevel=0.005, rot_euler=rot)
        # Recessed board slab
        cz_b = board_z
        cy_b = y_off + sign_y * (0.5 * h - cz_b) * math.tan(tilt) * -1.0
        # Actually compute exact center along tilted frame:
        d_top = cz_b - h * 0.5
        cy_exact = y_off - sign_y * math.sin(tilt) * d_top
        add_box(bm, 0.0, cy_exact, cz_b, w - 0.08, 0.022, board_h, mat_idx=0, rot_euler=rot)
        return cy_exact, cz_b, rot

    cy_f, cz_f, rot_f = add_leg_panel(-1.0)
    add_leg_panel(1.0)

    # Front chalkboard graphic quad facing -Y with exact 0..1 UVs (right-side up!)
    uv_layer = bm.loops.layers.uv.verify()
    hw, hh = (w - 0.10) * 0.5, (board_h - 0.04) * 0.5
    local_corners = [(-hw, -0.015, -hh), (hw, -0.015, -hh), (hw, -0.015, hh), (-hw, -0.015, hh)]
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    rmat = Euler(rot_f, "XYZ").to_matrix()
    vs = [bm.verts.new(rmat @ Vector(p) + Vector((0.0, cy_f, cz_f))) for p in local_corners]
    f = bm.faces.new(vs)
    f.material_index = 2
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv

    # Brass side stay bars & top hinges
    for sx in (-w * 0.5 + 0.03, w * 0.5 - 0.03):
        add_box(bm, sx, 0.0, 0.34, 0.014, 0.38, 0.016, mat_idx=1)
        add_cyl(bm, sx, 0.0, h - 0.02, 0.014, 0.045, segs=8, mat_idx=1, rot_euler=(0, math.pi * 0.5, 0))

    # Re-ground minZ=0 cleanly while preserving front graphic UV!
    zs = [v.co.z for v in bm.verts]
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    bmesh.ops.translate(bm, vec=(-0.5 * (min(xs) + max(xs)), -0.5 * (min(ys) + max(ys)), -min(zs)), verts=bm.verts)
    # Uniformly fit to target H=1.22 (already near 0.72 x 1.22 x 0.58)
    s_x = 0.72 / (max(xs) - min(xs))
    s_y = 0.58 / (max(ys) - min(ys))
    s_z = 1.22 / (max(zs) - min(zs))
    bmesh.ops.scale(bm, vec=(s_x, s_y, s_z), verts=bm.verts)

    finish_mesh("school_chalkboard_easel", bm, [m_wood, m_metal, m_chalk])
    export_glb_and_record("back_to_school/school_chalkboard_easel.glb", "back_to_school", "floor")


def make_school_bunting():
    _make_bunting("back_to_school/school_bunting.glb", "back_to_school",
                  ["#E3473C", "#F4B93B", "#2B6CB0", "#32965D", "#F07A2E"], 0.38)


def make_school_apple_books():
    clear_scene()
    m_cov, n_cov = make_atlas_mat("book_cover", [
        ("#234E87", 0.0, 0.55), # 0 navy book
        ("#D99B29", 0.0, 0.55), # 1 mustard book
        ("#286B49", 0.0, 0.55), # 2 forest green book
        ("#D6352E", 0.0, 0.24), # 3 glossy red apple
    ])
    m_pg, n_pg = make_atlas_mat("book_pages", [
        ("#F5ECDA", 0.0, 0.88), # 0 cream pages
        ("#5C3C24", 0.0, 0.86), # 1 apple stem
    ])
    m_leaf = make_mat("foliage_leaf", srgb("#429E56"), roughness=0.58, double_sided=True)
    m_gold = make_mat("brass_gold", srgb("#E6BC52"), metallic=0.85, roughness=0.28)

    bm = bmesh.new()

    def add_book(z_bot, sx, sy, sz, cov_z, yaw=0.0):
        zc = z_bot + sz * 0.5
        # Cream inner page block slightly inset except spine side (-X)
        add_box(bm, 0.015, 0.0, zc, sx - 0.04, sy - 0.035, sz - 0.022, mat_idx=1, zone=0, n_zones=n_pg,
                rot_euler=(0, 0, yaw))
        # Top & bottom hardcover boards
        for dz in (-sz * 0.5 + 0.008, sz * 0.5 - 0.008):
            add_box(bm, 0.0, 0.0, zc + dz, sx, sy, 0.018, mat_idx=0, zone=cov_z, n_zones=n_cov,
                    bevel=0.003, rot_euler=(0, 0, yaw))
        # Rounded spine on -Y (front-facing spine!)
        add_box(bm, 0.0, -sy * 0.5 + 0.01, zc, sx, 0.028, sz, mat_idx=0, zone=cov_z, n_zones=n_cov,
                bevel=0.008, rot_euler=(0, 0, yaw))
        # Gold spine bands
        for bx in (-sx * 0.34, sx * 0.34):
            rx = bx * math.cos(yaw) - (-sy * 0.5 + 0.004) * math.sin(yaw)
            ry = bx * math.sin(yaw) + (-sy * 0.5 + 0.004) * math.cos(yaw)
            add_box(bm, rx, ry, zc, 0.022, 0.032, sz + 0.004, mat_idx=3, rot_euler=(0, 0, yaw))

    add_book(0.0, 0.50, 0.38, 0.095, 0, yaw=0.04)
    add_book(0.095, 0.45, 0.34, 0.088, 1, yaw=-0.10)
    add_book(0.183, 0.40, 0.31, 0.080, 2, yaw=0.08)

    # Glossy red apple on top of books
    add_sphere(bm, 0.0, 0.0, 0.365, 0.120, 0.118, 0.108, segs=12, rings=8, mat_idx=0, zone=3, n_zones=n_cov)
    add_cyl(bm, 0.008, 0.0, 0.478, 0.012, 0.068, segs=6, r2=0.009, mat_idx=1, zone=1, n_zones=n_pg,
            rot_euler=(0.0, 0.25, 0.0))
    leaf_pts = [(0.012, 0.465), (0.068, 0.498), (0.108, 0.472), (0.062, 0.448)]
    add_extruded_poly_y(bm, leaf_pts, 0.0, 0.012, mat_idx=2)

    normalize_bm(bm, 0.52, 0.50, 0.42, fit_mode="exact")
    finish_mesh("school_apple_books", bm, [m_cov, m_pg, m_leaf, m_gold])
    export_glb_and_record("back_to_school/school_apple_books.glb", "back_to_school", "counter")


# =====================================================================
# 6. POSTER FRAME (0.76 x 1.12 x 0.05 m) with child `canvas` quad +Z
# =====================================================================
def make_poster_frame():
    clear_scene()
    m_wood = make_mat("frame_wood", srgb("#2E2825"), roughness=0.46)
    m_matte = make_mat("frame_matte", srgb("#F4F0E8"), roughness=0.86)
    m_canvas = make_mat("poster_canvas", srgb("#FFFFFF"), roughness=0.72, double_sided=True)

    # Outer frame & backing + matte border
    bm = bmesh.new()
    W, H, D = 0.76, 1.12, 0.05
    rim = 0.042
    # Backing panel (rear half)
    add_box(bm, 0.0, 0.008, H * 0.5, W - 0.02, 0.018, H - 0.02, mat_idx=0)
    # Matte board recessed slightly behind moulding lip
    add_box(bm, 0.0, -0.004, H * 0.5, W - rim * 1.4, 0.010, H - rim * 1.4, mat_idx=1)
    # 4 beveled outer moulding rails
    add_box(bm, 0.0, -0.006, rim * 0.5, W, D, rim, mat_idx=0, bevel=0.006)
    add_box(bm, 0.0, -0.006, H - rim * 0.5, W, D, rim, mat_idx=0, bevel=0.006)
    add_box(bm, -W * 0.5 + rim * 0.5, -0.006, H * 0.5, rim, D, H - rim * 2.0, mat_idx=0, bevel=0.006)
    add_box(bm, W * 0.5 - rim * 0.5, -0.006, H * 0.5, rim, D, H - rim * 2.0, mat_idx=0, bevel=0.006)

    # Ground frame cleanly minZ = 0, centered on X/Y
    zs = [v.co.z for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    y_shift = -0.5 * (min(ys) + max(ys))
    z_shift = -min(zs)
    bmesh.ops.translate(bm, vec=(0.0, y_shift, z_shift), verts=bm.verts)
    frame_obj = finish_mesh("poster_frame", bm, [m_wood, m_matte])

    # Child `canvas` quad: exact 2:3 aspect ratio (0.64 x 0.96 m), facing -Y (glTF +Z), UV 0..1
    cbm = bmesh.new()
    uv_layer = cbm.loops.layers.uv.verify()
    cw, ch = 0.64, 0.96
    y_front = -0.014 + y_shift
    zc = H * 0.5 + z_shift
    vs = [
        cbm.verts.new((-cw * 0.5, y_front, zc - ch * 0.5)),
        cbm.verts.new((cw * 0.5, y_front, zc - ch * 0.5)),
        cbm.verts.new((cw * 0.5, y_front, zc + ch * 0.5)),
        cbm.verts.new((-cw * 0.5, y_front, zc + ch * 0.5)),
    ]
    f = cbm.faces.new(vs)
    f.material_index = 0
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    finish_mesh("canvas", cbm, [m_canvas], parent=frame_obj)

    export_glb_and_record("poster_frame.glb")


def write_manifest():
    manifest = {}
    for key, meta in MANIFEST_META.items():
        manifest[key] = {
            "label": meta["label"],
            "poster": meta["poster"],
            "poster_frame": "res://assets/seasonal/poster_frame.glb",
            "props": COLLECTED_PROPS[key],
        }
    out_p = os.path.join(OUT_ROOT, "manifest.json")
    with open(out_p, "w", encoding="utf-8") as fp:
        json.dump(manifest, fp, indent=2)
        fp.write("\n")
    print(f"Wrote {os.path.relpath(out_p, REPO_ROOT)}")


def main():
    make_winter_tree()
    make_winter_wreath()
    make_winter_garland()
    make_winter_gift_stack()

    make_spring_flower_arch()
    make_spring_planter()
    make_spring_bunting()
    make_spring_easter_display()

    make_halloween_pumpkin_cluster()
    make_halloween_bunting()
    make_halloween_arch_pillar()
    make_halloween_cobweb_corner()

    make_eid_lantern_hanging()
    make_eid_lantern_stand()
    make_eid_crescent_garland()
    make_eid_arch_banner()

    make_school_pencil_display()
    make_school_chalkboard_easel()
    make_school_bunting()
    make_school_apple_books()

    make_poster_frame()
    write_manifest()
    print("Double-sided material allowlist:", sorted(DOUBLE_SIDED_MATS))
    print("Done! Generated all 20 seasonal GLBs + poster_frame.glb + manifest.json.")


if __name__ == "__main__":
    main()
