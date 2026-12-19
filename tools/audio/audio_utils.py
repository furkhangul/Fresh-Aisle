"""Shared DSP, loudness, loop-seam, and Ogg Vorbis encoding utilities for Fresh Aisle."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, Tuple

import imageio_ffmpeg
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()


def db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def lin_to_db(lin: float, floor_db: float = -120.0) -> float:
    if lin <= 0.0:
        return floor_db
    return float(max(floor_db, 20.0 * np.log10(lin)))


def probe_audio(path: str | Path) -> Dict[str, Any]:
    """Probe audio stream metadata using bundled ffmpeg -i stderr output."""
    path = Path(path)
    proc = subprocess.run(
        [FFMPEG_EXE, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
    )
    info = proc.stderr
    sr = 0
    channels = 0
    codec = ""
    container = ""
    duration_s = 0.0
    bitrate_kbps = 0.0

    m_dur = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", info)
    if m_dur:
        h, m, s = int(m_dur.group(1)), int(m_dur.group(2)), float(m_dur.group(3))
        duration_s = h * 3600.0 + m * 60.0 + s

    m_br = re.search(r"bitrate:\s*(\d+)\s*kb/s", info)
    if m_br:
        bitrate_kbps = float(m_br.group(1))

    m_in = re.search(r"Input #0,\s*([^,\s]+)", info)
    if m_in:
        container = m_in.group(1).lower()

    m_stream = re.search(r"Audio:\s*([a-zA-Z0-9_]+).*?,\s*(\d+)\s*Hz,\s*([^,\s]+)", info)
    if m_stream:
        codec = m_stream.group(1).lower()
        sr = int(m_stream.group(2))
        ch_str = m_stream.group(3).lower()
        if ch_str == "mono" or ch_str == "1 channels":
            channels = 1
        elif ch_str == "stereo" or ch_str == "2 channels":
            channels = 2
        else:
            m_ch = re.search(r"(\d+)\s*channels", ch_str)
            channels = int(m_ch.group(1)) if m_ch else 2

    return {
        "container": container,
        "codec": codec,
        "sr": sr,
        "channels": channels,
        "duration_s": duration_s,
        "bitrate_kbps": bitrate_kbps,
        "size_bytes": path.stat().st_size if path.exists() else 0,
    }


def read_audio(path: str | Path, target_sr: int = SR, always_2d: bool = False) -> np.ndarray:
    """Read WAV/OGG/FLAC/MP3 to float64 numpy array at target_sr using bundled ffmpeg."""
    path = Path(path)
    meta = probe_audio(path)
    channels = meta["channels"] if meta["channels"] > 0 else 1
    cmd = [
        FFMPEG_EXE,
        "-v",
        "error",
        "-i",
        str(path),
        "-ar",
        str(target_sr),
        "-ac",
        str(channels),
        "-f",
        "f32le",
        "-acodec",
        "pcm_f32le",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    y = np.frombuffer(proc.stdout, dtype=np.float32).astype(np.float64)
    if channels > 1:
        usable = (y.size // channels) * channels
        y = y[:usable].reshape(-1, channels)
    elif always_2d:
        y = y[:, None]
    return y


def resample_audio(y: np.ndarray, orig_sr: int, target_sr: int = SR) -> np.ndarray:
    if orig_sr == target_sr:
        return y
    gcd = int(np.gcd(orig_sr, target_sr))
    up = target_sr // gcd
    down = orig_sr // gcd
    return signal.resample_poly(y, up, down, axis=0)


def to_mono(y: np.ndarray) -> np.ndarray:
    if y.ndim == 1:
        return y.astype(np.float64, copy=False)
    return np.mean(y, axis=1, dtype=np.float64)


def to_stereo(y: np.ndarray) -> np.ndarray:
    if y.ndim == 2 and y.shape[1] == 2:
        return y.astype(np.float64, copy=False)
    if y.ndim == 2 and y.shape[1] > 2:
        return y[:, :2].astype(np.float64, copy=False)
    m = to_mono(y)
    return np.column_stack([m, m])


def remove_dc(y: np.ndarray, sr: int = SR, cutoff: float = 20.0) -> np.ndarray:
    sos = signal.butter(2, cutoff / (0.5 * sr), btype="high", output="sos")
    return signal.sosfilt(sos, y, axis=0)


def butter_filter(
    y: np.ndarray,
    cutoff: float | Tuple[float, float],
    btype: str = "low",
    order: int = 4,
    sr: int = SR,
    zero_phase: bool = False,
) -> np.ndarray:
    nyq = 0.5 * sr
    if isinstance(cutoff, (tuple, list)):
        wn = [max(1e-5, min(0.999, c / nyq)) for c in cutoff]
    else:
        wn = max(1e-5, min(0.999, cutoff / nyq))
    sos = signal.butter(order, wn, btype=btype, output="sos")
    if zero_phase and y.shape[0] > 3 * (2 * order + 1):
        return signal.sosfiltfilt(sos, y, axis=0)
    return signal.sosfilt(sos, y, axis=0)


def biquad_peak(y: np.ndarray, freq: float, q: float, gain_db: float, sr: int = SR) -> np.ndarray:
    """Peaking EQ filter."""
    a_lin = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * freq / sr
    alpha = np.sin(w0) / (2.0 * q)
    cos_w0 = np.cos(w0)
    b0 = 1.0 + alpha * a_lin
    b1 = -2.0 * cos_w0
    b2 = 1.0 - alpha * a_lin
    a0 = 1.0 + alpha / a_lin
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha / a_lin
    b = np.array([b0, b1, b2]) / a0
    a = np.array([1.0, a1 / a0, a2 / a0])
    return signal.lfilter(b, a, y, axis=0)


def formant_filter(y: np.ndarray, formants: Iterable[Tuple[float, float, float]], sr: int = SR) -> np.ndarray:
    """Parallel resonant bandpass bank: list of (freq_hz, bandwidth_hz, gain)."""
    out = np.zeros_like(y, dtype=np.float64)
    for freq, bw, gain in formants:
        if freq <= 20.0 or freq >= 0.48 * sr:
            continue
        r = np.exp(-np.pi * bw / sr)
        w0 = 2.0 * np.pi * freq / sr
        a = np.array([1.0, -2.0 * r * np.cos(w0), r * r])
        b = np.array([(1.0 - r) * gain, 0.0, -(1.0 - r) * gain])
        out += signal.lfilter(b, a, y, axis=0)
    return out


def fade_edges(y: np.ndarray, fade_in_ms: float = 3.0, fade_out_ms: float = 10.0, sr: int = SR) -> np.ndarray:
    y = y.copy()
    n = y.shape[0]
    fi = min(n // 2, int(sr * fade_in_ms / 1000.0))
    fo = min(n // 2, int(sr * fade_out_ms / 1000.0))
    if fi > 0:
        ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fi)))
        y[:fi] *= ramp if y.ndim == 1 else ramp[:, None]
    if fo > 0:
        ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo)))
        y[-fo:] *= ramp if y.ndim == 1 else ramp[:, None]
    return y


def trim_silence(
    y: np.ndarray,
    thresh_db: float = -50.0,
    pad_start_ms: float = 3.0,
    pad_end_ms: float = 25.0,
    fade_in_ms: float = 2.0,
    fade_out_ms: float = 12.0,
    sr: int = SR,
) -> np.ndarray:
    mag = np.abs(y) if y.ndim == 1 else np.max(np.abs(y), axis=1)
    peak = float(np.max(mag)) if mag.size else 0.0
    if peak < 1e-9:
        return y
    thresh = peak * db_to_lin(thresh_db)
    idx = np.flatnonzero(mag > thresh)
    if idx.size == 0:
        return y
    start = max(0, int(idx[0]) - int(sr * pad_start_ms / 1000.0))
    end = min(y.shape[0], int(idx[-1]) + int(sr * pad_end_ms / 1000.0))
    out = y[start:end].copy()
    return fade_edges(out, fade_in_ms=fade_in_ms, fade_out_ms=fade_out_ms, sr=sr)


def soft_limit(y: np.ndarray, ceiling_db: float = -1.0, knee: float = 0.15) -> np.ndarray:
    """Transparent tanh soft limiter above ceiling."""
    ceil = db_to_lin(ceiling_db)
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak <= ceil:
        return y
    thresh = ceil * (1.0 - knee)
    out = y.copy()
    mask = np.abs(out) > thresh
    s = np.sign(out[mask])
    excess = (np.abs(out[mask]) - thresh) / max(1e-9, ceil - thresh)
    out[mask] = s * (thresh + (ceil - thresh) * np.tanh(excess))
    return out


def normalize_peak(y: np.ndarray, target_dbfs: float = -3.0) -> np.ndarray:
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak < 1e-10:
        return y
    return y * (db_to_lin(target_dbfs) / peak)


def measure_lufs_file(path: str | Path) -> float:
    """Measure ITU-R BS.1770 integrated loudness (LUFS) of an audio file via ffmpeg ebur128."""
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
    matches = re.findall(r"I:\s*([-\d.]+)\s*LUFS", proc.stderr)
    if matches:
        return float(matches[-1])
    return float("-inf")


def measure_lufs(y: np.ndarray, sr: int = SR) -> float:
    """Measure ITU-R BS.1770 integrated loudness (LUFS) of a numpy audio buffer via ffmpeg ebur128."""
    min_len = int(sr * 0.45)
    buf = y if y.shape[0] >= min_len else np.pad(y, ((0, min_len - y.shape[0]),) + ((0, 0),) * (y.ndim - 1))
    buf = np.ascontiguousarray(np.clip(buf, -0.9999, 0.9999), dtype=np.float32)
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
    matches = re.findall(r"I:\s*([-\d.]+)\s*LUFS", text)
    if matches:
        return float(matches[-1])
    return float("-inf")


def normalize_lufs(
    y: np.ndarray,
    sr: int = SR,
    target_lufs: float = -16.0,
    true_peak_db: float = -1.0,
) -> np.ndarray:
    """Normalize stereo/mono audio to ITU-R BS.1770-4 integrated LUFS with peak protection."""
    loudness = measure_lufs(y, sr=sr)
    if not np.isfinite(loudness) or loudness <= -70.0:
        return normalize_peak(y, true_peak_db)
    gain_db = target_lufs - loudness
    out = y * db_to_lin(gain_db)
    out = soft_limit(out, ceiling_db=true_peak_db)
    # Fine second pass if soft limiting reduced loudness slightly
    loud2 = measure_lufs(out, sr=sr)
    if np.isfinite(loud2) and loud2 > -70.0 and abs(loud2 - target_lufs) > 0.12:
        out = soft_limit(out * db_to_lin(target_lufs - loud2), ceiling_db=true_peak_db)
    return out


def add_room_reverb(
    y: np.ndarray,
    sr: int = SR,
    rt60: float = 0.42,
    wet: float = 0.16,
    predelay_ms: float = 6.0,
    damping_hz: float = 4800.0,
    seed: int = 42,
) -> np.ndarray:
    """Realistic short indoor supermarket room reverb via synthetic early+late IR."""
    rng = np.random.default_rng(seed)
    ir_len = int(sr * max(0.15, rt60 * 1.15))
    t = np.arange(ir_len, dtype=np.float64) / sr
    decay = np.exp(-6.907755 * t / max(0.08, rt60))
    predelay = int(sr * predelay_ms / 1000.0)

    def make_ir(s: int) -> np.ndarray:
        r = np.random.default_rng(s)
        ir = r.standard_normal(ir_len) * decay
        ir = butter_filter(ir, damping_hz, btype="low", order=2, sr=sr)
        ir = butter_filter(ir, 140.0, btype="high", order=1, sr=sr)
        # Sparse early reflections (supermarket walls/ceiling)
        for tap_ms, amp in [(9.0, 0.35), (15.5, -0.28), (23.0, 0.22), (34.0, -0.16), (48.0, 0.12)]:
            idx = int(sr * (tap_ms + r.uniform(-1.0, 1.0)) / 1000.0)
            if 0 <= idx < ir_len:
                ir[idx] += amp
        if predelay > 0:
            ir = np.concatenate([np.zeros(predelay), ir[:-predelay]])
        norm = np.sqrt(np.sum(ir * ir)) + 1e-12
        return ir / norm

    if y.ndim == 1:
        ir = make_ir(seed)
        rev = signal.fftconvolve(y, ir, mode="full")[: y.shape[0] + int(sr * min(0.35, rt60 * 0.6))]
        dry = np.pad(y, (0, rev.shape[0] - y.shape[0]))
        return (1.0 - wet) * dry + wet * rev
    else:
        ir_l = make_ir(seed)
        ir_r = make_ir(seed + 101)
        tail = int(sr * min(0.35, rt60 * 0.6))
        rev_l = signal.fftconvolve(y[:, 0], ir_l, mode="full")[: y.shape[0] + tail]
        rev_r = signal.fftconvolve(y[:, 1], ir_r, mode="full")[: y.shape[0] + tail]
        dry = np.pad(y, ((0, tail), (0, 0)))
        rev = np.column_stack([rev_l, rev_r])
        return (1.0 - wet) * dry + wet * rev


def make_seamless_loop(
    y: np.ndarray,
    crossfade_sec: float = 2.0,
    sr: int = SR,
    optimize_seam: bool = True,
) -> np.ndarray:
    """Create a click-free, Vorbis-safe equal-power seamless loop by folding tail onto head.

    Removes DC before folding and (when optimize_seam=True) locates a split point near
    the target length where both channels cross near zero with matched 50 ms RMS so
    even lossy Vorbis MDCT frame edges remain click-free.
    """
    y = remove_dc(y, sr=sr)
    n = y.shape[0]
    xf = min(n // 3, int(sr * crossfade_sec))
    if xf < 64:
        raise ValueError("Audio too short for seamless loop crossfade")

    split = n - xf
    if optimize_seam:
        win = min(xf // 2, int(sr * 0.050))
        search = min(int(sr * 0.45), (n - xf - win - 64) // 2, (xf - win - 64) // 2)
        if search > 100:
            # First find candidate region with minimal 50 ms RMS difference
            step = max(1, int(sr * 0.005))
            best_pos = split
            best_score = float("inf")
            rms_global = float(np.sqrt(np.mean(y * y))) + 1e-12
            for pos in range(split - search, split + search, step):
                r_before = float(np.sqrt(np.mean(y[pos - win : pos] ** 2))) + 1e-12
                r_after = float(np.sqrt(np.mean(y[pos : pos + win] ** 2))) + 1e-12
                rms_diff_db = abs(20.0 * np.log10(r_before / r_after))
                # Fine-search ±3 ms around pos for minimal sample amplitude across channels
                lo = max(win, pos - int(sr * 0.003))
                hi = min(n - win - 1, pos + int(sr * 0.003))
                seg = np.max(np.abs(y[lo:hi]), axis=1) if y.ndim == 2 else np.abs(y[lo:hi])
                k_min = int(np.argmin(seg))
                amp_norm = float(seg[k_min]) / rms_global
                score = rms_diff_db * 0.8 + amp_norm * 3.0
                if score < best_score:
                    best_score = score
                    best_pos = lo + k_min
            split = best_pos
            xf = n - split

    # Equal-power crossfade window
    theta = np.linspace(0.0, 0.5 * np.pi, xf, endpoint=False)
    fade_in = np.sin(theta)
    fade_out = np.cos(theta)
    if y.ndim == 2:
        fade_in = fade_in[:, None]
        fade_out = fade_out[:, None]

    body = y[:split].copy()
    tail = y[split:]
    body[:xf] = body[:xf] * fade_in + tail * fade_out
    # Remove any residual mean offset without introducing causal filter transient
    body -= np.mean(body, axis=0, keepdims=True)
    return body


def make_pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    """1/f pink noise via FFT spectral shaping (periodic-friendly)."""
    white = rng.standard_normal(n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    scale = 1.0 / np.maximum(freqs, 1.0) ** 0.5
    scale[0] = 0.0
    pink = np.fft.irfft(spec * scale, n=n)
    pink /= np.std(pink) + 1e-12
    return pink


def make_brown_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    """1/f^2 brown noise via FFT spectral shaping (periodic-friendly)."""
    white = rng.standard_normal(n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    scale = 1.0 / np.maximum(freqs, 2.0)
    scale[0] = 0.0
    brown = np.fft.irfft(spec * scale, n=n)
    brown /= np.std(brown) + 1e-12
    return brown


def write_ogg(
    y: np.ndarray,
    path: str | Path,
    sr: int = SR,
    quality: float | None = 6.0,
    mono: bool | None = None,
    bitrate: str | None = None,
) -> Path:
    """Encode float audio array to .ogg Vorbis (q6 or explicit bitrate) at 44.1 kHz."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if mono is True:
        y = to_mono(y)
    elif mono is False:
        y = to_stereo(y)
    y = np.clip(y, -0.999, 0.999)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav = tmp.name
    try:
        wavfile.write(tmp_wav, sr, np.ascontiguousarray(y, dtype=np.float32))
        channels = "1" if y.ndim == 1 else str(y.shape[1])
        cmd = [
            FFMPEG_EXE,
            "-y",
            "-v",
            "error",
            "-i",
            tmp_wav,
            "-ar",
            str(sr),
            "-ac",
            channels,
            "-c:a",
            "libvorbis",
        ]
        if bitrate is not None:
            cmd.extend(["-b:a", str(bitrate)])
        else:
            q = 6.0 if quality is None else quality
            cmd.extend(["-q:a", str(q)])
        cmd.extend(["-map_metadata", "-1", str(path)])
        subprocess.run(cmd, check=True)
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)
    return path
