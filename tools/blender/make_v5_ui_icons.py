#!/usr/bin/env python3
"""Generate Fresh Aisle V5 64x64 RGBA UI icon pack and assets/ui/icons/icons.json.

Produces 46 consistent flat-vector-style icons (4x supersampled 256x256 -> 64x64 RGBA PNG,
transparent background, 4 px safe margin, UIKit palette):
  - 13 phone app icons (app_today .. app_stats)
  - 8 V5 feature icons (tip_card, challenges, alert, wish_list, highlights, low_stock, reorder, suggest_price)
  - 25 achievement icons (ach_<id>.png, keyed by exact id from data/achievements.json)

Run:
  python3 tools/blender/make_v5_ui_icons.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Callable, Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "assets" / "ui" / "icons"
ACH_PATH = REPO_ROOT / "data" / "achievements.json"
FONT_BOLD_PATH = REPO_ROOT / "tools" / "blender" / "fonts" / "Poppins-ExtraBold.ttf"
FONT_SEMI_PATH = REPO_ROOT / "tools" / "blender" / "fonts" / "Poppins-Bold.ttf"

S = 256  # 4x supersample canvas -> 64x64
OUT_PX = 64

# UIKit-aligned palette
INK = (29, 51, 43, 255)         # #1D332B deep forest outline
GREEN = (42, 107, 84, 255)      # #2A6B54 primary green
GREEN_D = (29, 77, 60, 255)     # #1D4D3C dark green
GREEN_L = (200, 229, 212, 255)  # soft mint tint
GREEN_M = (76, 158, 121, 255)   # bright leaf green
TEAL = (55, 146, 146, 255)      # clean/water teal
TEAL_L = (196, 232, 234, 255)   # light sky/teal
BLUE = (64, 122, 174, 255)      # calm slate blue
BLUE_L = (202, 224, 244, 255)
GOLD = (230, 169, 58, 255)      # #E6A93A warm gold
GOLD_L = (252, 232, 178, 255)   # light cream gold
AMBER = (224, 134, 46, 255)     # alert amber
RED = (200, 69, 47, 255)        # #C8452F coral red
RED_L = (246, 204, 194, 255)
CREAM = (246, 242, 232, 255)    # #F6F2E8 warm cream
WHITE = (255, 253, 248, 255)    # #FFFDF8 card white
WOOD = (186, 138, 86, 255)      # kraft/cardboard/wood
WOOD_D = (142, 98, 56, 255)
WOOD_L = (226, 194, 148, 255)
SLATE = (92, 108, 102, 255)
SLATE_L = (212, 220, 216, 255)
PURPLE = (118, 96, 158, 255)
PURPLE_L = (224, 214, 240, 255)
SHADOW = (29, 51, 43, 42)
W = 10  # standard outline stroke width on 256px canvas


def _font(size: int, extra: bool = True) -> ImageFont.FreeTypeFont:
    p = FONT_BOLD_PATH if extra else FONT_SEMI_PATH
    if p.exists():
        return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _star_pts(cx: float, cy: float, r_out: float, r_in: float, n: int = 5, rot: float = -math.pi / 2) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / n
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def _badge(d: ImageDraw.ImageDraw, fill: Tuple[int, int, int, int], ring: Tuple[int, int, int, int] = INK) -> None:
    """Rounded squircle background badge with 4px final (16px @ 4x) safe margin."""
    d.rounded_rectangle([20, 26, 236, 240], radius=50, fill=SHADOW)
    d.rounded_rectangle([20, 18, 236, 232], radius=50, fill=fill, outline=ring, width=W)


def _circle_badge(d: ImageDraw.ImageDraw, fill: Tuple[int, int, int, int], ring: Tuple[int, int, int, int] = INK) -> None:
    d.ellipse([22, 26, 234, 238], fill=SHADOW)
    d.ellipse([22, 18, 234, 230], fill=fill, outline=ring, width=W)


def _shield_pts(cx: float = 128, top: float = 40, bot: float = 212, w: float = 68) -> List[Tuple[float, float]]:
    return [
        (cx, top),
        (cx + w, top + 20),
        (cx + w - 4, top + 96),
        (cx + w * 0.56, bot - 30),
        (cx, bot),
        (cx - w * 0.56, bot - 30),
        (cx - w + 4, top + 96),
        (cx - w, top + 20),
    ]


def _draw_sparkle(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill: Tuple[int, int, int, int] = GOLD) -> None:
    pts = _star_pts(cx, cy, r, r * 0.30, n=4, rot=-math.pi / 2)
    d.polygon(pts, fill=fill, outline=INK, width=6)


def _draw_crate(d: ImageDraw.ImageDraw, cx: float, cy: float, w: float, h: float,
                top_col: Tuple[int, int, int, int] = WOOD_L,
                side_col: Tuple[int, int, int, int] = WOOD,
                tape_col: Tuple[int, int, int, int] = CREAM) -> None:
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    d.rounded_rectangle([x0, y0, x1, y1], radius=14, fill=side_col, outline=INK, width=W)
    d.rectangle([x0 + 5, y0 + 5, x1 - 5, y0 + h * 0.32], fill=top_col)
    d.line([x0, y0 + h * 0.32, x1, y0 + h * 0.32], fill=INK, width=W - 2)
    tw = w * 0.22
    d.rectangle([cx - tw / 2, y0 + 5, cx + tw / 2, y0 + h * 0.52], fill=tape_col, outline=INK, width=6)
    d.line([x0 + 18, y1 - 24, x0 + 50, y1 - 24], fill=WOOD_D, width=7)


def _draw_person(d: ImageDraw.ImageDraw, cx: float, cy: float, shirt: Tuple[int, int, int, int],
                 skin: Tuple[int, int, int, int] = (242, 202, 168, 255),
                 hat: Tuple[int, int, int, int] | None = None,
                 apron: Tuple[int, int, int, int] | None = None,
                 scale: float = 1.0) -> None:
    r = 28 * scale
    bw = 46 * scale
    bh = 56 * scale
    # Shoulders/torso
    d.rounded_rectangle([cx - bw, cy + 4 * scale, cx + bw, cy + bh + 18 * scale], radius=int(26 * scale), fill=shirt, outline=INK, width=W)
    if apron is not None:
        d.rectangle([cx - bw * 0.55, cy + 16 * scale, cx + bw * 0.55, cy + bh + 14 * scale], fill=apron, outline=INK, width=6)
    # Head
    hy = cy - 22 * scale
    d.ellipse([cx - r, hy - r, cx + r, hy + r], fill=skin, outline=INK, width=W)
    if hat is not None:
        d.chord([cx - r - 4, hy - r - 10, cx + r + 4, hy + 2], start=180, end=360, fill=hat, outline=INK, width=8)
        d.line([cx - r - 6, hy - 4, cx + r + 14, hy - 4], fill=INK, width=8)


def _draw_check(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, col: Tuple[int, int, int, int] = GREEN) -> None:
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=INK, width=8)
    d.line([cx - r * 0.44, cy + r * 0.04, cx - r * 0.12, cy + r * 0.36, cx + r * 0.46, cy - r * 0.32],
           fill=WHITE, width=11, joint="curve")


def _draw_storefront(d: ImageDraw.ImageDraw, cx: float, cy: float, w: float, h: float,
                     roof: Tuple[int, int, int, int], wall: Tuple[int, int, int, int] = WHITE,
                     stripe: Tuple[int, int, int, int] = GREEN, floors: int = 1, crown: bool = False) -> None:
    x0, x1 = cx - w / 2, cx + w / 2
    y1 = cy + h / 2
    y0 = y1 - h
    # Main building
    d.rounded_rectangle([x0 + 8, y0 + 26, x1 - 8, y1], radius=10, fill=wall, outline=INK, width=W)
    # Upper floor windows if floors >= 2
    if floors >= 2:
        wy = y0 + 50
        nwin = 3
        ww = (w - 48) / nwin
        for i in range(nwin):
            wx = x0 + 24 + i * ww + 5
            d.rounded_rectangle([wx, wy, wx + ww - 10, wy + 22], radius=4, fill=TEAL_L, outline=INK, width=6)
    # Ground door & windows
    ay = y0 + (82 if floors >= 2 else 46)
    d.rounded_rectangle([cx - 18, y1 - 44, cx + 18, y1], radius=6, fill=TEAL_L, outline=INK, width=7)
    if w >= 116:
        d.rounded_rectangle([x0 + 22, y1 - 42, cx - 28, y1 - 14], radius=4, fill=GOLD_L, outline=INK, width=6)
        d.rounded_rectangle([cx + 28, y1 - 42, x1 - 22, y1 - 14], radius=4, fill=GOLD_L, outline=INK, width=6)
    # Awning stripes
    awn_y0 = ay - 16 if floors >= 2 else y0 + 22
    awn_y1 = awn_y0 + 30
    d.rounded_rectangle([x0, awn_y0, x1, awn_y1], radius=8, fill=roof, outline=INK, width=W)
    n_st = max(4, int(w // 26))
    sw = w / n_st
    for i in range(0, n_st, 2):
        sx = x0 + i * sw
        d.rectangle([sx + 5, awn_y0 + 5, sx + sw - 2, awn_y1 - 5], fill=WHITE)
    d.rounded_rectangle([x0, awn_y0, x1, awn_y1], radius=8, outline=INK, width=W)
    if crown:
        pts = [(cx - 32, awn_y0 - 4), (cx - 24, awn_y0 - 34), (cx - 8, awn_y0 - 16),
               (cx, awn_y0 - 40), (cx + 8, awn_y0 - 16), (cx + 24, awn_y0 - 34), (cx + 32, awn_y0 - 4)]
        d.polygon(pts, fill=GOLD, outline=INK, width=8)


def _draw_coin(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, sym: str = "$") -> None:
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GOLD, outline=INK, width=W)
    ir = r * 0.72
    d.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=GOLD_L, outline=AMBER, width=5)
    f = _font(int(r * 1.15))
    d.text((cx, cy + 2), sym, fill=INK, font=f, anchor="mm")


def _draw_tag(d: ImageDraw.ImageDraw, cx: float, cy: float, col: Tuple[int, int, int, int] = GOLD) -> None:
    pts = [(cx - 52, cy - 10), (cx - 10, cy - 52), (cx + 58, cy + 16), (cx + 16, cy + 58)]
    d.polygon(pts, fill=col, outline=INK, width=W)
    d.ellipse([cx - 26, cy - 26, cx - 10, cy - 10], fill=WHITE, outline=INK, width=6)


def _draw_truck(d: ImageDraw.ImageDraw, cx: float, cy: float, body_col: Tuple[int, int, int, int] = GREEN_M,
                cab_col: Tuple[int, int, int, int] = CREAM) -> None:
    # Cargo box
    d.rounded_rectangle([cx - 68, cy - 34, cx + 16, cy + 26], radius=10, fill=body_col, outline=INK, width=W)
    # Cab
    cab = [(cx + 16, cy - 18), (cx + 48, cy - 18), (cx + 66, cy + 4), (cx + 66, cy + 26), (cx + 16, cy + 26)]
    d.polygon(cab, fill=cab_col, outline=INK, width=W)
    d.polygon([(cx + 26, cy - 8), (cx + 44, cy - 8), (cx + 54, cy + 4), (cx + 26, cy + 4)], fill=TEAL_L, outline=INK, width=6)
    # Wheels
    for wx in (cx - 38, cx + 40):
        d.ellipse([wx - 17, cy + 13, wx + 17, cy + 47], fill=SLATE, outline=INK, width=9)
        d.ellipse([wx - 6, cy + 24, wx + 6, cy + 36], fill=CREAM)


def _draw_heart(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill: Tuple[int, int, int, int] = RED) -> None:
    d.ellipse([cx - r, cy - r * 0.72, cx + r * 0.08, cy + r * 0.36], fill=fill, outline=INK, width=8)
    d.ellipse([cx - r * 0.08, cy - r * 0.72, cx + r, cy + r * 0.36], fill=fill, outline=INK, width=8)
    pts = [(cx - r * 0.92, cy + r * 0.04), (cx + r * 0.92, cy + r * 0.04), (cx, cy + r * 1.05)]
    d.polygon(pts, fill=fill)
    d.line([cx - r * 0.88, cy + r * 0.1, cx, cy + r * 1.05, cx + r * 0.88, cy + r * 0.1], fill=INK, width=8, joint="curve")
    # Clean interior overlap
    d.ellipse([cx - r + 8, cy - r * 0.72 + 8, cx + r * 0.08 - 6, cy + r * 0.36 - 6], fill=fill)
    d.ellipse([cx - r * 0.08 + 6, cy - r * 0.72 + 8, cx + r - 8, cy + r * 0.36 - 6], fill=fill)
    d.polygon([(cx - r * 0.74, cy + 4), (cx + r * 0.74, cy + 4), (cx, cy + r * 0.9)], fill=fill)


# ---------------------------------------------------------------------------
# Phone App Icons (13)
# ---------------------------------------------------------------------------

def icon_app_today(d: ImageDraw.ImageDraw) -> None:
    _badge(d, GREEN_L)
    # Sun rising over horizon line
    d.pieslice([68, 72, 188, 192], start=180, end=360, fill=GOLD, outline=INK, width=W)
    for ang in (210, 240, 270, 300, 330):
        a = math.radians(ang)
        d.line([128 + math.cos(a) * 70, 132 + math.sin(a) * 70,
                128 + math.cos(a) * 86, 132 + math.sin(a) * 86], fill=AMBER, width=9)
    d.rounded_rectangle([54, 138, 202, 192], radius=14, fill=GREEN, outline=INK, width=W)
    d.line([78, 166, 128, 166], fill=WHITE, width=10)
    d.ellipse([156, 155, 178, 177], fill=GOLD_L, outline=INK, width=6)


def icon_app_stock(d: ImageDraw.ImageDraw) -> None:
    _badge(d, WOOD_L)
    _draw_crate(d, 128, 132, 136, 114, top_col=CREAM, side_col=WOOD, tape_col=GOLD)


def icon_app_prices(d: ImageDraw.ImageDraw) -> None:
    _badge(d, GOLD_L)
    _draw_tag(d, 126, 126, GOLD)
    d.text((134, 134), "$", fill=INK, font=_font(56), anchor="mm")


def icon_app_staff(d: ImageDraw.ImageDraw) -> None:
    _badge(d, TEAL_L)
    _draw_person(d, 96, 132, BLUE, scale=0.78)
    _draw_person(d, 158, 122, GREEN, apron=CREAM, scale=0.92)


def icon_app_promotions(d: ImageDraw.ImageDraw) -> None:
    _badge(d, RED_L)
    # Megaphone
    pts = [(66, 124), (166, 74), (166, 178), (66, 146)]
    d.polygon(pts, fill=RED, outline=INK, width=W)
    d.rounded_rectangle([54, 120, 82, 156], radius=10, fill=CREAM, outline=INK, width=W)
    d.rounded_rectangle([74, 148, 98, 194], radius=9, fill=SLATE, outline=INK, width=9)
    d.line([184, 106, 206, 94], fill=GOLD, width=10)
    d.line([188, 128, 210, 128], fill=GOLD, width=10)
    d.line([184, 150, 206, 162], fill=GOLD, width=10)


def icon_app_finance(d: ImageDraw.ImageDraw) -> None:
    _badge(d, GREEN_L)
    # Bar chart + upward coin trend
    bars = [(62, 148, 94, 194, GREEN_M), (110, 122, 142, 194, GREEN), (158, 90, 190, 194, GOLD)]
    for x0, y0, x1, y1, col in bars:
        d.rounded_rectangle([x0, y0, x1, y1], radius=8, fill=col, outline=INK, width=9)
    d.line([54, 194, 202, 194], fill=INK, width=W)
    d.line([64, 118, 120, 86, 176, 58], fill=GREEN_D, width=10, joint="curve")
    d.polygon([(188, 52), (166, 52), (178, 72)], fill=GREEN_D, outline=INK, width=5)


def icon_app_achievements(d: ImageDraw.ImageDraw) -> None:
    _badge(d, GOLD_L)
    # Trophy cup
    d.arc([58, 72, 102, 124], start=90, end=270, fill=INK, width=10)
    d.arc([154, 72, 198, 124], start=270, end=90, fill=INK, width=10)
    cup = [(82, 62), (174, 62), (162, 134), (128, 154), (94, 134)]
    d.polygon(cup, fill=GOLD, outline=INK, width=W)
    d.rectangle([116, 150, 140, 178], fill=AMBER, outline=INK, width=9)
    d.rounded_rectangle([92, 174, 164, 196], radius=8, fill=WOOD_D, outline=INK, width=9)
    d.polygon(_star_pts(128, 100, 22, 10), fill=WHITE, outline=INK, width=5)


def icon_app_reviews(d: ImageDraw.ImageDraw) -> None:
    _badge(d, CREAM)
    # Speech bubble with star
    d.rounded_rectangle([54, 62, 202, 164], radius=30, fill=WHITE, outline=INK, width=W)
    d.polygon([(92, 158), (82, 196), (124, 160)], fill=WHITE, outline=INK, width=W)
    d.line([92, 160, 122, 160], fill=WHITE, width=12)
    d.polygon(_star_pts(128, 112, 34, 15), fill=GOLD, outline=INK, width=7)


def icon_app_news(d: ImageDraw.ImageDraw) -> None:
    _badge(d, BLUE_L)
    d.rounded_rectangle([58, 60, 198, 196], radius=14, fill=WHITE, outline=INK, width=W)
    d.rectangle([76, 78, 180, 110], fill=BLUE, outline=INK, width=7)
    d.rectangle([76, 124, 122, 176], fill=TEAL_L, outline=INK, width=7)
    for y in (128, 148, 168):
        d.line([134, y, 180, y], fill=SLATE, width=9)


def icon_app_orders(d: ImageDraw.ImageDraw) -> None:
    _badge(d, GREEN_L)
    _draw_truck(d, 128, 130, body_col=GREEN, cab_col=GOLD_L)


def icon_app_settings(d: ImageDraw.ImageDraw) -> None:
    _badge(d, SLATE_L)
    cx, cy = 128, 126
    for i in range(8):
        a = i * math.pi / 4
        x = cx + math.cos(a) * 60
        y = cy + math.sin(a) * 60
        d.ellipse([x - 18, y - 18, x + 18, y + 18], fill=SLATE, outline=INK, width=8)
    d.ellipse([cx - 52, cy - 52, cx + 52, cy + 52], fill=CREAM, outline=INK, width=W)
    d.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], fill=GREEN, outline=INK, width=W)


def icon_app_decor(d: ImageDraw.ImageDraw) -> None:
    _badge(d, PURPLE_L)
    # Paint roller
    d.rounded_rectangle([62, 62, 178, 112], radius=18, fill=GOLD, outline=INK, width=W)
    d.line([178, 86, 198, 86, 198, 128, 128, 128, 128, 146], fill=INK, width=10, joint="curve")
    d.rounded_rectangle([112, 142, 144, 196], radius=12, fill=GREEN, outline=INK, width=W)
    d.line([88, 110, 88, 132], fill=GOLD, width=10)


def icon_app_stats(d: ImageDraw.ImageDraw) -> None:
    _badge(d, BLUE_L)
    # Smooth trend card
    d.rounded_rectangle([54, 62, 202, 192], radius=16, fill=WHITE, outline=INK, width=W)
    d.line([70, 166, 108, 130, 140, 146, 184, 92], fill=GREEN, width=12, joint="curve")
    for px, py in ((70, 166), (108, 130), (140, 146), (184, 92)):
        d.ellipse([px - 10, py - 10, px + 10, py + 10], fill=GOLD, outline=INK, width=6)


# ---------------------------------------------------------------------------
# V5 Feature Icons (8)
# ---------------------------------------------------------------------------

def icon_tip_card(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GOLD_L)
    # Glowing lightbulb
    d.ellipse([84, 56, 172, 144], fill=GOLD, outline=INK, width=W)
    d.polygon([(98, 128), (158, 128), (148, 164), (108, 164)], fill=GOLD, outline=INK, width=W)
    d.rectangle([104, 158, 152, 182], fill=SLATE_L, outline=INK, width=9)
    d.rounded_rectangle([112, 180, 144, 196], radius=7, fill=SLATE, outline=INK, width=8)
    d.arc([102, 74, 132, 108], start=190, end=270, fill=WHITE, width=8)
    _draw_sparkle(d, 190, 74, 18, WHITE)


def icon_challenges(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GREEN_L)
    # Bullseye target + check star
    d.ellipse([54, 54, 202, 202], fill=RED, outline=INK, width=W)
    d.ellipse([80, 80, 176, 176], fill=WHITE, outline=INK, width=8)
    d.ellipse([104, 104, 152, 152], fill=RED, outline=INK, width=7)
    d.polygon(_star_pts(178, 72, 28, 12), fill=GOLD, outline=INK, width=7)


def icon_alert(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, RED_L)
    # Warning triangle
    pts = [(128, 52), (204, 186), (52, 186)]
    d.polygon(pts, fill=AMBER, outline=INK, width=W)
    d.rounded_rectangle([118, 94, 138, 146], radius=10, fill=INK)
    d.ellipse([116, 156, 140, 180], fill=INK)


def icon_wish_list(d: ImageDraw.ImageDraw) -> None:
    _badge(d, PURPLE_L)
    # Clipboard + heart
    d.rounded_rectangle([66, 62, 190, 198], radius=18, fill=WHITE, outline=INK, width=W)
    d.rounded_rectangle([96, 48, 160, 78], radius=10, fill=GOLD, outline=INK, width=8)
    _draw_heart(d, 128, 132, 34, RED)
    _draw_sparkle(d, 194, 72, 16, GOLD)


def icon_highlights(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GOLD_L)
    # Crown with sparkles
    pts = [(58, 164), (58, 86), (98, 122), (128, 66), (158, 122), (198, 86), (198, 164)]
    d.polygon(pts, fill=GOLD, outline=INK, width=W)
    d.rounded_rectangle([58, 158, 198, 184], radius=10, fill=AMBER, outline=INK, width=W)
    d.ellipse([116, 128, 140, 152], fill=RED, outline=INK, width=6)
    _draw_sparkle(d, 66, 66, 15, WHITE)
    _draw_sparkle(d, 192, 62, 15, WHITE)


def icon_low_stock(d: ImageDraw.ImageDraw) -> None:
    _badge(d, WOOD_L)
    _draw_crate(d, 118, 138, 116, 98, top_col=CREAM, side_col=WOOD, tape_col=WOOD_D)
    # Corner alert badge
    d.ellipse([142, 48, 212, 118], fill=RED, outline=INK, width=9)
    d.rounded_rectangle([170, 62, 184, 90], radius=6, fill=WHITE)
    d.ellipse([170, 96, 184, 110], fill=WHITE)


def icon_reorder(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, TEAL_L)
    # Refresh arrows around mini crate
    d.arc([58, 56, 198, 196], start=210, end=330, fill=GREEN, width=16)
    d.polygon([(198, 92), (170, 96), (192, 122)], fill=GREEN, outline=INK, width=6)
    d.arc([58, 56, 198, 196], start=30, end=150, fill=BLUE, width=16)
    d.polygon([(58, 160), (86, 156), (64, 130)], fill=BLUE, outline=INK, width=6)
    _draw_crate(d, 128, 128, 74, 62, top_col=CREAM, side_col=WOOD, tape_col=GOLD)


def icon_suggest_price(d: ImageDraw.ImageDraw) -> None:
    _badge(d, GREEN_L)
    _draw_tag(d, 120, 134, GOLD)
    d.text((126, 142), "$", fill=INK, font=_font(48), anchor="mm")
    _draw_sparkle(d, 186, 72, 24, GREEN_M)


# ---------------------------------------------------------------------------
# 25 Achievement Icons (keyed by exact data/achievements.json id)
# ---------------------------------------------------------------------------

def ach_first_sale(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GREEN_L)
    # Green receipt & golden coin
    d.rounded_rectangle([72, 54, 156, 194], radius=12, fill=WHITE, outline=INK, width=W)
    for y in (82, 108, 134):
        d.line([90, y, 138, y], fill=SLATE, width=8)
    _draw_coin(d, 158, 156, 36, "$")


def ach_sales_1000(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GOLD_L)
    # Stack of bills
    d.rounded_rectangle([54, 96, 194, 178], radius=14, fill=GREEN, outline=INK, width=W)
    d.rounded_rectangle([62, 82, 202, 164], radius=14, fill=GREEN_M, outline=INK, width=W)
    d.ellipse([104, 98, 160, 148], fill=GREEN_L, outline=INK, width=7)
    d.text((132, 124), "1K", fill=INK, font=_font(36), anchor="mm")


def ach_sales_10000(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GOLD)
    # Gold medal vault ribbon + 10K coin
    _draw_coin(d, 128, 126, 68, "10K")
    _draw_sparkle(d, 190, 66, 20, WHITE)
    _draw_sparkle(d, 66, 184, 16, WHITE)


def ach_customers_50(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, TEAL_L)
    _draw_person(d, 86, 128, BLUE, scale=0.72)
    _draw_person(d, 170, 128, RED, scale=0.72)
    _draw_person(d, 128, 118, GREEN, scale=0.84)
    d.rounded_rectangle([88, 162, 168, 202], radius=16, fill=GOLD, outline=INK, width=8)
    d.text((128, 183), "50", fill=INK, font=_font(32), anchor="mm")


def ach_items_100(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GREEN_L)
    # Overflowing shopping basket
    d.line([88, 118, 110, 72], fill=INK, width=10)
    d.line([168, 118, 146, 72], fill=INK, width=10)
    d.ellipse([86, 92, 126, 130], fill=RED, outline=INK, width=7)
    d.ellipse([120, 86, 162, 128], fill=GOLD, outline=INK, width=7)
    d.polygon([(60, 118), (196, 118), (180, 192), (76, 192)], fill=GREEN, outline=INK, width=W)
    d.text((128, 156), "100", fill=WHITE, font=_font(34), anchor="mm")


def ach_profit(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GREEN_L)
    # Rising black-ink / green arrow chart
    d.line([58, 186, 200, 186], fill=INK, width=W)
    d.line([62, 154, 108, 126, 140, 140, 188, 72], fill=GREEN, width=14, joint="curve")
    d.polygon([(198, 56), (168, 66), (194, 92)], fill=GREEN, outline=INK, width=6)
    d.text((88, 86), "+", fill=GOLD, font=_font(58), anchor="mm")


def ach_no_waste(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GREEN_L)
    # Fresh leaf inside green ring
    d.ellipse([54, 54, 202, 202], fill=WHITE, outline=GREEN, width=12)
    leaf = [(82, 170), (88, 96), (176, 80), (162, 158)]
    d.polygon(leaf, fill=GREEN_M, outline=INK, width=W)
    d.line([82, 170, 164, 92], fill=GREEN_D, width=9)
    _draw_sparkle(d, 180, 74, 16, GOLD)


def ach_level_3(d: ImageDraw.ImageDraw) -> None:
    _badge(d, CREAM)
    _draw_storefront(d, 128, 132, 120, 104, roof=GREEN_M, floors=1)
    d.ellipse([156, 46, 214, 104], fill=GOLD, outline=INK, width=8)
    d.text((185, 76), "3", fill=INK, font=_font(38), anchor="mm")


def ach_level_6(d: ImageDraw.ImageDraw) -> None:
    _badge(d, GREEN_L)
    _draw_storefront(d, 128, 136, 136, 118, roof=GREEN, floors=1)
    d.ellipse([156, 44, 214, 102], fill=GOLD, outline=INK, width=8)
    d.text((185, 74), "6", fill=INK, font=_font(38), anchor="mm")


def ach_level_9(d: ImageDraw.ImageDraw) -> None:
    _badge(d, BLUE_L)
    _draw_storefront(d, 128, 138, 146, 132, roof=BLUE, floors=2)
    d.ellipse([156, 44, 214, 102], fill=GOLD, outline=INK, width=8)
    d.text((185, 74), "9", fill=INK, font=_font(38), anchor="mm")


def ach_level_12(d: ImageDraw.ImageDraw) -> None:
    _badge(d, GOLD_L)
    _draw_storefront(d, 128, 144, 148, 126, roof=RED, floors=2, crown=True)
    d.rounded_rectangle([148, 42, 214, 92], radius=16, fill=GOLD, outline=INK, width=8)
    d.text((181, 68), "12", fill=INK, font=_font(32), anchor="mm")


def ach_stars_4(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GOLD_L)
    d.polygon(_star_pts(128, 122, 72, 32), fill=GOLD, outline=INK, width=W)
    d.text((128, 128), "4.0", fill=INK, font=_font(40), anchor="mm")


def ach_stars_45(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GREEN)
    d.polygon(_star_pts(128, 122, 76, 34), fill=GOLD, outline=INK, width=W)
    d.text((128, 128), "4.5", fill=INK, font=_font(38), anchor="mm")
    _draw_sparkle(d, 192, 66, 18, WHITE)


def ach_order(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, WOOD_L)
    _draw_truck(d, 128, 132, body_col=WOOD, cab_col=CREAM)


def ach_express(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GOLD_L)
    _draw_truck(d, 118, 138, body_col=RED, cab_col=CREAM)
    bolt = [(174, 46), (138, 108), (168, 108), (146, 160), (204, 92), (170, 92)]
    d.polygon(bolt, fill=GOLD, outline=INK, width=7)


def ach_hire_stocker(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, WOOD_L)
    _draw_person(d, 102, 126, GREEN, hat=GREEN_D, scale=0.82)
    _draw_crate(d, 162, 152, 74, 62, top_col=CREAM, side_col=WOOD, tape_col=GOLD)


def ach_hire_cleaner(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, TEAL_L)
    _draw_person(d, 106, 126, TEAL, apron=WHITE, scale=0.82)
    # Mop stick & head
    d.line([178, 60, 156, 178], fill=WOOD_D, width=11)
    d.rounded_rectangle([136, 166, 184, 196], radius=10, fill=BLUE_L, outline=INK, width=8)
    _draw_sparkle(d, 192, 92, 16, WHITE)


def ach_hire_guard(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, BLUE_L)
    d.polygon(_shield_pts(128, 48, 208, 66), fill=BLUE, outline=INK, width=W)
    d.polygon(_star_pts(128, 120, 32, 14), fill=GOLD, outline=INK, width=7)


def ach_clean_spill(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, TEAL_L)
    # Water droplet + sparkle
    drop = [(128, 52), (178, 136), (128, 196), (78, 136)]
    d.polygon(drop, fill=TEAL, outline=INK, width=W)
    d.ellipse([80, 114, 176, 194], fill=TEAL, outline=INK, width=W)
    d.polygon([(128, 58), (168, 132), (88, 132)], fill=TEAL)
    d.arc([98, 124, 140, 172], start=130, end=230, fill=WHITE, width=9)
    _draw_sparkle(d, 182, 82, 18, GOLD)


def ach_stop_theft(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, RED_L)
    d.polygon(_shield_pts(128, 48, 208, 66), fill=RED, outline=INK, width=W)
    # Siren dome inside shield
    d.pieslice([94, 86, 162, 154], start=180, end=360, fill=GOLD, outline=INK, width=8)
    d.rounded_rectangle([86, 120, 170, 146], radius=6, fill=CREAM, outline=INK, width=8)
    d.line([128, 68, 128, 82], fill=WHITE, width=8)


def ach_repaid(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, GREEN_L)
    # Document/loan slip with green check seal
    d.rounded_rectangle([66, 54, 174, 194], radius=14, fill=WHITE, outline=INK, width=W)
    for y in (84, 110, 136):
        d.line([86, y, 152, y], fill=SLATE_L, width=10)
    _draw_check(d, 164, 156, 36, GREEN)


def ach_flyer(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, RED_L)
    # Promotional flyer page
    d.rounded_rectangle([64, 56, 184, 198], radius=14, fill=WHITE, outline=INK, width=W)
    d.rectangle([76, 68, 172, 114], fill=RED, outline=INK, width=7)
    d.text((124, 92), "%", fill=WHITE, font=_font(38), anchor="mm")
    for y in (134, 156, 178):
        d.line([82, y, 166, y], fill=SLATE, width=9)
    _draw_sparkle(d, 188, 66, 18, GOLD)


def ach_expansion(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, BLUE_L)
    # Floorplan box expanding outward
    d.rounded_rectangle([86, 86, 170, 170], radius=10, fill=GREEN_M, outline=INK, width=W)
    arrows = [((84, 84), (56, 56)), ((172, 84), (200, 56)), ((84, 172), (56, 200)), ((172, 172), (200, 200))]
    for (x0, y0), (x1, y1) in arrows:
        d.line([x0, y0, x1, y1], fill=INK, width=10)
        d.ellipse([x1 - 10, y1 - 10, x1 + 10, y1 + 10], fill=GOLD, outline=INK, width=5)


def ach_week(d: ImageDraw.ImageDraw) -> None:
    _badge(d, CREAM)
    # Calendar page with "7"
    d.rounded_rectangle([54, 62, 202, 196], radius=18, fill=WHITE, outline=INK, width=W)
    d.rounded_rectangle([54, 62, 202, 108], radius=18, fill=GREEN, outline=INK, width=W)
    d.rectangle([54, 92, 202, 108], fill=GREEN)
    d.line([54, 108, 202, 108], fill=INK, width=W)
    for rx in (88, 168):
        d.rounded_rectangle([rx - 8, 44, rx + 8, 80], radius=6, fill=GOLD, outline=INK, width=7)
    d.text((128, 152), "7", fill=GREEN_D, font=_font(74), anchor="mm")


def ach_year(d: ImageDraw.ImageDraw) -> None:
    _circle_badge(d, CREAM)
    # 4-season quadrant wheel
    box = [52, 50, 204, 202]
    d.pieslice(box, start=180, end=270, fill=GREEN_M, outline=INK, width=W)  # Spring
    d.pieslice(box, start=270, end=360, fill=GOLD, outline=INK, width=W)     # Summer
    d.pieslice(box, start=0, end=90, fill=AMBER, outline=INK, width=W)       # Autumn
    d.pieslice(box, start=90, end=180, fill=TEAL_L, outline=INK, width=W)    # Winter
    d.ellipse([98, 96, 158, 156], fill=WHITE, outline=INK, width=W)
    d.text((128, 128), "1Y", fill=INK, font=_font(32), anchor="mm")


# ---------------------------------------------------------------------------
# Registry: key -> (filename, draw_fn)
# ---------------------------------------------------------------------------

ICONS: Dict[str, Tuple[str, Callable[[ImageDraw.ImageDraw], None]]] = {
    # Phone apps (13)
    "app_today": ("app_today.png", icon_app_today),
    "app_stock": ("app_stock.png", icon_app_stock),
    "app_prices": ("app_prices.png", icon_app_prices),
    "app_staff": ("app_staff.png", icon_app_staff),
    "app_promotions": ("app_promotions.png", icon_app_promotions),
    "app_finance": ("app_finance.png", icon_app_finance),
    "app_achievements": ("app_achievements.png", icon_app_achievements),
    "app_reviews": ("app_reviews.png", icon_app_reviews),
    "app_news": ("app_news.png", icon_app_news),
    "app_orders": ("app_orders.png", icon_app_orders),
    "app_settings": ("app_settings.png", icon_app_settings),
    "app_decor": ("app_decor.png", icon_app_decor),
    "app_stats": ("app_stats.png", icon_app_stats),
    # V5 features (8)
    "tip_card": ("tip_card.png", icon_tip_card),
    "challenges": ("challenges.png", icon_challenges),
    "alert": ("alert.png", icon_alert),
    "wish_list": ("wish_list.png", icon_wish_list),
    "highlights": ("highlights.png", icon_highlights),
    "low_stock": ("low_stock.png", icon_low_stock),
    "reorder": ("reorder.png", icon_reorder),
    "suggest_price": ("suggest_price.png", icon_suggest_price),
    # 25 Achievements (exact ids from data/achievements.json)
    "first_sale": ("ach_first_sale.png", ach_first_sale),
    "sales_1000": ("ach_sales_1000.png", ach_sales_1000),
    "sales_10000": ("ach_sales_10000.png", ach_sales_10000),
    "customers_50": ("ach_customers_50.png", ach_customers_50),
    "items_100": ("ach_items_100.png", ach_items_100),
    "profit": ("ach_profit.png", ach_profit),
    "no_waste": ("ach_no_waste.png", ach_no_waste),
    "level_3": ("ach_level_3.png", ach_level_3),
    "level_6": ("ach_level_6.png", ach_level_6),
    "level_9": ("ach_level_9.png", ach_level_9),
    "level_12": ("ach_level_12.png", ach_level_12),
    "stars_4": ("ach_stars_4.png", ach_stars_4),
    "stars_45": ("ach_stars_45.png", ach_stars_45),
    "order": ("ach_order.png", ach_order),
    "express": ("ach_express.png", ach_express),
    "hire_stocker": ("ach_hire_stocker.png", ach_hire_stocker),
    "hire_cleaner": ("ach_hire_cleaner.png", ach_hire_cleaner),
    "hire_guard": ("ach_hire_guard.png", ach_hire_guard),
    "clean_spill": ("ach_clean_spill.png", ach_clean_spill),
    "stop_theft": ("ach_stop_theft.png", ach_stop_theft),
    "repaid": ("ach_repaid.png", ach_repaid),
    "flyer": ("ach_flyer.png", ach_flyer),
    "expansion": ("ach_expansion.png", ach_expansion),
    "week": ("ach_week.png", ach_week),
    "year": ("ach_year.png", ach_year),
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    achievements = json.loads(ACH_PATH.read_text(encoding="utf-8"))
    ach_ids = [str(a["id"]) for a in achievements]
    missing = [aid for aid in ach_ids if aid not in ICONS]
    if missing:
        raise RuntimeError(f"Missing achievement icons: {missing}")

    manifest: Dict[str, str] = {}
    for key in sorted(ICONS.keys()):
        filename, fn = ICONS[key]
        img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        fn(d)
        small = img.resize((OUT_PX, OUT_PX), Image.Resampling.LANCZOS)
        out_path = OUT_DIR / filename
        small.save(out_path, "PNG", optimize=True)
        # Verify properties
        check = Image.open(out_path)
        assert check.size == (OUT_PX, OUT_PX), f"{filename}: wrong size {check.size}"
        assert check.mode == "RGBA", f"{filename}: wrong mode {check.mode}"
        for cx, cy in ((0, 0), (63, 0), (0, 63), (63, 63)):
            assert check.getpixel((cx, cy))[3] == 0, f"{filename}: corner ({cx},{cy}) not transparent"
        alpha = check.split()[3]
        assert max(alpha.getdata()) > 200, f"{filename}: icon appears empty"
        manifest[key] = f"res://assets/ui/icons/{filename}"

    manifest_path = OUT_DIR / "icons.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(manifest)} icons (incl. {len(ach_ids)} achievements) -> {OUT_DIR.relative_to(REPO_ROOT)}")
    print(f"Wrote {manifest_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
