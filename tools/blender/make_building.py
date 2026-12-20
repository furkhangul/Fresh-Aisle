#!/usr/bin/env python3
"""Generate all 12 modular building kit GLBs in assets/building/ per TECH §7.
Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/make_building.py
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX_ROOT = os.path.join(REPO_ROOT, "assets", "textures")
FONT_PATH = os.path.join(os.path.dirname(__file__), "fonts", "Poppins-ExtraBold.ttf")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "building")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color=(0.8, 0.8, 0.8, 1.0), metallic=0.0, roughness=0.5,
             alpha=1.0, emission=None, emission_strength=0.0, tex_folder=None, uv_scale=1.0,
             double_sided=False, packed_image=None, emit_packed_image=None, emit_image_strength=0.0):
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

    if packed_image is not None:
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = packed_image
        ti.interpolation = "Closest"
        nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])
    if emit_packed_image is not None and emit_image_strength > 0.0:
        te = nt.nodes.new("ShaderNodeTexImage")
        te.image = emit_packed_image
        te.interpolation = "Closest"
        nt.links.new(te.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit_image_strength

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


def add_cyl(bm, cx, cy, cz, r, h, segs=14, mat_idx=0, rot_euler=None):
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


def box_project_uv(bm, scale=0.5):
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


def finish_mesh(name, bm, mats, parent=None, loc=(0, 0, 0), uv_scale=0.5, auto_uv=True):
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
    print(f"Exported {filename:20s} tris={tris:5d} dims=({w:.3f}, {h:.3f}, {d:.3f}) minY={min(ys):.3f}")


# 1. wall.glb (2.0 x 3.2 x 0.2)
def make_wall():
    clear_scene()
    m_wall = make_mat("wall_paint", (0.94, 0.92, 0.87, 1.0), roughness=0.82, tex_folder="wall_paint", uv_scale=0.5)
    m_trim = make_mat("wall_trim", (0.24, 0.26, 0.28, 1.0), roughness=0.55)
    m_stripe = make_mat("wall_accent", (0.16, 0.44, 0.28, 1.0), roughness=0.52)

    bm = bmesh.new()
    add_box(bm, 0.0, 0.0, 1.60, 2.0, 0.18, 3.20, mat_idx=0)
    # Baseboard on both sides (total thickness 0.20)
    add_box(bm, 0.0, 0.0, 0.06, 2.0, 0.20, 0.12, mat_idx=1)
    # Subtle warm green store accent rail at z=2.75
    add_box(bm, 0.0, -0.095, 2.75, 2.0, 0.01, 0.10, mat_idx=2)
    finish_mesh("wall", bm, [m_wall, m_trim, m_stripe])
    export_glb("wall.glb")


# 2. wall_window.glb (2.0 x 3.2 x 0.2)
def make_wall_window():
    clear_scene()
    m_wall = make_mat("wall_paint", (0.94, 0.92, 0.87, 1.0), roughness=0.82, tex_folder="wall_paint", uv_scale=0.5)
    m_frame = make_mat("win_frame", (0.18, 0.20, 0.22, 1.0), metallic=0.72, roughness=0.32)
    m_glass = make_mat("win_glass", (0.82, 0.93, 0.98, 1.0), metallic=0.05, roughness=0.06,
                       alpha=0.22, double_sided=True)

    bm = bmesh.new()
    # Lower knee wall (z: 0..0.55)
    add_box(bm, 0.0, 0.0, 0.275, 2.0, 0.20, 0.55, mat_idx=0)
    # Top lintel header (z: 2.65..3.20)
    add_box(bm, 0.0, 0.0, 2.925, 2.0, 0.20, 0.55, mat_idx=0)
    # Left & right wall piers (width 0.14 each)
    add_box(bm, -0.93, 0.0, 1.60, 0.14, 0.20, 2.10, mat_idx=0)
    add_box(bm, 0.93, 0.0, 1.60, 0.14, 0.20, 2.10, mat_idx=0)
    # Window aluminium perimeter frame & vertical center mullion
    add_box(bm, 0.0, 0.0, 0.58, 1.72, 0.14, 0.06, mat_idx=1)
    add_box(bm, 0.0, 0.0, 2.62, 1.72, 0.14, 0.06, mat_idx=1)
    add_box(bm, -0.83, 0.0, 1.60, 0.06, 0.14, 2.10, mat_idx=1)
    add_box(bm, 0.83, 0.0, 1.60, 0.06, 0.14, 2.10, mat_idx=1)
    add_box(bm, 0.0, 0.0, 1.60, 0.04, 0.10, 2.02, mat_idx=1)
    # Glass sheet
    add_box(bm, 0.0, 0.0, 1.60, 1.62, 0.015, 2.00, mat_idx=2)
    finish_mesh("wall_window", bm, [m_wall, m_frame, m_glass])
    export_glb("wall_window.glb")


# 3. wall_door.glb (2.0 x 3.2 x 0.2)
def make_wall_door():
    clear_scene()
    m_wall = make_mat("wall_paint", (0.94, 0.92, 0.87, 1.0), roughness=0.82, tex_folder="wall_paint", uv_scale=0.5)
    m_frame = make_mat("door_frame", (0.20, 0.22, 0.24, 1.0), metallic=0.65, roughness=0.35)

    bm = bmesh.new()
    # Left & right wall piers (x: -1.0..-0.64 and +0.64..+1.0 -> clear 1.2m door opening!)
    add_box(bm, -0.82, 0.0, 1.60, 0.36, 0.20, 3.20, mat_idx=0)
    add_box(bm, 0.82, 0.0, 1.60, 0.36, 0.20, 3.20, mat_idx=0)
    # Top header above 2.35 m opening (z: 2.35..3.20)
    add_box(bm, 0.0, 0.0, 2.775, 1.28, 0.20, 0.85, mat_idx=0)
    # Metal doorframe jambs & lintel
    add_box(bm, -0.62, 0.0, 1.175, 0.04, 0.20, 2.35, mat_idx=1)
    add_box(bm, 0.62, 0.0, 1.175, 0.04, 0.20, 2.35, mat_idx=1)
    add_box(bm, 0.0, 0.0, 2.33, 1.28, 0.20, 0.04, mat_idx=1)
    finish_mesh("wall_door", bm, [m_wall, m_frame])
    export_glb("wall_door.glb")


# 4. floor_tile.glb (2.0 x 0.05 x 2.0)
def make_floor_tile():
    clear_scene()
    m_floor = make_mat("store_floor", (0.92, 0.90, 0.86, 1.0), roughness=0.45,
                       tex_folder="floor_tiles_store", uv_scale=1.0)
    bm = bmesh.new()
    add_box(bm, 0.0, 0.0, 0.025, 2.0, 2.0, 0.05, mat_idx=0)
    finish_mesh("floor_tile", bm, [m_floor], uv_scale=0.5)
    export_glb("floor_tile.glb")


# 5. ceiling.glb (2.0 x 0.08 x 2.0)
def make_ceiling():
    clear_scene()
    m_tile = make_mat("ceiling_tile", (0.94, 0.94, 0.92, 1.0), roughness=0.85,
                      tex_folder="wall_paint", uv_scale=0.6)
    m_grid = make_mat("ceiling_grid", (0.76, 0.78, 0.80, 1.0), metallic=0.4, roughness=0.4)

    bm = bmesh.new()
    # Main backing slab (z: 0.015..0.08)
    add_box(bm, 0.0, 0.0, 0.0475, 2.0, 2.0, 0.065, mat_idx=0)
    # T-bar acoustic drop grid ribs on underside (z: 0..0.02)
    for pos in (-0.985, 0.0, 0.985):
        add_box(bm, pos, 0.0, 0.01, 0.03, 2.0, 0.02, mat_idx=1)
        add_box(bm, 0.0, pos, 0.01, 2.0, 0.03, 0.02, mat_idx=1)
    finish_mesh("ceiling", bm, [m_tile, m_grid])
    export_glb("ceiling.glb")


# 6. pillar.glb (0.35 x 3.2 x 0.35)
def make_pillar():
    clear_scene()
    m_wall = make_mat("pillar_plaster", (0.92, 0.90, 0.86, 1.0), roughness=0.80,
                      tex_folder="wall_paint", uv_scale=0.8)
    m_steel = make_mat("pillar_kickplate", (0.72, 0.74, 0.76, 1.0), metallic=0.78, roughness=0.32,
                       tex_folder="metal_brushed", uv_scale=1.5)
    bm = bmesh.new()
    add_box(bm, 0.0, 0.0, 1.60, 0.33, 0.33, 3.20, mat_idx=0, bevel=0.008)
    # Protective steel kickplate around base (z: 0..0.55)
    add_box(bm, 0.0, 0.0, 0.275, 0.35, 0.35, 0.55, mat_idx=1, bevel=0.006)
    # Capital collar at top (z: 3.10..3.20)
    add_box(bm, 0.0, 0.0, 3.15, 0.35, 0.35, 0.10, mat_idx=1)
    finish_mesh("pillar", bm, [m_wall, m_steel])
    export_glb("pillar.glb")


# 7. sidewalk.glb (2.0 x 0.15 x 2.0)
def make_sidewalk():
    clear_scene()
    m_sw = make_mat("sidewalk_pave", (0.76, 0.75, 0.73, 1.0), roughness=0.85,
                    tex_folder="sidewalk", uv_scale=1.0)
    m_curb = make_mat("sidewalk_curb", (0.64, 0.64, 0.62, 1.0), roughness=0.88,
                      tex_folder="floor_concrete", uv_scale=1.0)
    bm = bmesh.new()
    add_box(bm, 0.0, 0.08, 0.075, 2.0, 1.84, 0.15, mat_idx=0)
    # Front curb stone along -Y (Godot +Z)
    add_box(bm, 0.0, -0.92, 0.075, 2.0, 0.16, 0.15, mat_idx=1, bevel=0.012)
    finish_mesh("sidewalk", bm, [m_sw, m_curb])
    export_glb("sidewalk.glb")


# 8. road.glb (2.0 x 0.05 x 2.0)
def make_road():
    clear_scene()
    m_asp = make_mat("road_asphalt", (0.28, 0.29, 0.30, 1.0), roughness=0.88,
                     tex_folder="asphalt", uv_scale=1.0)
    bm = bmesh.new()
    add_box(bm, 0.0, 0.0, 0.025, 2.0, 2.0, 0.05, mat_idx=0)
    finish_mesh("road", bm, [m_asp])
    export_glb("road.glb")


# 9. street_lamp.glb (0.40 x 4.2 x 0.90)
def make_street_lamp():
    clear_scene()
    m_iron = make_mat("lamp_iron", (0.14, 0.16, 0.18, 1.0), metallic=0.78, roughness=0.38)
    m_glow = make_mat("lamp_glow", (1.0, 0.90, 0.68, 1.0), roughness=0.2,
                      emission=(1.0, 0.86, 0.56, 1.0), emission_strength=1.4)
    bm = bmesh.new()
    # Cast-iron octagonal base plinth (y_bl shifted slightly back so arm extends forward -Y within 0.90 depth)
    py = 0.25
    add_cyl(bm, 0.0, py, 0.16, 0.18, 0.32, segs=12, mat_idx=0)
    add_cyl(bm, 0.0, py, 0.50, 0.11, 0.40, segs=12, mat_idx=0)
    # Tapered pole up to z=4.15
    add_cyl(bm, 0.0, py, 2.38, 0.065, 3.55, segs=12, mat_idx=0)
    # Finial cap at z=4.20
    add_cyl(bm, 0.0, py, 4.175, 0.08, 0.05, segs=12, mat_idx=0)
    # Horizontal forward bracket arm extending toward -Y (Godot +Z)
    add_box(bm, 0.0, -0.05, 3.92, 0.07, 0.64, 0.07, mat_idx=0, bevel=0.008)
    # Decorative diagonal brace
    add_box(bm, 0.0, 0.06, 3.74, 0.04, 0.42, 0.04, mat_idx=0, rot_euler=(0.65, 0.0, 0.0))
    # Lantern housing widened to exact X = 0.40 m & warm glowing diffuser at front end (y=-0.32)
    add_box(bm, 0.0, -0.32, 3.86, 0.40, 0.30, 0.10, mat_idx=0, bevel=0.015)
    add_box(bm, 0.0, -0.32, 3.79, 0.32, 0.22, 0.05, mat_idx=1)
    finish_mesh("street_lamp", bm, [m_iron, m_glow])
    export_glb("street_lamp.glb")


def _make_window_atlases(name_prefix, dark_rgb=(0.20, 0.30, 0.38), lit_rgb=(0.98, 0.84, 0.56)):
    """Create tiny 32x16 albedo & emission atlases: left=dark reflective glass, right=warm lit window."""
    alb = bpy.data.images.new(f"{name_prefix}_alb", width=32, height=16)
    emi = bpy.data.images.new(f"{name_prefix}_emi", width=32, height=16)
    apx, epx = [], []
    for _y in range(16):
        for x in range(32):
            if x < 16:
                apx.extend([dark_rgb[0], dark_rgb[1], dark_rgb[2], 1.0])
                epx.extend([0.0, 0.0, 0.0, 1.0])
            else:
                apx.extend([lit_rgb[0], lit_rgb[1], lit_rgb[2], 1.0])
                epx.extend([lit_rgb[0], lit_rgb[1], lit_rgb[2], 1.0])
    alb.pixels.foreach_set(apx)
    emi.pixels.foreach_set(epx)
    alb.pack()
    emi.pack()
    return alb, emi


def _set_faces_uv(bm, faces, uv_coord):
    uv_layer = bm.loops.layers.uv.verify()
    for f in faces:
        for loop in f.loops:
            loop[uv_layer].uv = uv_coord


# 10. facade_a.glb (8.0 x 9.6 x 0.6) — warm red-brick neighbourhood building
def make_facade_a():
    clear_scene()
    m_brick = make_mat("facade_brick", (0.62, 0.32, 0.24, 1.0), roughness=0.85,
                       tex_folder="brick", uv_scale=0.70)
    m_stone = make_mat("facade_stone", (0.82, 0.79, 0.72, 1.0), roughness=0.78,
                       tex_folder="sidewalk", uv_scale=0.65)
    m_frame = make_mat("facade_frame", (0.18, 0.20, 0.22, 1.0), roughness=0.45)
    alb, emi = _make_window_atlases("facade_a_win", (0.18, 0.28, 0.38), (1.0, 0.85, 0.56))
    m_glass = make_mat("facade_window", (1.0, 1.0, 1.0, 1.0), metallic=0.18, roughness=0.14,
                       double_sided=True, packed_image=alb, emit_packed_image=emi, emit_image_strength=1.1)

    bm = bmesh.new()
    # Main brick facade mass (y_bl: -0.20..+0.30)
    add_box(bm, 0.0, 0.05, 4.80, 8.0, 0.50, 9.60, mat_idx=0)
    # Ground-floor stone plinth & horizontal cornice belts (frontmost -0.30, rear +0.30 => EXACT Z = 0.60 m!)
    add_box(bm, 0.0, -0.02, 0.30, 8.0, 0.56, 0.60, mat_idx=1)
    add_box(bm, 0.0, -0.01, 3.20, 8.0, 0.58, 0.22, mat_idx=1)
    add_box(bm, 0.0, 0.0, 9.44, 8.0, 0.60, 0.32, mat_idx=1)

    lit_upper = {(1, 0), (2, 2)}  # 2 of 6 upper windows = 33% (~35-45%), plus 1 cozy ground shopfront
    lit_faces = []
    dark_faces = []
    for fi, (fz, wh) in enumerate([(1.80, 1.90), (4.90, 1.55), (7.60, 1.55)]):
        for wi, wx in enumerate((-2.4, 0.0, 2.4)):
            ww = 1.65 if fz < 3.0 else 1.25
            # Backing frame (front at -0.235)
            add_box(bm, wx, -0.19, fz, ww + 0.14, 0.09, wh + 0.14, mat_idx=2)
            # Glass pane clearly in FRONT of frame (y: -0.255..-0.235), recessed inside sill (-0.30)
            prev_f = set(bm.faces)
            add_box(bm, wx, -0.245, fz, ww, 0.02, wh, mat_idx=3)
            win_f = [f for f in bm.faces if f not in prev_f]
            if (fi, wi) in lit_upper or (fi == 0 and wi == 1):
                lit_faces.extend(win_f)
            else:
                dark_faces.extend(win_f)
            # Crisp thin window mullions in front of glass
            add_box(bm, wx, -0.259, fz, 0.045, 0.012, wh, mat_idx=2)
            add_box(bm, wx, -0.259, fz + (0.0 if fz > 3.0 else 0.28), ww, 0.012, 0.045, mat_idx=2)
            # Window sill flush inside -0.30!
            add_box(bm, wx, -0.23, fz - wh * 0.5 - 0.09, ww + 0.28, 0.14, 0.10, mat_idx=1)

    box_project_uv(bm, scale=0.65)
    _set_faces_uv(bm, dark_faces, (0.25, 0.5))
    _set_faces_uv(bm, lit_faces, (0.75, 0.5))
    finish_mesh("facade_a", bm, [m_brick, m_stone, m_frame, m_glass], auto_uv=False)
    export_glb("facade_a.glb")


# 11. facade_b.glb (8.0 x 11.0 x 0.6) — warm cream-plaster neighbourhood building
def make_facade_b():
    clear_scene()
    m_plaster = make_mat("facade_plaster", (0.90, 0.84, 0.74, 1.0), roughness=0.80,
                         tex_folder="wall_paint", uv_scale=0.35)
    m_base = make_mat("facade_base", (0.48, 0.44, 0.40, 1.0), roughness=0.82,
                      tex_folder="floor_concrete", uv_scale=0.5)
    m_wood = make_mat("facade_trim", (0.28, 0.20, 0.15, 1.0), roughness=0.58)
    alb, emi = _make_window_atlases("facade_b_win", (0.22, 0.32, 0.40), (0.98, 0.88, 0.66))
    m_glass = make_mat("facade_win_b", (1.0, 1.0, 1.0, 1.0), metallic=0.18, roughness=0.14,
                       double_sided=True, packed_image=alb, emit_packed_image=emi, emit_image_strength=1.1)

    bm = bmesh.new()
    # Main mass (y_bl: -0.20..+0.30)
    add_box(bm, 0.0, 0.05, 5.50, 8.0, 0.50, 11.0, mat_idx=0)
    # Stone ground floor base (y_bl: -0.28..+0.28)
    add_box(bm, 0.0, 0.0, 1.60, 8.0, 0.56, 3.20, mat_idx=1)
    # Roof parapet cornice (y_bl: -0.30..+0.30 => EXACT Z = 0.60 m!)
    add_box(bm, 0.0, 0.0, 10.82, 8.0, 0.60, 0.36, mat_idx=1)

    lit_upper = {(0, 1), (0, 3), (1, 0), (1, 2), (2, 1)}  # 5 of 12 upper windows = 41.7%!
    lit_faces = []
    dark_faces = []
    # 3 upper storeys x 4 windows
    for fi, fz in enumerate((4.50, 7.00, 9.35)):
        for wi, wx in enumerate((-2.7, -0.9, 0.9, 2.7)):
            add_box(bm, wx, -0.19, fz, 1.15, 0.09, 1.55, mat_idx=2)
            prev_f = set(bm.faces)
            add_box(bm, wx, -0.245, fz, 1.00, 0.02, 1.40, mat_idx=3)
            win_f = [f for f in bm.faces if f not in prev_f]
            if (fi, wi) in lit_upper:
                lit_faces.extend(win_f)
            else:
                dark_faces.extend(win_f)
            add_box(bm, wx, -0.259, fz, 0.04, 0.012, 1.40, mat_idx=2)
            add_box(bm, wx, -0.259, fz, 1.00, 0.012, 0.04, mat_idx=2)
            # Window sill flush inside -0.30!
            add_box(bm, wx, -0.23, fz - 0.80, 1.30, 0.14, 0.09, mat_idx=1)
    # Ground floor cafe/shop windows (clearly proud of stone base front at -0.28, inside -0.30!)
    for wi, wx in enumerate((-2.2, 2.2)):
        add_box(bm, wx, -0.26, 1.65, 2.60, 0.05, 2.00, mat_idx=2)
        prev_f = set(bm.faces)
        add_box(bm, wx, -0.288, 1.65, 2.42, 0.012, 1.82, mat_idx=3)
        win_f = [f for f in bm.faces if f not in prev_f]
        if wi == 0:
            lit_faces.extend(win_f)
        else:
            dark_faces.extend(win_f)
        add_box(bm, wx, -0.296, 1.65, 0.05, 0.008, 1.82, mat_idx=2)

    box_project_uv(bm, scale=0.4)
    _set_faces_uv(bm, dark_faces, (0.25, 0.5))
    _set_faces_uv(bm, lit_faces, (0.75, 0.5))
    finish_mesh("facade_b", bm, [m_plaster, m_base, m_wood, m_glass], auto_uv=False)
    export_glb("facade_b.glb")


# 12. store_sign.glb (4.2 x 0.85 x 0.25) with child `neon` mesh for emissive!
def make_store_sign():
    clear_scene()
    m_board = make_mat("sign_board", (0.12, 0.34, 0.22, 1.0), metallic=0.15, roughness=0.42)
    m_frame = make_mat("sign_frame", (0.20, 0.22, 0.24, 1.0), metallic=0.78, roughness=0.30)
    m_neon = make_mat("sign_neon", (1.0, 0.94, 0.78, 1.0), roughness=0.22,
                      emission=(1.0, 0.90, 0.65, 1.0), emission_strength=1.2)

    # Fascia backing cabinet (4.20 x 0.85 x 0.20)
    bm = bmesh.new()
    add_box(bm, 0.0, 0.025, 0.425, 4.20, 0.20, 0.85, mat_idx=0, bevel=0.012)
    # Brushed dark metal outer trim bars (side bars fit cleanly between top & bottom — zero corner z-fighting!)
    add_box(bm, 0.0, -0.075, 0.03, 4.20, 0.04, 0.06, mat_idx=1)
    add_box(bm, 0.0, -0.075, 0.82, 4.20, 0.04, 0.06, mat_idx=1)
    add_box(bm, -2.07, -0.075, 0.425, 0.06, 0.04, 0.73, mat_idx=1)
    add_box(bm, 2.07, -0.075, 0.425, 0.06, 0.04, 0.73, mat_idx=1)
    root = finish_mesh("store_sign", bm, [m_board, m_frame])

    # Child `neon`: low-poly 3D "FRESH AISLE" text (< 1,200 tris total!) + glowing neon border bars
    bpy.ops.object.text_add(location=(0.0, -0.095, 0.425), rotation=(math.pi * 0.5, 0.0, 0.0))
    txt = bpy.context.active_object
    txt.data.body = "FRESH AISLE"
    txt.data.align_x = "CENTER"
    txt.data.align_y = "CENTER"
    txt.data.size = 0.52
    txt.data.extrude = 0.022
    txt.data.bevel_depth = 0.0
    txt.data.bevel_resolution = 0
    txt.data.resolution_u = 1
    if os.path.exists(FONT_PATH):
        txt.data.font = bpy.data.fonts.load(FONT_PATH)
    bpy.ops.object.convert(target="MESH")
    neon_obj = bpy.context.active_object
    neon_obj.name = "neon"
    neon_obj.data.name = "neon"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    nbm = bmesh.new()
    nbm.from_mesh(neon_obj.data)
    # Dissolve coplanar faces / tiny redundant curve steps to keep triangle count lean
    bmesh.ops.remove_doubles(nbm, verts=nbm.verts, dist=0.002)
    bmesh.ops.dissolve_limit(nbm, angle_limit=math.radians(8.0),
                             verts=nbm.verts, edges=nbm.edges)
    # Top & bottom neon accent bars
    add_box(nbm, 0.0, -0.105, 0.11, 3.88, 0.025, 0.025, mat_idx=0)
    add_box(nbm, 0.0, -0.105, 0.74, 3.88, 0.025, 0.025, mat_idx=0)
    nbm.normal_update()
    nbm.to_mesh(neon_obj.data)
    nbm.free()
    neon_obj.data.materials.clear()
    neon_obj.data.materials.append(m_neon)
    neon_obj.parent = root

    export_glb("store_sign.glb")


# 13. roller_door.glb (1.60 x 2.40 x 0.08) — delivery bay corrugated steel shutter
def make_roller_door():
    clear_scene()
    m_slat = make_mat("roller_slat", (0.64, 0.67, 0.70, 1.0), metallic=0.76, roughness=0.36,
                      tex_folder="metal_brushed", uv_scale=1.2)
    m_frame = make_mat("roller_frame", (0.20, 0.22, 0.25, 1.0), metallic=0.72, roughness=0.40)
    m_rubber = make_mat("roller_rubber", (0.10, 0.11, 0.12, 1.0), roughness=0.82)
    m_handle = make_mat("roller_handle", (0.82, 0.84, 0.86, 1.0), metallic=0.88, roughness=0.22)

    bm = bmesh.new()
    # Bottom rubber gasket (z: 0..0.045)
    add_box(bm, 0.0, 0.0, 0.0225, 1.48, 0.052, 0.045, mat_idx=2)
    # Corrugated horizontal steel slats (z: 0.045..2.28)
    slat_count = 24
    slat_h = (2.28 - 0.045) / slat_count
    for i in range(slat_count):
        sz = 0.045 + (i + 0.5) * slat_h
        # Alternating recessed & proud band creates crisp horizontal corrugation profile
        add_box(bm, 0.0, 0.0, sz, 1.48, 0.036, slat_h - 0.004, mat_idx=0)
        add_box(bm, 0.0, -0.016, sz + slat_h * 0.12, 1.46, 0.014, slat_h * 0.48, mat_idx=0)
        add_box(bm, 0.0, 0.016, sz + slat_h * 0.12, 1.46, 0.014, slat_h * 0.48, mat_idx=0)
    # Left & right vertical steel guide rails (total X = 1.60 m)
    add_box(bm, -0.77, 0.0, 1.20, 0.06, 0.072, 2.40, mat_idx=1, bevel=0.004)
    add_box(bm, 0.77, 0.0, 1.20, 0.06, 0.072, 2.40, mat_idx=1, bevel=0.004)
    # Top lintel hood / drum cover (total Z = 0.08 m, top = 2.40 m)
    add_box(bm, 0.0, 0.0, 2.34, 1.60, 0.08, 0.12, mat_idx=1, bevel=0.006)
    # Horizontal stainless pull handle bar & center key lock plate facing +Z (-Y Blender)
    add_box(bm, 0.0, -0.032, 0.24, 0.34, 0.014, 0.022, mat_idx=3, bevel=0.003)
    for hx in (-0.15, 0.15):
        add_box(bm, hx, -0.022, 0.24, 0.022, 0.022, 0.022, mat_idx=3)
    add_box(bm, 0.0, -0.025, 0.92, 0.085, 0.010, 0.052, mat_idx=1, bevel=0.002)
    add_cyl(bm, 0.0, -0.031, 0.92, 0.012, 0.008, segs=8, mat_idx=3, rot_euler=(math.pi * 0.5, 0.0, 0.0))

    finish_mesh("roller_door", bm, [m_slat, m_frame, m_rubber, m_handle])
    export_glb("roller_door.glb")


# 14. street_tree.glb (~2.4 x 3.8 x 2.4 m) — stylized neighbourhood street tree
def _add_tapered_branch(bm, p0, p1, r0, r1, segs=7, mat_idx=0):
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-4:
        return
    mid = (v0 + v1) * 0.5
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                radius1=r0, radius2=r1, depth=length)
    verts = res["verts"]
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(diff.normalized())
    bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=quat.to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=mid, verts=verts)
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx


def _add_leaf_card_cluster(bm, center, radius, mat_idx, seed_angle=0.0):
    """Add 3 crossed curved hexagonal leaf cards forming a breezy stylized canopy tuft."""
    cx, cy, cz = center
    for i in range(3):
        yaw = seed_angle + i * (math.pi / 3.0)
        tilt = 0.28 * (1 if i % 2 == 0 else -1)
        rm = Euler((tilt, 0.14 * (i - 1), yaw), "XYZ").to_matrix()
        w = radius * 1.05
        h = radius * 0.88
        bend = radius * 0.18
        pts = [
            Vector((0.0, -bend, -h * 0.72)),
            Vector((w * 0.68, bend * 0.5, -h * 0.28)),
            Vector((w * 0.62, bend * 0.5, h * 0.34)),
            Vector((0.0, -bend * 0.6, h * 0.82)),
            Vector((-w * 0.62, bend * 0.5, h * 0.34)),
            Vector((-w * 0.68, bend * 0.5, -h * 0.28)),
        ]
        vs = [bm.verts.new(Vector((cx, cy, cz)) + rm @ p) for p in pts]
        f = bm.faces.new(vs)
        f.material_index = mat_idx


def make_street_tree():
    clear_scene()
    m_bark = make_mat("tree_bark", (0.34, 0.24, 0.16, 1.0), roughness=0.90)
    m_leaf_dark = make_mat("tree_foliage", (0.20, 0.44, 0.22, 1.0), roughness=0.62, double_sided=True)
    m_leaf_light = make_mat("tree_foliage_sun", (0.34, 0.58, 0.26, 1.0), roughness=0.58, double_sided=True)

    bm = bmesh.new()
    # Tapered trunk with slight natural curve & root flare (minY = 0.0)
    _add_tapered_branch(bm, (0.0, 0.0, 0.0), (0.0, 0.0, 0.42), 0.22, 0.145, segs=8, mat_idx=0)
    _add_tapered_branch(bm, (0.0, 0.0, 0.40), (0.03, -0.02, 1.25), 0.145, 0.11, segs=8, mat_idx=0)
    _add_tapered_branch(bm, (0.03, -0.02, 1.22), (-0.02, 0.02, 2.05), 0.11, 0.075, segs=7, mat_idx=0)

    # 5 forked primary branches radiating out
    branches = [
        ((-0.01, 0.01, 1.82), (0.68, 0.28, 2.68), 0.068, 0.030),
        ((-0.01, 0.01, 1.88), (-0.64, 0.36, 2.75), 0.066, 0.030),
        ((-0.01, 0.01, 1.76), (0.22, -0.72, 2.62), 0.066, 0.028),
        ((-0.01, 0.01, 1.92), (-0.54, -0.52, 2.86), 0.060, 0.028),
        ((-0.02, 0.02, 2.00), (0.06, 0.12, 3.22), 0.062, 0.026),
    ]
    for p0, p1, r0, r1 in branches:
        _add_tapered_branch(bm, p0, p1, r0, r1, segs=6, mat_idx=0)

    # Layered crossed leaf-card canopy clusters (~2.4 m wide x 3.8 m tall!)
    clusters = [
        # Lower skirt (darker shade)
        ((0.72, 0.28, 2.58), 0.56, 1, 0.1),
        ((-0.68, 0.38, 2.64), 0.58, 1, 0.8),
        ((0.22, -0.74, 2.56), 0.56, 1, 1.4),
        ((-0.58, -0.54, 2.70), 0.54, 1, 2.0),
        ((0.60, -0.44, 2.68), 0.50, 1, 2.6),
        ((-0.04, 0.72, 2.66), 0.54, 1, 0.4),
        # Mid crown (mix)
        ((0.46, 0.48, 3.04), 0.58, 2, 1.1),
        ((-0.44, 0.46, 3.08), 0.56, 1, 1.9),
        ((0.48, -0.32, 3.06), 0.54, 2, 2.4),
        ((-0.36, -0.46, 3.12), 0.54, 2, 0.7),
        ((0.0, 0.0, 2.84), 0.64, 1, 0.3),
        # Upper sunlit crown (light sage-green, reaches ~3.8 m!)
        ((0.22, 0.16, 3.42), 0.50, 2, 0.9),
        ((-0.24, -0.14, 3.40), 0.48, 2, 1.8),
        ((0.02, 0.04, 3.52), 0.42, 2, 2.5),
    ]
    for ctr, rad, midx, sang in clusters:
        _add_leaf_card_cluster(bm, ctr, rad, midx, seed_angle=sang)

    min_z = min(v.co.z for v in bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, -min_z), verts=bm.verts)
    finish_mesh("street_tree", bm, [m_bark, m_leaf_dark, m_leaf_light])
    export_glb("street_tree.glb")


def main():
    make_wall()
    make_wall_window()
    make_wall_door()
    make_floor_tile()
    make_ceiling()
    make_pillar()
    make_sidewalk()
    make_road()
    make_street_lamp()
    make_facade_a()
    make_facade_b()
    make_store_sign()
    make_roller_door()
    make_street_tree()
    print("Done! Generated all 14 building kit pieces in", OUT_DIR)


if __name__ == "__main__":
    main()
