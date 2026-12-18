"""Build all 10 Fresh Aisle music & radio files (stereo, 44.1 kHz, -16 LUFS, Vorbis q6).

- radio_01..08: 8 varied, store-appropriate Kevin MacLeod (CC-BY 4.0) tracks (2-4 min each)
- menu_theme: Kevin MacLeod 'Clear Air' (CC-BY 4.0), loop-friendly acoustic theme
- radio_jingle: Synthesised fictional station 'Aisle FM' warm electric-piano & vibraphone sting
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
    butter_filter,
    fade_edges,
    make_seamless_loop,
    normalize_lufs,
    read_audio,
    remove_dc,
    to_stereo,
    trim_silence,
    write_ogg,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "assets" / "audio" / "music"
DEFAULT_MUSIC_DIR = Path(
    "/Users/furkan/.gemini/antigravity-cli/brain/df719945-233c-44e9-81e6-7fd99e3d28c1/scratch/downloads/music"
)

INCOMPETECH_TRACKS = [
    ("radio_01", "Local Forecast - Elevator", "Local Forecast - Elevator.mp3", "light jazz / vintage lounge"),
    ("radio_02", "Lobby Time", "Lobby Time.mp3", "calming grooving lounge jazz"),
    ("radio_03", "BossaBossa", "BossaBossa.mp3", "warm bossa nova"),
    ("radio_04", "Chillin Hard", "Chillin Hard.mp3", "lo-fi / chill groove"),
    ("radio_05", "Porch Swing Days - slower", "Porch Swing Days - slower.mp3", "warm acoustic guitars"),
    ("radio_06", "Montauk Point", "Montauk Point.mp3", "soft pop / indie acoustic band"),
    ("radio_07", "Cool Vibes", "Cool Vibes.mp3", "smooth late-afternoon jazz"),
    ("radio_08", "Wallpaper", "Wallpaper.mp3", "upbeat bright soft pop instrumental"),
    ("menu_theme", "Clear Air", "Clear Air.mp3", "warm acoustic guitar menu theme"),
]


def synth_radio_jingle() -> np.ndarray:
    """Synthesised fictional station bumper for 'Aisle FM' (~4.2s, warm Rhodes + vibraphone)."""
    dur = 4.2
    n = int(SR * dur)
    out = np.zeros((n, 2), dtype=np.float64)

    def rhodes_note(freq: float, dur_s: float, vel: float = 1.0) -> np.ndarray:
        m = int(SR * dur_s)
        t = np.arange(m, dtype=np.float64) / SR
        # Electric tine piano: warm fundamental + bell-like tine attack + gentle tremolo
        trem = 1.0 - 0.10 * np.sin(2 * np.pi * 4.8 * t)
        body = (
            1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-t / (dur_s * 0.55))
            + 0.28 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t / (dur_s * 0.28))
            + 0.12 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t / (dur_s * 0.16))
        )
        tine = 0.22 * np.sin(2 * np.pi * freq * 7.0 * t) * np.exp(-t / 0.035)
        sig = (body + tine) * trem * vel
        return fade_edges(sig, fade_in_ms=4.0, fade_out_ms=45.0)

    def vibe_note(freq: float, dur_s: float, vel: float = 1.0) -> np.ndarray:
        m = int(SR * dur_s)
        t = np.arange(m, dtype=np.float64) / SR
        vib = 1.0 - 0.14 * np.sin(2 * np.pi * 5.6 * t)
        sig = (
            1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-t / (dur_s * 0.50))
            + 0.20 * np.sin(2 * np.pi * freq * 4.0 * t) * np.exp(-t / 0.08)
        ) * vib * vel
        return fade_edges(sig, fade_in_ms=3.0, fade_out_ms=40.0)

    def place_stereo(clip: np.ndarray, start_s: float, pan: float, gain: float) -> None:
        idx = int(start_s * SR)
        end = min(n, idx + clip.size)
        if end <= idx:
            return
        seg = clip[: end - idx] * gain
        g_l = np.sqrt(0.5 * (1.0 - pan))
        g_r = np.sqrt(0.5 * (1.0 + pan))
        out[idx:end, 0] += seg * g_l
        out[idx:end, 1] += seg * g_r

    # Gentle warm acoustic bass foundation: F2 -> G2 -> C3
    for st, f, d in [(0.05, 87.31, 0.70), (0.72, 98.00, 0.65), (1.36, 130.81, 2.35)]:
        place_stereo(rhodes_note(f, d, 0.85), st, 0.0, 0.55)

    # Cozy Rhodes chord progression: Fmaj7 -> G9 -> Cmaj9 ("Aisle FM" warm broadcast bed)
    chords = [
        (0.05, [261.63, 329.63, 392.00, 440.00], 0.72, -0.25, 0.36),
        (0.72, [293.66, 349.23, 440.00, 493.88], 0.68, 0.25, 0.36),
        (1.36, [261.63, 329.63, 392.00, 493.88, 587.33], 2.55, 0.0, 0.40),
    ]
    for st, freqs, d, pan, g in chords:
        for i, f in enumerate(freqs):
            place_stereo(rhodes_note(f, d), st + i * 0.018, pan + (i - 1.5) * 0.12, g)

    # Bright 4-note vibraphone station-ID melody: "Aisle — F — M!" (G5 - A5 - B5 - C6 -> E6 sparkle)
    melody = [
        (0.18, 783.99, 0.55, -0.35, 0.55),  # G5
        (0.52, 880.00, 0.55, -0.10, 0.58),  # A5
        (0.86, 987.77, 0.58, 0.18, 0.62),   # B5
        (1.36, 1046.50, 2.20, 0.0, 0.72),   # C6
        (1.62, 1318.51, 1.85, 0.32, 0.52),  # E6
        (1.88, 1567.98, 1.65, -0.28, 0.36), # G6 shimmer
    ]
    for st, f, d, pan, g in melody:
        place_stereo(vibe_note(f, d), st, pan, g)

    out = add_room_reverb(out, rt60=0.85, wet=0.28, predelay_ms=10.0, damping_hz=5200.0, seed=777)[:n]
    out = butter_filter(out, 11000.0, btype="low", order=2)
    out = fade_edges(out, fade_in_ms=12.0, fade_out_ms=260.0)
    return remove_dc(out)


def build_all_music(src_dir: Path, out_dir: Path) -> Dict[str, dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    provenance: Dict[str, dict] = {}

    for key, title, mp3_name, style in INCOMPETECH_TRACKS:
        src = src_dir / f"{key}.mp3"
        if not src.exists():
            raise FileNotFoundError(f"Missing downloaded music track: {src}")
        y = to_stereo(read_audio(src, target_sr=SR))
        y = remove_dc(y)
        y = trim_silence(y, thresh_db=-54.0, pad_start_ms=15.0, pad_end_ms=250.0, fade_in_ms=15.0, fade_out_ms=200.0)
        if key == "menu_theme":
            # Trim intro ramp & quiet fade-out tail so Clear Air loops seamlessly at steady energy
            y = y[int(SR * 0.8) : y.shape[0] - int(SR * 8.5)]
            y = make_seamless_loop(y, crossfade_sec=3.0, sr=SR)
        y = normalize_lufs(y, sr=SR, target_lufs=-16.0, true_peak_db=-1.0)
        dest = out_dir / f"{key}.ogg"
        write_ogg(y, dest, sr=SR, quality=6.0, mono=False)

        url_encoded = mp3_name.replace(" ", "%20")
        provenance[f"music/{key}"] = {
            "asset": f'"{title}" ({style})',
            "author": "Kevin MacLeod (incompetech.com)",
            "source_url": f"https://incompetech.com/music/royalty-free/mp3-royaltyfree/{url_encoded}",
            "licence": "CC-BY 4.0",
            "licence_url": "https://creativecommons.org/licenses/by/4.0/",
            "local_path": f"assets/audio/music/{key}.ogg",
            "attribution": f'"{title}" Kevin MacLeod (incompetech.com) — Licensed under Creative Commons: By Attribution 4.0 License (http://creativecommons.org/licenses/by/4.0/)',
        }
        print(f"  [MUSIC] {key}.ogg <- {title} ({y.shape[0]/SR:.1f}s stereo, -16 LUFS)")

    # Synthesised 'Aisle FM' radio jingle
    jingle = synth_radio_jingle()
    jingle = normalize_lufs(jingle, sr=SR, target_lufs=-16.0, true_peak_db=-1.5)
    write_ogg(jingle, out_dir / "radio_jingle.ogg", sr=SR, quality=6.0, mono=False)
    provenance["music/radio_jingle"] = {
        "asset": 'Synthesised ("Aisle FM" fictional station bumper)',
        "author": "Antigravity (tools/audio/build_music.py)",
        "source_url": "tools/audio/build_music.py",
        "licence": "Project Original (CC0)",
        "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "local_path": "assets/audio/music/radio_jingle.ogg",
    }
    print(f"  [MUSIC] radio_jingle.ogg ({jingle.shape[0]/SR:.2f}s stereo, -16 LUFS)")

    return provenance


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Fresh Aisle music & radio assets")
    parser.add_argument("--music-dir", type=Path, default=DEFAULT_MUSIC_DIR)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--meta-out", type=Path, default=None)
    args = parser.parse_args()

    prov = build_all_music(args.music_dir, args.out_dir)
    print(f"Built {len(prov)} music files.")
    if args.meta_out:
        args.meta_out.parent.mkdir(parents=True, exist_ok=True)
        args.meta_out.write_text(json.dumps(prov, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
