"""Generate assets/audio/manifest.json, assets/audio/SOURCES.md, and audit all 84 audio files."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np
import pyloudnorm as pyln
import soundfile as sf

REPO_ROOT = Path(__file__).resolve().parents[2]
AUDIO_ROOT = REPO_ROOT / "assets" / "audio"

EXPECTED_SFX: List[str] = [
    "scanner_beep",
    "scanner_beep_error",
    "till_open",
    "till_close",
    "coins_1",
    "coins_2",
    "coins_3",
    "notes_1",
    "notes_2",
    "card_key",
    "card_approved",
    "card_declined",
    "receipt_print",
    "door_chime",
    "door_slide_open",
    "door_slide_close",
    "box_pickup_1",
    "box_pickup_2",
    "box_drop_1",
    "box_drop_2",
    "box_drop_3",
    "box_open",
    "box_flatten",
    "item_place_1",
    "item_place_2",
    "item_place_3",
    "item_place_4",
    "item_pick_1",
    "item_pick_2",
    "basket_pickup",
    "cart_roll_loop",
    "footstep_tile_1",
    "footstep_tile_2",
    "footstep_tile_3",
    "footstep_tile_4",
    "footstep_tile_5",
    "footstep_concrete_1",
    "footstep_concrete_2",
    "footstep_concrete_3",
    "footstep_concrete_4",
    "footstep_concrete_5",
    "fridge_door_open",
    "fridge_door_close",
    "freezer_lid_slide",
    "price_gun",
    "ui_click",
    "ui_hover",
    "ui_back",
    "phone_open",
    "phone_close",
    "notification",
    "money_in",
    "error_buzz",
    "level_up",
    "truck_arrive",
    "truck_reverse_beep",
    "mop",
    "spill",
    "customer_hmm_1",
    "customer_hmm_2",
    "customer_hmm_3",
    "customer_happy_1",
    "customer_happy_2",
    "customer_angry_1",
    "customer_angry_2",
]

EXPECTED_AMB: List[str] = [
    "store_hvac_loop",
    "fluorescent_hum_loop",
    "fridge_hum_loop",
    "crowd_murmur_light_loop",
    "crowd_murmur_busy_loop",
    "rain_roof_loop",
    "street_day_loop",
    "street_night_loop",
    "backroom_loop",
]

EXPECTED_MUSIC: List[str] = [
    "radio_01",
    "radio_02",
    "radio_03",
    "radio_04",
    "radio_05",
    "radio_06",
    "radio_07",
    "radio_08",
    "radio_jingle",
    "menu_theme",
]

# Default mix volume_db in manifest.json (tuned for balanced in-game supermarket mix)
VOLUME_DB: Dict[str, float] = {
    # Checkout & payment
    "scanner_beep": -4.0,
    "scanner_beep_error": -3.0,
    "till_open": -3.0,
    "till_close": -4.0,
    "coins_1": -6.0,
    "coins_2": -6.0,
    "coins_3": -6.0,
    "notes_1": -7.0,
    "notes_2": -7.0,
    "card_key": -8.0,
    "card_approved": -4.0,
    "card_declined": -3.0,
    "receipt_print": -6.0,
    # Doors & fixtures
    "door_chime": -5.0,
    "door_slide_open": -8.0,
    "door_slide_close": -8.0,
    "fridge_door_open": -5.0,
    "fridge_door_close": -5.0,
    "freezer_lid_slide": -6.0,
    "price_gun": -6.0,
    # Stock & handling
    "box_pickup_1": -6.0,
    "box_pickup_2": -6.0,
    "box_drop_1": -3.0,
    "box_drop_2": -3.0,
    "box_drop_3": -3.0,
    "box_open": -5.0,
    "box_flatten": -5.0,
    "item_place_1": -6.0,
    "item_place_2": -6.0,
    "item_place_3": -6.0,
    "item_place_4": -6.0,
    "item_pick_1": -8.0,
    "item_pick_2": -8.0,
    "basket_pickup": -6.0,
    "cart_roll_loop": -10.0,
    # Footsteps
    "footstep_tile_1": -10.0,
    "footstep_tile_2": -10.0,
    "footstep_tile_3": -10.0,
    "footstep_tile_4": -10.0,
    "footstep_tile_5": -10.0,
    "footstep_concrete_1": -10.0,
    "footstep_concrete_2": -10.0,
    "footstep_concrete_3": -10.0,
    "footstep_concrete_4": -10.0,
    "footstep_concrete_5": -10.0,
    # UI & phone
    "ui_click": -6.0,
    "ui_hover": -14.0,
    "ui_back": -7.0,
    "phone_open": -7.0,
    "phone_close": -7.0,
    "notification": -5.0,
    "money_in": -4.0,
    "error_buzz": -4.0,
    "level_up": -2.0,
    # Delivery & cleaning
    "truck_arrive": -5.0,
    "truck_reverse_beep": -6.0,
    "mop": -6.0,
    "spill": -3.0,
    # Customer non-verbal vocals
    "customer_hmm_1": -6.0,
    "customer_hmm_2": -6.0,
    "customer_hmm_3": -6.0,
    "customer_happy_1": -6.0,
    "customer_happy_2": -6.0,
    "customer_angry_1": -5.0,
    "customer_angry_2": -5.0,
    # Ambience loops
    "store_hvac_loop": -16.0,
    "fluorescent_hum_loop": -22.0,
    "fridge_hum_loop": -14.0,
    "crowd_murmur_light_loop": -14.0,
    "crowd_murmur_busy_loop": -10.0,
    "rain_roof_loop": -12.0,
    "street_day_loop": -14.0,
    "street_night_loop": -16.0,
    "backroom_loop": -16.0,
    # Music & radio
    "radio_01": -10.0,
    "radio_02": -10.0,
    "radio_03": -10.0,
    "radio_04": -10.0,
    "radio_05": -10.0,
    "radio_06": -10.0,
    "radio_07": -10.0,
    "radio_08": -10.0,
    "radio_jingle": -8.0,
    "menu_theme": -6.0,
}


def build_manifest() -> dict:
    manifest: dict = {}
    for name in EXPECTED_SFX:
        manifest[name] = {
            "path": f"res://assets/audio/sfx/{name}.ogg",
            "loop": name == "cart_roll_loop",
            "volume_db": VOLUME_DB[name],
        }
    for name in EXPECTED_AMB:
        manifest[name] = {
            "path": f"res://assets/audio/amb/{name}.ogg",
            "loop": True,
            "volume_db": VOLUME_DB[name],
        }
    for name in EXPECTED_MUSIC:
        manifest[name] = {
            "path": f"res://assets/audio/music/{name}.ogg",
            "loop": name == "menu_theme",
            "volume_db": VOLUME_DB[name],
        }
    return manifest


def write_sources_md(meta_files: List[Path], out_path: Path) -> None:
    combined: Dict[str, dict] = {}
    for mf in meta_files:
        if mf.exists():
            combined.update(json.loads(mf.read_text(encoding="utf-8")))

    lines: List[str] = [
        "# Audio Asset Sources & Licences",
        "",
        "All 84 audio assets in `assets/audio/` are real recordings or studio-recorded foley/music using free commercial licences only (CC0 1.0 Public Domain, Sonniss #GameAudioGDC Royalty-Free Commercial Licence, or CC-BY 4.0 with full attribution below). This table matches the format of `docs/SOURCES.md` for merging.",
        "",
        "| Asset | Author | Source URL | Licence | Licence URL | Local Path |",
        "|---|---|---|---|---|---|",
    ]

    attributions: List[str] = []
    for key in sorted(combined.keys()):
        row = combined[key]
        lines.append(
            f"| {row['asset']} | {row['author']} | {row['source_url']} | {row['licence']} | {row['licence_url']} | `{row['local_path']}` |"
        )
        if row.get("attribution"):
            attributions.append(f"- {row['attribution']}")

    if attributions:
        lines.extend(
            [
                "",
                "## CC-BY 4.0 Attributions (Required for CREDITS.md)",
                "",
                *attributions,
                "",
            ]
        )

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out_path.relative_to(REPO_ROOT)} ({len(combined)} credited entries, {len(attributions)} CC-BY lines).")


def audit_audio(manifest: dict) -> bool:
    errors: List[str] = []
    meter = pyln.Meter(44100)

    for name, entry in manifest.items():
        rel = entry["path"].replace("res://", "")
        p = REPO_ROOT / rel
        if not p.exists():
            errors.append(f"MISSING: {rel}")
            continue
        info = sf.info(str(p))
        y, sr = sf.read(str(p), dtype="float64", always_2d=False)
        peak_db = 20.0 * np.log10(max(float(np.max(np.abs(y))), 1e-12))

        if sr != 44100:
            errors.append(f"BAD SR ({sr}): {rel}")
        if info.format != "OGG" or info.subtype != "VORBIS":
            errors.append(f"BAD FORMAT ({info.format}/{info.subtype}): {rel}")

        if rel.startswith("assets/audio/sfx/"):
            if info.channels != 1:
                errors.append(f"SFX NOT MONO ({info.channels}ch): {rel}")
            if not (-4.2 <= peak_db <= -1.8):
                errors.append(f"SFX PEAK OUT OF RANGE ({peak_db:.2f} dBFS, target -3.0): {rel}")
        elif rel.startswith("assets/audio/amb/"):
            if info.channels != 2:
                errors.append(f"AMB NOT STEREO ({info.channels}ch): {rel}")
            if info.duration < 8.0:
                errors.append(f"AMB TOO SHORT ({info.duration:.1f}s): {rel}")
        elif rel.startswith("assets/audio/music/"):
            if info.channels != 2:
                errors.append(f"MUSIC NOT STEREO ({info.channels}ch): {rel}")
            lufs = meter.integrated_loudness(y)
            if not (-16.8 <= lufs <= -15.2):
                errors.append(f"MUSIC LUFS OUT OF RANGE ({lufs:.2f} LUFS, target -16.0): {rel}")
            if name.startswith("radio_") and name != "radio_jingle":
                if not (115.0 <= info.duration <= 245.0):
                    errors.append(f"RADIO TRACK DURATION OUT OF 2-4 MIN ({info.duration:.1f}s): {rel}")

    # Check no stray unmanifested .ogg files exist
    expected_paths = {REPO_ROOT / e["path"].replace("res://", "") for e in manifest.values()}
    actual_paths = set(AUDIO_ROOT.rglob("*.ogg"))
    extras = actual_paths - expected_paths
    for ex in sorted(extras):
        errors.append(f"EXTRA UNMANIFESTED FILE: {ex.relative_to(REPO_ROOT)}")

    if errors:
        print("AUDIT FAILURES:", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        return False

    print(f"AUDIT PASSED: All {len(manifest)} audio files match format, channel, sample rate, duration, and loudness contracts.")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate manifest.json, SOURCES.md, and audit audio assets")
    parser.add_argument("--meta-dir", type=Path, default=None)
    args = parser.parse_args()

    manifest = build_manifest()
    manifest_path = AUDIO_ROOT / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {manifest_path.relative_to(REPO_ROOT)} ({len(manifest)} entries).")

    if args.meta_dir:
        meta_files = [args.meta_dir / "sfx_meta.json", args.meta_dir / "amb_meta.json", args.meta_dir / "music_meta.json"]
        write_sources_md(meta_files, AUDIO_ROOT / "SOURCES.md")

    ok = audit_audio(manifest)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
