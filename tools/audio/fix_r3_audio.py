"""Round 3 audio pipeline fixes, replacements, trims, and new SFX for Fresh Aisle.

Run once against the Round 2 assets/audio/ tree to produce all Round 3 targeted fixes:
  - amb/fluorescent_hum_loop.ogg (warm 60/120/180/240 Hz ballast hum + soft air, ~20 s, ~128 kbps)
  - amb/rain_roof_loop.ogg (indoor flat-roof LPF + 400 Hz resonance reshape of Ylmir CC0 source)
  - amb/street_day_loop.ogg (remove 10-13 s pass-by spike, crossfade steady segments + gentle leveler)
  - amb/street_night_loop.ogg (filter/notch 2-6 kHz cicada shriek -> < 5%)
  - amb/crowd_murmur_busy_loop.ogg (4-layer pitch/time-shifted warm walla from crowd_murmur_light_loop)
  - sfx/card_approved.ogg (warm harmonic 2-tone POS approval chime, ~0.35 s, mono, -3 dBFS)
  - sfx/card_declined.ogg (soft muted 320->240 Hz terminal double-beep, mono, -3 dBFS)
  - sfx/door_slide_open.ogg (motorized glass sliding door, RMS -22..-19 dBFS, -3 dBFS peak)
  - sfx/till_open.ogg (drawer roll + latch + warm bell + coins_1 clink layer, -3 dBFS peak)
  - sfx/box_drop_1.ogg (trim leading silence < 15 ms, -3 dBFS peak)
  - sfx/notification.ogg (trim trailing silence < 100 ms, -3 dBFS peak)
  - sfx/ui_click.ogg (DC removal < 0.002, -3 dBFS peak)
  - sfx/box_open.ogg & sfx/item_pick_2.ogg (peak normalize to -3.0 dBFS so 67/67 SFX pass ±0.5 dB)
  - sfx/bag_rustle.ogg (NEW natural grocery bag rustle, ~0.45 s, mono, -3 dBFS peak)
  - sfx/shutter_clunk.ogg (NEW heavy metal backroom roller-shutter latch + thud, ~0.55 s, mono, -3 dBFS)
  - music/radio_jingle.ogg (crisp ~2.6 s Rhodes + vibraphone "Aisle FM" ident, -16 LUFS, trail <= 150 ms)
  - music/radio_01.ogg (NEW original procedural chill-bossa lounge track, ~135 s, -16 LUFS, trail <= 150 ms)
  - music/radio_02..08.ogg (trim trailing silence <= 200 ms with 40 ms fade-out, preserve -16 LUFS)
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Tuple

import numpy as np
from scipy import signal

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from audio_utils import (  # noqa: E402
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
AMB_DIR = AUDIO_ROOT / "amb"
SFX_DIR = AUDIO_ROOT / "sfx"
MUSIC_DIR = AUDIO_ROOT / "music"


def trim_lead_trail(
    y: np.ndarray,
    thresh_db: float = -45.0,
    pad_start_ms: float = 4.0,
    pad_end_ms: float = 30.0,
    fade_in_ms: float = 2.0,
    fade_out_ms: float = 25.0,
    trim_lead: bool = True,
    trim_trail: bool = True,
) -> np.ndarray:
    """Trim leading and/or trailing silence relative to peak."""
    mag = np.abs(y) if y.ndim == 1 else np.max(np.abs(y), axis=1)
    peak = float(np.max(mag))
    if peak < 1e-9:
        return y
    idx = np.flatnonzero(mag > peak * db_to_lin(thresh_db))
    if idx.size == 0:
        return y
    start = max(0, int(idx[0]) - int(SR * pad_start_ms / 1000.0)) if trim_lead else 0
    end = min(y.shape[0], int(idx[-1]) + int(SR * pad_end_ms / 1000.0)) if trim_trail else y.shape[0]
    out = y[start:end].copy()
    return fade_edges(out, fade_in_ms=fade_in_ms, fade_out_ms=fade_out_ms, sr=SR)


def crossfade_concat(segments: List[np.ndarray], xf_sec: float = 1.2) -> np.ndarray:
    """Concatenate audio segments using equal-power crossfades."""
    if not segments:
        raise ValueError("No segments to concatenate")
    out = segments[0].copy()
    for seg in segments[1:]:
        xf = min(int(SR * xf_sec), out.shape[0] // 3, seg.shape[0] // 3)
        if xf < 32:
            out = np.concatenate([out, seg], axis=0)
            continue
        theta = np.linspace(0.0, 0.5 * np.pi, xf, endpoint=False)
        fi = np.sin(theta)
        fo = np.cos(theta)
        if out.ndim == 2:
            fi = fi[:, None]
            fo = fo[:, None]
        mid = out[-xf:] * fo + seg[:xf] * fi
        out = np.concatenate([out[:-xf], mid, seg[xf:]], axis=0)
    return out


def slow_leveler(y: np.ndarray, window_s: float = 0.8, strength: float = 0.65) -> np.ndarray:
    """Gentle slow RMS leveler to tame ambience spikes without pumping."""
    mono_sq = np.mean(y * y, axis=1) if y.ndim == 2 else y * y
    win = max(1, int(SR * window_s))
    kernel = np.hanning(win)
    kernel /= np.sum(kernel)
    env_rms = np.sqrt(np.maximum(signal.fftconvolve(mono_sq, kernel, mode="same"), 1e-12))
    target_rms = float(np.median(env_rms))
    gain = (target_rms / np.maximum(env_rms, 1e-6)) ** strength
    gain = np.clip(gain, db_to_lin(-10.0), db_to_lin(6.0))
    # Smooth gain curve to guarantee zero audible modulation artifacts
    gwin = max(1, int(SR * 0.45))
    gk = np.hanning(gwin)
    gk /= np.sum(gk)
    gain = signal.fftconvolve(gain, gk, mode="same")
    return y * (gain[:, None] if y.ndim == 2 else gain)


# ---------------------------------------------------------------------------
# 1. Ambience loops
# ---------------------------------------------------------------------------

def build_fluorescent_hum() -> None:
    dur = 20.0
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng_l = np.random.default_rng(3101)
    rng_r = np.random.default_rng(3102)

    def make_channel(rng: np.random.Generator, phase_shift: float) -> np.ndarray:
        # Exact integer cycles in 20.0 s so wrap seam is mathematically continuous
        # 60 Hz hum + warm 120 Hz dominant ballast core + gentle 180/240/300/360 Hz harmonics
        harmonics = [
            (60.0, 0.34, 0.0),
            (120.0, 1.00, 0.25),
            (180.0, 0.30, 0.61),
            (240.0, 0.24, 1.05),
            (300.0, 0.09, 1.48),
            (360.0, 0.06, 2.02),
            (480.0, 0.025, 0.77),
        ]
        # Ultra-slow periodic breathing modulation (0.15 Hz = 3 cycles / 20 s)
        mod = 1.0 + 0.04 * np.sin(2.0 * np.pi * 0.15 * t + phase_shift)
        hum = np.zeros(n, dtype=np.float64)
        for freq, amp, ph in harmonics:
            hum += amp * np.sin(2.0 * np.pi * freq * t + ph + phase_shift * 0.3)
        hum *= mod

        # Soft filtered periodic air floor (FFT-shaped, zero 2-6 kHz harshness)
        air = make_pink_noise(n, rng)
        spec = np.fft.rfft(air)
        freqs = np.fft.rfftfreq(n, d=1.0 / SR)
        shape = np.ones_like(freqs)
        shape *= 1.0 / (1.0 + (freqs / 520.0) ** 3)  # warm roll-off above ~520 Hz
        shape *= np.clip((freqs - 35.0) / 45.0, 0.0, 1.0)
        air = np.fft.irfft(spec * shape, n=n)
        air /= np.std(air) + 1e-12

        # Soft low room bed
        bed = make_brown_noise(n, rng)
        bed = np.fft.irfft(np.fft.rfft(bed) / (1.0 + (freqs / 260.0) ** 2), n=n)
        bed /= np.std(bed) + 1e-12

        return hum * 0.55 + air * 0.14 + bed * 0.10

    y = np.column_stack([make_channel(rng_l, 0.0), make_channel(rng_r, 0.35)])
    y -= np.mean(y, axis=0, keepdims=True)
    y = normalize_lufs(y, sr=SR, target_lufs=-21.0, true_peak_db=-6.0)
    write_ogg(y, AMB_DIR / "fluorescent_hum_loop.ogg", sr=SR, mono=False, bitrate="128k")
    print("  [AMB] fluorescent_hum_loop.ogg")


def build_rain_roof() -> None:
    y = to_stereo(read_audio(AMB_DIR / "rain_roof_loop.ogg"))
    # Indoor flat-roof acoustic occlusion: LPF ~1.95 kHz + warm 400 Hz deck resonance
    y = butter_filter(y, 55.0, btype="high", order=2, zero_phase=True)
    y = butter_filter(y, 1950.0, btype="low", order=3, zero_phase=True)
    y = biquad_peak(y, 400.0, q=1.15, gain_db=3.0)
    y = biquad_peak(y, 180.0, q=0.9, gain_db=1.2)
    y = slow_leveler(y, window_s=0.95, strength=0.55)
    y = make_seamless_loop(y, crossfade_sec=2.0, sr=SR, optimize_seam=True)
    y = normalize_lufs(y, sr=SR, target_lufs=-19.5, true_peak_db=-3.0)
    write_ogg(y, AMB_DIR / "rain_roof_loop.ogg", sr=SR, mono=False, quality=6.0)
    print("  [AMB] rain_roof_loop.ogg")


def build_street_day() -> None:
    y = to_stereo(read_audio(AMB_DIR / "street_day_loop.ogg"))
    # Drop the 10-13 s vehicle pass-by spike (-13.7 dB vs -25 dB bed)
    seg_a = y[: int(9.2 * SR)]
    seg_b = y[int(13.6 * SR) :]
    # Repeat a gentle middle slice from steady 2.0-7.5 s (channel-swapped) to keep ~20 s length
    seg_c = y[int(2.0 * SR) : int(7.8 * SR), ::-1]
    stitched = crossfade_concat([seg_a, seg_b, seg_c], xf_sec=1.5)
    stitched = slow_leveler(stitched, window_s=0.9, strength=0.70)
    stitched = butter_filter(stitched, 48.0, btype="high", order=2, zero_phase=True)
    stitched = butter_filter(stitched, 6500.0, btype="low", order=2, zero_phase=True)
    stitched = make_seamless_loop(stitched, crossfade_sec=2.2, sr=SR, optimize_seam=True)
    stitched = normalize_lufs(stitched, sr=SR, target_lufs=-20.5, true_peak_db=-3.0)
    write_ogg(stitched, AMB_DIR / "street_day_loop.ogg", sr=SR, mono=False, quality=6.0)
    print("  [AMB] street_day_loop.ogg")


def build_street_night() -> None:
    y = to_stereo(read_audio(AMB_DIR / "street_night_loop.ogg"))
    # Remove 2-6 kHz cicada shriek with warm distant-urban LPF + soft high-mid notch
    y = butter_filter(y, 42.0, btype="high", order=2, zero_phase=True)
    y = butter_filter(y, 1320.0, btype="low", order=4, zero_phase=True)
    y = biquad_peak(y, 3400.0, q=1.0, gain_db=-10.0)
    y = biquad_peak(y, 150.0, q=0.85, gain_db=2.2)
    y = make_seamless_loop(y, crossfade_sec=2.0, sr=SR, optimize_seam=True)
    y = normalize_lufs(y, sr=SR, target_lufs=-21.0, true_peak_db=-4.0)
    write_ogg(y, AMB_DIR / "street_night_loop.ogg", sr=SR, mono=False, quality=6.0)
    print("  [AMB] street_night_loop.ogg")


def _pitch_shift_resample(y: np.ndarray, ratio: float) -> np.ndarray:
    """Subtle pitch shift via linear resampling (no artifacts for ±3%)."""
    n = y.shape[0]
    new_len = max(1, int(round(n / ratio)))
    idx = np.linspace(0.0, n - 1, new_len)
    if y.ndim == 2:
        out = np.column_stack([np.interp(idx, np.arange(n), y[:, ch]) for ch in range(y.shape[1])])
    else:
        out = np.interp(idx, np.arange(n), y)
    return out


def build_crowd_murmur_busy() -> None:
    base = to_stereo(read_audio(AMB_DIR / "crowd_murmur_light_loop.ogg"))
    # Build 20.5 s seamless warm busy neighbourhood walla from 4 subtly pitch/time-shifted layers
    target_n = int(20.5 * SR)
    specs = [
        (0.972, 0.00, False, 1.00, 1950.0),
        (0.986, 0.27, True,  0.92, 2250.0),
        (1.016, 0.53, False, 0.90, 2100.0),
        (1.029, 0.76, True,  0.86, 1800.0),
    ]
    mix = np.zeros((target_n, 2), dtype=np.float64)
    for ratio, frac, flip, gain, lpf_hz in specs:
        layer = _pitch_shift_resample(base, ratio)
        # Tile periodically so circular shift is continuous
        while layer.shape[0] < target_n + int(2.5 * SR):
            layer = crossfade_concat([layer, _pitch_shift_resample(base, ratio)], xf_sec=1.5)
        shift = int(frac * target_n)
        layer = np.roll(layer[:target_n], shift, axis=0)
        if flip:
            layer = layer[:, ::-1]
        layer = butter_filter(layer, lpf_hz, btype="low", order=3, zero_phase=True)
        mix += layer * gain

    # De-intelligibilize slightly around consonant clarity band while keeping warm body
    mix = butter_filter(mix, 110.0, btype="high", order=2, zero_phase=True)
    mix = biquad_peak(mix, 360.0, q=0.9, gain_db=2.0)
    mix = biquad_peak(mix, 2800.0, q=1.1, gain_db=-4.0)
    mix = slow_leveler(mix, window_s=1.0, strength=0.45)
    mix = make_seamless_loop(mix, crossfade_sec=2.0, sr=SR, optimize_seam=True)
    mix = normalize_lufs(mix, sr=SR, target_lufs=-18.5, true_peak_db=-3.0)
    write_ogg(mix, AMB_DIR / "crowd_murmur_busy_loop.ogg", sr=SR, mono=False, quality=6.0)
    print("  [AMB] crowd_murmur_busy_loop.ogg")


# ---------------------------------------------------------------------------
# 2. Replaced & new SFX
# ---------------------------------------------------------------------------

def _bell_tone(freq: float, dur_s: float, decay_s: float, brightness: float = 0.25) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    sig = (
        1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t / decay_s)
        + brightness * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t / (decay_s * 0.50))
        + brightness * 0.35 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t / (decay_s * 0.25))
    )
    return fade_edges(sig, fade_in_ms=3.5, fade_out_ms=28.0)


def build_card_approved() -> None:
    dur = 0.36
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)
    # Calm friendly 2-tone ascending perfect fourth (G5 -> C6)
    t1 = _bell_tone(783.99, 0.16, 0.085, brightness=0.18)
    t2 = _bell_tone(1046.50, 0.23, 0.105, brightness=0.20)
    out[: t1.size] += t1 * 0.85
    s2 = int(0.115 * SR)
    end2 = min(n, s2 + t2.size)
    out[s2:end2] += t2[: end2 - s2] * 1.00
    out = butter_filter(out, 3600.0, btype="low", order=2, zero_phase=True)
    out = remove_dc(out, cutoff=30.0)
    out = fade_edges(out, fade_in_ms=2.0, fade_out_ms=24.0)
    out = normalize_peak(out, -3.0)
    write_ogg(out, SFX_DIR / "card_approved.ogg", sr=SR, mono=True, quality=6.0)
    print("  [SFX] card_approved.ogg")


def build_card_declined() -> None:
    dur = 0.38
    n = int(SR * dur)
    out = np.zeros(n, dtype=np.float64)

    def soft_pulse(freq: float, length_s: float) -> np.ndarray:
        m = int(SR * length_s)
        t = np.arange(m, dtype=np.float64) / SR
        # Rounded soft-sine/harmonic blend with gentle decay envelope for polite muted terminal tone
        wave = (
            0.85 * np.sin(2.0 * np.pi * freq * t)
            + 0.16 * np.sin(2.0 * np.pi * freq * 2.0 * t)
            + 0.06 * np.sin(2.0 * np.pi * freq * 3.0 * t)
        )
        env = np.exp(-t / (length_s * 0.42))
        att = int(0.008 * SR)
        rel = int(0.025 * SR)
        env[:att] *= np.sin(np.linspace(0, 0.5 * np.pi, att))
        env[-rel:] *= np.cos(np.linspace(0, 0.5 * np.pi, rel))
        return wave * env

    p1 = soft_pulse(320.0, 0.135)
    p2 = soft_pulse(240.0, 0.165)
    out[: p1.size] += p1 * 0.92
    s2 = int(0.185 * SR)
    end2 = min(n, s2 + p2.size)
    out[s2:end2] += p2[: end2 - s2] * 1.00
    out = butter_filter(out, 980.0, btype="low", order=3, zero_phase=True)
    out = remove_dc(out, cutoff=25.0)
    out = fade_edges(out, fade_in_ms=2.0, fade_out_ms=22.0)
    out = normalize_peak(out, -3.0)
    write_ogg(out, SFX_DIR / "card_declined.ogg", sr=SR, mono=True, quality=6.0)
    print("  [SFX] card_declined.ogg")


def build_door_slide_open() -> None:
    dur = 1.38
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(4201)

    # Smooth motorized envelope: quick gentle ramp-up, steady cruise, soft deceleration
    speed = np.ones(n, dtype=np.float64)
    ramp_up = int(0.14 * SR)
    ramp_dn = int(0.24 * SR)
    stop_idx = int(1.16 * SR)
    speed[:ramp_up] = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, ramp_up)))
    speed[stop_idx - ramp_dn : stop_idx] = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, ramp_dn)))
    speed[stop_idx:] = 0.0

    # Electric servo motor whirr (subtle, pitch follows door speed)
    freq_inst = 96.0 + 82.0 * speed
    phase = 2.0 * np.pi * np.cumsum(freq_inst) / SR
    motor = (
        0.55 * np.sin(phase)
        + 0.25 * np.sin(2.0 * phase + 0.4)
        + 0.08 * np.sin(3.0 * phase + 0.9)
    ) * (speed ** 0.75) * 0.13

    # Smooth aluminum track glide + subtle roller periodicity
    track = make_pink_noise(n, rng)
    track = butter_filter(track, (320.0, 1750.0), btype="band", order=3)
    roller_mod = 0.85 + 0.15 * np.sin(2.0 * np.pi * 6.5 * t)
    track *= (speed ** 0.8) * roller_mod * 0.24

    # Soft glass air whoosh
    air = make_brown_noise(n, rng)
    air = butter_filter(air, (180.0, 820.0), btype="band", order=2)
    air *= (speed ** 0.9) * 0.17

    # Soft rubber bumper stop thud near 1.15 s (sets natural peak for -20.5 dBFS RMS mix)
    stop = np.zeros(n, dtype=np.float64)
    sl = int(0.18 * SR)
    ts = np.arange(sl, dtype=np.float64) / SR
    stop_freq = 86.0 * np.exp(-ts / 0.038) + 46.0
    stop_ph = 2.0 * np.pi * np.cumsum(stop_freq) / SR
    bump = np.sin(stop_ph) * np.exp(-ts / 0.032) * 0.95
    bump += butter_filter(rng.standard_normal(sl), (180.0, 680.0), btype="band", order=2) * np.exp(-ts / 0.012) * 0.45
    si = int(1.13 * SR)
    stop[si : min(n, si + sl)] = bump[: max(0, n - si)]

    out = motor + track + air + stop * 0.95
    out = remove_dc(out, cutoff=25.0)
    out = fade_edges(out, fade_in_ms=6.0, fade_out_ms=45.0)
    out = normalize_peak(out, -3.0)
    write_ogg(out, SFX_DIR / "door_slide_open.ogg", sr=SR, mono=True, quality=6.0)
    print(f"  [SFX] door_slide_open.ogg (RMS {lin_to_db(float(np.sqrt(np.mean(out*out)))):.2f} dBFS)")


def build_till_open() -> None:
    dur = 0.78
    n = int(SR * dur)
    rng = np.random.default_rng(4301)
    out = np.zeros(n, dtype=np.float64)

    # 1. Crisp latch release click (0-0.06 s)
    cl = int(0.065 * SR)
    tc = np.arange(cl, dtype=np.float64) / SR
    latch = (
        butter_filter(rng.standard_normal(cl), (900.0, 4200.0), btype="band", order=3) * np.exp(-tc / 0.006) * 0.90
        + np.sin(2.0 * np.pi * 420.0 * tc) * np.exp(-tc / 0.015) * 0.35
        + np.sin(2.0 * np.pi * 165.0 * tc) * np.exp(-tc / 0.022) * 0.45
    )
    out[:cl] += latch * 0.80

    # 2. Steel ball-bearing drawer roll (0.02-0.42 s)
    rl = int(0.40 * SR)
    tr = np.arange(rl, dtype=np.float64) / SR
    r_env = np.sin(np.pi * np.clip(tr / 0.40, 0.0, 1.0)) ** 0.75
    r_noise = butter_filter(make_pink_noise(rl, rng), (260.0, 2400.0), btype="band", order=3)
    bumps = 0.80 + 0.20 * np.sin(2.0 * np.pi * 24.0 * tr)
    rail_res = np.sin(2.0 * np.pi * 158.0 * tr) * 0.14
    roll = (r_noise * 0.65 * bumps + rail_res) * r_env
    s_roll = int(0.02 * SR)
    out[s_roll : s_roll + rl] += roll * 0.48

    # Soft drawer end-stop thud at 0.39 s
    el = int(0.09 * SR)
    te = np.arange(el, dtype=np.float64) / SR
    ethud = np.sin(2.0 * np.pi * (95.0 * np.exp(-te / 0.025) + 52.0) * te) * np.exp(-te / 0.030)
    se = int(0.38 * SR)
    out[se : se + el] += ethud * 0.34

    # 3. Warm classic register bell chime (0.035-0.75 s)
    bl = int(0.72 * SR)
    tb = np.arange(bl, dtype=np.float64) / SR
    bell_f = 1864.66  # Bb6 warm register bell
    bell = (
        1.00 * np.sin(2.0 * np.pi * bell_f * tb) * np.exp(-tb / 0.24)
        + 0.34 * np.sin(2.0 * np.pi * bell_f * 2.01 * tb) * np.exp(-tb / 0.11)
        + 0.16 * np.sin(2.0 * np.pi * bell_f * 2.98 * tb) * np.exp(-tb / 0.065)
        + 0.10 * np.sin(2.0 * np.pi * bell_f * 4.21 * tb) * np.exp(-tb / 0.030)
    )
    bell = fade_edges(bell, fade_in_ms=2.0, fade_out_ms=40.0)
    sb = int(0.035 * SR)
    out[sb : sb + bl] += bell * 0.56

    # 4. Subtle coin clink layer derived from existing coins_1.ogg
    coins = to_mono(read_audio(SFX_DIR / "coins_1.ogg"))
    coins = trim_lead_trail(coins, thresh_db=-40.0, pad_start_ms=2.0, pad_end_ms=20.0, fade_in_ms=2.0, fade_out_ms=25.0)
    coins = butter_filter(coins, 6500.0, btype="low", order=2)
    coins = normalize_peak(coins, -12.0)
    sc = int(0.18 * SR)
    ec = min(n, sc + coins.size)
    out[sc:ec] += coins[: ec - sc] * 0.42

    out = remove_dc(out, cutoff=25.0)
    out = fade_edges(out, fade_in_ms=2.0, fade_out_ms=35.0)
    out = normalize_peak(out, -3.0)
    write_ogg(out, SFX_DIR / "till_open.ogg", sr=SR, mono=True, quality=6.0)
    print("  [SFX] till_open.ogg")


def build_bag_rustle() -> None:
    """Natural grocery paper/soft-plastic bag rustle (~0.45 s, mono, -3 dBFS)."""
    dur = 0.46
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(4401)

    # Three natural hand-grip gestures (open, lift, settle)
    env = (
        0.75 * np.exp(-((t - 0.07) / 0.045) ** 2)
        + 1.00 * np.exp(-((t - 0.21) / 0.068) ** 2)
        + 0.58 * np.exp(-((t - 0.35) / 0.052) ** 2)
    )
    # Fine crinkle crackle impulses
    crinkle_raw = rng.standard_normal(n)
    impulses = (rng.random(n) < 0.0085).astype(np.float64) * rng.uniform(0.4, 1.0, n)
    crinkle_src = crinkle_raw * 0.55 + impulses * 3.8

    hi = butter_filter(crinkle_src, (1500.0, 5200.0), btype="band", order=3)
    mid = butter_filter(make_pink_noise(n, rng), (420.0, 1650.0), btype="band", order=2)
    out = (hi * 0.65 + mid * 0.48) * env
    out = butter_filter(out, 6800.0, btype="low", order=2, zero_phase=True)
    out = remove_dc(out, cutoff=60.0)
    out = fade_edges(out, fade_in_ms=4.0, fade_out_ms=35.0)
    out = normalize_peak(out, -3.0)
    write_ogg(out, SFX_DIR / "bag_rustle.ogg", sr=SR, mono=True, quality=6.0)
    print("  [SFX] bag_rustle.ogg (NEW)")


def build_shutter_clunk() -> None:
    """Heavy metal backroom roller-shutter latch + metallic resonance thud (~0.55 s, mono, -3 dBFS)."""
    dur = 0.56
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(4501)

    def steel_hit(amp: float, delay_s: float, bright: float = 1.0) -> np.ndarray:
        sig = np.zeros(n, dtype=np.float64)
        idx = int(delay_s * SR)
        m = n - idx
        if m <= 0:
            return sig
        tm = np.arange(m, dtype=np.float64) / SR
        # Low corrugated door slam thud
        f_drop = 96.0 * np.exp(-tm / 0.032) + 41.0
        ph = 2.0 * np.pi * np.cumsum(f_drop) / SR
        thud = np.sin(ph) * np.exp(-tm / 0.068) * 1.15
        # Corrugated steel panel modes
        modes = (
            0.40 * np.sin(2.0 * np.pi * 138.0 * tm) * np.exp(-tm / 0.095)
            + 0.28 * np.sin(2.0 * np.pi * 214.0 * tm) * np.exp(-tm / 0.075)
            + 0.20 * np.sin(2.0 * np.pi * 318.0 * tm) * np.exp(-tm / 0.055)
            + 0.16 * bright * np.sin(2.0 * np.pi * 645.0 * tm) * np.exp(-tm / 0.032)
            + 0.12 * bright * np.sin(2.0 * np.pi * 1020.0 * tm) * np.exp(-tm / 0.022)
        )
        # Mechanical latch transient burst
        burst = butter_filter(rng.standard_normal(m), (650.0, 3400.0), btype="band", order=3)
        burst *= np.exp(-tm / 0.011) * 0.65 * bright
        sig[idx:] = (thud + modes + burst) * amp
        return sig

    out = steel_hit(1.0, 0.004, 1.0) + steel_hit(0.32, 0.115, 0.7)
    out = add_room_reverb(out, sr=SR, rt60=0.28, wet=0.14, predelay_ms=5.0, damping_hz=3000.0, seed=77)[:n]
    out = remove_dc(out, cutoff=22.0)
    out = fade_edges(out, fade_in_ms=2.0, fade_out_ms=42.0)
    out = normalize_peak(out, -3.0)
    write_ogg(out, SFX_DIR / "shutter_clunk.ogg", sr=SR, mono=True, quality=6.0)
    print("  [SFX] shutter_clunk.ogg (NEW)")


# ---------------------------------------------------------------------------
# 3. Trims & DC fixes
# ---------------------------------------------------------------------------

def fix_sfx_trims_and_dc() -> None:
    # box_drop_1: trim leading silence (< 15 ms)
    y = to_mono(read_audio(SFX_DIR / "box_drop_1.ogg"))
    y = trim_lead_trail(y, thresh_db=-45.0, pad_start_ms=4.0, pad_end_ms=25.0, fade_in_ms=2.0, fade_out_ms=20.0)
    y = remove_dc(y, cutoff=25.0)
    y = normalize_peak(y, -3.0)
    write_ogg(y, SFX_DIR / "box_drop_1.ogg", sr=SR, mono=True, quality=6.0)
    print("  [TRIM] box_drop_1.ogg")

    # notification: trim trailing silence (< 100 ms)
    y = to_mono(read_audio(SFX_DIR / "notification.ogg"))
    y = trim_lead_trail(
        y, thresh_db=-45.0, pad_start_ms=4.0, pad_end_ms=35.0, fade_in_ms=2.0, fade_out_ms=30.0,
        trim_lead=True, trim_trail=True,
    )
    y = remove_dc(y, cutoff=25.0)
    y = normalize_peak(y, -3.0)
    write_ogg(y, SFX_DIR / "notification.ogg", sr=SR, mono=True, quality=6.0)
    print("  [TRIM] notification.ogg")

    # ui_click: tiny ~7 ms clip — remove DC directly AND pad 6 ms silent tail for Vorbis frame symmetry
    y = to_mono(read_audio(SFX_DIR / "ui_click.ogg"))
    y = y - float(np.mean(y))
    y = fade_edges(y, fade_in_ms=0.5, fade_out_ms=1.5)
    # Pad gently so Vorbis MDCT frame has clean zero boundary, then subtract any residual mean
    y = np.concatenate([y, np.zeros(int(0.012 * SR), dtype=np.float64)])
    y = y - float(np.mean(y))
    y = fade_edges(y, fade_in_ms=0.3, fade_out_ms=2.0)
    y = normalize_peak(y, -3.0)
    p_click = SFX_DIR / "ui_click.ogg"
    write_ogg(y, p_click, sr=SR, mono=True, quality=6.0)
    # Closed-loop residual DC check after Vorbis decode
    yd = to_mono(read_audio(p_click))
    dc_res = float(np.mean(yd))
    if abs(dc_res) > 0.001:
        y = y - dc_res
        y = fade_edges(y, fade_in_ms=0.2, fade_out_ms=2.0)
        y = normalize_peak(y, -3.0)
        write_ogg(y, p_click, sr=SR, mono=True, quality=6.0)
    print("  [DC] ui_click.ogg")

    # Also nudge the 2 slightly-quiet SFX (-3.92 and -3.82 dBFS) into strict -3.0 ± 0.5 dBFS
    for fname in ("box_open.ogg", "item_pick_2.ogg"):
        p = SFX_DIR / fname
        y = to_mono(read_audio(p))
        y = remove_dc(y, cutoff=20.0)
        y = normalize_peak(y, -3.0)
        write_ogg(y, p, sr=SR, mono=True, quality=6.0)
        print(f"  [NORM] {fname}")


# ---------------------------------------------------------------------------
# 4. Music: radio_jingle, original radio_01 chill-bossa, radio_02..08 trims
# ---------------------------------------------------------------------------

def _rhodes_note(freq: float, dur_s: float, vel: float = 1.0, trem_hz: float = 4.6) -> np.ndarray:
    m = max(16, int(SR * dur_s))
    t = np.arange(m, dtype=np.float64) / SR
    trem = 1.0 - 0.08 * np.sin(2.0 * np.pi * trem_hz * t)
    body = (
        1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t / max(0.08, dur_s * 0.62))
        + 0.22 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t / max(0.05, dur_s * 0.30))
        + 0.08 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t / max(0.04, dur_s * 0.17))
    )
    tine = 0.14 * np.sin(2.0 * np.pi * freq * 7.0 * t) * np.exp(-t / 0.028)
    sig = (body + tine) * trem * vel
    return fade_edges(sig, fade_in_ms=4.0, fade_out_ms=min(42.0, dur_s * 200.0))


def _vibe_note(freq: float, dur_s: float, vel: float = 1.0) -> np.ndarray:
    m = max(16, int(SR * dur_s))
    t = np.arange(m, dtype=np.float64) / SR
    vib = 1.0 - 0.11 * np.sin(2.0 * np.pi * 5.2 * t)
    sig = (
        1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t / max(0.08, dur_s * 0.52))
        + 0.14 * np.sin(2.0 * np.pi * freq * 4.0 * t) * np.exp(-t / 0.065)
    ) * vib * vel
    return fade_edges(sig, fade_in_ms=3.0, fade_out_ms=min(38.0, dur_s * 200.0))


def _bass_note(freq: float, dur_s: float, vel: float = 1.0) -> np.ndarray:
    m = max(16, int(SR * dur_s))
    t = np.arange(m, dtype=np.float64) / SR
    sig = (
        1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t / max(0.10, dur_s * 0.72))
        + 0.30 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t / max(0.05, dur_s * 0.25))
        + 0.07 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t / 0.045)
    ) * vel
    return fade_edges(sig, fade_in_ms=5.0, fade_out_ms=28.0)


def _place_pan(buf: np.ndarray, clip: np.ndarray, start_s: float, pan: float, gain: float) -> None:
    idx = int(round(start_s * SR))
    if idx < 0 or idx >= buf.shape[0]:
        return
    end = min(buf.shape[0], idx + clip.size)
    if end <= idx:
        return
    seg = clip[: end - idx] * gain
    gl = np.sqrt(0.5 * (1.0 - pan))
    gr = np.sqrt(0.5 * (1.0 + pan))
    buf[idx:end, 0] += seg * gl
    buf[idx:end, 1] += seg * gr


def _midi_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def build_radio_jingle() -> None:
    """Crisp ~2.6 s Rhodes + vibraphone 'Aisle FM' ident (-16 LUFS, trail <= 150 ms)."""
    dur = 2.60
    n = int(SR * dur)
    out = np.zeros((n, 2), dtype=np.float64)

    # Warm bass: F2 -> G2 -> C3
    for st, midi, d, g in [(0.02, 41, 0.42, 0.48), (0.44, 43, 0.42, 0.48), (0.86, 48, 1.72, 0.54)]:
        _place_pan(out, _bass_note(_midi_hz(midi), d, 0.9), st, 0.0, g)

    # Rhodes chords: Fmaj7 -> G9 -> Cmaj9
    chords = [
        (0.02, [60, 64, 67, 69], 0.44, -0.22, 0.28),
        (0.44, [62, 65, 69, 71], 0.44,  0.22, 0.28),
        (0.86, [60, 64, 67, 71, 74], 1.72, 0.0, 0.30),
    ]
    for st, midis, d, pan, g in chords:
        for i, m in enumerate(midis):
            _place_pan(out, _rhodes_note(_midi_hz(m), d, 0.85), st + i * 0.012, pan + (i - 2) * 0.08, g)

    # Catchy crisp vibraphone motif ("Aisle F-M!")
    melody = [
        (0.04, 72, 0.24, -0.18, 0.36),  # C5
        (0.24, 76, 0.24, -0.05, 0.38),  # E5
        (0.46, 79, 0.36,  0.10, 0.42),  # G5
        (0.86, 83, 0.34,  0.18, 0.40),  # B5
        (1.06, 84, 1.50,  0.00, 0.48),  # C6
    ]
    for st, m, d, pan, g in melody:
        _place_pan(out, _vibe_note(_midi_hz(m), d, 0.95), st, pan, g)

    out = add_room_reverb(out, sr=SR, rt60=0.45, wet=0.16, predelay_ms=7.0, damping_hz=3600.0, seed=108)[:n]
    out = butter_filter(out, 5200.0, btype="low", order=2, zero_phase=True)
    out = remove_dc(out, cutoff=28.0)
    out = fade_edges(out, fade_in_ms=5.0, fade_out_ms=65.0)
    out = normalize_lufs(out, sr=SR, target_lufs=-16.0, true_peak_db=-1.2)
    write_ogg(out, MUSIC_DIR / "radio_jingle.ogg", sr=SR, mono=False, quality=6.0)
    print("  [MUS] radio_jingle.ogg")


def build_radio_01_bossa() -> None:
    """Original warm chill-bossa / electric-piano supermarket lounge track (~135 s)."""
    bpm = 104.0
    beat = 60.0 / bpm
    bar = 4.0 * beat
    n_bars = 58
    dur = n_bars * bar + 1.8
    n = int(SR * dur)
    out = np.zeros((n, 2), dtype=np.float64)
    rng = np.random.default_rng(202603)

    # Pre-build short brushed shaker & soft bossa rim click once for speed + consistency
    shk_n = int(0.055 * SR)
    shk_t = np.arange(shk_n, dtype=np.float64) / SR
    shk_base = butter_filter(rng.standard_normal(shk_n), (2200.0, 5600.0), btype="band", order=2)
    shk_base *= np.exp(-shk_t / 0.016) * np.sin(np.pi * np.clip(shk_t / 0.055, 0.0, 1.0)) ** 0.5
    shk_base /= np.max(np.abs(shk_base)) + 1e-12

    rim_n = int(0.040 * SR)
    rim_t = np.arange(rim_n, dtype=np.float64) / SR
    rim_base = (
        np.sin(2.0 * np.pi * 680.0 * rim_t) * np.exp(-rim_t / 0.008)
        + 0.45 * np.sin(2.0 * np.pi * 1120.0 * rim_t) * np.exp(-rim_t / 0.005)
        + 0.30 * butter_filter(rng.standard_normal(rim_n), (800.0, 2600.0), btype="band", order=2) * np.exp(-rim_t / 0.004)
    )
    rim_base /= np.max(np.abs(rim_base)) + 1e-12

    # Warm F-major bossa progression: (root_midi, fifth_midi, chord_midis, melody_pool)
    sec_a: List[Tuple[int, int, List[int], List[int]]] = [
        (41, 48, [57, 60, 64, 67], [69, 72, 76, 79]),  # Fmaj9
        (38, 45, [57, 60, 64, 65], [69, 72, 74, 77]),  # Dm9
        (43, 50, [58, 62, 65, 69], [70, 74, 77, 81]),  # Gm9
        (36, 43, [58, 62, 64, 69], [70, 72, 74, 76]),  # C13
        (45, 52, [55, 60, 64, 67], [69, 72, 76, 79]),  # Am7
        (38, 45, [54, 60, 64, 69], [69, 72, 74, 78]),  # D9
        (43, 50, [58, 62, 65, 69], [70, 74, 77, 79]),  # Gm9
        (36, 43, [58, 62, 64, 67], [70, 72, 76, 79]),  # C9
    ]
    sec_b: List[Tuple[int, int, List[int], List[int]]] = [
        (46, 53, [58, 62, 65, 69], [70, 74, 77, 81]),  # Bbmaj7
        (46, 53, [58, 61, 65, 67], [70, 73, 77, 79]),  # Bbm6
        (45, 52, [55, 60, 64, 67], [69, 72, 76, 79]),  # Am7
        (38, 45, [54, 60, 64, 69], [69, 72, 74, 76]),  # D9
        (43, 50, [58, 62, 65, 69], [70, 74, 77, 81]),  # Gm9
        (36, 43, [58, 62, 64, 69], [70, 72, 74, 79]),  # C13
        (41, 48, [57, 60, 64, 67], [69, 72, 76, 79]),  # Fmaj9
        (36, 43, [58, 62, 64, 67], [72, 74, 76, 79]),  # C9 turnaround
    ]

    # Simple bossa comping pattern in beats: (offset, dur_beats, vel)
    comp_a = [(0.0, 1.35, 0.85), (1.5, 0.90, 0.72), (3.0, 0.85, 0.68)]
    comp_b = [(0.0, 1.00, 0.82), (1.5, 1.25, 0.76), (3.5, 0.45, 0.58)]

    for b in range(n_bars):
        t0 = b * bar
        phrase_bar = b % 8
        section_idx = (b // 8) % 3  # A, A, B
        prog = sec_b if section_idx == 2 else sec_a
        root_m, fifth_m, chord_ms, mel_pool = prog[phrase_bar]

        is_intro = b < 2
        is_outro = b >= n_bars - 2
        dyn = 0.68 if is_intro else (0.78 if is_outro else (0.94 + 0.08 * (section_idx == 2)))

        # 1. Soft upright/fingered bass (classic bossa root on 1, fifth on 3)
        _place_pan(out, _bass_note(_midi_hz(root_m), beat * 1.45, 0.92), t0, 0.0, 0.34 * dyn)
        _place_pan(out, _bass_note(_midi_hz(fifth_m), beat * 1.45, 0.80), t0 + 2.0 * beat, 0.0, 0.29 * dyn)
        if not is_intro and not is_outro and (b % 2 == 1):
            _place_pan(out, _bass_note(_midi_hz(fifth_m), beat * 0.42, 0.55), t0 + 3.5 * beat, 0.0, 0.20 * dyn)

        # 2. Warm Rhodes chord comping (gentle human timing spread)
        comp = comp_a if (b % 2 == 0) else comp_b
        for off_b, dur_b, vel in comp:
            st = t0 + off_b * beat
            for i, cm in enumerate(chord_ms):
                strum = i * 0.011 + rng.uniform(-0.004, 0.004)
                pan = -0.28 + i * 0.19
                _place_pan(out, _rhodes_note(_midi_hz(cm), dur_b * beat, vel * dyn), st + strum, pan, 0.115)

        # 3. Subtle brushed shaker (8th notes) & bossa clave rim (after 2-bar intro)
        if not is_intro:
            for e in range(8):
                acc = 1.0 if e in (0, 3, 6) else 0.52
                sh_t = t0 + e * 0.5 * beat + rng.uniform(-0.003, 0.003)
                _place_pan(out, shk_base, sh_t, 0.32, 0.036 * acc * dyn)
            clave_hits = [0.0, 1.5, 3.0] if (b % 2 == 0) else [1.0, 2.5]
            for ch_b in clave_hits:
                _place_pan(out, rim_base, t0 + ch_b * beat, -0.24, 0.052 * dyn)

        # 4. Lyrical warm vibraphone melody (leaves airy rests like real lounge music)
        if 4 <= b < n_bars - 2:
            if (b % 4) in (0, 2):
                m_notes = [
                    (0.5, mel_pool[0], 0.9),
                    (1.5, mel_pool[2], 1.1),
                    (3.0, mel_pool[1], 0.8),
                ]
            elif (b % 4) == 1:
                m_notes = [
                    (0.0, mel_pool[3], 1.4),
                    (2.0, mel_pool[2], 1.2),
                ]
            else:
                m_notes = [
                    (1.0, mel_pool[1], 1.1),
                    (2.5, mel_pool[0], 1.3),
                ]
            # Drop melody occasionally for breathing room
            if b % 8 != 7:
                for off_b, mm, db in m_notes:
                    if rng.random() < 0.88:
                        _place_pan(
                            out,
                            _vibe_note(_midi_hz(mm + (12 if section_idx == 2 and rng.random() < 0.25 else 0)), db * beat * 1.1, 0.85 * dyn),
                            t0 + off_b * beat,
                            0.18 + rng.uniform(-0.12, 0.12),
                            0.135,
                        )

    # Final resolved warm Fmaj9 chord
    t_end = n_bars * bar
    _place_pan(out, _bass_note(_midi_hz(41), 1.70, 0.9), t_end, 0.0, 0.34)
    for i, cm in enumerate([57, 60, 64, 67, 72]):
        _place_pan(out, _rhodes_note(_midi_hz(cm), 1.72, 0.88), t_end + i * 0.018, -0.3 + i * 0.15, 0.125)
    _place_pan(out, _vibe_note(_midi_hz(81), 1.65, 0.85), t_end + 0.04, 0.15, 0.16)

    # Warm supermarket speaker/lounge polish: short damped reverb + gentle LPF (zero harsh highs)
    out = add_room_reverb(out, sr=SR, rt60=0.55, wet=0.18, predelay_ms=9.0, damping_hz=3100.0, seed=55)[:n]
    out = butter_filter(out, 45.0, btype="high", order=2, zero_phase=True)
    out = butter_filter(out, 4400.0, btype="low", order=2, zero_phase=True)
    out = remove_dc(out, cutoff=28.0)
    # Trim trailing silence cleanly to <= 150 ms with smooth 80 ms fade-out
    out = trim_lead_trail(
        out, thresh_db=-45.0, pad_start_ms=10.0, pad_end_ms=70.0,
        fade_in_ms=25.0, fade_out_ms=80.0, trim_lead=False, trim_trail=True,
    )
    out = normalize_lufs(out, sr=SR, target_lufs=-16.0, true_peak_db=-1.0)
    write_ogg(out, MUSIC_DIR / "radio_01.ogg", sr=SR, mono=False, quality=6.0)
    print(f"  [MUS] radio_01.ogg (NEW original chill-bossa, {out.shape[0]/SR:.1f}s)")


def trim_radio_tracks_02_to_08() -> None:
    """Trim trailing silence on radio_02..08.ogg to <= 200 ms with smooth 40 ms fade-out."""
    for i in range(2, 9):
        p = MUSIC_DIR / f"radio_{i:02d}.ogg"
        y = to_stereo(read_audio(p))
        y_trim = trim_lead_trail(
            y, thresh_db=-45.0, pad_start_ms=10.0, pad_end_ms=80.0,
            fade_in_ms=5.0, fade_out_ms=40.0, trim_lead=False, trim_trail=True,
        )
        y_trim = normalize_lufs(y_trim, sr=SR, target_lufs=-16.0, true_peak_db=-1.0)
        write_ogg(y_trim, p, sr=SR, mono=False, quality=6.0)
        print(f"  [TRIM] {p.name} ({y.shape[0]/SR:.2f}s -> {y_trim.shape[0]/SR:.2f}s)")


def main() -> int:
    print("Running Fresh Aisle Round 3 audio fixes...")
    print("\n1) Ambience loops:")
    build_fluorescent_hum()
    build_rain_roof()
    build_street_day()
    build_street_night()
    build_crowd_murmur_busy()

    print("\n2) Replaced & new SFX:")
    build_card_approved()
    build_card_declined()
    build_door_slide_open()
    build_till_open()
    build_bag_rustle()
    build_shutter_clunk()

    print("\n3) SFX trims, DC fix & strict peak norm:")
    fix_sfx_trims_and_dc()

    print("\n4) Music & radio:")
    build_radio_jingle()
    build_radio_01_bossa()
    trim_radio_tracks_02_to_08()

    print("\nDone! Now run generate_manifest.py and check_loops.py.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
