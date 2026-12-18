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


def finish_mesh(name, bm, mats, parent=None, loc=(0, 0, 0), uv_scale=0.5):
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
    m_glass = make_mat("win_glass", (0.82, 0.93, 0.98, 1.0), metallic=0.05, roughness=0.06, alpha=0.22)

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
                      emission=(1.0, 0.86, 0.56, 1.0), emission_strength=5.0)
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
    # Lantern housing & warm glowing diffuser at front end (y=-0.32)
    add_box(bm, 0.0, -0.32, 3.86, 0.38, 0.30, 0.10, mat_idx=0, bevel=0.015)
    add_box(bm, 0.0, -0.32, 3.79, 0.30, 0.22, 0.05, mat_idx=1)
    finish_mesh("street_lamp", bm, [m_iron, m_glow])
    export_glb("street_lamp.glb")


# 10. facade_a.glb (8.0 x 9.6 x 0.6) — warm red-brick neighbourhood building
def make_facade_a():
    clear_scene()
    m_brick = make_mat("facade_brick", (0.62, 0.32, 0.24, 1.0), roughness=0.85,
                       tex_folder="brick", uv_scale=0.35)
    m_stone = make_mat("facade_stone", (0.82, 0.79, 0.72, 1.0), roughness=0.78,
                       tex_folder="sidewalk", uv_scale=0.5)
    m_frame = make_mat("facade_frame", (0.18, 0.20, 0.22, 1.0), roughness=0.45)
    m_glass = make_mat("facade_window", (0.22, 0.32, 0.40, 1.0), metallic=0.25, roughness=0.12)

    bm = bmesh.new()
    # Main brick facade mass (8.0 x 9.6 x 0.50)
    add_box(bm, 0.0, 0.05, 4.80, 8.0, 0.50, 9.60, mat_idx=0)
    # Ground-floor stone plinth & horizontal cornice belts (protruding to -0.30 -> total depth 0.60)
    add_box(bm, 0.0, -0.02, 0.30, 8.0, 0.56, 0.60, mat_idx=1)
    add_box(bm, 0.0, -0.03, 3.20, 8.0, 0.58, 0.22, mat_idx=1)
    add_box(bm, 0.0, -0.04, 9.44, 8.0, 0.60, 0.32, mat_idx=1)
    # 3 floors x 3 windows per floor (ground shopfront + 2 residential floors)
    for fz, wh in [(1.80, 1.90), (4.90, 1.55), (7.60, 1.55)]:
        for wx in (-2.4, 0.0, 2.4):
            ww = 1.65 if fz < 3.0 else 1.25
            # Window frame + sill + dark reflective glass
            add_box(bm, wx, -0.22, fz, ww + 0.14, 0.12, wh + 0.14, mat_idx=2)
            add_box(bm, wx, -0.24, fz, ww, 0.06, wh, mat_idx=3)
            add_box(bm, wx, -0.26, fz - wh * 0.5 - 0.09, ww + 0.28, 0.14, 0.10, mat_idx=1)
    finish_mesh("facade_a", bm, [m_brick, m_stone, m_frame, m_glass], uv_scale=0.4)
    export_glb("facade_a.glb")


# 11. facade_b.glb (8.0 x 11.0 x 0.6) — warm cream-plaster neighbourhood building
def make_facade_b():
    clear_scene()
    m_plaster = make_mat("facade_plaster", (0.90, 0.84, 0.74, 1.0), roughness=0.80,
                         tex_folder="wall_paint", uv_scale=0.35)
    m_base = make_mat("facade_base", (0.48, 0.44, 0.40, 1.0), roughness=0.82,
                      tex_folder="floor_concrete", uv_scale=0.5)
    m_wood = make_mat("facade_trim", (0.28, 0.20, 0.15, 1.0), roughness=0.58)
    m_glass = make_mat("facade_win_b", (0.24, 0.34, 0.42, 1.0), metallic=0.25, roughness=0.14)

    bm = bmesh.new()
    add_box(bm, 0.0, 0.05, 5.50, 8.0, 0.50, 11.0, mat_idx=0)
    # Stone ground floor base
    add_box(bm, 0.0, 0.0, 1.60, 8.0, 0.56, 3.20, mat_idx=1)
    # Roof parapet cornice
    add_box(bm, 0.0, -0.04, 10.82, 8.0, 0.60, 0.36, mat_idx=1)
    # 3 upper storeys x 4 windows
    for fz in (4.50, 7.00, 9.35):
        for wx in (-2.7, -0.9, 0.9, 2.7):
            add_box(bm, wx, -0.22, fz, 1.15, 0.12, 1.55, mat_idx=2)
            add_box(bm, wx, -0.24, fz, 1.00, 0.06, 1.40, mat_idx=3)
            add_box(bm, wx, -0.27, fz - 0.80, 1.30, 0.14, 0.09, mat_idx=1)
    # Ground floor cafe/shop windows
    for wx in (-2.2, 2.2):
        add_box(bm, wx, -0.24, 1.65, 2.60, 0.10, 2.00, mat_idx=2)
        add_box(bm, wx, -0.26, 1.65, 2.42, 0.05, 1.82, mat_idx=3)
    finish_mesh("facade_b", bm, [m_plaster, m_base, m_wood, m_glass], uv_scale=0.4)
    export_glb("facade_b.glb")


# 12. store_sign.glb (4.2 x 0.85 x 0.25) with child `neon` mesh for emissive!
def make_store_sign():
    clear_scene()
    m_board = make_mat("sign_board", (0.12, 0.34, 0.22, 1.0), metallic=0.15, roughness=0.42)
    m_frame = make_mat("sign_frame", (0.20, 0.22, 0.24, 1.0), metallic=0.78, roughness=0.30)
    m_neon = make_mat("sign_neon", (1.0, 0.94, 0.76, 1.0), roughness=0.15,
                      emission=(1.0, 0.90, 0.62, 1.0), emission_strength=5.5)

    # Fascia backing cabinet (4.20 x 0.85 x 0.20)
    bm = bmesh.new()
    add_box(bm, 0.0, 0.025, 0.425, 4.20, 0.20, 0.85, mat_idx=0, bevel=0.012)
    # Brushed dark metal outer trim bars
    add_box(bm, 0.0, -0.075, 0.03, 4.20, 0.04, 0.06, mat_idx=1)
    add_box(bm, 0.0, -0.075, 0.82, 4.20, 0.04, 0.06, mat_idx=1)
    add_box(bm, -2.07, -0.075, 0.425, 0.06, 0.04, 0.85, mat_idx=1)
    add_box(bm, 2.07, -0.075, 0.425, 0.06, 0.04, 0.85, mat_idx=1)
    root = finish_mesh("store_sign", bm, [m_board, m_frame])

    # Child `neon`: 3D "FRESH AISLE" text + glowing neon border bars (front faces -Y Blender / +Z Godot)
    bpy.ops.object.text_add(location=(0.0, -0.10, 0.425), rotation=(math.pi * 0.5, 0.0, 0.0))
    txt = bpy.context.active_object
    txt.data.body = "FRESH AISLE"
    txt.data.align_x = "CENTER"
    txt.data.align_y = "CENTER"
    txt.data.size = 0.52
    txt.data.extrude = 0.025
    txt.data.bevel_depth = 0.004
    txt.data.bevel_resolution = 1
    txt.data.resolution_u = 3
    if os.path.exists(FONT_PATH):
        txt.data.font = bpy.data.fonts.load(FONT_PATH)
    bpy.ops.object.convert(target="MESH")
    neon_obj = bpy.context.active_object
    neon_obj.name = "neon"
    neon_obj.data.name = "neon"
    # Bake transform and add subtle glowing neon border tubes around the letters
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    nbm = bmesh.new()
    nbm.from_mesh(neon_obj.data)
    # Top & bottom neon accent bars
    add_box(nbm, 0.0, -0.11, 0.11, 3.88, 0.025, 0.025, mat_idx=0)
    add_box(nbm, 0.0, -0.11, 0.74, 3.88, 0.025, 0.025, mat_idx=0)
    nbm.normal_update()
    nbm.to_mesh(neon_obj.data)
    nbm.free()
    neon_obj.data.materials.clear()
    neon_obj.data.materials.append(m_neon)
    neon_obj.parent = root

    export_glb("store_sign.glb")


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
    print("Done! Generated all 12 building kit pieces in", OUT_DIR)


if __name__ == "__main__":
    main()
