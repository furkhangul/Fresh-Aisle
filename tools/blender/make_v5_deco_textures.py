#!/usr/bin/env python3
"""Generate procedural PBR textures for the 6 V5 decoration props into /tmp/fa_v5_deco_tex/.

Run with system python3 (requires Pillow + numpy):
  python3 tools/blender/make_v5_deco_textures.py
"""

from __future__ import annotations

import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
FONT_EXTRABOLD = os.path.join(FONT_DIR, "Poppins-ExtraBold.ttf")
FONT_BOLD = os.path.join(FONT_DIR, "Poppins-Bold.ttf")
FONT_REG = os.path.join(FONT_DIR, "Poppins-Regular.ttf")
TEX_TMP = "/tmp/fa_v5_deco_tex"


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if os.path.exists(path):
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _height_to_normal(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / norm) * 0.5 + 0.5, (ny / norm) * 0.5 + 0.5, (nz / norm) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def _save_tex(arr: np.ndarray, filename: str, mode: str = "RGB") -> str:
    os.makedirs(TEX_TMP, exist_ok=True)
    p = os.path.join(TEX_TMP, filename)
    Image.fromarray(arr, mode=mode).save(p, "PNG", optimize=True)
    return p


def make_oak_textures() -> None:
    w, h = 512, 512
    rng = np.random.default_rng(101)
    y = np.linspace(0, 1, h, endpoint=False)[:, None]
    x = np.linspace(0, 1, w, endpoint=False)[None, :]
    grain = (
        0.5
        + 0.25 * np.sin(2.0 * np.pi * (x * 9.0 + 0.14 * np.sin(2.0 * np.pi * y * 2.0)))
        + 0.14 * np.sin(2.0 * np.pi * (x * 23.0 + 0.08 * np.sin(2.0 * np.pi * y * 5.0)))
        + 0.08 * rng.normal(0.0, 0.35, (h, w))
    )
    grain = np.clip(grain, 0.0, 1.0)
    r = np.clip((0.64 + 0.18 * (grain - 0.5)) * 255, 0, 255)
    g = np.clip((0.46 + 0.15 * (grain - 0.5)) * 255, 0, 255)
    b = np.clip((0.29 + 0.10 * (grain - 0.5)) * 255, 0, 255)
    _save_tex(np.stack([r, g, b], axis=-1).astype(np.uint8), "oak_albedo.png", "RGB")
    _save_tex(np.clip((0.46 + 0.22 * (1.0 - grain)) * 255, 0, 255).astype(np.uint8), "oak_roughness.png", "L")
    _save_tex(_height_to_normal(grain, strength=1.8), "oak_normal.png", "RGB")


def make_ceramic_textures() -> None:
    w, h = 512, 512
    rng = np.random.default_rng(102)
    x = np.linspace(0, 1, w, endpoint=False)[None, :]
    y = np.linspace(0, 1, h, endpoint=False)[:, None]
    flutes = 0.5 + 0.5 * np.sin(2.0 * np.pi * x * 18.0)
    speck = rng.normal(0.0, 0.025, (h, w))
    band = 0.04 * np.sin(2.0 * np.pi * y * 4.0)
    ht = np.clip(flutes * 0.8 + speck + band, 0.0, 1.0)
    r = np.clip((0.83 - 0.09 * (1.0 - y) + 0.04 * flutes + speck) * 255, 0, 255)
    g = np.clip((0.84 - 0.04 * (1.0 - y) + 0.04 * flutes + speck) * 255, 0, 255)
    b = np.clip((0.77 - 0.08 * (1.0 - y) + 0.03 * flutes + speck) * 255, 0, 255)
    _save_tex(np.stack([r, g, b], axis=-1).astype(np.uint8), "ceramic_albedo.png", "RGB")
    _save_tex(np.clip((0.26 + 0.14 * (1.0 - flutes) + np.abs(speck)) * 255, 0, 255).astype(np.uint8), "ceramic_roughness.png", "L")
    _save_tex(_height_to_normal(ht, strength=2.6), "ceramic_normal.png", "RGB")


def make_leaf_texture() -> None:
    w, h = 512, 512
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    mid_dist = np.abs(x - 0.5) * 2.0
    vein = np.exp(-(mid_dist * 18.0) ** 2)
    side_vein = np.exp(-((np.sin((y - mid_dist * 0.42) * np.pi * 10.0)) * 6.0) ** 2) * (mid_dist > 0.06)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:, :, 0] = np.clip(46 + 34 * y + 26 * vein + 14 * side_vein, 0, 255)
    arr[:, :, 1] = np.clip(104 + 42 * y + 32 * vein + 18 * side_vein, 0, 255)
    arr[:, :, 2] = np.clip(58 + 20 * y + 18 * vein + 10 * side_vein, 0, 255)
    _save_tex(arr.astype(np.uint8), "leaf_albedo.png", "RGB")
    _save_tex(np.clip((0.36 + 0.20 * (1.0 - vein)) * 255, 0, 255).astype(np.uint8), "leaf_roughness.png", "L")


def make_welcome_mat_textures() -> None:
    w, h = 1024, 640
    rng = np.random.default_rng(104)
    y = np.arange(h)[:, None]
    x = np.arange(w)[None, :]
    weave = np.clip(0.5 + 0.22 * np.sin(x * 0.55) * np.cos(y * 0.55) + 0.18 * rng.normal(0.0, 0.5, (h, w)), 0.0, 1.0)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :, 0] = np.clip((0.68 + 0.14 * (weave - 0.5)) * 255, 0, 255)
    base[:, :, 1] = np.clip((0.52 + 0.12 * (weave - 0.5)) * 255, 0, 255)
    base[:, :, 2] = np.clip((0.33 + 0.09 * (weave - 0.5)) * 255, 0, 255)
    img = Image.fromarray(base.astype(np.uint8), mode="RGB")
    d = ImageDraw.Draw(img)
    forest = (31, 69, 53)
    d.rounded_rectangle([42, 42, w - 42, h - 42], radius=24, outline=forest, width=18)
    d.rounded_rectangle([72, 72, w - 72, h - 72], radius=14, outline=forest, width=6)
    cx = w // 2
    d.polygon([(cx - 56, 175), (cx - 10, 128), (cx, 175)], fill=forest)
    d.polygon([(cx + 56, 175), (cx + 10, 128), (cx, 175)], fill=forest)
    d.line([cx - 120, 180, cx + 120, 180], fill=forest, width=6)
    d.text((cx, 336), "WELCOME", fill=forest, font=_font(FONT_EXTRABOLD, 134), anchor="mm")
    d.text((cx, 466), "OPEN DAILY  •  LOCAL & FRESH", fill=(46, 86, 68), font=_font(FONT_BOLD, 34), anchor="mm")
    os.makedirs(TEX_TMP, exist_ok=True)
    img.save(os.path.join(TEX_TMP, "welcome_mat_albedo.png"), "PNG", optimize=True)
    _save_tex(np.clip((0.88 + 0.10 * (1.0 - weave)) * 255, 0, 255).astype(np.uint8), "welcome_mat_roughness.png", "L")
    _save_tex(_height_to_normal(weave, strength=2.8), "welcome_mat_normal.png", "RGB")


def make_clock_dial_texture() -> None:
    s = 512
    img = Image.new("RGB", (s, s), (248, 244, 234))
    d = ImageDraw.Draw(img)
    cx = cy = s // 2
    d.ellipse([24, 24, s - 24, s - 24], fill=(249, 246, 238), outline=(214, 206, 190), width=6)
    for i in range(60):
        a = math.radians(i * 6 - 90)
        is_hr = (i % 5 == 0)
        r_out = 216
        r_in = 190 if is_hr else 202
        col = (34, 52, 44) if is_hr else (120, 126, 120)
        d.line([cx + math.cos(a) * r_in, cy + math.sin(a) * r_in,
                cx + math.cos(a) * r_out, cy + math.sin(a) * r_out], fill=col, width=7 if is_hr else 3)
    f_num = _font(FONT_BOLD, 56)
    for num, ang in (("12", -90), ("3", 0), ("6", 90), ("9", 180)):
        a = math.radians(ang)
        d.text((cx + math.cos(a) * 146, cy + math.sin(a) * 146 + 2), num, fill=(31, 48, 41), font=f_num, anchor="mm")
    d.text((cx, 326), "MARKET TIME", fill=(108, 118, 112), font=_font(FONT_REG, 22), anchor="mm")
    os.makedirs(TEX_TMP, exist_ok=True)
    img.save(os.path.join(TEX_TMP, "clock_dial_albedo.png"), "PNG", optimize=True)


def make_poster_triptych_textures() -> None:
    specs = [
        ("poster_mini_1.png", (42, 107, 84), (242, 236, 220), "FRESH", "PRODUCE", "LOCAL FARMS", "leaf"),
        ("poster_mini_2.png", (196, 122, 62), (248, 240, 224), "BAKED", "DAILY", "WARM MORNINGS", "wheat"),
        ("poster_mini_3.png", (52, 68, 86), (240, 234, 222), "ROAST", "COFFEE", "SMALL BATCH", "cup"),
    ]
    os.makedirs(TEX_TMP, exist_ok=True)
    w, h = 512, 640
    for fname, bg, ink_l, l1, l2, sub, motif in specs:
        img = Image.new("RGB", (w, h), (248, 245, 238))
        d = ImageDraw.Draw(img)
        d.rectangle([42, 42, w - 42, h - 42], fill=bg)
        d.rectangle([62, 62, w - 62, h - 62], outline=ink_l, width=4)
        cx = w // 2
        if motif == "leaf":
            d.ellipse([cx - 64, 152, cx + 64, 280], fill=(230, 169, 58))
            d.polygon([(cx - 42, 250), (cx - 10, 182), (cx + 46, 174), (cx + 28, 244)], fill=(42, 107, 84), outline=ink_l, width=5)
            d.line([cx - 38, 248, cx + 38, 182], fill=ink_l, width=4)
        elif motif == "wheat":
            d.pieslice([cx - 80, 174, cx + 80, 310], start=180, end=360, fill=(246, 226, 178), outline=ink_l, width=5)
            for dx in (-30, 0, 30):
                d.line([cx + dx - 10, 198, cx + dx + 10, 222], fill=bg, width=5)
        else:
            d.rounded_rectangle([cx - 50, 184, cx + 50, 268], radius=18, fill=ink_l)
            d.arc([cx + 34, 198, cx + 78, 248], start=270, end=90, fill=ink_l, width=9)
            for sx in (-18, 4, 24):
                d.line([cx + sx, 164, cx + sx - 4, 138], fill=(230, 169, 58), width=6)
        d.text((cx, 356), l1, fill=ink_l, font=_font(FONT_EXTRABOLD, 68), anchor="mm")
        d.text((cx, 428), l2, fill=(236, 196, 102), font=_font(FONT_EXTRABOLD, 60), anchor="mm")
        d.line([cx - 90, 488, cx + 90, 488], fill=ink_l, width=4)
        d.text((cx, 530), sub, fill=ink_l, font=_font(FONT_BOLD, 28), anchor="mm")
        img.save(os.path.join(TEX_TMP, fname), "PNG", optimize=True)


def main() -> None:
    make_oak_textures()
    make_ceramic_textures()
    make_leaf_texture()
    make_welcome_mat_textures()
    make_clock_dial_texture()
    make_poster_triptych_textures()
    files = sorted(os.listdir(TEX_TMP))
    print(f"Generated {len(files)} textures in {TEX_TMP}: {', '.join(files)}")


if __name__ == "__main__":
    main()
