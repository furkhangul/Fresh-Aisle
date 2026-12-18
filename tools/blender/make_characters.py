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
from mathutils import Vector, Matrix, Euler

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
        "skin": (0.76, 0.56, 0.42, 1.0),
        "top": (0.24, 0.46, 0.34, 1.0),      # Sage green jacket
        "bottom": (0.14, 0.18, 0.28, 1.0),   # Navy trousers
        "accent": (0.20, 0.13, 0.09, 1.0),   # Dark brown hair & boots
        "short_sleeves": False,
        "shorts": False,
        "hair": "ponytail",
        "glasses": False,
        "extra": "collar",
    },
    {
        "id": "customer_02_marcus",
        "skin": (0.36, 0.22, 0.14, 1.0),
        "top": (0.58, 0.14, 0.18, 1.0),      # Burgundy hoodie
        "bottom": (0.16, 0.17, 0.20, 1.0),   # Charcoal jeans
        "accent": (0.10, 0.09, 0.09, 1.0),   # Short cropped dark hair & sneakers
        "short_sleeves": False,
        "shorts": False,
        "hair": "short_fade",
        "glasses": False,
        "extra": "backpack",
    },
    {
        "id": "customer_03_elena",
        "skin": (0.88, 0.72, 0.60, 1.0),
        "top": (0.82, 0.60, 0.18, 1.0),      # Mustard cardigan
        "bottom": (0.18, 0.30, 0.50, 1.0),   # Classic denim jeans
        "accent": (0.44, 0.20, 0.10, 1.0),   # Auburn bob hair
        "short_sleeves": False,
        "shorts": False,
        "hair": "bob",
        "glasses": False,
        "extra": "scarf",
    },
    {
        "id": "customer_04_arthur",
        "skin": (0.86, 0.70, 0.60, 1.0),
        "top": (0.40, 0.36, 0.26, 1.0),      # Olive tweed sweater
        "bottom": (0.64, 0.58, 0.46, 1.0),   # Beige chinos
        "accent": (0.76, 0.77, 0.79, 1.0),   # Silver-grey elderly hair
        "short_sleeves": False,
        "shorts": False,
        "hair": "elderly_man",
        "glasses": True,
        "extra": "collar",
    },
    {
        "id": "customer_05_dorothy",
        "skin": (0.84, 0.68, 0.56, 1.0),
        "top": (0.52, 0.38, 0.58, 1.0),      # Soft lavender/plum cardigan
        "bottom": (0.28, 0.30, 0.34, 1.0),   # Slate slacks
        "accent": (0.84, 0.85, 0.87, 1.0),   # Silver-white bun
        "short_sleeves": False,
        "shorts": False,
        "hair": "elderly_bun",
        "glasses": True,
        "extra": "scarf",
    },
    {
        "id": "customer_06_kenji",
        "skin": (0.84, 0.67, 0.52, 1.0),
        "top": (0.14, 0.54, 0.60, 1.0),      # Teal athletic t-shirt
        "bottom": (0.16, 0.18, 0.22, 1.0),   # Dark athletic shorts
        "accent": (0.11, 0.11, 0.13, 1.0),   # Sleek black hair
        "short_sleeves": True,
        "shorts": True,
        "hair": "short_slick",
        "glasses": False,
        "extra": "headband",
    },
    {
        "id": "customer_07_sofia",
        "skin": (0.72, 0.54, 0.40, 1.0),
        "top": (0.74, 0.30, 0.20, 1.0),      # Terracotta tunic
        "bottom": (0.16, 0.22, 0.36, 1.0),   # Dark indigo jeans
        "accent": (0.16, 0.11, 0.08, 1.0),   # Dark brown hair & cap
        "short_sleeves": False,
        "shorts": False,
        "hair": "cap_hair",
        "glasses": False,
        "extra": "none",
    },
    {
        "id": "customer_08_viktor",
        "skin": (0.85, 0.69, 0.58, 1.0),
        "top": (0.18, 0.32, 0.48, 1.0),      # Slate-blue work jacket
        "bottom": (0.20, 0.21, 0.23, 1.0),   # Charcoal work pants
        "accent": (0.16, 0.30, 0.22, 1.0),   # Forest-green knit beanie
        "short_sleeves": False,
        "shorts": False,
        "hair": "beanie",
        "glasses": False,
        "extra": "beard",
    },
]


def make_mat(name, color, roughness=0.62, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def add_bm_ellipsoid(bm, center, radii, segs=12, rings=8, mat_idx=0, rot_euler=None):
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


def build_accessories_mesh(char_spec, arm, mats, head_pos, spine_pos):
    """Build stylized hair, eyes, glasses, scarf/collar/backpack as a single clean mesh
    weighted cleanly to DEF-head and DEF-spine.003 so it deforms with the shared skeleton.
    mats order: [m_skin, m_top, m_bottom, m_accent]
    """
    bm = bmesh.new()
    head_verts = []
    torso_verts = []

    hx, hy, hz = head_pos.x, head_pos.y, head_pos.z + 0.095  # center of skull in pre-scale coords

    # Warm minimal eyes & eyebrows on front of face (-Y in Blender -> +Z in Godot)
    for side in (-1.0, 1.0):
        # Eye dot
        head_verts += add_bm_ellipsoid(bm, (hx + side * 0.036, hy - 0.098, hz + 0.005),
                                       (0.011, 0.009, 0.012), segs=8, rings=6, mat_idx=3)
        # Eyebrow
        head_verts += add_bm_box(bm, (hx + side * 0.036, hy - 0.098, hz + 0.028),
                                 (0.026, 0.010, 0.006), mat_idx=3)

    # Glasses (thin dark frame around eyes)
    if char_spec["glasses"]:
        for side in (-1.0, 1.0):
            # Outer rim square-ish frame
            cx = hx + side * 0.038
            gy = hy - 0.112
            gz = hz + 0.005
            head_verts += add_bm_box(bm, (cx, gy, gz + 0.018), (0.044, 0.007, 0.005), mat_idx=2)
            head_verts += add_bm_box(bm, (cx, gy, gz - 0.018), (0.044, 0.007, 0.005), mat_idx=2)
            head_verts += add_bm_box(bm, (cx - 0.020, gy, gz), (0.005, 0.007, 0.040), mat_idx=2)
            head_verts += add_bm_box(bm, (cx + 0.020, gy, gz), (0.005, 0.007, 0.040), mat_idx=2)
            # Temple arm back to ear
            head_verts += add_bm_box(bm, (hx + side * 0.068, hy - 0.052, gz + 0.004),
                                     (0.005, 0.12, 0.005), mat_idx=2)
        # Bridge
        head_verts += add_bm_box(bm, (hx, hy - 0.112, hz + 0.010), (0.032, 0.006, 0.005), mat_idx=2)

    # Hairstyles
    hair = char_spec["hair"]
    if hair == "ponytail":
        # Crown cap + back ponytail bun/drop
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.012, hz + 0.042), (0.106, 0.112, 0.092), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.115, hz + 0.015), (0.045, 0.055, 0.055), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.138, hz - 0.055), (0.036, 0.036, 0.085),
                                       mat_idx=3, rot_euler=(0.25, 0.0, 0.0))
    elif hair == "short_fade":
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.008, hz + 0.055), (0.102, 0.105, 0.072), mat_idx=3)
    elif hair == "bob":
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.015, hz + 0.038), (0.114, 0.118, 0.096), mat_idx=3)
        for side in (-1.0, 1.0):
            head_verts += add_bm_ellipsoid(bm, (hx + side * 0.088, hy + 0.015, hz - 0.045),
                                           (0.036, 0.078, 0.088), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.082, hz - 0.050), (0.095, 0.048, 0.085), mat_idx=3)
    elif hair == "elderly_man":
        # Horseshoe side & back silver hair (balding crown!)
        for side in (-1.0, 1.0):
            head_verts += add_bm_ellipsoid(bm, (hx + side * 0.088, hy + 0.015, hz + 0.015),
                                           (0.026, 0.072, 0.042), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.084, hz + 0.010), (0.088, 0.038, 0.052), mat_idx=3)
    elif hair == "elderly_bun":
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.012, hz + 0.042), (0.106, 0.112, 0.088), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.110, hz + 0.058), (0.052, 0.052, 0.048), mat_idx=3)
    elif hair == "short_slick":
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.010, hz + 0.052), (0.104, 0.112, 0.078), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, hy - 0.038, hz + 0.085), (0.068, 0.058, 0.032),
                                       mat_idx=3, rot_euler=(-0.2, 0.0, 0.0))
    elif hair == "cap_hair":
        # Wavy hair + baseball cap
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.025, hz - 0.025), (0.105, 0.095, 0.085), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.005, hz + 0.055), (0.108, 0.112, 0.075), mat_idx=1)
        # Front visor brim facing -Y (+Z Godot)
        head_verts += add_bm_box(bm, (hx, hy - 0.115, hz + 0.045), (0.135, 0.095, 0.014),
                                 mat_idx=1, bevel=0.005, rot_euler=(0.12, 0.0, 0.0))
    elif hair == "beanie":
        # Knit beanie cap
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.008, hz + 0.062), (0.110, 0.114, 0.094), mat_idx=3)
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.005, hz + 0.035), (0.115, 0.118, 0.028), mat_idx=3)

    # Extra details
    extra = char_spec["extra"]
    if extra == "headband":
        head_verts += add_bm_ellipsoid(bm, (hx, hy + 0.002, hz + 0.045), (0.108, 0.112, 0.018), mat_idx=1)
    elif extra == "beard":
        head_verts += add_bm_ellipsoid(bm, (hx, hy - 0.055, hz - 0.065), (0.065, 0.052, 0.045), mat_idx=2)
    elif extra == "backpack":
        tx, ty, tz = spine_pos.x, spine_pos.y + 0.165, spine_pos.z - 0.06
        torso_verts += add_bm_box(bm, (tx, ty, tz), (0.28, 0.15, 0.36), mat_idx=2, bevel=0.03)
        torso_verts += add_bm_box(bm, (tx, ty + 0.075, tz - 0.06), (0.22, 0.04, 0.16), mat_idx=3, bevel=0.015)
    elif extra == "scarf":
        tx, ty, tz = head_pos.x, head_pos.y, head_pos.z - 0.025
        torso_verts += add_bm_ellipsoid(bm, (tx, ty, tz), (0.11, 0.11, 0.045), mat_idx=1)
        torso_verts += add_bm_box(bm, (tx + 0.045, ty - 0.095, tz - 0.12), (0.07, 0.025, 0.22),
                                  mat_idx=1, bevel=0.008, rot_euler=(0.1, 0.0, 0.08))
    elif extra == "collar":
        tx, ty, tz = head_pos.x, head_pos.y, head_pos.z - 0.035
        torso_verts += add_bm_ellipsoid(bm, (tx, ty, tz), (0.105, 0.105, 0.032), mat_idx=1)

    bm.verts.ensure_lookup_table()
    # Map vertex index -> bone name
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
    """Segment the Quaternius humanoid mesh into 4 clean PBR materials
    [0: skin, 1: top, 2: bottom, 3: accent/shoes] using its bone vertex weights!
    """
    mesh = mesh_obj.data
    mesh.materials.clear()
    for m in mats:
        mesh.materials.append(m)

    # Build vertex -> dominant bone group name lookup
    vg_names = {vg.index: vg.name for vg in mesh_obj.vertex_groups}
    vert_bone = {}
    for v in mesh.vertices:
        best_g, best_w = "", -1.0
        for g in v.groups:
            if g.weight > best_w:
                best_w = g.weight
                best_g = vg_names.get(g.group, "")
        vert_bone[v.index] = best_g

    skin_bones = {"DEF-head", "DEF-neck"}
    if char_spec["short_sleeves"]:
        skin_bones.update({"DEF-forearm.L", "DEF-forearm.R"})
    if char_spec["shorts"]:
        skin_bones.update({"DEF-shin.L", "DEF-shin.R"})

    top_bones = {
        "DEF-spine.001", "DEF-spine.002", "DEF-spine.003",
        "DEF-shoulder.L", "DEF-shoulder.R",
        "DEF-upper_arm.L", "DEF-upper_arm.R",
    }
    if not char_spec["short_sleeves"]:
        top_bones.update({"DEF-forearm.L", "DEF-forearm.R"})

    bottom_bones = {"DEF-hips", "DEF-thigh.L", "DEF-thigh.R"}
    if not char_spec["shorts"]:
        bottom_bones.update({"DEF-shin.L", "DEF-shin.R"})

    shoe_bones = {"DEF-foot.L", "DEF-foot.R", "DEF-toe.L", "DEF-toe.R"}

    for poly in mesh.polygons:
        # Majority vote over polygon's vertices
        counts = [0, 0, 0, 0]
        for vi in poly.vertices:
            b = vert_bone.get(vi, "")
            if b in skin_bones or b.startswith("DEF-hand") or b.startswith("DEF-f_") or b.startswith("DEF-thumb"):
                counts[0] += 1
            elif b in top_bones:
                counts[1] += 1
            elif b in bottom_bones:
                counts[2] += 1
            elif b in shoe_bones:
                counts[3] += 1
            else:
                counts[1] += 1
        poly.material_index = counts.index(max(counts))
        poly.use_smooth = True


def filter_and_rename_animations(arm):
    """Keep ONLY the 4 required actions (idle, walk, pick, talk) on the Rig NLA tracks."""
    ad = arm.animation_data
    if not ad:
        return
    ad.action = None
    # Remove unwanted NLA tracks, rename kept ones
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

    # Purge unused actions from bpy.data.actions
    kept = set(KEEP_ACTIONS.values())
    for act in list(bpy.data.actions):
        if act.name not in kept:
            bpy.data.actions.remove(act)


def build_character(char_spec, ual_gltf):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=ual_gltf)

    # Delete any stray bone-shape meshes (e.g. Icosphere)
    for o in list(bpy.data.objects):
        if o.name not in ("Rig", "Mannequin"):
            bpy.data.objects.remove(o, do_unlink=True)

    arm = bpy.data.objects["Rig"]
    body = bpy.data.objects["Mannequin"]
    body.name = char_spec["id"]

    # Create 4 PBR materials (skin, top, bottom, accent/hair/shoes)
    m_skin = make_mat(f"{char_spec['id']}_skin", char_spec["skin"], roughness=0.58)
    m_top = make_mat(f"{char_spec['id']}_top", char_spec["top"], roughness=0.72)
    m_bot = make_mat(f"{char_spec['id']}_bottom", char_spec["bottom"], roughness=0.76)
    m_acc = make_mat(f"{char_spec['id']}_accent", char_spec["accent"], roughness=0.55)
    mats = [m_skin, m_top, m_bot, m_acc]

    # Decimate body slightly for crisp performance (~6000 tris) while preserving skinning weights
    dec = body.modifiers.new(name="Decimate", type="DECIMATE")
    dec.ratio = 0.42
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier="Decimate")

    assign_body_materials(body, char_spec, mats)

    # Bone anchor coordinates in Rig space before scaling
    head_pos = arm.data.bones["DEF-head"].head_local.copy()
    spine_pos = arm.data.bones["DEF-spine.003"].head_local.copy()

    acc_obj = build_accessories_mesh(char_spec, arm, mats, head_pos, spine_pos)

    # Join body + accessories into one skinned mesh sharing the Rig!
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    acc_obj.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()

    # Keep only the 4 required animations (idle, walk, pick, talk)
    filter_and_rename_animations(arm)

    # Scale the Rig uniformly so total character height matches exact 1.75 m!
    bpy.context.view_layer.update()
    zs = [(body.matrix_world @ v.co).z for v in body.data.vertices]
    cur_h = max(zs) - min(zs)
    scale_f = TARGET_HEIGHT / cur_h
    arm.scale = (scale_f, scale_f, scale_f)
    bpy.context.view_layer.update()

    # Export GLB with NLA tracks -> Godot AnimationPlayer gets exact ["idle", "walk", "pick", "talk"]!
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
    final_h = cur_h * scale_f
    print(f"Exported {char_spec['id']}.glb  tris={tris:5d}  height={final_h:.3f}m  anims={sorted(a.name for a in bpy.data.actions)}")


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
