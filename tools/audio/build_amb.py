"""Build all 9 seamless stereo ambience loops for Fresh Aisle (stereo, 44.1 kHz, Vorbis q6).

Every loop is generated with extra tail length and folded via equal-power
crossfade so the wrap-around seam is completely click-free and spectrally smooth.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict

import numpy as np

from audio_utils import (
    SR,
    add_room_reverb,
    biquad_peak,
    butter_filter,
    formant_filter,
    make_brown_noise,
    make_pink_noise,
    make_seamless_loop,
    normalize_lufs,
    normalize_peak,
    read_audio,
    remove_dc,
    to_stereo,
    write_ogg,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "assets" / "audio" / "amb"
DEFAULT_OGA_RAIN = Path(
    "/Users/furkan/.gemini/antigravity-cli/brain/df719945-233c-44e9-81e6-7fd99e3d28c1/scratch/downloads/oga/rain"
)


def stereo_bed(n: int, rng: np.random.Generator, kind: str = "pink", width: float = 0.75) -> np.ndarray:
    gen = make_pink_noise if kind == "pink" else make_brown_noise
    mid = gen(n, rng)
    side = gen(n, rng)
    l = mid + width * side
    r = mid - width * side
    return np.column_stack([l, r]) / (1.0 + width)


def synth_store_hvac_loop(dur_s: float = 20.0, xf_s: float = 3.0) -> np.ndarray:
    rng = np.random.default_rng(1001)
    tot = dur_s + xf_s
    n = int(SR * tot)
    t = np.arange(n, dtype=np.float64) / SR

    # Broad warm ceiling diffuser airflow + low duct resonance
    air = stereo_bed(n, rng, "pink", width=0.65)
    air = butter_filter(air, (45.0, 950.0), btype="band", order=2)
    air = biquad_peak(air, 145.0, 2.2, 4.0)
    air = biquad_peak(air, 320.0, 2.5, 2.5)

    # Gentle blower rumble (brown noise)
    rumble = stereo_bed(n, rng, "brown", width=0.35)
    rumble = butter_filter(rumble, (30.0, 180.0), btype="band", order=2)

    # Very subtle 58/116 Hz fan motor purr (phase-locked to dur_s so loop seam is exact!)
    f_exact = round(58.0 * dur_s) / dur_s
    hum = (0.045 * np.sin(2 * np.pi * f_exact * t) + 0.025 * np.sin(2 * np.pi * 2 * f_exact * t))[:, None]

    # Slow natural air-pressure sway (exact integer cycles over dur_s)
    sway = (0.93 + 0.07 * np.sin(2 * np.pi * (2.0 / dur_s) * t))[:, None]

    sig = (air * 0.70 + rumble * 0.50) * sway + hum
    sig = make_seamless_loop(sig, crossfade_sec=xf_s, sr=SR)
    return sig


def synth_fluorescent_hum_loop(dur_s: float = 16.0, xf_s: float = 2.0) -> np.ndarray:
    rng = np.random.default_rng(1002)
    tot = dur_s + xf_s
    n = int(SR * tot)
    t = np.arange(n, dtype=np.float64) / SR

    # Exact-period 60 Hz mains + 120 Hz magnetic ballast fundamental + harmonics
    f0 = round(60.0 * dur_s) / dur_s
    buzz_l = np.zeros(n)
    buzz_r = np.zeros(n)
    harmonics = [
        (1, 0.25),
        (2, 1.00),  # 120 Hz dominant ballast hum
        (3, 0.22),
        (4, 0.42),  # 240 Hz
        (6, 0.20),  # 360 Hz
        (8, 0.09),  # 480 Hz
        (10, 0.05),
    ]
    for k, amp in harmonics:
        ph_l = rng.uniform(0, 2 * np.pi)
        ph_r = ph_l + rng.uniform(-0.35, 0.35)
        buzz_l += amp * np.sin(2 * np.pi * k * f0 * t + ph_l)
        buzz_r += amp * np.sin(2 * np.pi * k * f0 * t + ph_r)

    # Subtle plasma tube high-frequency hiss
    hiss = stereo_bed(n, rng, "pink", width=0.8)
    hiss = butter_filter(hiss, (2200.0, 7500.0), btype="band", order=2) * 0.045

    # Micro-flutter (exact integer cycles over dur_s)
    flut_l = 0.96 + 0.04 * np.sin(2 * np.pi * (3.0 / dur_s) * t)
    flut_r = 0.96 + 0.04 * np.sin(2 * np.pi * (4.0 / dur_s) * t + 1.1)

    sig = np.column_stack([buzz_l * flut_l, buzz_r * flut_r]) * 0.45 + hiss
    sig = butter_filter(sig, 6500.0, btype="low", order=2)
    sig = make_seamless_loop(sig, crossfade_sec=xf_s, sr=SR)
    return sig


def synth_fridge_hum_loop(dur_s: float = 18.0, xf_s: float = 2.5) -> np.ndarray:
    rng = np.random.default_rng(1003)
    tot = dur_s + xf_s
    n = int(SR * tot)
    t = np.arange(n, dtype=np.float64) / SR

    # Compressor drone (exact integer cycles over dur_s around 50 Hz / 100 Hz / 150 Hz)
    f0 = round(50.0 * dur_s) / dur_s
    comp_l = (
        0.95 * np.sin(2 * np.pi * f0 * t)
        + 0.72 * np.sin(2 * np.pi * 2 * f0 * t + 0.3)
        + 0.35 * np.sin(2 * np.pi * 3 * f0 * t + 0.9)
        + 0.16 * np.sin(2 * np.pi * 4 * f0 * t + 1.4)
        + 0.08 * np.sin(2 * np.pi * 6 * f0 * t)
    )
    comp_r = (
        0.95 * np.sin(2 * np.pi * f0 * t + 0.18)
        + 0.72 * np.sin(2 * np.pi * 2 * f0 * t + 0.55)
        + 0.35 * np.sin(2 * np.pi * 3 * f0 * t + 1.2)
        + 0.16 * np.sin(2 * np.pi * 4 * f0 * t + 1.8)
        + 0.08 * np.sin(2 * np.pi * 6 * f0 * t + 0.4)
    )
    # Cabinet panel resonance + cold evaporator fan air
    fan = stereo_bed(n, rng, "pink", width=0.55)
    fan = butter_filter(fan, (120.0, 1400.0), btype="band", order=2)
    fan = biquad_peak(fan, 210.0, 2.5, 4.5)

    # Very subtle liquid refrigerant hiss
    coolant = stereo_bed(n, rng, "pink", width=0.9)
    coolant = butter_filter(coolant, (1800.0, 5200.0), btype="band", order=2) * 0.06

    sig = np.column_stack([comp_l, comp_r]) * 0.42 + fan * 0.45 + coolant
    sig = make_seamless_loop(sig, crossfade_sec=xf_s, sr=SR)
    return sig


def synth_crowd_murmur_loop(busy: bool, dur_s: float = 24.0, xf_s: float = 3.5) -> np.ndarray:
    """Natural indistinct indoor supermarket shopper chatter via multi-voice formant beds."""
    rng = np.random.default_rng(1010 if not busy else 1011)
    tot = dur_s + xf_s
    n = int(SR * tot)
    t = np.arange(n, dtype=np.float64) / SR

    out = np.zeros((n, 2), dtype=np.float64)
    n_voices = 9 if not busy else 24

    # Vowel formant palettes (unintelligible conversational murmur)
    vowel_sets = [
        [(350, 90, 1.0), (1150, 180, 0.55), (2400, 280, 0.20)],
        [(520, 100, 1.0), (1450, 200, 0.55), (2550, 300, 0.22)],
        [(650, 110, 1.0), (1200, 180, 0.60), (2450, 280, 0.18)],
        [(430, 95, 1.0), (1850, 220, 0.50), (2650, 300, 0.20)],
    ]

    for v in range(n_voices):
        # Voice pitch (mix of male/female registers)
        base_f0 = rng.uniform(105.0, 245.0)
        # Slow pitch intonation curve
        p_mod = butter_filter(rng.standard_normal(n), 2.2, btype="low", order=2)
        p_mod /= np.std(p_mod) + 1e-9
        f0 = np.clip(base_f0 * (1.0 + 0.12 * p_mod), 80.0, 340.0)
        phase = 2.0 * np.pi * np.cumsum(f0) / SR

        # Soft glottal pulse + speech noise
        glottal = (
            np.sin(phase)
            + 0.55 * np.sin(2 * phase + 0.3)
            + 0.30 * np.sin(3 * phase + 0.7)
            + 0.18 * np.sin(4 * phase)
            + 0.10 * np.sin(5 * phase)
        )
        fric = butter_filter(rng.standard_normal(n), (1400.0, 4800.0), btype="band", order=2) * 0.22

        # Syllabic envelope (~3-5 Hz bursts) gated by phrase pauses (~0.3-0.7 Hz)
        syl = butter_filter(rng.standard_normal(n), rng.uniform(3.0, 5.2), btype="low", order=2)
        syl = np.clip((syl / (np.std(syl) + 1e-9)) * 0.7 + 0.25, 0.0, 1.2)
        phrase = butter_filter(rng.standard_normal(n), rng.uniform(0.25, 0.65), btype="low", order=2)
        phrase = np.clip((phrase / (np.std(phrase) + 1e-9)) * 0.8 + (0.05 if not busy else 0.35), 0.0, 1.0)
        env = syl * phrase

        formants = vowel_sets[v % len(vowel_sets)]
        voice = formant_filter((glottal + fric) * env, formants)
        # Distance muffling (indoor supermarket aisles absorb highs)
        dist_cut = rng.uniform(1200.0, 2600.0 if not busy else 3200.0)
        voice = butter_filter(voice, dist_cut, btype="low", order=2)
        voice /= np.std(voice) + 1e-9

        pan = rng.uniform(-0.85, 0.85)
        g_l = np.sqrt(0.5 * (1.0 - pan))
        g_r = np.sqrt(0.5 * (1.0 + pan))
        amp = rng.uniform(0.35, 1.0) / np.sqrt(n_voices)
        out[:, 0] += voice * g_l * amp
        out[:, 1] += voice * g_r * amp

    # Add warm supermarket room air bed & occasional distant soft footsteps/rustle
    air = stereo_bed(n, rng, "pink", width=0.7)
    air = butter_filter(air, (120.0, 1800.0), btype="band", order=2) * (0.14 if not busy else 0.22)
    out = out + air
    out = add_room_reverb(out, rt60=0.72, wet=0.35, predelay_ms=10.0, damping_hz=3000.0, seed=1015 if not busy else 1016)[:n]
    out = make_seamless_loop(out, crossfade_sec=xf_s, sr=SR)
    return out


def build_rain_roof_loop(oga_rain_dir: Path, dur_s: float = 20.0, xf_s: float = 3.0) -> np.ndarray:
    """Process Ylmir's CC0 OpenGameArt Rain (loopable) into warm indoor supermarket roof rain."""
    # Combine two rain textures from Ylmir's CC0 pack for rich stereo roof depth
    r1 = to_stereo(read_audio(oga_rain_dir / "1.ogg", target_sr=SR))
    r3 = to_stereo(read_audio(oga_rain_dir / "3.ogg", target_sr=SR))

    def tile_to(arr: np.ndarray, target_n: int) -> np.ndarray:
        reps = int(np.ceil(target_n / arr.shape[0])) + 1
        tiled = np.tile(arr, (reps, 1))
        return tiled[:target_n]

    tot_n = int(SR * (dur_s + xf_s))
    a = tile_to(r1, tot_n)
    b = tile_to(r3, tot_n)
    # Offset b slightly so layers stay decorrelated
    b = np.roll(b, int(SR * 2.3), axis=0)
    mix = 0.65 * a + 0.35 * b

    # Indoor metal-roof acoustic shaping: roll off harsh outdoor sizzle, add subtle ceiling drum resonance
    mix = butter_filter(mix, (65.0, 3400.0), btype="band", order=2)
    mix = biquad_peak(mix, 240.0, 1.4, 3.5)
    mix = biquad_peak(mix, 1100.0, 1.2, 2.0)
    mix = make_seamless_loop(mix, crossfade_sec=xf_s, sr=SR)
    return mix


def synth_street_day_loop(dur_s: float = 24.0, xf_s: float = 3.5) -> np.ndarray:
    rng = np.random.default_rng(1020)
    tot = dur_s + xf_s
    n = int(SR * tot)
    t = np.arange(n, dtype=np.float64) / SR

    # Distant city wash + gentle daytime breeze
    city = stereo_bed(n, rng, "brown", width=0.6)
    city = butter_filter(city, (40.0, 520.0), btype="band", order=2) * 0.55
    breeze = stereo_bed(n, rng, "pink", width=0.8)
    breeze = butter_filter(breeze, (180.0, 2200.0), btype="band", order=2) * (0.14 + 0.05 * np.sin(2 * np.pi * (2.0 / dur_s) * t))[:, None]
    out = city + breeze

    # Passing cars (5 smooth Doppler-like pans across stereo field)
    for k in range(5):
        t_center = 2.5 + k * (dur_s / 5.2) + rng.uniform(-0.8, 0.8)
        dur_pass = rng.uniform(3.2, 4.6)
        direction = 1.0 if k % 2 == 0 else -1.0
        dt = t - t_center
        env = np.exp(-0.5 * (dt / (dur_pass * 0.30)) ** 2)
        pan = np.clip(direction * (dt / (dur_pass * 0.45)), -0.95, 0.95)
        g_l = np.sqrt(0.5 * (1.0 - pan))
        g_r = np.sqrt(0.5 * (1.0 + pan))
        # Tire road noise + subtle engine tone with slight Doppler shift
        tire = butter_filter(make_pink_noise(n, rng), (180.0, 1500.0), btype="band", order=2)
        f_eng = rng.uniform(72.0, 105.0) * (1.0 - 0.12 * np.tanh(dt * 1.1))
        eng = 0.35 * np.sin(2 * np.pi * np.cumsum(f_eng) / SR)
        car = (tire * 0.8 + eng * 0.4) * env * rng.uniform(0.35, 0.65)
        out[:, 0] += car * g_l
        out[:, 1] += car * g_r

    # Gentle distant neighbourhood birdsong chirps
    for _ in range(11):
        t0 = rng.uniform(1.0, dur_s - 1.5)
        pan = rng.uniform(-0.8, 0.8)
        g_l, g_r = np.sqrt(0.5 * (1.0 - pan)), np.sqrt(0.5 * (1.0 + pan))
        for chirp_i in range(rng.integers(2, 4)):
            ts = t0 + chirp_i * rng.uniform(0.11, 0.17)
            nc = int(SR * rng.uniform(0.055, 0.09))
            tc = np.arange(nc) / SR
            f_start = rng.uniform(2800.0, 4600.0)
            f_end = f_start * rng.uniform(0.78, 1.28)
            f_t = np.linspace(f_start, f_end, nc)
            chirp = np.sin(2 * np.pi * np.cumsum(f_t) / SR) * np.sin(np.pi * tc / (nc / SR)) ** 1.4
            idx = int(ts * SR)
            if 0 <= idx and idx + nc < n:
                amp = rng.uniform(0.035, 0.075)
                out[idx : idx + nc, 0] += chirp * g_l * amp
                out[idx : idx + nc, 1] += chirp * g_r * amp

    out = make_seamless_loop(out, crossfade_sec=xf_s, sr=SR)
    return out


def synth_street_night_loop(dur_s: float = 24.0, xf_s: float = 3.5) -> np.ndarray:
    rng = np.random.default_rng(1021)
    tot = dur_s + xf_s
    n = int(SR * tot)
    t = np.arange(n, dtype=np.float64) / SR

    # Quiet night air + very distant urban low-end hum
    night_air = stereo_bed(n, rng, "brown", width=0.55)
    night_air = butter_filter(night_air, (35.0, 360.0), btype="band", order=2) * 0.45
    breeze = stereo_bed(n, rng, "pink", width=0.8)
    breeze = butter_filter(breeze, (200.0, 1600.0), btype="band", order=2) * (0.09 + 0.03 * np.sin(2 * np.pi * (1.0 / dur_s) * t))[:, None]
    out = night_air + breeze

    # 1 sparse, distant late-night car passing
    t_center = dur_s * 0.52
    dt = t - t_center
    env = np.exp(-0.5 * (dt / 1.8) ** 2)
    pan = np.clip(dt / 2.6, -0.9, 0.9)
    car = butter_filter(make_pink_noise(n, rng), (120.0, 950.0), btype="band", order=2) * env * 0.30
    out[:, 0] += car * np.sqrt(0.5 * (1.0 - pan))
    out[:, 1] += car * np.sqrt(0.5 * (1.0 + pan))

    # Subtle evening crickets in stereo (2 distinct frequencies & chirp rhythms)
    for f_cr, rate_hz, pan, amp in [(4180.0, 2.2, -0.65, 0.055), (4460.0, 1.85, 0.72, 0.045)]:
        # Exact periodic modulation over dur_s so loop seam stays smooth
        pulse_rate = round(rate_hz * dur_s) / dur_s
        carrier = np.sin(2 * np.pi * f_cr * t) + 0.25 * np.sin(2 * np.pi * (f_cr * 2.0) * t)
        chirp_env = np.clip(np.sin(2 * np.pi * pulse_rate * t), 0.0, 1.0) ** 3.5
        trem = 0.5 + 0.5 * np.sin(2 * np.pi * 42.0 * t)
        cricket = carrier * chirp_env * trem * amp
        out[:, 0] += cricket * np.sqrt(0.5 * (1.0 - pan))
        out[:, 1] += cricket * np.sqrt(0.5 * (1.0 + pan))

    out = make_seamless_loop(out, crossfade_sec=xf_s, sr=SR)
    return out


def synth_backroom_loop(dur_s: float = 20.0, xf_s: float = 3.0) -> np.ndarray:
    rng = np.random.default_rng(1030)
    tot = dur_s + xf_s
    n = int(SR * tot)
    t = np.arange(n, dtype=np.float64) / SR

    # Concrete stockroom enclosed tone: lower, drier, muffled distant store & boiler/compressor hum
    room = stereo_bed(n, rng, "brown", width=0.45)
    room = butter_filter(room, (32.0, 280.0), btype="band", order=2) * 0.65
    vent = stereo_bed(n, rng, "pink", width=0.50)
    vent = butter_filter(vent, (90.0, 620.0), btype="band", order=2) * 0.30

    f_hum = round(55.0 * dur_s) / dur_s
    hum_l = 0.22 * np.sin(2 * np.pi * f_hum * t) + 0.14 * np.sin(2 * np.pi * 2 * f_hum * t + 0.5)
    hum_r = 0.22 * np.sin(2 * np.pi * f_hum * t + 0.25) + 0.14 * np.sin(2 * np.pi * 2 * f_hum * t + 0.9)

    sig = room + vent + np.column_stack([hum_l, hum_r]) * 0.35
    sig = biquad_peak(sig, 115.0, 2.0, 3.0)
    sig = make_seamless_loop(sig, crossfade_sec=xf_s, sr=SR)
    return sig


def build_all_amb(oga_rain_dir: Path, out_dir: Path) -> Dict[str, dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    provenance: Dict[str, dict] = {}

    jobs = [
        ("store_hvac_loop", synth_store_hvac_loop(), -20.0, "Synthesised (supermarket HVAC airflow & duct hum)", "Antigravity (tools/audio/build_amb.py)", "tools/audio/build_amb.py", "Project Original (CC0)"),
        ("fluorescent_hum_loop", synth_fluorescent_hum_loop(), -22.0, "Synthesised (60/120 Hz fluorescent ballast hum)", "Antigravity (tools/audio/build_amb.py)", "tools/audio/build_amb.py", "Project Original (CC0)"),
        ("fridge_hum_loop", synth_fridge_hum_loop(), -20.0, "Synthesised (refrigeration compressor & fan hum)", "Antigravity (tools/audio/build_amb.py)", "tools/audio/build_amb.py", "Project Original (CC0)"),
        ("crowd_murmur_light_loop", synth_crowd_murmur_loop(False), -20.0, "Synthesised (light indoor shopper murmur bed)", "Antigravity (tools/audio/build_amb.py)", "tools/audio/build_amb.py", "Project Original (CC0)"),
        ("crowd_murmur_busy_loop", synth_crowd_murmur_loop(True), -18.0, "Synthesised (busy peak-hour shopper murmur bed)", "Antigravity (tools/audio/build_amb.py)", "tools/audio/build_amb.py", "Project Original (CC0)"),
        ("rain_roof_loop", build_rain_roof_loop(oga_rain_dir), -18.0, "Rain (loopable) (1.ogg + 3.ogg) shaped for indoor roof", "Ylmir (OpenGameArt) + Antigravity", "https://opengameart.org/content/rain-loopable", "CC0 1.0"),
        ("street_day_loop", synth_street_day_loop(), -20.0, "Synthesised (daytime neighbourhood traffic & birds)", "Antigravity (tools/audio/build_amb.py)", "tools/audio/build_amb.py", "Project Original (CC0)"),
        ("street_night_loop", synth_street_night_loop(), -22.0, "Synthesised (quiet nighttime street & crickets)", "Antigravity (tools/audio/build_amb.py)", "tools/audio/build_amb.py", "Project Original (CC0)"),
        ("backroom_loop", synth_backroom_loop(), -21.0, "Synthesised (enclosed concrete backroom tone)", "Antigravity (tools/audio/build_amb.py)", "tools/audio/build_amb.py", "Project Original (CC0)"),
    ]

    for name, y, target_lufs, desc, author, url, lic in jobs:
        y = to_stereo(y)
        y = normalize_lufs(y, sr=SR, target_lufs=target_lufs, true_peak_db=-3.0)
        dest = out_dir / f"{name}.ogg"
        write_ogg(y, dest, sr=SR, quality=6.0, mono=False)
        provenance[f"amb/{name}"] = {
            "asset": desc,
            "author": author,
            "source_url": url,
            "licence": lic,
            "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "local_path": f"assets/audio/amb/{name}.ogg",
        }
        print(f"  [AMB] {name}.ogg ({y.shape[0]/SR:.1f}s stereo, target {target_lufs} LUFS)")

    return provenance


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Fresh Aisle ambience loops")
    parser.add_argument("--oga-rain-dir", type=Path, default=DEFAULT_OGA_RAIN)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--meta-out", type=Path, default=None)
    args = parser.parse_args()

    prov = build_all_amb(args.oga_rain_dir, args.out_dir)
    print(f"Built {len(prov)} ambience loops.")
    if args.meta_out:
        args.meta_out.parent.mkdir(parents=True, exist_ok=True)
        args.meta_out.write_text(json.dumps(prov, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
