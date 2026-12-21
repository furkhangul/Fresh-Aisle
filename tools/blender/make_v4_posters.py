#!/usr/bin/env python3
"""Generate 5 matching seasonal promo posters (1024x1536 PNG) for Fresh Aisle V4
plus a crisp 512x512 chalkboard graphic for school_chalkboard_easel.glb.

All artwork is original procedural graphic design with fictional "FRESH AISLE"
branding and SIL OFL 1.1 Poppins fonts from tools/blender/fonts/.

Run:
  python3 tools/blender/make_v4_posters.py
"""
from __future__ import annotations
import argparse
import math
import os
import random
import tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
POSTER_DIR = os.path.join(REPO_ROOT, "assets", "seasonal", "posters")

FONT_EXTRABOLD = os.path.join(FONT_DIR, "Poppins-ExtraBold.ttf")
FONT_BOLD = os.path.join(FONT_DIR, "Poppins-Bold.ttf")
FONT_SEMIBOLD = os.path.join(FONT_DIR, "Poppins-SemiBold.ttf")
FONT_REGULAR = os.path.join(FONT_DIR, "Poppins-Regular.ttf")

# Render at 2x supersampling then downsample for crisp anti-aliased edges
SS = 2
W, H = 1024 * SS, 1536 * SS
OUT_W, OUT_H = 1024, 1536


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size * SS)


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def make_gradient(w: int, h: int, top_hex: str, mid_hex: str, bot_hex: str, mid_pos: float = 0.52) -> Image.Image:
    t = np.array(hex_rgb(top_hex), dtype=np.float32)
    m = np.array(hex_rgb(mid_hex), dtype=np.float32)
    b = np.array(hex_rgb(bot_hex), dtype=np.float32)
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    out = np.zeros((h, w, 3), dtype=np.float32)
    lo = y <= mid_pos
    hi = ~lo
    u_lo = (y[lo] / mid_pos)[:, None]
    u_hi = ((y[hi] - mid_pos) / (1.0 - mid_pos))[:, None]
    out[lo[:, 0]] = (t * (1.0 - u_lo) + m * u_lo)[:, None, :]
    out[hi[:, 0]] = (m * (1.0 - u_hi) + b * u_hi)[:, None, :]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).convert("RGBA")


def add_radial_glow(base: Image.Image, cx: int, cy: int, radius: int, color_hex: str, strength: float = 0.45) -> Image.Image:
    w, h = base.size
    yy, xx = np.ogrid[:h, :w]
    d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / float(radius * radius)
    alpha = np.clip(1.0 - d2, 0.0, 1.0) ** 2.0 * (255.0 * strength)
    r, g, b = hex_rgb(color_hex)
    overlay = np.zeros((h, w, 4), dtype=np.uint8)
    overlay[..., 0] = r
    overlay[..., 1] = g
    overlay[..., 2] = b
    overlay[..., 3] = alpha.astype(np.uint8)
    return Image.alpha_composite(base, Image.fromarray(overlay))


def draw_centered(draw: ImageDraw.ImageDraw, text: str, y: int, font: ImageFont.FreeTypeFont,
                  fill, spacing: int = 0, shadow_offset: tuple[int, int] | None = None,
                  shadow_fill=(0, 0, 0, 80)):
    if spacing == 0:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        x = (W - tw) // 2 - bbox[0]
        if shadow_offset:
            draw.text((x + shadow_offset[0] * SS, y + shadow_offset[1] * SS), text, font=font, fill=shadow_fill)
        draw.text((x, y), text, font=font, fill=fill)
        return bbox[3] - bbox[1]
    widths = [draw.textbbox((0, 0), ch, font=font)[2] - draw.textbbox((0, 0), ch, font=font)[0] for ch in text]
    sp = spacing * SS
    total = sum(widths) + sp * (len(text) - 1)
    x = (W - total) // 2
    max_h = 0
    for ch, cw in zip(text, widths):
        bb = draw.textbbox((0, 0), ch, font=font)
        if shadow_offset:
            draw.text((x - bb[0] + shadow_offset[0] * SS, y + shadow_offset[1] * SS), ch, font=font, fill=shadow_fill)
        draw.text((x - bb[0], y), ch, font=font, fill=fill)
        x += cw + sp
        max_h = max(max_h, bb[3] - bb[1])
    return max_h


def draw_pill(draw: ImageDraw.ImageDraw, cx: int, cy: int, text: str, font: ImageFont.FreeTypeFont,
              bg_fill, text_fill, pad_x: int = 34, pad_y: int = 14, border_fill=None, border_w: int = 0):
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pw = tw + pad_x * 2 * SS
    ph = th + pad_y * 2 * SS
    x0, y0 = cx - pw // 2, cy - ph // 2
    x1, y1 = cx + pw // 2, cy + ph // 2
    draw.rounded_rectangle([x0, y0, x1, y1], radius=ph // 2, fill=bg_fill,
                           outline=border_fill, width=border_w * SS if border_fill else 0)
    draw.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), text, font=font, fill=text_fill)


def draw_frame_border(draw: ImageDraw.ImageDraw, color, inset: int = 44, width: int = 4, inner: bool = True):
    i = inset * SS
    draw.rounded_rectangle([i, i, W - i, H - i], radius=24 * SS, outline=color, width=width * SS)
    if inner:
        j = (inset + 14) * SS
        c = (color[0], color[1], color[2], int(color[3] * 0.45)) if len(color) == 4 else color
        draw.rounded_rectangle([j, j, W - j, H - j], radius=18 * SS, outline=c, width=max(2, width // 2) * SS)


def draw_star(draw: ImageDraw.ImageDraw, cx: float, cy: float, r_out: float, r_in: float,
              points: int, fill, rot: float = -math.pi / 2):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / points
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    draw.polygon(pts, fill=fill)


def draw_snowflake(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color, width: int = 4):
    w = max(2, width * SS // 2)
    for k in range(6):
        a = k * math.pi / 3.0
        ex, ey = cx + math.cos(a) * r, cy + math.sin(a) * r
        draw.line([(cx, cy), (ex, ey)], fill=color, width=w)
        for frac, bl in ((0.55, 0.32), (0.78, 0.22)):
            bx, by = cx + math.cos(a) * r * frac, cy + math.sin(a) * r * frac
            for side in (-1, 1):
                ba = a + side * math.pi / 3.4
                draw.line([(bx, by), (bx + math.cos(ba) * r * bl, by + math.sin(ba) * r * bl)], fill=color, width=w)


def draw_crescent(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color, bg_cut: tuple | None = None,
                  tilt: float = -0.35):
    # Draw onto a clean local RGBA mask so it composites properly over gradients
    sz = int(r * 2.8)
    layer = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    c = sz / 2.0
    ld.ellipse([c - r, c - r, c + r, c + r], fill=color)
    dx = math.cos(tilt) * r * 0.42
    dy = math.sin(tilt) * r * 0.42
    rc = r * 0.80
    ld.ellipse([c + dx - rc, c + dy - rc, c + dx + rc, c + dy + rc], fill=(0, 0, 0, 0))
    return layer, (int(cx - c), int(cy - c))


def draw_brand_footer(draw: ImageDraw.ImageDraw, color, accent, sub_text: str):
    f_brand = load_font(FONT_BOLD, 30)
    f_sub = load_font(FONT_REGULAR, 21)
    y_line = H - 178 * SS
    draw.line([(170 * SS, y_line), (W - 170 * SS, y_line)], fill=accent, width=3 * SS)
    draw_centered(draw, "FRESH AISLE", H - 156 * SS, f_brand, fill=color, spacing=8)
    draw_centered(draw, sub_text, H - 112 * SS, f_sub, fill=(color[0], color[1], color[2], 215), spacing=2)


def save_poster(img: Image.Image, filename: str):
    os.makedirs(POSTER_DIR, exist_ok=True)
    out_path = os.path.join(POSTER_DIR, filename)
    final = img.convert("RGB").resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
    final.save(out_path, "PNG", optimize=True)
    print(f"Saved {os.path.relpath(out_path, REPO_ROOT)} ({os.path.getsize(out_path)} B)")


# =====================================================================
# 1. Winter & Christmas Poster
# =====================================================================
def make_winter_poster():
    img = make_gradient(W, H, "#0D2B38", "#154A42", "#0E2D28", mid_pos=0.55)
    img = add_radial_glow(img, W // 2, int(H * 0.56), 540 * SS, "#E8B95B", strength=0.30)
    img = add_radial_glow(img, W // 2, int(H * 0.25), 420 * SS, "#4AA3A2", strength=0.18).convert("RGB")

    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(42)

    # Subtle bokeh & snowflakes
    for _ in range(36):
        sx = rng.randint(80 * SS, W - 80 * SS)
        sy = rng.randint(90 * SS, H - 200 * SS)
        sr = rng.randint(4, 14) * SS
        a = rng.randint(24, 75)
        d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 245, 220, a))
    for cx, cy, r, a in [
        (165, 250, 48, 130), (855, 310, 56, 120), (140, 620, 34, 110),
        (885, 700, 42, 115), (210, 990, 28, 95), (810, 1080, 36, 105),
        (310, 190, 20, 120), (720, 175, 24, 110),
    ]:
        draw_snowflake(d, cx * SS, cy * SS, r * SS, (238, 246, 250, a), width=4)

    # Soft snowy hills at bottom of illustration zone
    d.ellipse([-220 * SS, 1090 * SS, 760 * SS, 1520 * SS], fill=(224, 238, 242, 245))
    d.ellipse([300 * SS, 1070 * SS, 1260 * SS, 1520 * SS], fill=(241, 247, 249, 255))
    # Bottom band mask so footer sits cleanly on deep evergreen
    d.rectangle([0, 1265 * SS, W, H], fill=(12, 39, 34, 255))

    # Stylized layered Christmas tree
    cx = W // 2
    # Trunk & planter
    d.rectangle([cx - 34 * SS, 1105 * SS, cx + 34 * SS, 1185 * SS], fill=hex_rgb("#5A3B28"))
    d.polygon([(cx - 95 * SS, 1170 * SS), (cx + 95 * SS, 1170 * SS),
               (cx + 72 * SS, 1265 * SS), (cx - 72 * SS, 1265 * SS)], fill=hex_rgb("#A82C2E"))
    d.rectangle([cx - 102 * SS, 1156 * SS, cx + 102 * SS, 1178 * SS], fill=hex_rgb("#E3B44C"))

    tiers = [
        (930, 1120, 285, "#195C3F", "#124731"),
        (775, 975, 240, "#1E6F4B", "#16553A"),
        (635, 825, 195, "#258258", "#1B6443"),
        (515, 680, 145, "#2E9666", "#227550"),
    ]
    for y_top, y_bot, hw, col_l, col_r in tiers:
        # Left bright half & right shaded half
        d.polygon([(cx, y_top * SS), (cx - hw * SS, y_bot * SS), (cx, (y_bot + 16) * SS)], fill=hex_rgb(col_l))
        d.polygon([(cx, y_top * SS), (cx + hw * SS, y_bot * SS), (cx, (y_bot + 16) * SS)], fill=hex_rgb(col_r))
        # Soft snow tip accents
        d.line([(cx - hw * SS + 8 * SS, (y_bot - 2) * SS), (cx, (y_bot + 14) * SS),
                (cx + hw * SS - 8 * SS, (y_bot - 2) * SS)], fill=(235, 248, 245, 95), width=6 * SS)

    # Golden garland curves
    for y0, y1, hw in [(665, 705, 110), (805, 855, 165), (960, 1020, 220)]:
        pts = []
        for i in range(25):
            t = i / 24.0
            px = cx + (t * 2.0 - 1.0) * hw * SS
            py = (y0 + (y1 - y0) * (1.0 - (t * 2.0 - 1.0) ** 2)) * SS
            pts.append((px, py))
        d.line(pts, fill=hex_rgb("#F2C963"), width=9 * SS)
        for px, py in pts[2::4]:
            d.ellipse([px - 9 * SS, py - 9 * SS, px + 9 * SS, py + 9 * SS], fill=(255, 245, 195, 255))

    # Colorful baubles (dx relative to center 512, in 1x poster coords)
    baubles = [
        (-58, 635, 17, "#D93B3B"), (42, 650, 15, "#F2C963"),
        (-105, 785, 20, "#F2C963"), (95, 795, 19, "#D93B3B"), (-10, 745, 16, "#55A8E0"),
        (-135, 935, 22, "#D93B3B"), (125, 920, 21, "#E8F0F2"),
        (-45, 905, 18, "#F2C963"), (48, 955, 19, "#55A8E0"),
        (-175, 1075, 22, "#F2C963"), (160, 1068, 22, "#D93B3B"),
        (-72, 1062, 20, "#E8F0F2"), (76, 1085, 18, "#F2C963"),
    ]
    for dx, by, br, col in baubles:
        bx = cx + dx * SS
        by_s = by * SS
        br_s = br * SS
        d.ellipse([bx - br_s, by_s - br_s, bx + br_s, by_s + br_s], fill=hex_rgb(col))
        d.ellipse([bx - br_s * 0.45, by_s - br_s * 0.55, bx - br_s * 0.05, by_s - br_s * 0.15],
                  fill=(255, 255, 255, 175))

    # Glowing gifts flanking planter
    for gx, gy, gw, gh, box_c, rib_c in [
        (255, 1140, 130, 125, "#C83434", "#F2C963"),
        (645, 1165, 125, 100, "#246B99", "#F7EBD0"),
        (735, 1110, 95, 155, "#F2E6CE", "#C83434"),
    ]:
        d.rounded_rectangle([gx * SS, gy * SS, (gx + gw) * SS, (gy + gh) * SS], radius=8 * SS, fill=hex_rgb(box_c))
        d.rectangle([(gx + gw // 2 - 11) * SS, gy * SS, (gx + gw // 2 + 11) * SS, (gy + gh) * SS], fill=hex_rgb(rib_c))
        d.rectangle([gx * SS, (gy + gh // 2 - 11) * SS, (gx + gw) * SS, (gy + gh // 2 + 11) * SS], fill=hex_rgb(rib_c))
        # Bow
        mx = (gx + gw // 2) * SS
        d.ellipse([mx - 28 * SS, (gy - 22) * SS, mx, gy * SS + 6 * SS], outline=hex_rgb(rib_c), width=7 * SS)
        d.ellipse([mx, (gy - 22) * SS, mx + 28 * SS, gy * SS + 6 * SS], outline=hex_rgb(rib_c), width=7 * SS)

    # Top glowing star
    draw_star(d, cx, 492 * SS, 58 * SS, 24 * SS, 5, (255, 219, 102, 255))
    draw_star(d, cx, 492 * SS, 34 * SS, 14 * SS, 5, (255, 247, 200, 255))

    # Header typography
    draw_pill(d, cx, 130 * SS, "SEASONAL SPECIAL", load_font(FONT_BOLD, 24),
              bg_fill=hex_rgb("#B82D32"), text_fill=(255, 248, 232, 255),
              border_fill=hex_rgb("#E8B95B"), border_w=3)
    draw_centered(d, "WINTER", 190 * SS, load_font(FONT_EXTRABOLD, 118),
                  fill=(255, 250, 240, 255), spacing=6, shadow_offset=(0, 6))
    draw_centered(d, "& CHRISTMAS", 316 * SS, load_font(FONT_BOLD, 70),
                  fill=hex_rgb("#F2C963"), spacing=5, shadow_offset=(0, 4))
    draw_centered(d, "WARM SAVINGS • FESTIVE TREATS", 408 * SS, load_font(FONT_SEMIBOLD, 25),
                  fill=(218, 238, 235, 240), spacing=4)

    # Decorative border & footer
    draw_brand_footer(d, (255, 248, 232, 255), (232, 185, 91, 175), "Freshness for every cozy gathering")
    draw_frame_border(d, (232, 185, 91, 215), inset=42, width=4)
    save_poster(img, "poster_winter_christmas.png")


# =====================================================================
# 2. Spring & Easter Poster
# =====================================================================
def make_spring_poster():
    img = make_gradient(W, H, "#FFF7EA", "#E6F6EC", "#C9EED9", mid_pos=0.58)
    img = add_radial_glow(img, W // 2, int(H * 0.42), 540 * SS, "#FFE2A0", strength=0.35).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")

    # Cheerful pastel bunting across upper arc
    bunting_colors = ["#F49CB5", "#F9D66B", "#86D3B8", "#BFA6E8", "#8DC8F2"]
    rope = []
    for i in range(41):
        t = i / 40.0
        px = (44 + t * (1024 - 88)) * SS
        py = (445 + 78 * math.sin(t * math.pi)) * SS
        rope.append((px, py))
    d.line(rope, fill=hex_rgb("#78A88D"), width=5 * SS)
    for k in range(9):
        i0 = 2 + k * 4
        i1 = i0 + 4
        p0, p1 = rope[i0], rope[i1]
        mx = 0.5 * (p0[0] + p1[0])
        my = 0.5 * (p0[1] + p1[1]) + 86 * SS
        d.polygon([p0, p1, (mx, my)], fill=hex_rgb(bunting_colors[k % len(bunting_colors)]))

    # Meadow rolling hills
    d.ellipse([-260 * SS, 980 * SS, 780 * SS, 1480 * SS], fill=hex_rgb("#9ED8B0"))
    d.ellipse([280 * SS, 955 * SS, 1320 * SS, 1480 * SS], fill=hex_rgb("#88CCA0"))
    d.ellipse([-120 * SS, 1085 * SS, 1140 * SS, 1520 * SS], fill=hex_rgb("#6FBC8B"))
    d.rectangle([0, 1270 * SS, W, H], fill=hex_rgb("#3C7D5C"))

    # Stylized tulips flanking basket
    def draw_tulip(tx, ty, h_len, color, tilt=0.0):
        bx, by = tx * SS, ty * SS
        hx = (tx + math.sin(tilt) * h_len) * SS
        hy = (ty - math.cos(tilt) * h_len) * SS
        d.line([(bx, by), (hx, hy)], fill=hex_rgb("#3E8A5B"), width=10 * SS)
        # Leaves
        d.polygon([(bx, by - 40 * SS), (bx - 42 * SS, by - 125 * SS), (bx - 6 * SS, by - 90 * SS)], fill=hex_rgb("#4C9E69"))
        d.polygon([(bx, by - 35 * SS), (bx + 42 * SS, by - 115 * SS), (bx + 6 * SS, by - 82 * SS)], fill=hex_rgb("#3E8A5B"))
        # Cup petals
        r = 38 * SS
        d.ellipse([hx - r * 0.85, hy - r * 1.15, hx + r * 0.85, hy + r * 0.5], fill=hex_rgb(color))
        d.polygon([(hx - r * 0.85, hy - r * 0.35), (hx - r * 0.85, hy - r * 1.2), (hx - r * 0.25, hy - r * 0.65)], fill=hex_rgb(color))
        d.polygon([(hx + r * 0.85, hy - r * 0.35), (hx + r * 0.85, hy - r * 1.2), (hx + r * 0.25, hy - r * 0.65)], fill=hex_rgb(color))
        d.polygon([(hx - r * 0.35, hy - r * 0.65), (hx, hy - r * 1.38), (hx + r * 0.35, hy - r * 0.65)], fill=hex_rgb(color))

    draw_tulip(135, 1140, 225, "#F27999", -0.13)
    draw_tulip(220, 1152, 168, "#F7C948", 0.06)
    draw_tulip(885, 1138, 220, "#F29D52", 0.13)
    draw_tulip(805, 1155, 168, "#B08BE8", -0.07)

    # Central woven basket & painted eggs
    cx = W // 2
    # Handle reaching cleanly down into basket rim
    d.arc([cx - 210 * SS, 625 * SS, cx + 210 * SS, 1120 * SS], start=180, end=360,
          fill=hex_rgb("#B87E45"), width=24 * SS)
    d.rectangle([cx - 210 * SS, 870 * SS, cx - 186 * SS, 948 * SS], fill=hex_rgb("#B87E45"))
    d.rectangle([cx + 186 * SS, 870 * SS, cx + 210 * SS, 948 * SS], fill=hex_rgb("#B87E45"))
    # Eggs peeking above basket rim
    eggs = [
        (cx - 125 * SS, 910 * SS, 62 * SS, 82 * SS, "#F49CB5", "#FFF5F8"),
        (cx + 122 * SS, 912 * SS, 62 * SS, 82 * SS, "#8DC8F2", "#E8F6FF"),
        (cx - 48 * SS, 875 * SS, 66 * SS, 88 * SS, "#F9D66B", "#FFF9DE"),
        (cx + 46 * SS, 880 * SS, 64 * SS, 85 * SS, "#BFA6E8", "#F3EDFC"),
        (cx, 922 * SS, 66 * SS, 88 * SS, "#7ED6B2", "#E7FBF3"),
    ]
    for ex, ey, rx, ry, base_c, pat_c in eggs:
        d.ellipse([ex - rx, ey - ry, ex + rx, ey + ry], fill=hex_rgb(base_c))
        d.line([(ex - rx + 10 * SS, ey - 8 * SS), (ex + rx - 10 * SS, ey - 8 * SS)], fill=hex_rgb(pat_c), width=11 * SS)
        d.ellipse([ex - 10 * SS, ey + 18 * SS, ex + 10 * SS, ey + 38 * SS], fill=hex_rgb(pat_c))
        d.ellipse([ex - rx * 0.55, ey - ry * 0.65, ex - rx * 0.25, ey - ry * 0.35], fill=(255, 255, 255, 130))

    # Basket body
    d.polygon([(cx - 245 * SS, 945 * SS), (cx + 245 * SS, 945 * SS),
               (cx + 182 * SS, 1205 * SS), (cx - 182 * SS, 1205 * SS)], fill=hex_rgb("#C98F50"))
    for row in range(985, 1190, 44):
        frac = (row - 945) / 260.0
        hw = int(245 - frac * 63)
        d.line([(cx - hw * SS, row * SS), (cx + hw * SS, row * SS)], fill=hex_rgb("#A66F37"), width=6 * SS)
    d.rounded_rectangle([cx - 258 * SS, 930 * SS, cx + 258 * SS, 966 * SS], radius=16 * SS, fill=hex_rgb("#D8A060"))
    # Ribbon bow on front rim
    d.polygon([(cx, 948 * SS), (cx - 58 * SS, 916 * SS), (cx - 58 * SS, 980 * SS)], fill=hex_rgb("#F27999"))
    d.polygon([(cx, 948 * SS), (cx + 58 * SS, 916 * SS), (cx + 58 * SS, 980 * SS)], fill=hex_rgb("#F27999"))
    d.ellipse([cx - 20 * SS, 928 * SS, cx + 20 * SS, 968 * SS], fill=hex_rgb("#D95B7E"))

    # Little floating blossom petals (keep clear of title text)
    rng = random.Random(7)
    for _ in range(18):
        px = rng.randint(85 * SS, W - 85 * SS)
        py = rng.randint(520 * SS, 840 * SS)
        r = rng.randint(8, 15) * SS
        col = rng.choice(["#F49CB5", "#F9D66B", "#BFA6E8", "#FFFFFF"])
        d.ellipse([px - r, py - r * 0.6, px + r, py + r * 0.6], fill=hex_rgb(col))

    # Header typography
    draw_pill(d, cx, 130 * SS, "HELLO, BLOSSOM SEASON", load_font(FONT_BOLD, 23),
              bg_fill=hex_rgb("#3C7D5C"), text_fill=(255, 252, 244, 255))
    draw_centered(d, "SPRING", 188 * SS, load_font(FONT_EXTRABOLD, 122),
                  fill=hex_rgb("#2C6649"), spacing=6, shadow_offset=(0, 4), shadow_fill=(255, 255, 255, 160))
    draw_centered(d, "& EASTER", 318 * SS, load_font(FONT_BOLD, 74),
                  fill=hex_rgb("#DF6184"), spacing=5)
    draw_centered(d, "FRESH PRODUCE • SWEET TREATS • FLOWERS", 408 * SS, load_font(FONT_SEMIBOLD, 23),
                  fill=hex_rgb("#48755E"), spacing=3)

    draw_brand_footer(d, (255, 252, 244, 255), (244, 196, 108, 195), "Locally picked flavors in full bloom")
    draw_frame_border(d, (60, 125, 92, 180), inset=42, width=4)
    save_poster(img, "poster_spring_easter.png")


# =====================================================================
# 3. Halloween Poster
# =====================================================================
def make_halloween_poster():
    img = make_gradient(W, H, "#1A102B", "#3B1A4F", "#120A1E", mid_pos=0.52)
    img = add_radial_glow(img, W // 2, int(H * 0.44), 390 * SS, "#FF9A3C", strength=0.36)
    img = add_radial_glow(img, W // 2, int(H * 0.72), 450 * SS, "#FF6E1A", strength=0.28).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")

    cx = W // 2
    # Harvest full moon
    moon_y = 665 * SS
    d.ellipse([cx - 210 * SS, moon_y - 210 * SS, cx + 210 * SS, moon_y + 210 * SS], fill=hex_rgb("#FFE0A3"))
    d.ellipse([cx - 115 * SS, moon_y - 95 * SS, cx - 55 * SS, moon_y - 35 * SS], fill=(235, 194, 125, 130))
    d.ellipse([cx + 45 * SS, moon_y + 40 * SS, cx + 125 * SS, moon_y + 115 * SS], fill=(235, 194, 125, 110))

    # Stars (avoiding central header text band)
    rng = random.Random(13)
    for _ in range(30):
        sx = rng.randint(80 * SS, W - 80 * SS)
        sy = rng.randint(435 * SS, 780 * SS)
        sr = rng.randint(6, 14) * SS
        draw_star(d, sx, sy, sr, sr * 0.4, 4, (255, 224, 163, rng.randint(100, 210)))
    for sx, sy, sr in [(130, 195, 11), (890, 200, 13), (125, 340, 9), (900, 355, 11)]:
        draw_star(d, sx * SS, sy * SS, sr * SS, sr * 0.4 * SS, 4, (255, 224, 163, 190))

    # Cute stylized flying bats
    def draw_bat(bx, by, scale):
        s = scale * SS
        pts = [
            (bx, by + 6 * s), (bx - 16 * s, by - 14 * s), (bx - 42 * s, by - 18 * s),
            (bx - 56 * s, by + 4 * s), (bx - 34 * s, by + 2 * s), (bx - 22 * s, by + 16 * s),
            (bx - 8 * s, by + 6 * s), (bx, by + 12 * s),
            (bx + 8 * s, by + 6 * s), (bx + 22 * s, by + 16 * s), (bx + 34 * s, by + 2 * s),
            (bx + 56 * s, by + 4 * s), (bx + 42 * s, by - 18 * s), (bx + 16 * s, by - 14 * s),
        ]
        d.polygon(pts, fill=hex_rgb("#140B21"))

    draw_bat(270 * SS, 575 * SS, 1.55)
    draw_bat(740 * SS, 535 * SS, 1.25)
    draw_bat(620 * SS, 675 * SS, 1.05)

    # Corner cobwebs
    def draw_web(ox, oy, sx, sy, r):
        for i in range(6):
            a = i * (math.pi / 2.0) / 5.0
            d.line([(ox, oy), (ox + sx * math.cos(a) * r, oy + sy * math.sin(a) * r)],
                   fill=(235, 220, 250, 90), width=3 * SS)
        for ring in (0.28, 0.54, 0.80):
            pts = []
            for i in range(6):
                a = i * (math.pi / 2.0) / 5.0
                pts.append((ox + sx * math.cos(a) * r * ring, oy + sy * math.sin(a) * r * ring))
            d.line(pts, fill=(235, 220, 250, 80), width=3 * SS)

    draw_web(42 * SS, 42 * SS, 1, 1, 210 * SS)
    draw_web(W - 42 * SS, 42 * SS, -1, 1, 210 * SS)

    # Dark hills
    d.ellipse([-260 * SS, 1020 * SS, 820 * SS, 1520 * SS], fill=hex_rgb("#1D102D"))
    d.ellipse([260 * SS, 1005 * SS, 1280 * SS, 1520 * SS], fill=hex_rgb("#160B24"))
    d.rectangle([0, 1265 * SS, W, H], fill=hex_rgb("#0F071A"))

    # Glowing Jack-o'-lantern trio
    def draw_pumpkin(px, py, rx, ry, col_a, col_b, smile=True):
        # Stem
        d.polygon([(px - 14 * SS, py - ry + 14 * SS), (px + 10 * SS, py - ry + 14 * SS),
                   (px + 20 * SS, py - ry - 44 * SS), (px - 6 * SS, py - ry - 42 * SS)],
                  fill=hex_rgb("#3C6E3B"))
        # Outer lobes
        d.ellipse([px - rx, py - ry, px + rx, py + ry], fill=hex_rgb(col_b))
        d.ellipse([px - rx * 0.68, py - ry * 1.02, px + rx * 0.68, py + ry * 1.02], fill=hex_rgb(col_a))
        d.ellipse([px - rx * 0.34, py - ry * 1.03, px + rx * 0.34, py + ry * 1.03], fill=hex_rgb("#FF8A2B"))
        # Carved glowing eyes & mouth
        glow = hex_rgb("#FFE680")
        ew = rx * 0.25
        ey = py - ry * 0.14
        d.polygon([(px - rx * 0.44, ey + ew * 0.5), (px - rx * 0.22, ey - ew * 0.7), (px - rx * 0.06, ey + ew * 0.5)], fill=glow)
        d.polygon([(px + rx * 0.44, ey + ew * 0.5), (px + rx * 0.22, ey - ew * 0.7), (px + rx * 0.06, ey + ew * 0.5)], fill=glow)
        d.polygon([(px - ew * 0.32, py + ry * 0.16), (px, py - ry * 0.02), (px + ew * 0.32, py + ry * 0.16)], fill=glow)
        if smile:
            m_pts = [
                (px - rx * 0.48, py + ry * 0.28),
                (px - rx * 0.28, py + ry * 0.42),
                (px - rx * 0.12, py + ry * 0.30),
                (px + rx * 0.12, py + ry * 0.30),
                (px + rx * 0.28, py + ry * 0.42),
                (px + rx * 0.48, py + ry * 0.28),
                (px + rx * 0.36, py + ry * 0.58),
                (px, py + ry * 0.66),
                (px - rx * 0.36, py + ry * 0.58),
            ]
            d.polygon(m_pts, fill=glow)

    draw_pumpkin(245 * SS, 1085 * SS, 125 * SS, 108 * SS, "#E86814", "#C94E0B")
    draw_pumpkin(780 * SS, 1095 * SS, 120 * SS, 102 * SS, "#EC731B", "#CC550E")
    draw_pumpkin(cx, 1055 * SS, 185 * SS, 156 * SS, "#F57C1F", "#D45910")

    # Header typography
    draw_pill(d, cx, 130 * SS, "SPOOKY SAVINGS", load_font(FONT_BOLD, 24),
              bg_fill=hex_rgb("#F2751A"), text_fill=hex_rgb("#1A0D2B"))
    draw_centered(d, "HALLOWEEN", 196 * SS, load_font(FONT_EXTRABOLD, 106),
                  fill=hex_rgb("#FFAE42"), spacing=4, shadow_offset=(0, 6), shadow_fill=(12, 4, 24, 180))
    draw_centered(d, "TRICK OR TREAT AISLE", 322 * SS, load_font(FONT_BOLD, 54),
                  fill=(255, 242, 224, 255), spacing=4)
    draw_centered(d, "CANDY • PUMPKINS • PARTY DECOR", 398 * SS, load_font(FONT_SEMIBOLD, 24),
                  fill=hex_rgb("#D6B8FF"), spacing=4)

    draw_brand_footer(d, (255, 242, 220, 255), (245, 138, 42, 180), "Frightfully fresh deals all month")
    draw_frame_border(d, (245, 138, 42, 215), inset=42, width=4)
    save_poster(img, "poster_halloween.png")


# =====================================================================
# 4. Eid & Ramadan Poster
# =====================================================================
def make_eid_poster():
    img = make_gradient(W, H, "#072A32", "#0C4E59", "#072E36", mid_pos=0.52)
    img = add_radial_glow(img, W // 2, int(H * 0.56), 540 * SS, "#F2C65A", strength=0.28)
    img = add_radial_glow(img, W // 2, int(H * 0.25), 360 * SS, "#1C8E96", strength=0.24).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")

    cx = W // 2
    gold = hex_rgb("#F2C65A")
    gold_soft = (242, 198, 90, 145)
    cream = (255, 247, 226, 255)

    # Ornate pointed arch motif framing central lantern (clean single open arch)
    arch_w, arch_top, arch_bot = 360 * SS, 480 * SS, 1210 * SS
    arch_mid = arch_top + 250 * SS
    d.arc([cx - arch_w, arch_top, cx + arch_w, arch_top + 500 * SS], start=180, end=360,
          fill=gold_soft, width=5 * SS)
    d.line([(cx - arch_w, arch_mid), (cx - arch_w, arch_bot - 40 * SS)], fill=gold_soft, width=5 * SS)
    d.line([(cx + arch_w, arch_mid), (cx + arch_w, arch_bot - 40 * SS)], fill=gold_soft, width=5 * SS)
    d.arc([cx - arch_w, arch_bot - 80 * SS, cx - arch_w + 80 * SS, arch_bot], start=90, end=180,
          fill=gold_soft, width=5 * SS)
    d.arc([cx + arch_w - 80 * SS, arch_bot - 80 * SS, cx + arch_w, arch_bot], start=0, end=90,
          fill=gold_soft, width=5 * SS)
    d.line([(cx - arch_w + 40 * SS, arch_bot), (cx + arch_w - 40 * SS, arch_bot)], fill=gold_soft, width=5 * SS)

    # Sparkles & 8-pointed geometric stars (kept outside headline box)
    rng = random.Random(99)
    for _ in range(28):
        sx = rng.randint(85 * SS, W - 85 * SS)
        sy = rng.randint(460 * SS, 1180 * SS)
        sr = rng.randint(7, 16) * SS
        draw_star(d, sx, sy, sr, sr * 0.42, 4, (242, 198, 90, rng.randint(90, 210)))
    for sx, sy, sr in [(135, 220, 12), (890, 215, 13), (130, 345, 10), (895, 355, 11)]:
        draw_star(d, sx * SS, sy * SS, sr * SS, sr * 0.45 * SS, 4, (242, 198, 90, 200))
    for sx, sy, sr in [(175, 580, 26), (850, 560, 28), (210, 955, 24), (815, 965, 26)]:
        draw_star(d, sx * SS, sy * SS, sr * SS, sr * 0.56 * SS, 8, (242, 198, 90, 220))

    # Central crescent moon behind/above lantern
    cres, pos = draw_crescent(d, cx, 615 * SS, 104 * SS, (246, 206, 102, 255), tilt=-0.42)
    img.paste(cres, pos, cres)
    d = ImageDraw.Draw(img, "RGBA")
    draw_star(d, cx + 82 * SS, 570 * SS, 30 * SS, 12 * SS, 5, (255, 246, 205, 255))

    # Hanging ornate brass fanous lanterns (chains start cleanly from arch)
    def draw_fanous(lx, ly_top, chain_y0, scale):
        s = scale * SS
        # Hanging chain
        d.line([(lx, chain_y0), (lx, ly_top)], fill=gold, width=max(3, int(4 * s)))
        # Top ring
        d.ellipse([lx - 18 * s, ly_top - 10 * s, lx + 18 * s, ly_top + 26 * s], outline=gold, width=max(3, int(5 * s)))
        # Dome cap
        d.pieslice([lx - 68 * s, ly_top + 18 * s, lx + 68 * s, ly_top + 135 * s], start=180, end=360, fill=hex_rgb("#D9A53E"))
        d.rounded_rectangle([lx - 80 * s, ly_top + 70 * s, lx + 80 * s, ly_top + 96 * s], radius=8 * s, fill=gold)
        # Warm glowing glass body
        body_pts = [(lx - 68 * s, ly_top + 96 * s), (lx + 68 * s, ly_top + 96 * s),
                    (lx + 46 * s, ly_top + 265 * s), (lx - 46 * s, ly_top + 265 * s)]
        d.polygon(body_pts, fill=hex_rgb("#FFCC66"))
        d.polygon([(lx - 32 * s, ly_top + 104 * s), (lx + 32 * s, ly_top + 104 * s),
                   (lx + 22 * s, ly_top + 258 * s), (lx - 22 * s, ly_top + 258 * s)], fill=hex_rgb("#FFF1B8"))
        # Brass filigree mullions
        d.polygon(body_pts, outline=hex_rgb("#9E6F1D"), width=max(3, int(6 * s)))
        d.line([(lx, ly_top + 96 * s), (lx, ly_top + 265 * s)], fill=hex_rgb("#B38024"), width=max(2, int(5 * s)))
        d.arc([lx - 34 * s, ly_top + 122 * s, lx + 34 * s, ly_top + 250 * s], start=180, end=360,
              fill=hex_rgb("#B38024"), width=max(2, int(4 * s)))
        # Tapered pedestal base
        d.rounded_rectangle([lx - 58 * s, ly_top + 265 * s, lx + 58 * s, ly_top + 290 * s], radius=8 * s, fill=gold)
        d.polygon([(lx - 52 * s, ly_top + 290 * s), (lx + 52 * s, ly_top + 290 * s),
                   (lx + 68 * s, ly_top + 330 * s), (lx - 68 * s, ly_top + 330 * s)], fill=hex_rgb("#C99636"))
        d.ellipse([lx - 12 * s, ly_top + 328 * s, lx + 12 * s, ly_top + 365 * s], fill=gold)

    draw_fanous(235 * SS, 545 * SS, 470 * SS, 0.88)
    draw_fanous(789 * SS, 545 * SS, 470 * SS, 0.88)
    draw_fanous(cx, 735 * SS, 695 * SS, 1.26)

    # Subtle bottom dark teal band
    d.rectangle([0, 1265 * SS, W, H], fill=hex_rgb("#062329"))

    # Header typography
    draw_pill(d, cx, 130 * SS, "RAMADAN & EID COLLECTION", load_font(FONT_BOLD, 22),
              bg_fill=hex_rgb("#115D69"), text_fill=cream,
              border_fill=gold, border_w=3)
    draw_centered(d, "RAMADAN", 190 * SS, load_font(FONT_EXTRABOLD, 108),
                  fill=cream, spacing=6, shadow_offset=(0, 5))
    draw_centered(d, "& EID MUBARAK", 316 * SS, load_font(FONT_BOLD, 66),
                  fill=gold, spacing=5)
    draw_centered(d, "DATES • SWEETS • FAMILY FEAST ESSENTIALS", 408 * SS, load_font(FONT_SEMIBOLD, 22),
                  fill=(206, 238, 240, 235), spacing=3)

    draw_brand_footer(d, cream, (242, 198, 90, 185), "Sharing warmth, flavor & generosity")
    draw_frame_border(d, (242, 198, 90, 225), inset=42, width=4)
    save_poster(img, "poster_eid_ramadan.png")


# =====================================================================
# 5. Back to School Poster
# =====================================================================
def make_school_poster():
    img = make_gradient(W, H, "#FFF9EE", "#EEF5FC", "#DDEBF9", mid_pos=0.58).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")

    cx = W // 2
    # Subtle notebook grid lines in background
    for gx in range(80 * SS, W - 60 * SS, 64 * SS):
        d.line([(gx, 60 * SS), (gx, H - 180 * SS)], fill=(140, 178, 224, 42), width=2)
    for gy in range(80 * SS, H - 180 * SS, 64 * SS):
        d.line([(60 * SS, gy), (W - 60 * SS, gy)], fill=(140, 178, 224, 42), width=2)
    # Red margin rule
    d.line([(135 * SS, 60 * SS), (135 * SS, H - 180 * SS)], fill=(230, 110, 110, 60), width=4)

    # Top primary bunting
    p_cols = ["#E3473C", "#F4B93B", "#2B6CB0", "#32965D", "#F07A2E"]
    rope = [(int((46 + (i / 36.0) * (1024 - 92)) * SS),
             int((438 + 64 * math.sin((i / 36.0) * math.pi)) * SS)) for i in range(37)]
    d.line(rope, fill=hex_rgb("#3A4F6B"), width=5 * SS)
    for k in range(9):
        p0, p1 = rope[k * 4], rope[k * 4 + 4]
        mx = 0.5 * (p0[0] + p1[0])
        my = 0.5 * (p0[1] + p1[1]) + 84 * SS
        d.polygon([p0, p1, (mx, my)], fill=hex_rgb(p_cols[k % len(p_cols)]))

    # Giant slanted pencils behind central apple & books
    def draw_pencil_upright(px, py_top, body_h, col_hex, width_p=78):
        hw = (width_p * 0.5) * SS
        x0, x1 = px - hw, px + hw
        # Eraser & silver ferrule
        d.rounded_rectangle([x0, py_top, x1, py_top + 68 * SS], radius=18 * SS, fill=hex_rgb("#F097A5"))
        d.rectangle([x0, py_top + 52 * SS, x1, py_top + 102 * SS], fill=hex_rgb("#BFC8D1"))
        d.line([(x0, py_top + 68 * SS), (x1, py_top + 68 * SS)], fill=hex_rgb("#9AA5B1"), width=4 * SS)
        d.line([(x0, py_top + 86 * SS), (x1, py_top + 86 * SS)], fill=hex_rgb("#9AA5B1"), width=4 * SS)
        # Body
        by0, by1 = py_top + 102 * SS, py_top + (102 + body_h) * SS
        d.rectangle([x0, by0, x1, by1], fill=hex_rgb(col_hex))
        d.rectangle([x0 + hw * 0.55, by0, x1 - hw * 0.55, by1], fill=(255, 255, 255, 55))
        # Wood cone & graphite tip
        tip_y = by1 + 92 * SS
        d.polygon([(x0, by1), (x1, by1), (px, tip_y)], fill=hex_rgb("#EBC79B"))
        d.polygon([(px - hw * 0.32, by1 + 60 * SS), (px + hw * 0.32, by1 + 60 * SS), (px, tip_y)],
                  fill=hex_rgb("#2C3540"))

    draw_pencil_upright(225 * SS, 585 * SS, 470, "#F4B93B", 82)
    draw_pencil_upright(795 * SS, 605 * SS, 450, "#32965D", 82)

    # Stacked hardcover books (coords in 1x poster space, centered on 512)
    books = [
        (512 - 260, 1095, 520, 118, "#234E87", "#F2C65A"),
        (512 - 230, 985, 460, 112, "#D99529", "#FFF6E0"),
        (512 - 205, 885, 410, 102, "#C93D38", "#F9E2D2"),
    ]
    for bx, by, bw, bh, cover, stripe in books:
        d.rounded_rectangle([bx * SS, by * SS, (bx + bw) * SS, (by + bh) * SS], radius=16 * SS, fill=hex_rgb(cover))
        # Cream page block edge
        d.rounded_rectangle([(bx + 42) * SS, (by + 16) * SS, (bx + bw - 16) * SS, (by + bh - 16) * SS],
                            radius=8 * SS, fill=hex_rgb("#FAF3E0"))
        # Cover spine & accent bands
        d.rectangle([bx * SS, (by + 18) * SS, (bx + 24) * SS, (by + bh - 18) * SS], fill=hex_rgb(stripe))
        d.rectangle([(bx + 42) * SS, (by + 42) * SS, (bx + bw - 16) * SS, (by + 54) * SS], fill=(224, 212, 186, 180))
        d.rectangle([(bx + 42) * SS, (by + 70) * SS, (bx + bw - 16) * SS, (by + 80) * SS], fill=(224, 212, 186, 180))

    # Big shiny red apple resting solidly on top book (y=885)
    ay = 768 * SS
    # Stem & crisp green leaf
    d.line([(cx, ay - 88 * SS), (cx + 16 * SS, ay - 164 * SS)], fill=hex_rgb("#6E472B"), width=18 * SS)
    d.polygon([(cx + 10 * SS, ay - 130 * SS), (cx + 96 * SS, ay - 172 * SS),
               (cx + 112 * SS, ay - 118 * SS), (cx + 42 * SS, ay - 98 * SS)], fill=hex_rgb("#3EA35E"))
    # Apple body lobes closer together for plump classic shape
    d.ellipse([cx - 122 * SS, ay - 102 * SS, cx + 44 * SS, ay + 122 * SS], fill=hex_rgb("#D6352F"))
    d.ellipse([cx - 44 * SS, ay - 102 * SS, cx + 122 * SS, ay + 122 * SS], fill=hex_rgb("#E3473C"))
    d.ellipse([cx - 88 * SS, ay - 86 * SS, cx + 88 * SS, ay + 116 * SS], fill=hex_rgb("#E3473C"))
    # Soft glossy highlight
    d.ellipse([cx - 80 * SS, ay - 52 * SS, cx - 44 * SS, ay + 12 * SS], fill=hex_rgb("#F28880"))

    # Deep navy footer band
    d.rectangle([0, 1265 * SS, W, H], fill=hex_rgb("#1D3557"))

    # Header typography
    draw_pill(d, cx, 130 * SS, "FRESH START DEALS", load_font(FONT_BOLD, 24),
              bg_fill=hex_rgb("#E3473C"), text_fill=(255, 252, 244, 255))
    draw_centered(d, "BACK TO", 184 * SS, load_font(FONT_EXTRABOLD, 110),
                  fill=hex_rgb("#1D3557"), spacing=5)
    draw_centered(d, "SCHOOL", 300 * SS, load_font(FONT_EXTRABOLD, 116),
                  fill=hex_rgb("#2B6CB0"), spacing=6, shadow_offset=(0, 4), shadow_fill=(255, 255, 255, 180))

    draw_brand_footer(d, (255, 252, 244, 255), (244, 185, 59, 215), "Lunchboxes • Snacks • Supplies")
    draw_frame_border(d, (29, 53, 87, 200), inset=42, width=4)
    save_poster(img, "poster_back_to_school.png")


# =====================================================================
# Chalkboard graphic (512x512) for school_chalkboard_easel.glb
# =====================================================================
def make_chalkboard_texture(out_path: str):
    sz = 512
    img = Image.new("RGB", (sz, sz), hex_rgb("#24332C"))
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(2026)

    # Subtle chalk dust smudges
    for _ in range(90):
        x0 = rng.randint(0, sz)
        y0 = rng.randint(0, sz)
        rx = rng.randint(18, 80)
        ry = rng.randint(10, 45)
        d.ellipse([x0 - rx, y0 - ry, x0 + rx, y0 + ry], fill=(230, 238, 232, rng.randint(2, 7)))

    # Hand-drawn-feel double chalk border
    d.rounded_rectangle([24, 24, sz - 24, sz - 24], radius=14, outline=(242, 240, 228, 210), width=4)
    d.rounded_rectangle([36, 36, sz - 36, sz - 36], radius=10, outline=(242, 206, 108, 165), width=2)

    f_top = ImageFont.truetype(FONT_BOLD, 30)
    f_big = ImageFont.truetype(FONT_EXTRABOLD, 68)
    f_mid = ImageFont.truetype(FONT_SEMIBOLD, 26)
    f_sub = ImageFont.truetype(FONT_REGULAR, 22)

    def ctext(txt, y, font, fill):
        bb = d.textbbox((0, 0), txt, font=font)
        d.text(((sz - (bb[2] - bb[0])) // 2 - bb[0], y), txt, font=font, fill=fill)

    ctext("FRESH AISLE", 62, f_top, (242, 206, 108, 235))
    d.line([(115, 106), (sz - 115, 106)], fill=(242, 240, 228, 150), width=3)
    ctext("BACK TO", 136, f_big, (248, 246, 236, 245))
    ctext("SCHOOL", 216, f_big, (242, 206, 108, 245))

    # Cute chalk apple icon
    ax, ay = sz // 2, 332
    d.ellipse([ax - 32, ay - 26, ax + 10, ay + 30], fill=hex_rgb("#E36A62"))
    d.ellipse([ax - 10, ay - 26, ax + 32, ay + 30], fill=hex_rgb("#E36A62"))
    d.line([(ax, ay - 22), (ax + 6, ay - 42)], fill=(195, 155, 112, 235), width=5)
    d.polygon([(ax + 4, ay - 32), (ax + 30, ay - 44), (ax + 28, ay - 22)], fill=(122, 198, 134, 225))

    # Chalk stars
    for sx, sy, sr in [(108, 332, 16), (404, 332, 16), (82, 185, 11), (430, 185, 11)]:
        pts = []
        for i in range(10):
            r = sr if i % 2 == 0 else sr * 0.42
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((sx + math.cos(a) * r, sy + math.sin(a) * r))
        d.polygon(pts, fill=(242, 206, 108, 220))

    d.line([(92, 386), (sz - 92, 386)], fill=(242, 240, 228, 130), width=2)
    ctext("Snacks • Lunchboxes • Supplies", 400, f_mid, (238, 242, 236, 225))
    ctext("Aisle 1  •  All Month Long", 436, f_sub, (186, 214, 198, 215))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    print(f"Saved chalkboard texture {out_path} ({os.path.getsize(out_path)} B)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--chalkboard", default=os.path.join(tempfile.gettempdir(), "v4_chalkboard_bts.png"))
    args = parser.parse_args()

    make_winter_poster()
    make_spring_poster()
    make_halloween_poster()
    make_eid_poster()
    make_school_poster()
    make_chalkboard_texture(args.chalkboard)
    print("Done! All 5 seasonal posters + chalkboard texture generated.")


if __name__ == "__main__":
    main()
