#!/usr/bin/env python3
"""Generate V4 decoration store sign styles (4 GLBs in assets/building/)
and player-handling tool props (3 GLBs in assets/props/).

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/make_v4_deco_tools.py
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX_ROOT = os.path.join(REPO_ROOT, "assets", "textures")
FONT_BOLD = os.path.join(os.path.dirname(__file__), "fonts", "Poppins-ExtraBold.ttf")
FONT_SEMI = os.path.join(os.path.dirname(__file__), "fonts", "Poppins-Bold.ttf")
BUILDING_DIR = os.path.join(REPO_ROOT, "assets", "building")
PROPS_DIR = os.path.join(REPO_ROOT, "assets", "props")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(
    name,
    color=(0.8, 0.8, 0.8, 1.0),
    metallic=0.0,
    roughness=0.5,
    emission=None,
    emission_strength=0.0,
    tex_folder=None,
    uv_scale=1.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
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
        bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=min(bevel, min(sx, sy, sz) * 0.25),
            segments=1,
            affect="EDGES",
            clamp_overlap=True,
        )
    new_verts = [v for v in bm.verts if v not in prev_verts]
    if rot_euler is not None:
        rmat = Euler(rot_euler, "XYZ").to_matrix()
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=rmat, verts=new_verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=new_verts)
    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = mat_idx


def add_cyl(bm, cx, cy, cz, r, h, segs=12, mat_idx=0, rot_euler=None):
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r,
        radius2=r,
        depth=h,
    )
    verts = res["verts"]
    if rot_euler is not None:
        rmat = Euler(rot_euler, "XYZ").to_matrix()
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=rmat, verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx


def add_rod(bm, p0, p1, r, segs=10, mat_idx=0):
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-5:
        return
    mid = (v0 + v1) * 0.5
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r,
        radius2=r,
        depth=length,
    )
    verts = res["verts"]
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(diff.normalized())
    bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=quat.to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=mid, verts=verts)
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
    em.empty_display_size = 0.06
    em.location = loc
    bpy.context.collection.objects.link(em)
    if parent:
        em.parent = parent
    return em


def build_neon_text_bmesh(
    text,
    font_path,
    size,
    loc_y,
    loc_z,
    extrude=0.022,
    dissolve_deg=10.0,
    space_char=1.0,
):
    bpy.ops.object.text_add(location=(0.0, loc_y, loc_z), rotation=(math.pi * 0.5, 0.0, 0.0))
    txt = bpy.context.active_object
    txt.data.body = text
    txt.data.align_x = "CENTER"
    txt.data.align_y = "CENTER"
    txt.data.size = size
    txt.data.space_character = space_char
    txt.data.extrude = extrude
    txt.data.bevel_depth = 0.0
    txt.data.bevel_resolution = 0
    txt.data.resolution_u = 1
    if os.path.exists(font_path):
        txt.data.font = bpy.data.fonts.load(font_path)
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.active_object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0025)
    bmesh.ops.dissolve_limit(
        bm,
        angle_limit=math.radians(dissolve_deg),
        verts=bm.verts,
        edges=bm.edges,
    )
    bpy.data.objects.remove(obj, do_unlink=True)
    return bm


def finalize_neon_child(name, nbm, m_neon, parent):
    box_project_uv(nbm, scale=0.5)
    nbm.normal_update()
    mesh = bpy.data.meshes.new(name)
    nbm.to_mesh(mesh)
    nbm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(m_neon)
    obj.parent = parent
    return obj


def export_glb(out_dir, filename):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, filename)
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
    empties = {}
    for o in bpy.data.objects:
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
        elif o.type == "EMPTY":
            mw = o.matrix_world.translation
            empties[o.name] = (round(mw.x, 3), round(mw.z, 3), round(-mw.y, 3))
    w = max(xs) - min(xs) if xs else 0.0
    h = max(ys) - min(ys) if ys else 0.0
    d = max(zs) - min(zs) if zs else 0.0
    print(
        f"Exported {filename:26s} tris={tris:4d} mats={len(mats)} "
        f"dims=({w:.3f}, {h:.3f}, {d:.3f}) minY={min(ys):.3f} empties={empties}"
    )


# =====================================================================
# 4 Store Sign Styles (4.20 x 0.85 x 0.25 m, child `neon`, < 1500 tris)
# =====================================================================
def make_store_sign_modern():
    clear_scene()
    m_body = make_mat("sign_modern_body", (0.09, 0.10, 0.12, 1.0), metallic=0.68, roughness=0.32)
    m_trim = make_mat("sign_modern_trim", (0.20, 0.22, 0.25, 1.0), metallic=0.80, roughness=0.28)
    m_neon = make_mat(
        "sign_modern_neon",
        (0.88, 1.0, 0.94, 1.0),
        roughness=0.18,
        emission=(0.82, 1.0, 0.92, 1.0),
        emission_strength=1.6,
    )

    bm = bmesh.new()
    # Slim anodized black cabinet (back at +0.125, face at -0.075)
    add_box(bm, 0.0, 0.025, 0.425, 4.20, 0.20, 0.85, mat_idx=0, bevel=0.008)
    # Recessed brushed-dark frame shroud reaching -0.115
    add_box(bm, 0.0, -0.095, 0.025, 4.20, 0.04, 0.05, mat_idx=1)
    add_box(bm, 0.0, -0.095, 0.825, 4.20, 0.04, 0.05, mat_idx=1)
    add_box(bm, -2.075, -0.095, 0.425, 0.05, 0.04, 0.75, mat_idx=1)
    add_box(bm, 2.075, -0.095, 0.425, 0.05, 0.04, 0.75, mat_idx=1)
    root = finish_mesh("store_sign_modern", bm, [m_body, m_trim], uv_scale=0.5)

    # Edge-lit mint-white LED letters + sleek top/bottom light channels (frontmost = -0.125)
    nbm = build_neon_text_bmesh("FRESH AISLE", FONT_BOLD, 0.50, loc_y=-0.098, loc_z=0.425, extrude=0.024, dissolve_deg=11.0, space_char=1.06)
    add_box(nbm, 0.0, -0.114, 0.068, 4.02, 0.022, 0.018, mat_idx=0)
    add_box(nbm, 0.0, -0.114, 0.782, 4.02, 0.022, 0.018, mat_idx=0)
    finalize_neon_child("neon", nbm, m_neon, root)
    export_glb(BUILDING_DIR, "store_sign_modern.glb")


def make_store_sign_rustic():
    clear_scene()
    m_wood = make_mat("sign_rustic_wood", (0.64, 0.46, 0.30, 1.0), roughness=0.72, tex_folder="wood", uv_scale=0.8)
    m_iron = make_mat("sign_rustic_iron", (0.11, 0.11, 0.13, 1.0), metallic=0.80, roughness=0.44)
    m_neon = make_mat(
        "sign_rustic_neon",
        (1.0, 0.86, 0.56, 1.0),
        roughness=0.22,
        emission=(1.0, 0.72, 0.30, 1.0),
        emission_strength=1.45,
    )

    bm = bmesh.new()
    # Solid rear backing plate (y: +0.025..+0.125)
    add_box(bm, 0.0, 0.075, 0.425, 4.16, 0.10, 0.81, mat_idx=1)
    # 5 horizontal reclaimed wood plank fascia slats (y: -0.075..+0.025)
    plank_h = 0.77 / 5.0
    for i in range(5):
        pz = 0.04 + (i + 0.5) * plank_h
        dy = -0.004 if i % 2 == 0 else 0.0
        add_box(bm, 0.0, -0.025 + dy, pz, 4.08, 0.10, plank_h - 0.008, mat_idx=0)
    # Outer wrought-iron angle frame (exact 4.20 x 0.85)
    add_box(bm, 0.0, -0.035, 0.022, 4.20, 0.16, 0.044, mat_idx=1)
    add_box(bm, 0.0, -0.035, 0.828, 4.20, 0.16, 0.044, mat_idx=1)
    add_box(bm, -2.078, -0.035, 0.425, 0.044, 0.16, 0.762, mat_idx=1)
    add_box(bm, 2.078, -0.035, 0.425, 0.044, 0.16, 0.762, mat_idx=1)
    # 4 corner wrought-iron gusset brackets & rivets
    for sx in (-1.0, 1.0):
        for sz in (0.0, 1.0):
            bx = sx * 1.97
            bz = 0.095 if sz == 0.0 else 0.755
            add_box(bm, bx, -0.088, bz, 0.18, 0.018, 0.11, mat_idx=1)
            add_box(bm, bx - sx * 0.06, -0.098, bz, 0.022, 0.008, 0.022, mat_idx=1)
            add_box(bm, bx + sx * 0.05, -0.098, bz, 0.022, 0.008, 0.022, mat_idx=1)
    root = finish_mesh("store_sign_rustic", bm, [m_wood, m_iron], uv_scale=0.55)

    # Warm amber glowing letters (frontmost = -0.125)
    nbm = build_neon_text_bmesh("FRESH AISLE", FONT_BOLD, 0.49, loc_y=-0.098, loc_z=0.425, extrude=0.025, dissolve_deg=11.0, space_char=1.02)
    add_box(nbm, 0.0, -0.112, 0.125, 3.55, 0.020, 0.016, mat_idx=0)
    add_box(nbm, 0.0, -0.112, 0.725, 3.55, 0.020, 0.016, mat_idx=0)
    finalize_neon_child("neon", nbm, m_neon, root)
    export_glb(BUILDING_DIR, "store_sign_rustic.glb")


def _add_stadium_prism(bm, cy, cz, total_w, total_h, depth, segs=12, mat_idx=0):
    """Build a single closed zero-overlap pill/stadium prism facing -Y/+Y."""
    r = total_h * 0.5
    half_straight = max(0.0, total_w * 0.5 - r)
    pts_xz = []
    # Right semicircle (-pi/2 -> +pi/2)
    for i in range(segs + 1):
        ang = -math.pi * 0.5 + math.pi * (i / segs)
        pts_xz.append((half_straight + math.cos(ang) * r, cz + math.sin(ang) * r))
    # Left semicircle (+pi/2 -> 3*pi/2)
    for i in range(segs + 1):
        ang = math.pi * 0.5 + math.pi * (i / segs)
        pts_xz.append((-half_straight + math.cos(ang) * r, cz + math.sin(ang) * r))
    y_front = cy - depth * 0.5
    y_back = cy + depth * 0.5
    v_front = [bm.verts.new((px, y_front, pz)) for (px, pz) in pts_xz]
    v_back = [bm.verts.new((px, y_back, pz)) for (px, pz) in pts_xz]
    ff = bm.faces.new(v_front)
    ff.material_index = mat_idx
    fb = bm.faces.new(list(reversed(v_back)))
    fb.material_index = mat_idx
    n = len(pts_xz)
    for i in range(n):
        j = (i + 1) % n
        fs = bm.faces.new((v_front[i], v_back[i], v_back[j], v_front[j]))
        fs.material_index = mat_idx


def make_store_sign_retro():
    clear_scene()
    m_cream = make_mat("sign_retro_cream", (0.95, 0.90, 0.80, 1.0), roughness=0.34)
    m_coral = make_mat("sign_retro_coral", (0.76, 0.22, 0.16, 1.0), roughness=0.32)
    m_chrome = make_mat("sign_retro_chrome", (0.84, 0.86, 0.88, 1.0), metallic=0.88, roughness=0.20)
    m_neon = make_mat(
        "sign_retro_neon",
        (1.0, 0.93, 0.62, 1.0),
        roughness=0.18,
        emission=(1.0, 0.84, 0.36, 1.0),
        emission_strength=1.6,
    )

    bm = bmesh.new()
    # Zero-overlap single-mesh stadium outer cream marquee frame (exact 4.20 x 0.85, back=+0.125, front=-0.075)
    _add_stadium_prism(bm, cy=0.025, cz=0.425, total_w=4.20, total_h=0.85, depth=0.20, segs=10, mat_idx=0)
    # Recessed chrome trim collar step (front = -0.088)
    _add_stadium_prism(bm, cy=-0.0815, cz=0.425, total_w=4.02, total_h=0.69, depth=0.013, segs=10, mat_idx=2)
    # Inner coral-red diner marquee face plate (front = -0.097) — crisp contrast behind warm golden neon!
    _add_stadium_prism(bm, cy=-0.0925, cz=0.425, total_w=3.94, total_h=0.62, depth=0.009, segs=10, mat_idx=1)
    # Chrome retro accent fins flanking center marquee
    for sx in (-1.0, 1.0):
        add_box(bm, sx * 1.83, -0.099, 0.425, 0.024, 0.010, 0.36, mat_idx=2)
    root = finish_mesh("store_sign_retro", bm, [m_cream, m_coral, m_chrome], uv_scale=0.5)

    # Golden marquee lettering + border marquee bulbs/bars (frontmost = -0.125)
    nbm = build_neon_text_bmesh("FRESH AISLE", FONT_BOLD, 0.45, loc_y=-0.100, loc_z=0.425, extrude=0.024, dissolve_deg=12.0, space_char=1.02)
    # Glowing marquee bulbs across top & bottom cream frame border
    for i in range(13):
        bx = -1.62 + i * 0.27
        add_box(nbm, bx, -0.092, 0.040, 0.056, 0.024, 0.026, mat_idx=0)
        add_box(nbm, bx, -0.092, 0.810, 0.056, 0.024, 0.026, mat_idx=0)
    # Side pill accent bars
    for sx in (-1.0, 1.0):
        add_box(nbm, sx * 1.92, -0.108, 0.425, 0.030, 0.020, 0.28, mat_idx=0)
    finalize_neon_child("neon", nbm, m_neon, root)
    export_glb(BUILDING_DIR, "store_sign_retro.glb")


def make_store_sign_boutique():
    clear_scene()
    m_emerald = make_mat("sign_boutique_emerald", (0.05, 0.19, 0.13, 1.0), roughness=0.38)
    m_gold = make_mat("sign_boutique_gold", (0.82, 0.65, 0.29, 1.0), metallic=0.88, roughness=0.25)
    m_neon = make_mat(
        "sign_boutique_neon",
        (1.0, 0.96, 0.86, 1.0),
        roughness=0.20,
        emission=(1.0, 0.92, 0.72, 1.0),
        emission_strength=1.35,
    )

    bm = bmesh.new()
    # Deep emerald recessed fascia cabinet
    add_box(bm, 0.0, 0.035, 0.425, 4.10, 0.18, 0.75, mat_idx=0)
    # Brushed-gold chamfered perimeter frame (exact 4.20 x 0.85, back at +0.125, front at -0.115)
    add_box(bm, 0.0, 0.005, 0.028, 4.20, 0.24, 0.056, mat_idx=1, bevel=0.009)
    add_box(bm, 0.0, 0.005, 0.822, 4.20, 0.24, 0.056, mat_idx=1, bevel=0.009)
    add_box(bm, -2.072, 0.005, 0.425, 0.056, 0.24, 0.738, mat_idx=1, bevel=0.009)
    add_box(bm, 2.072, 0.005, 0.425, 0.056, 0.24, 0.738, mat_idx=1, bevel=0.009)
    # Delicate inner gold hairline pinstripe frame
    add_box(bm, 0.0, -0.068, 0.11, 3.88, 0.018, 0.014, mat_idx=1)
    add_box(bm, 0.0, -0.068, 0.74, 3.88, 0.018, 0.014, mat_idx=1)
    add_box(bm, -1.933, -0.068, 0.425, 0.014, 0.018, 0.616, mat_idx=1)
    add_box(bm, 1.933, -0.068, 0.425, 0.014, 0.018, 0.616, mat_idx=1)
    # Small gold corner diamond pips
    for sx in (-1.0, 1.0):
        for sz in (0.11, 0.74):
            add_box(bm, sx * 1.933, -0.078, sz, 0.036, 0.014, 0.036, mat_idx=1, rot_euler=(0.0, math.pi * 0.25, 0.0))
    root = finish_mesh("store_sign_boutique", bm, [m_emerald, m_gold], uv_scale=0.5)

    # Refined warm-ivory letters + flanking accent bars (frontmost = -0.125)
    nbm = build_neon_text_bmesh("FRESH AISLE", FONT_SEMI, 0.44, loc_y=-0.095, loc_z=0.425, extrude=0.024, dissolve_deg=11.0, space_char=1.10)
    for sx in (-1.0, 1.0):
        add_box(nbm, sx * 1.72, -0.114, 0.425, 0.26, 0.022, 0.016, mat_idx=0)
    finalize_neon_child("neon", nbm, m_neon, root)
    export_glb(BUILDING_DIR, "store_sign_boutique.glb")


# =====================================================================
# 3 Handling Tools (assets/props/)
# =====================================================================
def make_stocking_trolley():
    """0.62 x 1.02 x 1.10 m (Godot X, Y, Z)
    Empties (Godot -> Blender):
      handle: (0, 0.98, -0.50) -> (0, 0.50, 0.98)
      slot_0: (0, 0.19,  0.24) -> (0, -0.24, 0.19)
      slot_1: (0, 0.19, -0.20) -> (0,  0.20, 0.19)
      slot_2: (0, 0.50,  0.02) -> (0, -0.02, 0.50)
    """
    clear_scene()
    m_deck = make_mat("trolley_deck", (0.20, 0.24, 0.28, 1.0), metallic=0.65, roughness=0.42)
    m_chrome = make_mat("trolley_steel", (0.78, 0.80, 0.83, 1.0), metallic=0.86, roughness=0.25)
    m_rubber = make_mat("trolley_rubber", (0.10, 0.10, 0.12, 1.0), roughness=0.78)
    m_accent = make_mat("trolley_accent", (0.16, 0.52, 0.30, 1.0), roughness=0.40)

    bm = bmesh.new()
    # 4 swivel casters (r = 0.055, minZ = 0.000)
    for sx in (-0.23, 0.23):
        for sy in (-0.41, 0.39):
            add_cyl(bm, sx, sy, 0.055, 0.055, 0.036, segs=14, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
            add_cyl(bm, sx, sy, 0.055, 0.022, 0.042, segs=10, mat_idx=1, rot_euler=(0.0, math.pi * 0.5, 0.0))
            add_box(bm, sx, sy, 0.105, 0.052, 0.046, 0.068, mat_idx=1)
            add_box(bm, sx, sy, 0.142, 0.085, 0.085, 0.012, mat_idx=1)

    # Heavy-duty flatbed steel deck (top EXACTLY at z = 0.190 for slot_0/slot_1!)
    add_box(bm, 0.0, -0.01, 0.168, 0.60, 1.04, 0.040, mat_idx=0, bevel=0.006)
    # Recessed anti-slip rubber tread strips (top flush at z = 0.190)
    for i in range(5):
        rx = -0.22 + i * 0.11
        add_box(bm, rx, -0.02, 0.189, 0.045, 0.94, 0.002, mat_idx=2)

    # Side accent trim rails & low case guard edge
    for sx in (-0.296, 0.296):
        add_box(bm, sx, -0.01, 0.172, 0.012, 1.02, 0.028, mat_idx=3)
    # Low front & rear case stop lips (kept narrow & low so cases clear nicely)
    add_box(bm, 0.0, -0.525, 0.205, 0.56, 0.020, 0.032, mat_idx=3, bevel=0.004)

    # Heavy rubber corner bumpers (exact X = 0.62, front Y = -0.55)
    for sx in (-0.29, 0.29):
        add_cyl(bm, sx, -0.53, 0.168, 0.020, 0.052, segs=10, mat_idx=2)
    add_box(bm, 0.0, -0.542, 0.168, 0.56, 0.016, 0.042, mat_idx=2, bevel=0.004)
    for sx in (-0.29, 0.29):
        add_cyl(bm, sx, 0.51, 0.168, 0.020, 0.052, segs=10, mat_idx=2)
    add_box(bm, 0.0, 0.532, 0.168, 0.56, 0.016, 0.042, mat_idx=2, bevel=0.004)

    # Push-handle tubular frame at rear (y_bl ~ +0.47..+0.50, max Y = +0.55, max Z = 1.02)
    for sx in (-0.255, 0.255):
        # Diagonal reinforcement gusset base
        add_rod(bm, (sx, 0.43, 0.185), (sx, 0.49, 0.46), 0.013, segs=10, mat_idx=1)
        # Main vertical upright curving gently back to handle empty at (0, 0.50, 0.98)
        add_rod(bm, (sx, 0.49, 0.185), (sx, 0.50, 0.98), 0.017, segs=12, mat_idx=1)
        # Top cap elbow reaching z = 1.02
        add_cyl(bm, sx, 0.50, 0.995, 0.018, 0.050, segs=12, mat_idx=3)
    # Two horizontal structural crossbars across push frame
    for cz in (0.44, 0.72):
        add_rod(bm, (-0.255, 0.495, cz), (0.255, 0.495, cz), 0.012, segs=10, mat_idx=1)
    # Ergonomic rubber-wrapped main push handle bar at (0, 0.50, 0.98)
    add_cyl(bm, 0.0, 0.50, 0.98, 0.021, 0.48, segs=14, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
    # Rear tool/scanner utility tray bar tucked cleanly behind handle (reaches +0.55 max Y)
    add_box(bm, 0.0, 0.528, 0.84, 0.48, 0.044, 0.024, mat_idx=3, bevel=0.004)

    root = finish_mesh("stocking_trolley", bm, [m_deck, m_chrome, m_rubber, m_accent], uv_scale=1.0)
    add_empty("handle", (0.0, 0.50, 0.98), parent=root)
    add_empty("slot_0", (0.0, -0.24, 0.19), parent=root)
    add_empty("slot_1", (0.0, 0.20, 0.19), parent=root)
    add_empty("slot_2", (0.0, -0.02, 0.50), parent=root)
    export_glb(PROPS_DIR, "stocking_trolley.glb")


def make_pallet_jack():
    """0.56 x 1.20 x 1.48 m (Godot X, Y, Z)
    Empties (Godot -> Blender):
      handle:      (0, 1.05, -0.56) -> (0,  0.56, 1.05)
      fork_center: (0, 0.09,  0.20) -> (0, -0.20, 0.09)
    """
    clear_scene()
    m_yellow = make_mat("pj_yellow", (0.94, 0.69, 0.06, 1.0), metallic=0.22, roughness=0.36)
    m_iron = make_mat("pj_iron", (0.16, 0.17, 0.19, 1.0), metallic=0.72, roughness=0.42)
    m_rubber = make_mat("pj_rubber", (0.10, 0.10, 0.11, 1.0), roughness=0.76)
    m_chrome = make_mat("pj_chrome", (0.86, 0.88, 0.90, 1.0), metallic=0.92, roughness=0.18)

    bm = bmesh.new()
    # Twin tapered steel forks (outer X = ±0.28 => exact width 0.56 m; top Z = 0.090)
    for sx in (-0.2025, 0.2025):
        # Main fork blade (y: -0.66..+0.36, top at z = 0.090)
        add_box(bm, sx, -0.15, 0.066, 0.155, 1.02, 0.048, mat_idx=0, bevel=0.005)
        # Tapered wedge entry nose (y: -0.74..-0.66, exact front -0.74!)
        add_box(bm, sx, -0.70, 0.056, 0.140, 0.08, 0.030, mat_idx=0, bevel=0.004, rot_euler=(0.14, 0.0, 0.0))
        # Dark steel under-fork push rod
        add_box(bm, sx, -0.10, 0.032, 0.036, 0.90, 0.018, mat_idx=1)
        # Front load entry rollers (dual tandem wheels, minZ = 0.000)
        for ry in (-0.61, -0.52):
            add_cyl(bm, sx, ry, 0.032, 0.032, 0.072, segs=12, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
            add_cyl(bm, sx, ry, 0.032, 0.014, 0.082, segs=8, mat_idx=1, rot_euler=(0.0, math.pi * 0.5, 0.0))

    # Welded safety-yellow bulkhead apron bridging the forks
    add_box(bm, 0.0, 0.365, 0.26, 0.56, 0.07, 0.36, mat_idx=0, bevel=0.008)
    # Shoulder ribs connecting apron to forks
    for sx in (-0.20, 0.20):
        add_box(bm, sx, 0.31, 0.16, 0.12, 0.12, 0.16, mat_idx=0, bevel=0.006)

    # Vertical hydraulic cylinder pump unit
    add_box(bm, 0.0, 0.49, 0.18, 0.24, 0.20, 0.11, mat_idx=1, bevel=0.006)
    add_cyl(bm, 0.0, 0.49, 0.33, 0.068, 0.26, segs=14, mat_idx=1)
    add_cyl(bm, 0.0, 0.49, 0.48, 0.036, 0.08, segs=14, mat_idx=3)  # chrome piston
    add_cyl(bm, 0.0, 0.49, 0.53, 0.048, 0.024, segs=12, mat_idx=1)  # top cap
    # Side hydraulic oil reservoir & release pedal
    add_cyl(bm, -0.095, 0.49, 0.30, 0.032, 0.18, segs=10, mat_idx=0)
    add_box(bm, 0.11, 0.56, 0.18, 0.045, 0.09, 0.018, mat_idx=2, rot_euler=(-0.35, 0.0, 0.0))

    # Large rear twin steer wheels (r = 0.090, minZ = 0.000)
    for sx in (-0.115, 0.115):
        add_cyl(bm, sx, 0.52, 0.090, 0.090, 0.056, segs=16, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
        add_cyl(bm, sx, 0.52, 0.090, 0.046, 0.062, segs=12, mat_idx=0, rot_euler=(0.0, math.pi * 0.5, 0.0))
        add_cyl(bm, sx, 0.52, 0.090, 0.018, 0.072, segs=8, mat_idx=1, rot_euler=(0.0, math.pi * 0.5, 0.0))

    # Pivot yoke + angled tubular tiller shaft
    add_box(bm, 0.0, 0.57, 0.27, 0.14, 0.09, 0.10, mat_idx=1, bevel=0.006)
    add_rod(bm, (0.0, 0.57, 0.28), (0.0, 0.62, 0.94), 0.025, segs=12, mat_idx=0)
    # Ergonomic black-grip triangular D-loop tiller handle (handle empty at (0, 0.56, 1.05); top at 1.20; rear edge at +0.74!)
    add_rod(bm, (0.0, 0.62, 0.94), (-0.145, 0.67, 1.11), 0.017, segs=10, mat_idx=0)
    add_rod(bm, (0.0, 0.62, 0.94), (0.145, 0.67, 1.11), 0.017, segs=10, mat_idx=0)
    add_rod(bm, (-0.145, 0.67, 1.11), (-0.135, 0.69, 1.18), 0.017, segs=10, mat_idx=0)
    add_rod(bm, (0.145, 0.67, 1.11), (0.135, 0.69, 1.18), 0.017, segs=10, mat_idx=0)
    # Top arched black rubber grip bar (max Z = 1.20!)
    add_cyl(bm, 0.0, 0.69, 1.178, 0.022, 0.29, segs=14, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
    # Rear bumper knob / release guard extending to exact Y = +0.74!
    add_box(bm, 0.0, 0.728, 1.178, 0.14, 0.024, 0.032, mat_idx=1, bevel=0.004)
    # Inner horizontal release control lever right beside handle empty (0, 0.56, 1.05)
    add_cyl(bm, 0.0, 0.56, 1.05, 0.011, 0.18, segs=10, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
    add_rod(bm, (0.0, 0.59, 0.96), (0.0, 0.56, 1.05), 0.010, segs=8, mat_idx=1)

    root = finish_mesh("pallet_jack", bm, [m_yellow, m_iron, m_rubber, m_chrome], uv_scale=1.0)
    add_empty("handle", (0.0, 0.56, 1.05), parent=root)
    add_empty("fork_center", (0.0, -0.20, 0.09), parent=root)
    export_glb(PROPS_DIR, "pallet_jack.glb")


def make_price_gun():
    """0.065 x 0.155 x 0.235 m (Godot X, Y, Z)
    Empties (Godot -> Blender):
      grip:   (0, 0.055, -0.055) -> (0,  0.055, 0.055)
      muzzle: (0, 0.088,  0.115) -> (0, -0.115, 0.088)
    """
    clear_scene()
    m_body = make_mat("pg_body", (0.86, 0.22, 0.14, 1.0), roughness=0.32)
    m_rubber = make_mat("pg_rubber", (0.11, 0.12, 0.14, 1.0), roughness=0.72)
    m_label = make_mat("pg_label", (0.97, 0.95, 0.91, 1.0), roughness=0.58)
    m_steel = make_mat("pg_steel", (0.76, 0.78, 0.81, 1.0), metallic=0.86, roughness=0.24)

    bm = bmesh.new()
    # Main molded red-orange housing body (z: 0.060..0.118, y: -0.096..+0.068)
    add_box(bm, 0.0, -0.014, 0.089, 0.050, 0.164, 0.054, mat_idx=0, bevel=0.006)
    # Recessed lower chin/tape-guide keel
    add_box(bm, 0.0, -0.048, 0.060, 0.040, 0.098, 0.018, mat_idx=1, bevel=0.003)

    # Top curved red label-roll cradle walls & axle
    for sx in (-0.025, 0.025):
        add_cyl(bm, sx, -0.010, 0.122, 0.028, 0.006, segs=16, mat_idx=0, rot_euler=(0.0, math.pi * 0.5, 0.0))
    # Top white paper label-roll drum (top at exact Z = 0.155 m!)
    add_cyl(bm, 0.0, -0.010, 0.122, 0.033, 0.038, segs=18, mat_idx=2, rot_euler=(0.0, math.pi * 0.5, 0.0))
    add_cyl(bm, 0.0, -0.010, 0.122, 0.010, 0.058, segs=10, mat_idx=3, rot_euler=(0.0, math.pi * 0.5, 0.0))
    # Emerging paper ribbon curving forward toward nose
    add_box(bm, 0.0, -0.060, 0.114, 0.030, 0.048, 0.004, mat_idx=2, rot_euler=(-0.38, 0.0, 0.0))

    # Side numeric band selector dials (outer X = ±0.0325 => exact width 0.065 m!)
    for sx in (-0.0285, 0.0285):
        add_cyl(bm, sx, -0.056, 0.092, 0.013, 0.008, segs=12, mat_idx=3, rot_euler=(0.0, math.pi * 0.5, 0.0))
        add_cyl(bm, sx, -0.018, 0.088, 0.010, 0.006, segs=10, mat_idx=1, rot_euler=(0.0, math.pi * 0.5, 0.0))

    # Ergonomic angled pistol grip (minZ = 0.000, centered around grip empty (0, 0.055, 0.055))
    add_box(bm, 0.0, 0.066, 0.044, 0.034, 0.046, 0.088, mat_idx=0, bevel=0.006, rot_euler=(0.48, 0.0, 0.0))
    add_box(bm, 0.0, 0.072, 0.042, 0.038, 0.030, 0.072, mat_idx=1, bevel=0.005, rot_euler=(0.48, 0.0, 0.0))
    # Wrist strap lug at rear heel (exact max Y = +0.1175!)
    add_box(bm, 0.0, 0.108, 0.018, 0.026, 0.019, 0.016, mat_idx=1, bevel=0.003)

    # Squeeze trigger lever tucked in front of grip
    add_box(bm, 0.0, 0.024, 0.044, 0.020, 0.018, 0.052, mat_idx=1, bevel=0.003, rot_euler=(0.35, 0.0, 0.0))
    add_box(bm, 0.0, 0.012, 0.064, 0.016, 0.032, 0.012, mat_idx=3)

    # Tapered front applicator nose & metal peel lip (zero overlap, exact min Y = -0.1175!)
    add_box(bm, 0.0, -0.102, 0.088, 0.040, 0.022, 0.028, mat_idx=0, bevel=0.004)
    add_box(bm, 0.0, -0.1135, 0.0835, 0.034, 0.004, 0.011, mat_idx=3)
    # Single white label emerging cleanly in front of steel lip right at muzzle empty (0, -0.115, 0.088)
    add_box(bm, 0.0, -0.1162, 0.0885, 0.024, 0.0026, 0.013, mat_idx=2)

    # Ensure exact minZ = 0.000
    min_z = min(v.co.z for v in bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, -min_z), verts=bm.verts)

    root = finish_mesh("price_gun", bm, [m_body, m_rubber, m_label, m_steel], uv_scale=2.0)
    add_empty("grip", (0.0, 0.055, 0.055), parent=root)
    add_empty("muzzle", (0.0, -0.115, 0.088), parent=root)
    export_glb(PROPS_DIR, "price_gun.glb")


def main():
    make_store_sign_modern()
    make_store_sign_rustic()
    make_store_sign_retro()
    make_store_sign_boutique()
    make_stocking_trolley()
    make_pallet_jack()
    make_price_gun()
    print("Done! Generated 4 store sign styles and 3 handling tools.")


if __name__ == "__main__":
    main()
