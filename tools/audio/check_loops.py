"""Verify seamless loop continuity for all looping Fresh Aisle audio assets.

Measures directly on the encoded .ogg files:
  1. Sample-step discontinuity across the wrap seam: max(|y[-1] - y[0]|) compared
     to the typical adjacent sample-step (95th percentile |diff(y)|) and RMS.
  2. Short-window (50 ms) RMS level delta across the seam (<= 2.5 dB).
  3. Medium-window (500 ms) RMS level delta across the seam (<= 2.5 dB) for amb/sfx loops.
  4. 1-second RMS stability range (max - min, 0.25 s hop, <= 6.0 dB) for amb/sfx loops.

Note: music/menu_theme.ogg is exempt from d500 and Rng1s due to musical dynamics.

Exits 0 if all loops pass; exits 1 if any loop fails.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from audio_utils import probe_audio, read_audio  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "assets" / "audio" / "manifest.json"
DYNAMIC_EXEMPT = {"assets/audio/music/menu_theme.ogg"}


def compute_rng_1s_db(y: np.ndarray, sr: int) -> float:
    """Compute max - min of 1-second RMS windows (dB) with a 0.25 s hop."""
    n = y.shape[0]
    win = int(sr * 1.0)
    hop = max(1, int(sr * 0.25))
    if n < win:
        return 0.0
    mono_sq = np.mean(y * y, axis=1)
    levels_db = []
    for start in range(0, n - win + 1, hop):
        rms = float(np.sqrt(np.mean(mono_sq[start : start + win]))) + 1e-12
        levels_db.append(20.0 * np.log10(rms))
    if not levels_db:
        return 0.0
    return float(max(levels_db) - min(levels_db))


def inspect_loop(path: Path) -> dict:
    meta = probe_audio(path)
    sr = meta["sr"] or 44100
    y = read_audio(path, target_sr=sr, always_2d=True)
    n, ch = y.shape
    dur = n / sr
    rel = path.relative_to(REPO_ROOT).as_posix()
    exempt = rel in DYNAMIC_EXEMPT

    # Seam sample jump vs internal signal characteristics
    seam_jump = float(np.max(np.abs(y[-1] - y[0])))
    diffs = np.abs(np.diff(y, axis=0))
    typical_step = float(np.percentile(diffs, 95)) + 1e-12
    rms_all = float(np.sqrt(np.mean(y * y))) + 1e-12

    # 50 ms RMS comparison between end window and start window
    win50 = min(n // 4, int(sr * 0.050))
    rms_s50 = float(np.sqrt(np.mean(y[:win50] ** 2))) + 1e-12
    rms_e50 = float(np.sqrt(np.mean(y[-win50:] ** 2))) + 1e-12
    d50_db = abs(20.0 * np.log10(rms_e50 / rms_s50))

    # 500 ms RMS comparison between end window and start window
    win500 = min(n // 4, int(sr * 0.500))
    rms_s500 = float(np.sqrt(np.mean(y[:win500] ** 2))) + 1e-12
    rms_e500 = float(np.sqrt(np.mean(y[-win500:] ** 2))) + 1e-12
    d500_db = abs(20.0 * np.log10(rms_e500 / rms_s500))

    # 1 s RMS stability range (0.25 s hop)
    rng1s_db = compute_rng_1s_db(y, sr)

    jump_vs_rms = seam_jump / rms_all
    jump_dbfs = 20.0 * np.log10(max(seam_jump, 1e-12))

    step_ok = seam_jump <= max(0.035, 3.5 * typical_step) and jump_vs_rms <= 0.45
    d50_ok = d50_db <= 2.5
    d500_ok = exempt or (d500_db <= 2.5)
    rng_ok = exempt or (rng1s_db <= 6.0)
    passed = step_ok and d50_ok and d500_ok and rng_ok

    reasons = []
    if not step_ok:
        reasons.append("step")
    if not d50_ok:
        reasons.append("d50")
    if not d500_ok:
        reasons.append("d500")
    if not rng_ok:
        reasons.append("rng1s")

    return {
        "file": rel,
        "sr": sr,
        "channels": ch,
        "duration_s": round(dur, 2),
        "seam_jump": round(seam_jump, 6),
        "seam_jump_dbfs": round(jump_dbfs, 1),
        "jump_vs_rms": round(jump_vs_rms, 3),
        "d50_db": round(d50_db, 2),
        "d500_db": round(d500_db, 2),
        "rng1s_db": round(rng1s_db, 2),
        "exempt": exempt,
        "reasons": reasons,
        "passed": passed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check loop seam continuity & stability of Fresh Aisle .ogg loops")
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
    print(f"{'File':44s} {'Dur':>6s} {'Ch':>2s} {'Jump(dB)':>8s} {'J/RMS':>6s} {'d50':>5s} {'d500':>5s} {'Rng1s':>6s} {'Status':>10s}")
    print("-" * 102)
    for p in loop_files:
        res = inspect_loop(p)
        if res["passed"]:
            status = "PASS*" if res["exempt"] else "PASS"
        else:
            status = "FAIL(" + ",".join(res["reasons"]) + ")"
            all_ok = False
        print(
            f"{res['file']:44s} {res['duration_s']:6.2f} {res['channels']:2d} "
            f"{res['seam_jump_dbfs']:8.1f} {res['jump_vs_rms']:6.3f} "
            f"{res['d50_db']:5.2f} {res['d500_db']:5.2f} {res['rng1s_db']:6.2f} {status:>10s}"
        )

    print("-" * 102)
    print("(* = exempt from d500/Rng1s due to musical dynamics)")
    print(f"Checked {len(loop_files)} loops: {'ALL PASSED' if all_ok else 'FAILURES DETECTED'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
