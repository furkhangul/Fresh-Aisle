#!/usr/bin/env python3
"""Generate 8 visually distinct, rigged, animated adult customer GLBs in assets/characters/
plus assets/characters/manifest.json, using the CC0 Quaternius Universal Animation Library
(Godot Standard 53-bone rig + Idle_Loop, Walk_Loop, PickUp_Table, Idle_Talking_Loop).

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/make_characters.py -- /path/to/AnimationLibrary_Godot_Standard.gltf
"""
import bpy
import bmesh
import json
import math
import os
import sys
from mathutils import Vector, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "characters")
TARGET_HEIGHT = 1.75

KEEP_ACTIONS = {
    "Idle_Loop": "idle",
    "Walk_Loop": "walk",
    "PickUp_Table": "pick",
    "Idle_Talking_Loop": "talk",
}

CHARACTERS = [
    {
        "id": "customer_01_maya",
        "skin": (0.74, 0.53, 0.39, 1.0),
        "top": (0.20, 0.44, 0.32, 1.0),      # Sage green jacket
        "bottom": (0.14, 0.18, 0.28, 1.0),   # Navy trousers
        "hair_col": (0.16, 0.10, 0.07, 1.0), # Dark brown hair
        "shoe_col": (0.22, 0.14, 0.10, 1.0), # Brown leather boots
        "short_sleeves": False,
        "shorts": False,
        "hair": "ponytail",
        "glasses": False,
        "extra": "collar",
    },
    {
        "id": "customer_02_marcus",
        "skin": (0.34, 0.20, 0.13, 1.0),
        "top": (0.56, 0.13, 0.17, 1.0),      # Burgundy hoodie
        "bottom": (0.15, 0.16, 0.19, 1.0),   # Charcoal jeans
        "hair_col": (0.08, 0.07, 0.07, 1.0), # Short black fade
        "shoe_col": (0.86, 0.86, 0.84, 1.0), # Clean white sneakers
        "short_sleeves": False,
        "shorts": False,
        "hair": "short_fade",
        "glasses": False,
        "extra": "backpack",
    },
    {
        "id": "customer_03_elena",
        "skin": (0.86, 0.69, 0.56, 1.0),
        "top": (0.78, 0.55, 0.15, 1.0),      # Mustard cardigan
        "bottom": (0.18, 0.30, 0.48, 1.0),   # Classic denim jeans
        "hair_col": (0.42, 0.19, 0.09, 1.0), # Warm auburn bob
        "shoe_col": (0.30, 0.18, 0.11, 1.0), # Chestnut flats
        "short_sleeves": False,
        "shorts": False,
        "hair": "bob",
        "glasses": False,
        "extra": "scarf",
    },
    {
        "id": "customer_04_arthur",
        "skin": (0.84, 0.67, 0.56, 1.0),
        "top": (0.38, 0.34, 0.24, 1.0),      # Olive tweed sweater
        "bottom": (0.58, 0.52, 0.40, 1.0),   # Warm khaki chinos
        "hair_col": (0.72, 0.73, 0.76, 1.0), # Silver-grey elderly hair
        "shoe_col": (0.24, 0.16, 0.10, 1.0), # Dark brown oxfords
        "short_sleeves": False,
        "shorts": False,
        "hair": "elderly_man",
        "glasses": True,
        "extra": "collar",
    },
    {
        "id": "customer_05_dorothy",
        "skin": (0.82, 0.65, 0.53, 1.0),
        "top": (0.48, 0.32, 0.54, 1.0),      # Lavender-plum cardigan
        "bottom": (0.26, 0.28, 0.32, 1.0),   # Slate slacks
        "hair_col": (0.80, 0.81, 0.84, 1.0), # Silver-white bun
        "shoe_col": (0.16, 0.18, 0.24, 1.0), # Navy walking shoes
        "short_sleeves": False,
        "shorts": False,
        "hair": "elderly_bun",
        "glasses": True,
        "extra": "scarf",
    },
    {
        "id": "customer_06_kenji",
        "skin": (0.82, 0.64, 0.49, 1.0),
        "top": (0.12, 0.50, 0.56, 1.0),      # Teal athletic t-shirt
        "bottom": (0.15, 0.17, 0.21, 1.0),   # Dark athletic shorts
        "hair_col": (0.09, 0.09, 0.11, 1.0), # Sleek black hair
        "shoe_col": (0.18, 0.22, 0.28, 1.0), # Running trainers
        "short_sleeves": True,
        "shorts": True,
        "hair": "short_slick",
        "glasses": False,
        "extra": "headband",
    },
    {
        "id": "customer_07_sofia",
        "skin": (0.70, 0.51, 0.37, 1.0),
        "top": (0.70, 0.26, 0.17, 1.0),      # Terracotta tunic
        "bottom": (0.15, 0.21, 0.34, 1.0),   # Dark indigo jeans
        "hair_col": (0.14, 0.09, 0.07, 1.0), # Dark hair + terracotta cap
        "shoe_col": (0.38, 0.24, 0.14, 1.0), # Tan loafers
        "short_sleeves": False,
        "shorts": False,
        "hair": "cap_hair",
        "glasses": False,
        "extra": "none",
    },
    {
        "id": "customer_08_viktor",
        "skin": (0.83, 0.66, 0.54, 1.0),
        "top": (0.16, 0.28, 0.44, 1.0),      # Slate-blue work jacket
        "bottom": (0.18, 0.19, 0.21, 1.0),   # Charcoal work pants
        "hair_col": (0.14, 0.28, 0.20, 1.0), # Forest-green knit beanie
        "shoe_col": (0.14, 0.12, 0.10, 1.0), # Dark work boots
        "short_sleeves": False,
        "shorts": False,
        "hair": "beanie",
        "glasses": False,
        "extra": "beard",
    },
]


def make_mat(name, color, roughness=0.65, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def add_bm_ellipsoid(bm, center, radii, segs=14, rings=10, mat_idx=0, rot_euler=None):
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=radii, verts=verts)
    if rot_euler is not None:
        rmat = Euler(rot_euler, "XYZ").to_matrix()
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=rmat, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = mat_idx
            f.smooth = True
    return [v for v in bm.verts if v not in prev_verts]


def add_bm_box(bm, center, size, mat_idx=0, bevel=0.0, rot_euler=None):
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=size, verts=verts)
    if bevel > 0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * 0.25),
                        segments=1, affect="EDGES", clamp_overlap=True)
    new_verts = [v for v in bm.verts if v not in prev_verts]
    if rot_euler is not None:
        rmat = Euler(rot_euler, "XYZ").to_matrix()
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), matrix=rmat, verts=new_verts)
    bmesh.ops.translate(bm, vec=center, verts=new_verts)
    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = mat_idx
    return new_verts


def build_accessories_mesh(char_spec, arm, mats, spine_pos):
    """Build hair, eyes, glasses, hats, scarf/collar/backpack aligned to measured
    Mannequin head bounds: X=[-0.087,0.087], Y=[-0.118,0.112], Z=[1.551,1.829].
    mats order: [0: skin, 1: top, 2: bottom, 3: hair, 4: dark_shoes_acc]
    """
    bm = bmesh.new()
    head_verts = []
    torso_verts = []

    hx = 0.0
    hy = -0.003
    hz_eye = 1.695    # Eye line
    hz_crown = 1.755  # Crown center (head top is 1.829)

    # Eyes & eyebrows on front face (Y ~ -0.114)
    eye_mat = 4 if char_spec["id"] != "customer_02_marcus" else 3
    for side in (-1.0, 1.0):
        head_verts += add_bm_ellipsoid(bm, (hx + side * 0.034, -0.112, hz_eye),
                                       (0.010, 0.008, 0.011), segs=8, rings=6, mat_idx=eye_mat)
        head_verts += add_bm_box(bm, (hx + side * 0.034, -0.113, hz_eye + 0.022),
                                 (0.026, 0.009, 0.006), mat_idx=eye_mat)

    # Eyeglasses centered cleanly on eye line
    if char_spec["glasses"]:
        gy = -0.126
        for side in (-1.0, 1.0):
            cx = hx + side * 0.036
            head_verts += add_bm_box(bm, (cx, gy, hz_eye + 0.017), (0.044, 0.007, 0.005), mat_idx=4)
            head_verts += add_bm_box(bm, (cx, gy, hz_eye - 0.017), (0.044, 0.007, 0.005), mat_idx=4)
            head_verts += add_bm_box(bm, (cx - 0.020, gy, hz_eye), (0.005, 0.007, 0.038), mat_idx=4)
            head_verts += add_bm_box(bm, (cx + 0.020, gy, hz_eye), (0.005, 0.007, 0.038), mat_idx=4)
            head_verts += add_bm_box(bm, (hx + side * 0.072, -0.064, hz_eye + 0.004),
                                     (0.005, 0.125, 0.005), mat_idx=4)
        head_verts += add_bm_box(bm, (hx, gy, hz_eye + 0.006), (0.030, 0.006, 0.005), mat_idx=4)

    # Full, well-fitted hairstyles (covering skull top Z=1.829 cleanly!)
    hair = char_spec["hair"]
    if hair == "ponytail":
        head_verts += add_bm_ellipsoid(bm, (hx, 0.010, hz_crown + 0.006), (0.100, 0.122, 0.095), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, 0.122, hz_crown - 0.020), (0.046, 0.052, 0.052), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, 0.145, hz_crown - 0.095), (0.036, 0.036, 0.090),
                                       mat_idx=3, rot_euler=(0.24, 0.0, 0.0))
    elif hair == "short_fade":
        head_verts += add_bm_ellipsoid(bm, (hx, 0.006, hz_crown + 0.018), (0.096, 0.118, 0.078), mat_idx=3)
    elif hair == "bob":
        head_verts += add_bm_ellipsoid(bm, (hx, 0.010, hz_crown + 0.008), (0.106, 0.128, 0.096), mat_idx=3)
        for side in (-1.0, 1.0):
            head_verts += add_bm_ellipsoid(bm, (hx + side * 0.082, 0.015, hz_eye - 0.025),
                                           (0.034, 0.088, 0.105), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, 0.085, hz_eye - 0.030), (0.092, 0.052, 0.105), mat_idx=3)
    elif hair == "elderly_man":
        # Classic balding crown with silver side & back fringe
        for side in (-1.0, 1.0):
            head_verts += add_bm_ellipsoid(bm, (hx + side * 0.080, 0.012, hz_eye + 0.022),
                                           (0.024, 0.078, 0.042), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, 0.088, hz_eye + 0.015), (0.085, 0.042, 0.058), mat_idx=3)
    elif hair == "elderly_bun":
        head_verts += add_bm_ellipsoid(bm, (hx, 0.010, hz_crown + 0.008), (0.100, 0.122, 0.090), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, 0.118, hz_crown + 0.015), (0.052, 0.052, 0.048), mat_idx=3)
    elif hair == "short_slick":
        head_verts += add_bm_ellipsoid(bm, (hx, 0.008, hz_crown + 0.015), (0.098, 0.122, 0.082), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, -0.042, hz_crown + 0.052), (0.068, 0.062, 0.036),
                                       mat_idx=3, rot_euler=(-0.18, 0.0, 0.0))
    elif hair == "cap_hair":
        head_verts += add_bm_ellipsoid(bm, (hx, 0.024, hz_eye - 0.010), (0.098, 0.102, 0.095), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, 0.004, hz_crown + 0.018), (0.102, 0.122, 0.082), mat_idx=1)
        head_verts += add_bm_box(bm, (hx, -0.128, hz_eye + 0.048), (0.132, 0.095, 0.014),
                                 mat_idx=1, bevel=0.005, rot_euler=(0.12, 0.0, 0.0))
    elif hair == "beanie":
        head_verts += add_bm_ellipsoid(bm, (hx, 0.006, hz_crown + 0.024), (0.104, 0.124, 0.096), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, 0.002, hz_crown - 0.012), (0.108, 0.128, 0.026), mat_idx=3)

    # Extra details
    extra = char_spec["extra"]
    if extra == "headband":
        head_verts += add_bm_ellipsoid(bm, (hx, 0.000, hz_eye + 0.050), (0.102, 0.124, 0.018), mat_idx=1)
    elif extra == "beard":
        head_verts += add_bm_ellipsoid(bm, (hx, -0.062, hz_eye - 0.088), (0.062, 0.056, 0.048), mat_idx=4)
    elif extra == "backpack":
        tx, ty, tz = spine_pos.x, spine_pos.y + 0.17, spine_pos.z - 0.06
        torso_verts += add_bm_box(bm, (tx, ty, tz), (0.28, 0.15, 0.36), mat_idx=2, bevel=0.03)
        torso_verts += add_bm_box(bm, (tx, ty + 0.075, tz - 0.06), (0.22, 0.04, 0.16), mat_idx=4, bevel=0.015)
    elif extra == "scarf":
        torso_verts += add_bm_ellipsoid(bm, (0.0, -0.004, 1.530), (0.108, 0.108, 0.042), mat_idx=1)
        torso_verts += add_bm_box(bm, (0.042, -0.098, 1.415), (0.068, 0.026, 0.21),
                                  mat_idx=1, bevel=0.008, rot_euler=(0.08, 0.0, 0.06))
    elif extra == "collar":
        torso_verts += add_bm_ellipsoid(bm, (0.0, -0.004, 1.525), (0.102, 0.102, 0.032), mat_idx=1)

    bm.verts.ensure_lookup_table()
    head_idx = {v.index for v in head_verts}
    torso_idx = {v.index for v in torso_verts}

    bm.normal_update()
    mesh = bpy.data.meshes.new(f"{char_spec['id']}_acc")
    bm.to_mesh(mesh)
    bm.free()

    acc_obj = bpy.data.objects.new(f"{char_spec['id']}_acc", mesh)
    bpy.context.collection.objects.link(acc_obj)
    for m in mats:
        acc_obj.data.materials.append(m)

    vg_head = acc_obj.vertex_groups.new(name="DEF-head")
    vg_torso = acc_obj.vertex_groups.new(name="DEF-spine.003")
    if head_idx:
        vg_head.add(list(head_idx), 1.0, "REPLACE")
    if torso_idx:
        vg_torso.add(list(torso_idx), 1.0, "REPLACE")

    acc_obj.parent = arm
    mod = acc_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm
    return acc_obj


def assign_body_materials(mesh_obj, char_spec, mats):
    """Assign clean, crisp clothing regions using smooth coordinate + bone checks:
    [0: skin, 1: top, 2: bottom, 3: hair, 4: shoes]
    """
    mesh = mesh_obj.data
    mesh.materials.clear()
    for m in mats:
        mesh.materials.append(m)

    vg_names = {vg.index: vg.name for vg in mesh_obj.vertex_groups}
    vert_bone = {}
    for v in mesh.vertices:
        best_g, best_w = "", -1.0
        for g in v.groups:
            if g.weight > best_w:
                best_w = g.weight
                best_g = vg_names.get(g.group, "")
        vert_bone[v.index] = best_g

    arm_bones = {"DEF-upper_arm.L", "DEF-upper_arm.R", "DEF-forearm.L", "DEF-forearm.R"}
    hand_prefixes = ("DEF-hand", "DEF-f_", "DEF-thumb")
    leg_bones = {"DEF-hips", "DEF-thigh.L", "DEF-thigh.R", "DEF-shin.L", "DEF-shin.R"}
    foot_bones = {"DEF-foot.L", "DEF-foot.R", "DEF-toe.L", "DEF-toe.R"}

    for poly in mesh.polygons:
        cen = poly.center
        # Majority bone of polygon
        bcounts = {}
        for vi in poly.vertices:
            b = vert_bone.get(vi, "")
            bcounts[b] = bcounts.get(b, 0) + 1
        dom_b = max(bcounts, key=bcounts.get)

        if dom_b in ("DEF-head", "DEF-neck") or cen.z > 1.525:
            poly.material_index = 0
        elif any(dom_b.startswith(p) for p in hand_prefixes):
            poly.material_index = 0
        elif dom_b in arm_bones:
            # Clean sleeve cuff cut along X (arms are in T-pose along X!)
            if char_spec["short_sleeves"] and abs(cen.x) > 0.38:
                poly.material_index = 0
            else:
                poly.material_index = 1
        elif dom_b in foot_bones or cen.z < 0.115:
            poly.material_index = 4
        elif dom_b in leg_bones or cen.z < 1.035:
            # Clean shorts cut at knee Z=0.53
            if char_spec["shorts"] and cen.z < 0.54:
                poly.material_index = 0
            else:
                poly.material_index = 2
        else:
            poly.material_index = 1
        poly.use_smooth = True


def filter_and_rename_animations(arm):
    ad = arm.animation_data
    if not ad:
        return
    ad.action = None
    for tr in list(ad.nla_tracks):
        action_name = tr.strips[0].action.name if tr.strips and tr.strips[0].action else tr.name
        if action_name in KEEP_ACTIONS:
            new_name = KEEP_ACTIONS[action_name]
            tr.name = new_name
            tr.strips[0].name = new_name
            tr.strips[0].action.name = new_name
            tr.mute = False
        else:
            ad.nla_tracks.remove(tr)

    kept = set(KEEP_ACTIONS.values())
    for act in list(bpy.data.actions):
        if act.name not in kept:
            bpy.data.actions.remove(act)


def build_character(char_spec, ual_gltf):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=ual_gltf)

    for o in list(bpy.data.objects):
        if o.name not in ("Rig", "Mannequin"):
            bpy.data.objects.remove(o, do_unlink=True)

    arm = bpy.data.objects["Rig"]
    body = bpy.data.objects["Mannequin"]
    body.name = char_spec["id"]

    m_skin = make_mat(f"{char_spec['id']}_skin", char_spec["skin"], roughness=0.62)
    m_top = make_mat(f"{char_spec['id']}_top", char_spec["top"], roughness=0.76)
    m_bot = make_mat(f"{char_spec['id']}_bottom", char_spec["bottom"], roughness=0.80)
    m_hair = make_mat(f"{char_spec['id']}_hair", char_spec["hair_col"], roughness=0.68)
    m_shoe = make_mat(f"{char_spec['id']}_shoe", char_spec["shoe_col"], roughness=0.52)
    mats = [m_skin, m_top, m_bot, m_hair, m_shoe]

    # Assign materials BEFORE light decimation so seam lines follow clean horizontal edge loops!
    assign_body_materials(body, char_spec, mats)

    # Gentle decimate with delimit='MATERIAL' to keep razor-sharp shirt/pant/shoe edges!
    dec = body.modifiers.new(name="Decimate", type="DECIMATE")
    dec.ratio = 0.45
    dec.delimit = {"MATERIAL"}
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier="Decimate")

    spine_pos = arm.data.bones["DEF-spine.003"].head_local.copy()
    acc_obj = build_accessories_mesh(char_spec, arm, mats, spine_pos)

    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    acc_obj.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()

    filter_and_rename_animations(arm)

    bpy.context.view_layer.update()
    zs = [(body.matrix_world @ v.co).z for v in body.data.vertices]
    cur_h = max(zs) - min(zs)
    scale_f = TARGET_HEIGHT / cur_h
    arm.scale = (scale_f, scale_f, scale_f)
    bpy.context.view_layer.update()

    # Apply scale on Rig & mesh so glTF exports scale=(1,1,1) without double-scaling in Godot
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Scale bone location F-curves to match applied scale
    for act in bpy.data.actions:
        if hasattr(act, "layers"):
            for layer in act.layers:
                for strip in layer.strips:
                    for cb in strip.channelbags:
                        for fc in cb.fcurves:
                            if fc.data_path.endswith(".location"):
                                for kp in fc.keyframe_points:
                                    kp.co.y *= scale_f
                                    kp.handle_left.y *= scale_f
                                    kp.handle_right.y *= scale_f
        elif hasattr(act, "fcurves"):
            for fc in act.fcurves:
                if fc.data_path.endswith(".location"):
                    for kp in fc.keyframe_points:
                        kp.co.y *= scale_f
                        kp.handle_left.y *= scale_f
                        kp.handle_right.y *= scale_f

    bpy.context.view_layer.update()

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, f"{char_spec['id']}.glb")
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        export_yup=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_materials="EXPORT",
        export_skins=True,
        export_texcoords=True,
        export_normals=True,
    )

    body.data.calc_loop_triangles()
    tris = len(body.data.loop_triangles)
    print(f"Exported {char_spec['id']}.glb  tris={tris:5d}  height={cur_h * scale_f:.3f}m")


def main():
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    if not extra:
        raise SystemExit("Usage: blender -b -P make_characters.py -- /path/to/AnimationLibrary_Godot_Standard.gltf")
    ual_gltf = extra[0]

    for spec in CHARACTERS:
        build_character(spec, ual_gltf)

    manifest = {
        "models": [f"res://assets/characters/{c['id']}.glb" for c in CHARACTERS],
        "anims": {
            "idle": "idle",
            "walk": "walk",
            "pick": "pick",
            "talk": "talk",
        },
        "height_m": TARGET_HEIGHT,
    }
    manifest_path = os.path.join(OUT_DIR, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    print("Wrote", manifest_path)


if __name__ == "__main__":
    main()
