"""One-shot runner for the entire Fresh Aisle audio pipeline."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
META_DIR = Path("/tmp/fresh_aisle_audio_meta")


def run(script: str, *extra: str) -> None:
    cmd = [sys.executable, str(HERE / script), *extra]
    print(f"==> Running {script} ...")
    subprocess.run(cmd, check=True)


def main() -> None:
    META_DIR.mkdir(parents=True, exist_ok=True)
    run("build_sfx.py", "--meta-out", str(META_DIR / "sfx_meta.json"))
    run("build_amb.py", "--meta-out", str(META_DIR / "amb_meta.json"))
    run("build_music.py", "--meta-out", str(META_DIR / "music_meta.json"))
    run("generate_manifest.py", "--meta-dir", str(META_DIR))
    run("check_loops.py")


if __name__ == "__main__":
    main()
