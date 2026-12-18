#!/usr/bin/env python3
"""Generate all 23 store prop GLBs in assets/props/ to exact TECH §7 contracts.
Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/make_props.py
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX_ROOT = os.path.join(REPO_ROOT, "assets", "textures")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "props")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color=(0.8, 0.8, 0.8, 1.0), metallic=0.0, roughness=0.5,
             alpha=1.0, emission=None, emission_strength=0.0, tex_folder=None, uv_scale=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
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
        mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else "HASHED"
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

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
    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = mat_idx


def add_cyl(bm, cx, cy, cz, r, h, segs=16, mat_idx=0, rot_euler=None):
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                radius1=r, radius2=r, depth=h)
    verts = res["verts"]
    if rot_euler is not None:
        rmat = Euler(rot_euler, "XYZ").to_matrix()
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=rmat, verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx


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
    # Report total AABB in Godot space (X, Z_bl->Y_g, -Y_bl->Z_g)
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
    w = max(xs) - min(xs) if xs else 0
    h = max(ys) - min(ys) if ys else 0
    d = max(zs) - min(zs) if zs else 0
    print(f"Exported {filename:24s} tris={tris:5d} dims=({w:.3f}, {h:.3f}, {d:.3f}) minY={min(ys):.3f}")


# =====================================================================
# 1. shelf_unit.glb (2.0 x 1.9 x 0.6)
# =====================================================================
def make_shelf_unit():
    clear_scene()
    m_white = make_mat("steel_white", (0.91, 0.91, 0.89, 1.0), metallic=0.15, roughness=0.42)
    m_grey = make_mat("steel_grey", (0.72, 0.74, 0.76, 1.0), metallic=0.35, roughness=0.38)
    m_rail = make_mat("price_rail", (0.16, 0.42, 0.28, 1.0), metallic=0.05, roughness=0.45)

    bm = bmesh.new()
    # Back panel (full height 1.9, back edge at y=+0.30, thickness 0.03)
    add_box(bm, 0.0, 0.285, 0.95, 2.0, 0.03, 1.9, mat_idx=0, bevel=0.004)
    # Two upright posts at left/right back
    for sx in (-0.97, 0.97):
        add_box(bm, sx, 0.24, 0.95, 0.06, 0.08, 1.9, mat_idx=1, bevel=0.003)
    # Kick plinth at bottom (z: 0..0.09, y: -0.28..+0.27)
    add_box(bm, 0.0, -0.01, 0.045, 1.98, 0.54, 0.09, mat_idx=1)
    # Top canopy lip (z: 1.85..1.90)
    add_box(bm, 0.0, 0.02, 1.875, 2.0, 0.56, 0.05, mat_idx=2, bevel=0.004)

    # 4 shelf decks with EXACT top surfaces at y = 0.12, 0.55, 0.98, 1.41, usable depth 0.50 (y_bl: -0.27..+0.23)
    levels = [0.12, 0.55, 0.98, 1.41]
    deck_t = 0.03
    for ly in levels:
        # Deck top at ly -> center at ly - deck_t/2; y_bl spans -0.28..+0.27 (depth 0.55)
        add_box(bm, 0.0, -0.005, ly - deck_t * 0.5, 1.98, 0.55, deck_t, mat_idx=0, bevel=0.002)
        # Front price-tag rail strip (y_bl: -0.30..-0.28)
        add_box(bm, 0.0, -0.29, ly - 0.016, 1.98, 0.02, 0.032, mat_idx=2)
        # Left & right side brackets under shelf
        for sx in (-0.96, 0.96):
            add_box(bm, sx, 0.02, ly - 0.05, 0.025, 0.44, 0.05, mat_idx=1)

    root = finish_mesh("shelf_unit", bm, [m_white, m_grey, m_rail])
    # Empties level_0..3 at each level's front-left corner (Godot +Z = Blender -Y, left = -X)
    for idx, ly in enumerate(levels):
        add_empty(f"level_{idx}", (-0.95, -0.26, ly), parent=root)
    export_glb("shelf_unit.glb")


# =====================================================================
# 2. endcap.glb (1.0 x 1.5 x 0.5)
# =====================================================================
def make_endcap():
    clear_scene()
    m_white = make_mat("steel_white", (0.92, 0.91, 0.88, 1.0), metallic=0.15, roughness=0.42)
    m_grey = make_mat("steel_grey", (0.68, 0.70, 0.72, 1.0), metallic=0.35, roughness=0.38)
    m_green = make_mat("accent_green", (0.16, 0.44, 0.28, 1.0), metallic=0.05, roughness=0.42)

    bm = bmesh.new()
    add_box(bm, 0.0, 0.235, 0.75, 1.0, 0.03, 1.5, mat_idx=0, bevel=0.004)
    add_box(bm, 0.0, 0.0, 0.045, 0.98, 0.46, 0.09, mat_idx=1)
    # Promo header sign at top
    add_box(bm, 0.0, 0.02, 1.44, 1.0, 0.46, 0.12, mat_idx=2, bevel=0.005)
    levels = [0.12, 0.56, 1.00]
    for ly in levels:
        add_box(bm, 0.0, -0.005, ly - 0.015, 0.98, 0.45, 0.03, mat_idx=0, bevel=0.002)
        add_box(bm, 0.0, -0.24, ly - 0.016, 0.98, 0.02, 0.032, mat_idx=2)
    root = finish_mesh("endcap", bm, [m_white, m_grey, m_green])
    for idx, ly in enumerate(levels):
        add_empty(f"level_{idx}", (-0.46, -0.22, ly), parent=root)
    export_glb("endcap.glb")


# =====================================================================
# 3. fridge_upright.glb (1.4 x 2.1 x 0.8)
# =====================================================================
def make_fridge_upright():
    clear_scene()
    m_body = make_mat("fridge_body", (0.94, 0.95, 0.96, 1.0), metallic=0.2, roughness=0.32)
    m_metal = make_mat("fridge_metal", (0.75, 0.78, 0.80, 1.0), metallic=0.82, roughness=0.28)
    m_glass = make_mat("fridge_glass", (0.82, 0.93, 0.98, 1.0), metallic=0.05, roughness=0.08, alpha=0.26)
    m_led = make_mat("fridge_led", (1.0, 0.98, 0.92, 1.0), roughness=0.2,
                     emission=(1.0, 0.97, 0.90, 1.0), emission_strength=4.5)

    bm = bmesh.new()
    # Base compressor housing (z: 0..0.28)
    add_box(bm, 0.0, 0.0, 0.14, 1.4, 0.8, 0.28, mat_idx=0, bevel=0.006)
    # Front vent grille on base
    for i in range(4):
        add_box(bm, 0.0, -0.398, 0.06 + i * 0.045, 1.24, 0.012, 0.018, mat_idx=1)
    # Back wall (y: +0.34..+0.40)
    add_box(bm, 0.0, 0.37, 1.19, 1.4, 0.06, 1.82, mat_idx=0)
    # Left & right insulated side walls (thickness 0.06)
    for sx in (-0.67, 0.67):
        add_box(bm, sx, 0.01, 1.19, 0.06, 0.78, 1.82, mat_idx=0, bevel=0.004)
    # Top header canopy (z: 1.96..2.10)
    add_box(bm, 0.0, 0.0, 2.03, 1.4, 0.8, 0.14, mat_idx=0, bevel=0.006)
    # Center mullion post between doors
    add_box(bm, 0.0, -0.37, 1.12, 0.04, 0.05, 1.68, mat_idx=1)
    # Internal LED strip along top interior front
    add_box(bm, 0.0, -0.26, 1.945, 1.22, 0.06, 0.025, mat_idx=3)
    # 5 interior wire/metal shelves
    levels = [0.34, 0.66, 0.98, 1.30, 1.62]
    for ly in levels:
        add_box(bm, 0.0, 0.02, ly - 0.012, 1.26, 0.62, 0.024, mat_idx=1)

    root = finish_mesh("fridge_upright", bm, [m_body, m_metal, m_glass, m_led])

    # Two separate glass doors with pivot on outer vertical hinges
    # Door width = 0.62 each, height = 1.66, z = 0.29..1.95
    for idx, (hinge_x, side) in enumerate([(-0.64, 1.0), (0.64, -1.0)]):
        dbm = bmesh.new()
        dw, dh, dt = 0.62, 1.66, 0.036
        # Local X runs from 0 (hinge) to side * dw
        cx = side * (dw * 0.5)
        cz = dh * 0.5
        # Frame top/bottom/left/right
        add_box(dbm, cx, 0.0, 0.025, dw, dt, 0.05, mat_idx=1, bevel=0.003)
        add_box(dbm, cx, 0.0, dh - 0.025, dw, dt, 0.05, mat_idx=1, bevel=0.003)
        add_box(dbm, side * 0.025, 0.0, cz, 0.05, dt, dh, mat_idx=1, bevel=0.003)
        add_box(dbm, side * (dw - 0.025), 0.0, cz, 0.05, dt, dh, mat_idx=1, bevel=0.003)
        # Translucent glass pane
        add_box(dbm, cx, 0.0, cz, dw - 0.10, 0.012, dh - 0.10, mat_idx=2)
        # Vertical handle on inner edge
        hx = side * (dw - 0.06)
        add_box(dbm, hx, -0.042, cz, 0.018, 0.02, 0.34, mat_idx=1, bevel=0.003)
        add_box(dbm, hx, -0.025, cz - 0.15, 0.018, 0.03, 0.018, mat_idx=1)
        add_box(dbm, hx, -0.025, cz + 0.15, 0.018, 0.03, 0.018, mat_idx=1)
        finish_mesh(f"door_{idx}", dbm, [m_body, m_metal, m_glass, m_led],
                    parent=root, loc=(hinge_x, -0.37, 0.29))

    for idx, ly in enumerate(levels):
        add_empty(f"level_{idx}", (-0.58, -0.28, ly), parent=root)
    export_glb("fridge_upright.glb")


# =====================================================================
# 4. freezer_chest.glb (1.8 x 0.9 x 0.9)
# =====================================================================
def make_freezer_chest():
    clear_scene()
    m_white = make_mat("freezer_white", (0.94, 0.96, 0.98, 1.0), metallic=0.15, roughness=0.35)
    m_accent = make_mat("freezer_blue", (0.16, 0.48, 0.72, 1.0), metallic=0.1, roughness=0.38)
    m_metal = make_mat("freezer_metal", (0.76, 0.79, 0.82, 1.0), metallic=0.8, roughness=0.28)
    m_glass = make_mat("freezer_glass", (0.84, 0.94, 0.99, 1.0), metallic=0.05, roughness=0.08, alpha=0.28)

    bm = bmesh.new()
    # Bottom tub floor (z: 0..0.22)
    add_box(bm, 0.0, 0.0, 0.11, 1.8, 0.9, 0.22, mat_idx=0, bevel=0.006)
    # 4 insulated perimeter walls (z: 0.22..0.86)
    add_box(bm, 0.0, -0.415, 0.54, 1.8, 0.07, 0.64, mat_idx=0, bevel=0.005)
    add_box(bm, 0.0, 0.415, 0.54, 1.8, 0.07, 0.64, mat_idx=0, bevel=0.005)
    add_box(bm, -0.865, 0.0, 0.54, 0.07, 0.76, 0.64, mat_idx=0, bevel=0.005)
    add_box(bm, 0.865, 0.0, 0.54, 0.07, 0.76, 0.64, mat_idx=0, bevel=0.005)
    # Center divider creating 2 bins
    add_box(bm, 0.0, 0.0, 0.50, 0.04, 0.76, 0.56, mat_idx=2)
    # Front bumper rail & cool-blue stripe
    add_box(bm, 0.0, -0.45, 0.74, 1.8, 0.015, 0.06, mat_idx=1)
    add_box(bm, 0.0, -0.45, 0.22, 1.8, 0.018, 0.04, mat_idx=2)
    # Top rim collar (z: 0.85..0.90)
    add_box(bm, 0.0, -0.42, 0.875, 1.8, 0.06, 0.05, mat_idx=2)
    add_box(bm, 0.0, 0.42, 0.875, 1.8, 0.06, 0.05, mat_idx=2)
    add_box(bm, -0.87, 0.0, 0.875, 0.06, 0.78, 0.05, mat_idx=2)
    add_box(bm, 0.87, 0.0, 0.875, 0.06, 0.78, 0.05, mat_idx=2)

    root = finish_mesh("freezer_chest", bm, [m_white, m_accent, m_metal, m_glass])

    # Two sliding glass lids (lid_0 left, lid_1 right)
    for idx, (lx, lz) in enumerate([(-0.42, 0.885), (0.42, 0.865)]):
        lbm = bmesh.new()
        lw, ld = 0.84, 0.76
        # Rim frame
        add_box(lbm, 0.0, -ld * 0.5 + 0.02, 0.0, lw, 0.04, 0.022, mat_idx=2)
        add_box(lbm, 0.0, ld * 0.5 - 0.02, 0.0, lw, 0.04, 0.022, mat_idx=2)
        add_box(lbm, -lw * 0.5 + 0.02, 0.0, 0.0, 0.04, ld, 0.022, mat_idx=2)
        add_box(lbm, lw * 0.5 - 0.02, 0.0, 0.0, 0.04, ld, 0.022, mat_idx=2)
        # Glass pane
        add_box(lbm, 0.0, 0.0, 0.0, lw - 0.08, ld - 0.08, 0.01, mat_idx=3)
        # Pull handle
        hx = -lw * 0.5 + 0.06 if idx == 0 else lw * 0.5 - 0.06
        add_box(lbm, hx, 0.0, 0.016, 0.025, 0.14, 0.014, mat_idx=1)
        finish_mesh(f"lid_{idx}", lbm, [m_white, m_accent, m_metal, m_glass],
                    parent=root, loc=(lx, 0.0, lz))

    add_empty("level_0", (-0.80, -0.35, 0.22), parent=root)
    export_glb("freezer_chest.glb")


# =====================================================================
# 5. produce_stand.glb (2.0 x 1.0 x 1.0)
# =====================================================================
def make_produce_stand():
    clear_scene()
    m_wood = make_mat("stand_wood", (0.62, 0.44, 0.26, 1.0), roughness=0.68, tex_folder="wood", uv_scale=1.2)
    m_crate = make_mat("crate_wood", (0.74, 0.56, 0.34, 1.0), roughness=0.72, tex_folder="wood", uv_scale=2.0)
    m_steel = make_mat("stand_steel", (0.18, 0.20, 0.22, 1.0), metallic=0.65, roughness=0.4)
    m_chalk = make_mat("chalk_header", (0.14, 0.26, 0.18, 1.0), roughness=0.75)

    bm = bmesh.new()
    # Base wooden cabinet skirt (z: 0..0.52)
    add_box(bm, 0.0, 0.0, 0.26, 1.96, 0.96, 0.52, mat_idx=0, bevel=0.008)
    # 4 dark steel corner legs / trim
    for sx in (-0.98, 0.98):
        for sy in (-0.48, 0.48):
            add_box(bm, sx, sy, 0.36, 0.04, 0.04, 0.72, mat_idx=2)
    # Sloped back support & chalkboard fascia trim at rear top (z: 0.85..1.0)
    add_box(bm, 0.0, 0.46, 0.76, 2.0, 0.06, 0.48, mat_idx=0, bevel=0.004)
    add_box(bm, 0.0, 0.425, 0.94, 1.92, 0.02, 0.12, mat_idx=3)

    # 2 rows x 3 tilted wooden crates (6 bins)
    # Row 0 (front, y_bl = -0.24, z = 0.62, tilt forward -0.22 rad around X)
    # Row 1 (back,  y_bl = +0.18, z = 0.79, tilt forward -0.22 rad around X)
    bin_locs = []
    row_cfg = [(-0.24, 0.62), (0.18, 0.79)]
    xs = [-0.64, 0.0, 0.64]
    tilt = 0.22  # tilts front (-Y) downward nicely toward shopper!
    for ry, rz in row_cfg:
        for bx in xs:
            cw, cd, ch = 0.60, 0.40, 0.11
            # Crate floor
            add_box(bm, bx, ry, rz, cw, cd, 0.02, mat_idx=1, rot_euler=(tilt, 0.0, 0.0))
            # Crate walls (front, back, left, right)
            # Compute rotated offset for walls
            rm = Euler((tilt, 0.0, 0.0), "XYZ").to_matrix()
            for ox, oy, oz, sx, sy, sz in [
                (0.0, -cd * 0.47, ch * 0.45, cw, 0.02, ch),
                (0.0, cd * 0.47, ch * 0.45, cw, 0.02, ch),
                (-cw * 0.48, 0.0, ch * 0.45, 0.02, cd, ch),
                (cw * 0.48, 0.0, ch * 0.45, 0.02, cd, ch),
            ]:
                p = rm @ Vector((ox, oy, oz))
                add_box(bm, bx + p.x, ry + p.y, rz + p.z, sx, sy, sz, mat_idx=1, rot_euler=(tilt, 0.0, 0.0))
            bin_locs.append((bx, ry, rz + 0.02))

    root = finish_mesh("produce_stand", bm, [m_wood, m_crate, m_steel, m_chalk])
    for idx, bloc in enumerate(bin_locs):
        add_empty(f"bin_{idx}", bloc, parent=root)
    export_glb("produce_stand.glb")


# =====================================================================
# 6. bread_rack.glb (1.2 x 1.6 x 0.5)
# =====================================================================
def make_bread_rack():
    clear_scene()
    m_wood = make_mat("bakery_wood", (0.72, 0.52, 0.30, 1.0), roughness=0.62, tex_folder="wood", uv_scale=1.5)
    m_frame = make_mat("bakery_iron", (0.16, 0.15, 0.14, 1.0), metallic=0.65, roughness=0.42)
    m_canopy = make_mat("bakery_awning", (0.64, 0.24, 0.16, 1.0), roughness=0.72)

    bm = bmesh.new()
    # 4 corner steel uprights
    for sx in (-0.58, 0.58):
        for sy in (-0.23, 0.23):
            add_box(bm, sx, sy, 0.80, 0.04, 0.04, 1.60, mat_idx=1)
    # Back wooden slat panel
    add_box(bm, 0.0, 0.235, 0.75, 1.16, 0.025, 1.46, mat_idx=0)
    # Top awning header
    add_box(bm, 0.0, 0.0, 1.54, 1.20, 0.50, 0.12, mat_idx=2, bevel=0.006)
    # 4 slatted wooden shelves with front lip
    levels = [0.22, 0.56, 0.90, 1.24]
    for ly in levels:
        add_box(bm, 0.0, 0.0, ly - 0.015, 1.14, 0.44, 0.03, mat_idx=0, bevel=0.003)
        add_box(bm, 0.0, -0.23, ly + 0.02, 1.14, 0.02, 0.055, mat_idx=0)

    root = finish_mesh("bread_rack", bm, [m_wood, m_frame, m_canopy])
    for idx, ly in enumerate(levels):
        add_empty(f"level_{idx}", (-0.54, -0.20, ly), parent=root)
    export_glb("bread_rack.glb")


# =====================================================================
# 7. checkout_counter.glb (2.6 x 1.0 x 0.9)
# =====================================================================
def make_checkout_counter():
    clear_scene()
    m_body = make_mat("checkout_body", (0.20, 0.44, 0.30, 1.0), metallic=0.1, roughness=0.42)
    m_steel = make_mat("checkout_steel", (0.78, 0.80, 0.82, 1.0), metallic=0.82, roughness=0.28,
                       tex_folder="metal_brushed", uv_scale=1.5)
    m_dark = make_mat("checkout_dark", (0.12, 0.13, 0.15, 1.0), metallic=0.1, roughness=0.65)
    m_screen = make_mat("checkout_glow", (0.14, 0.28, 0.36, 1.0), roughness=0.18,
                        emission=(0.18, 0.52, 0.72, 1.0), emission_strength=1.2)

    # Main counter cabinet (2.6 x 0.86 x 0.9)
    bm = bmesh.new()
    # Base plinth
    add_box(bm, 0.0, 0.0, 0.42, 2.58, 0.88, 0.84, mat_idx=0, bevel=0.01)
    # Brushed steel top deck around belt & bagging area (z: 0.84..0.88)
    add_box(bm, 0.0, 0.0, 0.86, 2.60, 0.90, 0.04, mat_idx=1, bevel=0.005)
    # Protective steel trim bumpers front & back
    add_box(bm, 0.0, -0.445, 0.82, 2.60, 0.012, 0.04, mat_idx=1)
    # Bagging divider rim at +X end (x: +0.55..+1.28)
    add_box(bm, 1.28, 0.0, 0.91, 0.04, 0.86, 0.06, mat_idx=1)
    add_box(bm, 0.92, -0.43, 0.91, 0.74, 0.04, 0.06, mat_idx=1)
    add_box(bm, 0.92, 0.43, 0.91, 0.74, 0.04, 0.06, mat_idx=1)
    # Register pedestal on cashier (+X/+Y) corner (register body sits on counter)
    add_box(bm, 0.44, 0.24, 0.935, 0.36, 0.30, 0.11, mat_idx=2, bevel=0.005)
    # POS monitor mast & angled display (top reaches z = 1.00? Wait: TECH says height 1.0! Keep total height <= 1.0!)
    add_box(bm, 0.44, 0.30, 0.985, 0.26, 0.04, 0.03, mat_idx=3, bevel=0.003)

    root = finish_mesh("checkout_counter", bm, [m_body, m_steel, m_dark, m_screen])

    # Child: belt (conveyor belt surface at x: -1.24..+0.06, z: 0.88..0.895)
    bbm = bmesh.new()
    add_box(bbm, 0.0, 0.0, 0.0, 1.30, 0.56, 0.018, mat_idx=2, bevel=0.003)
    finish_mesh("belt", bbm, [m_body, m_steel, m_dark, m_screen], parent=root, loc=(-0.59, -0.06, 0.885))

    # Child: scanner (recessed glass barcode scanner bed at x: +0.22, y: -0.06)
    sbm = bmesh.new()
    add_box(sbm, 0.0, 0.0, 0.0, 0.24, 0.28, 0.02, mat_idx=1)
    add_box(sbm, 0.0, 0.0, 0.012, 0.18, 0.20, 0.006, mat_idx=3)
    finish_mesh("scanner", sbm, [m_body, m_steel, m_dark, m_screen], parent=root, loc=(0.22, -0.06, 0.882))

    # Child: drawer (sliding cash till drawer under register facing cashier +X/+Y)
    dbm = bmesh.new()
    add_box(dbm, 0.0, 0.0, 0.0, 0.34, 0.28, 0.08, mat_idx=2, bevel=0.003)
    add_box(dbm, 0.0, 0.145, 0.0, 0.14, 0.014, 0.02, mat_idx=1)
    finish_mesh("drawer", dbm, [m_body, m_steel, m_dark, m_screen], parent=root, loc=(0.44, 0.24, 0.92))

    # Child: card_terminal (angled keypad terminal facing customer -Y/+Z at x: +0.34, y: -0.32)
    cbm = bmesh.new()
    add_box(cbm, 0.0, 0.0, 0.03, 0.08, 0.08, 0.06, mat_idx=2)
    add_box(cbm, 0.0, -0.01, 0.075, 0.10, 0.15, 0.035, mat_idx=2, bevel=0.004, rot_euler=(0.55, 0.0, 0.0))
    add_box(cbm, 0.0, -0.018, 0.092, 0.07, 0.055, 0.008, mat_idx=3, rot_euler=(0.55, 0.0, 0.0))
    finish_mesh("card_terminal", cbm, [m_body, m_steel, m_dark, m_screen], parent=root, loc=(0.34, -0.32, 0.88))

    # Empty: bag_area (bagging area on +X end)
    add_empty("bag_area", (0.92, 0.0, 0.88), parent=root)
    export_glb("checkout_counter.glb")


# =====================================================================
# 8 & 9. case_box.glb & case_box_open.glb (0.40 x 0.30 x 0.30)
# =====================================================================
def make_case_boxes():
    for is_open in (False, True):
        clear_scene()
        m_card = make_mat("cardboard", (0.68, 0.54, 0.38, 1.0), roughness=0.82,
                          tex_folder="cardboard", uv_scale=2.0)
        m_tape = make_mat("packing_tape", (0.78, 0.68, 0.48, 1.0), roughness=0.35)

        w, d, h = 0.40, 0.30, 0.30
        t = 0.008
        bm = bmesh.new()
        # Hollow box bottom & 4 walls (z: 0..h-t)
        bh = h - (0.0 if is_open else t)
        add_box(bm, 0.0, 0.0, t * 0.5, w, d, t, mat_idx=0)
        add_box(bm, 0.0, -d * 0.5 + t * 0.5, bh * 0.5, w, t, bh, mat_idx=0)
        add_box(bm, 0.0, d * 0.5 - t * 0.5, bh * 0.5, w, t, bh, mat_idx=0)
        add_box(bm, -w * 0.5 + t * 0.5, 0.0, bh * 0.5, t, d - 2 * t, bh, mat_idx=0)
        add_box(bm, w * 0.5 - t * 0.5, 0.0, bh * 0.5, t, d - 2 * t, bh, mat_idx=0)
        # Side shipping tape stripe
        add_box(bm, 0.0, -d * 0.5 - 0.0005, bh * 0.88, 0.14, 0.001, 0.04, mat_idx=1)

        root_name = "case_box_open" if is_open else "case_box"
        root = finish_mesh(root_name, bm, [m_card, m_tape], uv_scale=2.5)

        # 4 separate flap children (flap_0..3), pivot on top box rim
        # For closed case_box: folded flat across top (AABB exact 0.40 x 0.30 x 0.30)
        # For case_box_open: folded cleanly outward & down along outer wall (AABB ~0.415 x 0.305 x 0.315, within ±5%!)
        flap_specs = [
            # (name, hinge_loc, local_center, size, open_rot)
            ("flap_0", (0.0, -d * 0.5, bh), (0.0, d * 0.245, t * 0.5), (w - 0.006, d * 0.49, t), (math.radians(266), 0.0, 0.0)),
            ("flap_1", (0.0, d * 0.5, bh), (0.0, -d * 0.245, t * 0.5), (w - 0.006, d * 0.49, t), (math.radians(-266), 0.0, 0.0)),
            ("flap_2", (-w * 0.5, 0.0, bh - 0.004), (w * 0.20, 0.0, 0.0), (w * 0.40, d - 0.016, t * 0.8), (0.0, math.radians(-266), 0.0)),
            ("flap_3", (w * 0.5, 0.0, bh - 0.004), (-w * 0.20, 0.0, 0.0), (w * 0.40, d - 0.016, t * 0.8), (0.0, math.radians(266), 0.0)),
        ]
        for fname, hloc, lcen, fsz, orot in flap_specs:
            fbm = bmesh.new()
            add_box(fbm, lcen[0], lcen[1], lcen[2], fsz[0], fsz[1], fsz[2], mat_idx=0)
            fobj = finish_mesh(fname, fbm, [m_card, m_tape], parent=root, loc=hloc, uv_scale=2.5)
            if is_open:
                fobj.rotation_euler = orot

        export_glb(f"{root_name}.glb")


# =====================================================================
# 10. storage_rack.glb (2.0 x 2.2 x 0.6)
# =====================================================================
def make_storage_rack():
    clear_scene()
    m_steel = make_mat("rack_steel", (0.42, 0.46, 0.50, 1.0), metallic=0.72, roughness=0.42,
                       tex_folder="metal_brushed", uv_scale=2.0)
    m_beam = make_mat("rack_orange", (0.78, 0.34, 0.10, 1.0), metallic=0.25, roughness=0.45)
    m_deck = make_mat("rack_wood", (0.64, 0.50, 0.34, 1.0), roughness=0.72, tex_folder="wood", uv_scale=1.5)

    bm = bmesh.new()
    # 4 corner steel uprights
    for sx in (-0.975, 0.975):
        for sy in (-0.275, 0.275):
            add_box(bm, sx, sy, 1.10, 0.05, 0.05, 2.20, mat_idx=0)
    # Cross braces on sides
    for sx in (-0.975, 0.975):
        for bz in (0.45, 1.05, 1.65):
            add_box(bm, sx, 0.0, bz, 0.025, 0.54, 0.03, mat_idx=0)
    # 4 levels
    levels = [0.15, 0.72, 1.29, 1.86]
    for ly in levels:
        # Front & back orange steel beams
        add_box(bm, 0.0, -0.275, ly - 0.04, 1.95, 0.04, 0.06, mat_idx=1)
        add_box(bm, 0.0, 0.275, ly - 0.04, 1.95, 0.04, 0.06, mat_idx=1)
        # Deck plank top at ly
        add_box(bm, 0.0, 0.0, ly - 0.015, 1.92, 0.54, 0.03, mat_idx=2)

    root = finish_mesh("storage_rack", bm, [m_steel, m_beam, m_deck])
    for idx, ly in enumerate(levels):
        add_empty(f"level_{idx}", (-0.94, -0.26, ly), parent=root)
    export_glb("storage_rack.glb")


# =====================================================================
# 11. pallet.glb (1.2 x 0.15 x 1.0)
# =====================================================================
def make_pallet():
    clear_scene()
    m_wood = make_mat("pallet_wood", (0.68, 0.52, 0.34, 1.0), roughness=0.8, tex_folder="wood", uv_scale=1.5)
    bm = bmesh.new()
    # 3 bottom runner planks (z: 0..0.025)
    for sy in (-0.43, 0.0, 0.43):
        add_box(bm, 0.0, sy, 0.0125, 1.20, 0.14, 0.025, mat_idx=0)
    # 9 spacer blocks (z: 0.025..0.125)
    for sx in (-0.52, 0.0, 0.52):
        for sy in (-0.43, 0.0, 0.43):
            add_box(bm, sx, sy, 0.075, 0.14, 0.14, 0.10, mat_idx=0)
    # 6 top deck planks (z: 0.125..0.15)
    for sy in (-0.43, -0.26, -0.09, 0.09, 0.26, 0.43):
        add_box(bm, 0.0, sy, 0.1375, 1.20, 0.13, 0.025, mat_idx=0)
    finish_mesh("pallet", bm, [m_wood])
    export_glb("pallet.glb")


# =====================================================================
# 12. basket.glb (0.42 x 0.24 x 0.30)
# =====================================================================
def make_basket():
    clear_scene()
    m_green = make_mat("basket_green", (0.14, 0.46, 0.26, 1.0), roughness=0.40)
    m_handle = make_mat("basket_handle", (0.18, 0.20, 0.22, 1.0), roughness=0.45)

    bm = bmesh.new()
    # Bottom
    add_box(bm, 0.0, 0.0, 0.01, 0.36, 0.25, 0.02, mat_idx=0)
    # 4 walls with slight rim
    add_box(bm, 0.0, -0.14, 0.115, 0.40, 0.02, 0.21, mat_idx=0)
    add_box(bm, 0.0, 0.14, 0.115, 0.40, 0.02, 0.21, mat_idx=0)
    add_box(bm, -0.20, 0.0, 0.115, 0.02, 0.28, 0.21, mat_idx=0)
    add_box(bm, 0.20, 0.0, 0.115, 0.02, 0.28, 0.21, mat_idx=0)
    # Rolled top rim (0.42 x 0.30)
    add_box(bm, 0.0, -0.14, 0.225, 0.42, 0.02, 0.02, mat_idx=0)
    add_box(bm, 0.0, 0.14, 0.225, 0.42, 0.02, 0.02, mat_idx=0)
    add_box(bm, -0.20, 0.0, 0.225, 0.02, 0.30, 0.02, mat_idx=0)
    add_box(bm, 0.20, 0.0, 0.225, 0.02, 0.30, 0.02, mat_idx=0)
    # Folded twin handles resting on top rim (max z = 0.24)
    for side in (-1.0, 1.0):
        add_box(bm, side * 0.15, 0.0, 0.232, 0.018, 0.26, 0.016, mat_idx=1)
    finish_mesh("basket", bm, [m_green, m_handle])
    export_glb("basket.glb")


# =====================================================================
# 13. cart.glb (0.58 x 0.98 x 0.90)
# =====================================================================
def make_cart():
    clear_scene()
    m_chrome = make_mat("cart_chrome", (0.80, 0.82, 0.84, 1.0), metallic=0.88, roughness=0.22)
    m_green = make_mat("cart_green", (0.14, 0.48, 0.28, 1.0), roughness=0.38)
    m_wheel = make_mat("cart_wheel", (0.12, 0.12, 0.14, 1.0), roughness=0.72)

    bm = bmesh.new()
    # 4 caster wheels (r=0.055, z center=0.055)
    for sx in (-0.24, 0.24):
        for sy in (-0.36, 0.36):
            add_cyl(bm, sx, sy, 0.055, 0.055, 0.032, segs=12, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
            add_box(bm, sx, sy, 0.11, 0.03, 0.04, 0.07, mat_idx=0)
    # Lower tubular chassis rails (z=0.15)
    for sx in (-0.24, 0.24):
        add_box(bm, sx, 0.0, 0.15, 0.028, 0.82, 0.028, mat_idx=0)
    add_box(bm, 0.0, -0.40, 0.15, 0.50, 0.028, 0.028, mat_idx=0)
    add_box(bm, 0.0, 0.40, 0.15, 0.50, 0.028, 0.028, mat_idx=0)
    # Rear upright frame posts (y=+0.40, z: 0.15..0.96)
    for sx in (-0.26, 0.26):
        add_box(bm, sx, 0.41, 0.555, 0.028, 0.028, 0.81, mat_idx=0)
    # Push handle bar at top rear (y=+0.44, z=0.96)
    add_cyl(bm, 0.0, 0.43, 0.96, 0.020, 0.56, segs=12, mat_idx=1, rot_euler=(0.0, math.pi * 0.5, 0.0))
    # Basket bottom & slatted wire sides (z: 0.46..0.88, y: -0.44..+0.38)
    add_box(bm, 0.0, -0.03, 0.47, 0.52, 0.82, 0.02, mat_idx=0)
    # Horizontal wire bars around basket
    for bz in (0.56, 0.66, 0.76, 0.86):
        add_box(bm, -0.28, -0.03, bz, 0.014, 0.84, 0.014, mat_idx=0)
        add_box(bm, 0.28, -0.03, bz, 0.014, 0.84, 0.014, mat_idx=0)
        add_box(bm, 0.0, -0.44, bz, 0.58, 0.014, 0.014, mat_idx=0)
        add_box(bm, 0.0, 0.38, bz, 0.58, 0.014, 0.014, mat_idx=0)
    # Vertical wire ribs
    for by in (-0.42, -0.26, -0.10, 0.06, 0.22, 0.36):
        add_box(bm, -0.28, by, 0.67, 0.012, 0.012, 0.40, mat_idx=0)
        add_box(bm, 0.28, by, 0.67, 0.012, 0.012, 0.40, mat_idx=0)
    for bx in (-0.18, 0.0, 0.18):
        add_box(bm, bx, -0.44, 0.67, 0.012, 0.012, 0.40, mat_idx=0)
    # Corner plastic bumpers
    for sx in (-0.28, 0.28):
        add_box(bm, sx, -0.44, 0.86, 0.024, 0.024, 0.04, mat_idx=1)
    finish_mesh("cart", bm, [m_chrome, m_green, m_wheel])
    export_glb("cart.glb")


# =====================================================================
# 14. computer_desk.glb (1.40 x 1.25 x 0.75) + child `screen` quad (+Z, UV 0..1)
# =====================================================================
def make_computer_desk():
    clear_scene()
    m_wood = make_mat("desk_wood", (0.68, 0.52, 0.34, 1.0), roughness=0.55, tex_folder="wood", uv_scale=1.2)
    m_steel = make_mat("desk_steel", (0.20, 0.22, 0.24, 1.0), metallic=0.65, roughness=0.38)
    m_plastic = make_mat("pc_plastic", (0.14, 0.15, 0.17, 1.0), roughness=0.45)
    m_screen = make_mat("screen_mat", (0.08, 0.14, 0.18, 1.0), roughness=0.15,
                        emission=(0.12, 0.28, 0.36, 1.0), emission_strength=0.6)

    bm = bmesh.new()
    # Desk tabletop (z: 0.71..0.75)
    add_box(bm, 0.0, 0.0, 0.73, 1.40, 0.75, 0.04, mat_idx=0, bevel=0.005)
    # 4 steel legs
    for sx in (-0.66, 0.66):
        for sy in (-0.33, 0.33):
            add_box(bm, sx, sy, 0.355, 0.05, 0.05, 0.71, mat_idx=1)
    # Modesty panel at rear
    add_box(bm, 0.0, 0.32, 0.50, 1.28, 0.02, 0.38, mat_idx=0)
    # PC tower under right side
    add_box(bm, 0.48, 0.05, 0.24, 0.22, 0.44, 0.48, mat_idx=2, bevel=0.005)
    # Keyboard & mouse on desk
    add_box(bm, -0.04, -0.16, 0.762, 0.44, 0.15, 0.024, mat_idx=2, bevel=0.003)
    add_box(bm, 0.28, -0.15, 0.764, 0.07, 0.11, 0.028, mat_idx=2, bevel=0.005)
    # Monitor stand & bezel (monitor center x=0, y=+0.15, top z=1.25)
    add_box(bm, 0.0, 0.16, 0.76, 0.26, 0.18, 0.02, mat_idx=2)
    add_box(bm, 0.0, 0.19, 0.89, 0.06, 0.04, 0.26, mat_idx=2)
    add_box(bm, 0.0, 0.16, 1.055, 0.64, 0.045, 0.39, mat_idx=2, bevel=0.005)

    root = finish_mesh("computer_desk", bm, [m_wood, m_steel, m_plastic, m_screen])

    # Child `screen`: exact quad facing +Z Godot (-Y Blender) with UV 0..1!
    sbm = bmesh.new()
    sw, sh = 0.60, 0.34
    v0 = sbm.verts.new((-sw * 0.5, 0.0, -sh * 0.5))
    v1 = sbm.verts.new((sw * 0.5, 0.0, -sh * 0.5))
    v2 = sbm.verts.new((sw * 0.5, 0.0, sh * 0.5))
    v3 = sbm.verts.new((-sw * 0.5, 0.0, sh * 0.5))
    f = sbm.faces.new((v0, v1, v2, v3))  # Normal points to -Y (Blender) = +Z (Godot)!
    f.material_index = 3
    uv_layer = sbm.loops.layers.uv.verify()
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv
    finish_mesh("screen", sbm, [m_wood, m_steel, m_plastic, m_screen],
                parent=root, loc=(0.0, 0.135, 1.055), auto_uv=False)

    export_glb("computer_desk.glb")


# =====================================================================
# 15. wall_clock.glb (0.36 x 0.36 x 0.06)
# =====================================================================
def make_wall_clock():
    clear_scene()
    m_rim = make_mat("clock_rim", (0.22, 0.24, 0.26, 1.0), metallic=0.65, roughness=0.32)
    m_face = make_mat("clock_face", (0.96, 0.95, 0.91, 1.0), roughness=0.5)
    m_hand = make_mat("clock_hand", (0.10, 0.10, 0.12, 1.0), roughness=0.35)
    m_sec = make_mat("clock_red", (0.78, 0.16, 0.14, 1.0), roughness=0.35)

    bm = bmesh.new()
    # Cylinder oriented along Y axis so face points to -Y (Godot +Z), bottom at z=0
    add_cyl(bm, 0.0, 0.0, 0.18, 0.18, 0.06, segs=24, mat_idx=0, rot_euler=(math.pi * 0.5, 0.0, 0.0))
    add_cyl(bm, 0.0, -0.025, 0.18, 0.162, 0.012, segs=24, mat_idx=1, rot_euler=(math.pi * 0.5, 0.0, 0.0))
    # 12 hour markers
    for i in range(12):
        ang = i * (2.0 * math.pi / 12.0)
        r = 0.135
        mx = math.sin(ang) * r
        mz = 0.18 + math.cos(ang) * r
        s = 0.018 if i % 3 == 0 else 0.011
        add_box(bm, mx, -0.031, mz, 0.008, 0.004, s, mat_idx=2, rot_euler=(0.0, ang, 0.0))
    # Hands (10:10 classic display)
    add_box(bm, -0.035, -0.032, 0.20, 0.08, 0.004, 0.012, mat_idx=2, rot_euler=(0.0, -0.5, 0.0))
    add_box(bm, 0.045, -0.033, 0.21, 0.12, 0.004, 0.009, mat_idx=2, rot_euler=(0.0, 0.5, 0.0))
    add_cyl(bm, 0.0, -0.034, 0.18, 0.012, 0.008, segs=12, mat_idx=3, rot_euler=(math.pi * 0.5, 0.0, 0.0))
    finish_mesh("wall_clock", bm, [m_rim, m_face, m_hand, m_sec])
    export_glb("wall_clock.glb")


# =====================================================================
# 16. trash_bin.glb (0.40 x 0.70 x 0.40)
# =====================================================================
def make_trash_bin():
    clear_scene()
    m_metal = make_mat("bin_metal", (0.72, 0.74, 0.76, 1.0), metallic=0.78, roughness=0.32,
                       tex_folder="metal_brushed", uv_scale=2.0)
    m_lid = make_mat("bin_lid", (0.14, 0.15, 0.17, 1.0), roughness=0.45)

    bm = bmesh.new()
    add_box(bm, 0.0, 0.0, 0.28, 0.38, 0.38, 0.56, mat_idx=0, bevel=0.018)
    # Hooded lid top (z: 0.56..0.70)
    add_box(bm, 0.0, 0.0, 0.63, 0.40, 0.40, 0.14, mat_idx=1, bevel=0.015)
    # Front waste chute recess
    add_box(bm, 0.0, -0.195, 0.62, 0.26, 0.02, 0.08, mat_idx=0)
    finish_mesh("trash_bin", bm, [m_metal, m_lid])
    export_glb("trash_bin.glb")


# =====================================================================
# 17. plant_pot.glb (0.45 x 0.95 x 0.45)
# =====================================================================
def make_plant_pot():
    clear_scene()
    m_pot = make_mat("pot_ceramic", (0.76, 0.46, 0.32, 1.0), roughness=0.58)
    m_soil = make_mat("pot_soil", (0.22, 0.16, 0.11, 1.0), roughness=0.92)
    m_leaf = make_mat("plant_leaf", (0.16, 0.46, 0.20, 1.0), roughness=0.48)
    m_stem = make_mat("plant_stem", (0.26, 0.22, 0.14, 1.0), roughness=0.78)

    bm = bmesh.new()
    # Tapered ceramic pot (z: 0..0.38)
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16,
                                radius1=0.14, radius2=0.19, depth=0.34)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, 0.17), verts=res["verts"])
    # Rim ring
    add_cyl(bm, 0.0, 0.0, 0.355, 0.205, 0.04, segs=16, mat_idx=0)
    # Soil disc
    add_cyl(bm, 0.0, 0.0, 0.35, 0.18, 0.03, segs=14, mat_idx=1)
    # Woody stem
    add_cyl(bm, 0.0, 0.0, 0.56, 0.022, 0.42, segs=8, mat_idx=3)
    # Layered leafy fronds reaching height 0.95, diameter ~0.45
    for layer, (lz, r_out, count, tilt) in enumerate([
        (0.55, 0.15, 6, 0.85),
        (0.72, 0.13, 6, 0.55),
        (0.86, 0.08, 4, 0.30),
    ]):
        for i in range(count):
            ang = (i + layer * 0.5) * (2.0 * math.pi / count)
            lx = math.cos(ang) * r_out
            ly = math.sin(ang) * r_out
            add_box(bm, lx, ly, lz, 0.14, 0.075, 0.012, mat_idx=2, bevel=0.004,
                    rot_euler=(0.0, -tilt, ang))
    # Top crown bud at 0.95
    add_box(bm, 0.0, 0.0, 0.91, 0.06, 0.06, 0.08, mat_idx=2, bevel=0.01)

    finish_mesh("plant_pot", bm, [m_pot, m_soil, m_leaf, m_stem])
    export_glb("plant_pot.glb")


# =====================================================================
# 18. ceiling_light.glb (1.20 x 0.08 x 0.30)
# =====================================================================
def make_ceiling_light():
    clear_scene()
    m_frame = make_mat("light_frame", (0.90, 0.91, 0.92, 1.0), metallic=0.3, roughness=0.38)
    m_emit = make_mat("light_diffuser", (1.0, 0.98, 0.94, 1.0), roughness=0.22,
                      emission=(1.0, 0.97, 0.92, 1.0), emission_strength=3.8)
    bm = bmesh.new()
    # Housing box (z: 0.02..0.08)
    add_box(bm, 0.0, 0.0, 0.05, 1.20, 0.30, 0.06, mat_idx=0, bevel=0.004)
    # Emissive diffuser bottom (z: 0.00..0.02)
    add_box(bm, 0.0, 0.0, 0.01, 1.14, 0.24, 0.02, mat_idx=1)
    finish_mesh("ceiling_light", bm, [m_frame, m_emit])
    export_glb("ceiling_light.glb")


# =====================================================================
# 19. door_sliding.glb (2.40 x 2.40 x 0.18) + children `panel_l`, `panel_r`
# =====================================================================
def make_door_sliding():
    clear_scene()
    m_alum = make_mat("door_aluminium", (0.22, 0.24, 0.26, 1.0), metallic=0.78, roughness=0.30)
    m_glass = make_mat("door_glass", (0.82, 0.93, 0.98, 1.0), metallic=0.05, roughness=0.08, alpha=0.24)
    m_sensor = make_mat("door_sensor", (0.08, 0.09, 0.10, 1.0), roughness=0.30)

    bm = bmesh.new()
    # Header track box (z: 2.22..2.40)
    add_box(bm, 0.0, 0.0, 2.31, 2.40, 0.18, 0.18, mat_idx=0, bevel=0.005)
    # Left & right jambs
    add_box(bm, -1.16, 0.0, 1.11, 0.08, 0.16, 2.22, mat_idx=0)
    add_box(bm, 1.16, 0.0, 1.11, 0.08, 0.16, 2.22, mat_idx=0)
    # Motion sensor housing flush on front & back of header
    add_box(bm, 0.0, -0.08, 2.30, 0.28, 0.02, 0.06, mat_idx=2)
    add_box(bm, 0.0, 0.08, 2.30, 0.28, 0.02, 0.06, mat_idx=2)

    root = finish_mesh("door_sliding", bm, [m_alum, m_glass, m_sensor])

    # Two sliding glass door panels (each 1.12 wide x 2.20 tall)
    for pname, px in [("panel_l", -0.56), ("panel_r", 0.56)]:
        pbm = bmesh.new()
        pw, ph, pt = 1.12, 2.20, 0.045
        add_box(pbm, 0.0, 0.0, 0.06, pw, pt, 0.12, mat_idx=0)
        add_box(pbm, 0.0, 0.0, ph - 0.04, pw, pt, 0.08, mat_idx=0)
        add_box(pbm, -pw * 0.5 + 0.03, 0.0, ph * 0.5, 0.06, pt, ph, mat_idx=0)
        add_box(pbm, pw * 0.5 - 0.03, 0.0, ph * 0.5, 0.06, pt, ph, mat_idx=0)
        # Glass sheet
        add_box(pbm, 0.0, 0.0, ph * 0.5, pw - 0.12, 0.012, ph - 0.20, mat_idx=1)
        # Safety decal band at waist height
        add_box(pbm, 0.0, 0.0, 1.05, pw - 0.14, 0.016, 0.04, mat_idx=0)
        finish_mesh(pname, pbm, [m_alum, m_glass, m_sensor], parent=root, loc=(px, 0.0, 0.0))

    export_glb("door_sliding.glb")


# =====================================================================
# 20. price_tag.glb (0.08 x 0.03 x 0.005)
# =====================================================================
def make_price_tag():
    clear_scene()
    m_tag = make_mat("tag_white", (0.98, 0.97, 0.92, 1.0), roughness=0.55)
    m_strip = make_mat("tag_accent", (0.16, 0.46, 0.28, 1.0), roughness=0.45)
    bm = bmesh.new()
    add_box(bm, 0.0, 0.0, 0.015, 0.08, 0.005, 0.03, mat_idx=0)
    add_box(bm, 0.0, -0.0026, 0.026, 0.08, 0.001, 0.007, mat_idx=1)
    finish_mesh("price_tag", bm, [m_tag, m_strip])
    export_glb("price_tag.glb")


# =====================================================================
# 21. wet_floor_sign.glb (0.30 x 0.62 x 0.32)
# =====================================================================
def make_wet_floor_sign():
    clear_scene()
    m_yellow = make_mat("caution_yellow", (0.95, 0.74, 0.06, 1.0), roughness=0.38)
    m_black = make_mat("caution_black", (0.10, 0.10, 0.12, 1.0), roughness=0.50)

    bm = bmesh.new()
    # Two angled A-frame boards meeting at z=0.62
    ang = 0.25
    add_box(bm, 0.0, -0.082, 0.31, 0.30, 0.018, 0.635, mat_idx=0, bevel=0.004, rot_euler=(ang, 0.0, 0.0))
    add_box(bm, 0.0, 0.082, 0.31, 0.30, 0.018, 0.635, mat_idx=0, bevel=0.004, rot_euler=(-ang, 0.0, 0.0))
    # Dark caution icon diamond on both faces
    add_box(bm, 0.0, -0.092, 0.36, 0.12, 0.006, 0.12, mat_idx=1, rot_euler=(ang, math.pi * 0.25, 0.0))
    add_box(bm, 0.0, 0.092, 0.36, 0.12, 0.006, 0.12, mat_idx=1, rot_euler=(-ang, math.pi * 0.25, 0.0))
    finish_mesh("wet_floor_sign", bm, [m_yellow, m_black])
    export_glb("wet_floor_sign.glb")


# =====================================================================
# 22. mop_bucket.glb (0.42 x 0.55 x 0.34)
# =====================================================================
def make_mop_bucket():
    clear_scene()
    m_yellow = make_mat("bucket_yellow", (0.94, 0.72, 0.08, 1.0), roughness=0.36)
    m_metal = make_mat("bucket_metal", (0.72, 0.74, 0.76, 1.0), metallic=0.82, roughness=0.28)
    m_dark = make_mat("bucket_dark", (0.14, 0.14, 0.16, 1.0), roughness=0.65)

    bm = bmesh.new()
    # 4 caster wheels
    for sx in (-0.15, 0.15):
        for sy in (-0.11, 0.11):
            add_cyl(bm, sx, sy, 0.03, 0.03, 0.022, segs=10, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
    # Bucket tub (z: 0.05..0.38)
    add_box(bm, 0.0, 0.0, 0.215, 0.40, 0.32, 0.33, mat_idx=0, bevel=0.015)
    # Wringer press perched on +X end (z: 0.36..0.52)
    add_box(bm, 0.11, 0.0, 0.44, 0.18, 0.24, 0.16, mat_idx=0, bevel=0.01)
    # Wringer lever arm (top z = 0.55)
    add_cyl(bm, 0.18, -0.13, 0.48, 0.012, 0.14, segs=10, mat_idx=1, rot_euler=(0.25, 0.0, 0.0))
    add_cyl(bm, 0.18, -0.15, 0.54, 0.018, 0.06, segs=10, mat_idx=2, rot_euler=(0.25, 0.0, 0.0))
    finish_mesh("mop_bucket", bm, [m_yellow, m_metal, m_dark])
    export_glb("mop_bucket.glb")


# =====================================================================
# 23. atm.glb (0.70 x 1.55 x 0.65)
# =====================================================================
def make_atm():
    clear_scene()
    m_body = make_mat("atm_navy", (0.14, 0.22, 0.34, 1.0), metallic=0.25, roughness=0.38)
    m_silver = make_mat("atm_silver", (0.76, 0.78, 0.80, 1.0), metallic=0.80, roughness=0.26)
    m_screen = make_mat("atm_screen", (0.12, 0.46, 0.72, 1.0), roughness=0.15,
                        emission=(0.18, 0.58, 0.88, 1.0), emission_strength=1.4)
    m_dark = make_mat("atm_dark", (0.10, 0.11, 0.13, 1.0), roughness=0.50)

    bm = bmesh.new()
    # Main cabinet
    add_box(bm, 0.0, 0.0, 0.775, 0.70, 0.65, 1.55, mat_idx=0, bevel=0.012)
    # Recessed silver face fascia
    add_box(bm, 0.0, -0.32, 1.02, 0.58, 0.03, 0.68, mat_idx=1, bevel=0.006)
    # Screen
    add_box(bm, -0.05, -0.335, 1.15, 0.34, 0.01, 0.26, mat_idx=2)
    # Angled keypad shelf
    add_box(bm, 0.0, -0.34, 0.88, 0.50, 0.12, 0.04, mat_idx=3, rot_euler=(0.25, 0.0, 0.0))
    # Card slot & cash dispenser
    add_box(bm, 0.20, -0.335, 1.12, 0.08, 0.015, 0.02, mat_idx=3)
    add_box(bm, 0.0, -0.33, 0.74, 0.28, 0.02, 0.05, mat_idx=3)
    # Illuminated top ATM banner
    add_box(bm, 0.0, -0.32, 1.44, 0.56, 0.02, 0.12, mat_idx=2)
    finish_mesh("atm", bm, [m_body, m_silver, m_screen, m_dark])
    export_glb("atm.glb")


def main():
    make_shelf_unit()
    make_endcap()
    make_fridge_upright()
    make_freezer_chest()
    make_produce_stand()
    make_bread_rack()
    make_checkout_counter()
    make_case_boxes()
    make_storage_rack()
    make_pallet()
    make_basket()
    make_cart()
    make_computer_desk()
    make_wall_clock()
    make_trash_bin()
    make_plant_pot()
    make_ceiling_light()
    make_door_sliding()
    make_price_tag()
    make_wet_floor_sign()
    make_mop_bucket()
    make_atm()
    print("Done! Generated all 23 props in", OUT_DIR)


if __name__ == "__main__":
    main()
