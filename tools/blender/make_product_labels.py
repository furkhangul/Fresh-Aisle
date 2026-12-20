#!/usr/bin/env python3
"""Generate 512x512 fictional brand packaging textures (albedo + roughness/metallic)
for all packaged products in data/products.json.
Uses SIL OFL 1.1 Poppins font stored in tools/blender/fonts/.
"""
import json
import math
import os
import re
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
FONT_EXTRABOLD = os.path.join(FONT_DIR, "Poppins-ExtraBold.ttf")
FONT_BOLD = os.path.join(FONT_DIR, "Poppins-Bold.ttf")
FONT_SEMIBOLD = os.path.join(FONT_DIR, "Poppins-SemiBold.ttf")
FONT_REGULAR = os.path.join(FONT_DIR, "Poppins-Regular.ttf")

BRAND_NAMES = {
    "dry": "VALLEY PANTRY",
    "snacks": "CRUNCHY MILL",
    "drinks": "SUNRISE SPRINGS",
    "dairy": "MEADOW FARM",
    "frozen": "NORTH FROST",
    "produce": "ORCHARD FRESH",
    "bakery": "CORNER OVEN",
    "household": "BRIGHT HOME",
    "meat_fish": "HARBOR & PASTURE",
    "deli_cheese": "MARKET DELI",
    "personal_care": "PURE BOTANICAL",
    "baby": "TINY SPROUT",
    "pet": "HAPPY PAWS",
    "home_stationery": "CRAFT & HOME",
    "international": "WORLD PANTRY",
    "seasonal": "SEASON TABLE",
}

CAT_DISPLAY = {
    "meat_fish": "MEAT & FISH",
    "deli_cheese": "DELI & CHEESE",
    "personal_care": "PERSONAL CARE",
    "home_stationery": "HOME & OFFICE",
}

NON_FOOD_CATS = {"household", "personal_care", "home_stationery"}


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def luminance(rgb):
    r, g, b = [c / 255.0 for c in rgb]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def shift_color(rgb, factor):
    return tuple(max(0, min(255, int(c * factor))) for c in rgb)


def blend(c1, c2, t):
    return tuple(int(c1[i] * (1.0 - t) + c2[i] * t) for i in range(3))


def extract_weight(name: str):
    m = re.search(r"(\d+(?:\.\d+)?\s*(?:kg|g|ml|L|l|bags)|×\d+)", name)
    return m.group(1) if m else "FRESH"


def extract_subtitle(name: str, label: str):
    sub = re.sub(r"\s*(\d+(?:\.\d+)?\s*(?:kg|g|ml|L|l|bags)|×\d+)\s*$", "", name).strip()
    if sub.upper() == label.upper():
        return "CLASSIC QUALITY"
    return sub.upper()


def fit_font(draw, text, font_path, max_w, start_size, min_size=14):
    size = start_size
    while size >= min_size:
        f = ImageFont.truetype(font_path, size)
        bbox = draw.textbbox((0, 0), text, font=f)
        if (bbox[2] - bbox[0]) <= max_w:
            return f
        size -= 2
    return ImageFont.truetype(font_path, min_size)


def draw_emblem(draw, cx, cy, r, category, color, accent):
    """Draw a crisp fictional brand emblem (geometric only, no real logos)."""
    if category == "dry":
        # Stylized sun/wheat badge
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=3)
        draw.ellipse((cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2), fill=accent)
        for a in range(0, 360, 45):
            rad = math.radians(a)
            x1 = cx + int(math.cos(rad) * (r * 0.62))
            y1 = cy + int(math.sin(rad) * (r * 0.62))
            x2 = cx + int(math.cos(rad) * (r * 0.92))
            y2 = cy + int(math.sin(rad) * (r * 0.92))
            draw.line((x1, y1, x2, y2), fill=color, width=2)
    elif category == "snacks":
        # 8-point starburst
        pts = []
        for i in range(16):
            rad = math.radians(i * 22.5)
            rr = r if i % 2 == 0 else r * 0.55
            pts.append((cx + math.cos(rad) * rr, cy + math.sin(rad) * rr))
        draw.polygon(pts, fill=accent, outline=color)
    elif category == "drinks":
        # Stylized water drop + wave ring
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=3)
        pts = [(cx, cy - int(r * 0.72)), (cx + int(r * 0.48), cy + int(r * 0.15)),
               (cx, cy + int(r * 0.65)), (cx - int(r * 0.48), cy + int(r * 0.15))]
        draw.polygon(pts, fill=accent)
    elif category == "dairy":
        # Barn / leaf crest
        draw.rounded_rectangle((cx - r, cy - r, cx + r, cy + r), radius=8, outline=color, width=3)
        draw.polygon([(cx, cy - int(r * 0.65)), (cx + int(r * 0.65), cy + int(r * 0.1)),
                      (cx + int(r * 0.45), cy + int(r * 0.6)), (cx - int(r * 0.45), cy + int(r * 0.6)),
                      (cx - int(r * 0.65), cy + int(r * 0.1))], fill=accent)
    elif category == "frozen":
        # Snowflake
        for a in range(0, 180, 60):
            rad = math.radians(a)
            dx, dy = math.cos(rad) * r, math.sin(rad) * r
            draw.line((cx - dx, cy - dy, cx + dx, cy + dy), fill=color, width=3)
        draw.ellipse((cx - r // 3, cy - r // 3, cx + r // 3, cy + r // 3), fill=accent)
    elif category == "bakery":
        # Warm arch / sheaf
        draw.chord((cx - r, cy - int(r * 0.6), cx + r, cy + int(r * 1.1)), 180, 360, fill=accent, outline=color, width=3)
        draw.rectangle((cx - r, cy + int(r * 0.2), cx + r, cy + int(r * 0.55)), fill=color)
    elif category == "meat_fish":
        # Stylized emblem wave + butcher crest
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=3)
        pts = [(cx - int(r * 0.55), cy), (cx, cy - int(r * 0.35)), (cx + int(r * 0.45), cy), (cx, cy + int(r * 0.35))]
        draw.polygon(pts, fill=accent)
        draw.polygon([(cx + int(r * 0.35), cy), (cx + int(r * 0.68), cy - int(r * 0.28)), (cx + int(r * 0.68), cy + int(r * 0.28))], fill=accent)
    elif category == "deli_cheese":
        # Cheese wedge
        draw.polygon([(cx - int(r * 0.7), cy + int(r * 0.45)), (cx + int(r * 0.7), cy + int(r * 0.45)), (cx + int(r * 0.35), cy - int(r * 0.5))], fill=accent, outline=color)
        draw.ellipse((cx - 8, cy + 2, cx + 2, cy + 12), fill=color)
        draw.ellipse((cx + 8, cy - 6, cx + 16, cy + 2), fill=color)
    elif category == "personal_care":
        # Soft leaf / botanical drop
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=2)
        draw.ellipse((cx - int(r * 0.42), cy - int(r * 0.62), cx + int(r * 0.42), cy + int(r * 0.58)), fill=accent)
        draw.line((cx, cy - int(r * 0.4), cx, cy + int(r * 0.55)), fill=color, width=2)
    elif category == "baby":
        # Friendly star + crescent ring
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=3)
        for a in range(0, 360, 72):
            rad = math.radians(a - 90)
            draw.line((cx, cy, cx + math.cos(rad) * r * 0.62, cy + math.sin(rad) * r * 0.62), fill=accent, width=4)
    elif category == "pet":
        # Paw print
        draw.ellipse((cx - int(r * 0.42), cy - int(r * 0.08), cx + int(r * 0.42), cy + int(r * 0.55)), fill=accent)
        for ox, oy in [(-0.46, -0.32), (-0.16, -0.52), (0.16, -0.52), (0.46, -0.32)]:
            tr = int(r * 0.18)
            draw.ellipse((cx + int(r * ox) - tr, cy + int(r * oy) - tr, cx + int(r * ox) + tr, cy + int(r * oy) + tr), fill=accent)
    elif category == "home_stationery":
        # Crisscross ruler / pencil icon
        draw.rectangle((cx - int(r * 0.65), cy - int(r * 0.22), cx + int(r * 0.65), cy + int(r * 0.22)), fill=accent, outline=color, width=2)
        for tx in range(-int(r * 0.45), int(r * 0.5), 7):
            draw.line((cx + tx, cy - int(r * 0.2), cx + tx, cy - int(r * 0.02)), fill=color, width=2)
    elif category == "international":
        # Minimalist globe
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=3)
        draw.ellipse((cx - int(r * 0.45), cy - r, cx + int(r * 0.45), cy + r), outline=accent, width=2)
        draw.line((cx - r, cy, cx + r, cy), fill=accent, width=2)
    elif category == "seasonal":
        # Festive diamond starburst
        pts = []
        for i in range(12):
            rad = math.radians(i * 30)
            rr = r if i % 2 == 0 else r * 0.48
            pts.append((cx + math.cos(rad) * rr, cy + math.sin(rad) * rr))
        draw.polygon(pts, fill=accent, outline=color)
    else:
        # Diamond sparkle shield
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        draw.polygon(pts, fill=accent, outline=color)
        r2 = int(r * 0.45)
        draw.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), fill=color)


def draw_barcode(draw, x0, y0, w, h, seed_str):
    draw.rectangle((x0 - 6, y0 - 4, x0 + w + 6, y0 + h + 16), fill=(252, 252, 250))
    # Deterministic bar pattern from product id
    val = 2166136261
    for ch in seed_str:
        val = ((val ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    x = x0
    idx = 0
    while x < x0 + w - 2:
        bit = (val >> (idx % 31)) & 1
        bw = 2 if (idx % 3 == 0) else (3 if bit else 1)
        if idx % 2 == 0:
            draw.rectangle((x, y0, min(x + bw, x0 + w), y0 + h), fill=(22, 22, 24))
        x += bw + 1
        idx += 1
        if idx % 7 == 0:
            val = (val * 1103515245 + 12345) & 0x7FFFFFFF
    f_small = ImageFont.truetype(FONT_REGULAR, 10)
    code = f"5 90{(val % 8999) + 1000} {((val >> 8) % 89999) + 10000}"
    draw.text((x0 + 4, y0 + h + 2), code, fill=(30, 30, 32), font=f_small)


def generate_packaging_texture(prod: dict, out_dir: str):
    """Layout (512x512):
    UV layout used consistently by make_products.py:
      x in [0, 256)   (u 0.00..0.50): FRONT label (y: 0 top .. 448 bottom)
      x in [256, 512) (u 0.50..1.00): BACK label  (y: 0 top .. 448 bottom)
      y in [448, 512) (v 0.00..0.125 in GL/Blender UV): Material swatch strip!
        [0..128)   : Base packaging color (sides/body/backwrap)
        [128..256) : Darker accent / lid / cap / trim
        [256..384) : Light cream / paper / wrapper fold
        [384..512) : Metallic silver/aluminum (can rims/lids/caps)
    """
    pid = prod["id"]
    name = prod["name"]
    cat = prod["category"]
    vis = prod["visual"]
    base_rgb = hex_to_rgb(vis["color"])
    label = (vis.get("label") or pid.upper()).upper()
    kind = vis["kind"]

    lum = luminance(base_rgb)
    is_light = lum > 0.52
    dark_accent = shift_color(base_rgb, 0.55) if lum > 0.25 else shift_color(base_rgb, 0.72)
    light_accent = blend(base_rgb, (255, 252, 245), 0.78)
    ink_on_base = (28, 30, 34) if is_light else (252, 250, 246)
    banner_bg = dark_accent if is_light else (252, 250, 244)
    banner_fg = (252, 250, 244) if is_light else dark_accent

    # Special crisp accent for white/near-white products (milk, sugar, cream, toilet_paper, yogurt)
    if lum > 0.82:
        palette_override = {
            "milk_1l": (36, 102, 168),
            "cream_200": (186, 134, 46),
            "sugar_1kg": (38, 128, 178),
            "rice_1kg": (166, 98, 42),
            "yogurt_500": (44, 132, 176),
            "toilet_paper": (46, 146, 178),
            "ice_cream": (176, 108, 46),
        }
        accent_c = palette_override.get(pid, (48, 112, 168))
        dark_accent = accent_c
        banner_bg = accent_c
        banner_fg = (255, 255, 255)

    img = Image.new("RGB", (512, 512), base_rgb)
    draw = ImageDraw.Draw(img)

    # Subtle vertical warmth gradient on front & back (y: 0..448)
    top_c = blend(base_rgb, (255, 255, 255), 0.14)
    bot_c = shift_color(base_rgb, 0.86)
    for y in range(448):
        t = y / 447.0
        row_c = blend(top_c, bot_c, t)
        draw.line((0, y, 511, y), fill=row_c)

    # Top & bottom decorative headers across front & back
    draw.rectangle((0, 0, 511, 56), fill=dark_accent)
    draw.rectangle((0, 56, 511, 64), fill=light_accent)
    draw.rectangle((0, 386, 511, 394), fill=light_accent)
    draw.rectangle((0, 394, 511, 448), fill=dark_accent)

    # Subtle diagonal pattern band on front middle
    band_c = blend(base_rgb, light_accent, 0.25)
    for x in range(-120, 260, 28):
        draw.polygon([(x, 64), (x + 12, 64), (x + 82, 386), (x + 70, 386)], fill=band_c)

    # --- FRONT PANEL (x: 0..255, y: 0..447) ---
    brand = BRAND_NAMES.get(cat, "FRESH AISLE")
    f_brand = fit_font(draw, brand, FONT_BOLD, 224, 17, 11)
    bb = draw.textbbox((0, 0), brand, font=f_brand)
    bw = bb[2] - bb[0]
    draw.text((128 - bw // 2, 18), brand, fill=(252, 250, 245), font=f_brand)

    # Emblem above label
    emblem_fill = blend(dark_accent, (255, 255, 255), 0.35) if lum > 0.82 else (
        light_accent if not is_light else blend(base_rgb, (255, 255, 255), 0.55)
    )
    draw_emblem(draw, 128, 122, 34, cat, dark_accent if is_light else (255, 252, 244), emblem_fill)

    # Main label pill banner (high contrast, ultra-readable at shelf distance)
    draw.rounded_rectangle((14, 178, 242, 274), radius=16, fill=banner_bg, outline=light_accent, width=3)
    f_label = fit_font(draw, label, FONT_EXTRABOLD, 206, 46, 20)
    lb = draw.textbbox((0, 0), label, font=f_label)
    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
    draw.text((128 - lw // 2, 224 - lh // 2 - lb[1] // 2), label, fill=banner_fg, font=f_label)

    # Subtitle
    sub = extract_subtitle(name, label)
    f_sub = fit_font(draw, sub, FONT_SEMIBOLD, 220, 18, 11)
    sb = draw.textbbox((0, 0), sub, font=f_sub)
    sw = sb[2] - sb[0]
    # Subtle backing strip behind subtitle
    draw.rounded_rectangle((22, 294, 234, 330), radius=8, fill=light_accent)
    draw.text((128 - sw // 2, 302), sub, fill=(32, 34, 38), font=f_sub)

    # Quality badge + Net weight in bottom bar
    weight = extract_weight(name)
    f_w = fit_font(draw, f"NET {weight}", FONT_BOLD, 210, 20, 12)
    wb = draw.textbbox((0, 0), f"NET {weight}", font=f_w)
    draw.text((128 - (wb[2] - wb[0]) // 2, 408), f"NET {weight}", fill=(252, 250, 245), font=f_w)

    # Small category pill
    cat_tag = CAT_DISPLAY.get(cat, cat.replace("_", " ").upper())
    f_cat = ImageFont.truetype(FONT_BOLD, 12)
    cb = draw.textbbox((0, 0), cat_tag, font=f_cat)
    cw = cb[2] - cb[0]
    draw.rounded_rectangle((128 - cw // 2 - 10, 344, 128 + cw // 2 + 10, 368), radius=6, fill=dark_accent)
    draw.text((128 - cw // 2, 349), cat_tag, fill=(252, 250, 245), font=f_cat)

    # --- BACK PANEL (x: 256..511, y: 0..447) ---
    draw.line((256, 0, 256, 448), fill=dark_accent, width=2)
    f_bh = ImageFont.truetype(FONT_BOLD, 15)
    draw.text((274, 18), f"{brand}", fill=(252, 250, 245), font=f_bh)

    # Nutrition / Product Info box
    draw.rounded_rectangle((272, 78, 496, 286), radius=8, fill=(252, 250, 246), outline=(50, 52, 56), width=2)
    f_nt = ImageFont.truetype(FONT_EXTRABOLD, 15)
    f_nr = ImageFont.truetype(FONT_REGULAR, 12)
    f_nb = ImageFont.truetype(FONT_BOLD, 12)
    if cat in NON_FOOD_CATS:
        draw.text((284, 88), "PRODUCT INFORMATION", fill=(25, 25, 28), font=f_nt)
        draw.line((280, 110, 488, 110), fill=(35, 35, 38), width=2)
        rows = [
            ("Product", name[:20]),
            ("Net Qty", weight),
            ("Formula", "Gentle & Effective"),
            ("Storage", "Keep cool & dry"),
            ("Recycle", "Widely recycled"),
        ]
    else:
        draw.text((284, 88), "NUTRITION PER 100g", fill=(25, 25, 28), font=f_nt)
        draw.line((280, 110, 488, 110), fill=(35, 35, 38), width=2)
        h = sum(ord(c) for c in pid)
        rows = [
            ("Energy", f"{180 + (h * 17) % 340} kcal"),
            ("Fat", f"{(h % 22) + 0.5:.1f} g"),
            ("Carbohydrate", f"{(h * 3) % 68 + 4:.1f} g"),
            ("Protein", f"{(h * 5) % 18 + 1:.1f} g"),
            ("Salt", f"{((h % 14) + 1) * 0.1:.1f} g"),
        ]
    ry = 118
    for k, v in rows:
        draw.text((284, ry), k, fill=(38, 40, 44), font=f_nb)
        vb = draw.textbbox((0, 0), v, font=f_nr)
        draw.text((484 - (vb[2] - vb[0]), ry), v, fill=(55, 58, 62), font=f_nr)
        draw.line((280, ry + 21, 488, ry + 21), fill=(210, 210, 212), width=1)
        ry += 28
    draw.text((284, 264), "Fresh Aisle Neighbourhood Co.", fill=(95, 98, 104), font=ImageFont.truetype(FONT_REGULAR, 10))

    # Barcode on back
    draw_barcode(draw, 294, 304, 180, 56, pid)

    # Bottom bar back text
    f_tiny = ImageFont.truetype(FONT_SEMIBOLD, 11)
    draw.text((274, 412), f"FRESH AISLE · {weight}", fill=(252, 250, 245), font=f_tiny)

    # --- SWATCH STRIP (y: 448..512) ---
    # 0..128: Base color
    draw.rectangle((0, 448, 127, 511), fill=base_rgb)
    # 128..256: Dark accent / cap / lid
    draw.rectangle((128, 448, 255, 511), fill=dark_accent)
    # 256..384: Light accent / carton crease / bread crust tint
    draw.rectangle((256, 448, 383, 511), fill=light_accent)
    # 384..512: Brushed metal silver (for can tops/rims/jar lids)
    draw.rectangle((384, 448, 511, 511), fill=(214, 218, 222))

    # Build matching roughness & metallic maps (512x512)
    # Default paper/cardboard roughness ~0.62, plastic/bottle/bag ~0.28, metal swatch ~0.22
    label_rough = 158  # ~0.62 matte paper/cardboard
    body_rough = 158
    cap_rough = 75
    if kind in ("bottle_s", "bottle_l", "jar"):
        body_rough = 48   # glossy glass/PET
        label_rough = 135 # semi-matte label
        cap_rough = 72
    elif kind in ("bag", "bar", "pack_big"):
        body_rough = 88   # slight sheen foil/poly
        label_rough = 95
    elif kind in ("can", "can_drink"):
        body_rough = 68
        label_rough = 82 if kind == "can_drink" else 140
    elif kind in ("tub", "tray"):
        body_rough = 76
        label_rough = 115

    rough = Image.new("L", (512, 512), label_rough)
    rdraw = ImageDraw.Draw(rough)
    rdraw.rectangle((0, 448, 127, 511), fill=body_rough)
    rdraw.rectangle((128, 448, 255, 511), fill=cap_rough)
    rdraw.rectangle((256, 448, 383, 511), fill=145)
    rdraw.rectangle((384, 448, 511, 511), fill=55)

    metal = Image.new("L", (512, 512), 180 if kind == "can_drink" else 0)
    mdraw = ImageDraw.Draw(metal)
    mdraw.rectangle((384, 448, 511, 511), fill=235)
    if kind == "can":
        mdraw.rectangle((0, 448, 127, 511), fill=220)

    os.makedirs(out_dir, exist_ok=True)
    img.save(os.path.join(out_dir, f"{pid}_albedo.png"), "PNG", optimize=True)
    rough.save(os.path.join(out_dir, f"{pid}_rough.png"), "PNG", optimize=True)
    metal.save(os.path.join(out_dir, f"{pid}_metal.png"), "PNG", optimize=True)


def generate_potato_texture(out_dir: str):
    """512x512 organic russet potato skin texture."""
    import random
    rng = random.Random(42)
    img = Image.new("RGB", (512, 512), (178, 142, 86))
    draw = ImageDraw.Draw(img)
    for _ in range(900):
        x = rng.randint(0, 511)
        y = rng.randint(0, 511)
        r = rng.randint(4, 24)
        c = rng.choice([(164, 128, 74), (190, 154, 98), (150, 114, 64), (172, 138, 84)])
        draw.ellipse((x - r, y - r, x + r, y + r), fill=c)
    for _ in range(120):
        x = rng.randint(0, 511)
        y = rng.randint(0, 511)
        r = rng.randint(1, 3)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(108, 82, 48))
    os.makedirs(out_dir, exist_ok=True)
    img.save(os.path.join(out_dir, "potato_albedo.png"), "PNG", optimize=True)


def generate_watermelon_texture(out_dir: str):
    """512x512 striped whole watermelon rind texture."""
    img = Image.new("RGB", (512, 512), (42, 126, 62))
    draw = ImageDraw.Draw(img)
    for i in range(12):
        cx = int((i + 0.5) * 512 / 12)
        for y in range(0, 512, 4):
            wobble = int(math.sin(y * 0.09 + i) * 5 + math.sin(y * 0.23 + i * 2) * 3)
            w = 13 + int(math.sin(y * 0.14 + i) * 3)
            draw.rectangle((cx + wobble - w, y, cx + wobble + w, y + 4), fill=(22, 74, 34))
    # Subtle pale blossom/stem poles
    draw.rectangle((0, 0, 511, 24), fill=(58, 108, 46))
    draw.rectangle((0, 488, 511, 511), fill=(72, 120, 52))
    os.makedirs(out_dir, exist_ok=True)
    img.save(os.path.join(out_dir, "watermelon_albedo.png"), "PNG", optimize=True)


def _seed_from_str(s: str) -> int:
    val = 2166136261
    for ch in s:
        val = ((val ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return val


def _height_to_normal_rgb(h: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Convert 2D heightfield [0..1] to tangent-space OpenGL normal map uint8 RGB."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    # Image Y increases downward; OpenGL tangent +Y points up
    nx = -dx
    ny = dy
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        (nx * inv_len) * 0.5 + 0.5,
        (ny * inv_len) * 0.5 + 0.5,
        (nz * inv_len) * 0.5 + 0.5,
    ], axis=-1)
    return np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)


def _fbm_periodic(size: int, sigmas, weights, rng: np.random.Generator) -> np.ndarray:
    acc = np.zeros((size, size), dtype=np.float32)
    for sig, w in zip(sigmas, weights):
        n = rng.standard_normal((size, size)).astype(np.float32)
        n = gaussian_filter(n, sigma=sig, mode="wrap")
        std = float(n.std())
        if std > 1e-6:
            n = (n - float(n.mean())) / std
        acc += n * w
    return acc


def generate_product_normal(pid: str, kind: str, out_dir: str, size: int = 512):
    """Generate a 512x512 tangent-space OpenGL normal map tailored to visual.kind."""
    rng = np.random.default_rng(_seed_from_str(pid))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size  # 0 top -> 1 bottom

    # Keep swatch strip (y >= 448) mostly neutral/subtle so rim/cap swatches stay clean
    label_mask = np.clip((444.0 - yy) / 8.0, 0.0, 1.0)
    h = np.zeros((size, size), dtype=np.float32)
    strength = 2.0

    if kind in ("box_small", "box_tall", "pack_big", "carton"):
        # Paperboard micro-grain + crisp seam/crease/fold edge normals
        grain = _fbm_periodic(size, (1.2, 4.0, 14.0), (0.35, 0.35, 0.30), rng)
        h += 0.06 * grain
        # Vertical fold seams at panel borders (x=0, 256, 511) and top/bottom tuck flaps
        px_front = np.minimum(xx, np.abs(255.0 - xx))
        px_back = np.minimum(np.abs(xx - 256.0), 511.0 - xx)
        edge_x = np.minimum(px_front, px_back)
        edge_top = np.abs(yy - 56.0)
        edge_bot = np.abs(yy - 394.0)
        # Embossed panel frame + subtle crease grooves
        crease_x = -0.45 * np.exp(-0.5 * (edge_x / 2.2) ** 2)
        crease_top = -0.35 * np.exp(-0.5 * (edge_top / 2.0) ** 2)
        crease_bot = -0.35 * np.exp(-0.5 * (edge_bot / 2.0) ** 2)
        # Subtle label banner emboss on front panel (14..242, 178..274)
        in_x = np.clip((xx - 14.0) / 3.0, 0.0, 1.0) * np.clip((242.0 - xx) / 3.0, 0.0, 1.0)
        in_y = np.clip((yy - 178.0) / 3.0, 0.0, 1.0) * np.clip((274.0 - yy) / 3.0, 0.0, 1.0)
        banner = 0.14 * in_x * in_y
        if kind == "pack_big":
            # Soft poly-wrap pillowing / roll bumps inside pack
            h += 0.22 * np.sin(u * 6.0 * math.pi) * np.sin(v * 2.0 * math.pi) * label_mask
        h += (crease_x + crease_top + crease_bot + banner) * label_mask
        # Subtle corrugated flute hints on carton/pack_big
        if kind == "carton":
            h += 0.08 * np.exp(-0.5 * ((yy - 64.0) / 2.0) ** 2) * label_mask
        strength = 2.8

    elif kind in ("can", "can_drink"):
        # Subtle horizontal beaded rib normals + top/bottom rim groove
        ribs = 0.18 * np.sin(2.0 * math.pi * v * (26.0 if kind == "can" else 8.0))
        if kind == "can_drink":
            ribs *= 0.25  # beverage cans are smoother aluminum
        # Rim grooves near top/bottom of label region (y=12, 434)
        rim_top = -0.55 * np.exp(-0.5 * ((yy - 12.0) / 2.5) ** 2)
        rim_bot = -0.55 * np.exp(-0.5 * ((yy - 434.0) / 2.5) ** 2)
        # Can overlap vertical seam on back edge (x=508)
        seam = -0.35 * np.exp(-0.5 * ((np.minimum(xx, 511.0 - xx)) / 1.8) ** 2)
        metal_grain = _fbm_periodic(size, (0.8, 12.0), (0.5, 0.5), rng)
        h += (ribs + rim_top + rim_bot + seam + 0.03 * metal_grain) * label_mask
        strength = 2.5 if kind == "can" else 1.8

    elif kind == "bag":
        # Soft diagonal crinkle/fold normals + heat-seal crimp ridges at top/bottom
        crinkle_1 = _fbm_periodic(size, (18.0, 9.0, 3.5), (0.50, 0.35, 0.15), rng)
        # Directional diagonal creases
        diag1 = np.sin((u * 3.0 + v * 2.2) * 2.0 * math.pi + crinkle_1 * 1.4)
        diag2 = np.sin((u * 2.5 - v * 3.1) * 2.0 * math.pi + crinkle_1 * 1.1)
        folds = 0.24 * crinkle_1 + 0.14 * (diag1 * 0.5 + diag2 * 0.5)
        # Heat-seal vertical crimp ridges at top (y<40) & bottom (y>408)
        crimp_env = np.clip((42.0 - yy) / 14.0, 0.0, 1.0) + np.clip((yy - 406.0) / 14.0, 0.0, 1.0)
        crimp_env = np.clip(crimp_env, 0.0, 1.0) * label_mask
        crimp = 0.38 * np.sin(xx * (2.0 * math.pi / 8.0)) * crimp_env
        h += folds * label_mask * (1.0 - 0.5 * crimp_env) + crimp
        strength = 2.6

    elif kind in ("bottle_s", "bottle_l", "jar"):
        # Smooth subtle label edge step + horizontal glass/PET mold & grip ridges
        edge_top = np.clip((yy - 58.0) / 3.0, 0.0, 1.0)
        edge_bot = np.clip((390.0 - yy) / 3.0, 0.0, 1.0)
        label_step = 0.22 * edge_top * edge_bot
        # Subtle horizontal mold/grip rings above & below label band
        grip_zone = 1.0 - edge_top * edge_bot
        grip_rings = 0.22 * np.sin(2.0 * math.pi * v * 34.0) * grip_zone
        micro = _fbm_periodic(size, (3.0, 10.0), (0.6, 0.4), rng)
        h += (label_step + grip_rings + 0.03 * micro) * label_mask
        strength = 2.2

    elif kind == "bar":
        # Subtle foil wrap seam & chocolate segment embossing underneath
        # 4x2 chocolate segment blocks centered on front panel (x: 18..238, y: 78..370)
        sx_grid = np.sin(np.clip((xx - 18.0) / 220.0, 0.0, 1.0) * 4.0 * math.pi)
        sy_grid = np.sin(np.clip((yy - 78.0) / 292.0, 0.0, 1.0) * 2.0 * math.pi)
        in_bar = (
            np.clip((xx - 20.0) / 6.0, 0.0, 1.0)
            * np.clip((236.0 - xx) / 6.0, 0.0, 1.0)
            * np.clip((yy - 80.0) / 6.0, 0.0, 1.0)
            * np.clip((368.0 - yy) / 6.0, 0.0, 1.0)
        )
        segments = 0.28 * np.abs(sx_grid) ** 0.55 * np.abs(sy_grid) ** 0.55 * in_bar
        # Back foil overlap seam along center of back panel (x=384)
        back_seam = -0.35 * np.exp(-0.5 * ((xx - 384.0) / 2.2) ** 2)
        foil = 0.06 * _fbm_periodic(size, (2.0, 7.0), (0.5, 0.5), rng)
        h += (segments + back_seam + foil) * label_mask
        strength = 2.6

    elif kind in ("tub", "tray") and pid != "croissants":
        # Lid rim crease + subtle side ribs
        rim_crease = -0.45 * np.exp(-0.5 * ((yy - 60.0) / 2.5) ** 2)
        base_lip = 0.18 * np.exp(-0.5 * ((yy - 392.0) / 3.0) ** 2)
        ribs = 0.09 * np.sin(2.0 * math.pi * u * (24.0 if kind == "tub" else 16.0))
        ribs *= np.clip((yy - 64.0) / 10.0, 0.0, 1.0) * np.clip((386.0 - yy) / 10.0, 0.0, 1.0)
        micro = 0.04 * _fbm_periodic(size, (2.5, 9.0), (0.5, 0.5), rng)
        h += (rim_crease + base_lip + ribs + micro) * label_mask
        strength = 2.4

    elif kind in ("loaf",) or pid == "croissants":
        # Baked bread crust bubbles, scoring & rustic micro-texture
        crust = _fbm_periodic(size, (1.5, 4.5, 14.0), (0.45, 0.35, 0.20), rng)
        pits = -0.25 * np.clip(-crust - 0.8, 0.0, 2.0)
        h += 0.28 * crust + pits
        strength = 2.2

    else:
        # Produce / produce_big organic dimple/grain micro-normals tailored per item
        if pid in ("orange",):
            # Citrus peel dimples
            p1 = _fbm_periodic(size, (1.4, 2.8), (0.7, 0.3), rng)
            h += 0.22 * p1
            strength = 2.0
        elif pid in ("apple", "tomato", "onion"):
            # Smooth waxy skin with subtle organic waviness
            p1 = _fbm_periodic(size, (4.0, 16.0), (0.5, 0.5), rng)
            h += 0.12 * p1
            strength = 1.4
        elif pid in ("banana",):
            # Subtle fibrous longitudinal peel grain
            n = rng.standard_normal((size, size)).astype(np.float32)
            fibers = gaussian_filter(n, sigma=(1.2, 18.0), mode="wrap")
            fibers /= max(float(fibers.std()), 1e-6)
            h += 0.14 * fibers + 0.06 * _fbm_periodic(size, (6.0, 18.0), (0.6, 0.4), rng)
            strength = 1.5
        elif pid in ("carrot",):
            # Subtle horizontal root rings + earthy micro-grain
            rings = 0.14 * np.sin(2.0 * math.pi * v * 28.0 + 0.8 * _fbm_periodic(size, (12.0,), (1.0,), rng))
            h += rings + 0.10 * _fbm_periodic(size, (2.0, 6.0), (0.6, 0.4), rng)
            strength = 1.8
        elif pid in ("lettuce",):
            # Soft leafy veins and crinkles
            h += 0.26 * _fbm_periodic(size, (2.2, 7.0, 18.0), (0.4, 0.4, 0.2), rng)
            strength = 2.1
        elif pid in ("pumpkin",):
            # Subtle vertical ribs + organic rind bump
            ribs = 0.18 * np.sin(2.0 * math.pi * u * 10.0)
            h += ribs + 0.14 * _fbm_periodic(size, (3.0, 10.0), (0.6, 0.4), rng)
            strength = 1.8
        elif pid in ("potato",):
            # Rough earthy russet skin with pits/eyes
            grain = _fbm_periodic(size, (1.5, 5.0, 16.0), (0.45, 0.35, 0.20), rng)
            pits = -0.30 * np.clip(-grain - 0.9, 0.0, 2.0)
            h += 0.30 * grain + pits
            strength = 2.8
        elif pid in ("watermelon",):
            # Smooth waxy rind with subtle stripe ripples
            stripes = 0.10 * np.sin(2.0 * math.pi * u * 12.0)
            h += stripes + 0.08 * _fbm_periodic(size, (4.0, 14.0), (0.5, 0.5), rng)
            strength = 1.4
        else:
            h += 0.16 * _fbm_periodic(size, (2.0, 8.0), (0.6, 0.4), rng)
            strength = 1.8

    nrm_rgb = _height_to_normal_rgb(h, strength=strength)
    os.makedirs(out_dir, exist_ok=True)
    Image.fromarray(nrm_rgb, "RGB").save(os.path.join(out_dir, f"{pid}_normal.png"), "PNG", optimize=True)


def main():
    args = sys.argv[1:]
    only_missing = "--only-missing" in args
    pos_args = [a for a in args if not a.startswith("--")]
    out_dir = pos_args[0] if len(pos_args) > 0 else "/tmp/fresh_aisle_labels"
    prod_out_dir = os.path.join(REPO_ROOT, "assets", "products")
    with open(os.path.join(REPO_ROOT, "data", "products.json"), "r", encoding="utf-8") as f:
        prods = json.load(f)["products"]
    count = 0
    normal_count = 0
    for p in prods:
        pid = p["id"]
        if only_missing and os.path.exists(os.path.join(prod_out_dir, f"{pid}.glb")):
            continue
        kind = p["visual"]["kind"]
        if kind not in ("produce", "produce_big"):
            generate_packaging_texture(p, out_dir)
            count += 1
        generate_product_normal(pid, kind, out_dir)
        normal_count += 1
    if not only_missing:
        generate_potato_texture(out_dir)
        generate_watermelon_texture(out_dir)
    print(f"Generated {count} packaging textures + {normal_count} normal maps in {out_dir}")


if __name__ == "__main__":
    main()
