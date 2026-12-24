#!/usr/bin/env python3
"""Synthesize four short, quiet UI sounds for Fresh Aisle V5 in assets/audio/ui/.

Outputs (mono, 44.1 kHz, Ogg Vorbis q6, quiet peak -9.0 dBFS):
  - assets/audio/ui/tip_pop.ogg            (~0.18 s) soft upward bubble/marimba pop
  - assets/audio/ui/challenge_complete.ogg (~0.48 s) warm 3-note Rhodes + bell chord
  - assets/audio/ui/cash_reward.ogg        (~0.32 s) light double coin clink + shimmer
  - assets/audio/ui/alert_ping.ogg         (~0.24 s) gentle 2-tone rounded attention ping

Run:
  python3 tools/audio/build_v5_ui_audio.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from audio_utils import (  # noqa: E402
    SR,
    butter_filter,
    fade_edges,
    lin_to_db,
    normalize_peak,
    remove_dc,
    soft_limit,
    write_ogg,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
UI_AUDIO_DIR = REPO_ROOT / "assets" / "audio" / "ui"
TARGET_PEAK_DB = -9.0


def _place(buf: np.ndarray, clip: np.ndarray, start_s: float, gain: float = 1.0) -> None:
    i0 = int(round(start_s * SR))
    if i0 >= buf.size:
        return
    n = min(clip.size, buf.size - i0)
    if n > 0:
        buf[i0 : i0 + n] += clip[:n] * gain


def _rhodes_note(freq: float, dur_s: float, brightness: float = 0.25) -> np.ndarray:
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    att = 1.0 - np.exp(-t / 0.004)
    env = att * np.exp(-t / (dur_s * 0.42))
    env2 = att * np.exp(-t / (dur_s * 0.22))
    sig = (
        np.sin(2.0 * np.pi * freq * t) * env
        + brightness * np.sin(2.0 * np.pi * 2.0 * freq * t) * env2
        + 0.08 * brightness * np.sin(2.0 * np.pi * 3.0 * freq * t) * np.exp(-t / 0.06)
    )
    return sig


def _finalize(y: np.ndarray, fade_in_ms: float = 4.0, fade_out_ms: float = 20.0) -> np.ndarray:
    y = remove_dc(y)
    y = butter_filter(y, 110.0, btype="highpass", order=2)
    y = butter_filter(y, 10500.0, btype="lowpass", order=2)
    y = soft_limit(y, ceiling_db=-1.0)
    y = fade_edges(y, fade_in_ms=fade_in_ms, fade_out_ms=fade_out_ms)
    y = normalize_peak(y, TARGET_PEAK_DB)
    return y


def make_tip_pop() -> np.ndarray:
    """Soft upward bubble/marimba pop (~0.18 s)."""
    dur = 0.18
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    # Smooth pitch glide 420 -> 700 Hz
    f0, f1 = 420.0, 700.0
    glide = f0 + (f1 - f0) * (1.0 - np.exp(-t / 0.032))
    phase = 2.0 * np.pi * np.cumsum(glide) / SR
    att = 1.0 - np.exp(-t / 0.006)
    env = att * np.exp(-t / 0.055)
    body = np.sin(phase) * env
    # Subtle warm wood overtone at start
    over = 0.24 * np.sin(2.0 * phase) * att * np.exp(-t / 0.025)
    # Tiny soft click transient (filtered noise burst)
    rng = np.random.default_rng(501)
    noise = rng.normal(0.0, 1.0, n)
    noise = butter_filter(noise, (900.0, 2600.0), btype="bandpass", order=2)
    click = 0.06 * noise * np.exp(-t / 0.007)
    return _finalize(body + over + click, fade_in_ms=3.0, fade_out_ms=25.0)


def make_challenge_complete() -> np.ndarray:
    """Warm, uplifting 3-note Rhodes + soft bell arpeggio (C5 -> E5 -> G5, ~0.48 s)."""
    dur = 0.48
    buf = np.zeros(int(round(dur * SR)), dtype=np.float64)
    notes = [
        (523.25, 0.000, 0.30, 0.55),  # C5
        (659.25, 0.085, 0.32, 0.65),  # E5
        (783.99, 0.175, 0.30, 0.80),  # G5
    ]
    for freq, start_s, ndur, gain in notes:
        _place(buf, _rhodes_note(freq, ndur, brightness=0.22), start_s, gain)
    # Delicate high octave bell sparkle on final note
    _place(buf, _rhodes_note(1567.98, 0.26, brightness=0.10), 0.178, 0.22)
    return _finalize(buf, fade_in_ms=4.0, fade_out_ms=45.0)


def make_cash_reward() -> np.ndarray:
    """Light, pleasant double coin clink + airy high chime (~0.32 s)."""
    dur = 0.32
    buf = np.zeros(int(round(dur * SR)), dtype=np.float64)
    rng = np.random.default_rng(503)

    def coin_ping(start_s: float, base_f: float, gain: float) -> None:
        ndur = 0.19
        n = int(round(ndur * SR))
        t = np.arange(n, dtype=np.float64) / SR
        att = 1.0 - np.exp(-t / 0.0018)
        # Mildly inharmonic coin partials (softened so not piercing)
        partials = [(1.0, 0.70, 0.065), (1.51, 0.38, 0.048), (2.12, 0.20, 0.032)]
        y = np.zeros(n, dtype=np.float64)
        for ratio, amp, decay in partials:
            y += amp * np.sin(2.0 * np.pi * base_f * ratio * t) * att * np.exp(-t / decay)
        clink = rng.normal(0.0, 1.0, n)
        clink = butter_filter(clink, (3200.0, 6800.0), btype="bandpass", order=2)
        y += 0.10 * clink * np.exp(-t / 0.005)
        _place(buf, y, start_s, gain)

    coin_ping(0.000, 1975.5, 0.72)  # B6 softened metallic ring
    coin_ping(0.068, 2637.0, 0.90)  # E7 lifted second coin
    # Subtle warm harmonic anchor (E5)
    _place(buf, _rhodes_note(659.25, 0.24, brightness=0.14), 0.065, 0.28)
    return _finalize(buf, fade_in_ms=2.0, fade_out_ms=35.0)


def make_alert_ping() -> np.ndarray:
    """Gentle 2-tone rounded woodblock/sine attention ping (~0.24 s)."""
    dur = 0.24
    buf = np.zeros(int(round(dur * SR)), dtype=np.float64)

    def tone(freq: float, ndur: float) -> np.ndarray:
        n = int(round(ndur * SR))
        t = np.arange(n, dtype=np.float64) / SR
        att = 1.0 - np.exp(-t / 0.004)
        env = att * np.exp(-t / 0.062)
        return np.sin(2.0 * np.pi * freq * t) * env + 0.18 * np.sin(4.0 * np.pi * freq * t) * att * np.exp(-t / 0.025)

    _place(buf, tone(659.25, 0.11), 0.000, 0.72)  # E5
    _place(buf, tone(880.00, 0.15), 0.075, 0.85)  # A5
    return _finalize(buf, fade_in_ms=3.0, fade_out_ms=30.0)


def main() -> None:
    UI_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    builders = {
        "tip_pop": make_tip_pop,
        "challenge_complete": make_challenge_complete,
        "cash_reward": make_cash_reward,
        "alert_ping": make_alert_ping,
    }
    for name, fn in builders.items():
        y = fn()
        out = UI_AUDIO_DIR / f"{name}.ogg"
        write_ogg(y, out, sr=SR, quality=6.0, mono=True)
        peak_db = lin_to_db(float(np.max(np.abs(y))))
        print(f"Wrote {out.relative_to(REPO_ROOT)}: {y.size / SR:.3f} s, peak={peak_db:.2f} dBFS, {out.stat().st_size:,} B")


if __name__ == "__main__":
    main()
