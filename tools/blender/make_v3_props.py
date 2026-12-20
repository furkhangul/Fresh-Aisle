#!/usr/bin/env python3
"""Generate 7 v3 store fixture & prop GLBs in assets/props/.
Does NOT touch endcap.glb or any existing v1/v2 prop GLBs.

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/make_v3_props.py
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX_ROOT = os.path.join(REPO_ROOT, "assets", "textures")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "props")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color=(0.8, 0.8, 0.8, 1.0), metallic=0.0, roughness=0.5,
             alpha=1.0, emission=None, emission_strength=0.0, tex_folder=None, uv_scale=1.0,
             double_sided=False, image_path=None, emit_image_strength=0.0, packed_image=None,
             emit_image=None, metallic_image=None):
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

    if tex_folder:
        folder = os.path.join(TEX_ROOT, tex_folder)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        albedo_p = os.path.join(folder, "albedo.png")
        if os.path.exists(albedo_p):
            ti = nt.nodes.new("ShaderNodeTexImage")
            img = bpy.data.images.load(albedo_p, check_existing=True)
            img.pack()
            ti.image = img
            nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])
            nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])

        rough_p = os.path.join(folder, "roughness.png")
        if os.path.exists(rough_p):
            tr = nt.nodes.new("ShaderNodeTexImage")
            imgr = bpy.data.images.load(rough_p, check_existing=True)
            imgr.colorspace_settings.name = "Non-Color"
            imgr.pack()
            tr.image = imgr
            nt.links.new(mp.outputs["Vector"], tr.inputs["Vector"])
            nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])

        norm_p = os.path.join(folder, "normal.png")
        if os.path.exists(norm_p):
            tn = nt.nodes.new("ShaderNodeTexImage")
            imgn = bpy.data.images.load(norm_p, check_existing=True)
            imgn.colorspace_settings.name = "Non-Color"
            imgn.pack()
            tn.image = imgn
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 0.65
            nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
            nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _make_zone_images(prefix, zones):
    """Build packed albedo, emission, and metallic atlas strips (16px tall) for multi-role mats.
    zones: list of (albedo_rgba, emission_rgba, metallic_float)
    """
    zw = 16
    w = zw * len(zones)
    h = 16
    alb = bpy.data.images.new(f"{prefix}_alb", width=w, height=h)
    emi = bpy.data.images.new(f"{prefix}_emi", width=w, height=h)
    met = bpy.data.images.new(f"{prefix}_met", width=w, height=h)
    emi.colorspace_settings.name = "sRGB"
    met.colorspace_settings.name = "Non-Color"
    pa, pe, pm = [], [], []
    for _y in range(h):
        for z_alb, z_emi, z_met in zones:
            for _x in range(zw):
                pa.extend(z_alb)
                pe.extend(z_emi)
                pm.extend([z_met, z_met, z_met, 1.0])
    alb.pixels.foreach_set(pa)
    emi.pixels.foreach_set(pe)
    met.pixels.foreach_set(pm)
    alb.pack()
    emi.pack()
    met.pack()
    return alb, emi, met


def _remap_mat_uv(bm, mat_idx, u_range):
    uv_layer = bm.loops.layers.uv.verify()
    u0, u1 = u_range
    um = (u0 + u1) * 0.5
    for f in bm.faces:
        if f.material_index == mat_idx:
            for loop in f.loops:
                loop[uv_layer].uv = (um, 0.5)


def _set_faces_uv(faces, bm, u_range):
    uv_layer = bm.loops.layers.uv.verify()
    u0, u1 = u_range
    um = (u0 + u1) * 0.5
    for f in faces:
        for loop in f.loops:
            loop[uv_layer].uv = (um, 0.5)


def add_box(bm, cx, cy, cz, sx, sy, sz, mat_idx=0, bevel=0.0, rot_euler=None):
    """Add an axis-aligned or rotated box centered at (cx, cy, cz) with size (sx, sy, sz)."""
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(sx, sy, sz) * 0.25),
                        segments=1, affect="EDGES", clamp_overlap=True)
    new_verts = [v for v in bm.verts if v not in prev_verts]
    if rot_euler is not None:
        rmat = Euler(rot_euler, "XYZ").to_matrix()
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=rmat, verts=new_verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=new_verts)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    for f in new_faces:
        f.material_index = mat_idx
    return new_faces


def add_cyl(bm, cx, cy, cz, r, h, segs=16, mat_idx=0, rot_euler=None, r2=None):
    if r2 is None:
        r2 = r
    prev_faces = set(bm.faces)
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                radius1=r, radius2=r2, depth=h)
    verts = res["verts"]
    if rot_euler is not None:
        rmat = Euler(rot_euler, "XYZ").to_matrix()
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=rmat, verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    for f in new_faces:
        f.material_index = mat_idx
    return new_faces


def add_trap_pane_x(bm, x, thickness, yz_pts, mat_idx=0):
    """Add a thin closed solid polygon extruded along X around x with given thickness."""
    hx = thickness * 0.5
    v_l = [bm.verts.new((x - hx, y, z)) for (y, z) in yz_pts]
    v_r = [bm.verts.new((x + hx, y, z)) for (y, z) in yz_pts]
    faces = []
    faces.append(bm.faces.new(v_l[::-1]))
    faces.append(bm.faces.new(v_r))
    n = len(yz_pts)
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((v_l[i], v_l[j], v_r[j], v_r[i])))
    for f in faces:
        f.material_index = mat_idx
    return faces


def box_project_uv(bm, scale=1.0):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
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


def finish_mesh(name, bm, mats, parent=None, loc=(0, 0, 0), uv_scale=1.0, auto_uv=True):
    if auto_uv:
        box_project_uv(bm, scale=uv_scale)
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


def add_empty(name, loc, parent=None):
    em = bpy.data.objects.new(name, None)
    em.empty_display_type = "PLAIN_AXES"
    em.empty_display_size = 0.08
    em.location = loc
    bpy.context.collection.objects.link(em)
    if parent:
        em.parent = parent
    return em


def export_glb(filename):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, filename)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
    )
    xs, ys, zs = [], [], []
    tris = 0
    mats = set()
    nodes = []
    for o in bpy.data.objects:
        nodes.append(f"{o.name}({o.type})")
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
            for m in o.data.materials:
                if m:
                    mats.add(m.name)
            mw = o.matrix_world
            for v in o.data.vertices:
                wco = mw @ v.co
                xs.append(wco.x)
                ys.append(wco.z)
                zs.append(-wco.y)
    w = max(xs) - min(xs) if xs else 0
    h = max(ys) - min(ys) if ys else 0
    d = max(zs) - min(zs) if zs else 0
    sz = os.path.getsize(path)
    print(f"Exported {filename:24s} tris={tris:5d} mats={len(mats)} size={sz:6d} "
          f"dims=({w:.3f}, {h:.3f}, {d:.3f}) minY={min(ys):.3f} nodes={nodes}")


# =====================================================================
# 1. meat_fish_counter.glb (2.0 x 1.25 x 0.95)
# =====================================================================
def make_meat_fish_counter():
    clear_scene()
    m_steel = make_mat("butcher_steel", (0.78, 0.80, 0.82, 1.0), metallic=0.82, roughness=0.28,
                       tex_folder="metal_brushed", uv_scale=1.2)
    m_trim = make_mat("butcher_crimson_slate", (0.50, 0.13, 0.16, 1.0), metallic=0.18, roughness=0.38)
    m_glass = make_mat("butcher_glass", (0.86, 0.95, 0.99, 1.0), metallic=0.02, roughness=0.04,
                       alpha=0.14, double_sided=True)
    m_led = make_mat("butcher_led", (0.88, 0.96, 1.0, 1.0), roughness=0.20,
                     emission=(0.88, 0.96, 1.0, 1.0), emission_strength=1.8)

    bm = bmesh.new()
    # Recessed kick plinth (z: 0..0.10)
    add_box(bm, 0.0, 0.01, 0.05, 1.96, 0.86, 0.10, mat_idx=1)
    # Main brushed steel cabinet (z: 0.10..0.72, x: -0.994..+0.994, y: -0.469..+0.469)
    add_box(bm, 0.0, 0.0, 0.41, 1.988, 0.938, 0.62, mat_idx=0, bevel=0.008)
    # Corner vertical bumper guards (exact outer W=2.00, D=0.95)
    for sx in (-0.989, 0.989):
        for sy in (-0.464, 0.464):
            add_box(bm, sx, sy, 0.41, 0.022, 0.022, 0.62, mat_idx=1)
    # Front crimson/slate trim rails (outer front face at y=-0.475)
    add_box(bm, 0.0, -0.471, 0.24, 1.98, 0.008, 0.06, mat_idx=1)
    add_box(bm, 0.0, -0.471, 0.64, 1.98, 0.008, 0.09, mat_idx=1)
    # Subtle compressor louver slats on lower front
    for i in range(3):
        add_box(bm, 0.0, -0.471, 0.125 + i * 0.026, 1.68, 0.006, 0.012, mat_idx=1)

    # Chilled lower bed deck (top surface EXACTLY z = 0.78 -> level_0 empty)
    add_box(bm, 0.0, -0.01, 0.75, 1.96, 0.90, 0.06, mat_idx=0, bevel=0.003)
    # Front chilled well sill/lip
    add_box(bm, 0.0, -0.455, 0.785, 1.96, 0.032, 0.034, mat_idx=1, bevel=0.003)
    # Rear insulated apron backing wall (z: 0.78..0.96)
    add_box(bm, 0.0, 0.415, 0.87, 1.96, 0.11, 0.18, mat_idx=0)
    # Upper rear riser deck (top surface EXACTLY z = 0.96 -> level_1 empty, y: 0.02..0.36)
    add_box(bm, 0.0, 0.19, 0.87, 1.92, 0.34, 0.18, mat_idx=0, bevel=0.003)
    # Riser front trim lip
    add_box(bm, 0.0, 0.016, 0.945, 1.92, 0.010, 0.030, mat_idx=1)
    # Subtle divider ribs on lower chilled tray bed (butcher/seafood ice-pan look)
    for dx in (-0.48, 0.0, 0.48):
        add_box(bm, dx, -0.21, 0.784, 0.014, 0.44, 0.008, mat_idx=1)

    # Left & right rear structural side cheeks (z: 0.78..1.25, y: 0.12..0.469)
    for sx in (-0.985, 0.985):
        add_box(bm, sx, 0.295, 1.015, 0.030, 0.348, 0.47, mat_idx=0, bevel=0.003)
        # Side crimson accent cap on lower cheek
        add_box(bm, sx, -0.15, 0.805, 0.030, 0.56, 0.05, mat_idx=1)

    # Top serving canopy deck (z: 1.21..1.25, y: 0.04..0.469)
    add_box(bm, 0.0, 0.2545, 1.23, 2.00, 0.429, 0.04, mat_idx=0, bevel=0.004)
    # Front crimson canopy valance strip
    add_box(bm, 0.0, 0.034, 1.23, 2.00, 0.012, 0.04, mat_idx=1)

    # Cool-white interior LED bar tucked under canopy front
    add_box(bm, 0.0, 0.085, 1.202, 1.88, 0.044, 0.016, mat_idx=3)
    # Secondary slim LED accent strip under canopy rear illuminating riser deck
    add_box(bm, 0.0, 0.22, 1.202, 1.88, 0.028, 0.012, mat_idx=3)

    # Angled sneeze-guard clear glass (front sill (-0.43, 0.80) -> canopy front (-0.03, 1.22))
    dy, dz = 0.40, 0.42
    glen = math.hypot(dy, dz)
    gtilt = -math.atan2(dy, dz)
    add_box(bm, 0.0, -0.23, 1.01, 1.92, 0.010, glen, mat_idx=2, rot_euler=(gtilt, 0.0, 0.0))
    # Top flat glass return strip meeting canopy
    add_box(bm, 0.0, 0.005, 1.22, 1.92, 0.072, 0.010, mat_idx=2)
    # Slim vertical stainless glass support mullions (left, center, right)
    for sx in (-0.955, 0.0, 0.955):
        add_box(bm, sx, -0.222, 1.01, 0.022, 0.022, glen, mat_idx=0, rot_euler=(gtilt, 0.0, 0.0))
        add_box(bm, sx, 0.02, 1.01, 0.020, 0.020, 0.42, mat_idx=0)
    # Trapezoid side sneeze-guard glass panes
    side_pts = [(-0.43, 0.80), (0.12, 0.80), (0.12, 1.22), (-0.03, 1.22)]
    for sx in (-0.975, 0.975):
        add_trap_pane_x(bm, sx, 0.008, side_pts, mat_idx=2)

    root = finish_mesh("meat_fish_counter", bm, [m_steel, m_trim, m_glass, m_led])
    add_empty("level_0", (-0.90, -0.34, 0.78), parent=root)
    add_empty("level_1", (-0.90, 0.08, 0.96), parent=root)
    export_glb("meat_fish_counter.glb")


# =====================================================================
# 2. deli_case.glb (1.8 x 1.35 x 0.85)
# =====================================================================
def make_deli_case():
    clear_scene()
    m_wood = make_mat("deli_wood", (0.60, 0.42, 0.25, 1.0), roughness=0.58,
                      tex_folder="wood", uv_scale=1.2)
    m_charcoal = make_mat("deli_charcoal", (0.16, 0.17, 0.19, 1.0), metallic=0.55, roughness=0.40)
    # Zone 0: satin brass trim (non-emissive, metallic 0.88)
    # Zone 1: warm interior LED bar (emissive warm white, metallic 0.0)
    b_alb, b_emi, b_met = _make_zone_images("deli_brass_led", [
        ((0.78, 0.60, 0.24, 1.0), (0.0, 0.0, 0.0, 1.0), 0.88),
        ((1.0, 0.92, 0.76, 1.0), (1.0, 0.88, 0.66, 1.0), 0.0),
    ])
    m_brass_led = make_mat("deli_brass_led", (1.0, 1.0, 1.0, 1.0), roughness=0.24,
                           packed_image=b_alb, emit_image=b_emi,
                           emit_image_strength=2.0, metallic_image=b_met)
    m_glass = make_mat("deli_glass", (0.88, 0.95, 0.99, 1.0), metallic=0.02, roughness=0.04,
                       alpha=0.12, double_sided=True)

    bm = bmesh.new()
    brass_faces = []
    led_faces = []

    # Charcoal base plinth (z: 0..0.10)
    add_box(bm, 0.0, 0.01, 0.05, 1.76, 0.80, 0.10, mat_idx=1)
    # Warm wood base cabinet (z: 0.10..0.62)
    add_box(bm, 0.0, 0.0, 0.36, 1.78, 0.83, 0.52, mat_idx=0, bevel=0.008)
    # Charcoal corner bumper trim (exact W=1.80, D=0.85)
    for sx in (-0.889, 0.889):
        for sy in (-0.414, 0.414):
            add_box(bm, sx, sy, 0.36, 0.022, 0.022, 0.52, mat_idx=1)
    # Brass horizontal front trim accents
    brass_faces += add_box(bm, 0.0, -0.419, 0.16, 1.78, 0.010, 0.026, mat_idx=2)
    brass_faces += add_box(bm, 0.0, -0.419, 0.60, 1.78, 0.012, 0.032, mat_idx=2)
    # Main refrigerated counter deck (top EXACTLY z = 0.68 -> level_0 empty)
    add_box(bm, 0.0, 0.0, 0.65, 1.80, 0.85, 0.06, mat_idx=1, bevel=0.004)
    # Rear insulated wall (z: 0.68..1.30, y: 0.33..0.425)
    add_box(bm, 0.0, 0.3775, 0.99, 1.80, 0.095, 0.62, mat_idx=1)
    # Top canopy header (z: 1.30..1.35, y: -0.10..0.425)
    add_box(bm, 0.0, 0.1625, 1.325, 1.80, 0.525, 0.05, mat_idx=1, bevel=0.005)
    brass_faces += add_box(bm, 0.0, -0.102, 1.325, 1.78, 0.008, 0.028, mat_idx=2)

    # Warm interior LED bar under top canopy
    led_faces += add_box(bm, 0.0, -0.01, 1.292, 1.68, 0.042, 0.016, mat_idx=2)

    # 3 stepped display shelves:
    # level_0 rests directly on deck (z = 0.68); add slim brass front lip rail
    brass_faces += add_box(bm, 0.0, -0.375, 0.692, 1.70, 0.012, 0.024, mat_idx=2)
    # level_1 shelf (top EXACTLY z = 0.92, y: -0.22..+0.32)
    add_box(bm, 0.0, 0.05, 0.910, 1.70, 0.54, 0.020, mat_idx=1, bevel=0.002)
    brass_faces += add_box(bm, 0.0, -0.222, 0.915, 1.70, 0.010, 0.024, mat_idx=2)
    # level_2 shelf (top EXACTLY z = 1.14, y: -0.12..+0.32)
    add_box(bm, 0.0, 0.10, 1.130, 1.70, 0.44, 0.020, mat_idx=1, bevel=0.002)
    brass_faces += add_box(bm, 0.0, -0.122, 1.135, 1.70, 0.010, 0.024, mat_idx=2)
    # Internal shelf support uprights along back corners
    for sx in (-0.84, 0.84):
        add_box(bm, sx, 0.29, 0.99, 0.022, 0.032, 0.62, mat_idx=1)

    # Angled clear front display glass: (-0.405, 0.69) -> (-0.085, 1.31)
    dy, dz = 0.32, 0.62
    glen = math.hypot(dy, dz)
    gtilt = -math.atan2(dy, dz)
    add_box(bm, 0.0, -0.245, 1.00, 1.74, 0.010, glen, mat_idx=3, rot_euler=(gtilt, 0.0, 0.0))
    # Side charcoal frame pillars + sloped glass frame bar + trapezoid glass panes
    side_pts = [(-0.405, 0.69), (0.33, 0.69), (0.33, 1.30), (-0.085, 1.30)]
    for sx in (-0.885, 0.885):
        add_trap_pane_x(bm, sx, 0.008, side_pts, mat_idx=3)
        add_box(bm, sx, -0.245, 1.00, 0.028, 0.028, glen, mat_idx=1, rot_euler=(gtilt, 0.0, 0.0))
        add_box(bm, sx, -0.04, 0.695, 0.028, 0.74, 0.028, mat_idx=1)

    box_project_uv(bm, scale=1.0)
    _set_faces_uv(brass_faces, bm, (0.0, 0.5))
    _set_faces_uv(led_faces, bm, (0.5, 1.0))
    root = finish_mesh("deli_case", bm, [m_wood, m_charcoal, m_brass_led, m_glass], auto_uv=False)
    add_empty("level_0", (-0.82, -0.28, 0.68), parent=root)
    add_empty("level_1", (-0.82, -0.18, 0.92), parent=root)
    add_empty("level_2", (-0.82, -0.08, 1.14), parent=root)
    export_glb("deli_case.glb")


# =====================================================================
# 3. wall_shelf.glb (2.0 x 2.2 x 0.50)
# =====================================================================
def make_wall_shelf():
    clear_scene()
    m_white = make_mat("wall_shelf_white", (0.92, 0.92, 0.90, 1.0), metallic=0.15, roughness=0.40)
    m_grey = make_mat("wall_shelf_grey", (0.56, 0.59, 0.62, 1.0), metallic=0.42, roughness=0.38)
    m_green = make_mat("wall_shelf_pine", (0.14, 0.38, 0.24, 1.0), metallic=0.06, roughness=0.42)

    bm = bmesh.new()
    # White painted steel back panel (y: +0.22..+0.25, z: 0..2.20)
    add_box(bm, 0.0, 0.235, 1.10, 2.00, 0.03, 2.20, mat_idx=0, bevel=0.004)
    # 3 vertical steel uprights
    for sx in (-0.97, 0.0, 0.97):
        add_box(bm, sx, 0.19, 1.10, 0.05, 0.06, 2.20, mat_idx=1, bevel=0.002)
    # Grey plinth at bottom (z: 0..0.11)
    add_box(bm, 0.0, -0.005, 0.055, 1.98, 0.45, 0.11, mat_idx=1)
    # Pine-green top header valance (z: 2.04..2.20, front flush at y=-0.25)
    add_box(bm, 0.0, -0.015, 2.12, 2.00, 0.47, 0.16, mat_idx=2, bevel=0.005)
    # Thin grey lower lip under header valance
    add_box(bm, 0.0, -0.238, 2.032, 2.00, 0.024, 0.016, mat_idx=1)

    levels = [0.14, 0.54, 0.94, 1.34, 1.74]
    deck_t = 0.03
    for ly in levels:
        # Deck top EXACTLY at ly (y: -0.23..+0.22)
        add_box(bm, 0.0, -0.005, ly - deck_t * 0.5, 1.98, 0.45, deck_t, mat_idx=0, bevel=0.002)
        # Front pine-green price rail (y: -0.25..-0.23)
        add_box(bm, 0.0, -0.24, ly - 0.016, 1.98, 0.02, 0.032, mat_idx=2)
        # Side brackets under shelf
        for sx in (-0.96, 0.96):
            add_box(bm, sx, 0.02, ly - 0.045, 0.024, 0.36, 0.04, mat_idx=1)

    root = finish_mesh("wall_shelf", bm, [m_white, m_grey, m_green])
    for idx, ly in enumerate(levels):
        add_empty(f"level_{idx}", (-0.95, -0.21, ly), parent=root)
    export_glb("wall_shelf.glb")


# =====================================================================
# 4. checkout_counter_2.glb (2.6 x 1.0 x 0.9) — Express / Second lane
# =====================================================================
def make_checkout_counter_2():
    clear_scene()
    m_body = make_mat("checkout2_slate_teal", (0.14, 0.34, 0.44, 1.0), metallic=0.12, roughness=0.40)
    m_steel = make_mat("checkout2_steel", (0.78, 0.80, 0.82, 1.0), metallic=0.82, roughness=0.28,
                       tex_folder="metal_brushed", uv_scale=1.5)
    m_dark = make_mat("checkout2_dark", (0.12, 0.13, 0.15, 1.0), metallic=0.10, roughness=0.65)
    # 3-zone atlas for mat 3: cyan screen | red laser | satin gold trim (non-emissive)
    c_alb, c_emi, c_met = _make_zone_images("checkout2_atlas", [
        ((0.16, 0.56, 0.78, 1.0), (0.16, 0.56, 0.78, 1.0), 0.0),
        ((0.96, 0.14, 0.12, 1.0), (0.96, 0.14, 0.12, 1.0), 0.0),
        ((0.86, 0.66, 0.20, 1.0), (0.0, 0.0, 0.0, 1.0), 0.86),
    ])
    m_atlas = make_mat("checkout2_accent_glow", (1.0, 1.0, 1.0, 1.0), roughness=0.20,
                       packed_image=c_alb, emit_image=c_emi,
                       emit_image_strength=1.35, metallic_image=c_met)

    CYAN_UV = (0.0, 1.0 / 3.0)
    RED_UV = (1.0 / 3.0, 2.0 / 3.0)
    GOLD_UV = (2.0 / 3.0, 1.0)

    bm = bmesh.new()
    cyan_f, gold_f = [], []
    # Base plinth kickplate (z: 0..0.08) + deep slate-teal body (z: 0.08..0.84)
    add_box(bm, 0.0, 0.0, 0.04, 2.52, 0.82, 0.08, mat_idx=2)
    add_box(bm, 0.0, 0.0, 0.46, 2.58, 0.88, 0.76, mat_idx=0, bevel=0.01)
    # Brushed steel top deck (z: 0.84..0.88)
    add_box(bm, 0.0, 0.0, 0.86, 2.60, 0.90, 0.04, mat_idx=1, bevel=0.005)
    # Steel upper/lower bumpers & gold accent stripes (express lane signature)
    add_box(bm, 0.0, -0.446, 0.82, 2.60, 0.012, 0.04, mat_idx=1)
    add_box(bm, 0.0, 0.446, 0.82, 2.60, 0.012, 0.04, mat_idx=1)
    gold_f += add_box(bm, 0.0, -0.446, 0.48, 2.58, 0.010, 0.042, mat_idx=3)
    gold_f += add_box(bm, 0.0, 0.446, 0.48, 2.58, 0.010, 0.042, mat_idx=3)
    gold_f += add_box(bm, 0.0, -0.446, 0.14, 2.58, 0.010, 0.022, mat_idx=3)
    # Express diagonal gold chevron accents on front customer end
    for dx in (-1.05, -0.88):
        gold_f += add_box(bm, dx, -0.447, 0.31, 0.05, 0.008, 0.24, mat_idx=3,
                          rot_euler=(0.0, 0.42, 0.0))
    # Brushed corner guards
    for sx in (-1.285, 1.285):
        for sy in (-0.435, 0.435):
            add_box(bm, sx, sy, 0.46, 0.022, 0.022, 0.76, mat_idx=1)
    # Bagging divider rim at +X end
    add_box(bm, 1.28, 0.0, 0.91, 0.04, 0.86, 0.06, mat_idx=1)
    add_box(bm, 0.91, -0.43, 0.91, 0.70, 0.04, 0.06, mat_idx=1)
    add_box(bm, 0.91, 0.43, 0.91, 0.70, 0.04, 0.06, mat_idx=1)
    # Gold express rim accent along front of bagging area (flush inside D=0.900)
    gold_f += add_box(bm, 0.91, -0.448, 0.91, 0.68, 0.004, 0.024, mat_idx=3)
    # Stainless divider bar separating scanner from bagging area
    add_box(bm, 0.56, -0.06, 0.896, 0.024, 0.70, 0.032, mat_idx=1, bevel=0.004)
    # Bag-rack stainless steel frame inside bag_area (+X end)
    for bx in (0.76, 1.08):
        add_cyl(bm, bx, 0.24, 0.935, 0.008, 0.11, segs=8, mat_idx=1)
    add_cyl(bm, 0.92, 0.24, 0.99, 0.008, 0.34, segs=8, mat_idx=1, rot_euler=(0.0, math.pi * 0.5, 0.0))
    for bx in (0.80, 1.04):
        add_cyl(bm, bx, 0.14, 0.985, 0.006, 0.20, segs=8, mat_idx=1, rot_euler=(math.pi * 0.5, 0.0, 0.0))
    # Register pedestal on cashier (+X/+Y) corner (max z = 1.00!)
    add_box(bm, 0.44, 0.24, 0.935, 0.36, 0.30, 0.11, mat_idx=2, bevel=0.005)
    # Gold collar strip around register base
    gold_f += add_box(bm, 0.44, 0.088, 0.982, 0.36, 0.006, 0.016, mat_idx=3)
    # POS monitor bezel & display (cyan zone, flush at max z=1.000)
    add_box(bm, 0.44, 0.30, 0.985, 0.28, 0.045, 0.030, mat_idx=2, bevel=0.003)
    cyan_f += add_box(bm, 0.44, 0.29, 0.986, 0.24, 0.035, 0.022, mat_idx=3)
    # Next-customer divider bar resting on front trim rail
    add_box(bm, -0.05, 0.28, 0.896, 0.26, 0.028, 0.032, mat_idx=1, bevel=0.004)
    box_project_uv(bm, scale=1.0)
    _set_faces_uv(cyan_f, bm, CYAN_UV)
    _set_faces_uv(gold_f, bm, GOLD_UV)
    root = finish_mesh("checkout_counter_2", bm, [m_body, m_steel, m_dark, m_atlas], auto_uv=False)

    # Child: belt (identical position & top EXACTLY Y = 0.894 m!)
    bbm = bmesh.new()
    add_box(bbm, 0.0, 0.0, -0.0015, 1.30, 0.56, 0.015, mat_idx=2, bevel=0.002)
    for i in range(18):
        rx = -0.60 + i * 0.0705
        add_box(bbm, rx, 0.0, 0.0075, 0.016, 0.52, 0.003, mat_idx=2)
    add_box(bbm, 0.0, -0.286, 0.000, 1.30, 0.014, 0.018, mat_idx=1)
    add_box(bbm, 0.0, 0.286, 0.000, 1.30, 0.014, 0.018, mat_idx=1)
    finish_mesh("belt", bbm, [m_body, m_steel, m_dark, m_atlas],
                parent=root, loc=(-0.59, -0.06, 0.885))

    # Child: scanner (identical position & red laser)
    sbm = bmesh.new()
    add_box(sbm, 0.0, -0.12, 0.002, 0.26, 0.032, 0.018, mat_idx=1)
    add_box(sbm, 0.0, 0.12, 0.002, 0.26, 0.032, 0.018, mat_idx=1)
    add_box(sbm, -0.114, 0.0, 0.002, 0.032, 0.208, 0.018, mat_idx=1)
    add_box(sbm, 0.114, 0.0, 0.002, 0.032, 0.208, 0.018, mat_idx=1)
    add_box(sbm, 0.0, 0.0, -0.003, 0.196, 0.208, 0.010, mat_idx=2)
    red_f = []
    red_f += add_box(sbm, 0.0, -0.018, 0.0035, 0.165, 0.006, 0.0025, mat_idx=3)
    red_f += add_box(sbm, 0.0, 0.018, 0.0035, 0.165, 0.006, 0.0025, mat_idx=3)
    red_f += add_box(sbm, 0.0, 0.0, 0.0035, 0.005, 0.145, 0.0025, mat_idx=3)
    box_project_uv(sbm, scale=1.0)
    _set_faces_uv(red_f, sbm, RED_UV)
    finish_mesh("scanner", sbm, [m_body, m_steel, m_dark, m_atlas],
                parent=root, loc=(0.22, -0.06, 0.882), auto_uv=False)

    # Child: drawer (identical position)
    dbm = bmesh.new()
    add_box(dbm, 0.0, 0.0, 0.0, 0.34, 0.28, 0.08, mat_idx=2, bevel=0.003)
    add_box(dbm, 0.0, 0.145, 0.0, 0.14, 0.014, 0.02, mat_idx=1)
    finish_mesh("drawer", dbm, [m_body, m_steel, m_dark, m_atlas],
                parent=root, loc=(0.44, 0.24, 0.92))

    # Child: card_terminal (identical position)
    cbm = bmesh.new()
    add_box(cbm, 0.0, 0.0, 0.025, 0.075, 0.075, 0.05, mat_idx=2)
    tilt = 0.55
    rm = Euler((tilt, 0.0, 0.0), "XYZ").to_matrix()
    base_c = Vector((0.0, -0.01, 0.072))
    add_box(cbm, base_c.x, base_c.y, base_c.z, 0.105, 0.16, 0.028, mat_idx=2,
            bevel=0.004, rot_euler=(tilt, 0.0, 0.0))
    sp = base_c + rm @ Vector((0.0, 0.036, 0.0155))
    tcyan = add_box(cbm, sp.x, sp.y, sp.z, 0.078, 0.056, 0.005, mat_idx=3,
                    rot_euler=(tilt, 0.0, 0.0))
    for r in range(4):
        for c in range(3):
            kx = -0.024 + c * 0.024
            ky = -0.010 - r * 0.017
            kp = base_c + rm @ Vector((kx, ky, 0.016))
            add_box(cbm, kp.x, kp.y, kp.z, 0.017, 0.012, 0.006, mat_idx=1,
                    rot_euler=(tilt, 0.0, 0.0))
    box_project_uv(cbm, scale=1.0)
    _set_faces_uv(tcyan, cbm, CYAN_UV)
    finish_mesh("card_terminal", cbm, [m_body, m_steel, m_dark, m_atlas],
                parent=root, loc=(0.34, -0.32, 0.88), auto_uv=False)

    # Empty: bag_area (identical position)
    add_empty("bag_area", (0.92, 0.0, 0.88), parent=root)
    export_glb("checkout_counter_2.glb")


# =====================================================================
# 5. security_camera.glb (0.22 x 0.24 x 0.32)
# =====================================================================
def make_security_camera():
    clear_scene()
    m_mount = make_mat("cctv_mount", (0.76, 0.78, 0.80, 1.0), metallic=0.72, roughness=0.34)
    m_body = make_mat("cctv_charcoal", (0.16, 0.17, 0.19, 1.0), metallic=0.25, roughness=0.42)
    m_lens = make_mat("cctv_lens", (0.03, 0.05, 0.08, 1.0), metallic=0.20, roughness=0.04)
    m_led = make_mat("cctv_led", (0.95, 0.12, 0.10, 1.0), roughness=0.20,
                     emission=(0.95, 0.12, 0.10, 1.0), emission_strength=2.2)

    bm = bmesh.new()
    # Rear wall mounting bracket plate (y: +0.135..+0.160, W=0.22, H=0.14)
    add_box(bm, 0.0, 0.1475, 0.17, 0.22, 0.025, 0.14, mat_idx=0, bevel=0.005)
    # 4 corner mounting bolts
    for bx in (-0.088, 0.088):
        for bz in (0.122, 0.218):
            add_cyl(bm, bx, 0.131, bz, 0.009, 0.008, segs=8, mat_idx=0,
                    rot_euler=(math.pi * 0.5, 0.0, 0.0))
    # Articulated arm & knuckle joint extending toward camera body
    add_box(bm, 0.0, 0.095, 0.155, 0.048, 0.088, 0.044, mat_idx=0, bevel=0.004,
            rot_euler=(0.30, 0.0, 0.0))
    # Swivel knuckle cylinder
    add_cyl(bm, 0.0, 0.048, 0.135, 0.028, 0.068, segs=12, mat_idx=0,
            rot_euler=(0.0, math.pi * 0.5, 0.0))
    # Short vertical drop neck into camera chassis
    add_cyl(bm, 0.0, 0.028, 0.112, 0.020, 0.046, segs=12, mat_idx=0)

    # Bullet camera head pitched down 20 deg toward -Y (Blender) = +Z (Godot)
    pitch = math.radians(20.0)
    rm = Euler((pitch, 0.0, 0.0), "XYZ").to_matrix()
    head_c = Vector((0.0, -0.034, 0.072))

    # Main charcoal housing body
    add_box(bm, head_c.x, head_c.y, head_c.z, 0.116, 0.175, 0.096, mat_idx=1,
            bevel=0.014, rot_euler=(pitch, 0.0, 0.0))
    # Top weather sunshield hood overhanging past front face
    hood_p = head_c + rm @ Vector((0.0, -0.014, 0.048))
    add_box(bm, hood_p.x, hood_p.y, hood_p.z, 0.128, 0.198, 0.016, mat_idx=1,
            bevel=0.004, rot_euler=(pitch, 0.0, 0.0))
    # Side weather hood flanges
    for sx in (-0.058, 0.058):
        fp = head_c + rm @ Vector((sx, -0.050, 0.024))
        add_box(bm, fp.x, fp.y, fp.z, 0.012, 0.115, 0.044, mat_idx=1,
                bevel=0.003, rot_euler=(pitch, 0.0, 0.0))
    # Front lens barrel collar
    barrel_p = head_c + rm @ Vector((0.0, -0.089, -0.002))
    add_cyl(bm, barrel_p.x, barrel_p.y, barrel_p.z, 0.036, 0.024, segs=18, mat_idx=1,
            rot_euler=(math.pi * 0.5 + pitch, 0.0, 0.0))
    # Glossy dark glass lens
    lens_p = head_c + rm @ Vector((0.0, -0.099, -0.002))
    add_cyl(bm, lens_p.x, lens_p.y, lens_p.z, 0.028, 0.010, segs=18, mat_idx=2,
            rot_euler=(math.pi * 0.5 + pitch, 0.0, 0.0))
    # Subtle emissive red recording LED dot beside lens
    led_p = head_c + rm @ Vector((0.039, -0.090, 0.020))
    add_cyl(bm, led_p.x, led_p.y, led_p.z, 0.0055, 0.008, segs=10, mat_idx=3,
            rot_euler=(math.pi * 0.5 + pitch, 0.0, 0.0))

    # Normalize origin to bottom centre (minZ=0, centered X/Y)
    min_z = min(v.co.z for v in bm.verts)
    min_y = min(v.co.y for v in bm.verts)
    max_y = max(v.co.y for v in bm.verts)
    shift_y = -0.5 * (min_y + max_y)
    bmesh.ops.translate(bm, vec=(0.0, shift_y, -min_z), verts=bm.verts)

    root = finish_mesh("security_camera", bm, [m_mount, m_body, m_lens, m_led])
    lens_empty_loc = (lens_p.x, lens_p.y + shift_y - 0.005, lens_p.z - min_z)
    add_empty("lens", lens_empty_loc, parent=root)
    export_glb("security_camera.glb")


# =====================================================================
# 6. broom_mop.glb (0.30 x 1.38 x 0.12)
# =====================================================================
def make_broom_mop():
    clear_scene()
    m_pine = make_mat("mop_pine", (0.76, 0.58, 0.36, 1.0), roughness=0.58,
                      tex_folder="wood", uv_scale=2.0)
    m_grip = make_mat("mop_green_grip", (0.14, 0.48, 0.28, 1.0), roughness=0.68)
    m_steel = make_mat("mop_stainless", (0.78, 0.80, 0.82, 1.0), metallic=0.86, roughness=0.25)
    m_fiber = make_mat("mop_microfiber", (0.86, 0.88, 0.84, 1.0), roughness=0.92)

    bm = bmesh.new()
    # Wide fibrous microfiber mop head resting at z=0 (total W=0.30, D=0.12)
    add_box(bm, 0.0, 0.0, 0.025, 0.26, 0.09, 0.050, mat_idx=3, bevel=0.012)
    # Front & back fringe tuft strips
    for i in range(9):
        fx = -0.128 + i * 0.032
        add_box(bm, fx, -0.050, 0.014, 0.022, 0.020, 0.028, mat_idx=3, bevel=0.005)
        add_box(bm, fx, 0.050, 0.014, 0.022, 0.020, 0.028, mat_idx=3, bevel=0.005)
    # Left & right end tufts reaching exact W=0.30
    for sx in (-0.138, 0.138):
        for sy in (-0.028, 0.0, 0.028):
            add_box(bm, sx, sy, 0.014, 0.024, 0.022, 0.028, mat_idx=3, bevel=0.005)

    # Stainless clamp plate & hinged collar socket
    add_box(bm, 0.0, 0.0, 0.058, 0.16, 0.058, 0.020, mat_idx=2, bevel=0.004)
    add_box(bm, 0.0, 0.0, 0.078, 0.048, 0.042, 0.026, mat_idx=2, bevel=0.003)
    add_cyl(bm, 0.0, 0.0, 0.078, 0.009, 0.058, segs=10, mat_idx=2,
            rot_euler=(0.0, math.pi * 0.5, 0.0))
    add_cyl(bm, 0.0, 0.0, 0.118, 0.018, 0.064, segs=14, mat_idx=2, r2=0.016)

    # Pine wood handle (z: 0.145..1.24)
    add_cyl(bm, 0.0, 0.0, 0.6925, 0.0145, 1.095, segs=14, mat_idx=0)

    # Green rubber top grip (z: 1.22..1.38)
    add_cyl(bm, 0.0, 0.0, 1.292, 0.0175, 0.144, segs=14, mat_idx=1)
    # Molded grip rings
    for gz in (1.245, 1.280, 1.315):
        add_cyl(bm, 0.0, 0.0, gz, 0.0195, 0.009, segs=14, mat_idx=1)
    # Top cap & hanging nub reaching exact z=1.38
    add_cyl(bm, 0.0, 0.0, 1.370, 0.0155, 0.020, segs=14, mat_idx=1, r2=0.010)

    min_z = min(v.co.z for v in bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, -min_z), verts=bm.verts)

    root = finish_mesh("broom_mop", bm, [m_pine, m_grip, m_steel, m_fiber])
    add_empty("grip", (0.0, 0.0, 0.92), parent=root)
    export_glb("broom_mop.glb")


# =====================================================================
# 7. spill_puddle.glb (0.75 x 0.02 x 0.70)
# =====================================================================
def make_spill_puddle():
    clear_scene()
    m_liquid = make_mat("spill_liquid", (0.76, 0.88, 0.90, 1.0), metallic=0.02, roughness=0.06,
                        alpha=0.72, double_sided=False)

    bm = bmesh.new()
    segs = 36
    # Radial scalloped profile multipliers (base outer = 1.0, rising gently to inner crown)
    ring_specs = [
        (1.00, 0.000),  # bottom outer contact rim at y=0
        (0.96, 0.010),  # meniscus roll-up
        (0.76, 0.018),  # inner glossy shoulder
        (0.38, 0.020),  # flat-ish liquid plateau
    ]
    rings = []
    for r_scale, z in ring_specs:
        ring = []
        for i in range(segs):
            ang = i * (2.0 * math.pi / segs)
            mod = (1.0
                   + 0.14 * math.sin(3.0 * ang + 0.4)
                   + 0.09 * math.cos(5.0 * ang - 0.8)
                   + 0.05 * math.sin(7.0 * ang + 1.2))
            rx = math.cos(ang) * mod * r_scale
            ry = math.sin(ang) * mod * r_scale
            ring.append(bm.verts.new((rx, ry, z)))
        rings.append(ring)

    apex = bm.verts.new((0.0, 0.0, 0.020))
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = 0
            f.smooth = True
    inner = rings[-1]
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((inner[i], inner[j], apex))
        f.material_index = 0
        f.smooth = True

    # Normalize exact W=0.75, D=0.70, centered at (0,0), minZ=0.0
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    sx = 0.75 / (max(xs) - min(xs))
    sy = 0.70 / (max(ys) - min(ys))
    bmesh.ops.translate(bm, vec=(-cx, -cy, -min(zs)), verts=bm.verts)
    bmesh.ops.scale(bm, vec=(sx, sy, 1.0), verts=bm.verts)

    finish_mesh("spill_puddle", bm, [m_liquid])
    export_glb("spill_puddle.glb")


def main():
    make_meat_fish_counter()
    make_deli_case()
    make_wall_shelf()
    make_checkout_counter_2()
    make_security_camera()
    make_broom_mop()
    make_spill_puddle()
    print("Done! Generated all 7 v3 props in", OUT_DIR)


if __name__ == "__main__":
    main()
