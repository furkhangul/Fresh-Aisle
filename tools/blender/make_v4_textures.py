#!/usr/bin/env python3
"""Generate V4 seamless PBR texture sets (6 wall paints + 6 floor tiles)
and 4 editorial decoration posters (1024x1536 PNG).

Run:
  python3 tools/blender/make_v4_textures.py
"""
from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.ndimage import gaussian_filter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX_ROOT = os.path.join(REPO_ROOT, "assets", "textures")
POSTER_DIR = os.path.join(REPO_ROOT, "assets", "decorations", "posters")
FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")

SIZE = 1024


# ---------------------------------------------------------------------
# Seamless mathematical primitives
# ---------------------------------------------------------------------
def periodic_fbm(
    size: int,
    rng: np.random.Generator,
    octaves: list[tuple[float, float]],
    aniso: tuple[float, float] = (1.0, 1.0),
) -> np.ndarray:
    """Generate strictly tileable periodic noise in [0, 1] using Fourier filtering.

    octaves: list of (freq_cycles_per_tile, weight)
    aniso: (fx_scale, fy_scale) to stretch patterns along X or Y while staying periodic.
    """
    fy = np.fft.fftfreq(size, d=1.0 / size)[:, None] * aniso[1]
    fx = np.fft.rfftfreq(size, d=1.0 / size)[None, :] * aniso[0]
    freq2 = fx * fx + fy * fy

    acc = np.zeros((size, size), dtype=np.float64)
    for f0, w in octaves:
        white = rng.standard_normal((size, size))
        spec = np.fft.rfft2(white)
        # Smooth bandpass/lowpass envelope around f0
        bw = max(f0 * 0.65, 1.2)
        env = np.exp(-0.5 * ((np.sqrt(freq2) - f0) / bw) ** 2)
        env[0, 0] = 0.0
        layer = np.fft.irfft2(spec * env, s=(size, size))
        std = layer.std()
        if std > 1e-12:
            layer /= std
        acc += layer * w

    mn, mx = acc.min(), acc.max()
    if mx - mn > 1e-12:
        acc = (acc - mn) / (mx - mn)
    else:
        acc[:] = 0.5
    return acc


def periodic_lowpass(size: int, rng: np.random.Generator, sigma_px: float) -> np.ndarray:
    """Strictly periodic Gaussian-smoothed white noise normalized to [0, 1]."""
    raw = rng.standard_normal((size, size))
    sm = gaussian_filter(raw, sigma=sigma_px, mode="wrap")
    mn, mx = sm.min(), sm.max()
    return (sm - mn) / (mx - mn + 1e-12)


def height_to_normal(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Convert periodic heightfield [0,1] to OpenGL tangent-space normal map uint8 RGB.

    Neutral flat surface = (128, 128, 255).
    Image row index increases downward, UV V increases upward -> dy_uv = -dy_img.
    """
    h = height.astype(np.float64)
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy_img = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy_img  # = -(-dy_img) for OpenGL +Y up
    nz = np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(np.round(rgb * 255.0), 0, 255).astype(np.uint8)


def height_to_ao(height: np.ndarray, radius_px: float = 8.0, intensity: float = 0.45, floor_val: float = 0.62) -> np.ndarray:
    """Periodic ambient occlusion estimate from local height deficit."""
    h = height.astype(np.float64)
    blur = gaussian_filter(h, sigma=radius_px, mode="wrap")
    occl = np.clip((blur - h) * intensity * 4.0, 0.0, 1.0)
    ao = 1.0 - occl * (1.0 - floor_val)
    return np.clip(np.round(ao * 255.0), 0, 255).astype(np.uint8)


def hex_to_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], dtype=np.float64) / 255.0


def save_pbr_set(name: str, albedo: np.ndarray, normal: np.ndarray, roughness: np.ndarray, ao: np.ndarray) -> None:
    folder = os.path.join(TEX_ROOT, name)
    os.makedirs(folder, exist_ok=True)
    alb_u8 = np.clip(np.round(albedo * 255.0), 0, 255).astype(np.uint8)
    rgh_u8 = np.clip(np.round(roughness * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(alb_u8, mode="RGB").save(os.path.join(folder, "albedo.png"), optimize=True)
    Image.fromarray(normal, mode="RGB").save(os.path.join(folder, "normal.png"), optimize=True)
    Image.fromarray(rgh_u8, mode="L").save(os.path.join(folder, "roughness.png"), optimize=True)
    Image.fromarray(ao, mode="L").save(os.path.join(folder, "ao.png"), optimize=True)
    print(f"Saved PBR set: {name}")


def blend_rgb(a: np.ndarray, b: np.ndarray, t: np.ndarray) -> np.ndarray:
    tt = np.clip(t, 0.0, 1.0)[..., None]
    return a * (1.0 - tt) + b * tt


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-12), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------
# 6 Wall Paints
# ---------------------------------------------------------------------
def make_wall_paints() -> None:
    specs = [
        # (name, hex, mode, rough_lo, rough_hi, norm_strength, seed)
        ("wall_paint_warm_cream", "#F2EADF", "roller", 0.78, 0.90, 2.0, 101),
        ("wall_paint_sage_green", "#7F9A84", "stucco", 0.76, 0.89, 2.8, 102),
        ("wall_paint_terracotta", "#C16C52", "trowel", 0.74, 0.88, 3.2, 103),
        ("wall_paint_slate_blue", "#5A748A", "eggshell", 0.58, 0.70, 1.7, 104),
        ("wall_paint_butter_yellow", "#EED88E", "plaster", 0.76, 0.88, 2.2, 105),
        ("wall_paint_charcoal_accent", "#3B4046", "mineral", 0.78, 0.91, 2.6, 106),
    ]

    for name, hex_col, mode, rlo, rhi, nstr, seed in specs:
        rng = np.random.default_rng(seed)
        base = hex_to_rgb(hex_col)

        broad = periodic_fbm(SIZE, rng, [(2.0, 0.55), (4.0, 0.30), (8.0, 0.15)])
        mid = periodic_fbm(SIZE, rng, [(12.0, 0.50), (24.0, 0.35), (48.0, 0.15)])
        fine = periodic_lowpass(SIZE, rng, sigma_px=1.15)
        micro = periodic_lowpass(SIZE, rng, sigma_px=0.55)

        if mode == "roller":
            stipple = fine * 0.55 + micro * 0.45
            height = broad * 0.18 + mid * 0.24 + stipple * 0.58
            color_var = (broad - 0.5) * 0.045 + (mid - 0.5) * 0.020 + (stipple - 0.5) * 0.015
            warmth = (broad - 0.5)[..., None] * np.array([0.012, 0.005, -0.008])
        elif mode == "stucco":
            swirl = periodic_fbm(SIZE, rng, [(3.0, 0.45), (7.0, 0.35), (15.0, 0.20)], aniso=(1.4, 0.9))
            height = swirl * 0.38 + mid * 0.26 + fine * 0.36
            color_var = (swirl - 0.5) * 0.075 + (mid - 0.5) * 0.028
            warmth = (swirl - 0.5)[..., None] * np.array([-0.010, 0.008, -0.006])
        elif mode == "trowel":
            sweep_a = periodic_fbm(SIZE, rng, [(3.0, 0.55), (6.0, 0.30), (14.0, 0.15)], aniso=(2.2, 0.7))
            sweep_b = periodic_fbm(SIZE, rng, [(3.0, 0.55), (6.0, 0.30), (14.0, 0.15)], aniso=(0.7, 2.2))
            trowel = np.maximum(sweep_a, sweep_b * 0.88)
            ridge = np.abs(trowel - 0.5) * 2.0
            height = trowel * 0.52 + ridge * 0.18 + fine * 0.30
            # Limewash terracotta tonal richness
            color_var = (trowel - 0.5) * 0.12 + (broad - 0.5) * 0.06
            warmth = (trowel - 0.5)[..., None] * np.array([0.025, 0.004, -0.016])
        elif mode == "eggshell":
            stipple = fine * 0.45 + micro * 0.55
            height = broad * 0.14 + mid * 0.20 + stipple * 0.66
            color_var = (broad - 0.5) * 0.042 + (mid - 0.5) * 0.018
            warmth = (broad - 0.5)[..., None] * np.array([-0.006, 0.002, 0.012])
        elif mode == "plaster":
            plaster = periodic_fbm(SIZE, rng, [(2.5, 0.45), (5.5, 0.35), (12.0, 0.20)], aniso=(1.3, 1.0))
            height = plaster * 0.40 + mid * 0.25 + fine * 0.35
            color_var = (plaster - 0.5) * 0.062 + (fine - 0.5) * 0.018
            warmth = (plaster - 0.5)[..., None] * np.array([0.016, 0.010, -0.012])
        else:  # mineral charcoal
            grain = periodic_fbm(SIZE, rng, [(6.0, 0.35), (18.0, 0.35), (42.0, 0.30)])
            speck = periodic_lowpass(SIZE, rng, sigma_px=0.8)
            height = broad * 0.25 + grain * 0.42 + speck * 0.33
            color_var = (broad - 0.5) * 0.060 + (grain - 0.5) * 0.035 + (speck - 0.5) * 0.018
            warmth = (grain - 0.5)[..., None] * np.array([0.006, 0.007, 0.010])

        albedo = np.clip(base[None, None, :] * (1.0 + color_var[..., None]) + warmth, 0.0, 1.0)
        normal = height_to_normal(height, strength=nstr)
        roughness = np.clip(rlo + (rhi - rlo) * (0.55 * (1.0 - height) + 0.45 * mid), 0.05, 0.98)
        ao = height_to_ao(height, radius_px=10.0, intensity=0.22, floor_val=0.86)
        save_pbr_set(name, albedo, normal, roughness, ao)


# ---------------------------------------------------------------------
# 6 Floor Tiles
# ---------------------------------------------------------------------
def make_floor_terrazzo() -> None:
    rng = np.random.default_rng(201)
    base_col = hex_to_rgb("#EAE4D9")
    broad = periodic_fbm(SIZE, rng, [(2.0, 0.55), (5.0, 0.30), (12.0, 0.15)])
    micro = periodic_lowpass(SIZE, rng, sigma_px=0.9)

    albedo = np.clip(base_col[None, None, :] * (0.965 + 0.065 * broad[..., None]) + (micro[..., None] - 0.5) * 0.02, 0.0, 1.0)
    height = 0.55 + (broad - 0.5) * 0.06 + (micro - 0.5) * 0.03
    rough = 0.25 + (broad - 0.5) * 0.05 + (micro - 0.5) * 0.03

    # Toroidally wrapped polygon flecks for true seamlessness
    palette = [
        ("#C96F53", 0.20, 0.16),  # terracotta
        ("#6E8B78", 0.19, 0.17),  # sage
        ("#3B4046", 0.20, 0.14),  # charcoal
        ("#D3A85E", 0.22, 0.14),  # warm ochre
        ("#F6F3EC", 0.18, 0.12),  # white marble
        ("#7C8894", 0.22, 0.15),  # slate grey
        ("#8B6D56", 0.24, 0.12),  # warm umber
    ]
    img_col = Image.fromarray(np.clip(albedo * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    img_h = Image.fromarray(np.clip(height * 255.0, 0, 255).astype(np.uint8), mode="L")
    img_r = Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), mode="L")

    d_col = ImageDraw.Draw(img_col)
    d_h = ImageDraw.Draw(img_h)
    d_r = ImageDraw.Draw(img_r)

    weights = np.array([p[2] for p in palette])
    weights /= weights.sum()

    # Large, medium, and fine aggregate flecks
    tiers = [(95, 13, 30), (320, 6, 15), (780, 2.0, 6.5)]
    for count, rmin, rmax in tiers:
        for _ in range(count):
            cx = float(rng.uniform(0, SIZE))
            cy = float(rng.uniform(0, SIZE))
            npts = int(rng.integers(4, 8))
            angles = np.sort(rng.uniform(0, 2 * math.pi, size=npts))
            rad = rng.uniform(rmin, rmax)
            pts = []
            for a in angles:
                rr = rad * float(rng.uniform(0.55, 1.15))
                pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
            idx = int(rng.choice(len(palette), p=weights))
            pcol = np.clip(hex_to_rgb(palette[idx][0]) * rng.uniform(0.88, 1.10), 0.0, 1.0)
            rgb_t = tuple(int(round(c * 255)) for c in pcol)
            h_val = int(round(np.clip(0.58 + rng.uniform(-0.04, 0.06), 0.45, 0.72) * 255))
            r_val = int(round(np.clip(palette[idx][1] + rng.uniform(-0.03, 0.04), 0.16, 0.34) * 255))
            for ox in (-SIZE, 0, SIZE):
                for oy in (-SIZE, 0, SIZE):
                    spts = [(x + ox, y + oy) for (x, y) in pts]
                    xs = [p[0] for p in spts]
                    ys = [p[1] for p in spts]
                    if max(xs) < -2 or min(xs) > SIZE + 2 or max(ys) < -2 or min(ys) > SIZE + 2:
                        continue
                    d_col.polygon(spts, fill=rgb_t)
                    d_h.polygon(spts, fill=h_val)
                    d_r.polygon(spts, fill=r_val)

    albedo_out = np.asarray(img_col, dtype=np.float64) / 255.0
    height_out = gaussian_filter(np.asarray(img_h, dtype=np.float64) / 255.0, sigma=0.7, mode="wrap")
    rough_out = np.clip(gaussian_filter(np.asarray(img_r, dtype=np.float64) / 255.0, sigma=0.6, mode="wrap"), 0.18, 0.34)
    normal_out = height_to_normal(height_out, strength=1.5)
    ao_out = height_to_ao(height_out, radius_px=5.0, intensity=0.18, floor_val=0.90)
    save_pbr_set("floor_tile_terrazzo", albedo_out, normal_out, rough_out, ao_out)


def make_floor_checkerboard() -> None:
    rng = np.random.default_rng(202)
    tiles = 4  # 4x4 grid (2 full checker repeats)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    u = (xx / SIZE) * tiles
    v = (yy / SIZE) * tiles
    ti = np.floor(u).astype(np.int32)
    tj = np.floor(v).astype(np.int32)
    fu = u - ti
    fv = v - tj

    edge_dist = np.minimum(np.minimum(fu, 1.0 - fu), np.minimum(fv, 1.0 - fv))
    grout_w = 0.016
    bevel_w = 0.045
    is_tile = smoothstep(grout_w * 0.72, grout_w * 1.35, edge_dist)
    bevel = smoothstep(grout_w, bevel_w, edge_dist)

    checker = ((ti + tj) % 2) == 0  # True = off-white, False = dark slate
    light_base = hex_to_rgb("#EEEBE2")
    dark_base = hex_to_rgb("#2E343D")
    grout_col = hex_to_rgb("#8D8A83")

    # Subtle periodic ceramic clouding / micro-sheen
    vein = periodic_fbm(SIZE, rng, [(3.0, 0.50), (7.0, 0.30), (16.0, 0.20)])
    fine = periodic_lowpass(SIZE, rng, sigma_px=1.0)
    tile_tone = rng.uniform(0.955, 1.045, size=(tiles, tiles))[tj, ti]

    c_light = np.clip(light_base[None, None, :] * tile_tone[..., None] * (0.96 + 0.06 * vein[..., None]), 0.0, 1.0)
    c_dark = np.clip(dark_base[None, None, :] * tile_tone[..., None] * (0.92 + 0.14 * vein[..., None]), 0.0, 1.0)
    tile_col = np.where(checker[..., None], c_light, c_dark)
    grout_rgb = np.clip(grout_col[None, None, :] * (0.92 + 0.14 * fine[..., None]), 0.0, 1.0)
    albedo = blend_rgb(grout_rgb, tile_col, is_tile)

    height = 0.18 * (1.0 - is_tile) + is_tile * (0.62 + 0.32 * bevel + 0.03 * (vein - 0.5))
    rough_tile = 0.27 + 0.07 * (1.0 - vein) + 0.03 * (fine - 0.5)
    rough = np.clip(0.78 * (1.0 - is_tile) + rough_tile * is_tile, 0.20, 0.88)

    normal = height_to_normal(height, strength=4.2)
    ao = np.clip(np.round((0.68 + 0.32 * is_tile * (0.88 + 0.12 * bevel)) * 255.0), 0, 255).astype(np.uint8)
    save_pbr_set("floor_tile_checkerboard", albedo, normal, rough, ao)


def _wood_grain(u_along: np.ndarray, v_across: np.ndarray, seed_offset: float, rng: np.random.Generator) -> np.ndarray:
    """Smooth oak grain value in [0, 1] parameterized inside a plank."""
    p = u_along * 2.0 * math.pi + seed_offset
    q = v_across * 2.0 * math.pi + seed_offset * 1.37
    warp = 0.35 * np.sin(p * 1.0 + 0.6 * np.sin(q * 2.0)) + 0.16 * np.sin(p * 2.0 - 0.8 * np.cos(q * 3.0))
    rings = 0.5 + 0.5 * np.sin((v_across * 22.0 + warp * 2.4) * math.pi)
    fine_fiber = 0.5 + 0.5 * np.sin((v_across * 86.0 + warp * 6.0) * math.pi)
    cathedral = 0.5 + 0.5 * np.sin((np.sqrt((v_across - 0.5) ** 2 * 5.0 + 0.04) * 18.0 + warp) * math.pi)
    g = rings * 0.50 + fine_fiber * 0.22 + cathedral * 0.28
    # Occasional gentle oak knot inside plank
    kx = float(rng.uniform(0.18, 0.82))
    ky = float(rng.uniform(0.20, 0.80))
    if rng.random() < 0.45:
        d = np.sqrt(((u_along - kx) * 3.2) ** 2 + ((v_across - ky) * 1.0) ** 2)
        knot = np.exp(-d * d * 42.0)
        g = g * (1.0 - 0.55 * knot)
    return np.clip(g, 0.0, 1.0)


def make_floor_wood_plank() -> None:
    rng = np.random.default_rng(203)
    rows = 8
    cols = 2
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    u = xx / SIZE
    v = yy / SIZE

    ri = np.floor(v * rows).astype(np.int32)
    fv = (v * rows) - ri
    # Stagger each row by 0.5 (running bond) or alternating offset
    row_shift = (ri * 0.37) % 1.0
    u_sh = (u + row_shift) % 1.0
    ci = np.floor(u_sh * cols).astype(np.int32)
    fu = (u_sh * cols) - ci

    # Seam & bevel distances (note: planks are longer in U than V)
    edge_v = np.minimum(fv, 1.0 - fv)
    edge_u = np.minimum(fu, 1.0 - fu)
    seam_v = 0.018
    seam_u = 0.006
    bevel_v = 0.060
    bevel_u = 0.020
    mask_v = smoothstep(seam_v * 0.55, seam_v * 1.35, edge_v)
    mask_u = smoothstep(seam_u * 0.55, seam_u * 1.35, edge_u)
    is_plank = mask_v * mask_u
    bevel = np.minimum(smoothstep(seam_v, bevel_v, edge_v), smoothstep(seam_u, bevel_u, edge_u))

    # Build per-plank oak grain (fast: 16 planks)
    oak_dark = hex_to_rgb("#8B613B")
    oak_mid = hex_to_rgb("#B5895A")
    oak_light = hex_to_rgb("#CFA878")
    groove_col = hex_to_rgb("#422D1B")

    albedo = np.zeros((SIZE, SIZE, 3), dtype=np.float64)
    grain_map = np.zeros((SIZE, SIZE), dtype=np.float64)
    for r in range(rows):
        for c in range(cols):
            sel = (ri == r) & (ci == c)
            if not np.any(sel):
                continue
            prng = np.random.default_rng(3000 + r * 31 + c * 7)
            g = _wood_grain(fu[sel], fv[sel], float(prng.uniform(0, 100.0)), prng)
            grain_map[sel] = g
            warm_shift = float(prng.uniform(-0.045, 0.045))
            tone = float(prng.uniform(0.90, 1.09))
            col = np.where(
                (g < 0.5)[..., None],
                oak_dark[None, :] * (1.0 - g[..., None] * 2.0) + oak_mid[None, :] * (g[..., None] * 2.0),
                oak_mid[None, :] * (1.0 - (g[..., None] - 0.5) * 2.0) + oak_light[None, :] * ((g[..., None] - 0.5) * 2.0),
            )
            col = np.clip(col * tone + np.array([warm_shift, warm_shift * 0.5, -warm_shift * 0.4]), 0.0, 1.0)
            albedo[sel] = col

    # Add subtle periodic micro-pore noise across entire surface
    pores = periodic_fbm(SIZE, rng, [(40.0, 0.6), (80.0, 0.4)], aniso=(0.45, 2.2))
    albedo = np.clip(albedo * (0.95 + 0.09 * pores[..., None]), 0.0, 1.0)
    albedo = blend_rgb(groove_col[None, None, :], albedo, is_plank)

    height = 0.14 * (1.0 - is_plank) + is_plank * (0.58 + 0.28 * bevel + 0.09 * grain_map + 0.05 * pores)
    rough = np.clip(0.84 * (1.0 - is_plank) + is_plank * (0.43 + 0.13 * (1.0 - grain_map) + 0.04 * (1.0 - pores)), 0.32, 0.90)
    normal = height_to_normal(height, strength=4.0)
    ao = np.clip(np.round((0.58 + 0.42 * is_plank * (0.85 + 0.15 * bevel)) * 255.0), 0, 255).astype(np.uint8)
    save_pbr_set("floor_tile_wood_plank", albedo, normal, rough, ao)


def make_floor_slate_grey() -> None:
    rng = np.random.default_rng(204)
    tiles = 2  # large-format 2x2 architectural slate tiles
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    u = (xx / SIZE) * tiles
    v = (yy / SIZE) * tiles
    ti = np.floor(u).astype(np.int32)
    tj = np.floor(v).astype(np.int32)
    fu = u - ti
    fv = v - tj

    edge_dist = np.minimum(np.minimum(fu, 1.0 - fu), np.minimum(fv, 1.0 - fv))
    grout_w = 0.009
    bevel_w = 0.025
    is_tile = smoothstep(grout_w * 0.65, grout_w * 1.35, edge_dist)
    bevel = smoothstep(grout_w, bevel_w, edge_dist)

    base = hex_to_rgb("#525860")
    vein_col = hex_to_rgb("#737B84")
    dark_col = hex_to_rgb("#3C4148")
    grout_col = hex_to_rgb("#2C3035")

    cloud = periodic_fbm(SIZE, rng, [(2.5, 0.45), (7.0, 0.35), (18.0, 0.20)])
    # Subtle natural directional mineral streaks (not closed contour rings)
    warp = periodic_fbm(SIZE, rng, [(2.0, 0.65), (5.0, 0.35)], aniso=(0.8, 1.3))
    vein_a = np.abs(np.sin(((u * 0.5 - v * 0.5) * 1.0 + warp * 0.95) * math.pi))
    vein_b = np.abs(np.sin(((u * 1.0 + v * 0.5) * 1.0 - warp * 0.70) * math.pi))
    vein = smoothstep(0.045, 0.0, vein_a) * 0.30 + smoothstep(0.030, 0.0, vein_b) * 0.20
    fine = periodic_fbm(SIZE, rng, [(24.0, 0.5), (56.0, 0.5)])
    tile_tone = rng.uniform(0.92, 1.08, size=(tiles, tiles))[tj, ti]

    stone = blend_rgb(dark_col[None, None, :], base[None, None, :], cloud * 0.8 + 0.2)
    stone = blend_rgb(stone, vein_col[None, None, :], vein)
    stone = np.clip(stone * tile_tone[..., None] * (0.94 + 0.12 * fine[..., None]), 0.0, 1.0)
    albedo = blend_rgb(grout_col[None, None, :], stone, is_tile)

    height = 0.16 * (1.0 - is_tile) + is_tile * (0.58 + 0.26 * bevel + 0.10 * cloud + 0.06 * fine - 0.03 * vein)
    rough = np.clip(0.86 * (1.0 - is_tile) + is_tile * (0.46 + 0.15 * (1.0 - cloud) + 0.06 * (1.0 - fine) - 0.06 * vein), 0.36, 0.92)
    normal = height_to_normal(height, strength=4.0)
    ao = np.clip(np.round((0.64 + 0.36 * is_tile * (0.86 + 0.14 * bevel) * (0.92 + 0.08 * fine)) * 255.0), 0, 255).astype(np.uint8)
    save_pbr_set("floor_tile_slate_grey", albedo, normal, rough, ao)


def make_floor_warm_stone() -> None:
    rng = np.random.default_rng(205)
    tiles = 2  # warm travertine pavers 2x2
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    # Gentle periodic edge wobble for natural cut limestone
    wobble = (periodic_fbm(SIZE, rng, [(6.0, 0.6), (14.0, 0.4)]) - 0.5) * 0.008
    u = ((xx / SIZE) + wobble) % 1.0 * tiles
    v = ((yy / SIZE) + np.roll(wobble, 256, axis=1)) % 1.0 * tiles
    ti = np.floor(u).astype(np.int32)
    tj = np.floor(v).astype(np.int32)
    fu = u - ti
    fv = v - tj

    edge_dist = np.minimum(np.minimum(fu, 1.0 - fu), np.minimum(fv, 1.0 - fv))
    grout_w = 0.014
    bevel_w = 0.040
    is_tile = smoothstep(grout_w * 0.6, grout_w * 1.35, edge_dist)
    bevel = smoothstep(grout_w, bevel_w, edge_dist)

    base = hex_to_rgb("#D7C7AE")
    cream = hex_to_rgb("#E8DCC8")
    ochre = hex_to_rgb("#BEA888")
    grout_col = hex_to_rgb("#A39582")

    # Travertine horizontal sedimentary bands
    bands = periodic_fbm(SIZE, rng, [(4.0, 0.40), (12.0, 0.35), (30.0, 0.25)], aniso=(0.35, 2.8))
    broad = periodic_fbm(SIZE, rng, [(3.0, 0.55), (7.0, 0.45)])
    pore_noise = periodic_fbm(SIZE, rng, [(28.0, 0.45), (60.0, 0.55)], aniso=(0.55, 2.1))
    pores = smoothstep(0.75, 0.90, pore_noise)
    tile_tone = rng.uniform(0.93, 1.07, size=(tiles, tiles))[tj, ti]

    stone = blend_rgb(ochre[None, None, :], base[None, None, :], bands)
    stone = blend_rgb(stone, cream[None, None, :], smoothstep(0.42, 0.88, broad) * 0.28)
    stone = blend_rgb(stone, ochre[None, None, :] * 0.80, pores * 0.55)
    stone = np.clip(stone * tile_tone[..., None], 0.0, 1.0)
    albedo = blend_rgb(grout_col[None, None, :], stone, is_tile)

    height = 0.16 * (1.0 - is_tile) + is_tile * (0.62 + 0.26 * bevel + 0.08 * bands - 0.14 * pores)
    rough = np.clip(0.88 * (1.0 - is_tile) + is_tile * (0.58 + 0.14 * (1.0 - bands) + 0.20 * pores), 0.48, 0.94)
    normal = height_to_normal(height, strength=4.5)
    ao = np.clip(np.round((0.64 + 0.36 * is_tile * (0.86 + 0.14 * bevel) * (1.0 - 0.22 * pores)) * 255.0), 0, 255).astype(np.uint8)
    save_pbr_set("floor_tile_warm_stone", albedo, normal, rough, ao)


def make_floor_herringbone() -> None:
    """Strictly periodic orthogonal herringbone parquet (64 planks per tile, L:W = 4:1)."""
    rng = np.random.default_rng(206)
    r = 4  # plank aspect ratio L / W
    period = 2 * r  # 8 cells per herringbone period
    repeats = 2     # 16x16 cells => 64 planks per 1024x1024 tile
    grid = period * repeats

    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    u = (xx / SIZE) * grid
    v = (yy / SIZE) * grid
    gi = np.floor(u).astype(np.int32)
    gj = np.floor(v).astype(np.int32)
    fi = u - gi
    fj = v - gj

    diff = (gi - gj) % period
    is_h = diff < r  # horizontal plank if 0 <= (i-j) % 2r < r

    # Local coordinates [0,1] along length and across width
    along = np.where(is_h, (diff + fi) / r, (((gj - gi) % period) - 1 + fj) / r)
    across = np.where(is_h, fj, fi)

    # Unique periodic plank ID (in 0..63 range)
    pid_r = np.where(is_h, gj % grid, gi % grid)
    # Distinguish the two copies of same row/col along the `repeats` dimension
    blk = np.where(is_h, (gi - diff) // period, (gj - (((gj - gi) % period) - 1)) // period) % repeats
    plank_id = np.where(is_h, 0, 1) * (grid * repeats) + pid_r * repeats + blk

    # Bevel & seam distances (scale along distance by r so seam width is uniform in pixels!)
    d_along = np.minimum(along, 1.0 - along) * r
    d_across = np.minimum(across, 1.0 - across)
    edge_dist = np.minimum(d_along, d_across)
    seam_w = 0.028
    bevel_w = 0.088
    is_plank = smoothstep(seam_w * 0.55, seam_w * 1.35, edge_dist)
    bevel = smoothstep(seam_w, bevel_w, edge_dist)

    honey_dark = hex_to_rgb("#A67B4B")
    honey_mid = hex_to_rgb("#CBA370")
    honey_light = hex_to_rgb("#DFBF8F")
    groove_col = hex_to_rgb("#5A4027")

    albedo = np.zeros((SIZE, SIZE, 3), dtype=np.float64)
    grain_map = np.zeros((SIZE, SIZE), dtype=np.float64)
    for pid in np.unique(plank_id):
        sel = plank_id == pid
        prng = np.random.default_rng(5000 + int(pid) * 19)
        g = _wood_grain(along[sel], across[sel], float(prng.uniform(0.0, 100.0)), prng)
        grain_map[sel] = g
        tone = float(prng.uniform(0.91, 1.08))
        warm = float(prng.uniform(-0.028, 0.028))
        col = np.where(
            (g < 0.5)[..., None],
            honey_dark[None, :] * (1.0 - g[..., None] * 2.0) + honey_mid[None, :] * (g[..., None] * 2.0),
            honey_mid[None, :] * (1.0 - (g[..., None] - 0.5) * 2.0) + honey_light[None, :] * ((g[..., None] - 0.5) * 2.0),
        )
        albedo[sel] = np.clip(col * tone + np.array([warm, warm * 0.55, -warm * 0.4]), 0.0, 1.0)

    pores = periodic_lowpass(SIZE, rng, sigma_px=0.9)
    albedo = np.clip(albedo * (0.96 + 0.07 * pores[..., None]), 0.0, 1.0)
    albedo = blend_rgb(groove_col[None, None, :], albedo, is_plank)

    height = 0.14 * (1.0 - is_plank) + is_plank * (0.58 + 0.28 * bevel + 0.09 * grain_map + 0.05 * pores)
    rough = np.clip(0.84 * (1.0 - is_plank) + is_plank * (0.38 + 0.12 * (1.0 - grain_map) + 0.03 * (1.0 - pores)), 0.30, 0.90)
    normal = height_to_normal(height, strength=4.2)
    ao = np.clip(np.round((0.58 + 0.42 * is_plank * (0.85 + 0.15 * bevel)) * 255.0), 0, 255).astype(np.uint8)
    save_pbr_set("floor_tile_herringbone", albedo, normal, rough, ao)


def make_floor_tiles() -> None:
    make_floor_terrazzo()
    make_floor_checkerboard()
    make_floor_wood_plank()
    make_floor_slate_grey()
    make_floor_warm_stone()
    make_floor_herringbone()


# ---------------------------------------------------------------------
# 4 Decoration Posters (1024 x 1536)
# ---------------------------------------------------------------------
def _load_font(filename: str, size: int) -> ImageFont.FreeTypeFont:
    path = os.path.join(FONT_DIR, filename)
    return ImageFont.truetype(path, size=size)


def _draw_centered_text(draw: ImageDraw.ImageDraw, cx: float, y: float, text: str, font: ImageFont.FreeTypeFont, fill: tuple[int, ...]) -> None:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text((cx - tw * 0.5 - bbox[0], y - bbox[1]), text, font=font, fill=fill)


def _add_paper_grain(img: Image.Image, strength: float = 0.025, seed: int = 99) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.asarray(img, dtype=np.float64) / 255.0
    noise = gaussian_filter(rng.standard_normal(arr.shape[:2]), sigma=0.7)
    noise = noise / (noise.std() + 1e-12) * strength
    arr = np.clip(arr + noise[..., None], 0.0, 1.0)
    return Image.fromarray(np.round(arr * 255.0).astype(np.uint8), mode="RGB")


def _draw_poster_frame(
    bg: str,
    accent: str,
    cream: str,
    brand_bg: str,
    brand_fg: str,
    title_lines: list[str],
    subtitle: str,
    badge_text: str,
    title_color: str,
    sub_color: str,
    title_size: int = 98,
    art_fn=None,
    seed: int = 1,
) -> Image.Image:
    W, H = 1024, 1536
    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)

    # Outer editorial border & soft corner arch backdrop
    draw.rounded_rectangle([38, 38, W - 38, H - 38], radius=34, outline=accent, width=6)
    draw.rounded_rectangle([58, 58, W - 58, H - 58], radius=26, outline=cream, width=3)

    # Subtle arch card in center for hero artwork
    draw.rounded_rectangle([118, 228, W - 118, 948], radius=380, fill=cream)
    draw.rounded_rectangle([136, 246, W - 136, 930], radius=362, outline=accent, width=4)

    # Top brand pill: FRESH AISLE
    f_brand = _load_font("Poppins-Bold.ttf", 30)
    pill_w, pill_h = 330, 62
    px0, py0 = (W - pill_w) // 2, 108
    draw.rounded_rectangle([px0, py0, px0 + pill_w, py0 + pill_h], radius=31, fill=brand_bg)
    _draw_centered_text(draw, W * 0.5, py0 + 17, "FRESH AISLE", f_brand, tuple(int(c * 255) for c in hex_to_rgb(brand_fg)))

    # Hero illustration inside arch
    if art_fn is not None:
        art_fn(draw, W * 0.5, 588)

    # Headline
    f_title = _load_font("Poppins-ExtraBold.ttf", title_size)
    ty = 1012 if len(title_lines) == 2 else 1048
    for i, line in enumerate(title_lines):
        _draw_centered_text(draw, W * 0.5, ty + i * int(title_size * 1.04), line, f_title, tuple(int(c * 255) for c in hex_to_rgb(title_color)))

    # Decorative divider bar
    div_y = ty + len(title_lines) * int(title_size * 1.04) + 28
    draw.rounded_rectangle([W // 2 - 140, div_y, W // 2 + 140, div_y + 7], radius=4, fill=accent)

    # Subtitle
    f_sub = _load_font("Poppins-Medium.ttf" if os.path.exists(os.path.join(FONT_DIR, "Poppins-Medium.ttf")) else "Poppins-SemiBold.ttf", 40)
    _draw_centered_text(draw, W * 0.5, div_y + 34, subtitle, f_sub, tuple(int(c * 255) for c in hex_to_rgb(sub_color)))

    # Bottom editorial pill badge
    f_badge = _load_font("Poppins-Bold.ttf", 27)
    bw, bh = 520, 62
    bx0, by0 = (W - bw) // 2, 1368
    draw.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=31, fill=accent)
    _draw_centered_text(draw, W * 0.5, by0 + 18, badge_text, f_badge, tuple(int(c * 255) for c in hex_to_rgb(brand_fg if accent in ("#7BA37F", "#E6AD2E", "#F2B938") else cream)))

    return _add_paper_grain(img, strength=0.018, seed=seed)


def _draw_pointed_leaf(draw: ImageDraw.ImageDraw, x0: float, y0: float, length: float, width: float, angle: float, fill: str, vein: str) -> None:
    """Draw a sleek pointed botanical leaf anchored at (x0, y0)."""
    pts = []
    # Right edge (0 -> pi)
    for t in np.linspace(0.0, 1.0, 18):
        lx = length * t
        ly = width * math.sin(t * math.pi) ** 0.78 * (1.0 - 0.18 * t)
        rx = lx * math.cos(angle) - ly * math.sin(angle)
        ry = lx * math.sin(angle) + ly * math.cos(angle)
        pts.append((x0 + rx, y0 + ry))
    # Left edge (pi -> 0)
    for t in np.linspace(1.0, 0.0, 18):
        lx = length * t
        ly = -width * math.sin(t * math.pi) ** 0.78 * (1.0 - 0.18 * t)
        rx = lx * math.cos(angle) - ly * math.sin(angle)
        ry = lx * math.sin(angle) + ly * math.cos(angle)
        pts.append((x0 + rx, y0 + ry))
    draw.polygon(pts, fill=fill)
    ex = x0 + length * 0.86 * math.cos(angle)
    ey = y0 + length * 0.86 * math.sin(angle)
    draw.line([(x0, y0), (ex, ey)], fill=vein, width=4)


def _art_organic(draw: ImageDraw.ImageDraw, cx: float, cy: float) -> None:
    # Layered botanical circle aura
    draw.ellipse([cx - 210, cy - 210, cx + 210, cy + 210], fill="#DCE7DA")
    draw.ellipse([cx - 165, cy - 165, cx + 165, cy + 165], fill="#C4D7C1")
    # Graceful curved main stem
    draw.line([(cx, cy + 190), (cx, cy - 122)], fill="#244C36", width=13)
    # Sleek pointed botanical leaf pairs
    leaf_pairs = [
        (cy + 102, 162, 46, -0.58, "#26593C", "#7BA37F"),
        (cy + 28,  174, 48, -0.46, "#3C7A52", "#9CC09D"),
        (cy - 44,  140, 40, -0.40, "#5B9565", "#C4D7C1"),
    ]
    for ly, l_len, l_wid, tilt, col, vcol in leaf_pairs:
        _draw_pointed_leaf(draw, cx, ly, l_len, l_wid, tilt, col, vcol)
        _draw_pointed_leaf(draw, cx, ly, l_len, l_wid, math.pi - tilt, col, vcol)
    # Pointed top crown leaf
    _draw_pointed_leaf(draw, cx, cy - 95, 118, 38, -math.pi * 0.5, "#244C36", "#7BA37F")
    # Crisp terracotta botanical berries/accents
    for dx, dy, r in [(-108, 146, 20), (108, 146, 20), (0, -28, 15)]:
        draw.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill="#C96F53")
        draw.ellipse([cx + dx - r * 0.42, cy + dy - r * 0.52, cx + dx - r * 0.05, cy + dy - r * 0.14], fill="#E69B82")


def _art_bakery(draw: ImageDraw.ImageDraw, cx: float, cy: float) -> None:
    # Warm golden sun halo
    draw.ellipse([cx - 210, cy - 210, cx + 210, cy + 210], fill="#F4DFBA")
    draw.ellipse([cx - 155, cy - 155, cx + 155, cy + 155], fill="#ECC98A")
    # Symmetrical angled golden wheat sheaves framing the sourdough loaf
    for s in (-1, 1):
        stem_pts = []
        for t in np.linspace(0.0, 1.0, 16):
            sx = cx + s * (110 + 92 * math.sin(t * 2.15))
            sy = cy + 158 - 255 * t
            stem_pts.append((sx, sy))
        draw.line(stem_pts, fill="#8C592B", width=6)
        for k in range(5):
            idx = 4 + k * 2
            wx, wy = stem_pts[idx]
            ang_in = (-math.pi * 0.72 if s == 1 else -math.pi * 0.28)
            ang_out = (-math.pi * 0.28 if s == 1 else -math.pi * 0.72)
            _draw_pointed_leaf(draw, wx, wy, 36, 11, ang_in, "#D89A3C", "#F6DA99")
            _draw_pointed_leaf(draw, wx, wy, 34, 10, ang_out, "#C78328", "#ECC06E")
    # Artisan round sourdough boule with crust shadow
    draw.ellipse([cx - 148, cy + 8, cx + 148, cy + 148], fill="#6E3919")
    draw.ellipse([cx - 142, cy - 14, cx + 142, cy + 128], fill="#A85E2B")
    draw.ellipse([cx - 118, cy - 2, cx + 118, cy + 100], fill="#D38B47")
    # Flour-dusted crown & crisp diagonal scoring cuts
    draw.arc([cx - 90, cy + 10, cx + 90, cy + 88], start=198, end=342, fill="#FBF3E4", width=9)
    for ox in (-48, 0, 48):
        draw.line([(cx + ox - 16, cy + 24), (cx + ox + 14, cy + 66)], fill="#6E3919", width=8)
    # Golden croissant silhouette hovering above loaf
    draw.pieslice([cx - 92, cy - 134, cx + 92, cy - 22], start=190, end=350, fill="#D98B32")
    draw.ellipse([cx - 50, cy - 112, cx + 50, cy - 64], fill="#ECC06E")
    draw.line([(cx - 34, cy - 100), (cx - 22, cy - 62)], fill="#8A4B23", width=5)
    draw.line([(cx + 34, cy - 100), (cx + 22, cy - 62)], fill="#8A4B23", width=5)
    # Rising aroma curls
    for ox in (-50, 0, 50):
        draw.arc([cx + ox - 15, cy - 202, cx + ox + 15, cy - 152], start=120, end=300, fill="#8C592B", width=6)


def _art_coffee(draw: ImageDraw.ImageDraw, cx: float, cy: float) -> None:
    # Espresso halo
    draw.ellipse([cx - 210, cy - 210, cx + 210, cy + 210], fill="#E6D5C0")
    draw.ellipse([cx - 158, cy - 158, cx + 158, cy + 158], fill="#D8BEA0")
    # Saucer
    draw.ellipse([cx - 175, cy + 122, cx + 175, cy + 176], fill="#5E4032")
    draw.ellipse([cx - 148, cy + 116, cx + 148, cy + 156], fill="#3A261F")
    # Handle
    draw.arc([cx + 92, cy - 20, cx + 190, cy + 92], start=270, end=90, fill="#3A261F", width=24)
    # Cup body
    draw.rounded_rectangle([cx - 130, cy - 42, cx + 130, cy + 142], radius=48, fill="#2C1E1A")
    draw.rectangle([cx - 130, cy - 42, cx + 130, cy + 22], fill="#2C1E1A")
    # Warm caramel sleeve band
    draw.rounded_rectangle([cx - 122, cy + 24, cx + 122, cy + 88], radius=16, fill="#C88E5B")
    # Foam top ellipse & latte art heart
    draw.ellipse([cx - 128, cy - 68, cx + 128, cy - 12], fill="#F7EFE2")
    draw.ellipse([cx - 110, cy - 60, cx + 110, cy - 20], fill="#C88E5B")
    draw.ellipse([cx - 34, cy - 52, cx + 4, cy - 26], fill="#F7EFE2")
    draw.ellipse([cx - 4, cy - 52, cx + 34, cy - 26], fill="#F7EFE2")
    draw.polygon([(cx - 32, cy - 34), (cx + 32, cy - 34), (cx, cy - 18)], fill="#F7EFE2")
    # Rising steam ribbons
    for ox in (-56, 0, 56):
        draw.arc([cx + ox - 20, cy - 196, cx + ox + 20, cy - 136], start=110, end=290, fill="#6F4B37", width=9)
        draw.arc([cx + ox - 20, cy - 144, cx + ox + 20, cy - 86], start=290, end=110, fill="#6F4B37", width=9)
    # Roasted coffee beans flanking bottom
    for dx, dy in [(-142, -92), (144, -98)]:
        draw.ellipse([cx + dx - 28, cy + dy - 20, cx + dx + 28, cy + dy + 20], fill="#3A261F")
        draw.line([(cx + dx - 18, cy + dy - 8), (cx + dx + 18, cy + dy + 8)], fill="#D8BEA0", width=4)


def _art_loyalty(draw: ImageDraw.ImageDraw, cx: float, cy: float) -> None:
    # Sunlit concentric badge rings
    draw.ellipse([cx - 210, cy - 210, cx + 210, cy + 210], fill="#E4EFE6")
    draw.ellipse([cx - 168, cy - 168, cx + 168, cy + 168], fill="#F5DF9E")
    # Stylized membership card (tilted graphic via polygon shadow + rounded card)
    draw.rounded_rectangle([cx - 178, cy - 72, cx + 188, cy + 146], radius=26, fill="#164A31")
    draw.rounded_rectangle([cx - 190, cy - 88, cx + 176, cy + 130], radius=26, fill="#1F6A45")
    # Gold stripe & chip
    draw.rectangle([cx - 190, cy - 42, cx + 176, cy - 2], fill="#F2B938")
    draw.rounded_rectangle([cx - 150, cy + 28, cx - 86, cy + 76], radius=10, fill="#F5DF9E")
    draw.line([(cx - 118, cy + 28), (cx - 118, cy + 76)], fill="#B5841F", width=3)
    draw.line([(cx - 150, cy + 52), (cx - 86, cy + 52)], fill="#B5841F", width=3)
    # Card dots
    for k in range(3):
        dx = cx - 42 + k * 56
        draw.rounded_rectangle([dx, cy + 44, dx + 38, cy + 58], radius=7, fill="#DCECE2")
    # Big golden reward star floating above card
    sx, sy = cx, cy - 122
    outer_r, inner_r = 78, 34
    spts = []
    for i in range(10):
        ang = -math.pi * 0.5 + i * math.pi / 5.0
        rr = outer_r if i % 2 == 0 else inner_r
        spts.append((sx + math.cos(ang) * rr, sy + math.sin(ang) * rr))
    draw.polygon(spts, fill="#F2B938", outline="#B5841F")
    # Floating accent coins / sparkles
    for dx, dy, r, col in [(-170, -135, 22, "#1F6A45"), (168, -125, 26, "#F2B938"), (-188, 164, 16, "#F2B938"), (188, 164, 18, "#1F6A45")]:
        draw.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill=col)


def make_posters() -> None:
    os.makedirs(POSTER_DIR, exist_ok=True)
    posters = [
        (
            "deco_poster_organic.png",
            dict(
                bg="#244C36",
                accent="#7BA37F",
                cream="#F5EFE2",
                brand_bg="#F5EFE2",
                brand_fg="#244C36",
                title_lines=["FRESH &", "ORGANIC"],
                subtitle="Local Farms Daily",
                badge_text="100% SEASONAL PICK",
                title_color="#F5EFE2",
                sub_color="#CFE1CD",
                title_size=98,
                art_fn=_art_organic,
                seed=301,
            ),
        ),
        (
            "deco_poster_bakery.png",
            dict(
                bg="#4E2F1E",
                accent="#D99A3B",
                cream="#FBF3E4",
                brand_bg="#D99A3B",
                brand_fg="#3C2214",
                title_lines=["WARM", "BAKERY"],
                subtitle="Baked Every Morning",
                badge_text="OVEN FRESH  •  7 AM",
                title_color="#FBF3E4",
                sub_color="#F0D3A0",
                title_size=102,
                art_fn=_art_bakery,
                seed=302,
            ),
        ),
        (
            "deco_poster_coffee.png",
            dict(
                bg="#2C1E1A",
                accent="#C88E5B",
                cream="#F3E8D9",
                brand_bg="#C88E5B",
                brand_fg="#2C1E1A",
                title_lines=["COFFEE", "CORNER"],
                subtitle="Roast & Relax",
                badge_text="HOUSE BLEND  •  FRESH BREW",
                title_color="#F3E8D9",
                sub_color="#E4C19B",
                title_size=100,
                art_fn=_art_coffee,
                seed=303,
            ),
        ),
        (
            "deco_poster_loyalty.png",
            dict(
                bg="#164A31",
                accent="#E6AD2E",
                cream="#F7F5EE",
                brand_bg="#F2B938",
                brand_fg="#164A31",
                title_lines=["FRESH", "CLUB"],
                subtitle="Collect Points, Save More",
                badge_text="JOIN FREE IN-STORE",
                title_color="#F7F5EE",
                sub_color="#F6DE9B",
                title_size=104,
                art_fn=_art_loyalty,
                seed=304,
            ),
        ),
    ]
    for fname, kwargs in posters:
        img = _draw_poster_frame(**kwargs)
        path = os.path.join(POSTER_DIR, fname)
        img.save(path, optimize=True)
        print(f"Saved poster: {fname} ({img.size[0]}x{img.size[1]})")


def main() -> None:
    make_wall_paints()
    make_floor_tiles()
    make_posters()
    print("Done! Generated 12 seamless PBR texture sets and 4 posters.")


if __name__ == "__main__":
    main()
