"""AGY-04 Audio v2 pipeline: build 46 real-recording replacements for Fresh Aisle.

Replaces every previously synthesised sound in `assets/audio/` (8 ambience loops,
1 radio station jingle, 32 synthesised/hybrid SFX, plus upgraded real-recording
versions of `box_drop_1..3` and `notes_1..2` — 46 files total) while preserving
the untouched Kenney CC0 SFX (32 files), Ylmir rain roof ambience (1 file), and
Kevin MacLeod CC-BY 4.0 music tracks (9 files).

Usage:
    python tools/audio/build_v2.py --raw-dir /path/to/downloaded/raw/audio
    python tools/audio/build_v2.py --raw-dir ... --update-sources

All outputs adhere strictly to docs/TECH.md §7 & AGY-02 contracts:
  - Format: Ogg Vorbis q6, 44.1 kHz
  - SFX (assets/audio/sfx/*.ogg): mono, peak -3.0 dBFS
  - Ambience (assets/audio/amb/*.ogg): stereo, seamless equal-power loop (>= 8s)
  - Music (assets/audio/music/*.ogg): stereo, -16.0 LUFS
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf

from audio_utils import (
    SR,
    biquad_peak,
    butter_filter,
    fade_edges,
    make_seamless_loop,
    normalize_lufs,
    normalize_peak,
    read_audio,
    remove_dc,
    soft_limit,
    to_mono,
    to_stereo,
    write_ogg,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
AUDIO_ROOT = REPO_ROOT / "assets" / "audio"
SOURCES_MD = AUDIO_ROOT / "SOURCES.md"
SONNISS_URL = "https://sonniss.com/gameaudiogdc"


def slice_sec(y: np.ndarray, start_s: float, end_s: Optional[float] = None, sr: int = SR) -> np.ndarray:
    s = max(0, int(round(start_s * sr)))
    e = y.shape[0] if end_s is None else min(y.shape[0], int(round(end_s * sr)))
    if e <= s:
        raise ValueError(f"Empty slice [{start_s}, {end_s}] on audio of length {y.shape[0]/sr:.2f}s")
    return y[s:e].copy()


def load_meta(raw_dir: Path, rel_audio: str) -> dict:
    meta_path = (raw_dir / rel_audio).with_suffix(".json")
    if not meta_path.exists():
        raise FileNotFoundError(f"Missing provenance metadata: {meta_path}")
    return json.loads(meta_path.read_text(encoding="utf-8"))


def format_provenance_row(local_path: str, role_desc: str, metas: List[dict]) -> dict:
    """Format a SOURCES.md provenance entry from one or more raw download JSON records."""
    if len(metas) == 1:
        m = metas[0]
        if "ident" in m:
            # Sonniss GDC bundle recording
            lib = " ".join(m["library"].split())
            supplier = lib.split(" - ", 1)[0].strip()
            year = m["year"]
            fname = m["filename"]
            return {
                "asset": f"Sonniss #GameAudioGDC {year} — {lib} ({fname}) — {role_desc}",
                "author": f"{supplier} (via Sonniss #GameAudioGDC {year})",
                "source_url": SONNISS_URL,
                "licence": "Sonniss GDC Royalty-Free Commercial",
                "licence_url": SONNISS_URL,
                "local_path": local_path,
            }
        # Freesound CC0 recording
        return {
            "asset": f"Freesound — \"{m['title']}\" — {role_desc}",
            "author": m["author"],
            "source_url": m["source_url"],
            "licence": m["licence"],
            "licence_url": m["licence_url"],
            "local_path": local_path,
        }

    # Multi-source composite (e.g. box_open: two Sonniss real recordings combined)
    parts = []
    authors = []
    for m in metas:
        lib = " ".join(m["library"].split())
        supplier = lib.split(" - ", 1)[0].strip()
        parts.append(f"{lib} ({m['filename']})")
        if supplier not in authors:
            authors.append(supplier)
    years = sorted({str(m["year"]) for m in metas})
    year_str = "/".join(years)
    return {
        "asset": f"Sonniss #GameAudioGDC {year_str} — {' + '.join(parts)} — {role_desc}",
        "author": f"{', '.join(authors)} (via Sonniss #GameAudioGDC {year_str})",
        "source_url": SONNISS_URL,
        "licence": "Sonniss GDC Royalty-Free Commercial",
        "licence_url": SONNISS_URL,
        "local_path": local_path,
    }


# ---------------------------------------------------------------------------
# 1. Ambience loops (8 stereo files; rain_roof_loop.ogg preserved unchanged)
# ---------------------------------------------------------------------------

AMB_SPECS: List[dict] = [
    {
        "name": "store_hvac_loop",
        "src": "raw_amb/uk_supermarket_chilled_ac.wav",
        "start_s": 19.0,
        "end_s": 44.0,
        "crossfade_s": 3.0,
        "hpf_hz": 28.0,
        "lpf_hz": None,
        "target_lufs": -20.0,
        "desc": "supermarket chilled-aisle HVAC & air conditioning bed",
    },
    {
        "name": "fridge_hum_loop",
        "src": "raw_amb/jake_fridge_cooler.wav",
        "start_s": 58.0,
        "end_s": 83.0,
        "crossfade_s": 3.0,
        "hpf_hz": 32.0,
        "lpf_hz": None,
        "target_lufs": -20.0,
        "desc": "refrigeration compressor & cooler hum",
    },
    {
        "name": "fluorescent_hum_loop",
        "src": "raw_amb/axl_fluorescent_lamp.wav",
        "start_s": 42.0,
        "end_s": 67.0,
        "crossfade_s": 3.0,
        "hpf_hz": 40.0,
        "lpf_hz": 12000.0,
        "target_lufs": -21.5,
        "phase_align": True,
        "desc": "fluorescent tube electromagnetic ballast hum",
    },
    {
        "name": "crowd_murmur_light_loop",
        "src": "raw_amb/uberduo_aisle_crowd.wav",
        "start_s": 22.0,
        "end_s": 47.0,
        "crossfade_s": 3.0,
        "hpf_hz": 35.0,
        "lpf_hz": None,
        "target_lufs": -20.0,
        "desc": "light indoor supermarket aisle shopper murmur",
    },
    {
        "name": "crowd_murmur_busy_loop",
        "src": "raw_amb/madrid_market_busy.wav",
        "start_s": 64.0,
        "end_s": 89.0,
        "crossfade_s": 3.0,
        "hpf_hz": 35.0,
        "lpf_hz": None,
        "target_lufs": -19.0,
        "desc": "busy peak-hour indoor market crowd walla",
    },
    {
        "name": "street_day_loop",
        "src": "raw_amb/vienna_day_sidestreet.wav",
        "start_s": 70.0,
        "end_s": 95.0,
        "crossfade_s": 3.0,
        "hpf_hz": 30.0,
        "lpf_hz": None,
        "target_lufs": -20.0,
        "desc": "daytime neighbourhood street ambience",
    },
    {
        "name": "street_night_loop",
        "src": "raw_amb/night_cricket_traffic.wav",
        "start_s": 15.0,
        "end_s": 40.0,
        "crossfade_s": 3.0,
        "hpf_hz": 35.0,
        "lpf_hz": None,
        "target_lufs": -21.0,
        "desc": "quiet nighttime street traffic & crickets",
    },
    {
        "name": "backroom_loop",
        "src": "raw_amb/hzandbits_hvac_roomtone.wav",
        "start_s": 1.0,
        "end_s": 26.0,
        "crossfade_s": 3.0,
        "hpf_hz": 28.0,
        "lpf_hz": 10000.0,
        "target_lufs": -22.0,
        "desc": "enclosed storage backroom HVAC drone & room tone",
    },
]


def make_phase_aligned_loop(
    y: np.ndarray,
    crossfade_sec: float = 3.0,
    sr: int = SR,
) -> np.ndarray:
    """Create a phase-coherent, Vorbis-safe seamless loop for periodic hums (e.g. 50/60 Hz).

    1. Aligns the equal-power crossfade length to maximum waveform phase correlation so
       the blend stays level with zero phase cancellation.
    2. Circularly rotates the closed loop so sample 0 / -1 sits at the quietest, lowest-slope
       zero-crossing across all channels, eliminating Vorbis MDCT frame-edge clicks.
    """
    y = remove_dc(y, sr=sr)
    n = y.shape[0]
    xf = min(n // 3, int(sr * crossfade_sec))
    nom_split = n - xf
    corr_win = int(sr * 0.100)
    search_rad = int(sr * 0.100)
    lo = max(xf + 100, nom_split - search_rad)
    hi = min(n - corr_win - 10, nom_split + search_rad)

    ref = y[:corr_win]
    ref_norm = float(np.sqrt(np.sum(ref * ref))) + 1e-12
    best_split = nom_split
    best_corr = -1e9
    for pos in range(lo, hi):
        seg = y[pos : pos + corr_win]
        corr = float(np.sum(ref * seg)) / (ref_norm * (float(np.sqrt(np.sum(seg * seg))) + 1e-12))
        if corr > best_corr:
            best_corr = corr
            best_split = pos

    split = best_split
    xf = n - split
    theta = np.linspace(0.0, 0.5 * np.pi, xf, endpoint=False)
    fade_in = np.sin(theta)
    fade_out = np.cos(theta)
    if y.ndim == 2:
        fade_in = fade_in[:, None]
        fade_out = fade_out[:, None]
    body = y[:split].copy()
    tail = y[split:]
    body[:xf] = body[:xf] * fade_in + tail * fade_out
    body -= np.mean(body, axis=0, keepdims=True)

    # Rotate closed loop so Vorbis start/end frame sits at minimal amplitude + slope
    mid = body[xf:-xf]
    if y.ndim == 2:
        amp = np.max(np.abs(mid), axis=1)
        step = np.max(np.abs(np.diff(mid, axis=0, prepend=mid[:1])), axis=1)
    else:
        amp = np.abs(mid)
        step = np.abs(np.diff(mid, prepend=mid[:1]))
    rot = xf + int(np.argmin(amp + 1.5 * step))
    return np.roll(body, -rot, axis=0)


def build_ambience(raw_dir: Path, provenance: Dict[str, dict]) -> None:
    print("\n=== Building 8 real ambience loops ===")
    for spec in AMB_SPECS:
        src_path = raw_dir / spec["src"]
        y = read_audio(src_path, target_sr=SR)
        y = to_stereo(y)
        y = slice_sec(y, spec["start_s"], spec["end_s"], sr=SR)
        y = remove_dc(y, sr=SR, cutoff=spec["hpf_hz"])
        if spec["lpf_hz"] is not None:
            y = butter_filter(y, spec["lpf_hz"], btype="low", order=2, sr=SR)
        if spec.get("phase_align"):
            y = make_phase_aligned_loop(y, crossfade_sec=spec["crossfade_s"], sr=SR)
        else:
            y = make_seamless_loop(y, crossfade_sec=spec["crossfade_s"], sr=SR, optimize_seam=True)
        y = normalize_lufs(y, sr=SR, target_lufs=spec["target_lufs"], true_peak_db=-2.0)

        rel_out = f"assets/audio/amb/{spec['name']}.ogg"
        out_path = REPO_ROOT / rel_out
        write_ogg(y, out_path, sr=SR, quality=6.0, mono=False)

        meta = load_meta(raw_dir, spec["src"])
        provenance[rel_out] = format_provenance_row(rel_out, spec["desc"], [meta])
        print(f"  [AMB] {rel_out:42s} dur={len(y)/SR:5.2f}s target={spec['target_lufs']:.1f} LUFS")


# ---------------------------------------------------------------------------
# 2. Music (1 stereo radio jingle; radio_01..08 & menu_theme preserved)
# ---------------------------------------------------------------------------

def build_music_jingle(raw_dir: Path, provenance: Dict[str, dict]) -> None:
    print("\n=== Building real radio jingle ===")
    src_rel = "raw_freesound/fs_jingle_273159.ogg"
    y = read_audio(raw_dir / src_rel, target_sr=SR)
    y = to_stereo(y)
    y = slice_sec(y, 0.0, 5.10, sr=SR)
    y = remove_dc(y, sr=SR, cutoff=30.0)
    y = fade_edges(y, fade_in_ms=15.0, fade_out_ms=260.0, sr=SR)
    y = normalize_lufs(y, sr=SR, target_lufs=-16.0, true_peak_db=-1.0)

    rel_out = "assets/audio/music/radio_jingle.ogg"
    write_ogg(y, REPO_ROOT / rel_out, sr=SR, quality=6.0, mono=False)

    meta = load_meta(raw_dir, src_rel)
    provenance[rel_out] = format_provenance_row(
        rel_out, "in-store daytime radio station bumper", [meta]
    )
    print(f"  [MUS] {rel_out:42s} dur={len(y)/SR:5.2f}s target=-16.0 LUFS")


# ---------------------------------------------------------------------------
# 3. SFX (37 mono files; 32 pure Kenney SFX preserved unchanged)
# ---------------------------------------------------------------------------

SFX_SPECS: List[dict] = [
    # Checkout & Payment
    {
        "name": "scanner_beep",
        "src": "raw_freesound/fs_scanner_883510.ogg",
        "start_s": 0.00,
        "end_s": 0.24,
        "hpf_hz": 120.0,
        "fade_in_ms": 2.0,
        "fade_out_ms": 15.0,
        "desc": "real retail barcode scanner beep",
    },
    {
        "name": "scanner_beep_error",
        "src": "raw_freesound/fs_err_beep_859155.ogg",
        "start_s": 0.00,
        "end_s": 0.42,
        "hpf_hz": 80.0,
        "fade_in_ms": 2.0,
        "fade_out_ms": 25.0,
        "desc": "POS terminal error double-beep",
    },
    {
        "name": "till_open",
        "src": "raw_freesound/fs_till_202531.ogg",
        "start_s": 0.02,
        "end_s": 0.72,
        "hpf_hz": 65.0,
        "fade_in_ms": 3.0,
        "fade_out_ms": 35.0,
        "desc": "POS cash register drawer popping open",
    },
    {
        "name": "till_close",
        "src": "raw_freesound/fs_till_584168.ogg",
        "start_s": 10.12,
        "end_s": 11.65,
        "hpf_hz": 65.0,
        "fade_in_ms": 5.0,
        "fade_out_ms": 50.0,
        "desc": "cash register drawer sliding shut with latch & coin rattle",
    },
    {
        "name": "receipt_print",
        "src": "raw_freesound/fs_receipt_413838.ogg",
        "start_s": 0.00,
        "end_s": 1.57,
        "hpf_hz": 90.0,
        "fade_in_ms": 5.0,
        "fade_out_ms": 30.0,
        "desc": "thermal receipt printer feed & automatic paper cut",
    },
    {
        "name": "card_key",
        "src": "raw_freesound/fs_keypad_840450.ogg",
        "start_s": 0.26,
        "end_s": 0.48,
        "hpf_hz": 120.0,
        "fade_in_ms": 2.0,
        "fade_out_ms": 15.0,
        "desc": "PIN pad / card terminal keypress tone",
    },
    {
        "name": "card_approved",
        "src": "raw_sonniss_sfx/beep_clean_high.wav",
        "start_s": 0.00,
        "end_s": 0.45,
        "hpf_hz": 120.0,
        "fade_in_ms": 2.0,
        "fade_out_ms": 25.0,
        "desc": "card payment approved electronic confirmation chime",
    },
    {
        "name": "card_declined",
        "src": "raw_freesound/fs_err_buzz_493163.ogg",
        "start_s": 2.24,
        "end_s": 2.72,
        "hpf_hz": 70.0,
        "fade_in_ms": 3.0,
        "fade_out_ms": 25.0,
        "desc": "card payment declined low error buzz",
    },
    {
        "name": "notes_1",
        "src": "raw_sonniss_sfx/money_bills_single.wav",
        "start_s": 0.00,
        "end_s": 0.60,
        "hpf_hz": 120.0,
        "fade_in_ms": 4.0,
        "fade_out_ms": 25.0,
        "desc": "crisp paper banknote single count/rustle",
    },
    {
        "name": "notes_2",
        "src": "raw_freesound/fs_notes_40952.ogg",
        "start_s": 0.22,
        "end_s": 1.05,
        "hpf_hz": 200.0,
        "fade_in_ms": 8.0,
        "fade_out_ms": 35.0,
        "desc": "paper banknotes quick two-bill flip",
    },
    # Doors, Cold Fixtures, Cart, Price Gun, Boxes
    {
        "name": "door_chime",
        "src": "raw_freesound/fs_door_chime_879804.ogg",
        "start_s": 0.00,
        "end_s": 1.35,
        "hpf_hz": 100.0,
        "fade_in_ms": 3.0,
        "fade_out_ms": 60.0,
        "desc": "shop entrance automatic ding-dong chime",
    },
    {
        "name": "door_slide_open",
        "src": "raw_sonniss_sfx/sliding_glass_open.wav",
        "start_s": 0.38,
        "end_s": 2.10,
        "hpf_hz": 60.0,
        "fade_in_ms": 25.0,
        "fade_out_ms": 80.0,
        "desc": "sliding glass store entrance door opening",
    },
    {
        "name": "door_slide_close",
        "src": "raw_freesound/fs_autodoor_500762.ogg",
        "start_s": 0.78,
        "end_s": 2.18,
        "hpf_hz": 60.0,
        "fade_in_ms": 30.0,
        "fade_out_ms": 90.0,
        "desc": "automatic sliding glass entrance door closing",
    },
    {
        "name": "fridge_door_open",
        "src": "raw_freesound/fs_fridge_218334.ogg",
        "start_s": 0.08,
        "end_s": 0.98,
        "hpf_hz": 50.0,
        "fade_in_ms": 5.0,
        "fade_out_ms": 40.0,
        "desc": "refrigerator door rubber seal unsticking open",
    },
    {
        "name": "fridge_door_close",
        "src": "raw_sonniss_sfx/fridge_close_sem.wav",
        "start_s": 0.24,
        "end_s": 1.02,
        "hpf_hz": 40.0,
        "fade_in_ms": 5.0,
        "fade_out_ms": 40.0,
        "desc": "refrigerator door cushioned magnetic seal close",
    },
    {
        "name": "freezer_lid_slide",
        "src": "raw_freesound/fs_glass_slide_378866.ogg",
        "start_s": 0.60,
        "end_s": 2.25,
        "hpf_hz": 65.0,
        "fade_in_ms": 20.0,
        "fade_out_ms": 70.0,
        "desc": "chest freezer heavy glass lid sliding on track",
    },
    {
        "name": "price_gun",
        "src": "raw_sonniss_sfx/hole_punch.wav",
        "start_s": 0.58,
        "end_s": 1.18,
        "hpf_hz": 80.0,
        "fade_in_ms": 3.0,
        "fade_out_ms": 30.0,
        "desc": "handheld mechanical price label gun trigger snap",
    },
    {
        "name": "box_flatten",
        "src": "raw_sonniss_sfx/box_crush_5.wav",
        "start_s": 0.00,
        "end_s": 0.85,
        "hpf_hz": 50.0,
        "fade_in_ms": 4.0,
        "fade_out_ms": 45.0,
        "desc": "cardboard shipping carton crushed flat",
    },
    {
        "name": "box_drop_1",
        "src": "raw_freesound/fs_box_drop_465451.ogg",
        "start_s": 3.32,
        "end_s": 3.85,
        "hpf_hz": 40.0,
        "fade_in_ms": 3.0,
        "fade_out_ms": 35.0,
        "desc": "cardboard delivery box floor drop #1",
    },
    {
        "name": "box_drop_2",
        "src": "raw_freesound/fs_box_drop_346169.ogg",
        "start_s": 0.50,
        "end_s": 1.18,
        "hpf_hz": 40.0,
        "fade_in_ms": 3.0,
        "fade_out_ms": 35.0,
        "desc": "cardboard delivery box floor drop #2",
    },
    {
        "name": "box_drop_3",
        "src": "raw_sonniss_sfx/box_drop_multi.wav",
        "start_s": 0.00,
        "end_s": 0.58,
        "hpf_hz": 40.0,
        "fade_in_ms": 3.0,
        "fade_out_ms": 35.0,
        "desc": "cardboard delivery box floor drop #3",
    },
    # Customer non-verbal vocals (zero spoken words)
    {
        "name": "customer_hmm_1",
        "src": "raw_freesound/fs_hmm_697497.ogg",
        "start_s": 0.00,
        "end_s": 0.72,
        "hpf_hz": 80.0,
        "fade_in_ms": 10.0,
        "fade_out_ms": 35.0,
        "desc": "non-verbal customer thoughtful 'hmm' #1",
    },
    {
        "name": "customer_hmm_2",
        "src": "raw_freesound/fs_hmm_727359.ogg",
        "start_s": 1.68,
        "end_s": 2.62,
        "hpf_hz": 90.0,
        "fade_in_ms": 12.0,
        "fade_out_ms": 40.0,
        "desc": "non-verbal customer thoughtful 'hmm' #2",
    },
    {
        "name": "customer_hmm_3",
        "src": "raw_freesound/fs_hmm_337082.ogg",
        "start_s": 0.22,
        "end_s": 0.64,
        "hpf_hz": 90.0,
        "fade_in_ms": 10.0,
        "fade_out_ms": 35.0,
        "desc": "non-verbal customer inquisitive 'hm?' #3",
    },
    {
        "name": "customer_happy_1",
        "src": "raw_freesound/fs_happy_806888.ogg",
        "start_s": 0.08,
        "end_s": 0.66,
        "hpf_hz": 80.0,
        "fade_in_ms": 10.0,
        "fade_out_ms": 35.0,
        "desc": "non-verbal customer pleased 'mm-hmm' #1",
    },
    {
        "name": "customer_happy_2",
        "src": "raw_sonniss_sfx/laugh_female_chuckle.wav",
        "start_s": 0.00,
        "end_s": 0.94,
        "hpf_hz": 90.0,
        "fade_in_ms": 8.0,
        "fade_out_ms": 50.0,
        "desc": "non-verbal customer warm chuckle #2",
    },
    {
        "name": "customer_angry_1",
        "src": "raw_freesound/fs_angry_663651.ogg",
        "start_s": 0.26,
        "end_s": 1.68,
        "hpf_hz": 80.0,
        "fade_in_ms": 12.0,
        "fade_out_ms": 50.0,
        "desc": "non-verbal customer exasperated sigh #1",
    },
    {
        "name": "customer_angry_2",
        "src": "raw_freesound/fs_angry_389652.ogg",
        "start_s": 0.15,
        "end_s": 1.08,
        "hpf_hz": 80.0,
        "fade_in_ms": 10.0,
        "fade_out_ms": 45.0,
        "desc": "non-verbal customer frustrated huff #2",
    },
    # Truck, Cleaning & Acoustic UI
    {
        "name": "truck_arrive",
        "src": "raw_freesound/fs_truck_brakes_192170.ogg",
        "start_s": 8.40,
        "end_s": 13.10,
        "hpf_hz": 35.0,
        "fade_in_ms": 180.0,
        "fade_out_ms": 350.0,
        "desc": "delivery truck diesel approach & air-brake release",
    },
    {
        "name": "truck_reverse_beep",
        "src": "raw_freesound/fs_truck_rev_882933.ogg",
        "start_s": 0.00,
        "end_s": 2.78,
        "hpf_hz": 80.0,
        "fade_in_ms": 10.0,
        "fade_out_ms": 60.0,
        "desc": "delivery truck exterior backup warning beeps",
    },
    {
        "name": "mop",
        "src": "raw_sonniss_sfx/sponge_05.wav",
        "start_s": 0.42,
        "end_s": 1.72,
        "hpf_hz": 80.0,
        "lpf_hz": 7200.0,
        "eq_peak": (420.0, 1.0, 2.5),
        "fade_in_ms": 25.0,
        "fade_out_ms": 65.0,
        "desc": "wet mop / sponge soapy floor wipe strokes",
    },
    {
        "name": "spill",
        "src": "raw_sonniss_sfx/water_splash_008.wav",
        "start_s": 0.00,
        "end_s": 1.45,
        "hpf_hz": 60.0,
        "fade_in_ms": 5.0,
        "fade_out_ms": 80.0,
        "desc": "liquid jug spill & splash on floor",
    },
    {
        "name": "notification",
        "src": "raw_sonniss_sfx/marimba_tone.wav",
        "start_s": 0.00,
        "end_s": 0.75,
        "hpf_hz": 80.0,
        "fade_in_ms": 2.0,
        "fade_out_ms": 60.0,
        "desc": "acoustic marimba warm phone notification ping",
    },
    {
        "name": "money_in",
        "src": "raw_sonniss_sfx/money_coins_register.wav",
        "start_s": 0.22,
        "end_s": 1.02,
        "hpf_hz": 100.0,
        "fade_in_ms": 4.0,
        "fade_out_ms": 50.0,
        "desc": "coins dropping into cash register tray",
    },
    {
        "name": "level_up",
        "src": "raw_sonniss_sfx/marimba_flourish.wav",
        "start_s": 0.20,
        "end_s": 1.35,
        "hpf_hz": 60.0,
        "fade_in_ms": 8.0,
        "fade_out_ms": 110.0,
        "desc": "acoustic marimba ascending store upgrade flourish",
    },
]


def build_sfx(raw_dir: Path, provenance: Dict[str, dict]) -> None:
    print("\n=== Building 37 real SFX (mono, -3.0 dBFS) ===")

    # 35 direct sliced recordings
    for spec in SFX_SPECS:
        y = read_audio(raw_dir / spec["src"], target_sr=SR)
        y = to_mono(y)
        y = slice_sec(y, spec["start_s"], spec["end_s"], sr=SR)
        y = remove_dc(y, sr=SR, cutoff=spec.get("hpf_hz", 30.0))
        if spec.get("lpf_hz"):
            y = butter_filter(y, spec["lpf_hz"], btype="low", order=2, sr=SR)
        if spec.get("eq_peak"):
            freq, q, gain_db = spec["eq_peak"]
            y = biquad_peak(y, freq, q, gain_db, sr=SR)
        y = fade_edges(
            y,
            fade_in_ms=spec.get("fade_in_ms", 4.0),
            fade_out_ms=spec.get("fade_out_ms", 35.0),
            sr=SR,
        )
        y = normalize_peak(y, target_dbfs=-3.0)

        rel_out = f"assets/audio/sfx/{spec['name']}.ogg"
        write_ogg(y, REPO_ROOT / rel_out, sr=SR, quality=6.0, mono=True)
        meta = load_meta(raw_dir, spec["src"])
        provenance[rel_out] = format_provenance_row(rel_out, spec["desc"], [meta])
        print(f"  [SFX] {rel_out:42s} dur={len(y)/SR:5.2f}s")

    # 36. cart_roll_loop (seamless mono loop from real supermarket tile cart rolling)
    cart_src = "raw_freesound/fs_cart_434885.ogg"
    y_cart = read_audio(raw_dir / cart_src, target_sr=SR)
    y_cart = to_mono(y_cart)
    y_cart = slice_sec(y_cart, 4.50, 12.50, sr=SR)
    y_cart = remove_dc(y_cart, sr=SR, cutoff=75.0)
    y_cart = make_seamless_loop(y_cart, crossfade_sec=1.5, sr=SR, optimize_seam=True)
    y_cart = normalize_peak(y_cart, target_dbfs=-3.0)
    rel_cart = "assets/audio/sfx/cart_roll_loop.ogg"
    write_ogg(y_cart, REPO_ROOT / rel_cart, sr=SR, quality=6.0, mono=True)
    provenance[rel_cart] = format_provenance_row(
        rel_cart,
        "seamless shopping cart rolling on supermarket tiles",
        [load_meta(raw_dir, cart_src)],
    )
    print(f"  [SFX] {rel_cart:42s} dur={len(y_cart)/SR:5.2f}s (LOOP)")

    # 37. box_open (real Sonniss masking-tape rip + real Sonniss cardboard package flap open)
    tape_src = "raw_sonniss_sfx/tape_strip_masking.wav"
    flap_src = "raw_sonniss_sfx/box_open_pkg.wav"
    y_tape = to_mono(read_audio(raw_dir / tape_src, target_sr=SR))
    y_tape = slice_sec(y_tape, 0.00, 0.54, sr=SR)
    y_tape = remove_dc(y_tape, sr=SR, cutoff=80.0)
    y_tape = fade_edges(y_tape, fade_in_ms=4.0, fade_out_ms=45.0, sr=SR)
    y_tape = normalize_peak(y_tape, target_dbfs=-3.5)

    y_flap = to_mono(read_audio(raw_dir / flap_src, target_sr=SR))
    y_flap = slice_sec(y_flap, 1.55, 2.32, sr=SR)
    y_flap = remove_dc(y_flap, sr=SR, cutoff=55.0)
    y_flap = fade_edges(y_flap, fade_in_ms=25.0, fade_out_ms=55.0, sr=SR)
    y_flap = normalize_peak(y_flap, target_dbfs=-5.0)

    offset = int(round(0.36 * SR))
    total_len = max(len(y_tape), offset + len(y_flap))
    y_box = np.zeros(total_len, dtype=np.float64)
    y_box[: len(y_tape)] += y_tape
    y_box[offset : offset + len(y_flap)] += y_flap
    y_box = soft_limit(y_box, ceiling_db=-2.0)
    y_box = normalize_peak(y_box, target_dbfs=-3.0)

    rel_box = "assets/audio/sfx/box_open.ogg"
    write_ogg(y_box, REPO_ROOT / rel_box, sr=SR, quality=6.0, mono=True)
    provenance[rel_box] = format_provenance_row(
        rel_box,
        "packing tape rip followed by cardboard box flaps opening",
        [load_meta(raw_dir, tape_src), load_meta(raw_dir, flap_src)],
    )
    print(f"  [SFX] {rel_box:42s} dur={len(y_box)/SR:5.2f}s (COMPOSITE)")


# ---------------------------------------------------------------------------
# 4. Update assets/audio/SOURCES.md preserving untouched rows
# ---------------------------------------------------------------------------

def update_sources_md(provenance: Dict[str, dict], sources_path: Path = SOURCES_MD) -> None:
    """Update only the replaced rows in assets/audio/SOURCES.md, preserving all untouched rows."""
    text = sources_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    # Preserve existing rows and CC-BY section verbatim, replacing matching local paths
    table_rows: Dict[str, str] = {}
    tail_lines: List[str] = []
    in_tail = False

    row_re = re.compile(r"^\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*`([^`]+)`\s*\|$")
    for line in lines:
        if line.startswith("## CC-BY 4.0 Attributions"):
            in_tail = True
        if in_tail:
            tail_lines.append(line)
            continue
        m = row_re.match(line)
        if m:
            local_path = m.group(6)
            table_rows[local_path] = line

    for local_path, row in provenance.items():
        table_rows[local_path] = (
            f"| {row['asset']} | {row['author']} | {row['source_url']} | "
            f"{row['licence']} | {row['licence_url']} | `{row['local_path']}` |"
        )

    out_lines: List[str] = [
        "# Audio Asset Sources & Licences",
        "",
        (
            "All 84 audio assets in `assets/audio/` are real recordings or studio-recorded "
            "foley/music using free commercial licences only (CC0 1.0 Public Domain, "
            "Sonniss #GameAudioGDC Royalty-Free Commercial Licence, or CC-BY 4.0 with full "
            "attribution below). This table matches the format of `docs/SOURCES.md` for merging."
        ),
        "",
        "| Asset | Author | Source URL | Licence | Licence URL | Local Path |",
        "|---|---|---|---|---|---|",
    ]
    for lp in sorted(table_rows.keys()):
        out_lines.append(table_rows[lp])

    if tail_lines:
        out_lines.append("")
        out_lines.extend(tail_lines)

    out_lines.append("")
    sources_path.write_text("\n".join(out_lines), encoding="utf-8")
    print(f"\nUpdated {sources_path.relative_to(REPO_ROOT)} ({len(table_rows)} total rows, {len(provenance)} replaced).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build AGY-04 Audio v2 real-recording replacements")
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path(os.environ.get("FRESH_AISLE_RAW_AUDIO_V2", ".")),
        help="Directory containing raw_amb/, raw_sonniss_sfx/, raw_freesound/ downloads + .json metadata",
    )
    parser.add_argument(
        "--update-sources",
        action="store_true",
        help="Update assets/audio/SOURCES.md with exact provenance for all 46 replaced files",
    )
    parser.add_argument(
        "--meta-out",
        type=Path,
        default=None,
        help="Optional path to dump the 46-entry JSON provenance map",
    )
    args = parser.parse_args()

    raw_dir: Path = args.raw_dir
    if not (raw_dir / "raw_amb").exists():
        raise SystemExit(f"ERROR: raw audio directory not found: {raw_dir}")

    provenance: Dict[str, dict] = {}
    build_ambience(raw_dir, provenance)
    build_music_jingle(raw_dir, provenance)
    build_sfx(raw_dir, provenance)

    assert len(provenance) == 46, f"Expected 46 upgraded files, got {len(provenance)}"
    if args.meta_out:
        args.meta_out.parent.mkdir(parents=True, exist_ok=True)
        args.meta_out.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    if args.update_sources:
        update_sources_md(provenance)

    print(f"\nDone: built {len(provenance)} real-recording audio assets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
