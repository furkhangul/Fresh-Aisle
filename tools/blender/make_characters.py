#!/usr/bin/env python3
"""Generate 12 believable, varied, rigged & animated adult shopper GLBs in
assets/characters/ plus assets/characters/manifest.json.

Built reproducibly from CC0 Quaternius sources:
  - Universal Base Characters [Standard] (CC0 1.0): male/female bases, eyes,
    eyebrows, hairstyles, beard, skin & hair PBR textures.
  - Universal Animation Library [Standard] (CC0 1.0): UAL1_Standard.glb 65-bone
    rig & animations (Idle_Loop, Walk_Loop / Walk_Formal_Loop, PickUp_Table,
    Idle_Talking_Loop).

Each exported GLB adheres strictly to docs/TECH.md §7 & AGY-03:
  - GLB, metres, +Y up, faces +Z (Blender -Y), origin at feet (min Y ≈ 0).
  - Varied adult heights 1.67–1.83 m (within 1.55–1.90 m and 1.75 m ±5%).
  - <= 15,000 triangles, exactly 2 PBR materials (Mat_Body, Mat_Outfit),
    all textures <= 1024x1024.
  - Real 3D sculpted/draped contemporary clothing, footwear, hair & accessories
    (covered inner skin removed so zero clipping occurs during animation).
  - Cleanly retargeted 65-bone skeleton with looping idle_loop, walk_loop
    (~1.2 m/s), pick (~1.2 s reach forward), and talk_loop animations.

Run headless (Blender 5.3):
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
      tools/blender/make_characters.py -- --sources-dir /path/to/downloads
"""

import argparse
import bpy
import bmesh
import json
import math
import os
import sys
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.bvhtree import BVHTree

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "characters")
MANIFEST_HEIGHT = 1.75

DEFAULT_SOURCES_DIR = os.environ.get("FA_DOWNLOADS", os.path.join(REPO_ROOT, ".downloads"))

# ---------------------------------------------------------------------------
# 12 Distinct Adult Neighbourhood Shoppers (6 Women, 6 Men; Ages 22–76)
# ---------------------------------------------------------------------------
CHARACTERS = [
    {
        "id": "customer_01_maya",
        "name": "Maya (26)",
        "gender": "female",
        "height": 1.69,
        "age": 26,
        "body_type": "average_female",
        "face_scale": (1.00, 1.00, 1.00),
        "skin_dark": 0.34,
        "skin_tint": (1.03, 0.96, 0.89),
        "eye_style": "dark_brown",
        "hair": "ubc_long",
        "hair_color": (0.14, 0.09, 0.06),
        "beard": None,
        "top_style": "open_jacket",
        "top_pattern": "woven_cotton",
        "top_color": (0.20, 0.42, 0.32),       # Sage green jacket
        "top_color2": (0.15, 0.33, 0.25),
        "inner_pattern": "woven_cotton",
        "inner_color": (0.92, 0.89, 0.83),     # Warm cream tee
        "inner_color2": (0.86, 0.83, 0.77),
        "bottom_style": "jeans",
        "bottom_pattern": "denim",
        "bottom_color": (0.16, 0.24, 0.39),    # Indigo straight jeans
        "bottom_color2": (0.24, 0.33, 0.49),
        "shoe_style": "ankle_boot",
        "shoe_color": (0.31, 0.19, 0.11),      # Chestnut leather boots
        "sole_color": (0.11, 0.09, 0.08),
        "glasses": None,
        "bag": "tote_shoulder",
        "bag_color": (0.82, 0.77, 0.67),       # Natural canvas grocery tote
        "acc": None,
        "acc_color": (0.26, 0.15, 0.09),
        "walk_source": "Walk_Loop",
    },
    {
        "id": "customer_02_marcus",
        "name": "Marcus (29)",
        "gender": "male",
        "height": 1.82,
        "age": 29,
        "body_type": "tall_lean_male",
        "face_scale": (0.98, 1.00, 1.02),
        "skin_dark": 0.92,
        "skin_tint": (0.88, 0.82, 0.79),
        "eye_style": "dark_brown",
        "hair": "ubc_buzzed",
        "hair_color": (0.06, 0.05, 0.05),
        "beard": None,
        "top_style": "hoodie",
        "top_pattern": "heather_fleece",
        "top_color": (0.54, 0.15, 0.19),       # Deep burgundy hoodie
        "top_color2": (0.42, 0.11, 0.15),
        "inner_pattern": "woven_cotton",
        "inner_color": (0.88, 0.87, 0.84),
        "inner_color2": (0.82, 0.81, 0.78),
        "bottom_style": "chinos",
        "bottom_pattern": "corduroy_chino",
        "bottom_color": (0.19, 0.20, 0.23),    # Charcoal relaxed chinos
        "bottom_color2": (0.15, 0.16, 0.19),
        "shoe_style": "sneaker",
        "shoe_color": (0.90, 0.90, 0.88),      # Clean white sneakers
        "sole_color": (0.64, 0.48, 0.30),      # Gum rubber sole
        "glasses": None,
        "bag": "backpack",
        "bag_color": (0.17, 0.24, 0.30),       # Slate commuter backpack
        "acc": None,
        "acc_color": (0.20, 0.20, 0.20),
        "walk_source": "Walk_Loop",
    },
    {
        "id": "customer_03_elena",
        "name": "Elena (38)",
        "gender": "female",
        "height": 1.67,
        "age": 38,
        "body_type": "petite_curvy_female",
        "face_scale": (1.03, 1.00, 0.98),
        "skin_dark": 0.04,
        "skin_tint": (1.04, 0.99, 0.96),
        "eye_style": "hazel_green",
        "hair": "bob_cut",
        "hair_color": (0.50, 0.20, 0.09),      # Warm copper-auburn bob
        "beard": None,
        "top_style": "open_cardigan",
        "top_pattern": "cable_knit",
        "top_color": (0.78, 0.54, 0.16),       # Warm mustard knit cardigan
        "top_color2": (0.63, 0.42, 0.11),
        "inner_pattern": "floral_blouse",
        "inner_color": (0.94, 0.91, 0.86),     # Ivory patterned blouse
        "inner_color2": (0.72, 0.46, 0.32),
        "bottom_style": "jeans",
        "bottom_pattern": "denim",
        "bottom_color": (0.25, 0.38, 0.56),    # Medium blue denim
        "bottom_color2": (0.35, 0.48, 0.66),
        "shoe_style": "loafer",
        "shoe_color": (0.38, 0.22, 0.13),      # Chestnut leather loafers
        "sole_color": (0.15, 0.11, 0.08),
        "glasses": None,
        "bag": None,
        "bag_color": (0.40, 0.24, 0.14),
        "acc": "scarf",
        "acc_color": (0.88, 0.83, 0.74),       # Cream ribbed knit scarf
        "walk_source": "Walk_Loop",
    },
    {
        "id": "customer_04_arthur",
        "name": "Arthur (72)",
        "gender": "male",
        "height": 1.75,
        "age": 72,
        "body_type": "elderly_male",
        "face_scale": (1.02, 1.01, 0.99),
        "skin_dark": 0.06,
        "skin_tint": (1.02, 0.95, 0.92),
        "eye_style": "grey_blue",
        "hair": "elderly_fringe",
        "hair_color": (0.78, 0.79, 0.81),      # Silver-grey
        "beard": "mustache",
        "top_style": "sweater_collar",
        "top_pattern": "cable_knit",
        "top_color": (0.36, 0.35, 0.24),       # Olive-brown cable-knit sweater
        "top_color2": (0.28, 0.27, 0.18),
        "inner_pattern": "woven_cotton",
        "inner_color": (0.84, 0.90, 0.94),     # Pale-blue collared shirt
        "inner_color2": (0.78, 0.84, 0.89),
        "bottom_style": "chinos",
        "bottom_pattern": "corduroy_chino",
        "bottom_color": (0.58, 0.52, 0.40),    # Warm khaki trousers
        "bottom_color2": (0.50, 0.44, 0.33),
        "shoe_style": "oxford",
        "shoe_color": (0.24, 0.15, 0.09),      # Dark brown leather oxfords
        "sole_color": (0.09, 0.08, 0.07),
        "glasses": "classic_tortoise",
        "bag": None,
        "bag_color": (0.30, 0.22, 0.14),
        "acc": None,
        "acc_color": (0.24, 0.15, 0.09),
        "walk_source": "Walk_Formal_Loop",
    },
    {
        "id": "customer_05_dorothy",
        "name": "Dorothy (76)",
        "gender": "female",
        "height": 1.67,
        "age": 76,
        "body_type": "elderly_female",
        "face_scale": (1.03, 1.01, 0.98),
        "skin_dark": 0.08,
        "skin_tint": (1.02, 0.96, 0.93),
        "eye_style": "grey_blue",
        "hair": "grandma_bun",
        "hair_color": (0.85, 0.86, 0.88),      # Silver-white classic bun
        "beard": None,
        "top_style": "button_cardigan_skirt",
        "top_pattern": "cable_knit",
        "top_color": (0.49, 0.33, 0.54),       # Warm lavender-plum cardigan
        "top_color2": (0.39, 0.25, 0.44),
        "inner_pattern": "floral_blouse",
        "inner_color": (0.94, 0.92, 0.89),     # Cream floral blouse
        "inner_color2": (0.56, 0.36, 0.56),
        "bottom_style": "midi_skirt",
        "bottom_pattern": "woven_cotton",
        "bottom_color": (0.16, 0.21, 0.32),    # Navy draped A-line midi skirt
        "bottom_color2": (0.12, 0.17, 0.27),
        "shoe_style": "loafer",
        "shoe_color": (0.15, 0.17, 0.24),      # Comfortable navy walking flats
        "sole_color": (0.10, 0.10, 0.11),
        "glasses": "round_gold",
        "bag": "handbag",
        "bag_color": (0.35, 0.21, 0.16),       # Warm chestnut handbag
        "acc": None,
        "acc_color": (0.78, 0.66, 0.42),
        "walk_source": "Walk_Formal_Loop",
    },
    {
        "id": "customer_06_kenji",
        "name": "Kenji (24)",
        "gender": "male",
        "height": 1.78,
        "age": 24,
        "body_type": "lean_runner_male",
        "face_scale": (0.99, 0.99, 1.00),
        "skin_dark": 0.16,
        "skin_tint": (1.03, 0.98, 0.86),
        "eye_style": "dark_brown",
        "hair": "ubc_parted",
        "hair_color": (0.06, 0.06, 0.08),      # Sleek jet black
        "beard": None,
        "top_style": "tshirt",
        "top_pattern": "heather_fleece",
        "top_color": (0.13, 0.48, 0.53),       # Teal athletic crewneck tee
        "top_color2": (0.10, 0.39, 0.44),
        "inner_pattern": "woven_cotton",
        "inner_color": (0.90, 0.90, 0.90),
        "inner_color2": (0.85, 0.85, 0.85),
        "bottom_style": "shorts",
        "bottom_pattern": "corduroy_chino",
        "bottom_color": (0.20, 0.22, 0.26),    # Charcoal chino shorts
        "bottom_color2": (0.16, 0.18, 0.21),
        "shoe_style": "sneaker",
        "shoe_color": (0.18, 0.28, 0.42),      # Navy running sneakers
        "sole_color": (0.92, 0.92, 0.90),      # Crisp white runner sole
        "glasses": None,
        "bag": None,
        "bag_color": (0.2, 0.2, 0.2),
        "acc": None,
        "acc_color": (0.2, 0.2, 0.2),
        "walk_source": "Walk_Loop",
    },
    {
        "id": "customer_07_sofia",
        "name": "Sofia (34)",
        "gender": "female",
        "height": 1.71,
        "age": 34,
        "body_type": "average_female",
        "face_scale": (1.01, 1.00, 1.00),
        "skin_dark": 0.42,
        "skin_tint": (1.04, 0.95, 0.84),
        "eye_style": "warm_amber",
        "hair": "ubc_buns",
        "hair_color": (0.13, 0.08, 0.05),      # Deep chestnut twin buns
        "beard": None,
        "top_style": "blouse_34",
        "top_pattern": "woven_cotton",
        "top_color": (0.70, 0.29, 0.19),       # Warm terracotta linen blouse
        "top_color2": (0.59, 0.23, 0.15),
        "inner_pattern": "woven_cotton",
        "inner_color": (0.92, 0.88, 0.80),
        "inner_color2": (0.85, 0.80, 0.72),
        "bottom_style": "wide_cropped",
        "bottom_pattern": "woven_cotton",
        "bottom_color": (0.84, 0.79, 0.70),    # Cream wide-leg linen trousers
        "bottom_color2": (0.77, 0.72, 0.63),
        "shoe_style": "loafer",
        "shoe_color": (0.46, 0.28, 0.16),      # Tan leather loafers
        "sole_color": (0.22, 0.15, 0.10),
        "glasses": None,
        "bag": "crossbody",
        "bag_color": (0.44, 0.25, 0.13),       # Cognac crossbody satchel
        "acc": None,
        "acc_color": (0.36, 0.20, 0.11),
        "walk_source": "Walk_Loop",
    },
    {
        "id": "customer_08_viktor",
        "name": "Viktor (48)",
        "gender": "male",
        "height": 1.83,
        "age": 48,
        "body_type": "broad_sturdy_male",
        "face_scale": (1.03, 1.01, 1.00),
        "skin_dark": 0.10,
        "skin_tint": (1.03, 0.94, 0.89),
        "eye_style": "steel_blue",
        "hair": "beanie_hair",
        "hair_color": (0.22, 0.16, 0.12),      # Dark brown hair & full beard
        "beard": "ubc_beard",
        "top_style": "open_overshirt",
        "top_pattern": "corduroy_chino",
        "top_color": (0.18, 0.29, 0.43),       # Slate-navy canvas work overshirt
        "top_color2": (0.14, 0.22, 0.34),
        "inner_pattern": "heather_fleece",
        "inner_color": (0.68, 0.68, 0.66),     # Heather grey crewneck tee
        "inner_color2": (0.58, 0.58, 0.56),
        "bottom_style": "chinos",
        "bottom_pattern": "corduroy_chino",
        "bottom_color": (0.23, 0.22, 0.20),    # Dark utility work trousers
        "bottom_color2": (0.18, 0.17, 0.16),
        "shoe_style": "work_boot",
        "shoe_color": (0.46, 0.29, 0.14),      # Tan rugged work boots
        "sole_color": (0.14, 0.12, 0.10),
        "glasses": None,
        "bag": None,
        "bag_color": (0.22, 0.22, 0.22),
        "acc": "beanie",
        "acc_color": (0.16, 0.34, 0.23),       # Forest-green knit beanie
        "walk_source": "Walk_Loop",
    },
    {
        "id": "customer_09_amara",
        "name": "Amara (31)",
        "gender": "female",
        "height": 1.74,
        "age": 31,
        "body_type": "tall_graceful_female",
        "face_scale": (0.99, 1.00, 1.01),
        "skin_dark": 0.84,
        "skin_tint": (0.93, 0.84, 0.78),
        "eye_style": "warm_amber",
        "hair": "afro_puff",
        "hair_color": (0.06, 0.05, 0.05),      # Rich natural black curls
        "beard": None,
        "top_style": "trench_coat",
        "top_pattern": "trench_gabardine",
        "top_color": (0.68, 0.55, 0.38),       # Tailored camel trench coat
        "top_color2": (0.58, 0.46, 0.31),
        "inner_pattern": "woven_cotton",
        "inner_color": (0.15, 0.14, 0.16),     # Charcoal turtleneck beneath coat
        "inner_color2": (0.11, 0.10, 0.12),
        "bottom_style": "chinos",
        "bottom_pattern": "woven_cotton",
        "bottom_color": (0.14, 0.14, 0.16),    # Black tailored trousers
        "bottom_color2": (0.10, 0.10, 0.12),
        "shoe_style": "ankle_boot",
        "shoe_color": (0.39, 0.14, 0.16),      # Deep burgundy ankle boots
        "sole_color": (0.10, 0.08, 0.08),
        "glasses": None,
        "bag": "tote_shoulder",
        "bag_color": (0.22, 0.15, 0.11),       # Espresso structured tote
        "acc": "coat_belt",
        "acc_color": (0.56, 0.44, 0.29),
        "walk_source": "Walk_Formal_Loop",
    },
    {
        "id": "customer_10_david",
        "name": "David (56)",
        "gender": "male",
        "height": 1.80,
        "age": 56,
        "body_type": "dad_bod_male",
        "face_scale": (1.03, 1.01, 1.00),
        "skin_dark": 0.28,
        "skin_tint": (1.02, 0.95, 0.87),
        "eye_style": "hazel_green",
        "hair": "ubc_parted",
        "hair_color": (0.36, 0.35, 0.35),      # Salt-and-pepper grey-brown
        "hair_salt_pepper": True,
        "beard": None,
        "top_style": "flannel_shirt",
        "top_pattern": "plaid_flannel",
        "top_color": (0.58, 0.21, 0.16),       # Rust-red & navy plaid flannel
        "top_color2": (0.14, 0.20, 0.33),
        "inner_pattern": "woven_cotton",
        "inner_color": (0.90, 0.89, 0.86),
        "inner_color2": (0.85, 0.84, 0.80),
        "bottom_style": "jeans",
        "bottom_pattern": "denim",
        "bottom_color": (0.25, 0.37, 0.54),    # Relaxed faded blue jeans
        "bottom_color2": (0.36, 0.48, 0.65),
        "shoe_style": "sneaker",
        "shoe_color": (0.34, 0.23, 0.15),      # Brown casual leather sneakers
        "sole_color": (0.86, 0.84, 0.80),
        "glasses": "rect_dark",
        "bag": None,
        "bag_color": (0.25, 0.20, 0.16),
        "acc": None,
        "acc_color": (0.28, 0.17, 0.10),
        "walk_source": "Walk_Loop",
    },
    {
        "id": "customer_11_chloe",
        "name": "Chloe (22)",
        "gender": "female",
        "height": 1.68,
        "age": 22,
        "body_type": "slender_young_female",
        "face_scale": (0.97, 0.99, 1.00),
        "skin_dark": 0.02,
        "skin_tint": (1.05, 1.00, 0.96),
        "eye_style": "bright_green",
        "hair": "high_ponytail",
        "hair_color": (0.76, 0.60, 0.30),      # Warm honey-blonde ponytail
        "beard": None,
        "top_style": "cropped_jacket_dress",
        "top_pattern": "denim",
        "top_color": (0.31, 0.47, 0.66),       # Light-wash cropped denim jacket
        "top_color2": (0.43, 0.59, 0.77),
        "inner_pattern": "breton_stripe",
        "inner_color": (0.86, 0.48, 0.43),     # Coral-rose sundress bodice
        "inner_color2": (0.94, 0.89, 0.85),
        "bottom_style": "sundress_skirt",
        "bottom_pattern": "breton_stripe",
        "bottom_color": (0.86, 0.48, 0.43),    # Flared striped coral sundress skirt
        "bottom_color2": (0.94, 0.89, 0.85),
        "shoe_style": "sneaker",
        "shoe_color": (0.92, 0.91, 0.89),      # Crisp white canvas sneakers
        "sole_color": (0.84, 0.83, 0.80),
        "glasses": None,
        "bag": "backpack_small",
        "bag_color": (0.82, 0.68, 0.40),       # Ochre mini student backpack
        "acc": None,
        "acc_color": (0.80, 0.42, 0.38),
        "walk_source": "Walk_Loop",
    },
    {
        "id": "customer_12_hassan",
        "name": "Hassan (63)",
        "gender": "male",
        "height": 1.77,
        "age": 63,
        "body_type": "stout_uncle_male",
        "face_scale": (1.03, 1.01, 0.99),
        "skin_dark": 0.56,
        "skin_tint": (1.01, 0.91, 0.82),
        "eye_style": "dark_brown",
        "hair": "ubc_buzzed",
        "hair_color": (0.44, 0.43, 0.44),      # Salt-and-pepper grey
        "hair_salt_pepper": True,
        "beard": "ubc_beard_trim",
        "top_style": "puffer_vest",
        "top_pattern": "quilted",
        "top_color": (0.16, 0.34, 0.24),       # Forest-green quilted vest
        "top_color2": (0.12, 0.25, 0.18),
        "inner_pattern": "cable_knit",
        "inner_color": (0.86, 0.81, 0.72),     # Warm cream long-sleeve knit sweater
        "inner_color2": (0.76, 0.71, 0.62),
        "bottom_style": "chinos",
        "bottom_pattern": "corduroy_chino",
        "bottom_color": (0.20, 0.22, 0.25),    # Dark charcoal slacks
        "bottom_color2": (0.16, 0.18, 0.21),
        "shoe_style": "oxford",
        "shoe_color": (0.14, 0.14, 0.15),      # Black leather loafers/oxfords
        "sole_color": (0.08, 0.08, 0.09),
        "glasses": "rect_dark",
        "bag": None,
        "bag_color": (0.22, 0.20, 0.18),
        "acc": None,
        "acc_color": (0.14, 0.13, 0.13),
        "walk_source": "Walk_Formal_Loop",
    },
]

# ---------------------------------------------------------------------------
# Image & Procedural PBR Atlas Engine (NumPy)
# ---------------------------------------------------------------------------
_SRC_IMG_CACHE = {}


def load_png_np(path, target_size=None):
    key = (path, target_size)
    if key in _SRC_IMG_CACHE:
        return _SRC_IMG_CACHE[key].copy()
    img = bpy.data.images.load(path, check_existing=False)
    if target_size is not None and (img.size[0] != target_size[0] or img.size[1] != target_size[1]):
        img.scale(target_size[0], target_size[1])
    w, h = img.size[0], img.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    arr = arr.reshape((h, w, 4))
    bpy.data.images.remove(img)
    _SRC_IMG_CACHE[key] = arr
    return arr.copy()


def np_to_blender_image(name, arr, colorspace="sRGB"):
    h, w, _ = arr.shape
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    flat = np.clip(arr, 0.0, 1.0).astype(np.float32).ravel()
    img.pixels.foreach_set(flat)
    img.pack()
    return img


def resize_np_box(arr, new_h, new_w):
    h, w, c = arr.shape
    if h == new_h and w == new_w:
        return arr.copy()
    if h % new_h == 0 and w % new_w == 0:
        fy, fx = h // new_h, w // new_w
        return arr.reshape(new_h, fy, new_w, fx, c).mean(axis=(1, 3))
    ys = np.linspace(0, h - 1, new_h)
    xs = np.linspace(0, w - 1, new_w)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)
    wy = (ys - y0)[:, None, None]
    wx = (xs - x0)[None, :, None]
    return (
        arr[y0[:, None], x0[None, :]] * (1 - wy) * (1 - wx)
        + arr[y1[:, None], x0[None, :]] * wy * (1 - wx)
        + arr[y0[:, None], x1[None, :]] * (1 - wy) * wx
        + arr[y1[:, None], x1[None, :]] * wy * wx
    ).astype(np.float32)


def height_to_normal(height_map, strength=1.35):
    gy = np.roll(height_map, -1, axis=0) - np.roll(height_map, 1, axis=0)
    gx = np.roll(height_map, -1, axis=1) - np.roll(height_map, 1, axis=1)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.ones((height_map.shape[0], height_map.shape[1], 4), dtype=np.float32)
    out[:, :, 0] = nx * inv_len * 0.5 + 0.5
    out[:, :, 1] = ny * inv_len * 0.5 + 0.5
    out[:, :, 2] = nz * inv_len * 0.5 + 0.5
    return out


def recolor_eye(eye_rgba, style):
    out = eye_rgba.copy()
    rgb = out[:, :, :3]
    h, w, _ = out.shape
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.sqrt(((xx - w * 0.495) / (w * 0.5)) ** 2 + ((yy - h * 0.505) / (h * 0.5)) ** 2)
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    iris_mask = (dist > 0.08) & (dist < 0.22) & (lum > 0.06) & (lum < 0.72) & (sat > 0.05)

    palettes = {
        "dark_brown": (0.28, 0.16, 0.09),
        "warm_amber": (0.58, 0.34, 0.12),
        "hazel_green": (0.34, 0.44, 0.22),
        "bright_green": (0.20, 0.52, 0.30),
        "grey_blue": (0.34, 0.47, 0.58),
        "steel_blue": (0.22, 0.42, 0.62),
    }
    target = np.array(palettes.get(style, (0.34, 0.20, 0.10)), dtype=np.float32)
    norm_lum = np.clip(lum / 0.32, 0.25, 1.85)
    for c in range(3):
        out[:, :, c] = np.where(iris_mask, np.clip(target[c] * norm_lum, 0.0, 1.0), out[:, :, c])
    return out


def apply_face_age_detail(skin_rgba, age):
    if age < 50:
        return skin_rgba
    out = skin_rgba.copy()
    h, w, _ = out.shape
    strength = np.clip((age - 48.0) / 30.0, 0.0, 1.0)
    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    v = yy / float(h)
    face_mask = (u < 0.38) & (v > 0.62)
    nl_l = np.exp(-(((u - 0.145) / 0.011) ** 2 + ((v - 0.765) / 0.024) ** 2))
    nl_r = np.exp(-(((u - 0.225) / 0.011) ** 2 + ((v - 0.765) / 0.024) ** 2))
    fh = (
        np.exp(-(((u - 0.185) / 0.055) ** 2))
        * np.exp(-(((v - 0.895) / 0.020) ** 2))
        * (0.5 + 0.5 * np.sin((v - 0.87) * 420.0))
    )
    crease = np.clip((nl_l + nl_r) * 0.10 + fh * 0.04, 0.0, 0.14) * strength
    for c in range(3):
        out[:, :, c] = np.where(face_mask, out[:, :, c] * (1.0 - crease), out[:, :, c])
    return np.clip(out, 0.0, 1.0)


def tint_hair_tex(hair_rgba, color, salt_pepper=False, seed=0):
    out = hair_rgba.copy()
    lum = 0.299 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.114 * out[:, :, 2]
    shade = np.clip(lum / 0.62, 0.18, 1.42)
    col = np.array(color, dtype=np.float32)
    if salt_pepper:
        rng = np.random.default_rng(seed)
        h, w, _ = out.shape
        # Smooth strand-aligned anisotropic noise: fine across U (strands),
        # elongated along V (strand length), bilinearly resized to eliminate blocks.
        low_h = max(4, h // 48)
        low_w = max(8, w // 3)
        med_h = max(8, h // 18)
        med_w = max(12, w // 6)
        raw_v = rng.normal(0.0, 1.0, (low_h, low_w)).astype(np.float32)
        raw_m = rng.normal(0.0, 1.0, (med_h, med_w)).astype(np.float32)
        streaks = (
            0.65 * resize_np_box(raw_v[:, :, None], h, w)[:, :, 0]
            + 0.35 * resize_np_box(raw_m[:, :, None], h, w)[:, :, 0]
        )
        streaks = np.clip(0.5 + 0.28 * streaks, 0.0, 1.0)
        lum_mod = np.clip((lum - 0.12) / 0.68, 0.25, 1.0)
        silver_mix = np.clip((streaks - 0.46) / 0.34, 0.0, 1.0) * 0.42 * lum_mod
        silver = np.array([0.82, 0.83, 0.85], dtype=np.float32)
        for c in range(3):
            base_c = col[c] * (1.0 - silver_mix) + silver[c] * silver_mix
            out[:, :, c] = np.clip(base_c * shade, 0.0, 1.0)
    else:
        for c in range(3):
            out[:, :, c] = np.clip(col[c] * shade, 0.0, 1.0)
    out[:, :, 3] = 1.0
    return out


def build_body_atlas(spec, ubc_tex_dir):
    """Build 1024x1024 Albedo + 512x512 Normal + 512x512 Roughness for Mat_Body."""
    is_m = spec["gender"] == "male"
    skin_l_p = os.path.join(
        ubc_tex_dir,
        "T_Superhero_Male_Ligh.png" if is_m else "T_Superhero_Female_Light_BaseColor.png",
    )
    skin_d_p = os.path.join(
        ubc_tex_dir,
        "T_Superhero_Male_Dark.png" if is_m else "T_Superhero_Female_Dark_BaseColor.png",
    )
    skin_n_p = os.path.join(
        ubc_tex_dir,
        "T_Superhero_Male_Normal.png" if is_m else "T_Superhero_Female_Normal.png",
    )
    skin_r_p = os.path.join(
        ubc_tex_dir,
        "T_Superhero_Male_Roughness.png" if is_m else "T_Superhero_Female_Roughness.png",
    )
    eye_c_p = os.path.join(ubc_tex_dir, "T_Eye_Brown.png")
    eye_n_p = os.path.join(ubc_tex_dir, "T_Eye_Normal.png")
    h1_c_p = os.path.join(ubc_tex_dir, "T_Hair_1_BaseColor.png")
    h1_n_p = os.path.join(ubc_tex_dir, "T_Hair_1_Normal.png")
    h2_c_p = os.path.join(ubc_tex_dir, "T_Hair_2_BaseColor.png")
    h2_n_p = os.path.join(ubc_tex_dir, "T_Hair_2_Normal.png")

    alb = np.full((1024, 1024, 4), 0.5, dtype=np.float32)
    alb[:, :, 3] = 1.0

    sk_l = load_png_np(skin_l_p, (640, 640))
    sk_d = load_png_np(skin_d_p, (640, 640))
    w_d = float(spec["skin_dark"])
    skin = sk_l * (1.0 - w_d) + sk_d * w_d
    tint = np.array(spec["skin_tint"], dtype=np.float32)
    skin[:, :, :3] = np.clip(skin[:, :, :3] * tint[None, None, :], 0.0, 1.0)
    skin = apply_face_age_detail(skin, spec["age"])
    alb[384:1024, 0:640] = skin

    eye = recolor_eye(load_png_np(eye_c_p, (256, 256)), spec["eye_style"])
    alb[640:896, 640:896] = eye

    seed = abs(hash(spec["id"])) % 10000
    sp = bool(spec.get("hair_salt_pepper", False))
    h1 = tint_hair_tex(load_png_np(h1_c_p, (384, 384)), spec["hair_color"], sp, seed)
    h2 = tint_hair_tex(load_png_np(h2_c_p, (384, 384)), spec["hair_color"], sp, seed + 17)
    alb[0:384, 0:384] = h1
    alb[0:384, 384:768] = h2

    nrm = np.empty((512, 512, 4), dtype=np.float32)
    nrm[:, :, 0] = 0.5
    nrm[:, :, 1] = 0.5
    nrm[:, :, 2] = 1.0
    nrm[:, :, 3] = 1.0
    sk_n = load_png_np(skin_n_p, (320, 320))
    yy, xx = np.mgrid[0:320, 0:320]
    face_m = ((xx / 320.0) < 0.40) & ((yy / 320.0) > 0.60)
    flat_n = np.array([0.5, 0.5, 1.0, 1.0], dtype=np.float32)
    sk_n = np.where(face_m[:, :, None], sk_n * 0.85 + flat_n * 0.15, sk_n * 0.35 + flat_n * 0.65)
    nrm[192:512, 0:320] = sk_n
    nrm[320:448, 320:448] = load_png_np(eye_n_p, (128, 128))
    nrm[0:192, 0:192] = load_png_np(h1_n_p, (192, 192))
    nrm[0:192, 192:384] = load_png_np(h2_n_p, (192, 192))

    rgh = np.full((512, 512, 4), 0.62, dtype=np.float32)
    rgh[:, :, 3] = 1.0
    sk_r = load_png_np(skin_r_p, (320, 320))
    sk_r_val = np.clip(sk_r[:, :, 0] * 0.35 + 0.42, 0.52, 0.74)
    for c in range(3):
        rgh[192:512, 0:320, c] = sk_r_val
    rgh[320:448, 320:448, :3] = 0.12
    rgh[0:192, 0:384, :3] = 0.54

    cid = spec["id"]
    return (
        np_to_blender_image(f"{cid}_body_alb", alb, "sRGB"),
        np_to_blender_image(f"{cid}_body_nrm", nrm, "Non-Color"),
        np_to_blender_image(f"{cid}_body_rgh", rgh, "Non-Color"),
    )


def make_fabric_tile(size, pattern, c1, c2, seed=0):
    rng = np.random.default_rng(seed)
    h = w = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / float(w)
    v = yy / float(h)
    col1 = np.array(c1, dtype=np.float32)
    col2 = np.array(c2, dtype=np.float32)

    alb = np.ones((h, w, 4), dtype=np.float32)
    alb[:, :, :3] = col1[None, None, :]
    # Smooth low-frequency variation only (no high-entropy per-pixel white noise)
    coarse_lo = rng.normal(0.0, 1.0, (max(4, h // 32), max(4, w // 32))).astype(np.float32)
    coarse = resize_np_box(coarse_lo[:, :, None], h, w)[:, :, 0]
    med_lo = rng.normal(0.0, 1.0, (max(8, h // 12), max(8, w // 12))).astype(np.float32)
    soft_grain = resize_np_box(med_lo[:, :, None], h, w)[:, :, 0]
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    rgh = np.full((h, w), 0.80, dtype=np.float32)

    if pattern == "woven_cotton":
        warp = np.sin(u * 2.0 * math.pi * 24.0)
        weft = np.sin(v * 2.0 * math.pi * 24.0)
        weave = 0.5 * (warp * weft)
        alb[:, :, :3] = np.clip(col1 * (1.0 + 0.025 * weave[:, :, None] + 0.020 * coarse[:, :, None]), 0, 1)
        hmap = 0.5 + 0.14 * weave + 0.03 * soft_grain
        rgh[:] = 0.82
    elif pattern == "heather_fleece":
        fine = np.sin(u * 2.0 * math.pi * 16.0) * np.sin(v * 2.0 * math.pi * 14.0)
        fleck = np.clip(soft_grain * 0.14, -0.06, 0.06)
        mix = np.clip(0.5 + 0.30 * coarse + fleck, 0.0, 1.0)[:, :, None]
        alb[:, :, :3] = np.clip(col1 * (1 - 0.24 * mix) + col2 * (0.24 * mix) + 0.015 * fine[:, :, None], 0, 1)
        hmap = 0.5 + 0.12 * fine + 0.05 * soft_grain
        rgh[:] = 0.88
    elif pattern == "cable_knit":
        rib = np.sin(u * 2.0 * math.pi * 10.0)
        stitch = np.sin(v * 2.0 * math.pi * 16.0 + rib * 0.8)
        knit = 0.65 * rib + 0.35 * stitch
        m = np.clip(0.5 + 0.22 * knit, 0, 1)[:, :, None]
        alb[:, :, :3] = np.clip(col2 * (1 - m) + col1 * m + 0.018 * coarse[:, :, None], 0, 1)
        hmap = 0.5 + 0.24 * knit + 0.03 * soft_grain
        rgh[:] = 0.90
    elif pattern == "denim":
        twill = np.sin((u + v) * 2.0 * math.pi * 18.0)
        slub = np.sin(v * 2.0 * math.pi * 10.0) * 0.25 + coarse * 0.42
        mix = np.clip(0.28 + 0.10 * twill + 0.10 * slub, 0.0, 1.0)[:, :, None]
        alb[:, :, :3] = np.clip(col1 * (1 - mix) + col2 * mix + 0.012 * soft_grain[:, :, None], 0, 1)
        hmap = 0.5 + 0.18 * twill + 0.03 * soft_grain
        rgh[:] = 0.84
    elif pattern == "corduroy_chino":
        wale = np.sin(u * 2.0 * math.pi * 12.0)
        weft = np.sin(v * 2.0 * math.pi * 20.0) * 0.22
        m = np.clip(0.5 + 0.15 * wale, 0, 1)[:, :, None]
        alb[:, :, :3] = np.clip(col2 * (1 - m) + col1 * m + 0.018 * coarse[:, :, None], 0, 1)
        hmap = 0.5 + 0.18 * wale + 0.05 * weft + 0.02 * soft_grain
        rgh[:] = 0.84
    elif pattern == "plaid_flannel":
        sx = (np.sin(u * 2 * math.pi * 6.0) > 0.15).astype(np.float32)
        sy = (np.sin(v * 2 * math.pi * 6.0) > 0.15).astype(np.float32)
        thin_x = (np.abs(np.sin(u * 2 * math.pi * 6.0 + 1.5)) > 0.94).astype(np.float32)
        thin_y = (np.abs(np.sin(v * 2 * math.pi * 6.0 + 1.5)) > 0.94).astype(np.float32)
        blend = 0.5 * (sx + sy)
        accent = np.clip(thin_x + thin_y, 0.0, 1.0)
        cream = np.array([0.86, 0.81, 0.72], dtype=np.float32)
        base = col1 * (1 - blend[:, :, None]) + col2 * blend[:, :, None]
        base = base * (1 - 0.55 * accent[:, :, None]) + cream * (0.55 * accent[:, :, None])
        weave = np.sin(u * 2.0 * math.pi * 20.0) * np.sin(v * 2.0 * math.pi * 20.0)
        alb[:, :, :3] = np.clip(base * (1.0 + 0.02 * weave[:, :, None] + 0.018 * coarse[:, :, None]), 0, 1)
        hmap = 0.5 + 0.12 * weave + 0.03 * soft_grain
        rgh[:] = 0.87
    elif pattern == "breton_stripe":
        stripe = np.clip(0.5 + 0.5 * np.tanh((np.sin(v * 2 * math.pi * 10.0) - 0.30) * 14.0), 0.0, 1.0)[:, :, None]
        weave = np.sin(u * 2.0 * math.pi * 20.0) * np.sin(v * 2.0 * math.pi * 20.0)
        base = col1 * (1 - stripe) + col2 * stripe
        alb[:, :, :3] = np.clip(base * (1.0 + 0.02 * weave[:, :, None]), 0, 1)
        hmap = 0.5 + 0.11 * weave + 0.02 * soft_grain
        rgh[:] = 0.81
    elif pattern == "floral_blouse":
        gx = (u * 12.0) % 1.0 - 0.5
        gy = (v * 12.0) % 1.0 - 0.5
        r2 = gx * gx + gy * gy
        dot = np.clip((0.034 - r2) / 0.012, 0.0, 1.0)[:, :, None]
        weave = np.sin(u * 2.0 * math.pi * 18.0) * np.sin(v * 2.0 * math.pi * 18.0)
        base = col1 * (1 - 0.65 * dot) + col2 * (0.65 * dot)
        alb[:, :, :3] = np.clip(base * (1.0 + 0.018 * weave[:, :, None]), 0, 1)
        hmap = 0.5 + 0.09 * weave + 0.02 * soft_grain
        rgh[:] = 0.76
    elif pattern == "quilted":
        baffle = 0.5 - 0.5 * np.cos(v * 2.0 * math.pi * 6.0)
        seam = np.exp(-((baffle) / 0.09) ** 2)
        alb[:, :, :3] = np.clip(col1 * (0.88 + 0.14 * baffle[:, :, None]) * (1 - 0.18 * seam[:, :, None]), 0, 1)
        hmap = 0.25 + 0.68 * baffle
        rgh[:] = 0.52 + 0.18 * seam
    elif pattern == "trench_gabardine":
        twill = np.sin((u + 0.7 * v) * 2.0 * math.pi * 16.0)
        alb[:, :, :3] = np.clip(col1 * (1.0 + 0.02 * twill[:, :, None] + 0.018 * coarse[:, :, None]), 0, 1)
        hmap = 0.5 + 0.11 * twill + 0.02 * soft_grain
        rgh[:] = 0.68
    elif pattern == "leather":
        grain = coarse * 0.55 + soft_grain * 0.25
        alb[:, :, :3] = np.clip(col1 * (1.0 + 0.04 * grain[:, :, None]), 0, 1)
        hmap = 0.5 + 0.12 * grain
        rgh[:] = 0.40 + 0.07 * np.clip(grain, -0.5, 0.5)
    elif pattern == "canvas":
        weave = np.sin(u * 2.0 * math.pi * 14.0) * np.sin(v * 2.0 * math.pi * 14.0)
        alb[:, :, :3] = np.clip(col1 * (1.0 + 0.008 * weave[:, :, None] + 0.012 * coarse[:, :, None]), 0, 1)
        hmap = 0.5 + 0.04 * weave + 0.02 * soft_grain
        rgh[:] = 0.86
    elif pattern == "rubber":
        alb[:, :, :3] = np.clip(col1 * (1.0 + 0.020 * soft_grain[:, :, None]), 0, 1)
        hmap = 0.5 + 0.06 * soft_grain
        rgh[:] = 0.72
    elif pattern == "metal_frame":
        alb[:, :, :3] = np.clip(col1 * (1.0 + 0.03 * coarse[:, :, None]), 0, 1)
        hmap = 0.5 + 0.03 * coarse
        rgh[:] = 0.22

    return alb, hmap, rgh


OUTFIT_TILES = {
    "top": (0.015, 0.515, 0.485, 0.985),        # 512x512 top-left
    "bottom": (0.515, 0.515, 0.985, 0.985),     # 512x512 top-right
    "inner": (0.015, 0.265, 0.235, 0.485),      # 256x256 mid-0
    "shoe": (0.265, 0.265, 0.485, 0.485),       # 256x256 mid-1
    "sole": (0.515, 0.265, 0.735, 0.485),       # 256x256 mid-2
    "bag": (0.765, 0.265, 0.985, 0.485),        # 256x256 mid-3
    "acc": (0.015, 0.015, 0.235, 0.235),        # 256x256 bot-0
    "frame": (0.265, 0.015, 0.485, 0.235),      # 256x256 bot-1
    "trim": (0.765, 0.015, 0.985, 0.235),       # 256x256 bot-3
}


def build_outfit_atlas(spec):
    seed = abs(hash(spec["id"])) % 10000
    alb = np.ones((1024, 1024, 4), dtype=np.float32)
    hmap = np.full((512, 512), 0.5, dtype=np.float32)
    rgh = np.full((512, 512, 4), 0.80, dtype=np.float32)
    rgh[:, :, 3] = 1.0

    def place(y0, x0, sz, pat, c1, c2, s_off):
        a, hm, rg = make_fabric_tile(sz, pat, c1, c2, seed + s_off)
        alb[y0 : y0 + sz, x0 : x0 + sz] = a
        hy0, hx0, hsz = y0 // 2, x0 // 2, sz // 2
        hmap[hy0 : hy0 + hsz, hx0 : hx0 + hsz] = resize_np_box(hm[:, :, None], hsz, hsz)[:, :, 0]
        r_rs = resize_np_box(rg[:, :, None], hsz, hsz)[:, :, 0]
        for c in range(3):
            rgh[hy0 : hy0 + hsz, hx0 : hx0 + hsz, c] = r_rs

    place(512, 0, 512, spec["top_pattern"], spec["top_color"], spec["top_color2"], 1)
    place(512, 512, 512, spec["bottom_pattern"], spec["bottom_color"], spec["bottom_color2"], 2)
    place(256, 0, 256, spec["inner_pattern"], spec["inner_color"], spec["inner_color2"], 3)

    shoe_pat = "canvas" if spec["shoe_style"] == "sneaker" else "leather"
    place(256, 256, 256, shoe_pat, spec["shoe_color"], spec["shoe_color"], 4)
    place(256, 512, 256, "rubber", spec["sole_color"], spec["sole_color"], 5)

    bag_pat = "leather" if spec["bag"] in ("handbag", "crossbody") else "canvas"
    place(256, 768, 256, bag_pat, spec["bag_color"], spec["bag_color"], 6)

    acc_pat = "cable_knit" if spec["acc"] in ("scarf", "beanie") else "leather"
    acc_c = spec["acc_color"]
    place(0, 0, 256, acc_pat, acc_c, tuple(v * 0.82 for v in acc_c), 7)

    frame_cols = {
        "classic_tortoise": (0.28, 0.14, 0.06),
        "round_gold": (0.78, 0.63, 0.28),
        "rect_dark": (0.12, 0.13, 0.15),
    }
    f_col = frame_cols.get(spec["glasses"], (0.68, 0.56, 0.28))
    place(0, 256, 256, "metal_frame", f_col, f_col, 8)

    trim_c = tuple(max(0.0, v * 0.84) for v in spec["top_color"])
    place(0, 768, 256, "cable_knit", trim_c, tuple(v * 0.85 for v in trim_c), 10)

    nrm = height_to_normal(hmap, strength=1.35)
    cid = spec["id"]
    return (
        np_to_blender_image(f"{cid}_out_alb", alb, "sRGB"),
        np_to_blender_image(f"{cid}_out_nrm", nrm, "Non-Color"),
        np_to_blender_image(f"{cid}_out_rgh", rgh, "Non-Color"),
    )


def make_pbr_material(name, img_alb, img_nrm, img_rgh):
    mat = bpy.data.materials.new(name=name)
    mat.use_backface_culling = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = 0.0

    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = img_alb
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])

    t_rgh = nt.nodes.new("ShaderNodeTexImage")
    t_rgh.image = img_rgh
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = img_nrm
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.80
    nt.links.new(t_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def standardize_single_uv(mesh):
    """Ensure mesh has EXACTLY ONE UV layer named 'UVMap' (prevents UV mismatch on join!)."""
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    # Keep index 0, remove all extra UVMap.001.. layers
    while len(mesh.uv_layers) > 1:
        mesh.uv_layers.remove(mesh.uv_layers[-1])
    mesh.uv_layers[0].name = "UVMap"
    mesh.uv_layers.active_index = 0
    mesh.uv_layers[0].active_render = True


def remap_uv_box(mesh, u0, v0, u1, v1):
    standardize_single_uv(mesh)
    uv_layer = mesh.uv_layers[0]
    du, dv = u1 - u0, v1 - v0
    for d in uv_layer.data:
        u = max(0.0, min(1.0, d.uv.x))
        v = max(0.0, min(1.0, d.uv.y))
        d.uv.x = u0 + u * du
        d.uv.y = v0 + v * dv


def _assign_face_uv_in_tile(uv_layer, face, coords_uv, tile_key):
    u0, v0, u1, v1 = OUTFIT_TILES[tile_key]
    du, dv = u1 - u0, v1 - v0
    us = [c[0] for c in coords_uv]
    vs = [c[1] for c in coords_uv]
    off_u = math.floor(min(us))
    off_v = math.floor(min(vs))
    for loop, (tu, tv) in zip(face.loops, coords_uv):
        fu = max(0.005, min(0.995, tu - off_u))
        fv = max(0.005, min(0.995, tv - off_v))
        loop[uv_layer].uv = (u0 + fu * du, v0 + fv * dv)


def project_garment_uvs(bm, tile_key, scale=2.4):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        coords = []
        for loop in f.loops:
            p = loop.vert.co
            if az >= ax and az >= ay:
                coords.append((p.x * scale, p.y * scale))
            elif ay >= ax:
                coords.append((p.x * scale, p.z * scale))
            else:
                coords.append((p.y * scale, p.z * scale))
        _assign_face_uv_in_tile(uv_layer, f, coords, tile_key)


# ---------------------------------------------------------------------------
# Body Proportion Sculpting (De-superhero + Natural Everyday Adult Builds)
# ---------------------------------------------------------------------------
def smooth_gauss(val, center, width):
    return math.exp(-(((val - center) / width) ** 2))


def deform_point_for_body(p, spec):
    x, y, z = p.x, p.y, p.z
    is_m = spec["gender"] == "male"
    bt = spec["body_type"]
    head_z = 1.69 if is_m else 1.64

    # 1. Subtle face/head shape variation (consistent across head, eyes, brows, hair, beard)
    if z > (1.53 if is_m else 1.49):
        w_head = min(1.0, max(0.0, (z - (1.53 if is_m else 1.49)) / 0.06))
        fsx, fsy, fsz = spec.get("face_scale", (1.0, 1.0, 1.0))
        x = x * (1.0 + (fsx - 1.0) * w_head)
        y = y * (1.0 + (fsy - 1.0) * w_head)
        z = head_z + (z - head_z) * (1.0 + (fsz - 1.0) * w_head)
        return Vector((x, y, z))

    # 2. De-superhero everyday adult torso, shoulder & arm softening (keeps joints aligned!)
    in_torso = math.exp(-((max(0.0, abs(x) - 0.17) / 0.10) ** 2))
    w_shld = smooth_gauss(z, 1.44, 0.10) * smooth_gauss(abs(x), 0.21, 0.08)
    w_waist = smooth_gauss(z, 1.12, 0.16) * in_torso
    w_chest = smooth_gauss(z, 1.33, 0.13) * in_torso
    w_hips = smooth_gauss(z, 0.96, 0.14) * in_torso
    w_belly = smooth_gauss(z, 1.08, 0.15) * in_torso * max(0.0, min(1.0, (-y + 0.04) / 0.14))

    # Universally soften superhero male traps/deltoids & bulky muscular arms into realistic adult arms
    if is_m:
        z -= 0.015 * w_shld
        x *= 1.0 - 0.055 * w_chest
        # Slim superhero biceps/triceps/forearms smoothly around arm centerline (y=0.068, z=1.452)
        if abs(x) > 0.20 and abs(x) < 0.66 and z > 1.25:
            w_arm = min(1.0, (abs(x) - 0.20) / 0.08) * min(1.0, (0.66 - abs(x)) / 0.06)
            arm_slim = 0.20 if bt in ("elderly_male", "lean_runner_male", "tall_lean_male") else 0.13
            cy, cz = 0.068, 1.448
            y = cy + (y - cy) * (1.0 - arm_slim * w_arm)
            z = cz + (z - cz) * (1.0 - arm_slim * w_arm)

    if bt == "tall_lean_male":
        x *= 1.0 - 0.06 * w_chest
        y *= 1.0 - 0.04 * w_chest
    elif bt == "lean_runner_male":
        x *= 1.0 - 0.08 * w_chest - 0.04 * w_waist
        y *= 1.0 - 0.06 * w_chest
    elif bt == "broad_sturdy_male":
        x *= 1.0 + 0.07 * w_waist + 0.05 * w_hips
        y -= 0.024 * w_belly
    elif bt == "dad_bod_male":
        x *= 1.0 - 0.03 * w_chest + 0.10 * w_waist + 0.06 * w_hips
        y -= 0.038 * w_belly
    elif bt == "stout_uncle_male":
        x *= 1.0 - 0.02 * w_chest + 0.12 * w_waist + 0.07 * w_hips
        y -= 0.044 * w_belly
    elif bt == "elderly_male":
        x *= 1.0 - 0.09 * w_chest + 0.07 * w_waist
        z -= 0.018 * w_shld
        y -= 0.028 * w_belly
    elif bt == "petite_curvy_female":
        x *= 1.0 + 0.05 * w_hips + 0.04 * w_waist
        y += 0.006 * w_hips
    elif bt == "elderly_female":
        x *= 1.0 + 0.12 * w_waist + 0.06 * w_hips
        y -= 0.022 * w_belly
    elif bt == "slender_young_female":
        x *= 1.0 - 0.04 * w_hips - 0.03 * w_chest
    elif bt == "tall_graceful_female":
        x *= 1.0 - 0.03 * w_hips

    return Vector((x, y, z))


def apply_body_deformation(obj, spec):
    for v in obj.data.vertices:
        v.co = deform_point_for_body(v.co, spec)
    obj.data.update()


# ---------------------------------------------------------------------------
# Tailored 3D Garment, Skirt, Footwear & Accessory Builders
# ---------------------------------------------------------------------------
def build_bvh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def bmesh_to_obj(name, bm, mat, arm):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    standardize_single_uv(mesh)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def bisect_keep_region(bm, planes):
    for pt, keep_n in planes:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        if not geom:
            break
        bmesh.ops.bisect_plane(
            bm,
            geom=geom,
            plane_co=pt,
            plane_no=keep_n,
            clear_inner=True,
            clear_outer=False,
        )


def cut_neck_opening(bm, is_m, v_neck=False):
    """Remove ONLY head & neck polygons and smooth neckline boundary into a clean collar curve."""
    y_neck = 0.025 if is_m else 0.018
    r_neck = 0.095 if is_m else 0.080
    z_base_front = 1.455 if is_m else 1.418
    z_base_back = 1.505 if is_m else 1.472

    to_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z > (1.545 if is_m else 1.505):
            to_del.append(f)
            continue
        dx = c.x
        dy = c.y - y_neck
        rad = math.sqrt(dx * dx + dy * dy)
        t_front = max(0.0, min(1.0, (0.04 - c.y) / 0.14))
        z_cut = z_base_back * (1.0 - t_front) + z_base_front * t_front
        if v_neck and c.y < 0.01:
            v_dip = max(0.0, 1.0 - abs(c.x) / 0.080) * 0.085
            z_cut -= v_dip
        if rad < r_neck and c.z > z_cut:
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    # Smooth the resulting collar boundary loop gently so there are zero sawtooth collar edges!
    for _ in range(4):
        bverts = [v for v in bm.verts if v.is_boundary and v.co.z > (1.36 if is_m else 1.33) and abs(v.co.x) < 0.14]
        bset = set(bverts)
        npos = {}
        for v in bverts:
            bn = [e.other_vert(v) for e in v.link_edges if e.other_vert(v) in bset]
            if len(bn) == 2:
                npos[v] = v.co.lerp((bn[0].co + bn[1].co) * 0.5, 0.55)
        for v, co in npos.items():
            v.co = co


def build_garment_shell(name, body_obj, body_bvh, mat, arm, planes, tile_key, is_m,
                        cut_neck=False, v_neck=False,
                        ease=0.017, min_clear=0.010, smooth_steps=16,
                        straighten_torso=True, waist_ease=0.012, flare_bottom=0.0,
                        z_bottom=0.88, z_waist=1.12, sleeve_x=0.22,
                        open_front=False, open_gap_base=0.036, open_gap_top=0.052,
                        quilt_amp=0.0, is_pants=False, uv_scale=2.5, decimate_ratio=0.55):
    """Duplicate body_obj (preserving 100% EXACT Quaternius skin weights!), weld UV seams,
    cut crisp collar/sleeve/hem borders, de-muscle & drape into real 3D clothing."""
    # Duplicate body_obj so vertex_groups and exact deform weights are preserved 1:1!
    obj = body_obj.copy()
    obj.data = body_obj.data.copy()
    obj.name = name
    for mod in list(obj.modifiers):
        obj.modifiers.remove(mod)
    bpy.context.collection.objects.link(obj)
    standardize_single_uv(obj.data)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # CRITICAL: weld any split UV-seam vertices so ONLY real garment edges are boundaries!
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0006)

    bisect_keep_region(bm, planes)
    if cut_neck:
        cut_neck_opening(bm, is_m, v_neck=v_neck)

    if open_front:
        # Cleanly bisect the front center opening along two crisp vertical/V planes (no jagged face steps!)
        # Split front region smoothly: delete faces strictly between x = -gap and +gap, then straighten edge
        to_del = []
        for f in bm.faces:
            c = f.calc_center_median()
            if c.y < 0.01:
                t = max(0.0, min(1.0, (c.z - z_bottom) / max(0.05, 1.45 - z_bottom)))
                gap = open_gap_base + (open_gap_top - open_gap_base) * (t ** 1.2)
                if abs(c.x) < gap:
                    to_del.append(f)
        if to_del:
            bmesh.ops.delete(bm, geom=to_del, context="FACES")
        # Snap front open boundary vertices onto exact smooth vertical placket curves!
        for v in bm.verts:
            if v.is_boundary and v.co.y < 0.0 and abs(v.co.x) < 0.11 and v.co.z > z_bottom + 0.015 and v.co.z < 1.42:
                t = max(0.0, min(1.0, (v.co.z - z_bottom) / max(0.05, 1.45 - z_bottom)))
                gap = open_gap_base + (open_gap_top - open_gap_base) * (t ** 1.2)
                sgn = 1.0 if v.co.x >= 0 else -1.0
                v.co.x = sgn * gap

    # Drop any isolated tiny fragments
    bm.verts.ensure_lookup_table()
    if len(bm.faces) == 0:
        bm.free()
        bpy.data.objects.remove(obj, do_unlink=True)
        return None

    # Inflate & drape smoothly into relaxed fabric silhouette
    bm.normal_update()
    for v in bm.verts:
        p = v.co.copy()
        extra = 0.0
        if not is_pants and abs(p.x) < sleeve_x:
            t_low = max(0.0, min(1.0, (1.30 - p.z) / max(0.05, 1.30 - z_bottom)))
            extra += waist_ease * smooth_gauss(p.z, z_waist, 0.16)
            extra += flare_bottom * (t_low ** 1.25)
            if quilt_amp > 0.0:
                extra += quilt_amp * (0.5 - 0.5 * math.cos((p.z - z_bottom) * 2.0 * math.pi * 6.0 / max(0.05, 1.44 - z_bottom)))
        elif is_pants:
            t_leg = max(0.0, min(1.0, (0.94 - p.z) / 0.80))
            extra += flare_bottom * t_leg
        v.co += v.normal * (ease + extra)

    # De-concavity across front sternum / abs / waist so tops hang naturally like real cloth
    if straighten_torso and not is_pants:
        z_bins = {}
        for v in bm.verts:
            if abs(v.co.x) < sleeve_x * 0.92 and v.co.z < 1.42:
                z_bins.setdefault(round(v.co.z, 2), []).append(v)
        for bz, vs in z_bins.items():
            front_ys = [v.co.y for v in vs if v.co.y < -0.02 and abs(v.co.x) < 0.12]
            if len(front_ys) >= 4:
                y_front_env = sorted(front_ys)[max(0, len(front_ys) // 6)]
                for v in vs:
                    if v.co.y < 0.01 and abs(v.co.x) < 0.095:
                        w_c = max(0.0, 1.0 - abs(v.co.x) / 0.095)
                        target_y = y_front_env + 0.008 * (1.0 - w_c)
                        if v.co.y > target_y:
                            v.co.y = v.co.y * (1.0 - 0.72 * w_c) + target_y * (0.72 * w_c)

    # Relax leg cylinders slightly on trousers so knees/calves read as tailored fabric
    if is_pants:
        for v in bm.verts:
            if 0.14 < v.co.z < 0.80:
                side = 1.0 if v.co.x >= 0 else -1.0
                cx = side * 0.114
                cy = 0.068
                dx, dy = v.co.x - cx, v.co.y - cy
                r = math.sqrt(dx * dx + dy * dy)
                min_r = 0.064 + 0.024 * ((v.co.z - 0.14) / 0.66) + flare_bottom * 0.45
                if r > 1e-4 and r < min_r:
                    sc = min_r / r
                    v.co.x = cx + dx * sc
                    v.co.y = cy + dy * sc

    # Taubin-like Laplacian smoothing (preserves volume, removes all muscle ridges!)
    boundary_verts = {v for v in bm.verts if v.is_boundary}
    for it in range(smooth_steps):
        new_pos = {}
        for v in bm.verts:
            nbrs = [e.other_vert(v) for e in v.link_edges]
            if not nbrs:
                continue
            if v in boundary_verts:
                bnbrs = [n for n in nbrs if n in boundary_verts]
                if len(bnbrs) == 2:
                    avg = (bnbrs[0].co + bnbrs[1].co) * 0.5
                    new_pos[v] = v.co.lerp(avg, 0.35)
            else:
                avg = sum((n.co for n in nbrs), Vector()) / len(nbrs)
                lam = 0.50 if it % 2 == 0 else -0.22
                new_pos[v] = v.co + (avg - v.co) * lam
        for v, co in new_pos.items():
            v.co = co

        if it % 3 == 2 or it == smooth_steps - 1:
            bm.normal_update()
            for v in bm.verts:
                loc, nrm, idx, dist = body_bvh.find_nearest(v.co)
                if loc is not None:
                    signed = (v.co - loc).dot(nrm)
                    if signed < min_clear:
                        v.co = loc + nrm * min_clear

    # Crisp turned-in hem & cuff rims (skip upper neckline so collar band sits razor-clean without dark sawtooth!)
    bm.normal_update()
    z_skip_neck = 1.38 if is_m else 1.34
    b_edges = [
        e for e in bm.edges
        if e.is_boundary and not (cut_neck and e.verts[0].co.z > z_skip_neck and e.verts[1].co.z > z_skip_neck and abs(e.verts[0].co.x) < 0.15)
    ]
    if b_edges:
        res = bmesh.ops.extrude_edge_only(bm, edges=b_edges)
        ext_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        for v in ext_verts:
            loc, nrm, idx, dist = body_bvh.find_nearest(v.co)
            if loc is not None:
                v.co = v.co - nrm * min(0.010, max(0.004, dist * 0.65))
        for f in bm.faces:
            f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    project_garment_uvs(bm, tile_key, scale=uv_scale)
    bm.to_mesh(obj.data)
    bm.free()

    standardize_single_uv(obj.data)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True

    if decimate_ratio < 0.99:
        dec = obj.modifiers.new(name="Dec", type="DECIMATE")
        dec.ratio = decimate_ratio
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=dec.name)

    return obj


def build_pleated_skirt(name, body_obj, body_bvh, mat, arm, z_top, z_bot,
                        flare=0.14, pleats=14, pleat_amp=0.007, hip_extra=0.025,
                        tile_key="bottom", uv_scale=2.2):
    vs = [v.co for v in body_obj.data.vertices if abs(v.co.x) < 0.28]
    waist_pts = [p for p in vs if abs(p.z - z_top) < 0.045]
    hip_pts = [p for p in vs if abs(p.z - 0.94) < 0.055]
    if not waist_pts or not hip_pts:
        return None

    wx = max(abs(p.x) for p in waist_pts) + hip_extra * 0.75
    wy_f = min(p.y for p in waist_pts) - hip_extra * 0.75
    wy_b = max(p.y for p in waist_pts) + hip_extra * 0.75
    wcy = 0.5 * (wy_f + wy_b)
    wry = 0.5 * (wy_b - wy_f)

    hx = max(abs(p.x) for p in hip_pts) + hip_extra
    hy_f = min(p.y for p in hip_pts) - hip_extra
    hy_b = max(p.y for p in hip_pts) + hip_extra
    hcy = 0.5 * (hy_f + hy_b)
    hry = 0.5 * (hy_b - hy_f)

    bm = bmesh.new()
    n_seg = 40
    n_rings = 14
    rings = []
    for ri in range(n_rings + 1):
        t = ri / float(n_rings)
        z = z_top * (1.0 - t) + z_bot * t
        if z >= 0.93:
            u = max(0.0, min(1.0, (z_top - z) / max(0.01, z_top - 0.93)))
            su = u * u * (3 - 2 * u)
            rx = wx * (1 - su) + hx * su
            ry = wry * (1 - su) + hry * su
            cy = wcy * (1 - su) + hcy * su
            p_amp = pleat_amp * 0.2 * su
        else:
            u = (0.93 - z) / max(0.01, 0.93 - z_bot)
            rx = hx + flare * (u ** 1.05)
            ry = hry + flare * 0.92 * (u ** 1.05)
            cy = hcy + 0.010 * u
            p_amp = pleat_amp * (0.2 + 0.8 * u)

        ring = []
        for si in range(n_seg):
            ang = 2.0 * math.pi * si / float(n_seg)
            wave = 1.0 + (p_amp / max(0.08, rx)) * math.sin(ang * pleats)
            ring.append(bm.verts.new((math.cos(ang) * rx * wave, cy + math.sin(ang) * ry * wave, z)))
        rings.append(ring)

    for ri in range(n_rings):
        r0, r1 = rings[ri], rings[ri + 1]
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))

    hem_inner = []
    for v in rings[-1]:
        ang = math.atan2(v.co.y - hcy, v.co.x)
        hem_inner.append(bm.verts.new((v.co.x - math.cos(ang) * 0.014,
                                       v.co.y - math.sin(ang) * 0.014,
                                       v.co.z + 0.012)))
    for si in range(n_seg):
        sn = (si + 1) % n_seg
        bm.faces.new((rings[-1][si], rings[-1][sn], hem_inner[sn], hem_inner[si]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    project_garment_uvs(bm, tile_key, scale=uv_scale)
    obj = bmesh_to_obj(name, bm, mat, arm)

    for bname in ("pelvis", "spine_01", "thigh_l", "thigh_r", "calf_l", "calf_r"):
        obj.vertex_groups.new(name=bname)
    vg_pelvis = obj.vertex_groups["pelvis"]
    vg_tl = obj.vertex_groups["thigh_l"]
    vg_tr = obj.vertex_groups["thigh_r"]
    vg_cl = obj.vertex_groups["calf_l"]
    vg_cr = obj.vertex_groups["calf_r"]

    def _smoothstep01(t):
        t = max(0.0, min(1.0, t))
        return t * t * (3.0 - 2.0 * t)

    for v in obj.data.vertices:
        z, x = v.co.z, v.co.x
        t_leg = max(0.0, min(1.0, (0.95 - z) / 0.28))
        s_lr = _smoothstep01((x + 0.11) / 0.22)
        w_p = 1.0 - 0.72 * t_leg
        w_l = 0.72 * t_leg * s_lr
        w_r = 0.72 * t_leg * (1.0 - s_lr)
        w_cl = 0.0
        w_cr = 0.0
        if z < 0.60:
            t_calf = _smoothstep01((0.60 - z) / (0.60 - 0.43))
            c_blend = 0.35 * t_calf
            w_cl = c_blend * s_lr
            w_cr = c_blend * (1.0 - s_lr)
            rem = 1.0 - c_blend
            w_p *= rem
            w_l *= rem
            w_r *= rem
        tot = w_p + w_l + w_r + w_cl + w_cr
        w_p, w_l, w_r, w_cl, w_cr = (w / tot for w in (w_p, w_l, w_r, w_cl, w_cr))
        vg_pelvis.add([v.index], w_p, "REPLACE")
        if w_l > 0.001:
            vg_tl.add([v.index], w_l, "REPLACE")
        if w_r > 0.001:
            vg_tr.add([v.index], w_r, "REPLACE")
        if w_cl > 0.001:
            vg_cl.add([v.index], w_cl, "REPLACE")
        if w_cr > 0.001:
            vg_cr.add([v.index], w_cr, "REPLACE")

    return obj


def add_bm_ellipsoid(bm, center, radii, tile_key, segs=12, rings=8, rot_euler=None):
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=radii, verts=verts)
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    uv_layer = bm.loops.layers.uv.verify()
    for f in new_faces:
        f.smooth = True
        coords = [(lp.vert.co.x * 3.0, lp.vert.co.z * 3.0) for lp in f.loops]
        _assign_face_uv_in_tile(uv_layer, f, coords, tile_key)
    return [v for v in bm.verts if v not in prev_verts]


def add_bm_box(bm, center, size, tile_key, bevel=0.0, rot_euler=None):
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=size, verts=verts)
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * 0.35),
                        segments=2, affect="EDGES", clamp_overlap=True)
    new_verts = [v for v in bm.verts if v not in prev_verts]
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=new_verts)
    bmesh.ops.translate(bm, vec=center, verts=new_verts)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    uv_layer = bm.loops.layers.uv.verify()
    for f in new_faces:
        f.smooth = True
        coords = [(lp.vert.co.x * 2.8 + lp.vert.co.y * 1.4, lp.vert.co.z * 2.8) for lp in f.loops]
        _assign_face_uv_in_tile(uv_layer, f, coords, tile_key)
    return new_verts


def add_bm_torus_ring(bm, center, rx, ry, tube_r, tile_key, segs=24, tube_segs=8,
                      z_slope_front=0.0, rot_euler=None):
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    rings = []
    for i in range(segs):
        a = 2.0 * math.pi * i / float(segs)
        ca, sa = math.cos(a), math.sin(a)
        cx, cy = ca * rx, sa * ry
        cz = z_slope_front * max(0.0, -sa)
        ring = []
        for j in range(tube_segs):
            b = 2.0 * math.pi * j / float(tube_segs)
            cb, sb = math.cos(b), math.sin(b)
            ring.append(bm.verts.new((cx + ca * tube_r * cb, cy + sa * tube_r * cb, cz + tube_r * sb)))
        rings.append(ring)
    for i in range(segs):
        r0, r1 = rings[i], rings[(i + 1) % segs]
        for j in range(tube_segs):
            jn = (j + 1) % tube_segs
            bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
    new_verts = [v for v in bm.verts if v not in prev_verts]
    if rot_euler is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot_euler, "XYZ").to_matrix(), verts=new_verts)
    bmesh.ops.translate(bm, vec=center, verts=new_verts)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    uv_layer = bm.loops.layers.uv.verify()
    for f in new_faces:
        f.smooth = True
        coords = [(lp.vert.co.x * 4.0 + lp.vert.co.y * 2.0, lp.vert.co.z * 4.0) for lp in f.loops]
        _assign_face_uv_in_tile(uv_layer, f, coords, tile_key)
    return new_verts


def add_bm_projected_ribbon_strap(bm, waypoints, target_bvh, tile_key,
                                  half_width=0.016, thickness=0.006, offset=0.007,
                                  samples=28):
    """Build a body-hugging flat ribbon strap projected onto target_bvh (+offset)."""
    prev_verts = set(bm.verts)
    prev_faces = set(bm.faces)
    pts = [Vector(p) for p in waypoints]
    if len(pts) < 2:
        return []
    # Resample smooth Catmull-Rom-like spline along waypoints
    def _sample_poly(t):
        seg_f = t * (len(pts) - 1)
        i = min(len(pts) - 2, int(seg_f))
        f = seg_f - i
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(len(pts) - 1, i + 2)]
        f2 = f * f
        f3 = f2 * f
        return 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * f
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * f2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * f3
        )

    centers = []
    normals = []
    for k in range(samples):
        p = _sample_poly(k / float(samples - 1))
        # Cast ray inward from outside toward torso axis (0, 0.03, p.z) so we
        # always hit the OUTER garment shell (never turned-in hems or inner folds).
        axis_pt = Vector((0.0, 0.03, p.z))
        out_dir = p - axis_pt
        hit = None
        if out_dir.length > 1e-4:
            out_dir.normalize()
            ray_orig = axis_pt + out_dir * 0.55
            loc, nrm, _, _ = target_bvh.ray_cast(ray_orig, -out_dir, 0.60)
            if loc is not None and nrm.length > 1e-5:
                n = nrm.normalized()
                if n.dot(out_dir) < 0.0:
                    n = -n
                hit = (loc, n)
        if hit is None:
            loc, nrm, _, _ = target_bvh.find_nearest(p)
            if loc is not None and nrm.length > 1e-5:
                n = nrm.normalized()
                fallback_out = loc - axis_pt
                if fallback_out.length > 1e-4 and n.dot(fallback_out) < 0.0:
                    n = -n
                hit = (loc, n)
        if hit is not None:
            loc, n = hit
            centers.append(loc + n * (offset + thickness * 0.5))
            normals.append(n)
        else:
            centers.append(p)
            normals.append(Vector((0.0, -1.0, 0.0)))

    rings = []
    half_t = thickness * 0.5
    for k, (c, n) in enumerate(zip(centers, normals)):
        if k == 0:
            tan = (centers[1] - c).normalized()
        elif k == len(centers) - 1:
            tan = (c - centers[-2]).normalized()
        else:
            tan = (centers[k + 1] - centers[k - 1]).normalized()
        side = tan.cross(n)
        if side.length < 1e-5:
            side = tan.cross(Vector((0.0, 0.0, 1.0)))
        side.normalize()
        # Flat rectangular ribbon cross-section (4 verts)
        v0 = bm.verts.new(c - side * half_width - n * half_t)
        v1 = bm.verts.new(c + side * half_width - n * half_t)
        v2 = bm.verts.new(c + side * half_width + n * half_t)
        v3 = bm.verts.new(c - side * half_width + n * half_t)
        rings.append((v0, v1, v2, v3))

    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for j in range(4):
            jn = (j + 1) % 4
            bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))

    new_faces = [f for f in bm.faces if f not in prev_faces]
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    uv_layer = bm.loops.layers.uv.verify()
    for f in new_faces:
        f.smooth = True
        coords = [(lp.vert.co.x * 4.0 + lp.vert.co.y * 2.0, lp.vert.co.z * 4.0) for lp in f.loops]
        _assign_face_uv_in_tile(uv_layer, f, coords, tile_key)
    return [v for v in bm.verts if v not in prev_verts]


def build_sculpted_shoes(name, body_obj, mat, arm, shoe_style):
    bm = bmesh.new()
    foot_verts = [v.co for v in body_obj.data.vertices if v.co.z < 0.125]
    sole_h = 0.022 if shoe_style in ("sneaker", "work_boot") else 0.014
    collar_h = (
        0.19 if shoe_style == "work_boot"
        else 0.17 if shoe_style == "ankle_boot"
        else 0.105 if shoe_style == "sneaker"
        else 0.082
    )

    side_groups = []
    for side in (-1.0, 1.0):
        pts = [p for p in foot_verts if (p.x * side) > 0.01]
        cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
        half_w = 0.5 * (max(p.x for p in pts) - min(p.x for p in pts)) + 0.008
        y_toe = min(p.y for p in pts) - 0.012
        y_heel = max(p.y for p in pts) + 0.010
        ankle_pts = [v.co for v in body_obj.data.vertices if 0.11 < v.co.z < 0.16 and (v.co.x * side) > 0.01]
        ax = sum(p.x for p in ankle_pts) / len(ankle_pts)
        ay = sum(p.y for p in ankle_pts) / len(ankle_pts)
        ar = max(0.042, 0.5 * (max(p.x for p in ankle_pts) - min(p.x for p in ankle_pts)) + 0.010)

        n_seg = 22
        s_verts_start = set(bm.verts)
        sole_rings = []
        cy = 0.5 * (y_toe + y_heel)
        ry = 0.5 * (y_heel - y_toe)
        for z_s, rad_m in [(0.000, 1.00), (sole_h * 0.55, 1.02), (sole_h, 0.99)]:
            ring = []
            for i in range(n_seg):
                a = 2.0 * math.pi * i / float(n_seg)
                ca, sa = math.cos(a), math.sin(a)
                w_scale = 0.80 if sa > 0 else 1.02
                ring.append(bm.verts.new((cx + ca * half_w * w_scale * rad_m, cy + sa * ry * rad_m, z_s)))
            sole_rings.append(ring)
        c_bot = bm.verts.new((cx, cy, 0.0))
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            bm.faces.new((c_bot, sole_rings[0][inext], sole_rings[0][i]))
        for ri in range(len(sole_rings) - 1):
            r0, r1 = sole_rings[ri], sole_rings[ri + 1]
            for i in range(n_seg):
                inext = (i + 1) % n_seg
                bm.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
        sole_faces = [f for f in bm.faces if all(v not in s_verts_start for v in f.verts)]
        uv_layer = bm.loops.layers.uv.verify()
        for f in sole_faces:
            f.smooth = True
            coords = [(lp.vert.co.x * 3.0, lp.vert.co.y * 3.0) for lp in f.loops]
            _assign_face_uv_in_tile(uv_layer, f, coords, "sole")

        u_start_faces = set(bm.faces)
        upper_specs = [
            (sole_h - 0.002, cx, cy, half_w * 0.95, ry * 0.96, 0.78),
            (sole_h + 0.024, cx, cy + 0.008, half_w * 0.91, ry * 0.88, 0.76),
            (sole_h + 0.048, (cx + ax) * 0.5, ay - 0.024, half_w * 0.78, 0.084, 0.84),
            (min(collar_h, 0.105), ax, ay + 0.002, ar * 1.06, ar * 1.12, 0.96),
        ]
        if collar_h > 0.11:
            upper_specs.append((collar_h, ax, ay + 0.003, ar * 1.10, ar * 1.14, 0.98))

        u_rings = []
        for uz, ux, uy, urx, ury, heel_t in upper_specs:
            ring = []
            for i in range(n_seg):
                a = 2.0 * math.pi * i / float(n_seg)
                ca, sa = math.cos(a), math.sin(a)
                ws = heel_t if sa > 0 else 1.0
                dz = -0.015 * (1.0 - abs(sa)) if (uz == upper_specs[-1][0] and shoe_style in ("loafer", "oxford", "sneaker")) else 0.0
                ring.append(bm.verts.new((ux + ca * urx * ws, uy + sa * ury, uz + dz)))
            u_rings.append(ring)
        for ri in range(len(u_rings) - 1):
            r0, r1 = u_rings[ri], u_rings[ri + 1]
            for i in range(n_seg):
                inext = (i + 1) % n_seg
                bm.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
        c_top = bm.verts.new((ax, ay, collar_h - 0.015))
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            bm.faces.new((u_rings[-1][i], u_rings[-1][inext], c_top))

        if shoe_style in ("sneaker", "work_boot", "ankle_boot", "oxford"):
            add_bm_ellipsoid(
                bm, (ax, ay - 0.045, sole_h + 0.052),
                (half_w * 0.38, 0.042, 0.020), "shoe", segs=10, rings=6,
                rot_euler=(0.48, 0.0, 0.0),
            )

        upper_faces = [f for f in bm.faces if f not in u_start_faces]
        for f in upper_faces:
            f.smooth = True
            coords = [(lp.vert.co.x * 3.5 + lp.vert.co.y * 2.5, lp.vert.co.z * 3.5) for lp in f.loops]
            _assign_face_uv_in_tile(uv_layer, f, coords, "shoe")

        side_groups.append((side, [v for v in bm.verts if v not in s_verts_start]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    side_indices = [(s, [v.index for v in vs]) for s, vs in side_groups]
    obj = bmesh_to_obj(name, bm, mat, arm)

    for bn in ("foot_l", "ball_l", "calf_l", "foot_r", "ball_r", "calf_r"):
        obj.vertex_groups.new(name=bn)
    for side, v_idxs in side_indices:
        suf = "l" if side > 0 else "r"
        vg_f = obj.vertex_groups[f"foot_{suf}"]
        vg_b = obj.vertex_groups[f"ball_{suf}"]
        vg_c = obj.vertex_groups[f"calf_{suf}"]
        for vi in v_idxs:
            p = obj.data.vertices[vi].co
            if p.z > 0.125:
                t_c = max(0.0, min(1.0, (p.z - 0.115) / 0.07))
                vg_c.add([vi], t_c, "REPLACE")
                vg_f.add([vi], 1.0 - t_c, "REPLACE")
            else:
                t_b = max(0.0, min(1.0, (-p.y - 0.025) / 0.065))
                vg_b.add([vi], t_b, "REPLACE")
                vg_f.add([vi], 1.0 - t_b, "REPLACE")
    return obj


def build_tailored_details(name, spec, body_obj, mat, arm, outer_objs=None):
    bm = bmesh.new()
    is_m = spec["gender"] == "male"
    z_neck = 1.500 if is_m else 1.460
    r_neck = 0.076 if is_m else 0.062
    y_neck = 0.024 if is_m else 0.017
    groups = []

    top_s = spec["top_style"]
    def front_y_at(z_q, pad=0.026):
        ys = [v.co.y for v in body_obj.data.vertices if abs(v.co.z - z_q) < 0.03 and abs(v.co.x) < 0.08 and v.co.y < 0.0]
        return (min(ys) if ys else -0.115) - pad

    if top_s == "hoodie":
        hv = []
        hv += add_bm_torus_ring(bm, (0.0, y_neck + 0.008, z_neck - 0.018),
                                r_neck + 0.034, r_neck + 0.042, 0.024, "top",
                                segs=24, tube_segs=8, z_slope_front=-0.032)
        hv += add_bm_ellipsoid(bm, (0.0, y_neck + 0.105, z_neck - 0.032),
                               (0.115, 0.065, 0.065), "top", segs=14, rings=8,
                               rot_euler=(0.35, 0.0, 0.0))
        y_ds = front_y_at(z_neck - 0.12, pad=0.036)
        for side in (-1.0, 1.0):
            hv += add_bm_box(bm, (side * 0.032, y_ds, z_neck - 0.125),
                             (0.007, 0.007, 0.125), "inner", bevel=0.002,
                             rot_euler=(0.06, 0.0, side * 0.04))
        y_pk = front_y_at(1.03, pad=0.036)
        hv += add_bm_box(bm, (0.0, y_pk, 1.03), (0.21, 0.024, 0.115), "trim", bevel=0.010)
        groups.append(("spine_03", hv))
    elif top_s in ("open_jacket", "open_overshirt", "trench_coat", "cropped_jacket_dress"):
        lv = []
        # Crisp folded collar hugging neckline cleanly
        lv += add_bm_torus_ring(bm, (0.0, y_neck + 0.008, z_neck - 0.014),
                                r_neck + 0.024, r_neck + 0.028, 0.016, "top",
                                segs=24, tube_segs=7, z_slope_front=-0.028)
        if top_s == "trench_coat":
            vs_w = [v.co for v in body_obj.data.vertices if abs(v.co.z - 1.03) < 0.04 and abs(v.co.x) < 0.25]
            wx = max(abs(p.x) for p in vs_w) + 0.042
            wy_f, wy_b = min(p.y for p in vs_w) - 0.042, max(p.y for p in vs_w) + 0.038
            bv = add_bm_torus_ring(bm, (0.0, 0.5 * (wy_f + wy_b), 1.03),
                                   wx, 0.5 * (wy_b - wy_f), 0.016, "acc", segs=28, tube_segs=6)
            bv += add_bm_box(bm, (0.0, wy_f - 0.012, 1.03), (0.040, 0.012, 0.034), "frame", bevel=0.003)
            groups.append(("spine_01", bv))
        groups.append(("spine_03", lv))
    elif top_s == "sweater_collar":
        cv = []
        cv += add_bm_torus_ring(bm, (0.0, y_neck + 0.006, z_neck + 0.008),
                                r_neck + 0.018, r_neck + 0.022, 0.014, "inner",
                                segs=24, tube_segs=7, z_slope_front=-0.026)
        for side in (-1.0, 1.0):
            cv += add_bm_box(bm, (side * 0.040, y_neck - 0.072, z_neck - 0.014),
                             (0.038, 0.011, 0.032), "inner", bevel=0.003,
                             rot_euler=(0.35, side * 0.15, side * 0.42))
        cv += add_bm_torus_ring(bm, (0.0, y_neck + 0.006, z_neck - 0.016),
                                r_neck + 0.028, r_neck + 0.032, 0.015, "trim",
                                segs=24, tube_segs=7, z_slope_front=-0.026)
        groups.append(("spine_03", cv))
    elif top_s == "flannel_shirt":
        fv = []
        fv += add_bm_torus_ring(bm, (0.0, y_neck + 0.006, z_neck - 0.010),
                                r_neck + 0.026, r_neck + 0.030, 0.017, "top",
                                segs=24, tube_segs=7, z_slope_front=-0.032)
        for side in (-1.0, 1.0):
            fv += add_bm_box(bm, (side * 0.044, y_neck - 0.082, z_neck - 0.022),
                             (0.040, 0.012, 0.034), "top", bevel=0.003,
                             rot_euler=(0.35, side * 0.15, side * 0.42))
        for bz in (1.35, 1.25, 1.15, 1.05):
            fv += add_bm_ellipsoid(bm, (0.0, front_y_at(bz, pad=0.032), bz), (0.007, 0.005, 0.007), "frame", segs=8, rings=6)
        groups.append(("spine_03", fv))
    elif top_s in ("open_cardigan", "button_cardigan_skirt"):
        cv = []
        cv += add_bm_torus_ring(bm, (0.0, y_neck + 0.006, z_neck - 0.014),
                                r_neck + 0.024, r_neck + 0.028, 0.014, "trim",
                                segs=24, tube_segs=6, z_slope_front=-0.028)
        if top_s == "button_cardigan_skirt":
            for bz in (1.31, 1.22, 1.13, 1.05):
                cv += add_bm_ellipsoid(bm, (0.0, front_y_at(bz, pad=0.034), bz), (0.008, 0.005, 0.008), "frame", segs=8, rings=6)
        groups.append(("spine_03", cv))
    elif top_s == "puffer_vest":
        pv = []
        pv += add_bm_torus_ring(bm, (0.0, y_neck + 0.005, z_neck - 0.010),
                                r_neck + 0.024, r_neck + 0.028, 0.016, "inner",
                                segs=24, tube_segs=7, z_slope_front=-0.022)
        pv += add_bm_torus_ring(bm, (0.0, y_neck + 0.005, z_neck - 0.006),
                                r_neck + 0.036, r_neck + 0.042, 0.024, "top",
                                segs=24, tube_segs=7, z_slope_front=-0.018)
        groups.append(("spine_03", pv))
    elif top_s in ("tshirt", "blouse_34"):
        tv = add_bm_torus_ring(bm, (0.0, y_neck + 0.004, z_neck - 0.018),
                               r_neck + 0.026, r_neck + 0.030, 0.015, "trim",
                               segs=24, tube_segs=7, z_slope_front=-0.028)
        groups.append(("spine_03", tv))

    # Cozy knit scarf
    if spec["acc"] == "scarf":
        sv = []
        sv += add_bm_torus_ring(bm, (0.0, y_neck + 0.002, z_neck + 0.008),
                                r_neck + 0.044, r_neck + 0.048, 0.028, "acc",
                                segs=24, tube_segs=8, z_slope_front=-0.012)
        sv += add_bm_box(bm, (0.050, -0.148, z_neck - 0.140),
                         (0.068, 0.020, 0.22), "acc", bevel=0.008,
                         rot_euler=(0.14, -0.05, 0.08))
        groups.append(("spine_03", sv))

    # Sleek OPEN HOLLOW Eyeglasses (NO opaque lens discs — expressive eyes stay 100% readable!)
    if spec["glasses"] is not None:
        gv = []
        eye_obj = bpy.data.objects.get("Eyes")
        if eye_obj:
            epts = [eye_obj.matrix_world @ v.co for v in eye_obj.data.vertices]
            z_e = 0.5 * (min(p.z for p in epts) + max(p.z for p in epts))
            y_g = min(p.y for p in epts) - 0.015
            ex = 0.5 * (max(p.x for p in epts) - min(p.x for p in epts)) * 0.66
        else:
            z_e, y_g, ex = (1.699 if is_m else 1.656), (-0.125 if is_m else -0.120), 0.034

        is_round = spec["glasses"] == "round_gold"
        rx = 0.020 if is_round else 0.023
        rz = 0.0185 if is_round else 0.014
        tube = 0.0022 if is_round else 0.0026
        for side in (-1.0, 1.0):
            cx = side * ex
            gv += add_bm_torus_ring(
                bm, (cx, y_g, z_e), rx, rz, tube, "frame",
                segs=20, tube_segs=6, rot_euler=(math.pi * 0.5, 0.0, 0.0),
            )
            gv += add_bm_box(
                bm, (side * (ex + rx + 0.003), y_g + 0.060, z_e + 0.002),
                (0.0028, 0.122, 0.0032), "frame", bevel=0.0008,
            )
        gv += add_bm_box(bm, (0.0, y_g - 0.001, z_e + 0.004),
                         (ex * 2.0 - rx * 1.9, 0.0028, 0.0030), "frame", bevel=0.0008)
        groups.append(("Head", gv))

    # Build BVH of outer garment surface (for flush backpacks & body-hugging straps)
    outer_src_objs = [o for o in (outer_objs or []) if o is not None] or [body_obj]
    bm_outer = bmesh.new()
    for oo in outer_src_objs:
        if any(tag in oo.name for tag in ("_top", "_inner", "_coat_skirt")):
            bm_outer.from_mesh(oo.data)
    if len(bm_outer.faces) == 0:
        bm_outer.from_mesh(body_obj.data)
    outer_bvh = BVHTree.FromBMesh(bm_outer)
    bm_outer.free()

    # Clean, well-proportioned everyday bags
    bag = spec["bag"]
    if bag in ("backpack", "backpack_small"):
        bv = []
        sc = 0.74 if bag == "backpack_small" else 0.96
        depth = 0.12 * sc
        bz = 1.24 if is_m else 1.21
        # Measure actual outer back surface around backpack height/width
        back_ys = []
        for oo in outer_src_objs:
            if any(tag in oo.name for tag in ("_top", "_inner")):
                for v in oo.data.vertices:
                    if abs(v.co.z - bz) < 0.12 and abs(v.co.x) < 0.10 and v.co.y > 0.0:
                        back_ys.append(v.co.y)
        if not back_ys:
            back_ys = [v.co.y for v in body_obj.data.vertices if abs(v.co.z - bz) < 0.12 and abs(v.co.x) < 0.10 and v.co.y > 0.0]
        y_back = sorted(back_ys)[int(len(back_ys) * 0.85)] if back_ys else (0.16 if is_m else 0.13)
        by = y_back + 0.5 * depth - 0.018
        bv += add_bm_box(bm, (0.0, by, bz), (0.27 * sc, depth, 0.35 * sc), "bag", bevel=0.030)
        bv += add_bm_box(bm, (0.0, by + 0.060 * sc, bz - 0.055 * sc),
                         (0.20 * sc, 0.038 * sc, 0.14 * sc), "bag", bevel=0.012)
        # Body-hugging projected flat ribbon shoulder straps
        sx_off = 0.125 if is_m else 0.105
        for side in (-1.0, 1.0):
            wps = [
                (side * sx_off * 0.78, y_back - 0.01, bz + 0.15 * sc),
                (side * sx_off, 0.04, bz + 0.22),
                (side * (sx_off + 0.015), -0.14, bz + 0.11),
                (side * (sx_off + 0.030), -0.13, bz - 0.06),
                (side * (sx_off + 0.025), 0.03, bz - 0.15 * sc),
                (side * sx_off * 0.90, y_back - 0.01, bz - 0.14 * sc),
            ]
            bv += add_bm_projected_ribbon_strap(bm, wps, outer_bvh, "bag",
                                                half_width=0.018 * sc, thickness=0.006, offset=0.007, samples=30)
        groups.append(("spine_03", bv))
    elif bag == "crossbody":
        bv = []
        bv += add_bm_box(bm, (-0.195, 0.055, 0.95), (0.062, 0.165, 0.145), "bag", bevel=0.016)
        bv += add_bm_box(bm, (-0.212, 0.055, 0.98), (0.036, 0.160, 0.065), "bag", bevel=0.010)
        bv += add_bm_box(bm, (-0.232, 0.055, 0.955), (0.010, 0.024, 0.020), "frame", bevel=0.002)
        groups.append(("pelvis", bv))
        wps = [
            (-0.19, 0.05, 1.01),
            (-0.14, -0.10, 1.14),
            (0.01, -0.13, 1.30),
            (0.11, -0.02, 1.43),
            (0.09, 0.11, 1.38),
            (-0.04, 0.14, 1.21),
            (-0.16, 0.12, 1.04),
        ]
        sv = add_bm_projected_ribbon_strap(bm, wps, outer_bvh, "bag",
                                           half_width=0.011, thickness=0.005, offset=0.007, samples=32)
        groups.append(("spine_02", sv))
    elif bag == "tote_shoulder":
        # Sleek structured everyday tote/sling pack resting cleanly on upper back (moves cleanly with spine_03!)
        bv = []
        bv += add_bm_box(bm, (0.055, 0.175, 1.14), (0.20, 0.085, 0.24), "bag", bevel=0.020,
                         rot_euler=(0.0, 0.0, -0.12))
        wps = [
            (0.02, 0.16, 1.25),
            (0.10, 0.08, 1.41),
            (0.13, -0.06, 1.39),
            (0.15, -0.10, 1.24),
            (0.12, 0.12, 1.22),
        ]
        bv += add_bm_projected_ribbon_strap(bm, wps, outer_bvh, "bag",
                                            half_width=0.012, thickness=0.005, offset=0.007, samples=26)
        groups.append(("spine_03", bv))
    elif bag == "handbag":
        bv = []
        bv += add_bm_box(bm, (-0.195, 0.085, 0.96), (0.065, 0.17, 0.135), "bag", bevel=0.018,
                         rot_euler=(0.0, 0.0, 0.25))
        bv += add_bm_box(bm, (-0.228, 0.085, 0.98), (0.010, 0.026, 0.016), "frame", bevel=0.002,
                         rot_euler=(0.0, 0.0, 0.25))
        groups.append(("pelvis", bv))

    if len(bm.faces) == 0:
        bm.free()
        return None

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    grp_indices = [(bname, [v.index for v in vs]) for bname, vs in groups if vs]
    obj = bmesh_to_obj(name, bm, mat, arm)
    for bname, v_idxs in grp_indices:
        vg = obj.vertex_groups.get(bname) or obj.vertex_groups.new(name=bname)
        vg.add(v_idxs, 1.0, "REPLACE")
    return obj


# ---------------------------------------------------------------------------
# Fitted Skull-Conforming Hairstyles + UBC Rigged Hair
# ---------------------------------------------------------------------------
def build_fitted_scalp_mesh(body_obj, mat_body, arm, is_m, mode, spec):
    """Extract a sleek, skull-conforming hair mesh directly from body_obj's actual head geometry
    so elderly receding hair, grandma bun, afro puff, and ponytail hug the head anatomically."""
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    # CRITICAL: wipe copied body deform weights so hair ONLY follows Head bone (no chin spikes!)
    dlay = bm.verts.layers.deform.active
    if dlay is not None:
        bm.verts.layers.deform.remove(dlay)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0005)

    hz_eye = 1.699 if is_m else 1.656
    hz_top = 1.810 if is_m else 1.767

    to_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z < hz_eye - 0.10 or abs(c.x) > 0.12:
            to_del.append(f)
            continue
        if mode == "elderly_fringe":
            # Classic receding top: remove crown above eye+0.045 AND remove front face (y < -0.02)
            # Keep natural horseshoe band around temples, above ears, and back of skull!
            if c.z > hz_eye + 0.042:
                to_del.append(f)
            elif c.y < -0.025:
                to_del.append(f)
            elif c.z < hz_eye - 0.045 and c.y < 0.04:
                to_del.append(f)
            elif c.z < hz_eye - 0.075:
                to_del.append(f)
        else:
            # Full hair cap (grandma_bun, high_ponytail, afro_puff): keep entire scalp behind hairline
            # Curved forehead hairline: higher at center, curving gently down at temples
            hairline_z = hz_eye + 0.052 - 0.028 * min(1.0, (abs(c.x) / 0.075) ** 2)
            if c.y < -0.015 and c.z < hairline_z:
                to_del.append(f)
            elif c.y < 0.025 and c.z < hz_eye - 0.020:
                to_del.append(f)
            elif c.z < hz_eye - 0.068:
                to_del.append(f)

    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    bm.normal_update()
    thick = 0.010 if mode == "elderly_fringe" else 0.014 if mode == "high_ponytail" else 0.017
    # Inflate smoothly outward along skull normals (tapering softly at boundary edges so zero hard shelf!)
    b_verts = {v for v in bm.verts if v.is_boundary}
    for v in bm.verts:
        t = 0.45 if v in b_verts else 1.0
        # Add subtle organic volume at back/top crown
        vol = 1.0 + 0.35 * max(0.0, (v.co.z - hz_eye) / 0.10)
        if mode == "grandma_bun":
            vol *= 1.15
        v.co += v.normal * (thick * t * vol)

    # Smooth hair volume softly
    for _ in range(5):
        np_map = {}
        for v in bm.verts:
            nbrs = [e.other_vert(v) for e in v.link_edges]
            if nbrs:
                avg = sum((n.co for n in nbrs), Vector()) / len(nbrs)
                np_map[v] = v.co.lerp(avg, 0.35 if v not in b_verts else 0.20)
        for v, co in np_map.items():
            v.co = co

    # Extrude boundary rim slightly inward into skull so no floating paper edge
    b_edges = [e for e in bm.edges if e.is_boundary]
    if b_edges:
        res = bmesh.ops.extrude_edge_only(bm, edges=b_edges)
        for g in res["geom"]:
            if isinstance(g, bmesh.types.BMVert):
                g.co -= g.normal * 0.008

    # Add hairstyle-specific sculpted shapes directly onto the fitted scalp!
    scalp_faces = set(bm.faces)
    bun_faces = set()
    strip_faces = set()

    def add_hair_blob(center, radii, segs=14, rings=10, rot=None):
        prev_f = set(bm.faces)
        res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
        vs = res["verts"]
        bmesh.ops.scale(bm, vec=radii, verts=vs)
        if rot:
            bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot, "XYZ").to_matrix(), verts=vs)
        bmesh.ops.translate(bm, vec=center, verts=vs)
        return [f for f in bm.faces if f not in prev_f]

    if mode == "grandma_bun":
        # Classic neat bun tucked cleanly at the back crown of the head
        bun_center = Vector((0.0, 0.118, hz_eye + 0.038))
        bun_faces.update(add_hair_blob(bun_center, (0.048, 0.042, 0.046), segs=16, rings=10))
    elif mode == "afro_puff":
        # Sculpted rounded high natural afro puff crowning the back/top
        bun_center = Vector((0.0, 0.045, hz_top + 0.025))
        bun_faces.update(add_hair_blob(bun_center, (0.095, 0.092, 0.082), segs=16, rings=10))
        rng = np.random.default_rng(707)
        for _ in range(28):
            th = rng.uniform(0.0, 2 * math.pi)
            ph = rng.uniform(-0.3, 1.1)
            r = 0.088
            cx = math.cos(th) * math.cos(ph) * r
            cy = 0.045 + math.sin(th) * math.cos(ph) * r * 0.95
            cz = hz_top + 0.025 + math.sin(ph) * 0.072
            rad = rng.uniform(0.028, 0.042)
            bun_faces.update(add_hair_blob((cx, cy, cz), (rad, rad * 0.95, rad * 0.92), segs=8, rings=6))
    elif mode == "high_ponytail":
        # Swept face-framing blonde bangs + flowing side-swept ponytail clearly visible from 3/4 view!
        prev_s = set(bm.faces)
        for side in (-1.0, 1.0):
            pts_f = [
                (side * 0.016, -0.070, hz_eye + 0.088),
                (side * 0.068, -0.064, hz_eye + 0.042),
                (side * 0.088, -0.018, hz_eye - 0.032),
            ]
            add_hair_lock_strip(bm, pts_f, [0.024, 0.022, 0.011], [0.012, 0.012, 0.007])
        for dx, dz, w in [(0.0, 0.0, 0.034), (-0.018, -0.008, 0.024), (0.020, -0.006, 0.024)]:
            pts = [
                (0.02 + dx * 0.3, 0.095, hz_eye + 0.072 + dz * 0.4),
                (0.065 + dx * 0.8, 0.138, hz_eye + 0.045 + dz),
                (0.105 + dx * 0.9, 0.140, hz_eye - 0.045 + dz),
                (0.115 + dx * 0.7, 0.115, hz_eye - 0.145 + dz),
            ]
            add_hair_lock_strip(bm, pts, [w * 0.65, w, w * 0.85, w * 0.25], [w * 0.5, w * 0.78, w * 0.62, w * 0.2])
        strip_faces.update(f for f in bm.faces if f not in prev_s)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # Map UVs cleanly to Hair_1 tile [0.008..0.368, 0.008..0.368] with per-face branch-cut fix,
    # preserving add_hair_lock_strip UVs!
    uv_layer = bm.loops.layers.uv.verify()
    scalp_center = Vector((0.0, 0.0, hz_eye + 0.02))
    for f in bm.faces:
        f.smooth = True
        if f in strip_faces:
            continue
        is_bun = f in bun_faces
        center = bun_center if is_bun else scalp_center
        v_span = 0.10 if (is_bun and mode == "grandma_bun") else 0.20 if is_bun else 0.26
        v_base = (center.z - v_span * 0.5) if is_bun else (hz_eye - 0.08)
        raw_u = []
        raw_v = []
        for lp in f.loops:
            p = lp.vert.co - center
            raw_u.append((math.atan2(p.y, p.x) / (2.0 * math.pi)) + 0.5)
            raw_v.append(max(0.02, min(0.98, (lp.vert.co.z - v_base) / v_span)))
        # Per-face atan2 branch-cut fix: eliminate wrap-around streaks across the 0/1 seam
        if max(raw_u) - min(raw_u) > 0.5:
            raw_u = [u + 1.0 if u < 0.5 else u for u in raw_u]
            shift = max(raw_u) - 0.98
            if shift > 0.0:
                raw_u = [u - shift for u in raw_u]
        for lp, u, v in zip(f.loops, raw_u, raw_v):
            u = max(0.02, min(0.98, u))
            v = max(0.02, min(0.98, v))
            lp[uv_layer].uv = (0.008 + u * 0.360, 0.008 + v * 0.360)

    obj = bmesh_to_obj(f"{spec['id']}_hair", bm, mat_body, arm)
    vg = obj.vertex_groups.new(name="Head")
    vg.add([v.index for v in obj.data.vertices], 1.0, "REPLACE")
    return obj


def add_hair_lock_strip(bm, pts, widths, thicks):
    rings = []
    n_s = 6
    for i, p in enumerate(pts):
        p = Vector(p)
        if i == 0:
            t = (Vector(pts[1]) - p).normalized()
        elif i == len(pts) - 1:
            t = (p - Vector(pts[i - 1])).normalized()
        else:
            t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        up_ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        side = t.cross(up_ref).normalized()
        nrm = side.cross(t).normalized()
        w, th = widths[i], thicks[i]
        ring = []
        for s in range(n_s):
            ang = 2.0 * math.pi * s / float(n_s)
            ring.append(bm.verts.new(p + side * (math.cos(ang) * w) + nrm * (math.sin(ang) * th)))
        rings.append(ring)

    uv_layer = bm.loops.layers.uv.verify()
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0, v1 = i / float(len(rings) - 1), (i + 1) / float(len(rings) - 1)
        for s in range(n_s):
            sn = (s + 1) % n_s
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.smooth = True
            u0, u1 = s / float(n_s), (s + 1) / float(n_s)
            for lp, (uu, vv) in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = (uu * 0.36 + 0.008, vv * 0.36 + 0.008)
    tip = bm.verts.new(Vector(pts[-1]))
    for s in range(n_s):
        sn = (s + 1) % n_s
        f = bm.faces.new((rings[-1][s], rings[-1][sn], tip))
        f.smooth = True
        for lp in f.loops:
            lp[uv_layer].uv = (0.18, 0.35)


def import_ubc_hair(gltf_path, target_arm, mat_body, hair_uv_slot, spec, z_offset=0.0, trim_bob=False, decimate=1.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=gltf_path)
    added = [o for o in bpy.data.objects if o not in before]
    mesh_obj = None
    for o in added:
        if o.type == "MESH" and o.name != "Icosphere":
            mesh_obj = o
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    if mesh_obj is None:
        return None

    for v in mesh_obj.data.vertices:
        co = v.co.copy()
        co.z += z_offset
        if trim_bob and co.z < 1.565:
            t = min(1.0, (1.565 - co.z) / 0.14)
            co.z = 1.565 - (1.565 - co.z) * 0.24
            co.x *= 1.0 - 0.12 * t
            co.y *= 1.0 - 0.08 * t
        v.co = deform_point_for_body(co, spec)
    mesh_obj.data.update()

    if decimate < 0.99:
        dec = mesh_obj.modifiers.new("Dec", "DECIMATE")
        dec.ratio = decimate
        bpy.context.view_layer.objects.active = mesh_obj
        bpy.ops.object.modifier_apply(modifier=dec.name)

    mesh_obj.data.materials.clear()
    mesh_obj.data.materials.append(mat_body)
    if hair_uv_slot == 1:
        remap_uv_box(mesh_obj.data, 0.005, 0.005, 0.370, 0.370)
    else:
        remap_uv_box(mesh_obj.data, 0.380, 0.005, 0.745, 0.370)

    mesh_obj.vertex_groups.clear()
    vg = mesh_obj.vertex_groups.new(name="Head")
    vg.add([v.index for v in mesh_obj.data.vertices], 1.0, "REPLACE")
    for mod in list(mesh_obj.modifiers):
        mesh_obj.modifiers.remove(mod)
    mesh_obj.parent = target_arm
    return mesh_obj


def build_custom_hair_and_hat(spec, body_obj, target_arm, mat_body, mat_outfit, ubc_hair_dir):
    objs_body = []
    objs_outfit = []
    is_m = spec["gender"] == "male"
    hair = spec["hair"]
    hz_eye = 1.699 if is_m else 1.656

    if hair == "ubc_long":
        objs_body.append(import_ubc_hair(os.path.join(ubc_hair_dir, "Hair_Long.gltf"), target_arm, mat_body, 2, spec, decimate=0.72))
    elif hair == "bob_cut":
        objs_body.append(import_ubc_hair(os.path.join(ubc_hair_dir, "Hair_Long.gltf"), target_arm, mat_body, 2, spec, trim_bob=True, decimate=0.72))
    elif hair == "ubc_buns":
        objs_body.append(import_ubc_hair(os.path.join(ubc_hair_dir, "Hair_Buns.gltf"), target_arm, mat_body, 2, spec, decimate=0.72))
    elif hair == "ubc_parted":
        objs_body.append(import_ubc_hair(os.path.join(ubc_hair_dir, "Hair_SimpleParted.gltf"), target_arm, mat_body, 1, spec))
    elif hair == "ubc_buzzed":
        fn = "Hair_Buzzed.gltf" if is_m else "Hair_BuzzedFemale.gltf"
        objs_body.append(import_ubc_hair(os.path.join(ubc_hair_dir, fn), target_arm, mat_body, 1, spec))
    elif hair in ("elderly_fringe", "grandma_bun", "afro_puff", "high_ponytail"):
        objs_body.append(build_fitted_scalp_mesh(body_obj, mat_body, target_arm, is_m, hair, spec))
        if hair == "high_ponytail":
            bm_band = bmesh.new()
            add_bm_torus_ring(bm_band, (0.0, 0.106, hz_eye + 0.066), 0.030, 0.030, 0.009, "acc",
                              segs=14, tube_segs=6, rot_euler=(1.1, 0.0, 0.0))
            o_b = bmesh_to_obj(f"{spec['id']}_scrunchy", bm_band, mat_outfit, target_arm)
            o_b.vertex_groups.new(name="Head").add([v.index for v in o_b.data.vertices], 1.0, "REPLACE")
            objs_outfit.append(o_b)
    elif hair == "beanie_hair":
        objs_body.append(import_ubc_hair(os.path.join(ubc_hair_dir, "Hair_Buzzed.gltf"), target_arm, mat_body, 1, spec))
        bm_hat = bmesh.new()
        add_bm_ellipsoid(bm_hat, (0.0, 0.016, hz_eye + 0.075), (0.102, 0.118, 0.088), "acc",
                         segs=18, rings=10, rot_euler=(-0.14, 0.0, 0.0))
        add_bm_torus_ring(bm_hat, (0.0, 0.012, hz_eye + 0.042), 0.100, 0.114, 0.020, "acc",
                          segs=22, tube_segs=8, rot_euler=(-0.14, 0.0, 0.0))
        bmesh.ops.recalc_face_normals(bm_hat, faces=bm_hat.faces[:])
        for v in bm_hat.verts:
            v.co = deform_point_for_body(v.co, spec)
        o_hat = bmesh_to_obj(f"{spec['id']}_beanie", bm_hat, mat_outfit, target_arm)
        o_hat.vertex_groups.new(name="Head").add([v.index for v in o_hat.data.vertices], 1.0, "REPLACE")
        objs_outfit.append(o_hat)

    beard = spec.get("beard")
    if beard in ("ubc_beard", "ubc_beard_trim"):
        b_obj = import_ubc_hair(os.path.join(ubc_hair_dir, "Hair_Beard.gltf"), target_arm, mat_body, 1, spec)
        if b_obj and beard == "ubc_beard_trim":
            for v in b_obj.data.vertices:
                if v.co.z < 1.61:
                    v.co.z = 1.61 - (1.61 - v.co.z) * 0.55
                    v.co.y += 0.008
            b_obj.data.update()
        objs_body.append(b_obj)
    elif beard == "mustache":
        bm_m = bmesh.new()
        for side in (-1.0, 1.0):
            pts = [
                (side * 0.003, -0.110, 1.637),
                (side * 0.020, -0.106, 1.634),
                (side * 0.034, -0.095, 1.624),
            ]
            add_hair_lock_strip(bm_m, pts, [0.008, 0.008, 0.004], [0.006, 0.006, 0.003])
        bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces[:])
        for v in bm_m.verts:
            v.co = deform_point_for_body(v.co, spec)
        o_m = bmesh_to_obj(f"{spec['id']}_mustache", bm_m, mat_body, target_arm)
        o_m.vertex_groups.new(name="Head").add([v.index for v in o_m.data.vertices], 1.0, "REPLACE")
        objs_body.append(o_m)

    return [o for o in objs_body if o], [o for o in objs_outfit if o]


# ---------------------------------------------------------------------------
# Hidden Body Face Culling (Eliminates Clipping + Reduces Triangles!)
# ---------------------------------------------------------------------------
def cull_covered_body_faces(body_obj, spec):
    is_m = spec["gender"] == "male"
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)

    y_neck = 0.025 if is_m else 0.018
    r_neck_keep = 0.132 if is_m else 0.112
    z_collar_keep = 1.37 if is_m else 1.34

    top_s = spec["top_style"]
    bot_s = spec["bottom_style"]

    if top_s == "tshirt":
        sleeve_cull_x = 0.32 if is_m else 0.27
    elif top_s == "blouse_34":
        sleeve_cull_x = 0.46 if is_m else 0.41
    else:
        sleeve_cull_x = 0.60 if is_m else 0.55

    if bot_s == "shorts":
        leg_cull_z = 0.58
    elif bot_s in ("midi_skirt", "sundress_skirt"):
        leg_cull_z = 0.56
    elif bot_s == "wide_cropped":
        leg_cull_z = 0.26
    else:
        leg_cull_z = 0.13

    to_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        # 1. Remove bare feet strictly inside shoes (keep ankles exposed for loafers/skirts)
        z_foot_cull = 0.060 if spec["shoe_style"] == "loafer" else 0.090
        if c.z < z_foot_cull:
            to_del.append(f)
            continue
        # 2. Keep head & neck safely
        r_neck = math.sqrt(c.x * c.x + (c.y - y_neck) ** 2)
        if c.z > z_collar_keep and r_neck < r_neck_keep:
            continue
        # 3. Covered shoulders & arms (ALL z above 1.15 inside sleeve cuff!)
        if abs(c.x) > 0.12 and abs(c.x) < sleeve_cull_x and c.z > 1.15:
            to_del.append(f)
            continue
        # 4. Covered chest, back, torso, shoulders
        if c.z > 0.90 and c.z < (1.53 if is_m else 1.49) and abs(c.x) < sleeve_cull_x:
            to_del.append(f)
            continue
        # 5. Covered pelvis & legs
        if leg_cull_z < c.z <= 0.94 and abs(c.x) < 0.28:
            to_del.append(f)
            continue

    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bm.to_mesh(body_obj.data)
    bm.free()
    body_obj.data.update()


# ---------------------------------------------------------------------------
# Exact World-Space Delta Animation Retargeting (UAL1 -> UBC 65-Bone Rig)
# ---------------------------------------------------------------------------
_UAL_DATA_CACHE = None


def load_ual_animation_data(ual_glb_path):
    global _UAL_DATA_CACHE
    if _UAL_DATA_CACHE is not None:
        return _UAL_DATA_CACHE

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=ual_glb_path)
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    for tr in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(tr)

    topo = []
    def visit(b):
        topo.append(b.name)
        for ch in b.children:
            visit(ch)
    for b in arm.data.bones:
        if b.parent is None:
            visit(b)

    rest_rot_inv = {b.name: b.matrix_local.to_3x3().inverted() for b in arm.data.bones}
    pelvis_rest_pos = arm.data.bones["pelvis"].head_local.copy()

    clip_specs = {
        "Idle_Loop": {"out_frames": 60, "loop": True},
        "Walk_Loop": {"out_frames": 26, "loop": True},
        "Walk_Formal_Loop": {"out_frames": 28, "loop": True},
        "PickUp_Table": {"out_frames": 29, "loop": False},
        "Idle_Talking_Loop": {"out_frames": 70, "loop": True},
    }

    clips = {}
    for src_name, cfg in clip_specs.items():
        act = bpy.data.actions[src_name]
        arm.animation_data.action = act
        f0, f1 = float(act.frame_range[0]), float(act.frame_range[1])
        out_n = cfg["out_frames"]
        frames = []
        for fi in range(out_n + 1):
            t = fi / float(out_n)
            src_f = f0 if (cfg["loop"] and fi == out_n) else (f0 + t * (f1 - f0))
            bpy.context.scene.frame_set(int(src_f), subframe=src_f - int(src_f))
            bpy.context.view_layer.update()
            deltas = {}
            for bname in topo:
                r_pose = arm.pose.bones[bname].matrix.to_3x3()
                deltas[bname] = r_pose @ rest_rot_inv[bname]
            p_pos = arm.pose.bones["pelvis"].matrix.translation.copy()
            frames.append((deltas, p_pos - pelvis_rest_pos))
        clips[src_name] = frames

    _UAL_DATA_CACHE = {"topo": topo, "pelvis_rest_z": pelvis_rest_pos.z, "clips": clips}
    return _UAL_DATA_CACHE


def retarget_animations_to_armature(tgt_arm, ual_cache, walk_source="Walk_Loop"):
    topo = ual_cache["topo"]
    ual_pz = ual_cache["pelvis_rest_z"]

    tgt_rest_rot = {b.name: b.matrix_local.to_3x3().copy() for b in tgt_arm.data.bones}
    tgt_local_rest = {}
    tgt_parent = {}
    for b in tgt_arm.data.bones:
        tgt_parent[b.name] = b.parent.name if b.parent else None
        if b.parent is None:
            tgt_local_rest[b.name] = tgt_rest_rot[b.name].copy()
        else:
            tgt_local_rest[b.name] = tgt_rest_rot[b.parent.name].inverted() @ tgt_rest_rot[b.name]

    pelvis_scale = tgt_arm.data.bones["pelvis"].head_local.z / max(0.1, ual_pz)
    pelvis_rot_inv = tgt_rest_rot["pelvis"].inverted()

    if not tgt_arm.animation_data:
        tgt_arm.animation_data_create()
    for tr in list(tgt_arm.animation_data.nla_tracks):
        tgt_arm.animation_data.nla_tracks.remove(tr)

    for pb in tgt_arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.scale = (1, 1, 1)

    anim_map = [
        ("idle_loop", "Idle_Loop", True),
        ("walk_loop", walk_source, True),
        ("pick", "PickUp_Table", False),
        ("talk_loop", "Idle_Talking_Loop", True),
    ]
    idle_f0_deltas, idle_f0_pdelta = ual_cache["clips"]["Idle_Loop"][0]

    for out_name, src_name, is_loop in anim_map:
        frames = ual_cache["clips"][src_name]
        act = bpy.data.actions.new(name=out_name)
        tgt_arm.animation_data.action = act

        prev_q = {}
        baked_frames = []
        min_foot_z = 999.0

        for fi, (deltas, p_delta) in enumerate(frames):
            blend_idle = 0.0
            if not is_loop:
                if fi < 3:
                    blend_idle = (3 - fi) / 3.0
                elif fi > len(frames) - 4:
                    blend_idle = (fi - (len(frames) - 4)) / 3.0

            pose_rot = {}
            frame_quats = {}
            for bname in topo:
                d_mat = deltas[bname]
                if blend_idle > 0.0:
                    q_cur = d_mat.to_quaternion()
                    q_idl = idle_f0_deltas[bname].to_quaternion()
                    if q_cur.dot(q_idl) < 0:
                        q_idl = -q_idl
                    d_mat = q_cur.slerp(q_idl, blend_idle).to_matrix()

                r_des = d_mat @ tgt_rest_rot[bname]
                p_name = tgt_parent[bname]
                if p_name is None:
                    r_basis = tgt_local_rest[bname].inverted() @ r_des
                    pose_rot[bname] = r_des
                else:
                    r_parent_cur = pose_rot[p_name] @ tgt_local_rest[bname]
                    r_basis = r_parent_cur.inverted() @ r_des
                    # Gently relax LOCAL finger curl by 25% in idle/walk (keeps natural relaxed fingers!)
                    if out_name in ("idle_loop", "walk_loop") and any(
                        bname.startswith(p) for p in ("index_", "middle_", "ring_", "pinky_")
                    ):
                        qb = r_basis.to_quaternion().normalized()
                        qb = Quaternion((1.0, 0.0, 0.0, 0.0)).slerp(qb, 0.72)
                        r_basis = qb.to_matrix()
                    pose_rot[bname] = r_parent_cur @ r_basis

                q = r_basis.to_quaternion().normalized()
                if bname in prev_q and prev_q[bname].dot(q) < 0:
                    q = -q
                prev_q[bname] = q.copy()
                frame_quats[bname] = q

            p_d = p_delta.lerp(idle_f0_pdelta, blend_idle) if blend_idle > 0.0 else p_delta
            pelvis_loc_local = pelvis_rot_inv @ (p_d * pelvis_scale)
            baked_frames.append((fi, frame_quats, pelvis_loc_local))

            if fi % 3 == 0:
                for bname in topo:
                    tgt_arm.pose.bones[bname].rotation_quaternion = frame_quats[bname]
                tgt_arm.pose.bones["pelvis"].location = pelvis_loc_local
                bpy.context.view_layer.update()
                for b_toe in ("ball_l", "ball_r", "ball_leaf_l", "ball_leaf_r"):
                    tz = (tgt_arm.matrix_world @ tgt_arm.pose.bones[b_toe].matrix).translation.z
                    min_foot_z = min(min_foot_z, tz)

        rest_ball_z = min(tgt_arm.data.bones["ball_l"].head_local.z, tgt_arm.data.bones["ball_r"].head_local.z)
        z_fix = max(-0.08, min(0.08, rest_ball_z - min_foot_z))
        fix_local = pelvis_rot_inv @ Vector((0.0, 0.0, z_fix))

        for fi, frame_quats, pelvis_loc_local in baked_frames:
            for bname in topo:
                pb = tgt_arm.pose.bones[bname]
                pb.rotation_quaternion = frame_quats[bname]
                pb.keyframe_insert("rotation_quaternion", frame=fi)
            pb_p = tgt_arm.pose.bones["pelvis"]
            pb_p.location = pelvis_loc_local + fix_local
            pb_p.keyframe_insert("location", frame=fi)

        tr = tgt_arm.animation_data.nla_tracks.new()
        tr.name = out_name
        strip = tr.strips.new(out_name, 0, act)
        strip.name = out_name
        tr.mute = False

    tgt_arm.animation_data.action = None
    for pb in tgt_arm.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)


# ---------------------------------------------------------------------------
# Full Single-Character Builder
# ---------------------------------------------------------------------------
def build_character(spec, ubc_dir, ual_cache):
    is_m = spec["gender"] == "male"
    base_gltf = os.path.join(
        ubc_dir, "Base Characters", "Godot - UE",
        "Superhero_Male_FullBody.gltf" if is_m else "Superhero_Female_FullBody.gltf",
    )
    ubc_tex_dir = os.path.join(ubc_dir, "Base Characters", "Textures")
    ubc_hair_dir = os.path.join(ubc_dir, "Hairstyles", "Rigged to Head Bone", "glTF (Godot -Unreal)")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=base_gltf)

    for o in list(bpy.data.objects):
        if o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o, do_unlink=True)

    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    arm.name = "Rig"
    body_obj = bpy.data.objects["SuperHero_Male" if is_m else "Superhero_Female"]
    eyes_obj = bpy.data.objects["Eyes"]
    brows_obj = bpy.data.objects["Eyebrows"]

    b_alb, b_nrm, b_rgh = build_body_atlas(spec, ubc_tex_dir)
    mat_body = make_pbr_material(f"{spec['id']}_body", b_alb, b_nrm, b_rgh)
    o_alb, o_nrm, o_rgh = build_outfit_atlas(spec)
    mat_outfit = make_pbr_material(f"{spec['id']}_outfit", o_alb, o_nrm, o_rgh)

    apply_body_deformation(body_obj, spec)
    apply_body_deformation(eyes_obj, spec)
    apply_body_deformation(brows_obj, spec)

    if not is_m:
        dec_b = brows_obj.modifiers.new("Dec", "DECIMATE")
        dec_b.ratio = 0.62
        bpy.context.view_layer.objects.active = brows_obj
        bpy.ops.object.modifier_apply(modifier=dec_b.name)

    body_obj.data.materials.clear()
    body_obj.data.materials.append(mat_body)
    remap_uv_box(body_obj.data, 0.002, 0.377, 0.623, 0.998)

    eyes_obj.data.materials.clear()
    eyes_obj.data.materials.append(mat_body)
    remap_uv_box(eyes_obj.data, 0.627, 0.627, 0.873, 0.873)

    brows_obj.data.materials.clear()
    brows_obj.data.materials.append(mat_body)
    if is_m:
        remap_uv_box(brows_obj.data, 0.005, 0.005, 0.370, 0.370)
    else:
        remap_uv_box(brows_obj.data, 0.380, 0.005, 0.745, 0.370)

    body_bvh = build_bvh(body_obj)

    # --- Build Tailored 3D Garments ---
    outfit_objs = []
    sx_long = 0.645 if is_m else 0.595
    sx_34 = 0.50 if is_m else 0.45
    sx_short = 0.36 if is_m else 0.31
    sx_vest = 0.215 if is_m else 0.175

    # 1. Bottoms
    bot_s = spec["bottom_style"]
    if bot_s in ("midi_skirt", "sundress_skirt"):
        z_bot = 0.44 if bot_s == "midi_skirt" else 0.50
        flare = 0.12 if bot_s == "midi_skirt" else 0.15
        sk = build_pleated_skirt(
            f"{spec['id']}_skirt", body_obj, body_bvh, mat_outfit, arm,
            z_top=1.04, z_bot=z_bot, flare=flare, pleats=14, tile_key="bottom", uv_scale=2.2,
        )
        if sk:
            outfit_objs.append(sk)
    else:
        if bot_s == "shorts":
            z_b, ease_b, fl_b = 0.535, 0.016, 0.010
        elif bot_s == "wide_cropped":
            z_b, ease_b, fl_b = 0.22, 0.022, 0.026
        elif bot_s == "jeans":
            z_b, ease_b, fl_b = 0.075, 0.015, 0.008
        else:
            z_b, ease_b, fl_b = 0.075, 0.018, 0.014

        # For trench coat, end trouser mesh cleanly inside coat skirt (z_top=0.68) so zero leg/coat clipping!
        bot_z_top = 0.68 if spec["top_style"] == "trench_coat" else 1.07
        bot_planes = [
            ((0.0, 0.0, bot_z_top), Vector((0.0, 0.0, -1.0))),
            ((0.0, 0.0, z_b), Vector((0.0, 0.0, 1.0))),
        ]
        bot_obj = build_garment_shell(
            f"{spec['id']}_bottom", body_obj, body_bvh, mat_outfit, arm,
            bot_planes, tile_key="bottom", is_m=is_m,
            ease=ease_b, min_clear=0.009, smooth_steps=14,
            straighten_torso=False, flare_bottom=fl_b, z_bottom=z_b,
            is_pants=True, uv_scale=2.8, decimate_ratio=0.52,
        )
        if bot_obj:
            outfit_objs.append(bot_obj)

    # 2. Inner Shirt Layer (neatly tucked inside waistband at z=1.02 so zero z-fighting with trousers!)
    top_s = spec["top_style"]
    has_inner = top_s in (
        "open_jacket", "open_cardigan", "open_overshirt",
        "trench_coat", "cropped_jacket_dress", "puffer_vest", "button_cardigan_skirt",
    )
    if has_inner:
        in_sx = sx_long if top_s == "puffer_vest" else sx_short
        in_zb = 1.00 if top_s in ("cropped_jacket_dress", "button_cardigan_skirt") else 1.02
        in_planes = [
            ((0.0, 0.0, in_zb), Vector((0.0, 0.0, 1.0))),
            ((in_sx, 0.0, 1.42), Vector((-1.0, 0.0, 0.0))),
            ((-in_sx, 0.0, 1.42), Vector((1.0, 0.0, 0.0))),
        ]
        in_obj = build_garment_shell(
            f"{spec['id']}_inner", body_obj, body_bvh, mat_outfit, arm,
            in_planes, tile_key="inner", is_m=is_m, cut_neck=True,
            ease=0.010 if top_s != "puffer_vest" else 0.018,
            min_clear=0.007, smooth_steps=12,
            straighten_torso=True, waist_ease=0.008, z_bottom=in_zb,
            sleeve_x=sx_vest, uv_scale=2.6, decimate_ratio=0.42,
        )
        if in_obj:
            outfit_objs.append(in_obj)

    # 3. Outer Top / Jacket / Hoodie / Sweater / Cardigan / Flannel / Trench / Vest
    v_neck = top_s in ("open_jacket", "open_cardigan", "open_overshirt", "trench_coat", "cropped_jacket_dress")
    if top_s == "tshirt":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_short, 0.92, 0.015, 0.012, 0.006, False, 0.0
    elif top_s == "blouse_34":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_34, 0.92, 0.016, 0.014, 0.016, False, 0.0
    elif top_s == "hoodie":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_long, 0.91, 0.025, 0.020, 0.008, False, 0.0
    elif top_s == "sweater_collar":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_long, 0.92, 0.021, 0.016, 0.006, False, 0.0
    elif top_s == "flannel_shirt":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_long, 0.92, 0.020, 0.016, 0.010, False, 0.0
    elif top_s == "button_cardigan_skirt":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_long, 1.00, 0.022, 0.014, 0.010, False, 0.0
    elif top_s == "open_jacket":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_long, 0.92, 0.024, 0.018, 0.014, True, 0.0
    elif top_s == "open_cardigan":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_long, 0.91, 0.024, 0.018, 0.020, True, 0.0
    elif top_s == "open_overshirt":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_long, 0.91, 0.025, 0.018, 0.012, True, 0.0
    elif top_s == "cropped_jacket_dress":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_long, 1.01, 0.024, 0.014, 0.006, True, 0.0
    elif top_s == "puffer_vest":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_vest, 0.92, 0.032, 0.024, 0.010, False, 0.008
    elif top_s == "trench_coat":
        t_sx, t_zb, t_ease, t_we, t_fl, t_open, t_quilt = sx_long, 0.99, 0.026, 0.016, 0.012, True, 0.0
        coat_sk = build_pleated_skirt(
            f"{spec['id']}_coat_skirt", body_obj, body_bvh, mat_outfit, arm,
            z_top=1.03, z_bot=0.56, flare=0.13, pleats=6, pleat_amp=0.005,
            hip_extra=0.036, tile_key="top", uv_scale=2.4,
        )
        if coat_sk:
            outfit_objs.append(coat_sk)

    top_planes = [
        ((0.0, 0.0, t_zb), Vector((0.0, 0.0, 1.0))),
        ((t_sx, 0.0, 1.42), Vector((-1.0, 0.0, 0.0))),
        ((-t_sx, 0.0, 1.42), Vector((1.0, 0.0, 0.0))),
    ]
    top_obj = build_garment_shell(
        f"{spec['id']}_top", body_obj, body_bvh, mat_outfit, arm,
        top_planes, tile_key="top", is_m=is_m, cut_neck=True, v_neck=v_neck,
        ease=t_ease, min_clear=0.016 if has_inner else 0.010,
        smooth_steps=16, straighten_torso=True, waist_ease=t_we,
        flare_bottom=t_fl, z_bottom=t_zb, sleeve_x=sx_vest,
        open_front=t_open, open_gap_base=0.036, open_gap_top=0.052,
        quilt_amp=t_quilt, uv_scale=2.5, decimate_ratio=0.52,
    )
    if top_obj:
        outfit_objs.append(top_obj)

    # 4. Sculpted Footwear
    shoes_obj = build_sculpted_shoes(f"{spec['id']}_shoes", body_obj, mat_outfit, arm, spec["shoe_style"])
    outfit_objs.append(shoes_obj)

    # 5. Tailored Collars, Lapels, Hood, Scarf, Eyeglasses & Bags
    det_obj = build_tailored_details(f"{spec['id']}_details", spec, body_obj, mat_outfit, arm, outer_objs=outfit_objs)
    if det_obj:
        outfit_objs.append(det_obj)

    # 6. Hairstyles, Facial Hair & Beanie (fitted directly to body_obj skull BEFORE culling!)
    hair_body_objs, hair_outfit_objs = build_custom_hair_and_hat(
        spec, body_obj, arm, mat_body, mat_outfit, ubc_hair_dir
    )
    outfit_objs.extend(hair_outfit_objs)

    # 7. Cull covered skin strictly inside clothes -> ZERO clipping & low tris!
    cull_covered_body_faces(body_obj, spec)

    all_parts = [body_obj, eyes_obj, brows_obj] + hair_body_objs + outfit_objs
    for o in all_parts:
        standardize_single_uv(o.data)
        for mod in list(o.modifiers):
            o.modifiers.remove(mod)
        o.parent = arm
        o.matrix_parent_inverse = Matrix.Identity(4)

    bpy.ops.object.select_all(action="DESELECT")
    for o in all_parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()
    body_obj.name = spec["id"]

    bpy.ops.object.material_slot_remove_unused()
    assert len(body_obj.data.materials) <= 2, f"Expected <=2 materials, got {len(body_obj.data.materials)}"
    assert len(body_obj.data.uv_layers) == 1, f"Expected 1 UV layer, got {[u.name for u in body_obj.data.uv_layers]}"

    # Safety triangle budget cap (<= 14,600 tris, strictly under 15,000 limit)
    body_obj.data.calc_loop_triangles()
    cur_tris = len(body_obj.data.loop_triangles)
    if cur_tris > 14600:
        dec = body_obj.modifiers.new("BudgetDec", "DECIMATE")
        dec.ratio = 14200.0 / float(cur_tris)
        dec.delimit = {"MATERIAL", "UV"}
        bpy.context.view_layer.objects.active = body_obj
        bpy.ops.object.modifier_apply(modifier=dec.name)

    mod_arm = body_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod_arm.object = arm

    # Ground exact shoe sole bottom to Z = 0.0 and scale uniformly to exact height
    bpy.context.view_layer.update()
    zs = [v.co.z for v in body_obj.data.vertices]
    z_min, z_max = min(zs), max(zs)
    cur_h = z_max - z_min
    scale_f = spec["height"] / cur_h

    if abs(z_min) > 1e-5:
        for v in body_obj.data.vertices:
            v.co.z -= z_min
        body_obj.data.update()
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        for eb in arm.data.edit_bones:
            if eb.name != "root":
                eb.head.z -= z_min
                eb.tail.z -= z_min
        bpy.ops.object.mode_set(mode="OBJECT")

    arm.scale = (scale_f, scale_f, scale_f)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()

    retarget_animations_to_armature(arm, ual_cache, walk_source=spec.get("walk_source", "Walk_Loop"))

    for m in list(bpy.data.materials):
        if m not in (mat_body, mat_outfit):
            bpy.data.materials.remove(m)
    keep_acts = {"idle_loop", "walk_loop", "pick", "talk_loop"}
    for a in list(bpy.data.actions):
        if a.name not in keep_acts:
            bpy.data.actions.remove(a)

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, f"{spec['id']}.glb")
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        export_yup=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_skins=True,
        export_texcoords=True,
        export_normals=True,
    )

    body_obj.data.calc_loop_triangles()
    tris = len(body_obj.data.loop_triangles)
    zs2 = [v.co.z for v in body_obj.data.vertices]
    print(
        f"Exported {spec['id']:22s} | tris={tris:5d} | mats={len(body_obj.data.materials)} "
        f"| h={max(zs2)-min(zs2):.3f}m (minZ={min(zs2):+.4f}) | {spec['name']}"
    )


def write_manifest():
    # Godot 4.x automatically enables LOOP_LINEAR and strips the `_loop` suffix
    # on imported glTF actions (`idle_loop` -> `idle`, `walk_loop` -> `walk`, `talk_loop` -> `talk`).
    manifest = {
        "models": [f"res://assets/characters/{c['id']}.glb" for c in CHARACTERS],
        "anims": {
            "idle": "idle",
            "walk": "walk",
            "pick": "pick",
            "talk": "talk",
        },
        "height_m": MANIFEST_HEIGHT,
    }
    manifest_path = os.path.join(OUT_DIR, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    print("Wrote", manifest_path)


def main():
    argv = sys.argv
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    ap = argparse.ArgumentParser(description="Build Fresh Aisle shopper GLBs")
    ap.add_argument("--sources-dir", default=DEFAULT_SOURCES_DIR,
                    help="Folder containing extracted ubc/ and ual1/ Quaternius CC0 packs")
    ap.add_argument("--only", nargs="*", default=None,
                    help="Optional subset of character ids to build")
    args = ap.parse_args(extra)

    ubc_dir = os.path.join(args.sources_dir, "ubc", "Universal Base Characters[Standard]")
    ual_glb = os.path.join(
        args.sources_dir, "ual1", "Universal Animation Library[Standard]",
        "Unreal-Godot", "UAL1_Standard.glb",
    )
    if not os.path.isdir(ubc_dir):
        raise SystemExit(f"Missing Universal Base Characters dir: {ubc_dir}")
    if not os.path.isfile(ual_glb):
        raise SystemExit(f"Missing Universal Animation Library GLB: {ual_glb}")

    print("Loading & caching UAL1_Standard animations...")
    ual_cache = load_ual_animation_data(ual_glb)

    targets = [c for c in CHARACTERS if (not args.only or c["id"] in args.only)]
    for spec in targets:
        build_character(spec, ubc_dir, ual_cache)

    if not args.only:
        write_manifest()


if __name__ == "__main__":
    main()
