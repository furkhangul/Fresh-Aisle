"""Build all 65 Fresh Aisle SFX files (mono, 44.1 kHz, peak -3 dBFS, Vorbis q6).

Uses Kenney CC0 packs where crisp real foley/UI clips exist and rich numpy/scipy
physical-modeling synthesis (envelopes, filtering, room reverb, micro-randomisation)
for supermarket-specific hardware, doors, vehicles, liquids, and non-verbal vocals.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
from scipy import signal

from audio_utils import (
    SR,
    add_room_reverb,
    biquad_peak,
    butter_filter,
    fade_edges,
    formant_filter,
    make_brown_noise,
    make_pink_noise,
    make_seamless_loop,
    normalize_peak,
    read_audio,
    remove_dc,
    to_mono,
    trim_silence,
    write_ogg,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "assets" / "audio" / "sfx"
DEFAULT_KENNEY = Path(
    "/Users/furkan/.gemini/antigravity-cli/brain/df719945-233c-44e9-81e6-7fd99e3d28c1/scratch/downloads/kenney"
)

KENNEY_META = {
    "interface-sounds": ("Kenney — Interface Sounds", "https://kenney.nl/assets/interface-sounds"),
    "ui-audio": ("Kenney — UI Audio", "https://kenney.nl/assets/ui-audio"),
    "impact-sounds": ("Kenney — Impact Sounds", "https://kenney.nl/assets/impact-sounds"),
    "rpg-audio": ("Kenney — RPG Audio", "https://kenney.nl/assets/rpg-audio"),
    "casino-audio": ("Kenney — Casino Audio", "https://kenney.nl/assets/casino-audio"),
    "digital-audio": ("Kenney — Digital Audio", "https://kenney.nl/assets/digital-audio"),
    "music-jingles": ("Kenney — Music Jingles", "https://kenney.nl/assets/music-jingles"),
}


def load_kenney(kenney_root: Path, pack: str, filename: str) -> np.ndarray:
    p = kenney_root / pack / "Audio" / filename
    if not p.exists():
        matches = list((kenney_root / pack).rglob(filename))
        if not matches:
            raise FileNotFoundError(f"Kenney file not found: {pack}/{filename}")
        p = matches[0]
    return to_mono(read_audio(p, target_sr=SR))


def adsr(n: int, attack_s: float, decay_s: float, sustain: float, release_s: float) -> np.ndarray:
    a = min(n, max(1, int(attack_s * SR)))
    d = min(n - a, max(1, int(decay_s * SR)))
    r = min(n - a - d, max(1, int(release_s * SR)))
    s = max(0, n - a - d - r)
    parts = [
        np.linspace(0.0, 1.0, a, endpoint=False),
        np.linspace(1.0, sustain, d, endpoint=False),
        np.full(s, sustain, dtype=np.float64),
        np.linspace(sustain, 0.0, r, endpoint=True),
    ]
    env = np.concatenate(parts)
    if env.size < n:
        env = np.pad(env, (0, n - env.size))
    return env[:n]


def piezo_tone(freq: float, dur_s: float, harmonics=(1.0, 0.18, 0.07), attack_ms=2.5, release_ms=10.0) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n, dtype=np.float64)
    for k, amp in enumerate(harmonics, start=1):
        sig += amp * np.sin(2.0 * np.pi * freq * k * t)
    sig = fade_edges(sig, fade_in_ms=attack_ms, fade_out_ms=release_ms)
    return sig


def mix_at(buf: np.ndarray, clip: np.ndarray, start_s: float, gain: float = 1.0) -> np.ndarray:
    idx = int(start_s * SR)
    end = idx + clip.size
    if end > buf.size:
        buf = np.pad(buf, (0, end - buf.size))
    buf[idx:end] += clip * gain
    return buf


# ---------------------------------------------------------------------------
# Synthesised supermarket SFX
# ---------------------------------------------------------------------------


def synth_scanner_beep() -> np.ndarray:
    # Classic 2680 Hz laser-scanner chirp with subtle piezo body + store air
    tone = piezo_tone(2680.0, 0.088, harmonics=(1.0, 0.14, 0.06), attack_ms=1.8, release_ms=8.0)
    tone = butter_filter(tone, (1600.0, 7200.0), btype="band", order=2)
    return add_room_reverb(tone, rt60=0.28, wet=0.14, predelay_ms=4.0, seed=101)


def synth_scanner_beep_error() -> np.ndarray:
    # Two blunt low buzzer pulses (410 Hz then 330 Hz)
    b1 = piezo_tone(410.0, 0.11, harmonics=(1.0, 0.45, 0.30, 0.15), attack_ms=2.0, release_ms=8.0)
    b2 = piezo_tone(330.0, 0.16, harmonics=(1.0, 0.50, 0.32, 0.18), attack_ms=2.0, release_ms=14.0)
    out = np.zeros(int(SR * 0.36), dtype=np.float64)
    out = mix_at(out, b1, 0.0, 0.9)
    out = mix_at(out, b2, 0.15, 1.0)
    out = butter_filter(out, (220.0, 3200.0), btype="band", order=2)
    return add_room_reverb(out, rt60=0.30, wet=0.14, predelay_ms=5.0, seed=102)


def synth_till_open(kenney_root: Path) -> np.ndarray:
    rng = np.random.default_rng(201)
    dur = 0.72
    out = np.zeros(int(SR * dur), dtype=np.float64)

    # 1. Solenoid release latch click
    n_click = int(SR * 0.025)
    t_c = np.arange(n_click) / SR
    click = rng.standard_normal(n_click) * np.exp(-t_c / 0.005)
    click = butter_filter(click, (900.0, 5200.0), btype="band", order=2)
    out = mix_at(out, click, 0.0, 0.75)

    # 2. Metal rail slide out (0.015s .. 0.24s)
    n_slide = int(SR * 0.23)
    t_s = np.arange(n_slide) / SR
    env_s = np.sin(np.pi * t_s / 0.23) ** 0.7
    rail = make_pink_noise(n_slide, rng) * env_s
    rail = formant_filter(rail, [(620, 140, 0.9), (1480, 260, 0.7), (3100, 450, 0.45)])
    out = mix_at(out, rail, 0.015, 0.55)

    # 3. Drawer stop mechanical bump at 0.22s
    n_stop = int(SR * 0.06)
    t_st = np.arange(n_stop) / SR
    stop = (np.sin(2 * np.pi * 165 * t_st) + 0.5 * rng.standard_normal(n_stop)) * np.exp(-t_st / 0.014)
    stop = butter_filter(stop, 1200.0, btype="low", order=2)
    out = mix_at(out, stop, 0.21, 0.7)

    # 4. Crisp brass cash-register bell ("ding!") at 0.055s
    n_bell = int(SR * 0.62)
    t_b = np.arange(n_bell) / SR
    bell = np.zeros(n_bell)
    # Inharmonic brass dome partials
    for freq, amp, tau in [
        (2093.0, 1.00, 0.22),
        (4186.0, 0.55, 0.14),
        (5630.0, 0.32, 0.09),
        (7810.0, 0.18, 0.05),
    ]:
        bell += amp * np.sin(2 * np.pi * freq * t_b) * np.exp(-t_b / tau)
    bell = fade_edges(bell, fade_in_ms=1.2, fade_out_ms=20.0)
    out = mix_at(out, bell, 0.055, 0.85)

    # 5. Subtle coin rattle inside drawer from Kenney CC0
    coins = load_kenney(kenney_root, "rpg-audio", "handleCoins.ogg")
    coins = normalize_peak(trim_silence(coins), -6.0)
    out = mix_at(out, coins[: int(SR * 0.22)], 0.09, 0.22)

    return add_room_reverb(out, rt60=0.35, wet=0.14, predelay_ms=5.0, seed=202)


def synth_till_close() -> np.ndarray:
    rng = np.random.default_rng(203)
    out = np.zeros(int(SR * 0.42), dtype=np.float64)
    # Sliding rail push in
    n_slide = int(SR * 0.20)
    t_s = np.arange(n_slide) / SR
    env_s = np.sin(np.pi * t_s / 0.20) ** 0.8
    rail = make_pink_noise(n_slide, rng) * env_s
    rail = formant_filter(rail, [(520, 140, 1.0), (1320, 240, 0.65), (2750, 420, 0.35)])
    out = mix_at(out, rail, 0.0, 0.65)
    # Firm metal drawer latch thud + click
    n_thud = int(SR * 0.14)
    t_th = np.arange(n_thud) / SR
    thud = (
        0.9 * np.sin(2 * np.pi * (125 * np.exp(-t_th * 12) + 55) * t_th) * np.exp(-t_th / 0.032)
        + 0.45 * rng.standard_normal(n_thud) * np.exp(-t_th / 0.015)
    )
    thud = butter_filter(thud, 2200.0, btype="low", order=2)
    latch = butter_filter(rng.standard_normal(int(SR * 0.03)) * np.exp(-np.arange(int(SR * 0.03)) / (SR * 0.006)), (1400, 5800), btype="band", order=2)
    out = mix_at(out, thud, 0.16, 1.0)
    out = mix_at(out, latch, 0.175, 0.6)
    return add_room_reverb(out, rt60=0.32, wet=0.14, predelay_ms=5.0, seed=204)


def synth_card_key() -> np.ndarray:
    rng = np.random.default_rng(210)
    # Soft rubber keypad press + crisp 1860 Hz terminal beep
    n_c = int(SR * 0.018)
    press = butter_filter(rng.standard_normal(n_c) * np.exp(-np.arange(n_c) / (SR * 0.004)), (400, 2400), btype="band", order=2)
    beep = piezo_tone(1860.0, 0.048, harmonics=(1.0, 0.10, 0.04), attack_ms=1.5, release_ms=6.0)
    out = np.zeros(int(SR * 0.075))
    out = mix_at(out, press, 0.0, 0.38)
    out = mix_at(out, beep, 0.006, 0.95)
    return add_room_reverb(out, rt60=0.22, wet=0.10, predelay_ms=3.0, seed=211)


def synth_card_approved() -> np.ndarray:
    # Friendly EMV contactless approval: rising 3-note chime (C6, E6, G6)
    out = np.zeros(int(SR * 0.46))
    for i, (f, d) in enumerate([(1046.5, 0.085), (1318.5, 0.085), (1568.0, 0.17)]):
        tone = piezo_tone(f, d, harmonics=(1.0, 0.16, 0.05), attack_ms=2.0, release_ms=18.0)
        out = mix_at(out, tone, i * 0.095, 0.9)
    out = butter_filter(out, 6500.0, btype="low", order=2)
    return add_room_reverb(out, rt60=0.30, wet=0.15, predelay_ms=4.0, seed=212)


def synth_card_declined() -> np.ndarray:
    # Descending two-tone EMV error buzz (480 Hz -> 310 Hz)
    t1 = piezo_tone(480.0, 0.13, harmonics=(1.0, 0.42, 0.25, 0.12), attack_ms=2.5, release_ms=10.0)
    t2 = piezo_tone(310.0, 0.22, harmonics=(1.0, 0.48, 0.28, 0.14), attack_ms=2.5, release_ms=18.0)
    out = np.zeros(int(SR * 0.44))
    out = mix_at(out, t1, 0.0, 0.9)
    out = mix_at(out, t2, 0.16, 1.0)
    out = butter_filter(out, (200.0, 3400.0), btype="band", order=2)
    return add_room_reverb(out, rt60=0.28, wet=0.14, predelay_ms=4.0, seed=213)


def synth_receipt_print() -> np.ndarray:
    rng = np.random.default_rng(220)
    # 0.72s thermal stepper motor feed + paper glide, then crisp tear at 0.76s
    dur_feed = 0.68
    n_f = int(SR * dur_feed)
    t = np.arange(n_f) / SR
    # Stepper buzz: modulated 460 Hz / 920 Hz pulses with brief line pauses
    stepper = (
        0.55 * np.sin(2 * np.pi * 465.0 * t)
        + 0.35 * np.sin(2 * np.pi * 930.0 * t + 0.4)
        + 0.20 * np.sin(2 * np.pi * 1395.0 * t)
    )
    # Line-by-line thermal print rhythm
    cadence = 0.55 + 0.45 * np.clip(np.sin(2 * np.pi * 11.5 * t) * 1.6, -0.3, 1.0)
    motor = stepper * cadence * adsr(n_f, 0.02, 0.05, 0.85, 0.05)
    motor = butter_filter(motor, (380.0, 3800.0), btype="band", order=2)
    paper_feed = butter_filter(rng.standard_normal(n_f), (1800.0, 6800.0), btype="band", order=2) * cadence * 0.28

    # Crisp serrated paper tear at end
    n_tear = int(SR * 0.16)
    t_tr = np.arange(n_tear) / SR
    tear_env = np.sin(np.pi * t_tr / 0.16) ** 0.65 * (0.65 + 0.35 * np.sin(2 * np.pi * 75 * t_tr))
    tear = butter_filter(rng.standard_normal(n_tear), (1600.0, 9500.0), btype="band", order=2) * tear_env

    out = np.zeros(int(SR * 1.02))
    out = mix_at(out, motor + paper_feed, 0.0, 0.75)
    out = mix_at(out, tear, 0.74, 1.05)
    return add_room_reverb(out, rt60=0.28, wet=0.14, predelay_ms=4.0, seed=221)


def synth_door_chime() -> np.ndarray:
    # Warm supermarket entrance two-tone chime: E5 (659.25 Hz) -> C5 (523.25 Hz)
    def chime_bar(freq: float, dur_s: float) -> np.ndarray:
        n = int(SR * dur_s)
        t = np.arange(n) / SR
        s = (
            1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.42)
            + 0.32 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t / 0.20)
            + 0.14 * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-t / 0.11)
            + 0.06 * np.sin(2 * np.pi * freq * 4.98 * t) * np.exp(-t / 0.05)
        )
        return fade_edges(s, fade_in_ms=3.0, fade_out_ms=30.0)

    out = np.zeros(int(SR * 1.45))
    out = mix_at(out, chime_bar(659.25, 0.95), 0.0, 0.95)
    out = mix_at(out, chime_bar(523.25, 1.15), 0.27, 0.95)
    return add_room_reverb(out, rt60=0.55, wet=0.24, predelay_ms=8.0, seed=230)


def synth_door_slide(opening: bool) -> np.ndarray:
    rng = np.random.default_rng(231 if opening else 232)
    dur = 0.92 if opening else 0.96
    n = int(SR * dur)
    t = np.arange(n) / SR
    vel = np.sin(np.pi * t / dur) ** 0.75
    # DC drive motor whine subtly pitched by speed
    base_f = 185.0 if opening else 168.0
    freq_t = base_f + 42.0 * vel
    phase = 2.0 * np.pi * np.cumsum(freq_t) / SR
    motor = (0.35 * np.sin(phase) + 0.15 * np.sin(2.0 * phase)) * vel
    # Rubber rollers on aluminium track
    track = make_pink_noise(n, rng) * vel
    track = formant_filter(track, [(240, 90, 1.0), (680, 180, 0.75), (1650, 380, 0.35)])
    sig = motor * 0.45 + track * 0.75
    if opening:
        # Soft rubber unlatch click at start
        c = butter_filter(rng.standard_normal(int(SR * 0.03)) * np.exp(-np.arange(int(SR * 0.03)) / (SR * 0.008)), 950.0, btype="low", order=2)
        sig = mix_at(sig, c, 0.01, 0.55)
    else:
        # Cushioned rubber gasket close bump at end
        n_b = int(SR * 0.11)
        tb = np.arange(n_b) / SR
        bump = (0.85 * np.sin(2 * np.pi * 88.0 * tb) + 0.35 * rng.standard_normal(n_b)) * np.exp(-tb / 0.025)
        bump = butter_filter(bump, 600.0, btype="low", order=2)
        sig = mix_at(sig, bump, dur - 0.12, 0.85)
    sig = fade_edges(sig, fade_in_ms=10.0, fade_out_ms=25.0)
    return add_room_reverb(sig, rt60=0.45, wet=0.18, predelay_ms=7.0, seed=233)


def synth_cart_roll_loop() -> np.ndarray:
    """Seamless mono rolling shopping cart on supermarket tile floor (~6.0 s)."""
    rng = np.random.default_rng(240)
    dur = 7.5  # will crossfade 1.5s -> 6.0s exact seamless loop
    n = int(SR * dur)
    t = np.arange(n) / SR

    # Continuous caster rumble on hard floor
    rumble = make_brown_noise(n, rng)
    rumble = butter_filter(rumble, (45.0, 420.0), btype="band", order=2)
    # Higher caster bearing hiss
    bearing = make_pink_noise(n, rng)
    bearing = butter_filter(bearing, (600.0, 2600.0), btype="band", order=2) * 0.22
    # Subtle amplitude modulation as wheels turn
    wheel_mod = 0.85 + 0.15 * np.sin(2 * np.pi * 3.5 * t)

    sig = rumble * wheel_mod + bearing * wheel_mod

    # Periodic tile grout-line bumps (walking speed ~1.3 m/s across 0.45 m tiles -> ~2.9 Hz)
    # Two axles offset by ~0.18s
    tile_interval = 0.34
    k = 0
    while k * tile_interval < dur - 0.1:
        for axle_offset, amp in [(0.0, 0.42), (0.14, 0.30)]:
            t0 = k * tile_interval + axle_offset + rng.uniform(-0.012, 0.012)
            if 0.02 < t0 < dur - 0.08:
                nb = int(SR * 0.045)
                tb = np.arange(nb) / SR
                bump = (np.sin(2 * np.pi * rng.uniform(115, 145) * tb) + 0.4 * rng.standard_normal(nb)) * np.exp(-tb / 0.011)
                bump = butter_filter(bump, (70.0, 950.0), btype="band", order=2)
                sig = mix_at(sig, bump, t0, amp)
                # Subtle wire basket metallic rattle on every other bump
                if rng.random() < 0.55:
                    nr = int(SR * 0.06)
                    tr = np.arange(nr) / SR
                    f_wire = rng.uniform(2200.0, 3400.0)
                    rattle = (
                        np.sin(2 * np.pi * f_wire * tr) * 0.6
                        + np.sin(2 * np.pi * f_wire * 1.41 * tr) * 0.4
                    ) * np.exp(-tr / 0.014)
                    sig = mix_at(sig, rattle, t0 + 0.004, 0.09)
        k += 1

    sig = make_seamless_loop(sig, crossfade_sec=1.5, sr=SR)
    return sig


def synth_fridge_door(opening: bool, kenney_root: Path) -> np.ndarray:
    rng = np.random.default_rng(250 if opening else 251)
    if opening:
        out = np.zeros(int(SR * 0.52))
        # Magnetic rubber seal suction peel (filtered noise + rising pop)
        n_s = int(SR * 0.14)
        ts = np.arange(n_s) / SR
        seal = make_pink_noise(n_s, rng) * np.sin(np.pi * ts / 0.14)
        seal = formant_filter(seal, [(380, 110, 1.0), (1150, 260, 0.7), (2600, 450, 0.3)])
        # Subtle handle latch from Kenney
        latch = normalize_peak(trim_silence(load_kenney(kenney_root, "rpg-audio", "metalLatch.ogg")), -6.0)
        # Cool air subtle whoosh
        n_w = int(SR * 0.28)
        tw = np.arange(n_w) / SR
        whoosh = butter_filter(make_pink_noise(n_w, rng), (250.0, 1400.0), btype="band", order=2) * np.sin(np.pi * tw / 0.28)
        out = mix_at(out, latch[: int(SR * 0.12)], 0.0, 0.55)
        out = mix_at(out, seal, 0.02, 0.95)
        out = mix_at(out, whoosh, 0.09, 0.35)
    else:
        out = np.zeros(int(SR * 0.46))
        # Cushioned heavy glass door close + rubber magnetic seal thump
        n_w = int(SR * 0.14)
        tw = np.arange(n_w) / SR
        swing = butter_filter(make_pink_noise(n_w, rng), (150.0, 800.0), btype="band", order=2) * (tw / 0.14)
        n_th = int(SR * 0.18)
        tth = np.arange(n_th) / SR
        thump = (
            1.0 * np.sin(2 * np.pi * (95 * np.exp(-tth * 14) + 48) * tth) * np.exp(-tth / 0.036)
            + 0.35 * np.sin(2 * np.pi * 240 * tth) * np.exp(-tth / 0.018)
            + 0.25 * rng.standard_normal(n_th) * np.exp(-tth / 0.012)
        )
        thump = butter_filter(thump, 1100.0, btype="low", order=2)
        # Subtle glass rattle resonance
        glass = np.sin(2 * np.pi * 890 * tth) * np.exp(-tth / 0.025) * 0.12
        out = mix_at(out, swing, 0.0, 0.32)
        out = mix_at(out, thump + glass, 0.12, 1.0)
    return add_room_reverb(out, rt60=0.35, wet=0.14, predelay_ms=5.0, seed=252)


def synth_freezer_lid_slide() -> np.ndarray:
    rng = np.random.default_rng(255)
    dur = 0.62
    n = int(SR * dur)
    t = np.arange(n) / SR
    vel = np.sin(np.pi * t / dur) ** 0.7
    # Frosty glass-on-aluminium slide
    slide = make_pink_noise(n, rng) * vel
    slide = formant_filter(slide, [(420, 140, 0.8), (1550, 320, 0.9), (4200, 900, 0.55)])
    # Soft stop click at end
    n_st = int(SR * 0.05)
    tst = np.arange(n_st) / SR
    stop = (0.7 * np.sin(2 * np.pi * 170 * tst) + 0.5 * rng.standard_normal(n_st)) * np.exp(-tst / 0.012)
    stop = butter_filter(stop, 1800.0, btype="low", order=2)
    out = mix_at(slide, stop, dur - 0.06, 0.85)
    return add_room_reverb(out, rt60=0.32, wet=0.14, predelay_ms=5.0, seed=256)


def synth_price_gun(kenney_root: Path) -> np.ndarray:
    rng = np.random.default_rng(260)
    out = np.zeros(int(SR * 0.24))
    # Crisp plastic trigger squeeze + spring snap + sticker slap
    click = normalize_peak(trim_silence(load_kenney(kenney_root, "ui-audio", "switch12.ogg")), -4.0)
    n_sp = int(SR * 0.035)
    tsp = np.arange(n_sp) / SR
    snap = (
        0.7 * rng.standard_normal(n_sp) * np.exp(-tsp / 0.005)
        + 0.45 * np.sin(2 * np.pi * 1950 * tsp) * np.exp(-tsp / 0.008)
    )
    snap = butter_filter(snap, (700.0, 6800.0), btype="band", order=2)
    n_slap = int(SR * 0.04)
    tsl = np.arange(n_slap) / SR
    slap = butter_filter(rng.standard_normal(n_slap) * np.exp(-tsl / 0.009), (260.0, 2200.0), btype="band", order=2)
    out = mix_at(out, click[: int(SR * 0.06)], 0.0, 0.75)
    out = mix_at(out, snap, 0.042, 0.95)
    out = mix_at(out, slap, 0.088, 0.7)
    return add_room_reverb(out, rt60=0.25, wet=0.12, predelay_ms=4.0, seed=261)


def synth_notification() -> np.ndarray:
    # Modern friendly warm marimba/bell two-note smartphone ping (G5 -> C6)
    def note(freq: float, dur_s: float) -> np.ndarray:
        n = int(SR * dur_s)
        t = np.arange(n) / SR
        s = (
            1.0 * np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.16)
            + 0.25 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t / 0.08)
            + 0.08 * np.sin(2 * np.pi * freq * 3.98 * t) * np.exp(-t / 0.035)
        )
        return fade_edges(s, fade_in_ms=2.0, fade_out_ms=15.0)

    out = np.zeros(int(SR * 0.52))
    out = mix_at(out, note(783.99, 0.30), 0.0, 0.85)
    out = mix_at(out, note(1046.50, 0.38), 0.10, 1.0)
    return add_room_reverb(out, rt60=0.35, wet=0.18, predelay_ms=5.0, seed=270)


def synth_money_in(kenney_root: Path) -> np.ndarray:
    # Warm satisfying coin shimmer + harmonic sparkle (B5 -> E6)
    coins = normalize_peak(trim_silence(load_kenney(kenney_root, "rpg-audio", "handleCoins2.ogg")), -5.0)
    out = np.zeros(int(SR * 0.56))
    out = mix_at(out, coins[: int(SR * 0.24)], 0.0, 0.45)
    for start, f in [(0.02, 987.77), (0.10, 1318.51)]:
        n = int(SR * 0.40)
        t = np.arange(n) / SR
        s = (
            1.0 * np.sin(2 * np.pi * f * t) * np.exp(-t / 0.18)
            + 0.28 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t / 0.09)
            + 0.10 * np.sin(2 * np.pi * f * 3.0 * t) * np.exp(-t / 0.05)
        )
        out = mix_at(out, fade_edges(s, 2.0, 20.0), start, 0.85)
    return add_room_reverb(out, rt60=0.40, wet=0.18, predelay_ms=6.0, seed=271)


def synth_level_up() -> np.ndarray:
    # Warm, joyful ascending Cmaj9 arpeggio (C5-E5-G5-B5-D6-C6 chord bloom)
    notes = [
        (0.00, 523.25, 0.45, 0.70),
        (0.09, 659.25, 0.45, 0.75),
        (0.18, 783.99, 0.55, 0.82),
        (0.27, 987.77, 0.65, 0.80),
        (0.37, 1046.50, 0.95, 1.00),
        (0.37, 1318.51, 0.85, 0.55),
        (0.37, 1567.98, 0.80, 0.42),
    ]
    out = np.zeros(int(SR * 1.50))
    for st, freq, dur_s, gain in notes:
        n = int(SR * dur_s)
        t = np.arange(n) / SR
        s = (
            1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-t / (dur_s * 0.42))
            + 0.30 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t / (dur_s * 0.20))
            + 0.10 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t / (dur_s * 0.10))
        )
        out = mix_at(out, fade_edges(s, 3.0, 35.0), st, gain)
    return add_room_reverb(out, rt60=0.65, wet=0.25, predelay_ms=9.0, seed=272)


def synth_truck_arrive() -> np.ndarray:
    rng = np.random.default_rng(280)
    dur = 2.6
    n = int(SR * dur)
    t = np.arange(n) / SR
    # Diesel engine deceleration from ~58 Hz down to ~36 Hz idle
    rpm_f = 35.0 + 24.0 * np.exp(-t / 0.85)
    phase = 2.0 * np.pi * np.cumsum(rpm_f) / SR
    engine = (
        0.75 * np.sin(phase)
        + 0.55 * np.sin(2 * phase + 0.3)
        + 0.35 * np.sin(3 * phase + 0.7)
        + 0.18 * np.sin(4 * phase)
    )
    # Diesel clatter/rumble noise
    clatter = butter_filter(make_brown_noise(n, rng), (40.0, 340.0), btype="band", order=2)
    env_eng = adsr(n, 0.45, 0.4, 0.65, 0.55)
    sig = (engine * 0.55 + clatter * 0.65) * env_eng

    # Pneumatic air-brake hiss at 1.45s
    n_air = int(SR * 0.52)
    ta = np.arange(n_air) / SR
    air_env = (1.0 - np.exp(-ta / 0.025)) * np.exp(-ta / 0.15)
    air = butter_filter(rng.standard_normal(n_air), (1400.0, 7600.0), btype="band", order=2) * air_env
    sig = mix_at(sig, air, 1.42, 0.85)
    sig = fade_edges(sig, 30.0, 80.0)
    return add_room_reverb(sig, rt60=0.50, wet=0.16, predelay_ms=10.0, seed=281)


def synth_truck_reverse_beep() -> np.ndarray:
    rng = np.random.default_rng(282)
    dur = 2.35
    n = int(SR * dur)
    t = np.arange(n) / SR
    # Subtle outdoor diesel idle underneath
    idle = (0.5 * np.sin(2 * np.pi * 38 * t) + 0.3 * np.sin(2 * np.pi * 76 * t)) + 0.35 * butter_filter(make_brown_noise(n, rng), (40, 240), btype="band", order=2)
    out = idle * 0.18 * adsr(n, 0.12, 0.1, 0.9, 0.25)

    # 3 classic 1120 Hz truck backup-alarm pulses (0.35s on / 0.38s off)
    for k in range(3):
        beep = piezo_tone(1120.0, 0.33, harmonics=(1.0, 0.38, 0.22, 0.10), attack_ms=4.0, release_ms=12.0)
        beep = butter_filter(beep, (750.0, 4800.0), btype="band", order=2)
        out = mix_at(out, beep, 0.08 + k * 0.72, 0.92)
    return add_room_reverb(out, rt60=0.45, wet=0.22, predelay_ms=12.0, seed=283)


def synth_mop() -> np.ndarray:
    rng = np.random.default_rng(290)
    # Two-stroke wet mop swish on smooth floor tile
    out = np.zeros(int(SR * 0.82))
    for st, d_s, f_start, f_end, gain in [
        (0.00, 0.34, 420.0, 1250.0, 0.95),
        (0.39, 0.34, 1100.0, 480.0, 0.85),
    ]:
        n = int(SR * d_s)
        t = np.arange(n) / SR
        env = np.sin(np.pi * t / d_s) ** 0.8
        noise = make_pink_noise(n, rng)
        # Sweep formant slightly via time-varying blend of two filtered bands
        lo = butter_filter(noise, (260.0, 950.0), btype="band", order=2)
        hi = butter_filter(noise, (900.0, 3800.0), btype="band", order=2)
        w = np.linspace(0.2, 0.85, n) if f_end > f_start else np.linspace(0.85, 0.2, n)
        swish = (lo * (1.0 - w) + hi * w) * env
        # Wet squelch micro-bubbles
        droplets = butter_filter(rng.standard_normal(n) * (rng.random(n) > 0.996), (1200.0, 4800.0), btype="band", order=2) * env * 1.4
        out = mix_at(out, swish + droplets * 0.35, st, gain)
    return add_room_reverb(out, rt60=0.35, wet=0.16, predelay_ms=5.0, seed=291)


def synth_spill() -> np.ndarray:
    rng = np.random.default_rng(292)
    out = np.zeros(int(SR * 0.95))
    # Main liquid splash impact
    n_spl = int(SR * 0.38)
    ts = np.arange(n_spl) / SR
    env = (1.0 - np.exp(-ts / 0.008)) * np.exp(-ts / 0.11)
    body = butter_filter(make_pink_noise(n_spl, rng), (220.0, 2600.0), btype="band", order=2) * env
    spray = butter_filter(rng.standard_normal(n_spl), (2000.0, 7500.0), btype="band", order=2) * np.exp(-ts / 0.08) * 0.55
    # Low wet plop
    plop = np.sin(2 * np.pi * (140 + 260 * (1.0 - np.exp(-ts / 0.04))) * ts) * np.exp(-ts / 0.045) * 0.45
    out = mix_at(out, body + spray + plop, 0.0, 1.0)

    # Secondary splatter droplets (resonant bubbles popping with upward pitch chirp!)
    for i in range(18):
        t0 = 0.04 + rng.exponential(0.18)
        if t0 > 0.80:
            continue
        nd = int(SR * 0.045)
        td = np.arange(nd) / SR
        f0 = rng.uniform(550.0, 1900.0)
        f_t = f0 * (1.0 + 0.55 * (td / 0.045))
        drop = np.sin(2 * np.pi * np.cumsum(f_t) / SR) * np.exp(-td / 0.011)
        out = mix_at(out, drop, t0, rng.uniform(0.12, 0.32))
    return add_room_reverb(out, rt60=0.40, wet=0.18, predelay_ms=6.0, seed=293)


def synth_box_cardboard_layer(base_clip: np.ndarray, seed: int, hollow_hz: float = 165.0) -> np.ndarray:
    """Layer hollow cardboard resonance onto a Kenney impact clip for authentic box drops."""
    rng = np.random.default_rng(seed)
    n = max(base_clip.size, int(SR * 0.24))
    t = np.arange(n) / SR
    thump = (
        np.sin(2 * np.pi * hollow_hz * t) * np.exp(-t / 0.032)
        + 0.45 * np.sin(2 * np.pi * hollow_hz * 1.62 * t) * np.exp(-t / 0.020)
        + 0.35 * butter_filter(rng.standard_normal(n), (180.0, 950.0), btype="band", order=2) * np.exp(-t / 0.028)
    )
    out = np.zeros(n)
    out = mix_at(out, normalize_peak(trim_silence(base_clip), -4.0), 0.0, 0.72)
    out = mix_at(out, thump, 0.0, 0.60)
    return add_room_reverb(out, rt60=0.34, wet=0.14, predelay_ms=5.0, seed=seed)


def synth_box_open(kenney_root: Path) -> np.ndarray:
    rng = np.random.default_rng(301)
    # Tape rip + cardboard flap fold open (layered with Kenney cards-pack-open-1)
    kclip = normalize_peak(trim_silence(load_kenney(kenney_root, "casino-audio", "cards-pack-open-1.ogg")), -5.0)
    n_rip = int(SR * 0.24)
    t = np.arange(n_rip) / SR
    env = np.sin(np.pi * t / 0.24) ** 0.65 * (0.7 + 0.3 * np.sin(2 * np.pi * 62 * t))
    rip = butter_filter(rng.standard_normal(n_rip), (950.0, 5800.0), btype="band", order=2) * env
    # Flap pop
    n_f = int(SR * 0.14)
    tf = np.arange(n_f) / SR
    flap = formant_filter(make_pink_noise(n_f, rng) * np.exp(-tf / 0.045), [(220, 80, 1.0), (540, 160, 0.7)])
    out = np.zeros(int(SR * 0.50))
    out = mix_at(out, rip, 0.0, 0.85)
    out = mix_at(out, kclip[: int(SR * 0.28)], 0.14, 0.65)
    out = mix_at(out, flap, 0.24, 0.75)
    return add_room_reverb(out, rt60=0.30, wet=0.14, predelay_ms=4.0, seed=302)


def synth_box_flatten(kenney_root: Path) -> np.ndarray:
    rng = np.random.default_rng(303)
    kclip = normalize_peak(trim_silence(load_kenney(kenney_root, "rpg-audio", "bookClose.ogg")), -5.0)
    n_c = int(SR * 0.36)
    t = np.arange(n_c) / SR
    crease = make_pink_noise(n_c, rng) * (np.sin(np.pi * t / 0.36) ** 0.7) * (0.6 + 0.4 * np.sin(2 * np.pi * 19 * t))
    crease = formant_filter(crease, [(190, 80, 1.0), (490, 160, 0.8), (1350, 350, 0.45)])
    out = np.zeros(int(SR * 0.46))
    out = mix_at(out, crease, 0.0, 0.90)
    out = mix_at(out, kclip[: int(SR * 0.24)], 0.16, 0.65)
    return add_room_reverb(out, rt60=0.32, wet=0.14, predelay_ms=5.0, seed=304)


def synth_vocal_nonverbal(
    f0_start: float,
    f0_mid: float,
    f0_end: float,
    dur_s: float,
    formants: list[tuple[float, float, float]],
    breathiness: float = 0.18,
    nasal: bool = False,
    seed: int = 400,
) -> np.ndarray:
    """Natural-sounding non-verbal human vocalization via glottal harmonics + vocal-tract formants."""
    rng = np.random.default_rng(seed)
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur_s

    # Smooth quadratic pitch contour + subtle human vibrato/jitter
    f0 = (1 - u) ** 2 * f0_start + 2 * (1 - u) * u * f0_mid + u ** 2 * f0_end
    f0 *= 1.0 + 0.012 * np.sin(2 * np.pi * 5.2 * t + rng.uniform(0, 6.28))
    phase = 2.0 * np.pi * np.cumsum(f0) / SR

    # Soft glottal pulse wave (bandlimited sum of harmonics with ~-12 dB/oct rolloff)
    glottal = np.zeros(n, dtype=np.float64)
    for k in range(1, 18):
        amp = 1.0 / (k ** 1.45)
        glottal += amp * np.sin(k * phase + 0.15 * k)

    # Aspirated breath noise
    breath = butter_filter(rng.standard_normal(n), (500.0, 3400.0), btype="band", order=2) * breathiness
    src = glottal + breath

    # Vocal tract formant filtering
    voiced = formant_filter(src, formants)
    if nasal:
        # Soft labial/nasal murmur rolloff above 2 kHz
        voiced = butter_filter(voiced, 2100.0, btype="low", order=2)
    else:
        voiced = butter_filter(voiced, 3800.0, btype="low", order=2)

    env = adsr(n, attack_s=min(0.055, dur_s * 0.20), decay_s=dur_s * 0.25, sustain=0.72, release_s=min(0.11, dur_s * 0.30))
    voiced *= env
    return add_room_reverb(voiced, rt60=0.35, wet=0.16, predelay_ms=5.0, seed=seed + 1)


def synth_customer_hmm(idx: int) -> np.ndarray:
    if idx == 1:
        # Baritone thoughtful "hmm?" (slight rising tail)
        return synth_vocal_nonverbal(128.0, 122.0, 148.0, 0.42, [(290, 75, 1.0), (1150, 140, 0.45), (2450, 220, 0.22)], breathiness=0.14, nasal=True, seed=411)
    elif idx == 2:
        # Alto curious "mm-hm..." (gentle dip then rise)
        return synth_vocal_nonverbal(215.0, 195.0, 242.0, 0.46, [(320, 80, 1.0), (1320, 160, 0.45), (2680, 250, 0.22)], breathiness=0.16, nasal=True, seed=412)
    else:
        # Tenor pondering "uhh-hmm" (level, contemplative)
        return synth_vocal_nonverbal(162.0, 152.0, 146.0, 0.48, [(420, 90, 1.0), (1220, 150, 0.55), (2550, 240, 0.22)], breathiness=0.18, nasal=True, seed=413)


def synth_customer_happy(idx: int) -> np.ndarray:
    if idx == 1:
        # Two-syllable warm pleased "mm-hm!" (rising bright contour)
        s1 = synth_vocal_nonverbal(198.0, 210.0, 220.0, 0.14, [(330, 80, 1.0), (1350, 160, 0.45), (2650, 240, 0.2)], breathiness=0.14, nasal=True, seed=421)
        s2 = synth_vocal_nonverbal(230.0, 285.0, 265.0, 0.26, [(520, 95, 1.0), (1680, 180, 0.60), (2800, 250, 0.25)], breathiness=0.15, nasal=False, seed=422)
        out = np.zeros(int(SR * 0.48))
        out = mix_at(out, s1, 0.0, 0.78)
        out = mix_at(out, s2, 0.14, 1.0)
        return out
    else:
        # Warm baritone appreciative "ah~!" (open pleasant vowel)
        return synth_vocal_nonverbal(138.0, 172.0, 155.0, 0.38, [(640, 100, 1.0), (1180, 150, 0.65), (2500, 240, 0.25)], breathiness=0.16, nasal=False, seed=423)


def synth_customer_angry(idx: int) -> np.ndarray:
    rng = np.random.default_rng(430 + idx)
    if idx == 1:
        # Irritated nasal "hmpf!" — sharp breathy puff + short falling grunt
        n_p = int(SR * 0.11)
        tp = np.arange(n_p) / SR
        puff = butter_filter(rng.standard_normal(n_p), (900.0, 4200.0), btype="band", order=2) * np.exp(-tp / 0.032)
        grunt = synth_vocal_nonverbal(158.0, 132.0, 96.0, 0.26, [(480, 100, 1.0), (1120, 160, 0.55), (2400, 260, 0.25)], breathiness=0.28, nasal=True, seed=431)
        out = np.zeros(int(SR * 0.42))
        out = mix_at(out, puff, 0.0, 0.65)
        out = mix_at(out, grunt, 0.035, 1.0)
        return out
    else:
        # Frustrated exhale sigh "ugh..." (alto falling pitch + breathy exhale)
        sigh = synth_vocal_nonverbal(240.0, 192.0, 148.0, 0.44, [(560, 110, 1.0), (1240, 170, 0.55), (2650, 260, 0.24)], breathiness=0.34, nasal=False, seed=432)
        n_e = int(SR * 0.34)
        te = np.arange(n_e) / SR
        exhale = butter_filter(make_pink_noise(n_e, rng), (650.0, 3200.0), btype="band", order=2) * np.sin(np.pi * te / 0.34)
        out = mix_at(sigh, exhale, 0.06, 0.38)
        return out


# ---------------------------------------------------------------------------
# Master SFX build table (65 files)
# ---------------------------------------------------------------------------


def build_all_sfx(kenney_root: Path, out_dir: Path) -> Dict[str, dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    provenance: Dict[str, dict] = {}

    def save_sfx(
        name: str,
        y: np.ndarray,
        source_desc: str,
        author: str,
        url: str,
        licence: str,
        licence_url: str,
        is_loop: bool = False,
        do_trim: bool = True,
    ) -> None:
        y = to_mono(y)
        if not is_loop:
            y = remove_dc(y)
        if do_trim and not is_loop:
            y = trim_silence(y, thresh_db=-48.0, pad_start_ms=2.5, pad_end_ms=22.0, fade_in_ms=1.5, fade_out_ms=10.0)
        y = normalize_peak(y, target_dbfs=-3.0)
        dest = out_dir / f"{name}.ogg"
        write_ogg(y, dest, sr=SR, quality=6.0, mono=True)
        provenance[f"sfx/{name}"] = {
            "asset": source_desc,
            "author": author,
            "source_url": url,
            "licence": licence,
            "licence_url": licence_url,
            "local_path": f"assets/audio/sfx/{name}.ogg",
        }
        print(f"  [SFX] {name}.ogg ({len(y)/SR:.2f}s)")

    def save_synth(name: str, y: np.ndarray, desc: str, is_loop: bool = False) -> None:
        save_sfx(
            name,
            y,
            source_desc=f"Synthesised ({desc})",
            author="Antigravity (tools/audio/build_sfx.py)",
            url="tools/audio/build_sfx.py",
            licence="Project Original (CC0)",
            licence_url="https://creativecommons.org/publicdomain/zero/1.0/",
            is_loop=is_loop,
            do_trim=not is_loop,
        )

    def save_kenney(name: str, pack: str, fname: str, transform=None, note: str = "") -> None:
        y = load_kenney(kenney_root, pack, fname)
        if transform is not None:
            y = transform(y)
        pack_title, pack_url = KENNEY_META[pack]
        desc = f"{pack_title} ({fname})" + (f" — {note}" if note else "")
        save_sfx(
            name,
            y,
            source_desc=desc,
            author="Kenney",
            url=pack_url,
            licence="CC0 1.0",
            licence_url="https://creativecommons.org/publicdomain/zero/1.0/",
        )

    # Checkout & payment
    save_synth("scanner_beep", synth_scanner_beep(), "barcode laser scanner chirp")
    save_synth("scanner_beep_error", synth_scanner_beep_error(), "scanner error double buzz")
    save_sfx(
        "till_open",
        synth_till_open(kenney_root),
        "Synthesised till mechanism + bell layered with Kenney RPG Audio (handleCoins.ogg)",
        "Antigravity + Kenney",
        "https://kenney.nl/assets/rpg-audio",
        "CC0 1.0",
        "https://creativecommons.org/publicdomain/zero/1.0/",
    )
    save_synth("till_close", synth_till_close(), "cash register drawer slide & latch")

    save_kenney("coins_1", "rpg-audio", "handleCoins.ogg")
    save_kenney("coins_2", "rpg-audio", "handleCoins2.ogg")
    save_kenney(
        "coins_3",
        "casino-audio",
        "chips-collide-1.ogg",
        transform=lambda y: biquad_peak(butter_filter(y, 1200.0, "high", 2), 4200.0, 2.5, 5.0),
        note="metallic coin EQ",
    )

    save_kenney("notes_1", "casino-audio", "card-fan-1.ogg", note="banknote rustle")
    save_kenney("notes_2", "rpg-audio", "bookFlip2.ogg", note="banknote snap")

    save_synth("card_key", synth_card_key(), "card terminal keypad tone")
    save_synth("card_approved", synth_card_approved(), "card terminal approved chime")
    save_synth("card_declined", synth_card_declined(), "card terminal declined tone")
    save_synth("receipt_print", synth_receipt_print(), "thermal receipt printer & tear")

    # Doors
    save_synth("door_chime", synth_door_chime(), "automatic store entrance chime")
    save_synth("door_slide_open", synth_door_slide(True), "sliding glass door motor open")
    save_synth("door_slide_close", synth_door_slide(False), "sliding glass door motor close")

    # Cardboard boxes
    save_kenney("box_pickup_1", "rpg-audio", "bookPlace1.ogg", note="cardboard grab")
    save_kenney("box_pickup_2", "rpg-audio", "cloth2.ogg", transform=lambda y: biquad_peak(y, 260.0, 1.4, 4.5), note="cardboard shift")
    for i, fn in enumerate(["impactSoft_heavy_000.ogg", "impactSoft_heavy_001.ogg", "impactSoft_heavy_002.ogg"], start=1):
        y_k = load_kenney(kenney_root, "impact-sounds", fn)
        y_box = synth_box_cardboard_layer(y_k, seed=310 + i, hollow_hz=150.0 + i * 12.0)
        save_sfx(
            f"box_drop_{i}",
            y_box,
            f"Kenney Impact Sounds ({fn}) layered with cardboard resonance",
            "Kenney + Antigravity",
            "https://kenney.nl/assets/impact-sounds",
            "CC0 1.0",
            "https://creativecommons.org/publicdomain/zero/1.0/",
        )
    save_sfx(
        "box_open",
        synth_box_open(kenney_root),
        "Synthesised tape rip + Kenney Casino Audio (cards-pack-open-1.ogg)",
        "Antigravity + Kenney",
        "https://kenney.nl/assets/casino-audio",
        "CC0 1.0",
        "https://creativecommons.org/publicdomain/zero/1.0/",
    )
    save_sfx(
        "box_flatten",
        synth_box_flatten(kenney_root),
        "Synthesised cardboard fold + Kenney RPG Audio (bookClose.ogg)",
        "Antigravity + Kenney",
        "https://kenney.nl/assets/rpg-audio",
        "CC0 1.0",
        "https://creativecommons.org/publicdomain/zero/1.0/",
    )

    # Items (1: can, 2: bottle, 3: box, 4: bag)
    save_kenney("item_place_1", "impact-sounds", "impactMetal_light_000.ogg", note="can on shelf")
    save_kenney("item_place_2", "impact-sounds", "impactGlass_light_001.ogg", note="bottle on shelf")
    save_kenney("item_place_3", "rpg-audio", "bookPlace2.ogg", note="cardboard box on shelf")
    save_kenney(
        "item_place_4",
        "rpg-audio",
        "cloth1.ogg",
        transform=lambda y: biquad_peak(y, 3800.0, 1.5, 5.5),
        note="crinkly bag on shelf",
    )
    save_kenney("item_pick_1", "rpg-audio", "handleSmallLeather.ogg", note="item pickup")
    save_kenney("item_pick_2", "rpg-audio", "handleSmallLeather2.ogg", note="item pickup")

    # Basket & shopping cart
    save_kenney("basket_pickup", "rpg-audio", "metalPot2.ogg", transform=lambda y: butter_filter(y, 450.0, "high", 2), note="shopping basket handle clack")
    save_synth("cart_roll_loop", synth_cart_roll_loop(), "seamless shopping cart rolling on tiles", is_loop=True)

    # Footsteps (tile 1..5, concrete 1..5)
    for i in range(5):
        save_kenney(
            f"footstep_tile_{i+1}",
            "rpg-audio",
            f"footstep0{i}.ogg",
            transform=lambda y, s=500 + i: add_room_reverb(
                biquad_peak(butter_filter(y, 180.0, "high", 2), 2600.0, 1.4, 5.5),
                rt60=0.25,
                wet=0.14,
                predelay_ms=4.0,
                seed=s,
            ),
            note="hard tile EQ + store reflection",
        )
    for i in range(5):
        save_kenney(f"footstep_concrete_{i+1}", "impact-sounds", f"footstep_concrete_00{i}.ogg")

    # Cold fixtures & price gun
    save_sfx(
        "fridge_door_open",
        synth_fridge_door(True, kenney_root),
        "Synthesised rubber seal peel + Kenney RPG Audio (metalLatch.ogg)",
        "Antigravity + Kenney",
        "https://kenney.nl/assets/rpg-audio",
        "CC0 1.0",
        "https://creativecommons.org/publicdomain/zero/1.0/",
    )
    save_synth("fridge_door_close", synth_fridge_door(False, kenney_root), "fridge glass door cushioned close")
    save_synth("freezer_lid_slide", synth_freezer_lid_slide(), "chest freezer glass lid slide")
    save_sfx(
        "price_gun",
        synth_price_gun(kenney_root),
        "Synthesised label gun snap + Kenney UI Audio (switch12.ogg)",
        "Antigravity + Kenney",
        "https://kenney.nl/assets/ui-audio",
        "CC0 1.0",
        "https://creativecommons.org/publicdomain/zero/1.0/",
    )

    # UI & phone
    save_kenney("ui_click", "interface-sounds", "click_002.ogg")
    save_kenney("ui_hover", "ui-audio", "rollover2.ogg")
    save_kenney("ui_back", "interface-sounds", "back_001.ogg")
    save_kenney("phone_open", "interface-sounds", "maximize_006.ogg")
    save_kenney("phone_close", "interface-sounds", "minimize_006.ogg")
    save_synth("notification", synth_notification(), "warm two-note phone notification chime")
    save_sfx(
        "money_in",
        synth_money_in(kenney_root),
        "Synthesised positive chime + Kenney RPG Audio (handleCoins2.ogg)",
        "Antigravity + Kenney",
        "https://kenney.nl/assets/rpg-audio",
        "CC0 1.0",
        "https://creativecommons.org/publicdomain/zero/1.0/",
    )
    save_kenney("error_buzz", "interface-sounds", "error_006.ogg")
    save_synth("level_up", synth_level_up(), "ascending major-9th store level-up fanfare")

    # Delivery truck & cleaning
    save_synth("truck_arrive", synth_truck_arrive(), "delivery truck diesel idle & air brake")
    save_synth("truck_reverse_beep", synth_truck_reverse_beep(), "delivery truck reverse backup alarm")
    save_synth("mop", synth_mop(), "wet mop swish on tile floor")
    save_synth("spill", synth_spill(), "liquid splash and droplets")

    # Non-verbal customer vocals
    for i in range(1, 4):
        save_synth(f"customer_hmm_{i}", synth_customer_hmm(i), f"non-verbal formant vocal 'hmm' #{i}")
    for i in range(1, 3):
        save_synth(f"customer_happy_{i}", synth_customer_happy(i), f"non-verbal formant vocal happy #{i}")
    for i in range(1, 3):
        save_synth(f"customer_angry_{i}", synth_customer_angry(i), f"non-verbal formant vocal frustrated #{i}")

    return provenance


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Fresh Aisle SFX assets")
    parser.add_argument("--kenney-dir", type=Path, default=DEFAULT_KENNEY)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--meta-out", type=Path, default=None)
    args = parser.parse_args()

    prov = build_all_sfx(args.kenney_dir, args.out_dir)
    print(f"Built {len(prov)} SFX files.")
    if args.meta_out:
        args.meta_out.parent.mkdir(parents=True, exist_ok=True)
        args.meta_out.write_text(json.dumps(prov, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
