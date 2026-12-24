#!/usr/bin/env python3
"""Generate 6 low-poly PBR decoration props for Fresh Aisle V5 in assets/decorations/props/.

Every GLB is exported with:
  - metres, +Y up in Godot (Blender Z up -> glTF Y up), front facing +Z in Godot (-Y in Blender)
  - origin at bottom centre (minY = 0.0)
  - applied transforms
  - <= 4 materials, textures <= 1024 px, PBR (albedo + roughness + normal where appropriate)
  - ALL textures packed/embedded directly inside each GLB (no external URIs)

Props (6):
  1. deco_potted_plant.glb   0.48 x 1.15 x 0.48 m (floor)
  2. deco_welcome_mat.glb    1.10 x 0.025 x 0.70 m (floor)
  3. deco_wall_clock.glb     0.42 x 0.42 x 0.065 m (wall)
  4. deco_poster_set.glb     1.60 x 0.72 x 0.04 m (wall)
  5. deco_basket_stack.glb   0.46 x 0.78 x 0.34 m (floor)
  6. deco_bench.glb          1.40 x 0.48 x 0.44 m (floor)

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/make_v5_deco_props.py
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys

import bpy
import bmesh
from mathutils import Euler, Vector

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "decorations", "props")
TEX_TMP = "/tmp/fa_v5_deco_tex"

DOUBLE_SIDED_MATS = {"deco_leaf_mat", "deco_poster_canvas"}


# ---------------------------------------------------------------------------
# Blender helpers
# ---------------------------------------------------------------------------

def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(
    name: str,
    color=(0.8, 0.8, 0.8, 1.0),
    metallic: float = 0.0,
    roughness: float = 0.5,
    alpha: float = 1.0,
    albedo_p: str | None = None,
    rough_p: str | None = None,
    normal_p: str | None = None,
    normal_strength: float = 0.8,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = name not in DOUBLE_SIDED_MATS
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else "OPAQUE"
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if albedo_p and os.path.exists(albedo_p):
        ti = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(albedo_p, check_existing=True)
        img.pack()
        ti.image = img
        nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])

    if rough_p and os.path.exists(rough_p):
        tr = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(rough_p, check_existing=True)
        img.colorspace_settings.name = "Non-Color"
        img.pack()
        tr.image = img
        nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])

    if normal_p and os.path.exists(normal_p):
        tn = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(normal_p, check_existing=True)
        img.colorspace_settings.name = "Non-Color"
        img.pack()
        tn.image = img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def add_box(bm: bmesh.types.BMesh, cx, cy, cz, sx, sy, sz, mat_idx=0, bevel=0.0, rot_euler=None):
    prev_v = set(bm.verts)
    prev_f = set(bm.faces)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(sx, sy, sz) * 0.28),
                        segments=1, affect="EDGES", clamp_overlap=True)
    new_v = [v for v in bm.verts if v not in prev_v]
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=new_v)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=new_v)
    for f in bm.faces:
        if f not in prev_f:
            f.material_index = mat_idx


def add_cyl(bm: bmesh.types.BMesh, cx, cy, cz, r1, r2, h, segs=16, mat_idx=0, rot_euler=None, cap=True):
    prev_f = set(bm.faces)
    res = bmesh.ops.create_cone(
        bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h
    )
    verts = res["verts"]
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    for f in bm.faces:
        if f not in prev_f:
            f.material_index = mat_idx


def auto_box_uv(bm: bmesh.types.BMesh, scale: float = 1.0) -> None:
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * scale + 0.5, co.y * scale + 0.5)
            elif ax >= ay:
                loop[uv_layer].uv = (co.y * scale + 0.5, co.z * scale)
            else:
                loop[uv_layer].uv = (co.x * scale + 0.5, co.z * scale)


def finish_object(name: str, bm: bmesh.types.BMesh, mats: list[bpy.types.Material], recenter_xy=True, auto_uv=True, uv_scale=1.5):
    if auto_uv:
        auto_box_uv(bm, uv_scale)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Place minZ at 0.0 and optionally center X/Y
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    ox = -0.5 * (min(xs) + max(xs)) if recenter_xy else 0.0
    oy = -0.5 * (min(ys) + max(ys)) if recenter_xy else 0.0
    oz = -min(zs)
    bmesh.ops.translate(bm, vec=(ox, oy, oz), verts=bm.verts)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def export_glb(filename: str) -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, filename)
    bpy.ops.export_scene.gltf(
        filepath=out,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_cameras=False,
        export_lights=False,
    )
    # Ensure opaque materials have doubleSided: false in exported GLB
    _enforce_embedded_and_culling(out)
    print(f"Exported {filename} ({os.path.getsize(out):,} B)")


def _enforce_embedded_and_culling(path: str) -> None:
    with open(path, "rb") as fp:
        magic, ver, _ = struct.unpack("<III", fp.read(12))
        assert magic == 0x46546C67 and ver == 2
        clen, ctype = struct.unpack("<II", fp.read(8))
        assert ctype == 0x4E4F534A
        j = json.loads(fp.read(clen).decode("utf-8"))
        blen, btype = struct.unpack("<II", fp.read(8))
        assert btype == 0x004E4942
        bdata = fp.read(blen)

    for mat in j.get("materials", []):
        mname = mat.get("name", "")
        mat["doubleSided"] = mname in DOUBLE_SIDED_MATS

    for img in j.get("images", []):
        if "uri" in img or "bufferView" not in img:
            raise RuntimeError(f"{path}: image is not embedded! {img}")

    jbytes = json.dumps(j, separators=(",", ":")).encode("utf-8")
    pad = (4 - (len(jbytes) % 4)) % 4
    jbytes += b" " * pad
    bpad = (4 - (len(bdata) % 4)) % 4
    bdata += b"\x00" * bpad
    total = 12 + 8 + len(jbytes) + 8 + len(bdata)
    with open(path, "wb") as fp:
        fp.write(struct.pack("<III", 0x46546C67, 2, total))
        fp.write(struct.pack("<II", len(jbytes), 0x4E4F534A))
        fp.write(jbytes)
        fp.write(struct.pack("<II", len(bdata), 0x004E4942))
        fp.write(bdata)


# ---------------------------------------------------------------------------
# 6 Decoration Props
# ---------------------------------------------------------------------------

def make_deco_potted_plant(oak_t, cer_t, leaf_t) -> None:
    """0.48 x 1.15 x 0.48 m (floor): fluted ceramic pot on oak stand + lush layered leaves."""
    clear_scene()
    m_oak = make_mat("deco_oak", roughness=0.52, albedo_p=oak_t[0], rough_p=oak_t[1], normal_p=oak_t[2], normal_strength=0.6)
    m_pot = make_mat("deco_ceramic", roughness=0.30, albedo_p=cer_t[0], rough_p=cer_t[1], normal_p=cer_t[2], normal_strength=0.7)
    m_soil = make_mat("deco_soil", color=(0.14, 0.10, 0.07, 1.0), roughness=0.95)
    m_leaf = make_mat("deco_leaf_mat", roughness=0.42, albedo_p=leaf_t[0], rough_p=leaf_t[1])

    bm = bmesh.new()
    # 4-leg oak stand (0.00 .. 0.34 m)
    for ang_d in (45, 135, 225, 315):
        a = math.radians(ang_d)
        lx, ly = math.cos(a) * 0.145, math.sin(a) * 0.145
        add_cyl(bm, lx, ly, 0.17, 0.017, 0.022, 0.34, segs=8, mat_idx=0)
    # Cross stretchers
    add_box(bm, 0.0, 0.0, 0.15, 0.28, 0.026, 0.026, mat_idx=0, rot_euler=(0, 0, math.pi / 4))
    add_box(bm, 0.0, 0.0, 0.15, 0.28, 0.026, 0.026, mat_idx=0, rot_euler=(0, 0, -math.pi / 4))
    # Fluted ceramic pot (0.17 .. 0.50 m)
    add_cyl(bm, 0.0, 0.0, 0.335, 0.125, 0.162, 0.33, segs=20, mat_idx=1)
    add_cyl(bm, 0.0, 0.0, 0.495, 0.168, 0.168, 0.032, segs=20, mat_idx=1)
    # Soil mound
    add_cyl(bm, 0.0, 0.0, 0.475, 0.145, 0.115, 0.035, segs=14, mat_idx=2)

    uv_layer = bm.loops.layers.uv.verify()
    auto_box_uv(bm, 2.0)

    # Multi-layered broad tropical leaves with explicit UV (0..1)
    # Target span X/Y ~0.48 m, top Z = 1.15 m
    leaf_specs = [
        # (yaw_deg, pitch_deg, stem_h, leaf_len, leaf_w, tip_z_bias)
        (0, 32, 0.36, 0.24, 0.12, 0.0),
        (55, 28, 0.42, 0.25, 0.125, 0.0),
        (110, 34, 0.35, 0.23, 0.115, 0.0),
        (165, 30, 0.44, 0.25, 0.125, 0.0),
        (225, 35, 0.38, 0.24, 0.12, 0.0),
        (285, 29, 0.41, 0.25, 0.12, 0.0),
        (30, 16, 0.52, 0.23, 0.11, 0.0),
        (125, 18, 0.54, 0.22, 0.105, 0.0),
        (210, 14, 0.56, 0.23, 0.11, 0.0),
        (315, 19, 0.50, 0.22, 0.105, 0.0),
        (85, 5, 0.62, 0.20, 0.095, 0.0),
        (260, 8, 0.58, 0.21, 0.095, 0.0),
    ]
    for yaw_d, pitch_d, stem_h, l_len, l_w, _ in leaf_specs:
        yaw = math.radians(yaw_d)
        pitch = math.radians(pitch_d)
        base = Vector((math.cos(yaw) * 0.03, math.sin(yaw) * 0.03, 0.47))
        tip_stem = base + Vector((math.cos(yaw) * math.sin(pitch) * stem_h * 0.55,
                                  math.sin(yaw) * math.sin(pitch) * stem_h * 0.55,
                                  math.cos(pitch) * stem_h))
        # Thin stem
        mid = (base + tip_stem) * 0.5
        svec = tip_stem - base
        rot = Vector((0, 0, 1)).rotation_difference(svec.normalized()).to_euler()
        add_cyl(bm, mid.x, mid.y, mid.z, 0.008, 0.005, svec.length, segs=5, mat_idx=3, rot_euler=rot, cap=False)

        # Curved 3-segment diamond leaf blade
        fwd = Vector((math.cos(yaw), math.sin(yaw), 0.15)).normalized()
        side = Vector((-math.sin(yaw), math.cos(yaw), 0.0))
        up = side.cross(fwd).normalized()
        if up.z < 0:
            up = -up
        ring_defs = [
            (0.00, 0.00, 0.00, 0.00),
            (0.32, l_w * 0.92, 0.035, 0.33),
            (0.68, l_w * 0.72, 0.025, 0.67),
            (1.00, 0.00, -0.055, 1.00),
        ]
        # Build left-center-right rows for V-folded blade
        rows = []
        for t_l, half_w, droop, v_uv in ring_defs:
            c = tip_stem + fwd * (t_l * l_len) + up * droop
            if half_w == 0.0:
                rows.append([(bm.verts.new(c), (0.5, v_uv))])
            else:
                vl = bm.verts.new(c - side * half_w + up * 0.014)
                vc = bm.verts.new(c)
                vr = bm.verts.new(c + side * half_w + up * 0.014)
                rows.append([(vl, (0.0, v_uv)), (vc, (0.5, v_uv)), (vr, (1.0, v_uv))])

        def make_face_uv(pairs):
            f = bm.faces.new([p[0] for p in pairs])
            f.material_index = 3
            for loop, (_, uv) in zip(f.loops, pairs):
                loop[uv_layer].uv = uv

        # Tip & base triangles + middle quads
        make_face_uv([rows[0][0], rows[1][1], rows[1][0]])
        make_face_uv([rows[0][0], rows[1][2], rows[1][1]])
        make_face_uv([rows[1][0], rows[1][1], rows[2][1], rows[2][0]])
        make_face_uv([rows[1][1], rows[1][2], rows[2][2], rows[2][1]])
        make_face_uv([rows[2][0], rows[2][1], rows[3][0]])
        make_face_uv([rows[2][1], rows[2][2], rows[3][0]])

    # Exact scale to match 0.48 x 1.15 x 0.48 m target
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    sx = 0.48 / max(1e-5, max(xs) - min(xs))
    sy = 0.48 / max(1e-5, max(ys) - min(ys))
    sz = 1.15 / max(1e-5, max(zs) - min(zs))
    s_xy = min(sx, sy)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)

    finish_object("deco_potted_plant", bm, [m_oak, m_pot, m_soil, m_leaf], auto_uv=False)
    export_glb("deco_potted_plant.glb")


def make_deco_welcome_mat(mat_t) -> None:
    """1.10 x 0.025 x 0.70 m (floor): beveled charcoal rubber rim + printed coir top facing +Z."""
    clear_scene()
    m_rubber = make_mat("deco_rubber", color=(0.11, 0.12, 0.12, 1.0), roughness=0.78)
    m_coir = make_mat("deco_coir", roughness=0.92, albedo_p=mat_t[0], rough_p=mat_t[1], normal_p=mat_t[2], normal_strength=0.9)

    bm = bmesh.new()
    # Rubber base slab (exact 1.10 x 0.70 x 0.018)
    add_box(bm, 0.0, 0.0, 0.009, 1.10, 0.70, 0.018, mat_idx=0, bevel=0.006)
    auto_box_uv(bm, 1.0)
    uv_layer = bm.loops.layers.uv.verify()

    # Coir inset pad (0.98 x 0.58, top at z = 0.025 m)
    pw, pd = 0.98, 0.58
    z0, z1 = 0.015, 0.025
    v0 = bm.verts.new((-pw / 2, -pd / 2, z1))
    v1 = bm.verts.new((pw / 2, -pd / 2, z1))
    v2 = bm.verts.new((pw / 2, pd / 2, z1))
    v3 = bm.verts.new((-pw / 2, pd / 2, z1))
    # Top face upright when viewed from front (+Z Godot = -Y Blender)
    ftop = bm.faces.new([v0, v1, v2, v3])
    ftop.material_index = 1
    for loop, uv in zip(ftop.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    # Thin beveled sides around coir inset
    b0 = bm.verts.new((-pw / 2, -pd / 2, z0))
    b1 = bm.verts.new((pw / 2, -pd / 2, z0))
    b2 = bm.verts.new((pw / 2, pd / 2, z0))
    b3 = bm.verts.new((-pw / 2, pd / 2, z0))
    for quad in ([b0, b1, v1, v0], [b1, b2, v2, v1], [b2, b3, v3, v2], [b3, b0, v0, v3]):
        fq = bm.faces.new(quad)
        fq.material_index = 0
        for lp in fq.loops:
            lp[uv_layer].uv = (0.05, 0.05)

    finish_object("deco_welcome_mat", bm, [m_rubber, m_coir], auto_uv=False)
    export_glb("deco_welcome_mat.glb")


def make_deco_wall_clock(oak_t, dial_p) -> None:
    """0.42 x 0.42 x 0.065 m (wall): oak frame, brushed brass ring, crisp dial, hands facing +Z."""
    clear_scene()
    m_oak = make_mat("deco_oak", roughness=0.50, albedo_p=oak_t[0], rough_p=oak_t[1], normal_p=oak_t[2], normal_strength=0.6)
    m_brass = make_mat("deco_brass", color=(0.82, 0.67, 0.32, 1.0), metallic=0.88, roughness=0.28)
    m_dial = make_mat("deco_clock_dial", roughness=0.65, albedo_p=dial_p)
    m_hand = make_mat("deco_clock_hand", color=(0.12, 0.16, 0.14, 1.0), metallic=0.35, roughness=0.32)

    bm = bmesh.new()
    # Rear body & oak outer bezel (front = -Y in Blender -> +Z in Godot)
    add_cyl(bm, 0.0, 0.014, 0.0, 0.21, 0.21, 0.036, segs=32, mat_idx=0, rot_euler=(math.pi / 2, 0, 0))
    # Brushed brass front ring
    segs = 32
    r_out, r_in = 0.205, 0.180
    y_back, y_front = -0.004, -0.022
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        p = [
            bm.verts.new((math.cos(a0) * r_out, y_front, math.sin(a0) * r_out)),
            bm.verts.new((math.cos(a1) * r_out, y_front, math.sin(a1) * r_out)),
            bm.verts.new((math.cos(a1) * r_in, y_front, math.sin(a1) * r_in)),
            bm.verts.new((math.cos(a0) * r_in, y_front, math.sin(a0) * r_in)),
            bm.verts.new((math.cos(a0) * r_in, y_back, math.sin(a0) * r_in)),
            bm.verts.new((math.cos(a1) * r_in, y_back, math.sin(a1) * r_in)),
        ]
        f1 = bm.faces.new([p[0], p[3], p[2], p[1]])
        f1.material_index = 1
        f2 = bm.faces.new([p[3], p[4], p[5], p[2]])
        f2.material_index = 1
    auto_box_uv(bm, 2.0)

    # Dial disc facing -Y (Godot +Z) with exact circular UV
    uv_layer = bm.loops.layers.uv.verify()
    d_verts = [
        bm.verts.new((math.cos(2 * math.pi * i / segs) * 0.182, -0.005, math.sin(2 * math.pi * i / segs) * 0.182))
        for i in range(segs)
    ]
    fdial = bm.faces.new(d_verts)
    fdial.material_index = 2
    for loop in fdial.loops:
        co = loop.vert.co
        # Upright when viewed from -Y looking toward +Y
        loop[uv_layer].uv = (0.5 + co.x / 0.364, 0.5 + co.z / 0.364)

    # Hands (10:10 classic display angle)
    # Hour hand
    add_box(bm, -0.036, -0.015, 0.021, 0.014, 0.006, 0.092, mat_idx=3, rot_euler=(0.0, math.radians(-60), 0.0))
    # Minute hand
    add_box(bm, 0.056, -0.021, 0.033, 0.010, 0.006, 0.138, mat_idx=3, rot_euler=(0.0, math.radians(60), 0.0))
    # Center brass cap (reaches -0.033 -> total depth = 0.032 - (-0.033) = 0.065 m)
    add_cyl(bm, 0.0, -0.026, 0.0, 0.016, 0.012, 0.014, segs=12, mat_idx=1, rot_euler=(math.pi / 2, 0, 0))

    finish_object("deco_wall_clock", bm, [m_oak, m_brass, m_dial, m_hand], auto_uv=False)
    export_glb("deco_wall_clock.glb")


def make_deco_poster_set(oak_t, poster_paths: list[str]) -> None:
    """1.60 x 0.72 x 0.04 m (wall): 3 framed grocery mini-posters in a neat triptych facing +Z."""
    clear_scene()
    m_oak = make_mat("deco_oak", roughness=0.50, albedo_p=oak_t[0], rough_p=oak_t[1], normal_p=oak_t[2], normal_strength=0.6)
    m_p0 = make_mat("deco_poster_0", roughness=0.58, albedo_p=poster_paths[0])
    m_p1 = make_mat("deco_poster_1", roughness=0.58, albedo_p=poster_paths[1])
    m_p2 = make_mat("deco_poster_2", roughness=0.58, albedo_p=poster_paths[2])

    bm = bmesh.new()
    # 3 frames spaced cleanly: width each 0.48 m, gap 0.08 m -> 3*0.48 + 2*0.08 = 1.60 m
    fw, fh, fd = 0.48, 0.72, 0.04
    bar = 0.028
    xs = (-0.56, 0.0, 0.56)
    for cx in xs:
        # Back panel
        add_box(bm, cx, 0.012, 0.0, fw - 0.02, 0.016, fh - 0.02, mat_idx=0)
        # 4 frame rails (front face at y = -0.020 -> total depth 0.040 m)
        add_box(bm, cx, 0.0, fh / 2 - bar / 2, fw, fd, bar, mat_idx=0, bevel=0.004)
        add_box(bm, cx, 0.0, -fh / 2 + bar / 2, fw, fd, bar, mat_idx=0, bevel=0.004)
        add_box(bm, cx - fw / 2 + bar / 2, 0.0, 0.0, bar, fd, fh - 2 * bar, mat_idx=0, bevel=0.004)
        add_box(bm, cx + fw / 2 - bar / 2, 0.0, 0.0, bar, fd, fh - 2 * bar, mat_idx=0, bevel=0.004)
    auto_box_uv(bm, 1.5)

    # 3 poster faces facing -Y (Godot +Z) with exact UVs
    uv_layer = bm.loops.layers.uv.verify()
    pw, ph = fw - 2 * bar + 0.004, fh - 2 * bar + 0.004
    for idx, cx in enumerate(xs):
        y = 0.002
        v0 = bm.verts.new((cx - pw / 2, y, -ph / 2))
        v1 = bm.verts.new((cx + pw / 2, y, -ph / 2))
        v2 = bm.verts.new((cx + pw / 2, y, ph / 2))
        v3 = bm.verts.new((cx - pw / 2, y, ph / 2))
        f = bm.faces.new([v0, v1, v2, v3])
        f.material_index = 1 + idx
        for lp, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
            lp[uv_layer].uv = uv

    finish_object("deco_poster_set", bm, [m_oak, m_p0, m_p1, m_p2], auto_uv=False)
    export_glb("deco_poster_set.glb")


def make_deco_basket_stack() -> None:
    """0.46 x 0.78 x 0.34 m (floor): 6 nested green shopping baskets on a matte steel caddy."""
    clear_scene()
    m_steel = make_mat("deco_steel", color=(0.20, 0.23, 0.22, 1.0), metallic=0.82, roughness=0.38)
    m_green = make_mat("deco_basket_green", color=(0.17, 0.44, 0.34, 1.0), roughness=0.40)
    m_handle = make_mat("deco_handle_dark", color=(0.10, 0.12, 0.12, 1.0), roughness=0.60)

    bm = bmesh.new()
    # Steel floor caddy base + 4 tiny caster pads (0.0 .. 0.11 m)
    add_box(bm, 0.0, 0.0, 0.05, 0.44, 0.32, 0.022, mat_idx=0, bevel=0.004)
    for sx in (-0.18, 0.18):
        for sy in (-0.12, 0.12):
            add_cyl(bm, sx, sy, 0.022, 0.020, 0.020, 0.044, segs=10, mat_idx=2, rot_euler=(math.pi / 2, 0, 0))
    # Rear upright chrome/steel handle hoop
    for sx in (-0.215, 0.215):
        add_cyl(bm, sx, 0.155, 0.41, 0.011, 0.011, 0.74, segs=8, mat_idx=0)
    add_cyl(bm, 0.0, 0.155, 0.769, 0.011, 0.011, 0.44, segs=8, mat_idx=0, rot_euler=(0, math.pi / 2, 0))

    # 6 nested shopping baskets
    for i in range(6):
        zb = 0.075 + i * 0.095
        bw, bd, bh = 0.42, 0.30, 0.18
        wall_t = 0.016
        # Bottom slab
        add_box(bm, 0.0, -0.005, zb, bw - 0.06, bd - 0.05, 0.016, mat_idx=1)
        # Rim collar (flared top band)
        rz = zb + bh - 0.016
        add_box(bm, 0.0, -0.005 - bd / 2 + wall_t / 2, rz, bw, wall_t, 0.032, mat_idx=1, bevel=0.003)
        add_box(bm, 0.0, -0.005 + bd / 2 - wall_t / 2, rz, bw, wall_t, 0.032, mat_idx=1, bevel=0.003)
        add_box(bm, -bw / 2 + wall_t / 2, -0.005, rz, wall_t, bd, 0.032, mat_idx=1, bevel=0.003)
        add_box(bm, bw / 2 - wall_t / 2, -0.005, rz, wall_t, bd, 0.032, mat_idx=1, bevel=0.003)
        # Lower walls (slightly inset for nested silhouette)
        lh = bh - 0.038
        lz = zb + lh / 2 + 0.008
        add_box(bm, 0.0, -0.005 - (bd - 0.03) / 2, lz, bw - 0.03, 0.014, lh, mat_idx=1)
        add_box(bm, 0.0, -0.005 + (bd - 0.03) / 2, lz, bw - 0.03, 0.014, lh, mat_idx=1)
        add_box(bm, -(bw - 0.03) / 2, -0.005, lz, 0.014, bd - 0.03, lh, mat_idx=1)
        add_box(bm, (bw - 0.03) / 2, -0.005, lz, 0.014, bd - 0.03, lh, mat_idx=1)
        # Folded twin handles along rim top
        for sy in (-0.125, 0.115):
            add_box(bm, 0.0, sy, rz + 0.020, 0.30, 0.016, 0.012, mat_idx=2, bevel=0.002)

    # Exact target size: 0.46 x 0.78 x 0.34 m (Blender X, Z, Y)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bmesh.ops.scale(bm, vec=(0.46 / (max(xs) - min(xs)), 0.34 / (max(ys) - min(ys)), 0.78 / (max(zs) - min(zs))), verts=bm.verts)

    finish_object("deco_basket_stack", bm, [m_steel, m_green, m_handle], uv_scale=2.0)
    export_glb("deco_basket_stack.glb")


def make_deco_bench(oak_t) -> None:
    """1.40 x 0.48 x 0.44 m (floor): 4-slat warm oak customer bench with matte steel legs."""
    clear_scene()
    m_oak = make_mat("deco_oak", roughness=0.48, albedo_p=oak_t[0], rough_p=oak_t[1], normal_p=oak_t[2], normal_strength=0.65)
    m_steel = make_mat("deco_bench_steel", color=(0.14, 0.16, 0.17, 1.0), metallic=0.84, roughness=0.42)

    bm = bmesh.new()
    # 4 chamfered oak seat slats (top at exact Z = 0.48 m)
    slat_w, slat_d, slat_h = 1.40, 0.095, 0.038
    gap = 0.020
    start_y = -0.5 * (4 * slat_d + 3 * gap) + slat_d / 2
    for i in range(4):
        sy = start_y + i * (slat_d + gap)
        add_box(bm, 0.0, sy, 0.48 - slat_h / 2, slat_w, slat_d, slat_h, mat_idx=0, bevel=0.006)
    # 2 sturdy steel frame leg loops
    for sx in (-0.54, 0.54):
        # Top mounting bar
        add_box(bm, sx, 0.0, 0.425, 0.045, 0.38, 0.032, mat_idx=1, bevel=0.003)
        # Bottom floor runner bar
        add_box(bm, sx, 0.0, 0.022, 0.045, 0.41, 0.030, mat_idx=1, bevel=0.003)
        # 2 slight-angle side legs
        for sy_sign in (-1, 1):
            add_box(bm, sx, sy_sign * 0.178, 0.224, 0.042, 0.036, 0.39, mat_idx=1, bevel=0.003,
                    rot_euler=(sy_sign * 0.04, 0, 0))
    # Longitudinal stretcher bar
    add_box(bm, 0.0, 0.0, 0.18, 1.06, 0.036, 0.036, mat_idx=1, bevel=0.003)

    # Fine-tune exact depth = 0.44 m
    ys = [v.co.y for v in bm.verts]
    cur_d = max(ys) - min(ys)
    bmesh.ops.scale(bm, vec=(1.0, 0.44 / cur_d, 1.0), verts=bm.verts)

    finish_object("deco_bench", bm, [m_oak, m_steel], uv_scale=1.2)
    export_glb("deco_bench.glb")


def main() -> None:
    p = lambda n: os.path.join(TEX_TMP, n)
    oak_t = (p("oak_albedo.png"), p("oak_roughness.png"), p("oak_normal.png"))
    cer_t = (p("ceramic_albedo.png"), p("ceramic_roughness.png"), p("ceramic_normal.png"))
    leaf_t = (p("leaf_albedo.png"), p("leaf_roughness.png"))
    mat_t = (p("welcome_mat_albedo.png"), p("welcome_mat_roughness.png"), p("welcome_mat_normal.png"))
    dial_p = p("clock_dial_albedo.png")
    posters = [p("poster_mini_1.png"), p("poster_mini_2.png"), p("poster_mini_3.png")]
    for req in (*oak_t, *cer_t, *leaf_t, *mat_t, dial_p, *posters):
        if not os.path.exists(req):
            raise FileNotFoundError(f"Missing texture {req}; run tools/blender/make_v5_deco_textures.py first")

    make_deco_potted_plant(oak_t, cer_t, leaf_t)
    make_deco_welcome_mat(mat_t)
    make_deco_wall_clock(oak_t, dial_p)
    make_deco_poster_set(oak_t, posters)
    make_deco_basket_stack()
    make_deco_bench(oak_t)
    print("Done! Generated 6 low-poly PBR decoration props with embedded textures.")


if __name__ == "__main__":
    main()
