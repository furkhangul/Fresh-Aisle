#!/usr/bin/env python3
"""Render preview images in assets/_previews/:
  - products_grid.png  (all 62 products)
  - props.png          (all 23 props + store sign)
  - characters.png     (all shoppers side by side, front 3/4 view)
Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/render_previews.py -- --only-characters
"""
import argparse
import bpy
import json
import math
import os
import sys
from mathutils import Vector

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "_previews")


def setup_studio(res_x=1920, res_y=1080, bg_color=(0.76, 0.74, 0.70, 1.0), engine="CYCLES", samples=32):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = engine
    if engine == "CYCLES":
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = False
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.18

    # Soft warm world background
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = bg_color
        bg.inputs["Strength"].default_value = 0.65

    # Key sun + soft fill sun + rim light
    for lname, rot, energy, col in [
        ("KeyLight", (math.radians(48), math.radians(15), math.radians(-28)), 2.0, (1.0, 0.97, 0.92)),
        ("FillLight", (math.radians(60), math.radians(-10), math.radians(135)), 0.85, (0.88, 0.93, 1.0)),
        ("RimLight", (math.radians(35), 0.0, math.radians(175)), 0.65, (1.0, 0.96, 0.88)),
    ]:
        ldata = bpy.data.lights.new(lname, type="SUN")
        ldata.energy = energy
        ldata.color = col
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.rotation_euler = rot
        bpy.context.collection.objects.link(lobj)

    # Studio floor plane (warm neutral mid-light grey so white products & fridges pop cleanly)
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0.0, 0.0, -0.002))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("StudioFloor")
    fmat.use_nodes = True
    bsdf = fmat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.58, 0.56, 0.52, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.82
    floor.data.materials.append(fmat)

    return scene


def import_and_place(glb_path, location, rot_z=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    added = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in added if o.parent is None]
    for r in roots:
        r.location = (r.location.x + location[0], r.location.y + location[1], r.location.z + location[2])
        r.rotation_euler.z += rot_z
    return added


def point_camera(scene, cam_loc, target, lens=45.0, ortho_scale=None):
    cdata = bpy.data.cameras.new("Cam")
    if ortho_scale is not None:
        cdata.type = "ORTHO"
        cdata.ortho_scale = ortho_scale
    else:
        cdata.lens = lens
    cobj = bpy.data.objects.new("Cam", cdata)
    bpy.context.collection.objects.link(cobj)
    cobj.location = Vector(cam_loc)
    direction = Vector(target) - Vector(cam_loc)
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cobj


def render_products_grid():
    scene = setup_studio(res_x=2048, res_y=1280)
    with open(os.path.join(REPO_ROOT, "data", "products.json"), "r", encoding="utf-8") as f:
        prods = json.load(f)["products"]

    cols = 10
    dx, dy = 0.36, 0.42
    rows = math.ceil(len(prods) / cols)
    for idx, p in enumerate(prods):
        r = idx // cols
        c = idx % cols
        x = (c - (cols - 1) * 0.5) * dx
        # Put rows stepping upward like tiered display shelves so every single product is unobstructed!
        y = r * dy
        z = r * 0.24
        path = os.path.join(REPO_ROOT, "assets", "products", f"{p['id']}.glb")
        import_and_place(path, (x, y, z))
        # Thin neutral shelf strip under each row
        if c == 0:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, y, z - 0.015))
            shelf = bpy.context.active_object
            shelf.scale = (cols * dx + 0.2, 0.34, 0.03)
            smat = bpy.data.materials.get("ShelfStripMat") or bpy.data.materials.new("ShelfStripMat")
            smat.use_nodes = True
            smat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.42, 0.40, 0.37, 1.0)
            shelf.data.materials.append(smat)

    mid_y = (rows - 1) * dy * 0.5
    mid_z = (rows - 1) * 0.24 * 0.5 + 0.08
    point_camera(scene, (0.0, -4.3, mid_z + 1.55), (0.0, mid_y, mid_z), lens=38.0)
    os.makedirs(OUT_DIR, exist_ok=True)
    scene.render.filepath = os.path.join(OUT_DIR, "products_grid.png")
    bpy.ops.render.render(write_still=True)
    print("Rendered", scene.render.filepath)


def render_props():
    scene = setup_studio(res_x=2048, res_y=1152)
    # Arrange props in 3 clean rows from back (tall) to front (small)
    rows = [
        # Back row (tall fixtures)
        [
            ("assets/props/storage_rack.glb", -5.2),
            ("assets/props/shelf_unit.glb", -2.8),
            ("assets/props/fridge_upright.glb", -0.8),
            ("assets/props/bread_rack.glb", 0.9),
            ("assets/props/door_sliding.glb", 3.1),
            ("assets/props/atm.glb", 5.0),
        ],
        # Middle row (medium fixtures)
        [
            ("assets/props/checkout_counter.glb", -4.4),
            ("assets/props/produce_stand.glb", -1.6),
            ("assets/props/freezer_chest.glb", 0.8),
            ("assets/props/computer_desk.glb", 2.9),
            ("assets/props/endcap.glb", 4.6),
        ],
        # Front row (small props)
        [
            ("assets/props/cart.glb", -4.8),
            ("assets/props/pallet.glb", -3.4),
            ("assets/props/case_box.glb", -2.2),
            ("assets/props/case_box_open.glb", -1.5),
            ("assets/props/basket.glb", -0.8),
            ("assets/props/trash_bin.glb", 0.0),
            ("assets/props/plant_pot.glb", 0.8),
            ("assets/props/mop_bucket.glb", 1.6),
            ("assets/props/wet_floor_sign.glb", 2.4),
            ("assets/props/wall_clock.glb", 3.1),
            ("assets/props/ceiling_light.glb", 4.1),
            ("assets/props/price_tag.glb", 5.1),
        ],
    ]
    row_ys = [3.0, 0.2, -2.1]
    for ry, items in zip(row_ys, rows):
        for rel, rx in items:
            import_and_place(os.path.join(REPO_ROOT, rel), (rx, ry, 0.0))

    # Hang store_sign centered above back row
    import_and_place(os.path.join(REPO_ROOT, "assets/building/store_sign.glb"), (0.0, 3.2, 2.55))

    point_camera(scene, (0.0, -11.6, 4.4), (0.0, 0.5, 1.15), lens=35.0)
    os.makedirs(OUT_DIR, exist_ok=True)
    scene.render.filepath = os.path.join(OUT_DIR, "props.png")
    bpy.ops.render.render(write_still=True)
    print("Rendered", scene.render.filepath)


def render_characters(engine="CYCLES", samples=32):
    scene = setup_studio(res_x=2560, res_y=960, engine=engine, samples=samples)
    with open(os.path.join(REPO_ROOT, "assets/characters/manifest.json"), "r", encoding="utf-8") as f:
        manifest = json.load(f)

    models = manifest["models"]
    idle_base = manifest.get("anims", {}).get("idle", "idle")
    idle_candidates = {idle_base, f"{idle_base}_loop", "idle_loop", "idle"}
    spacing = 0.88
    for idx, res_p in enumerate(models):
        rel = res_p.replace("res://", "")
        x = (idx - (len(models) - 1) * 0.5) * spacing
        # Gentle front 3/4 view angle so faces, outfits, hair, and depth read clearly
        added = import_and_place(
            os.path.join(REPO_ROOT, rel),
            (x, 0.0, 0.0),
            rot_z=0.26 if idx % 2 == 0 else -0.26,
        )
        for o in added:
            if o.type == "ARMATURE" and o.animation_data:
                o.animation_data.action = None
                for tr in o.animation_data.nla_tracks:
                    tr.mute = (tr.name not in idle_candidates)
    scene.frame_set(12)

    span = max(1.0, (len(models) - 1) * spacing + 1.2)
    cam_y = -(span * 1.15)
    point_camera(scene, (0.0, cam_y, 1.28), (0.0, 0.0, 0.90), lens=44.0)
    os.makedirs(OUT_DIR, exist_ok=True)
    scene.render.filepath = os.path.join(OUT_DIR, "characters.png")
    bpy.ops.render.render(write_still=True)
    print("Rendered", scene.render.filepath)


def main():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-characters", action="store_true")
    ap.add_argument("--engine", default="CYCLES", choices=["CYCLES", "BLENDER_EEVEE"])
    ap.add_argument("--samples", type=int, default=32)
    args = ap.parse_args(extra)

    if args.only_characters:
        render_characters(engine=args.engine, samples=args.samples)
    else:
        render_products_grid()
        render_props()
        render_characters(engine=args.engine, samples=args.samples)


if __name__ == "__main__":
    main()
