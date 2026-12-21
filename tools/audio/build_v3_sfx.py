"""Synthesize the 5 new V3 SFX for Fresh Aisle without touching any existing audio files.

Outputs (all 44.1 kHz, mono, Ogg Vorbis q6, DC-removed, clean edges, -3.0 dBFS peak):
  - assets/audio/sfx/slip.ogg                   (~0.65 s)
  - assets/audio/sfx/shoplift_alarm.ogg         (~1.40 s)
  - assets/audio/sfx/achievement_jingle.ogg     (~1.35 s)
  - assets/audio/sfx/flyer_rustle.ogg           (~0.55 s)
  - assets/audio/sfx/extension_construction.ogg (~2.40 s)
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from audio_utils import (  # noqa: E402
    SR,
    add_room_reverb,
    biquad_peak,
    butter_filter,
    fade_edges,
    lin_to_db,
    make_brown_noise,
    make_pink_noise,
    normalize_peak,
    probe_audio,
    read_audio,
    remove_dc,
    trim_silence,
    write_ogg,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SFX_DIR = REPO_ROOT / "assets" / "audio" / "sfx"

EXISTING_GUARD = {
    "spill.ogg",
}


def _midi_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def _finalize_sfx(
    y: np.ndarray,
    filename: str,
    target_dbfs: float = -3.0,
    trim_thresh_db: float = -48.0,
    pad_start_ms: float = 2.0,
    pad_end_ms: float = 18.0,
    fade_in_ms: float = 2.0,
    fade_out_ms: float = 18.0,
    dc_cutoff_hz: float = 24.0,
) -> Tuple[Path, float, float, int]:
    """Verify non-overwrite guard, remove DC, trim silence, fade edges, normalize, encode & verify."""
    if filename in EXISTING_GUARD:
        raise RuntimeError(f"Refusing to overwrite protected file: {filename}")

    out_path = SFX_DIR / filename
    sig = remove_dc(np.asarray(y, dtype=np.float64), sr=SR, cutoff=dc_cutoff_hz)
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
    sig = normalize_peak(sig, target_dbfs)
    write_ogg(sig, out_path, sr=SR, quality=6.0, mono=True)

    # Closed-loop check on decoded Vorbis output to keep peak tightly inside -3.0 ± 0.5 dBFS
    decoded = read_audio(out_path, target_sr=SR, always_2d=False)
    peak_db = lin_to_db(float(np.max(np.abs(decoded))))
    if abs(peak_db - target_dbfs) > 0.25:
        corr_db = target_dbfs - peak_db
        sig = np.clip(sig * (10.0 ** (corr_db / 20.0)), -0.999, 0.999)
        write_ogg(sig, out_path, sr=SR, quality=6.0, mono=True)
        decoded = read_audio(out_path, target_sr=SR, always_2d=False)
        peak_db = lin_to_db(float(np.max(np.abs(decoded))))

    meta = probe_audio(out_path)
    return out_path, float(meta["duration_s"]), peak_db, int(meta["size_bytes"])


def _rhodes_note(freq: float, dur_s: float, vel: float = 1.0, trem_hz: float = 4.6) -> np.ndarray:
    m = max(16, int(SR * dur_s))
    t = np.arange(m, dtype=np.float64) / SR
    trem = 1.0 - 0.07 * np.sin(2.0 * np.pi * trem_hz * t)
    body = (
        1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t / max(0.08, dur_s * 0.60))
        + 0.24 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t / max(0.05, dur_s * 0.30))
        + 0.08 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t / max(0.04, dur_s * 0.16))
    )
    tine = 0.16 * np.sin(2.0 * np.pi * freq * 7.0 * t) * np.exp(-t / 0.024)
    return fade_edges((body + tine) * trem * vel, fade_in_ms=3.5, fade_out_ms=min(40.0, dur_s * 180.0))


def _glock_note(freq: float, dur_s: float, vel: float = 1.0) -> np.ndarray:
    m = max(16, int(SR * dur_s))
    t = np.arange(m, dtype=np.float64) / SR
    sig = (
        1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t / max(0.09, dur_s * 0.48))
        + 0.28 * np.sin(2.0 * np.pi * freq * 2.756 * t) * np.exp(-t / max(0.03, dur_s * 0.14))
        + 0.12 * np.sin(2.0 * np.pi * freq * 5.404 * t) * np.exp(-t / 0.040)
    ) * vel
    return fade_edges(sig, fade_in_ms=1.5, fade_out_ms=min(35.0, dur_s * 150.0))


def _place(buf: np.ndarray, clip: np.ndarray, start_s: float, gain: float = 1.0) -> None:
    idx = int(round(start_s * SR))
    if idx < 0 or idx >= buf.size:
        return
    end = min(buf.size, idx + clip.size)
    if end > idx:
        buf[idx:end] += clip[: end - idx] * gain


# ---------------------------------------------------------------------------
# 1. slip.ogg — wet rubber skid + quick floor thud/splash (~0.65 s)
# ---------------------------------------------------------------------------

def build_slip() -> Tuple[Path, float, float, int]:
    dur = 0.65
    n = int(SR * dur)
    rng = np.random.default_rng(5101)
    out = np.zeros(n, dtype=np.float64)

    # A. Wet rubber shoe skid / squeak (0.00 - 0.27 s)
    sk_len = int(0.27 * SR)
    ts = np.arange(sk_len, dtype=np.float64) / SR
    # Quick pitch rise then slip downward as foot shoots out
    f_curve = 620.0 + 980.0 * np.sin(np.pi * np.clip(ts / 0.21, 0.0, 1.0)) ** 0.85 - 210.0 * (ts / 0.27)
    ph = 2.0 * np.pi * np.cumsum(f_curve) / SR
    stick_slip = 0.72 + 0.28 * np.sin(2.0 * np.pi * 34.0 * ts)
    sk_env = np.sin(np.pi * np.clip(ts / 0.27, 0.0, 1.0)) ** 0.55
    squeak = (
        0.75 * np.sin(ph)
        + 0.32 * np.sin(2.0 * ph + 0.5)
        + 0.14 * np.sin(3.0 * ph + 1.1)
    ) * stick_slip * sk_env
    # Wet friction rasp behind the squeak
    rasp = butter_filter(make_pink_noise(sk_len, rng), (900.0, 3200.0), btype="band", order=3)
    rasp *= sk_env * (0.65 + 0.35 * np.sin(2.0 * np.pi * 28.0 * ts)) * 0.55
    _place(out, squeak * 0.52 + rasp, 0.0, gain=0.95)

    # B. Quick floor impact thud + tile slap (0.22 - 0.44 s)
    th_len = int(0.24 * SR)
    tt = np.arange(th_len, dtype=np.float64) / SR
    f_thud = 118.0 * np.exp(-tt / 0.032) + 42.0
    ph_t = 2.0 * np.pi * np.cumsum(f_thud) / SR
    thud = np.sin(ph_t) * np.exp(-tt / 0.055) * 1.15
    slap = butter_filter(rng.standard_normal(th_len), (240.0, 1450.0), btype="band", order=2)
    slap *= np.exp(-tt / 0.018) * 0.85
    _place(out, thud + slap, 0.225, gain=1.0)

    # C. Wet floor splash / spray (0.22 - 0.64 s)
    sp_len = int(0.42 * SR)
    tp = np.arange(sp_len, dtype=np.float64) / SR
    slosh_env = np.clip(tp / 0.012, 0.0, 1.0) * np.exp(-tp / 0.115)
    slosh = butter_filter(make_pink_noise(sp_len, rng), (280.0, 1150.0), btype="band", order=3) * slosh_env * 0.80
    spray_env = np.clip(tp / 0.008, 0.0, 1.0) * np.exp(-tp / 0.088)
    spray = butter_filter(rng.standard_normal(sp_len), (1300.0, 5200.0), btype="band", order=3) * spray_env * 0.65

    # Small water droplet blips for wet texture
    drops = np.zeros(sp_len, dtype=np.float64)
    for _ in range(9):
        d_start = rng.uniform(0.03, 0.26)
        d_freq = rng.uniform(750.0, 2100.0)
        d_len = int(0.035 * SR)
        td = np.arange(d_len, dtype=np.float64) / SR
        f_drop = d_freq * (1.0 + 0.55 * (td / 0.035))
        drop_sig = np.sin(2.0 * np.pi * np.cumsum(f_drop) / SR) * np.exp(-td / 0.010)
        _place(drops, drop_sig, d_start, gain=rng.uniform(0.08, 0.18))

    _place(out, slosh + spray + drops, 0.228, gain=0.92)

    out = add_room_reverb(out, sr=SR, rt60=0.22, wet=0.10, predelay_ms=4.0, damping_hz=3600.0, seed=5101)[:n]
    return _finalize_sfx(out, "slip.ogg", pad_start_ms=2.0, pad_end_ms=16.0, fade_in_ms=2.0, fade_out_ms=22.0)


# ---------------------------------------------------------------------------
# 2. shoplift_alarm.ogg — EAS anti-theft gate alarm: 3 dual-tone chirps (~1.4 s)
# ---------------------------------------------------------------------------

def build_shoplift_alarm() -> Tuple[Path, float, float, int]:
    dur = 1.40
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    def eas_chirp(length_s: float = 0.24) -> np.ndarray:
        m = int(SR * length_s)
        t = np.arange(m, dtype=np.float64) / SR
        # Classic retail EAS dual-tone piezo gate (2400 Hz + 3200 Hz)
        # Subtle alternation emphasis gives unmistakable crisp anti-theft chirp character
        step = np.clip((t - 0.11) / 0.012, 0.0, 1.0)
        w1 = 0.90 - 0.25 * step
        w2 = 0.65 + 0.30 * step
        tone = (
            w1 * np.sin(2.0 * np.pi * 2400.0 * t)
            + w2 * np.sin(2.0 * np.pi * 3200.0 * t)
            + 0.07 * np.sin(2.0 * np.pi * 4800.0 * t)
            + 0.05 * np.sin(2.0 * np.pi * 6400.0 * t)
        )
        # Soft gentle piezo buzz AM (18 Hz) and crisp envelope
        am = 0.92 + 0.08 * np.sin(2.0 * np.pi * 18.0 * t)
        env = np.ones(m, dtype=np.float64)
        att = int(0.004 * SR)
        rel = int(0.018 * SR)
        env[:att] = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, att)))
        env[-rel:] = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, rel)))
        return tone * am * env

    chirp = eas_chirp(0.24)
    for start_s, gain in [(0.005, 0.95), (0.415, 0.98), (0.825, 1.00)]:
        _place(out, chirp, start_s, gain=gain)

    # Subtle store-hall reflection so the gate alarm feels physically inside the entrance
    out = add_room_reverb(out, sr=SR, rt60=0.46, wet=0.18, predelay_ms=11.0, damping_hz=4100.0, seed=5202)[:n]
    out = biquad_peak(out, 2800.0, q=1.2, gain_db=1.5)
    out = butter_filter(out, 6200.0, btype="low", order=2, zero_phase=True)
    return _finalize_sfx(out, "shoplift_alarm.ogg", pad_start_ms=2.0, pad_end_ms=20.0, fade_in_ms=2.0, fade_out_ms=32.0)


# ---------------------------------------------------------------------------
# 3. achievement_jingle.ogg — Rhodes + glockenspiel C5-E5-G5-C6 (~1.35 s)
# ---------------------------------------------------------------------------

def build_achievement_jingle() -> Tuple[Path, float, float, int]:
    dur = 1.38
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    # Warm uplifting C-major foundation on Rhodes
    rhodes_pad = [
        (0.00, 60, 1.30, 0.20),  # C4
        (0.13, 64, 1.18, 0.18),  # E4
        (0.26, 67, 1.05, 0.20),  # G4
        (0.39, 72, 0.96, 0.24),  # C5
    ]
    for st, midi, d, g in rhodes_pad:
        _place(out, _rhodes_note(_midi_hz(midi), d, vel=0.90), st, gain=g)

    # Featured 4-note fanfare: C5 -> E5 -> G5 -> C6 (Rhodes + glockenspiel shimmer)
    fanfare = [
        (0.00, 72, 0.36, 0.32, 0.34),  # C5
        (0.13, 76, 0.36, 0.34, 0.36),  # E5
        (0.26, 79, 0.38, 0.36, 0.38),  # G5
        (0.39, 84, 0.98, 0.44, 0.50),  # C6
    ]
    for st, midi, d, g_rh, g_gl in fanfare:
        hz = _midi_hz(midi)
        _place(out, _rhodes_note(hz, d, vel=1.0), st, gain=g_rh)
        _place(out, _glock_note(hz, d, vel=1.0), st, gain=g_gl)

    # Gentle high sparkle harmonic on the peak C6
    _place(out, _glock_note(_midi_hz(96), 0.72, vel=0.75), 0.41, gain=0.14)

    out = add_room_reverb(out, sr=SR, rt60=0.44, wet=0.17, predelay_ms=7.0, damping_hz=4800.0, seed=5303)[:n]
    out = butter_filter(out, 6800.0, btype="low", order=2, zero_phase=True)
    return _finalize_sfx(
        out,
        "achievement_jingle.ogg",
        trim_thresh_db=-44.0,
        pad_start_ms=2.0,
        pad_end_ms=22.0,
        fade_in_ms=2.5,
        fade_out_ms=48.0,
    )


# ---------------------------------------------------------------------------
# 4. flyer_rustle.ogg — coated-paper promo flyer unfold/snap (~0.55 s)
# ---------------------------------------------------------------------------

def build_flyer_rustle() -> Tuple[Path, float, float, int]:
    dur = 0.56
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(5404)

    # 3 crisp glossy-paper gestures: corner lift, unfold snap, flatten settle
    env_body = (
        0.72 * np.exp(-((t - 0.065) / 0.036) ** 2)
        + 1.00 * np.exp(-((t - 0.215) / 0.032) ** 2)
        + 0.58 * np.exp(-((t - 0.375) / 0.056) ** 2)
    )
    # Sharp fold-snap impulse near 0.21 s characteristic of coated brochure paper
    snap_env = 1.45 * np.exp(-((t - 0.212) / 0.0085) ** 2) + 0.55 * np.exp(-((t - 0.085) / 0.011) ** 2)

    crinkle_imp = (rng.random(n) < 0.012).astype(np.float64) * rng.uniform(0.5, 1.3, n)
    raw = rng.standard_normal(n) * 0.60 + crinkle_imp * 3.4

    glossy_hi = butter_filter(raw, (2100.0, 6800.0), btype="band", order=3)
    paper_mid = butter_filter(make_pink_noise(n, rng), (700.0, 2300.0), btype="band", order=2)
    snap_burst = butter_filter(rng.standard_normal(n), (1400.0, 5600.0), btype="band", order=3) * snap_env

    out = glossy_hi * env_body * 0.72 + paper_mid * env_body * 0.52 + snap_burst * 0.85
    out = biquad_peak(out, 3400.0, q=1.1, gain_db=2.2)
    out = butter_filter(out, 7800.0, btype="low", order=2, zero_phase=True)
    return _finalize_sfx(out, "flyer_rustle.ogg", pad_start_ms=2.0, pad_end_ms=16.0, fade_in_ms=2.0, fade_out_ms=26.0)


# ---------------------------------------------------------------------------
# 5. extension_construction.ogg — drill + 2 hammer knocks + chime (~2.4 s)
# ---------------------------------------------------------------------------

def build_extension_construction() -> Tuple[Path, float, float, int]:
    dur = 2.40
    n = int(SR * dur)
    rng = np.random.default_rng(5505)
    out = np.zeros(n, dtype=np.float64)

    # A. Brief cordless drill whirr (0.00 - 0.62 s)
    dl = int(0.62 * SR)
    td = np.arange(dl, dtype=np.float64) / SR
    speed = np.ones(dl, dtype=np.float64)
    up = int(0.09 * SR)
    dn = int(0.14 * SR)
    speed[:up] = np.sin(np.linspace(0.0, 0.5 * np.pi, up)) ** 0.85
    speed[-dn:] = np.cos(np.linspace(0.0, 0.5 * np.pi, dn)) ** 1.15
    f_drill = 185.0 + 365.0 * speed
    ph_d = 2.0 * np.pi * np.cumsum(f_drill) / SR
    drill_tone = (
        0.55 * np.sin(ph_d)
        + 0.35 * np.sin(2.0 * ph_d + 0.3)
        + 0.22 * np.sin(3.0 * ph_d + 0.8)
        + 0.14 * np.sin(4.0 * ph_d + 1.4)
    )
    drill_grit = butter_filter(make_brown_noise(dl, rng), (520.0, 2900.0), btype="band", order=3)
    drill = (drill_tone * 0.42 + drill_grit * 0.48) * (speed ** 0.75)
    _place(out, drill, 0.0, gain=0.62)

    # B. Two rhythmic upbeat hammer knocks on framing timber (0.72 s & 1.01 s)
    def hammer_knock(pitch_scale: float = 1.0) -> np.ndarray:
        hl = int(0.18 * SR)
        th = np.arange(hl, dtype=np.float64) / SR
        f_drop = (145.0 * pitch_scale) * np.exp(-th / 0.020) + 54.0 * pitch_scale
        ph_h = 2.0 * np.pi * np.cumsum(f_drop) / SR
        body = np.sin(ph_h) * np.exp(-th / 0.036) * 1.15
        wood = (
            0.48 * np.sin(2.0 * np.pi * 290.0 * pitch_scale * th) * np.exp(-th / 0.028)
            + 0.32 * np.sin(2.0 * np.pi * 540.0 * pitch_scale * th) * np.exp(-th / 0.018)
            + 0.18 * np.sin(2.0 * np.pi * 910.0 * pitch_scale * th) * np.exp(-th / 0.010)
        )
        crack = butter_filter(rng.standard_normal(hl), (680.0, 3800.0), btype="band", order=3)
        crack *= np.exp(-th / 0.007) * 0.85
        return fade_edges(body + wood + crack, fade_in_ms=0.8, fade_out_ms=16.0)

    _place(out, hammer_knock(1.00), 0.72, gain=0.88)
    _place(out, hammer_knock(1.09), 1.01, gain=0.95)

    # C. Bright completion chime (G4-B4-D5-G5 sparkle fanfare, 1.24 - 2.38 s)
    chime_notes = [
        (1.24, 67, 1.12, 0.22, 0.24),  # G4
        (1.33, 71, 1.03, 0.22, 0.26),  # B4
        (1.42, 74, 0.94, 0.24, 0.28),  # D5
        (1.52, 79, 0.86, 0.30, 0.38),  # G5
    ]
    for st, midi, d, g_rh, g_gl in chime_notes:
        hz = _midi_hz(midi)
        _place(out, _rhodes_note(hz, d, vel=0.92), st, gain=g_rh)
        _place(out, _glock_note(hz * 2.0, d * 0.95, vel=0.95), st, gain=g_gl)

    # Subtle airy shimmer top note (D6 + G6)
    _place(out, _glock_note(_midi_hz(86), 0.76, vel=0.80), 1.54, gain=0.16)
    _place(out, _glock_note(_midi_hz(91), 0.76, vel=0.85), 1.58, gain=0.18)

    out = add_room_reverb(out, sr=SR, rt60=0.38, wet=0.14, predelay_ms=6.0, damping_hz=4400.0, seed=5505)[:n]
    out = butter_filter(out, 6800.0, btype="low", order=2, zero_phase=True)
    return _finalize_sfx(
        out,
        "extension_construction.ogg",
        trim_thresh_db=-44.0,
        pad_start_ms=2.0,
        pad_end_ms=22.0,
        fade_in_ms=2.5,
        fade_out_ms=48.0,
    )


def main() -> int:
    builders = [
        build_slip,
        build_shoplift_alarm,
        build_achievement_jingle,
        build_flyer_rustle,
        build_extension_construction,
    ]
    print("Building 5 V3 SFX...")
    print(f"{'File':<30} {'Duration (s)':>12} {'Peak (dBFS)':>12} {'Size (B)':>10}")
    print("-" * 68)
    for fn in builders:
        path, dur_s, peak_db, size_b = fn()
        print(f"{path.name:<30} {dur_s:>12.3f} {peak_db:>12.2f} {size_b:>10d}")
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
