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
from PIL import Image, ImageDraw, ImageFont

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
}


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
    cat_tag = cat.upper()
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
    if cat == "household":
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


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "/tmp/fresh_aisle_labels"
    with open(os.path.join(REPO_ROOT, "data", "products.json"), "r", encoding="utf-8") as f:
        prods = json.load(f)["products"]
    count = 0
    for p in prods:
        if p["visual"]["kind"] not in ("produce", "produce_big"):
            generate_packaging_texture(p, out_dir)
            count += 1
    generate_potato_texture(out_dir)
    generate_watermelon_texture(out_dir)
    print(f"Generated {count} packaging textures + potato/watermelon textures in {out_dir}")


if __name__ == "__main__":
    main()
