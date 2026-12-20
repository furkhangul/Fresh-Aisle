#!/usr/bin/env python3
"""Render 128x128 RGBA product thumbnails for all 62 products in assets/products/*.glb
into assets/thumbs/<id>.png with clean 3-point studio lighting and tight 3/4 front framing.

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/blender/render_thumbs.py
"""
import bpy
import json
import math
import os
import sys
from mathutils import Vector

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PRODUCTS_DIR = os.path.join(REPO_ROOT, "assets", "products")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "thumbs")


def setup_scene(res: int = 128, samples: int = 24):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 4

    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.compression = 15

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast" if _has_look("AgX - Medium High Contrast") else "None"
    scene.view_settings.exposure = -0.15

    world = bpy.data.worlds.new("ThumbWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.94, 0.94, 0.96, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    # Clean 3-point studio lighting facing -Y (product front in Blender coords)
    lights = [
        ("KeyLight", (math.radians(56), math.radians(10), math.radians(-24)), 2.6, (1.0, 0.97, 0.93), math.radians(14)),
        ("FillLight", (math.radians(68), math.radians(-8), math.radians(48)), 1.05, (0.88, 0.93, 1.0), math.radians(28)),
        ("RimLight", (math.radians(40), 0.0, math.radians(165)), 1.35, (1.0, 0.97, 0.90), math.radians(10)),
    ]
    for lname, rot, energy, col, angle in lights:
        ldata = bpy.data.lights.new(lname, type="SUN")
        ldata.energy = energy
        ldata.color = col
        ldata.angle = angle
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.rotation_euler = rot
        bpy.context.collection.objects.link(lobj)

    cdata = bpy.data.cameras.new("ThumbCam")
    cdata.lens = 52.0
    cdata.clip_start = 0.005
    cdata.clip_end = 20.0
    cobj = bpy.data.objects.new("ThumbCam", cdata)
    bpy.context.collection.objects.link(cobj)
    scene.camera = cobj
    return scene, cobj


def _has_look(look_name: str) -> bool:
    try:
        scene = bpy.context.scene
        prev = scene.view_settings.look
        scene.view_settings.look = look_name
        scene.view_settings.look = prev
        return True
    except Exception:
        return False


def compute_world_bounds(objs):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for obj in objs:
        if obj.type != "MESH":
            continue
        mw = obj.matrix_world
        for corner in obj.bound_box:
            wc = mw @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
    return mins, maxs


def frame_camera(cam_obj, mins: Vector, maxs: Vector, view_dir: Vector, margin: float = 1.16):
    """Place perspective camera tightly framing all 8 world-space AABB corners."""
    center = (mins + maxs) * 0.5
    vdir = view_dir.normalized()
    # Camera forward is -vdir (camera positioned along +vdir from center)
    quat = (-vdir).to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = quat.to_euler()
    right = quat @ Vector((1.0, 0.0, 0.0))
    up = quat @ Vector((0.0, 1.0, 0.0))
    fwd = quat @ Vector((0.0, 0.0, -1.0))

    # Half-FOV for square 1:1 sensor
    cam_data = cam_obj.data
    tan_half = (cam_data.sensor_width * 0.5) / cam_data.lens

    corners = [
        Vector((x, y, z))
        for x in (mins.x, maxs.x)
        for y in (mins.y, maxs.y)
        for z in (mins.z, maxs.z)
    ]
    dist = 0.05
    for c in corners:
        rel = c - center
        rx = abs(rel.dot(right)) * margin
        ry = abs(rel.dot(up)) * margin
        rz = rel.dot(-fwd)  # positive if corner is closer to camera than center
        need_x = rx / tan_half + rz
        need_y = ry / tan_half + rz
        dist = max(dist, need_x, need_y)

    cam_obj.location = center + vdir * dist


def main():
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    only_missing = "--only-missing" in extra
    id_args = [a for a in extra if not a.startswith("--")]
    only_ids = set(id_args) if id_args else None

    with open(os.path.join(REPO_ROOT, "data", "products.json"), "r", encoding="utf-8") as f:
        products = json.load(f)["products"]

    os.makedirs(OUT_DIR, exist_ok=True)
    scene, cam_obj = setup_scene(res=128, samples=32)

    # 3/4 front-facing view direction: product front (+Z Godot) is -Y in Blender
    view_dir = Vector((0.22, -1.0, 0.28)).normalized()
    cyl_view_dir = Vector((0.08, -1.0, 0.24)).normalized()
    bar_view_dir = Vector((0.20, -0.78, 0.65)).normalized()

    rendered = 0
    for prod in products:
        pid = prod["id"]
        if only_ids is not None and pid not in only_ids:
            continue
        out_path = os.path.join(OUT_DIR, f"{pid}.png")
        if only_missing and os.path.exists(out_path):
            continue
        glb_path = os.path.join(PRODUCTS_DIR, f"{pid}.glb")
        if not os.path.exists(glb_path):
            raise RuntimeError(f"Missing product GLB: {glb_path}")

        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=glb_path)
        bpy.context.view_layer.update()
        added = [o for o in bpy.data.objects if o not in before]
        meshes = [o for o in added if o.type == "MESH"]
        if not meshes:
            raise RuntimeError(f"No mesh imported from {glb_path}")

        mins, maxs = compute_world_bounds(meshes)
        kind = prod["visual"]["kind"]
        if kind in ("bar", "tray"):
            vd = bar_view_dir
        elif kind in ("can", "can_drink", "bottle_s", "bottle_l", "jar", "tub"):
            vd = cyl_view_dir
        else:
            vd = view_dir
        frame_camera(cam_obj, mins, maxs, vd, margin=1.18)

        out_path = os.path.join(OUT_DIR, f"{pid}.png")
        tmp_path = os.path.join(OUT_DIR, f".{pid}.tmp.png")
        scene.render.filepath = tmp_path
        bpy.ops.render.render(write_still=True)
        os.replace(tmp_path, out_path)
        rendered += 1

        # Cleanup imported objects & orphan datablocks
        for obj in added:
            bpy.data.objects.remove(obj, do_unlink=True)
        for m in list(bpy.data.meshes):
            if m.users == 0:
                bpy.data.meshes.remove(m)
        for mat in list(bpy.data.materials):
            if mat.users == 0:
                bpy.data.materials.remove(mat)
        for img in list(bpy.data.images):
            if img.users == 0:
                bpy.data.images.remove(img)

    print(f"Rendered {rendered} thumbnails to {OUT_DIR}")


if __name__ == "__main__":
    main()
