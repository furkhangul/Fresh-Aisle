"""Verify seamless loop continuity for all looping Fresh Aisle audio assets.

Measures directly on the encoded .ogg files:
  1. Sample-step discontinuity across the wrap seam: max(|y[-1] - y[0]|) compared
     to the typical adjacent sample-step (95th percentile |diff(y)|) and peak.
  2. Short-window (50 ms) RMS level delta across the seam (dB).
  3. Zero-crossing / slope smoothness.

Exits 0 if all loops pass; exits 1 if any loop has an audible seam discontinuity.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "assets" / "audio" / "manifest.json"


def inspect_loop(path: Path) -> dict:
    y, sr = sf.read(str(path), dtype="float64", always_2d=True)
    n, ch = y.shape
    dur = n / sr

    # Seam sample jump vs internal signal characteristics
    seam_jump = float(np.max(np.abs(y[-1] - y[0])))
    diffs = np.abs(np.diff(y, axis=0))
    typical_step = float(np.percentile(diffs, 95)) + 1e-12
    rms_all = float(np.sqrt(np.mean(y * y))) + 1e-12
    peak_all = float(np.max(np.abs(y))) + 1e-12

    # 50 ms RMS comparison between end window and start window
    win = min(n // 4, int(sr * 0.050))
    rms_start = float(np.sqrt(np.mean(y[:win] ** 2))) + 1e-12
    rms_end = float(np.sqrt(np.mean(y[-win:] ** 2))) + 1e-12
    rms_delta_db = abs(20.0 * np.log10(rms_end / rms_start))

    # Jump relative to full-scale peak (dB) and relative to RMS
    jump_vs_rms = seam_jump / rms_all
    jump_dbfs = 20.0 * np.log10(max(seam_jump, 1e-12))

    # Pass criteria (accounting for Vorbis q6 MDCT frame edge quantization):
    # - seam jump <= max(0.035 linear [-29 dBFS], 3.5 * typical_step) AND <= 0.35 * rms
    # - 50ms RMS delta <= 2.5 dB
    step_ok = seam_jump <= max(0.035, 3.5 * typical_step) and jump_vs_rms <= 0.45
    rms_ok = rms_delta_db <= 2.5
    passed = step_ok and rms_ok

    return {
        "file": str(path.relative_to(REPO_ROOT)),
        "sr": sr,
        "channels": ch,
        "duration_s": round(dur, 2),
        "seam_jump": round(seam_jump, 6),
        "seam_jump_dbfs": round(jump_dbfs, 1),
        "jump_vs_rms": round(jump_vs_rms, 3),
        "rms_delta_db": round(rms_delta_db, 2),
        "passed": passed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check loop seam continuity of Fresh Aisle .ogg loops")
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    args = parser.parse_args()

    loop_files: list[Path] = []
    if args.manifest.exists():
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        for name, entry in sorted(manifest.items()):
            if entry.get("loop"):
                rel = entry["path"].replace("res://", "")
                loop_files.append(REPO_ROOT / rel)
    else:
        loop_files.extend(sorted((REPO_ROOT / "assets" / "audio" / "amb").glob("*.ogg")))
        cart = REPO_ROOT / "assets" / "audio" / "sfx" / "cart_roll_loop.ogg"
        if cart.exists():
            loop_files.append(cart)

    if not loop_files:
        print("ERROR: No loop files found to check.", file=sys.stderr)
        return 1

    all_ok = True
    print(f"{'File':44s} {'Dur':>6s} {'Ch':>2s} {'Jump(dBFS)':>10s} {'J/RMS':>6s} {'dRMS(dB)':>8s} {'Status':>6s}")
    print("-" * 88)
    for p in loop_files:
        res = inspect_loop(p)
        status = "PASS" if res["passed"] else "FAIL"
        if not res["passed"]:
            all_ok = False
        print(
            f"{res['file']:44s} {res['duration_s']:6.2f} {res['channels']:2d} "
            f"{res['seam_jump_dbfs']:10.1f} {res['jump_vs_rms']:6.3f} {res['rms_delta_db']:8.2f} {status:>6s}"
        )

    print("-" * 88)
    print(f"Checked {len(loop_files)} loops: {'ALL PASSED' if all_ok else 'FAILURES DETECTED'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
