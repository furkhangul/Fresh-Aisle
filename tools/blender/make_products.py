#!/usr/bin/env python3
"""Generate all 62 product GLBs in assets/products/<id>.glb from data/products.json.
Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/make_products.py -- /tmp/fresh_aisle_labels /path/to/kenney_food_kit
"""
import bpy
import bmesh
import json
import math
import os
import sys
from mathutils import Vector, Matrix

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "products")

UNIT_SIZES = {
    "box_small": (0.14, 0.20, 0.05),
    "box_tall": (0.20, 0.30, 0.07),
    "can": (0.075, 0.11, 0.075),
    "can_drink": (0.066, 0.125, 0.066),
    "bottle_s": (0.07, 0.22, 0.07),
    "bottle_l": (0.095, 0.32, 0.095),
    "carton": (0.075, 0.20, 0.075),
    "jar": (0.08, 0.12, 0.08),
    "bag": (0.16, 0.24, 0.07),
    "tub": (0.11, 0.09, 0.11),
    "pack_big": (0.30, 0.25, 0.20),
    "bar": (0.16, 0.03, 0.06),
    "produce": (0.09, 0.09, 0.09),
    "produce_big": (0.30, 0.25, 0.30),
    "loaf": (0.25, 0.12, 0.12),
    "tray": (0.20, 0.06, 0.14),
}

# Swatch centers in UV space (Blender UV: v=0 is bottom of image, swatch strip is v in [0, 0.125])
SWATCH_BASE = (0.125, 0.0625)
SWATCH_DARK = (0.375, 0.0625)
SWATCH_LIGHT = (0.625, 0.0625)
SWATCH_METAL = (0.875, 0.0625)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_material(name: str, albedo_path: str, rough_path: str = None, metal_path: str = None,
                      normal_path: str = None, normal_strength: float = 0.55,
                      default_rough: float = 0.55, default_metal: float = 0.0,
                      albedo_image=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = default_rough
    bsdf.inputs["Metallic"].default_value = default_metal
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if albedo_image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        albedo_image.pack()
        tex.image = albedo_image
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    elif albedo_path and os.path.exists(albedo_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(albedo_path, check_existing=True)
        img.pack()
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if rough_path and os.path.exists(rough_path):
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        img_r = bpy.data.images.load(rough_path, check_existing=True)
        img_r.colorspace_settings.name = "Non-Color"
        img_r.pack()
        tex_r.image = img_r
        nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    if metal_path and os.path.exists(metal_path):
        tex_m = nt.nodes.new("ShaderNodeTexImage")
        img_m = bpy.data.images.load(metal_path, check_existing=True)
        img_m.colorspace_settings.name = "Non-Color"
        img_m.pack()
        tex_m.image = img_m
        nt.links.new(tex_m.outputs["Color"], bsdf.inputs["Metallic"])

    if normal_path and os.path.exists(normal_path):
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        img_n = bpy.data.images.load(normal_path, check_existing=True)
        img_n.colorspace_settings.name = "Non-Color"
        img_n.pack()
        tex_n.image = img_n
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def set_face_swatch(face, uv_layer, swatch_uv):
    for loop in face.loops:
        loop[uv_layer].uv = swatch_uv


def set_face_planar_uv(face, uv_layer, u_min, u_max, v_min, v_max,
                       x_min, x_max, y_min, y_max, axis="XZ", flip_u=False):
    dx = max(1e-6, x_max - x_min)
    dy = max(1e-6, y_max - y_min)
    for loop in face.loops:
        co = loop.vert.co
        if axis == "XZ":
            tx = (co.x - x_min) / dx
            ty = (co.z - y_min) / dy
        elif axis == "XY":
            tx = (co.x - x_min) / dx
            ty = (co.y - y_min) / dy
        else:
            tx = (co.y - x_min) / dx
            ty = (co.z - y_min) / dy
        tx = max(0.0, min(1.0, tx))
        ty = max(0.0, min(1.0, ty))
        if flip_u:
            tx = 1.0 - tx
        loop[uv_layer].uv = (u_min + tx * (u_max - u_min), v_min + ty * (v_max - v_min))


def create_mesh_object(name: str, bm: bmesh.types.BMesh, mat):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def build_box(name, w, h, d, mat, bevel_amt=0.003, top_on_label=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, h * 0.5), verts=bm.verts)
    if bevel_amt > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel_amt, min(w, h, d) * 0.12),
                        segments=1, affect="EDGES", clamp_overlap=True)

    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        if top_on_label and n.z > 0.7:
            # Map front label on top face (+Z Blender -> +Y Godot), oriented so front (-Y) is bottom of label
            set_face_planar_uv(f, uv_layer, 0.01, 0.49, 0.13, 0.99, -w / 2, w / 2, -d / 2, d / 2, axis="XY")
        elif n.y < -0.7:
            # Front face (-Y Blender -> +Z Godot)
            set_face_planar_uv(f, uv_layer, 0.01, 0.49, 0.13, 0.99, -w / 2, w / 2, 0.0, h, axis="XZ")
        elif n.y > 0.7:
            # Back face (+Y Blender -> -Z Godot)
            set_face_planar_uv(f, uv_layer, 0.51, 0.99, 0.13, 0.99, -w / 2, w / 2, 0.0, h, axis="XZ", flip_u=True)
        elif n.z > 0.7:
            set_face_swatch(f, uv_layer, SWATCH_DARK if top_on_label else SWATCH_BASE)
        elif n.z < -0.7:
            set_face_swatch(f, uv_layer, SWATCH_DARK)
        else:
            set_face_swatch(f, uv_layer, SWATCH_BASE)
    return create_mesh_object(name, bm, mat)


def build_lathe(name, profile, segs, mat, label_z_range, cap_z_min=None, metal_z_ranges=None):
    """Build a surface of revolution from profile = [(r, z), ...] bottom to top.
    UVs map front (-Y Blender / +Z Godot) cleanly onto u in [0, 0.5], back onto [0.5, 1.0].
    """
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r <= 1e-5:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v])
        else:
            ring = []
            for i in range(segs):
                # Angle 0 at -Y (front), increasing counter-clockwise to +X
                ang = (2.0 * math.pi * i) / segs
                x = math.sin(ang) * r
                y = -math.cos(ang) * r
                ring.append(bm.verts.new((x, y, z)))
            rings.append(ring)

    # Connect adjacent rings
    for ri in range(len(rings) - 1):
        r0 = rings[ri]
        r1 = rings[ri + 1]
        if len(r0) == 1 and len(r1) > 1:
            c = r0[0]
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new((c, r1[ni], r1[i]))
        elif len(r0) > 1 and len(r1) == 1:
            c = r1[0]
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new((r0[i], r0[ni], c))
        elif len(r0) > 1 and len(r1) > 1:
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    uv_layer = bm.loops.layers.uv.verify()
    lz0, lz1 = label_z_range
    metal_z_ranges = metal_z_ranges or []

    for f in bm.faces:
        cz = sum(v.co.z for v in f.verts) / len(f.verts)
        in_metal = any(mz0 <= cz <= mz1 for mz0, mz1 in metal_z_ranges)
        if in_metal:
            set_face_swatch(f, uv_layer, SWATCH_METAL)
        elif cap_z_min is not None and cz >= cap_z_min:
            set_face_swatch(f, uv_layer, SWATCH_DARK)
        elif lz0 <= cz <= lz1 and abs(f.normal.z) < 0.7:
            # Wrap label around cylinder: front (-Y, ang=0) -> u=0.25, +X (ang=+pi/2) -> u=0.50,
            # back (+Y, ang=pi) -> u=0.75, -X (ang=-pi/2) -> u=0.00 / 1.00
            # Handle seam cleanly per face
            us = []
            for loop in f.loops:
                co = loop.vert.co
                ang = math.atan2(co.x, -co.y)  # -pi .. pi, 0 at front (-Y)
                u = 0.25 + ang / (2.0 * math.pi)  # -0.25 .. 0.75
                if u < 0.0:
                    u += 1.0
                us.append(u)
            if max(us) - min(us) > 0.5:
                us = [u + 1.0 if u < 0.5 else u for u in us]
            for loop, u in zip(f.loops, us):
                tz = (loop.vert.co.z - lz0) / max(1e-6, lz1 - lz0)
                v = 0.13 + max(0.0, min(1.0, tz)) * 0.86
                loop[uv_layer].uv = (min(0.999, max(0.001, u % 1.0 if u < 1.0 else 0.999)), v)
        else:
            set_face_swatch(f, uv_layer, SWATCH_BASE)

    obj = create_mesh_object(name, bm, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def build_can(name, w, h, d, mat):
    r = w * 0.5
    rim = r * 0.94
    profile = [
        (0.0, 0.003),
        (rim * 0.92, 0.003),
        (rim, 0.0),
        (r, 0.0),
        (r, 0.007),
        (r * 0.985, 0.008),
        (r * 0.985, h - 0.008),
        (r, h - 0.007),
        (r, h),
        (rim, h),
        (rim * 0.92, h - 0.004),
        (0.0, h - 0.004),
    ]
    return build_lathe(name, profile, 20, mat, label_z_range=(0.008, h - 0.008),
                       metal_z_ranges=[(-0.01, 0.0085), (h - 0.0085, h + 0.01)])


def build_can_drink(name, w, h, d, mat):
    r = w * 0.5
    top_r = r * 0.82
    profile = [
        (0.0, 0.004),
        (r * 0.78, 0.004),
        (r * 0.84, 0.0),
        (r * 0.92, 0.006),
        (r, 0.014),
        (r, h * 0.84),
        (top_r, h * 0.95),
        (top_r, h),
        (top_r * 0.90, h),
        (top_r * 0.86, h - 0.004),
        (0.0, h - 0.004),
    ]
    return build_lathe(name, profile, 20, mat, label_z_range=(0.014, h * 0.84),
                       metal_z_ranges=[(-0.01, 0.013), (h * 0.94, h + 0.01)])


def build_bottle(name, w, h, d, mat, is_large=False):
    r = w * 0.5
    neck_r = r * (0.34 if is_large else 0.36)
    cap_r = neck_r * 1.12
    profile = [
        (0.0, 0.003),
        (r * 0.82, 0.0),
        (r * 0.98, 0.008),
        (r, h * 0.06),
        (r, h * 0.58),
        (r * 0.96, h * 0.65),
        (r * 0.76, h * 0.74),
        (neck_r * 1.15, h * 0.82),
        (neck_r, h * 0.88),
        (cap_r, h * 0.89),
        (cap_r, h * 0.995),
        (cap_r * 0.90, h),
        (0.0, h),
    ]
    return build_lathe(name, profile, 20, mat, label_z_range=(h * 0.14, h * 0.56),
                       cap_z_min=h * 0.885)


def build_jar(name, w, h, d, mat):
    r = w * 0.5
    lid_r = r * 0.84
    profile = [
        (0.0, 0.002),
        (r * 0.86, 0.0),
        (r, h * 0.06),
        (r, h * 0.72),
        (r * 0.88, h * 0.80),
        (lid_r * 0.92, h * 0.84),
        (lid_r, h * 0.85),
        (lid_r, h * 0.99),
        (lid_r * 0.94, h),
        (0.0, h),
    ]
    return build_lathe(name, profile, 20, mat, label_z_range=(h * 0.12, h * 0.70),
                       cap_z_min=h * 0.845)


def build_tub(name, w, h, d, mat):
    r_top = w * 0.5
    r_bot = r_top * 0.78
    profile = [
        (0.0, 0.0),
        (r_bot, 0.0),
        (r_top * 0.94, h * 0.82),
        (r_top, h * 0.84),
        (r_top, h * 0.985),
        (r_top * 0.95, h),
        (0.0, h),
    ]
    return build_lathe(name, profile, 20, mat, label_z_range=(h * 0.06, h * 0.80),
                       cap_z_min=h * 0.83)


def build_carton(name, w, h, d, mat):
    """Gable-top dairy/juice carton."""
    bm = bmesh.new()
    body_h = h * 0.76
    gable_h = h * 0.92
    fin_d = d * 0.10
    hw, hd = w * 0.5, d * 0.5

    # Bottom ring
    b0 = bm.verts.new((-hw, -hd, 0.0))
    b1 = bm.verts.new((hw, -hd, 0.0))
    b2 = bm.verts.new((hw, hd, 0.0))
    b3 = bm.verts.new((-hw, hd, 0.0))
    # Shoulder ring
    s0 = bm.verts.new((-hw, -hd, body_h))
    s1 = bm.verts.new((hw, -hd, body_h))
    s2 = bm.verts.new((hw, hd, body_h))
    s3 = bm.verts.new((-hw, hd, body_h))
    # Gable ridge base
    g0 = bm.verts.new((-hw, -fin_d * 0.5, gable_h))
    g1 = bm.verts.new((hw, -fin_d * 0.5, gable_h))
    g2 = bm.verts.new((hw, fin_d * 0.5, gable_h))
    g3 = bm.verts.new((-hw, fin_d * 0.5, gable_h))
    # Fin top
    t0 = bm.verts.new((-hw, -fin_d * 0.5, h))
    t1 = bm.verts.new((hw, -fin_d * 0.5, h))
    t2 = bm.verts.new((hw, fin_d * 0.5, h))
    t3 = bm.verts.new((-hw, fin_d * 0.5, h))

    # Bottom
    f_bot = bm.faces.new((b0, b3, b2, b1))
    # Body 4 sides
    f_front = bm.faces.new((b0, b1, s1, s0))
    f_right = bm.faces.new((b1, b2, s2, s1))
    f_back = bm.faces.new((b2, b3, s3, s2))
    f_left = bm.faces.new((b3, b0, s0, s3))
    # Gable slopes & end triangles
    f_gfront = bm.faces.new((s0, s1, g1, g0))
    f_gback = bm.faces.new((s2, s3, g3, g2))
    f_gright = bm.faces.new((s1, s2, g2, g1))
    f_gleft = bm.faces.new((s3, s0, g0, g3))
    # Top fin
    f_ffront = bm.faces.new((g0, g1, t1, t0))
    f_fback = bm.faces.new((g2, g3, t3, t2))
    f_fright = bm.faces.new((g1, g2, t2, t1))
    f_fleft = bm.faces.new((g3, g0, t0, t3))
    f_ftop = bm.faces.new((t0, t1, t2, t3))

    uv_layer = bm.loops.layers.uv.verify()
    set_face_planar_uv(f_front, uv_layer, 0.01, 0.49, 0.13, 0.99, -hw, hw, 0.0, body_h, axis="XZ")
    set_face_planar_uv(f_back, uv_layer, 0.51, 0.99, 0.13, 0.99, -hw, hw, 0.0, body_h, axis="XZ", flip_u=True)
    for f in (f_right, f_left, f_bot):
        set_face_swatch(f, uv_layer, SWATCH_BASE)
    for f in (f_gfront, f_gback, f_gright, f_gleft):
        set_face_swatch(f, uv_layer, SWATCH_LIGHT)
    for f in (f_ffront, f_fback, f_fright, f_fleft, f_ftop):
        set_face_swatch(f, uv_layer, SWATCH_DARK)

    return create_mesh_object(name, bm, mat)


def build_bag(name, w, h, d, mat):
    """Pillow-style snack/grain/frozen bag with crimped top and bottom fins."""
    bm = bmesh.new()
    nx, nz = 6, 8
    hw, hd = w * 0.5, d * 0.5
    crimp = h * 0.07

    def depth_at(u, v):
        # u in [-1, 1], v in [0, 1]
        if v <= 0.07 or v >= 0.93:
            return 0.002
        # Smooth pillow puff
        vn = (v - 0.07) / 0.86
        vz = math.sin(vn * math.pi)
        vx = math.cos(u * math.pi * 0.5)
        return max(0.002, hd * (0.28 + 0.72 * (vz ** 0.75) * (0.35 + 0.65 * (vx ** 0.65))))

    # Create front grid (y = -depth) and back grid (y = +depth)
    front_grid = []
    back_grid = []
    for iz in range(nz + 1):
        v = iz / nz
        z = v * h
        frow, brow = [], []
        for ix in range(nx + 1):
            u = (ix / nx) * 2.0 - 1.0
            # Slight inward waist pinch at very top/bottom
            xw = hw * (0.98 if (iz == 0 or iz == nz) else 1.0)
            x = u * xw
            yd = depth_at(u, v)
            frow.append(bm.verts.new((x, -yd, z)))
            brow.append(bm.verts.new((x, yd, z)))
        front_grid.append(frow)
        back_grid.append(brow)

    uv_layer = bm.loops.layers.uv.verify()
    # Front faces
    for iz in range(nz):
        for ix in range(nx):
            f = bm.faces.new((front_grid[iz][ix], front_grid[iz][ix + 1],
                              front_grid[iz + 1][ix + 1], front_grid[iz + 1][ix]))
            if iz == 0 or iz == nz - 1:
                set_face_swatch(f, uv_layer, SWATCH_DARK)
            else:
                set_face_planar_uv(f, uv_layer, 0.01, 0.49, 0.13, 0.99, -hw, hw, crimp, h - crimp, axis="XZ")
    # Back faces
    for iz in range(nz):
        for ix in range(nx):
            f = bm.faces.new((back_grid[iz][ix + 1], back_grid[iz][ix],
                              back_grid[iz + 1][ix], back_grid[iz + 1][ix + 1]))
            if iz == 0 or iz == nz - 1:
                set_face_swatch(f, uv_layer, SWATCH_DARK)
            else:
                set_face_planar_uv(f, uv_layer, 0.51, 0.99, 0.13, 0.99, -hw, hw, crimp, h - crimp, axis="XZ", flip_u=True)
    # Side seals & top/bottom seams
    for iz in range(nz):
        fl = bm.faces.new((back_grid[iz][0], front_grid[iz][0], front_grid[iz + 1][0], back_grid[iz + 1][0]))
        fr = bm.faces.new((front_grid[iz][nx], back_grid[iz][nx], back_grid[iz + 1][nx], front_grid[iz + 1][nx]))
        set_face_swatch(fl, uv_layer, SWATCH_BASE)
        set_face_swatch(fr, uv_layer, SWATCH_BASE)
    for ix in range(nx):
        fb = bm.faces.new((back_grid[0][ix], back_grid[0][ix + 1], front_grid[0][ix + 1], front_grid[0][ix]))
        ft = bm.faces.new((front_grid[nz][ix], front_grid[nz][ix + 1], back_grid[nz][ix + 1], back_grid[nz][ix]))
        set_face_swatch(fb, uv_layer, SWATCH_DARK)
        set_face_swatch(ft, uv_layer, SWATCH_DARK)

    obj = create_mesh_object(name, bm, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def build_bar(name, w, h, d, mat):
    """Chocolate bar with pillowed wrapper and crimped left/right ends."""
    bm = bmesh.new()
    hw, hd = w * 0.5, d * 0.5
    crimp = w * 0.08
    xs = [-hw, -hw + crimp, 0.0, hw - crimp, hw]
    ys = [-hd, hd]
    zs = [0.0, h]
    # Build main wrapped bar body as bevelled box + crimped end tabs
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w - 2 * crimp, d, h), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, h * 0.5), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.004, segments=1, affect="EDGES", clamp_overlap=True)
    # Add crimped foil flaps on -X and +X
    for side in (-1.0, 1.0):
        res = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(crimp, d * 0.96, h * 0.16), verts=res["verts"])
        bmesh.ops.translate(bm, vec=(side * (hw - crimp * 0.5), 0.0, h * 0.5), verts=res["verts"])

    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        cx = sum(v.co.x for v in f.verts) / len(f.verts)
        if abs(cx) > hw - crimp:
            set_face_swatch(f, uv_layer, SWATCH_DARK)
        elif n.z > 0.7:
            set_face_planar_uv(f, uv_layer, 0.01, 0.49, 0.13, 0.99, -hw + crimp, hw - crimp, -hd, hd, axis="XY")
        elif n.z < -0.7:
            set_face_planar_uv(f, uv_layer, 0.51, 0.99, 0.13, 0.99, -hw + crimp, hw - crimp, -hd, hd, axis="XY", flip_u=True)
        elif n.y < -0.7:
            set_face_planar_uv(f, uv_layer, 0.02, 0.48, 0.45, 0.65, -hw + crimp, hw - crimp, 0.0, h, axis="XZ")
        else:
            set_face_swatch(f, uv_layer, SWATCH_BASE)
    return create_mesh_object(name, bm, mat)


def build_pack_big(name, w, h, d, mat, pid):
    """Big retail pack (toilet paper 3x3 poly-pack or compact umbrella display pack)."""
    obj = build_box(name, w, h, d, mat, bevel_amt=0.016, top_on_label=False)
    return obj


def build_tray_wrapped(name, w, h, d, mat):
    """Wrapped dairy/meat/deli tray with prominent top & front label."""
    return build_box(name, w, h, d, mat, bevel_amt=0.005, top_on_label=True)


def build_loaf(name, w, h, d, mat):
    """Rounded artisan bakery loaf with scored dome top and flat bottom."""
    bm = bmesh.new()
    segs_x = 12
    segs_y = 8
    hw, hd = w * 0.5, d * 0.5
    grid = []
    # Build bottom rim + rounded arched top
    for ix in range(segs_x + 1):
        tx = ix / segs_x
        x = (tx * 2.0 - 1.0) * hw
        end_taper = math.sqrt(max(0.18, 1.0 - (0.82 * (tx * 2.0 - 1.0)) ** 4))
        ring = []
        for iy in range(segs_y + 1):
            ang = math.pi * (iy / segs_y)  # 0 (front -Y) -> pi (back +Y)
            y = -math.cos(ang) * hd * end_taper
            z = math.sin(ang) * h * (0.88 + 0.12 * end_taper)
            # Subtle artisan diagonal scoring dips on top dome
            if z > h * 0.55:
                score = abs(math.sin((x / max(1e-4, w) + y / max(1e-4, d)) * math.pi * 4.5))
                z -= h * 0.045 * max(0.0, 0.25 - score)
            ring.append(bm.verts.new((x, y, max(0.0, z))))
        grid.append(ring)

    uv_layer = bm.loops.layers.uv.verify()
    for ix in range(segs_x):
        for iy in range(segs_y):
            f = bm.faces.new((grid[ix][iy], grid[ix + 1][iy], grid[ix + 1][iy + 1], grid[ix][iy + 1]))
            f.smooth = True
            for loop in f.loops:
                co = loop.vert.co
                u = 0.02 + 0.46 * ((co.x + hw) / w)
                v = 0.14 + 0.84 * ((co.y + hd) / d)
                loop[uv_layer].uv = (max(0.01, min(0.49, u)), max(0.13, min(0.99, v)))
    # Close bottom flat face
    bot_verts = [grid[ix][0] for ix in range(segs_x + 1)] + [grid[ix][segs_y] for ix in range(segs_x, -1, -1)]
    fb = bm.faces.new(bot_verts)
    set_face_swatch(fb, uv_layer, SWATCH_DARK)
    # Close left/right ends
    fl = bm.faces.new(grid[0][::-1])
    fr = bm.faces.new(grid[segs_x])
    set_face_swatch(fl, uv_layer, SWATCH_BASE)
    set_face_swatch(fr, uv_layer, SWATCH_BASE)
    obj = create_mesh_object(name, bm, mat)
    return obj


def build_produce_generic(name, w, h, d, mat):
    """Organic rounded fruit/veg silhouette with subtle stem dimple."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        bump = 1.0 + 0.04 * math.sin(x * 3.1 + y * 2.4)
        v.co.x = x * bump
        v.co.y = y * bump
        v.co.z = z * 0.92 * (0.90 if z > 0.75 else 1.0)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for loop in f.loops:
            n = loop.vert.co.normalized()
            loop[uv_layer].uv = (0.5 + math.atan2(n.y, n.x) / (2.0 * math.pi),
                                 0.5 + math.asin(max(-1.0, min(1.0, n.z))) / math.pi)
    obj = create_mesh_object(name, bm, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def build_potato(name, w, h, d, albedo_path, normal_path=None):
    mat = make_pbr_material(
        f"mat_{name}", albedo_path, normal_path=normal_path,
        normal_strength=0.60, default_rough=0.85,
    )
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        bump = 1.0 + 0.09 * math.sin(x * 3.7 + y * 2.1) + 0.06 * math.cos(z * 4.3 - x * 2.5)
        v.co.x = x * bump * 1.15
        v.co.y = y * bump * 0.95
        v.co.z = z * bump * 0.85
    # Generate spherical UV
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for loop in f.loops:
            n = loop.vert.co.normalized()
            u = 0.5 + math.atan2(n.y, n.x) / (2.0 * math.pi)
            v = 0.5 + math.asin(max(-1.0, min(1.0, n.z))) / math.pi
            loop[uv_layer].uv = (u, v)
    obj = create_mesh_object(name, bm, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    normalize_object_to_aabb(obj, w, h, d)
    return obj


def build_watermelon(name, w, h, d, albedo_path, normal_path=None):
    mat = make_pbr_material(
        f"mat_{name}", albedo_path, normal_path=normal_path,
        normal_strength=0.45, default_rough=0.42,
    )
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=12, radius=1.0)
    for v in bm.verts:
        v.co.x *= 1.0
        v.co.y *= 1.0
        v.co.z *= 0.84
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for loop in f.loops:
            n = loop.vert.co.normalized()
            u = 0.5 + math.atan2(n.y, n.x) / (2.0 * math.pi)
            v = 0.5 + math.asin(max(-1.0, min(1.0, n.z))) / math.pi
            loop[uv_layer].uv = (u, v)
    obj = create_mesh_object(name, bm, mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    normalize_object_to_aabb(obj, w, h, d)
    return obj


def normalize_object_to_aabb(obj, target_w, target_h, target_d):
    """Scale and translate mesh vertices directly (applied transforms) so AABB is
    exact (target_w, target_d, target_h) in Blender (X, Y, Z) with origin at bottom center.
    """
    bpy.context.view_layer.update()
    mesh = obj.data
    # Bake current world transform into mesh vertices
    mw = obj.matrix_world.copy()
    for v in mesh.vertices:
        v.co = mw @ v.co
    obj.matrix_world = Matrix.Identity(4)

    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.y for v in mesh.vertices]
    zs = [v.co.z for v in mesh.vertices]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    zmin = min(zs)
    cur_x = max(1e-6, max(xs) - min(xs))
    cur_y = max(1e-6, max(ys) - min(ys))
    cur_z = max(1e-6, max(zs) - min(zs))

    sx = target_w / cur_x
    sy = target_d / cur_y
    sz = target_h / cur_z
    for v in mesh.vertices:
        v.co.x = (v.co.x - cx) * sx
        v.co.y = (v.co.y - cy) * sy
        v.co.z = (v.co.z - zmin) * sz
    mesh.update()


def import_kenney_product(pid, kenney_glb, target_w, target_h, target_d, colormap_512,
                          arrange="single"):
    bpy.ops.import_scene.gltf(filepath=kenney_glb)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    # Remove any non-mesh empties/parents after baking world matrix
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    # Join if multiple meshes
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    base_obj = bpy.context.view_layer.objects.active
    base_obj.name = pid

    # Bake current transform into vertices
    mw = base_obj.matrix_world.copy()
    for v in base_obj.data.vertices:
        v.co = mw @ v.co
    base_obj.matrix_world = Matrix.Identity(4)

    # Multi-unit arrangements for natural bunches/packs
    if arrange == "banana_bunch":
        # 3 bananas fanned in a small bunch
        copies = [base_obj]
        for ang, dx, dy in [(0.32, 0.04, 0.02), (-0.32, -0.04, 0.02)]:
            dup = base_obj.copy()
            dup.data = base_obj.data.copy()
            bpy.context.collection.objects.link(dup)
            dup.rotation_euler = (0.15, ang, ang * 0.8)
            dup.location = (dx, dy, 0.02)
            copies.append(dup)
        bpy.ops.object.select_all(action="DESELECT")
        for c in copies:
            c.select_set(True)
        bpy.context.view_layer.objects.active = base_obj
        bpy.ops.object.join()
    elif arrange == "carrot_bundle":
        copies = [base_obj]
        base_obj.rotation_euler = (1.15, 0.0, 0.15)
        for rx, ry, rz, dx, dy, dz in [
            (1.22, 0.2, -0.25, 0.14, 0.06, 0.03),
            (1.08, -0.22, 0.35, -0.14, -0.05, 0.02),
        ]:
            dup = base_obj.copy()
            dup.data = base_obj.data.copy()
            bpy.context.collection.objects.link(dup)
            dup.rotation_euler = (rx, ry, rz)
            dup.location = (dx, dy, dz)
            copies.append(dup)
        bpy.ops.object.select_all(action="DESELECT")
        for c in copies:
            c.select_set(True)
        bpy.context.view_layer.objects.active = base_obj
        bpy.ops.object.join()
    elif arrange == "baguette_pair":
        dup = base_obj.copy()
        dup.data = base_obj.data.copy()
        bpy.context.collection.objects.link(dup)
        base_obj.location = (0.0, -0.13, 0.0)
        dup.location = (0.0, 0.13, 0.0)
        dup.rotation_euler = (0.0, 0.0, 0.08)
        bpy.ops.object.select_all(action="DESELECT")
        base_obj.select_set(True)
        dup.select_set(True)
        bpy.context.view_layer.objects.active = base_obj
        bpy.ops.object.join()
    elif arrange == "croissant_4":
        copies = []
        positions = [(-0.22, -0.18), (0.22, -0.18), (-0.22, 0.18), (0.22, 0.18)]
        for idx, (px, py) in enumerate(positions):
            if idx == 0:
                o = base_obj
            else:
                o = base_obj.copy()
                o.data = base_obj.data.copy()
                bpy.context.collection.objects.link(o)
            o.location = (px, py, 0.02)
            o.rotation_euler = (0.0, 0.0, 0.15 if idx % 2 == 0 else -0.15)
            copies.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        for c in copies:
            c.select_set(True)
        bpy.context.view_layer.objects.active = base_obj
        bpy.ops.object.join()

    # Replace material with single clean PBR material using 512px colormap
    mat = make_pbr_material(f"mat_{pid}", colormap_512, default_rough=0.62)
    base_obj.data.materials.clear()
    base_obj.data.materials.append(mat)

    normalize_object_to_aabb(base_obj, target_w, target_h, target_d)
    return base_obj


KENNEY_ROUGHNESS = {
    "apple": 0.32,
    "tomato": 0.30,
    "orange": 0.36,
    "banana": 0.48,
    "onion": 0.50,
    "carrot": 0.46,
    "pumpkin": 0.52,
    "lettuce": 0.58,
    "bread_loaf": 0.86,
    "baguette": 0.84,
    "croissants": 0.85,
}

NORMAL_STRENGTH_BY_KIND = {
    "box_small": 0.55,
    "box_tall": 0.55,
    "pack_big": 0.60,
    "carton": 0.55,
    "can": 0.55,
    "can_drink": 0.45,
    "bag": 0.65,
    "bottle_s": 0.50,
    "bottle_l": 0.50,
    "jar": 0.50,
    "bar": 0.60,
    "tub": 0.55,
    "tray": 0.55,
    "loaf": 0.50,
    "produce": 0.48,
    "produce_big": 0.48,
}


def patch_existing_kenney_product(pid, existing_glb, normal_path):
    """Patch an existing Kenney Food Kit GLB in-place:
    preserve exact mesh geometry, dimensions, origin, and embedded albedo colormap,
    while attaching calibrated roughness, subtle tangent normal map, and backface culling.
    """
    bpy.ops.import_scene.gltf(filepath=existing_glb)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh found in existing Kenney GLB: {existing_glb}")
    obj = meshes[0]

    # Recover existing embedded colormap image
    albedo_img = None
    for mat in obj.data.materials:
        if mat and mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image is not None:
                    # Prefer colormap albedo over any normal map if re-patched
                    if "normal" not in node.image.name.lower():
                        albedo_img = node.image
                        break
        if albedo_img is not None:
            break
    if albedo_img is None:
        raise RuntimeError(f"No embedded albedo image found in {existing_glb}")

    rough_val = KENNEY_ROUGHNESS.get(pid, 0.50)
    n_strength = 0.50 if pid in ("bread_loaf", "baguette", "croissants", "lettuce") else 0.45
    new_mat = make_pbr_material(
        f"mat_{pid}",
        albedo_path=None,
        normal_path=normal_path,
        normal_strength=n_strength,
        default_rough=rough_val,
        default_metal=0.0,
        albedo_image=albedo_img,
    )
    obj.data.materials.clear()
    obj.data.materials.append(new_mat)
    # Remove any unreferenced old materials so GLB has strictly 1 material
    for m in list(bpy.data.materials):
        if m != new_mat:
            bpy.data.materials.remove(m, do_unlink=True)
    return obj


def export_glb(filepath: str):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    tmp_path = filepath + ".tmp.glb"
    bpy.ops.export_scene.gltf(
        filepath=tmp_path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_texcoords=True,
        export_normals=True,
    )
    os.replace(tmp_path, filepath)


def main():
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    only_missing = "--only-missing" in extra
    only_ids = None
    pos_args = []
    i = 0
    while i < len(extra):
        if extra[i] == "--only-missing":
            i += 1
        elif extra[i] == "--ids" and i + 1 < len(extra):
            only_ids = set(extra[i + 1].split(","))
            i += 2
        else:
            pos_args.append(extra[i])
            i += 1
    label_dir = pos_args[0] if len(pos_args) > 0 else "/tmp/fresh_aisle_labels"
    kenney_dir = pos_args[1] if len(pos_args) > 1 else ""

    # Prepare 512px colormap for Kenney Food Kit if available
    colormap_512 = os.path.join(label_dir, "kenney_food_colormap_512.png")
    if kenney_dir:
        src_cm = os.path.join(kenney_dir, "Models", "GLB format", "Textures", "colormap.png")
        if not os.path.exists(src_cm):
            # Look inside extracted folder
            for root, _, files in os.walk(kenney_dir):
                if "colormap.png" in files:
                    src_cm = os.path.join(root, "colormap.png")
                    break
        if os.path.exists(src_cm):
            # Use Blender image API to resize to <= 512px cleanly
            clear_scene()
            img = bpy.data.images.load(src_cm)
            if img.size[0] > 512 or img.size[1] > 512:
                img.scale(512, 512)
            img.filepath_raw = colormap_512
            img.file_format = "PNG"
            img.save()

    with open(os.path.join(REPO_ROOT, "data", "products.json"), "r", encoding="utf-8") as f:
        products = json.load(f)["products"]

    kenney_map = {
        "apple": ("apple.glb", "single"),
        "banana": ("banana.glb", "banana_bunch"),
        "orange": ("orange.glb", "single"),
        "tomato": ("tomato.glb", "single"),
        "onion": ("onion.glb", "single"),
        "lettuce": ("cabbage.glb", "single"),
        "carrot": ("carrot.glb", "carrot_bundle"),
        "pumpkin": ("pumpkin.glb", "single"),
        "bread_loaf": ("loaf.glb", "single"),
        "baguette": ("loaf-baguette.glb", "baguette_pair"),
        "croissants": ("croissant.glb", "croissant_4"),
    }

    kenney_glb_dir = os.path.join(kenney_dir, "Models", "GLB format") if kenney_dir else ""
    os.makedirs(OUT_DIR, exist_ok=True)

    generated = 0
    for prod in products:
        pid = prod["id"]
        if only_ids is not None and pid not in only_ids:
            continue
        out_path = os.path.join(OUT_DIR, f"{pid}.glb")
        if only_missing and os.path.exists(out_path):
            continue
        kind = prod["visual"]["kind"]
        w, h, d = UNIT_SIZES[kind]
        clear_scene()

        normal_path = os.path.join(label_dir, f"{pid}_normal.png")

        if pid in kenney_map:
            if kenney_glb_dir and os.path.isdir(kenney_glb_dir):
                kfn, arrange = kenney_map[pid]
                kpath = os.path.join(kenney_glb_dir, kfn)
                obj = import_kenney_product(pid, kpath, w, h, d, colormap_512, arrange=arrange)
            elif os.path.exists(out_path):
                obj = patch_existing_kenney_product(pid, out_path, normal_path)
            else:
                raise RuntimeError(f"Kenney source missing for {pid} and no existing GLB at {out_path}")
        elif pid == "potato":
            obj = build_potato(pid, w, h, d, os.path.join(label_dir, "potato_albedo.png"), normal_path=normal_path)
        elif pid == "watermelon":
            obj = build_watermelon(pid, w, h, d, os.path.join(label_dir, "watermelon_albedo.png"), normal_path=normal_path)
        else:
            albedo = os.path.join(label_dir, f"{pid}_albedo.png")
            rough = os.path.join(label_dir, f"{pid}_rough.png")
            metal = os.path.join(label_dir, f"{pid}_metal.png")
            n_strength = NORMAL_STRENGTH_BY_KIND.get(kind, 0.55)
            mat = make_pbr_material(f"mat_{pid}", albedo, rough, metal,
                                    normal_path=normal_path, normal_strength=n_strength)

            if kind in ("box_small", "box_tall"):
                obj = build_box(pid, w, h, d, mat)
            elif kind == "can":
                obj = build_can(pid, w, h, d, mat)
            elif kind == "can_drink":
                obj = build_can_drink(pid, w, h, d, mat)
            elif kind == "bottle_s":
                obj = build_bottle(pid, w, h, d, mat, is_large=False)
            elif kind == "bottle_l":
                obj = build_bottle(pid, w, h, d, mat, is_large=True)
            elif kind == "carton":
                obj = build_carton(pid, w, h, d, mat)
            elif kind == "jar":
                obj = build_jar(pid, w, h, d, mat)
            elif kind == "bag":
                obj = build_bag(pid, w, h, d, mat)
            elif kind == "tub":
                obj = build_tub(pid, w, h, d, mat)
            elif kind == "pack_big":
                obj = build_pack_big(pid, w, h, d, mat, pid)
            elif kind == "bar":
                obj = build_bar(pid, w, h, d, mat)
            elif kind == "tray":
                obj = build_tray_wrapped(pid, w, h, d, mat)
            elif kind == "loaf":
                obj = build_loaf(pid, w, h, d, mat)
            elif kind in ("produce", "produce_big"):
                obj = build_produce_generic(pid, w, h, d, mat)
            else:
                obj = build_box(pid, w, h, d, mat)

            # Enforce exact AABB & bottom-centre origin
            normalize_object_to_aabb(obj, w, h, d)

        obj.data.calc_loop_triangles()
        tris = len(obj.data.loop_triangles)
        out_path = os.path.join(OUT_DIR, f"{pid}.glb")
        export_glb(out_path)
        generated += 1
        print(f"Exported {pid:18s} ({kind:11s}) tris={tris:4d} dims=({w:.3f},{h:.3f},{d:.3f})")

    print(f"Done! Generated {generated} products in {OUT_DIR}")


if __name__ == "__main__":
    main()
