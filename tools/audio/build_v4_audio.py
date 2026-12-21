"""Build all 45 new V4 audio assets for Fresh Aisle without touching any existing .ogg files.

Outputs:
  Task A — 12 adaptive music tracks (stereo, 44.1 kHz, Vorbis q5, -16.0 LUFS ± 0.5, TP <= -1.0 dBFS):
    assets/audio/music/music_{morning,midday,evening}_0{1..4}.ogg
  Task B — 20 surface footsteps (mono, 44.1 kHz, Vorbis q6, peak -3.0 ± 0.5 dBFS):
    assets/audio/sfx/footstep_{wood,asphalt,wet,carpet}_{1..5}.ogg
  Task C — 13 UI polish & V4 tool/feedback SFX (mono, 44.1 kHz, Vorbis q6, peak -3.0 ± 0.5 dBFS):
    assets/audio/sfx/{ui_confirm,ui_tab,ui_toggle_on,ui_toggle_off,ui_slider_tick,
                      ui_photo_shutter,deco_apply,stock_snap,loyalty_scan,
                      online_order_chime,pallet_jack_pump,trolley_roll_loop,
                      pallet_jack_roll_loop}.ogg

Usage:
  1. Download MP3s (requires network):
       python3 tools/audio/build_v4_audio.py --download
  2. Run DSP / mastering / synthesis (fully offline / sandboxed):
       python3 tools/audio/build_v4_audio.py --all-dsp
     (or individually: --music, --footsteps, --sfx)
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from audio_utils import (  # noqa: E402
    FFMPEG_EXE,
    SR,
    add_room_reverb,
    biquad_peak,
    butter_filter,
    db_to_lin,
    fade_edges,
    lin_to_db,
    make_brown_noise,
    make_pink_noise,
    make_seamless_loop,
    measure_lufs_file,
    normalize_lufs,
    normalize_peak,
    probe_audio,
    read_audio,
    remove_dc,
    soft_limit,
    to_stereo,
    trim_silence,
    write_ogg,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
MUSIC_DIR = REPO_ROOT / "assets" / "audio" / "music"
SFX_DIR = REPO_ROOT / "assets" / "audio" / "sfx"
TMP_MUSIC_DIR = Path("/tmp/fa_v4_music")
DOWNLOAD_META_PATH = TMP_MUSIC_DIR / "download_meta.json"
STATS_OUT_PATH = Path("/tmp/fa_v4_stats.json")

INCOMPETECH_BASE = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/"

MUSIC_PLAN: List[Tuple[str, str, str]] = [
    # (manifest_key, mood, preferred_title)
    ("music_morning_01", "morning", "Carefree"),
    ("music_morning_02", "morning", "Easy Lemon"),
    ("music_morning_03", "morning", "Wholesome"),
    ("music_morning_04", "morning", "Airport Lounge"),
    ("music_midday_01", "midday", "George Street Shuffle"),
    ("music_midday_02", "midday", "Bossa Antigua"),
    ("music_midday_03", "midday", "Apero Hour"),
    ("music_midday_04", "midday", "Jazz Brunch"),
    ("music_evening_01", "evening", "Backbay Lounge"),
    ("music_evening_02", "evening", "Casa Bossa Nova"),
    ("music_evening_03", "evening", "Acid Trumpet"),
    ("music_evening_04", "evening", "Night on the Docks - Sax"),
]

BACKUP_TITLES: List[str] = [
    "Vibing Over Venus",
    "I Knew a Guy",
    "Dances and Dames",
    "Off to Osaka",
    "Study And Relax",
    "Local Forecast - Slower",
    "Just As Soon",
    "Sovereign",
    "Chill",
]


def _midi_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def _place(buf: np.ndarray, clip: np.ndarray, start_s: float, gain: float = 1.0) -> None:
    idx = int(round(start_s * SR))
    if idx >= buf.size:
        return
    src_start = 0
    if idx < 0:
        src_start = -idx
        idx = 0
    count = min(buf.size - idx, clip.size - src_start)
    if count > 0:
        buf[idx : idx + count] += clip[src_start : src_start + count] * gain


def _assert_not_existing_v3_or_earlier(path: Path) -> None:
    """Safety guard: only allow writing the 45 designated V4 asset filenames."""
    allowed_music = {f"{k}.ogg" for k, _, _ in MUSIC_PLAN}
    allowed_sfx = set()
    for surf in ("wood", "asphalt", "wet", "carpet"):
        for i in range(1, 6):
            allowed_sfx.add(f"footstep_{surf}_{i}.ogg")
    allowed_sfx.update(
        {
            "ui_confirm.ogg",
            "ui_tab.ogg",
            "ui_toggle_on.ogg",
            "ui_toggle_off.ogg",
            "ui_slider_tick.ogg",
            "ui_photo_shutter.ogg",
            "deco_apply.ogg",
            "stock_snap.ogg",
            "loyalty_scan.ogg",
            "online_order_chime.ogg",
            "pallet_jack_pump.ogg",
            "trolley_roll_loop.ogg",
            "pallet_jack_roll_loop.ogg",
        }
    )
    if path.parent == MUSIC_DIR and path.name in allowed_music:
        return
    if path.parent == SFX_DIR and path.name in allowed_sfx:
        return
    raise RuntimeError(f"Refusing to write non-V4 path: {path}")


def _measure_lufs_and_tp(path: Path) -> Tuple[float, float]:
    proc = subprocess.run(
        [
            FFMPEG_EXE,
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    lufs_matches = re.findall(r"I:\s*([-\d.]+)\s*LUFS", proc.stderr)
    tp_matches = re.findall(r"Peak:\s*([-\d.]+)\s*dBFS", proc.stderr)
    lufs = float(lufs_matches[-1]) if lufs_matches else float("-inf")
    if tp_matches:
        tp_db = float(tp_matches[-1])
    else:
        y = read_audio(path, target_sr=SR, always_2d=False)
        tp_db = lin_to_db(float(np.max(np.abs(y))))
    return lufs, tp_db


def _measure_lufs_and_tp_buf(y: np.ndarray, sr: int = SR) -> Tuple[float, float]:
    buf = np.ascontiguousarray(np.clip(y, -0.9999, 0.9999), dtype=np.float32)
    channels = 1 if buf.ndim == 1 else buf.shape[1]
    proc = subprocess.run(
        [
            FFMPEG_EXE,
            "-hide_banner",
            "-nostats",
            "-f",
            "f32le",
            "-ar",
            str(sr),
            "-ac",
            str(channels),
            "-i",
            "pipe:0",
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        input=buf.tobytes(),
        capture_output=True,
    )
    text = proc.stderr.decode("utf-8", errors="replace")
    lufs_matches = re.findall(r"I:\s*([-\d.]+)\s*LUFS", text)
    tp_matches = re.findall(r"Peak:\s*([-\d.]+)\s*dBFS", text)
    lufs = float(lufs_matches[-1]) if lufs_matches else float("-inf")
    tp_db = float(tp_matches[-1]) if tp_matches else lin_to_db(float(np.max(np.abs(y))))
    return lufs, tp_db


def _download_single(title: str, dest: Path) -> Tuple[bool, str, int, str]:
    encoded = urllib.parse.quote(f"{title}.mp3")
    url = INCOMPETECH_BASE + encoded
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (FreshAisle Audio Pipeline)",
            "Accept": "audio/mpeg,*/*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                return False, url, status, f"HTTP {status}"
            data = resp.read()
            if len(data) < 200_000:
                return False, url, status, f"Suspiciously small payload ({len(data)} B)"
            # Verify MP3 header (ID3 or MPEG frame sync)
            if not (data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0)):
                return False, url, status, "Response does not look like an MP3"
            dest.write_bytes(data)
            return True, url, status, f"OK ({len(data)} B)"
    except urllib.error.HTTPError as e:
        return False, url, e.code, f"HTTPError {e.code}"
    except Exception as e:  # noqa: BLE001
        return False, url, 0, str(e)


def download_music() -> int:
    TMP_MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    used_titles = set()
    backup_idx = 0
    results: Dict[str, dict] = {}
    failures: List[str] = []

    print(f"Downloading 12 CC-BY 4.0 tracks to {TMP_MUSIC_DIR} ...")
    for key, mood, title in MUSIC_PLAN:
        dest = TMP_MUSIC_DIR / f"{key}.mp3"
        candidates = [title]
        # Only pull backups lazily if primary fails
        chosen_title = ""
        chosen_url = ""
        substituted = False

        ok, url, status, msg = _download_single(title, dest)
        print(f"  [{key}] try '{title}' -> {msg} ({url})")
        if ok:
            chosen_title = title
            chosen_url = url
            used_titles.add(title)
        else:
            while backup_idx < len(BACKUP_TITLES):
                bt = BACKUP_TITLES[backup_idx]
                backup_idx += 1
                if bt in used_titles:
                    continue
                ok2, url2, status2, msg2 = _download_single(bt, dest)
                print(f"  [{key}] backup '{bt}' -> {msg2} ({url2})")
                if ok2:
                    chosen_title = bt
                    chosen_url = url2
                    substituted = True
                    used_titles.add(bt)
                    break

        if not chosen_title:
            failures.append(key)
        else:
            results[key] = {
                "key": key,
                "mood": mood,
                "title": chosen_title,
                "original_title": title,
                "substituted": substituted,
                "source_url": chosen_url,
                "mp3_path": str(dest),
                "mp3_bytes": dest.stat().st_size,
            }

    DOWNLOAD_META_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {DOWNLOAD_META_PATH} ({len(results)}/12 tracks downloaded).")
    if failures:
        print(f"FAILED TRACKS: {failures}", file=sys.stderr)
        return 1
    return 0


def _trim_music(y: np.ndarray, sr: int = SR) -> np.ndarray:
    """Trim leading/trailing dead silence while preserving musical tails (<= 180 ms pad)."""
    mag = np.max(np.abs(y), axis=1)
    peak = float(np.max(mag)) if mag.size else 0.0
    if peak < 1e-8:
        return y
    thresh = peak * db_to_lin(-55.0)
    idx = np.flatnonzero(mag > thresh)
    if idx.size == 0:
        return y
    start = max(0, int(idx[0]) - int(sr * 0.035))
    end = min(y.shape[0], int(idx[-1]) + int(sr * 0.140))
    out = y[start:end].copy()
    # Gentle fade-in (25 ms) and musical tail fade-out (160 ms)
    out = fade_edges(out, fade_in_ms=25.0, fade_out_ms=160.0, sr=sr)
    return out


def master_music() -> List[dict]:
    if not DOWNLOAD_META_PATH.exists():
        raise FileNotFoundError(f"Missing {DOWNLOAD_META_PATH}; run --download first.")
    dl_meta = json.loads(DOWNLOAD_META_PATH.read_text(encoding="utf-8"))
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    records: List[dict] = []

    print("Mastering 12 V4 music tracks...", flush=True)
    print(f"{'Key':<20} {'Title':<26} {'Dur(s)':>7} {'LUFS':>7} {'TP(dB)':>7} {'Q':>4} {'Bytes':>10}", flush=True)
    print("-" * 88, flush=True)
    for key, mood, _ in MUSIC_PLAN:
        info = dl_meta[key]
        mp3_path = Path(info["mp3_path"])
        out_path = MUSIC_DIR / f"{key}.ogg"
        _assert_not_existing_v3_or_earlier(out_path)

        y = read_audio(mp3_path, target_sr=SR, always_2d=True)
        y = to_stereo(y)
        y = remove_dc(y, sr=SR, cutoff=20.0)
        y = _trim_music(y, sr=SR)
        dur_s = y.shape[0] / float(SR)

        # Single fast LUFS + TP pass on trimmed buffer
        raw_lufs, _ = _measure_lufs_and_tp_buf(y, sr=SR)
        gain_db = -16.0 - raw_lufs if np.isfinite(raw_lufs) and raw_lufs > -70.0 else 0.0
        ceil_db = -1.9  # leaves headroom for Vorbis inter-sample peak overshoot (<= -1.0 dBFS)
        y = soft_limit(y * db_to_lin(gain_db), ceiling_db=ceil_db)
        y -= np.mean(y, axis=0, keepdims=True)
        y = fade_edges(y, fade_in_ms=20.0, fade_out_ms=140.0, sr=SR)

        q = 5.0 if dur_s <= 200.0 else 4.0
        write_ogg(y, out_path, sr=SR, quality=q, mono=False)

        if q > 4.0 and out_path.stat().st_size > 4_300_000:
            q = 4.0
            write_ogg(y, out_path, sr=SR, quality=q, mono=False)

        # Closed-loop verify LUFS & true peak on encoded OGG (single ffmpeg pass)
        lufs, tp_db = _measure_lufs_and_tp(out_path)
        for _ in range(3):
            if -16.45 <= lufs <= -15.55 and tp_db <= -1.0:
                break
            if tp_db > -1.0:
                ceil_db -= (tp_db + 1.25)
            adj_db = -16.0 - lufs if abs(lufs - (-16.0)) > 0.25 else 0.0
            y = soft_limit(y * db_to_lin(adj_db), ceiling_db=ceil_db)
            write_ogg(y, out_path, sr=SR, quality=q, mono=False)
            lufs, tp_db = _measure_lufs_and_tp(out_path)

        meta = probe_audio(out_path)
        rec = {
            "key": key,
            "path": f"assets/audio/music/{key}.ogg",
            "category": "music",
            "mood": mood,
            "title": info["title"],
            "original_title": info["original_title"],
            "substituted": info["substituted"],
            "source_url": info["source_url"],
            "duration_s": round(float(meta["duration_s"]), 3),
            "lufs": round(float(lufs), 2),
            "true_peak_db": round(float(tp_db), 2),
            "loop": False,
            "size_bytes": int(meta["size_bytes"]),
            "quality": q,
            "volume_db": -10.0,
        }
        records.append(rec)
        print(
            f"{key:<20} {info['title'][:25]:<26} {rec['duration_s']:>7.2f} "
            f"{rec['lufs']:>7.2f} {rec['true_peak_db']:>7.2f} {q:>4.1f} {rec['size_bytes']:>10d}",
            flush=True,
        )
    return records


def _finalize_sfx(
    y: np.ndarray,
    filename: str,
    target_dbfs: float = -3.0,
    trim_silence_flag: bool = True,
    trim_thresh_db: float = -50.0,
    pad_start_ms: float = 2.0,
    pad_end_ms: float = 16.0,
    fade_in_ms: float = 1.5,
    fade_out_ms: float = 16.0,
    dc_cutoff_hz: float = 22.0,
    category: str = "sfx",
    surface: str | None = None,
    loop: bool = False,
    volume_db: float = -6.0,
) -> dict:
    out_path = SFX_DIR / filename
    _assert_not_existing_v3_or_earlier(out_path)

    sig = np.asarray(y, dtype=np.float64)
    if not loop:
        sig = remove_dc(sig, sr=SR, cutoff=dc_cutoff_hz)
        if trim_silence_flag:
            sig = trim_silence(
                sig,
                thresh_db=trim_thresh_db,
                pad_start_ms=pad_start_ms,
                pad_end_ms=pad_end_ms,
                fade_in_ms=fade_in_ms,
                fade_out_ms=fade_out_ms,
                sr=SR,
            )
        sig -= float(np.mean(sig))
        sig = fade_edges(sig, fade_in_ms=fade_in_ms, fade_out_ms=fade_out_ms, sr=SR)
    else:
        sig -= float(np.mean(sig))

    sig = normalize_peak(sig, target_dbfs)
    write_ogg(sig, out_path, sr=SR, quality=6.0, mono=True)

    # Closed-loop peak calibration on decoded Vorbis output (-3.0 ± 0.25 dBFS)
    for _ in range(3):
        decoded = read_audio(out_path, target_sr=SR, always_2d=False)
        peak_db = lin_to_db(float(np.max(np.abs(decoded))))
        if abs(peak_db - target_dbfs) <= 0.22:
            break
        corr_db = target_dbfs - peak_db
        sig = np.clip(sig * db_to_lin(corr_db), -0.999, 0.999)
        write_ogg(sig, out_path, sr=SR, quality=6.0, mono=True)

    meta = probe_audio(out_path)
    key = filename[:-4]
    return {
        "key": key,
        "path": f"assets/audio/sfx/{filename}",
        "category": category,
        "surface": surface,
        "duration_s": round(float(meta["duration_s"]), 3),
        "peak_dbfs": round(float(peak_db), 2),
        "loop": loop,
        "size_bytes": int(meta["size_bytes"]),
        "volume_db": volume_db,
    }


# ---------------------------------------------------------------------------
# Task B — 20 Surface Footsteps (5 organic variations each)
# ---------------------------------------------------------------------------

def _make_wood_step(idx: int) -> dict:
    rng = np.random.default_rng(7100 + idx * 37)
    dur = float(rng.uniform(0.25, 0.31))
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    # Heel strike: hollow wooden plank resonance (180-350 Hz + upper knock)
    hl = int(0.18 * SR)
    th = np.arange(hl, dtype=np.float64) / SR
    p_scale = float(rng.uniform(0.92, 1.09))
    f1 = float(rng.uniform(182.0, 228.0)) * p_scale
    f2 = float(rng.uniform(295.0, 358.0)) * p_scale
    f3 = float(rng.uniform(510.0, 680.0)) * p_scale
    body = (
        0.95 * np.sin(2.0 * np.pi * f1 * th) * np.exp(-th / rng.uniform(0.036, 0.052))
        + 0.62 * np.sin(2.0 * np.pi * f2 * th + rng.uniform(0, 1.0)) * np.exp(-th / rng.uniform(0.024, 0.036))
        + 0.34 * np.sin(2.0 * np.pi * f3 * th) * np.exp(-th / 0.015)
    )
    sub_f = (98.0 * p_scale) * np.exp(-th / 0.018) + 46.0
    sub = 0.55 * np.sin(2.0 * np.pi * np.cumsum(sub_f) / SR) * np.exp(-th / 0.032)
    tap = butter_filter(rng.standard_normal(hl), (650.0, 2400.0), btype="band", order=3)
    tap *= np.exp(-th / rng.uniform(0.0055, 0.009)) * 0.68
    _place(out, body + sub + tap, 0.004, gain=1.0)

    # Soft heel-to-toe wooden plank slap
    toe_t = float(rng.uniform(0.044, 0.072))
    tl = int(0.11 * SR)
    tt = np.arange(tl, dtype=np.float64) / SR
    toe_body = (
        0.52 * np.sin(2.0 * np.pi * (f2 * 1.18) * tt) * np.exp(-tt / 0.020)
        + 0.28 * np.sin(2.0 * np.pi * (f3 * 1.24) * tt) * np.exp(-tt / 0.011)
    )
    toe_tap = butter_filter(rng.standard_normal(tl), (820.0, 3100.0), btype="band", order=2)
    toe_tap *= np.exp(-tt / 0.0065) * 0.42
    _place(out, toe_body + toe_tap, toe_t, gain=float(rng.uniform(0.42, 0.62)))

    # Very subtle plank creak micro-grain on 2 of 5 steps
    if idx in (2, 4):
        cl = int(0.055 * SR)
        tc = np.arange(cl, dtype=np.float64) / SR
        cf = rng.uniform(620.0, 880.0) * (1.0 + 0.12 * np.sin(2.0 * np.pi * 24.0 * tc))
        creak = np.sin(2.0 * np.pi * np.cumsum(cf) / SR) * np.exp(-((tc - 0.026) / 0.012) ** 2)
        _place(out, creak, toe_t + 0.018, gain=0.055)

    out = biquad_peak(out, 240.0 * p_scale, q=1.4, gain_db=2.2)
    out = add_room_reverb(out, sr=SR, rt60=0.19, wet=0.085, predelay_ms=4.0, damping_hz=3200.0, seed=7100 + idx)[:n]
    return _finalize_sfx(
        out,
        f"footstep_wood_{idx}.ogg",
        fade_in_ms=1.2,
        fade_out_ms=20.0,
        category="sfx",
        surface="wood",
        volume_db=-10.0,
    )


def _make_asphalt_step(idx: int) -> dict:
    rng = np.random.default_rng(7200 + idx * 41)
    dur = float(rng.uniform(0.22, 0.29))
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    # Firm heel impact on gritty pavement
    hl = int(0.11 * SR)
    th = np.arange(hl, dtype=np.float64) / SR
    f_heel = float(rng.uniform(96.0, 128.0)) * np.exp(-th / 0.016) + rng.uniform(44.0, 56.0)
    thud = 0.85 * np.sin(2.0 * np.pi * np.cumsum(f_heel) / SR) * np.exp(-th / 0.026)
    stone_body = butter_filter(make_pink_noise(hl, rng), (210.0, 880.0), btype="band", order=3)
    stone_body *= np.exp(-th / 0.019) * 0.72
    _place(out, thud + stone_body, 0.003, gain=0.95)

    # Fine gravel & asphalt grit micro-impulses (heel + toe scuff)
    toe_t = float(rng.uniform(0.052, 0.082))
    grit = np.zeros(n, dtype=np.float64)
    # Cluster of tiny pebbles crunching
    n_pebbles = int(rng.integers(14, 24))
    for k in range(n_pebbles):
        if k < n_pebbles // 2:
            t0 = float(rng.uniform(0.004, 0.055))
            amp = float(rng.uniform(0.16, 0.44))
        else:
            t0 = float(rng.uniform(toe_t - 0.012, toe_t + 0.085))
            amp = float(rng.uniform(0.10, 0.34))
        gl = int(SR * rng.uniform(0.004, 0.013))
        tg = np.arange(gl, dtype=np.float64) / SR
        p = rng.standard_normal(gl) * np.exp(-tg / rng.uniform(0.0014, 0.004))
        _place(grit, p, t0, gain=amp)

    grit = butter_filter(grit, (1650.0, 7200.0), btype="band", order=3)
    out += grit * 0.82

    # Soft rubber toe scuff tail
    sc_len = int(0.10 * SR)
    ts = np.arange(sc_len, dtype=np.float64) / SR
    scuff_env = np.sin(np.pi * np.clip(ts / 0.095, 0.0, 1.0)) ** 1.15
    scuff = butter_filter(make_pink_noise(sc_len, rng), (950.0, 4400.0), btype="band", order=2) * scuff_env
    _place(out, scuff, toe_t, gain=float(rng.uniform(0.30, 0.48)))

    out = biquad_peak(out, 3100.0, q=1.0, gain_db=2.0)
    out = add_room_reverb(out, sr=SR, rt60=0.12, wet=0.05, predelay_ms=2.5, damping_hz=4200.0, seed=7200 + idx)[:n]
    return _finalize_sfx(
        out,
        f"footstep_asphalt_{idx}.ogg",
        fade_in_ms=1.0,
        fade_out_ms=18.0,
        category="sfx",
        surface="asphalt",
        volume_db=-10.5,
    )


def _make_wet_step(idx: int) -> dict:
    rng = np.random.default_rng(7300 + idx * 43)
    dur = float(rng.uniform(0.28, 0.36))
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    # Soft damped rubber sole heel contact
    hl = int(0.10 * SR)
    th = np.arange(hl, dtype=np.float64) / SR
    f_heel = float(rng.uniform(86.0, 114.0)) * np.exp(-th / 0.018) + 42.0
    heel = 0.65 * np.sin(2.0 * np.pi * np.cumsum(f_heel) / SR) * np.exp(-th / 0.025)
    _place(out, heel, 0.003, gain=0.85)

    # Rainy puddle splash spray + slosh
    sp_len = int(min(n - 100, 0.25 * SR))
    tp = np.arange(sp_len, dtype=np.float64) / SR
    slosh_env = np.clip(tp / 0.009, 0.0, 1.0) * np.exp(-tp / rng.uniform(0.058, 0.088))
    slosh = butter_filter(make_pink_noise(sp_len, rng), (340.0, 1300.0), btype="band", order=3) * slosh_env
    spray_env = np.clip(tp / 0.006, 0.0, 1.0) * np.exp(-tp / rng.uniform(0.048, 0.072))
    spray = butter_filter(rng.standard_normal(sp_len), (1500.0, 6200.0), btype="band", order=3) * spray_env
    _place(out, slosh * 0.72 + spray * 0.88, 0.005, gain=0.95)

    # Soft rubber sole squelch / lift-off suction (subtle pitch-modulated wet noise + bubbles)
    sq_t = float(rng.uniform(0.068, 0.112))
    sql = int(0.11 * SR)
    tsq = np.arange(sql, dtype=np.float64) / SR
    sq_env = np.sin(np.pi * np.clip(tsq / 0.105, 0.0, 1.0)) ** 1.3
    sq_noise = butter_filter(make_pink_noise(sql, rng), (520.0, 2600.0), btype="band", order=3)
    sq_mod = 0.65 + 0.35 * np.sin(2.0 * np.pi * rng.uniform(22.0, 38.0) * tsq)
    _place(out, sq_noise * sq_env * sq_mod, sq_t, gain=float(rng.uniform(0.38, 0.56)))

    # Micro water droplet blips
    for _ in range(int(rng.integers(5, 9))):
        d_start = float(rng.uniform(0.025, 0.185))
        d_freq = float(rng.uniform(820.0, 2350.0))
        dl = int(0.026 * SR)
        td = np.arange(dl, dtype=np.float64) / SR
        fd = d_freq * (1.0 + 0.60 * (td / 0.026))
        drop = np.sin(2.0 * np.pi * np.cumsum(fd) / SR) * np.exp(-td / 0.0075)
        _place(out, drop, d_start, gain=float(rng.uniform(0.07, 0.16)))

    out = add_room_reverb(out, sr=SR, rt60=0.16, wet=0.07, predelay_ms=3.0, damping_hz=4500.0, seed=7300 + idx)[:n]
    return _finalize_sfx(
        out,
        f"footstep_wet_{idx}.ogg",
        fade_in_ms=1.0,
        fade_out_ms=22.0,
        category="sfx",
        surface="wet",
        volume_db=-10.5,
    )


def _make_carpet_step(idx: int) -> dict:
    rng = np.random.default_rng(7400 + idx * 47)
    dur = float(rng.uniform(0.19, 0.25))
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    # Warm muffled low-mid mat thump
    hl = int(0.13 * SR)
    th = np.arange(hl, dtype=np.float64) / SR
    f_thump = float(rng.uniform(82.0, 108.0)) * np.exp(-th / 0.024) + rng.uniform(40.0, 52.0)
    thump = 1.05 * np.sin(2.0 * np.pi * np.cumsum(f_thump) / SR) * np.exp(-th / rng.uniform(0.030, 0.044))
    pad = butter_filter(make_pink_noise(hl, rng), (110.0, 520.0), btype="band", order=3)
    pad *= np.clip(th / 0.006, 0.0, 1.0) * np.exp(-th / rng.uniform(0.028, 0.042))
    _place(out, thump + pad * 0.85, 0.005, gain=1.0)

    # Soft brushed mat fibers (heel -> toe pad)
    toe_t = float(rng.uniform(0.046, 0.074))
    tl = int(0.10 * SR)
    tt = np.arange(tl, dtype=np.float64) / SR
    toe_env = np.sin(np.pi * np.clip(tt / 0.092, 0.0, 1.0)) ** 1.25
    fiber = butter_filter(make_pink_noise(tl, rng), (420.0, 1750.0), btype="band", order=3) * toe_env
    _place(out, fiber, toe_t, gain=float(rng.uniform(0.32, 0.48)))

    # Roll off highs strongly so it reads unmistakably plush & muffled
    out = butter_filter(out, float(rng.uniform(2150.0, 2650.0)), btype="low", order=3, zero_phase=True)
    out = add_room_reverb(out, sr=SR, rt60=0.09, wet=0.035, predelay_ms=2.0, damping_hz=1800.0, seed=7400 + idx)[:n]
    return _finalize_sfx(
        out,
        f"footstep_carpet_{idx}.ogg",
        fade_in_ms=2.0,
        fade_out_ms=22.0,
        category="sfx",
        surface="carpet",
        volume_db=-10.0,
    )


def build_footsteps() -> List[dict]:
    records: List[dict] = []
    print("\nSynthesizing 20 surface footsteps...")
    print(f"{'File':<28} {'Surface':<9} {'Dur(s)':>7} {'Peak(dB)':>9} {'Bytes':>8}")
    print("-" * 66)
    builders = [
        ("wood", _make_wood_step),
        ("asphalt", _make_asphalt_step),
        ("wet", _make_wet_step),
        ("carpet", _make_carpet_step),
    ]
    for surf, fn in builders:
        for i in range(1, 6):
            rec = fn(i)
            records.append(rec)
            print(f"{rec['key'] + '.ogg':<28} {surf:<9} {rec['duration_s']:>7.3f} {rec['peak_dbfs']:>9.2f} {rec['size_bytes']:>8d}")
    return records


# ---------------------------------------------------------------------------
# Task C — 13 UI Polish & V4 Tool/Feedback SFX (incl. 2 seamless loops)
# ---------------------------------------------------------------------------

def _marimba_bell(freq: float, dur_s: float, bright: float = 0.22) -> np.ndarray:
    m = max(16, int(SR * dur_s))
    t = np.arange(m, dtype=np.float64) / SR
    sig = (
        1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t / max(0.05, dur_s * 0.45))
        + 0.28 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t / max(0.03, dur_s * 0.24))
        + bright * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t / max(0.02, dur_s * 0.14))
        + (bright * 0.45) * np.sin(2.0 * np.pi * freq * 4.0 * t) * np.exp(-t / 0.022)
    )
    return fade_edges(sig, fade_in_ms=1.5, fade_out_ms=min(30.0, dur_s * 160.0))


def _glock_note(freq: float, dur_s: float, vel: float = 1.0) -> np.ndarray:
    m = max(16, int(SR * dur_s))
    t = np.arange(m, dtype=np.float64) / SR
    sig = (
        1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t / max(0.08, dur_s * 0.48))
        + 0.26 * np.sin(2.0 * np.pi * freq * 2.756 * t) * np.exp(-t / max(0.03, dur_s * 0.14))
        + 0.10 * np.sin(2.0 * np.pi * freq * 5.404 * t) * np.exp(-t / 0.036)
    ) * vel
    return fade_edges(sig, fade_in_ms=1.2, fade_out_ms=min(36.0, dur_s * 160.0))


def build_ui_confirm() -> dict:
    dur = 0.22
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)
    # Tiny crisp tactile onset click
    cl = int(0.012 * SR)
    tc = np.arange(cl, dtype=np.float64) / SR
    click = np.sin(2.0 * np.pi * 1650.0 * tc) * np.exp(-tc / 0.0028)
    _place(out, click, 0.001, gain=0.18)
    # Warm positive double chime G5 -> C6
    _place(out, _marimba_bell(_midi_hz(79), 0.13, bright=0.18), 0.002, gain=0.80)
    _place(out, _marimba_bell(_midi_hz(84), 0.18, bright=0.26), 0.068, gain=1.00)
    out = butter_filter(out, 6400.0, btype="low", order=2, zero_phase=True)
    return _finalize_sfx(out, "ui_confirm.ogg", fade_in_ms=1.0, fade_out_ms=18.0, volume_db=-6.5)


def build_ui_tab() -> dict:
    dur = 0.09
    n = int(SR * dur)
    rng = np.random.default_rng(8102)
    t = np.arange(n, dtype=np.float64) / SR
    # Subtle glass/paper tab flick
    glass = (
        0.70 * np.sin(2.0 * np.pi * 1880.0 * t) * np.exp(-t / 0.018)
        + 0.35 * np.sin(2.0 * np.pi * 2920.0 * t) * np.exp(-t / 0.010)
    )
    paper = butter_filter(rng.standard_normal(n), (2200.0, 6200.0), btype="band", order=3)
    paper *= np.exp(-((t - 0.008) / 0.007) ** 2) * 0.55
    out = glass * 0.65 + paper * 0.70
    return _finalize_sfx(out, "ui_tab.ogg", fade_in_ms=0.8, fade_out_ms=12.0, volume_db=-9.5)


def build_ui_toggle_on() -> dict:
    dur = 0.12
    n = int(SR * dur)
    rng = np.random.default_rng(8103)
    t = np.arange(n, dtype=np.float64) / SR
    f = 520.0 + 580.0 * (1.0 - np.exp(-t / 0.028))
    pop = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.036)
    click = butter_filter(rng.standard_normal(n), (1800.0, 5200.0), btype="band", order=3)
    click *= np.exp(-((t - 0.005) / 0.0028) ** 2) * 0.55
    glint = 0.25 * np.sin(2.0 * np.pi * 1568.0 * t) * np.exp(-t / 0.028)
    out = pop * 0.85 + click + glint
    return _finalize_sfx(out, "ui_toggle_on.ogg", fade_in_ms=0.8, fade_out_ms=14.0, volume_db=-8.0)


def build_ui_toggle_off() -> dict:
    dur = 0.12
    n = int(SR * dur)
    rng = np.random.default_rng(8104)
    t = np.arange(n, dtype=np.float64) / SR
    f = 860.0 - 460.0 * (1.0 - np.exp(-t / 0.032))
    pop = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.032)
    click = butter_filter(rng.standard_normal(n), (1100.0, 3400.0), btype="band", order=3)
    click *= np.exp(-((t - 0.005) / 0.0032) ** 2) * 0.45
    out = pop * 0.88 + click
    out = butter_filter(out, 3600.0, btype="low", order=2, zero_phase=True)
    return _finalize_sfx(out, "ui_toggle_off.ogg", fade_in_ms=0.8, fade_out_ms=14.0, volume_db=-8.5)


def build_ui_slider_tick() -> dict:
    dur = 0.042
    n = int(SR * dur)
    rng = np.random.default_rng(8105)
    t = np.arange(n, dtype=np.float64) / SR
    wood = (
        0.85 * np.sin(2.0 * np.pi * 980.0 * t) * np.exp(-t / 0.0065)
        + 0.42 * np.sin(2.0 * np.pi * 2040.0 * t) * np.exp(-t / 0.0035)
    )
    tap = butter_filter(rng.standard_normal(n), (1400.0, 4600.0), btype="band", order=2)
    tap *= np.exp(-t / 0.0022) * 0.35
    out = wood + tap
    return _finalize_sfx(
        out,
        "ui_slider_tick.ogg",
        trim_silence_flag=False,
        fade_in_ms=0.5,
        fade_out_ms=8.0,
        volume_db=-12.0,
    )


def build_ui_photo_shutter() -> dict:
    dur = 0.22
    n = int(SR * dur)
    rng = np.random.default_rng(8106)
    out = np.zeros(n, dtype=np.float64)

    def shutter_click(length_s: float, f_lo: float, f_hi: float, body_hz: float, decay_s: float) -> np.ndarray:
        m = int(SR * length_s)
        t = np.arange(m, dtype=np.float64) / SR
        nz = butter_filter(rng.standard_normal(m), (f_lo, f_hi), btype="band", order=3)
        nz *= np.exp(-t / decay_s)
        metal = (
            0.48 * np.sin(2.0 * np.pi * body_hz * t) * np.exp(-t / (decay_s * 1.4))
            + 0.22 * np.sin(2.0 * np.pi * (body_hz * 2.15) * t) * np.exp(-t / (decay_s * 0.8))
        )
        return nz * 0.90 + metal

    # Curtain release + mirror snap
    _place(out, shutter_click(0.055, 1600.0, 7400.0, 1450.0, 0.0065), 0.004, gain=0.95)
    # Curtain close (slightly fuller, lower)
    _place(out, shutter_click(0.075, 950.0, 5600.0, 920.0, 0.0095), 0.068, gain=1.00)
    # Soft damped chassis stop thump
    tl = int(0.055 * SR)
    tt = np.arange(tl, dtype=np.float64) / SR
    thump = np.sin(2.0 * np.pi * 195.0 * tt) * np.exp(-tt / 0.011)
    _place(out, thump, 0.070, gain=0.35)

    out = add_room_reverb(out, sr=SR, rt60=0.14, wet=0.06, predelay_ms=2.0, damping_hz=4800.0, seed=8106)[:n]
    return _finalize_sfx(out, "ui_photo_shutter.ogg", fade_in_ms=0.8, fade_out_ms=16.0, volume_db=-6.0)


def build_deco_apply() -> dict:
    dur = 0.44
    n = int(SR * dur)
    rng = np.random.default_rng(8107)
    out = np.zeros(n, dtype=np.float64)

    # Soft paint-roller brush sweep / whoosh
    wl = int(0.16 * SR)
    tw = np.arange(wl, dtype=np.float64) / SR
    w_env = np.sin(np.pi * np.clip(tw / 0.155, 0.0, 1.0)) ** 1.1
    whoosh = butter_filter(make_pink_noise(wl, rng), (620.0, 3200.0), btype="band", order=3) * w_env
    _place(out, whoosh, 0.004, gain=0.52)

    # Crisp tactile pop when decor snaps in
    pl = int(0.09 * SR)
    tp = np.arange(pl, dtype=np.float64) / SR
    f_pop = 260.0 + 380.0 * (1.0 - np.exp(-tp / 0.018))
    pop = np.sin(2.0 * np.pi * np.cumsum(f_pop) / SR) * np.exp(-tp / 0.024)
    _place(out, pop, 0.075, gain=0.68)

    # Pleasant ascending sparkle triad E5-G#5-B5-E6
    for st, midi, d, g in [
        (0.090, 76, 0.24, 0.42),  # E5
        (0.135, 80, 0.24, 0.44),  # G#5
        (0.180, 83, 0.24, 0.48),  # B5
        (0.225, 88, 0.21, 0.56),  # E6
    ]:
        _place(out, _glock_note(_midi_hz(midi), d, vel=1.0), st, gain=g)
        _place(out, _marimba_bell(_midi_hz(midi - 12), d, bright=0.14), st, gain=g * 0.42)

    out = add_room_reverb(out, sr=SR, rt60=0.28, wet=0.12, predelay_ms=5.0, damping_hz=5200.0, seed=8107)[:n]
    return _finalize_sfx(out, "deco_apply.ogg", fade_in_ms=1.5, fade_out_ms=26.0, volume_db=-6.0)


def build_stock_snap() -> dict:
    dur = 0.17
    n = int(SR * dur)
    rng = np.random.default_rng(8108)
    out = np.zeros(n, dtype=np.float64)

    # Snappy shelf placement thock
    t = np.arange(n, dtype=np.float64) / SR
    f_body = 240.0 * np.exp(-t / 0.014) + 115.0
    thock = (
        0.92 * np.sin(2.0 * np.pi * np.cumsum(f_body) / SR) * np.exp(-t / 0.022)
        + 0.45 * np.sin(2.0 * np.pi * 430.0 * t) * np.exp(-t / 0.014)
    )
    snap = butter_filter(rng.standard_normal(n), (1100.0, 4400.0), btype="band", order=3)
    snap *= np.exp(-t / 0.005) * 0.65
    # Subtle crisp positive chime accent
    accent = (
        0.34 * np.sin(2.0 * np.pi * _midi_hz(84) * t) * np.exp(-t / 0.055)  # C6
        + 0.18 * np.sin(2.0 * np.pi * _midi_hz(91) * t) * np.exp(-t / 0.045)  # G6
    )
    out = thock * 0.85 + snap + accent
    out = butter_filter(out, 6600.0, btype="low", order=2, zero_phase=True)
    return _finalize_sfx(out, "stock_snap.ogg", fade_in_ms=0.8, fade_out_ms=16.0, volume_db=-6.5)


def build_loyalty_scan() -> dict:
    dur = 0.31
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    # Friendly 2-note retail loyalty chime: F5 -> C6 with warm sparkle
    n1 = _marimba_bell(_midi_hz(77), 0.14, bright=0.22) * 0.72 + _glock_note(_midi_hz(89), 0.14, 0.30)
    n2 = _marimba_bell(_midi_hz(84), 0.21, bright=0.28) * 0.88 + _glock_note(_midi_hz(96), 0.21, 0.38)
    _place(out, n1, 0.004, gain=0.85)
    _place(out, n2, 0.092, gain=1.00)

    out = add_room_reverb(out, sr=SR, rt60=0.24, wet=0.10, predelay_ms=4.0, damping_hz=5600.0, seed=8109)[:n]
    out = butter_filter(out, 7000.0, btype="low", order=2, zero_phase=True)
    return _finalize_sfx(out, "loyalty_scan.ogg", fade_in_ms=1.0, fade_out_ms=22.0, volume_db=-5.5)


def build_online_order_chime() -> dict:
    dur = 0.86
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    # Distinct pleasant 3-note doorbell / order chime: E5 -> G5 -> C6
    notes = [
        (0.005, 76, 0.50, 0.65, 0.42),  # E5
        (0.165, 79, 0.50, 0.72, 0.46),  # G5
        (0.325, 84, 0.53, 0.88, 0.58),  # C6
    ]
    for st, midi, d, g_gl, g_mb in notes:
        hz = _midi_hz(midi)
        _place(out, _glock_note(hz, d, vel=1.0), st, gain=g_gl)
        _place(out, _marimba_bell(hz * 0.5, d, bright=0.14), st, gain=g_mb)

    # Subtle airy octave shimmer on final note
    _place(out, _glock_note(_midi_hz(96), 0.48, vel=0.65), 0.34, gain=0.18)

    out = add_room_reverb(out, sr=SR, rt60=0.40, wet=0.16, predelay_ms=7.0, damping_hz=5200.0, seed=8110)[:n]
    out = butter_filter(out, 7200.0, btype="low", order=2, zero_phase=True)
    return _finalize_sfx(
        out,
        "online_order_chime.ogg",
        trim_thresh_db=-46.0,
        fade_in_ms=1.5,
        fade_out_ms=42.0,
        volume_db=-5.0,
    )


def build_pallet_jack_pump() -> dict:
    dur = 0.56
    n = int(SR * dur)
    rng = np.random.default_rng(8111)
    out = np.zeros(n, dtype=np.float64)

    # A. Hydraulic fluid pressure whoosh + low piston strain (0.02 - 0.36 s)
    hl = int(0.35 * SR)
    th = np.arange(hl, dtype=np.float64) / SR
    h_env = np.sin(np.pi * np.clip(th / 0.34, 0.0, 1.0)) ** 0.85
    hiss = butter_filter(make_pink_noise(hl, rng), (480.0, 2200.0), btype="band", order=3) * h_env * 0.72
    f_pist = 86.0 + 48.0 * (th / 0.34)
    piston = (
        0.55 * np.sin(2.0 * np.pi * np.cumsum(f_pist) / SR)
        + 0.25 * np.sin(2.0 * np.pi * 2.0 * np.cumsum(f_pist) / SR)
    ) * h_env * 0.48
    _place(out, hiss + piston, 0.020, gain=0.90)

    # B. Steel handle ratchet clicks (initial engage + top clack + return pawl)
    def ratchet_click(pitch_hz: float, gain_nz: float = 0.65) -> np.ndarray:
        ml = int(0.065 * SR)
        tm = np.arange(ml, dtype=np.float64) / SR
        ring = (
            0.70 * np.sin(2.0 * np.pi * pitch_hz * tm) * np.exp(-tm / 0.014)
            + 0.40 * np.sin(2.0 * np.pi * (pitch_hz * 1.83) * tm) * np.exp(-tm / 0.008)
            + 0.22 * np.sin(2.0 * np.pi * (pitch_hz * 3.12) * tm) * np.exp(-tm / 0.005)
        )
        nz = butter_filter(rng.standard_normal(ml), (1200.0, 5200.0), btype="band", order=3) * np.exp(-tm / 0.0045)
        return ring + nz * gain_nz

    _place(out, ratchet_click(680.0, 0.55), 0.006, gain=0.72)
    _place(out, ratchet_click(840.0, 0.72), 0.335, gain=0.95)
    _place(out, ratchet_click(590.0, 0.50), 0.405, gain=0.68)

    # Subtle steel pump body thump at top of stroke
    tl = int(0.11 * SR)
    tt = np.arange(tl, dtype=np.float64) / SR
    thump = np.sin(2.0 * np.pi * 124.0 * tt) * np.exp(-tt / 0.026)
    _place(out, thump, 0.335, gain=0.60)

    out = add_room_reverb(out, sr=SR, rt60=0.22, wet=0.09, predelay_ms=4.0, damping_hz=3600.0, seed=8111)[:n]
    return _finalize_sfx(out, "pallet_jack_pump.ogg", fade_in_ms=1.0, fade_out_ms=22.0, volume_db=-6.0)


def _periodic_band_noise(n: int, lo_hz: float, hi_hz: float, rng: np.random.Generator, slope: float = 0.5) -> np.ndarray:
    """Create strictly loop-periodic band-shaped noise via FFT so wraparound has zero discontinuity."""
    white = rng.standard_normal(n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    safe_f = np.maximum(freqs, 1.0)
    weight = 1.0 / (safe_f ** slope)
    # Smooth cosine-tapered bandpass
    lo_t = np.clip((freqs - lo_hz * 0.75) / max(1.0, lo_hz * 0.25), 0.0, 1.0)
    hi_t = np.clip((hi_hz * 1.25 - freqs) / max(1.0, hi_hz * 0.25), 0.0, 1.0)
    bp = (0.5 - 0.5 * np.cos(np.pi * lo_t)) * (0.5 - 0.5 * np.cos(np.pi * hi_t))
    weight *= bp
    weight[0] = 0.0
    out = np.fft.irfft(spec * weight, n=n)
    out /= np.std(out) + 1e-12
    return out


def _add_periodic_bump(buf: np.ndarray, pos_s: float, clip: np.ndarray, gain: float) -> None:
    """Add clip into circular buffer buf with wraparound so loops remain mathematically seamless."""
    n = buf.size
    start = int(round(pos_s * SR)) % n
    m = clip.size
    idx = (start + np.arange(m)) % n
    buf[idx] += clip * gain


def build_trolley_roll_loop() -> dict:
    dur = 7.2
    n = int(SR * dur)
    rng = np.random.default_rng(8112)
    t = np.arange(n, dtype=np.float64) / SR

    # Smooth rubber caster wheels on glossy store tile (mid-low hum + soft rubber hiss)
    rumble = _periodic_band_noise(n, 55.0, 210.0, rng, slope=0.9) * 0.52
    caster_mid = _periodic_band_noise(n, 220.0, 760.0, rng, slope=0.6) * 0.34
    tire_hiss = _periodic_band_noise(n, 900.0, 2800.0, rng, slope=0.5) * 0.14

    # Gentle exact-integer-cycle bearing wobble (18 & 25 cycles over 7.2 s)
    mod = 0.86 + 0.09 * np.sin(2.0 * np.pi * 18.0 * t / dur) + 0.05 * np.sin(2.0 * np.pi * 25.0 * t / dur)
    # Subtle tubular steel trolley frame hum (exact integer harmonics)
    frame = (
        0.10 * np.sin(2.0 * np.pi * 720.0 * t)
        + 0.06 * np.sin(2.0 * np.pi * 1152.0 * t)
    ) * (0.6 + 0.4 * _periodic_band_noise(n, 3.0, 12.0, rng, slope=0.0))
    frame *= 0.22

    # Regular soft tile-grout joint ticks (evenly spaced across 7.2 s -> 12 joints = every 0.6 s)
    joints = np.zeros(n, dtype=np.float64)
    n_joints = 12
    for j in range(n_joints):
        base_s = j * (dur / n_joints)
        # Front wheel then rear wheel soft rubber bump
        for offset_s, g, f0 in [(0.0, 0.30, 185.0), (0.145, 0.23, 215.0)]:
            ml = int(0.032 * SR)
            tm = np.arange(ml, dtype=np.float64) / SR
            bump = (
                0.70 * np.sin(2.0 * np.pi * (f0 + rng.uniform(-12, 12)) * tm) * np.exp(-tm / 0.009)
                + 0.30 * np.sin(2.0 * np.pi * (f0 * 2.7) * tm) * np.exp(-tm / 0.005)
            )
            _add_periodic_bump(joints, base_s + offset_s, fade_edges(bump, 0.5, 6.0), g)

    # Subtle steel shelf rattle shimmer locked to joints
    rattle_bed = _periodic_band_noise(n, 1600.0, 3900.0, rng, slope=0.4) * 0.075
    out = (rumble + caster_mid + tire_hiss) * mod + frame + joints + rattle_bed
    out = butter_filter(out, 4600.0, btype="low", order=2, zero_phase=False)
    # Re-fold seamlessly with cosine equal-power crossfade (1.2 s) so Vorbis seam stays ultra clean
    out = np.concatenate([out, out[: int(1.2 * SR)]])
    out = make_seamless_loop(out, crossfade_sec=1.2, sr=SR, optimize_seam=True)
    return _finalize_sfx(
        out,
        "trolley_roll_loop.ogg",
        trim_silence_flag=False,
        loop=True,
        volume_db=-10.5,
    )


def build_pallet_jack_roll_loop() -> dict:
    dur = 7.2
    n = int(SR * dur)
    rng = np.random.default_rng(8113)
    t = np.arange(n, dtype=np.float64) / SR

    # Heavier nylon load-wheel rumble + steel frame resonance on concrete/tile
    deep_rumble = _periodic_band_noise(n, 38.0, 155.0, rng, slope=1.05) * 0.66
    nylon_grit = _periodic_band_noise(n, 160.0, 620.0, rng, slope=0.55) * 0.44
    floor_scrape = _periodic_band_noise(n, 680.0, 2400.0, rng, slope=0.45) * 0.20

    # Slight heavier cyclic wheel thrum (exact integer cycles: 21 and 28 over 7.2 s)
    mod = 0.84 + 0.10 * np.sin(2.0 * np.pi * 21.0 * t / dur) + 0.06 * np.sin(2.0 * np.pi * 28.0 * t / dur)

    # Metallic steel fork / linkage resonance
    steel = (
        0.14 * np.sin(2.0 * np.pi * 215.0 * t)
        + 0.10 * np.sin(2.0 * np.pi * 390.0 * t)
        + 0.06 * np.sin(2.0 * np.pi * 870.0 * t)
    ) * (0.55 + 0.45 * _periodic_band_noise(n, 2.0, 10.0, rng, slope=0.0))
    steel *= 0.30

    # Heavier double tile/expansion-joint clacks (9 evenly spaced joints over 7.2 s)
    clacks = np.zeros(n, dtype=np.float64)
    n_joints = 9
    for j in range(n_joints):
        base_s = j * (dur / n_joints)
        for offset_s, g, f0 in [(0.0, 0.34, 125.0), (0.19, 0.26, 152.0)]:
            ml = int(0.044 * SR)
            tm = np.arange(ml, dtype=np.float64) / SR
            clack = (
                0.78 * np.sin(2.0 * np.pi * (f0 + rng.uniform(-8, 8)) * tm) * np.exp(-tm / 0.013)
                + 0.38 * np.sin(2.0 * np.pi * (f0 * 3.1) * tm) * np.exp(-tm / 0.007)
            )
            nz = butter_filter(rng.standard_normal(ml), (450.0, 2600.0), btype="band", order=2) * np.exp(-tm / 0.006)
            _add_periodic_bump(clacks, base_s + offset_s, fade_edges(clack + nz * 0.32, 0.5, 8.0), g)

    out = (deep_rumble + nylon_grit + floor_scrape) * mod + steel + clacks
    out = biquad_peak(out, 115.0, q=1.1, gain_db=2.0)
    out = butter_filter(out, 3600.0, btype="low", order=2, zero_phase=False)
    out = np.concatenate([out, out[: int(1.2 * SR)]])
    out = make_seamless_loop(out, crossfade_sec=1.2, sr=SR, optimize_seam=True)
    return _finalize_sfx(
        out,
        "pallet_jack_roll_loop.ogg",
        trim_silence_flag=False,
        loop=True,
        volume_db=-10.0,
    )


def build_ui_and_v4_sfx() -> List[dict]:
    builders = [
        build_ui_confirm,
        build_ui_tab,
        build_ui_toggle_on,
        build_ui_toggle_off,
        build_ui_slider_tick,
        build_ui_photo_shutter,
        build_deco_apply,
        build_stock_snap,
        build_loyalty_scan,
        build_online_order_chime,
        build_pallet_jack_pump,
        build_trolley_roll_loop,
        build_pallet_jack_roll_loop,
    ]
    records: List[dict] = []
    print("\nSynthesizing 13 UI polish & V4 SFX (incl. 2 seamless loops)...")
    print(f"{'File':<28} {'Loop':<6} {'Dur(s)':>7} {'Peak(dB)':>9} {'Bytes':>8}")
    print("-" * 64)
    for fn in builders:
        rec = fn()
        records.append(rec)
        print(
            f"{rec['key'] + '.ogg':<28} {str(rec['loop']):<6} "
            f"{rec['duration_s']:>7.3f} {rec['peak_dbfs']:>9.2f} {rec['size_bytes']:>8d}"
        )
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Fresh Aisle V4 audio assets")
    parser.add_argument("--download", action="store_true", help="Download 12 CC-BY 4.0 MP3s to /tmp/fa_v4_music/")
    parser.add_argument("--music", action="store_true", help="Master downloaded MP3s to OGG")
    parser.add_argument("--footsteps", action="store_true", help="Synthesize 20 surface footsteps")
    parser.add_argument("--sfx", action="store_true", help="Synthesize 13 UI & V4 SFX")
    parser.add_argument("--all-dsp", action="store_true", help="Run --music --footsteps --sfx")
    args = parser.parse_args()

    if args.download:
        return download_music()

    do_music = args.music or args.all_dsp
    do_footsteps = args.footsteps or args.all_dsp
    do_sfx = args.sfx or args.all_dsp
    if not (do_music or do_footsteps or do_sfx):
        parser.print_help()
        return 1

    all_records: List[dict] = []
    if do_music:
        all_records.extend(master_music())
    if do_footsteps:
        all_records.extend(build_footsteps())
    if do_sfx:
        all_records.extend(build_ui_and_v4_sfx())

    STATS_OUT_PATH.write_text(json.dumps(all_records, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved metadata report to {STATS_OUT_PATH} ({len(all_records)} assets).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
