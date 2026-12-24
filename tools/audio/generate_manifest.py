"""Generate assets/audio/manifest.json, optionally SOURCES.md, and audit all 136 audio files."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from audio_utils import measure_lufs_file, probe_audio, read_audio  # noqa: E402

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
    "bag_rustle",
    "shutter_clunk",
    "customer_hmm_1",
    "customer_hmm_2",
    "customer_hmm_3",
    "customer_happy_1",
    "customer_happy_2",
    "customer_angry_1",
    "customer_angry_2",
    "slip",
    "shoplift_alarm",
    "achievement_jingle",
    "flyer_rustle",
    "extension_construction",
    # V4 surface footsteps
    "footstep_wood_1",
    "footstep_wood_2",
    "footstep_wood_3",
    "footstep_wood_4",
    "footstep_wood_5",
    "footstep_asphalt_1",
    "footstep_asphalt_2",
    "footstep_asphalt_3",
    "footstep_asphalt_4",
    "footstep_asphalt_5",
    "footstep_wet_1",
    "footstep_wet_2",
    "footstep_wet_3",
    "footstep_wet_4",
    "footstep_wet_5",
    "footstep_carpet_1",
    "footstep_carpet_2",
    "footstep_carpet_3",
    "footstep_carpet_4",
    "footstep_carpet_5",
    # V4 UI polish & tool/feedback SFX
    "ui_confirm",
    "ui_tab",
    "ui_toggle_on",
    "ui_toggle_off",
    "ui_slider_tick",
    "ui_photo_shutter",
    "deco_apply",
    "stock_snap",
    "loyalty_scan",
    "online_order_chime",
    "pallet_jack_pump",
    "trolley_roll_loop",
    "pallet_jack_roll_loop",
]

EXPECTED_UI: List[str] = [
    "tip_pop",
    "challenge_complete",
    "cash_reward",
    "alert_ping",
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
    # V4 adaptive music tracks
    "music_morning_01",
    "music_morning_02",
    "music_morning_03",
    "music_morning_04",
    "music_midday_01",
    "music_midday_02",
    "music_midday_03",
    "music_midday_04",
    "music_evening_01",
    "music_evening_02",
    "music_evening_03",
    "music_evening_04",
]

V4_LOOPING_SFX = {"trolley_roll_loop", "pallet_jack_roll_loop"}

V4_FOOTSTEP_SURFACE: Dict[str, str] = {
    f"footstep_{surf}_{i}": surf
    for surf in ("wood", "asphalt", "wet", "carpet")
    for i in range(1, 6)
}

V4_MUSIC_MOOD: Dict[str, str] = {
    f"music_{mood}_0{i}": mood
    for mood in ("morning", "midday", "evening")
    for i in range(1, 5)
}

# Default mix volume_db in manifest.json (tuned for balanced in-game supermarket mix)
VOLUME_DB: Dict[str, float] = {
    # Checkout & payment
    "scanner_beep": -8.0,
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
    "bag_rustle": -6.0,
    # Doors & fixtures
    "door_chime": -5.0,
    "door_slide_open": -8.0,
    "door_slide_close": -8.0,
    "fridge_door_open": -5.0,
    "fridge_door_close": -5.0,
    "freezer_lid_slide": -6.0,
    "price_gun": -6.0,
    "shutter_clunk": -3.0,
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
    # V3 SFX
    "slip": -3.0,
    "shoplift_alarm": -5.0,
    "achievement_jingle": -4.0,
    "flyer_rustle": -6.0,
    "extension_construction": -4.0,
    # V4 surface footsteps
    "footstep_wood_1": -10.0,
    "footstep_wood_2": -10.0,
    "footstep_wood_3": -10.0,
    "footstep_wood_4": -10.0,
    "footstep_wood_5": -10.0,
    "footstep_asphalt_1": -10.5,
    "footstep_asphalt_2": -10.5,
    "footstep_asphalt_3": -10.5,
    "footstep_asphalt_4": -10.5,
    "footstep_asphalt_5": -10.5,
    "footstep_wet_1": -10.5,
    "footstep_wet_2": -10.5,
    "footstep_wet_3": -10.5,
    "footstep_wet_4": -10.5,
    "footstep_wet_5": -10.5,
    "footstep_carpet_1": -10.0,
    "footstep_carpet_2": -10.0,
    "footstep_carpet_3": -10.0,
    "footstep_carpet_4": -10.0,
    "footstep_carpet_5": -10.0,
    # V4 UI polish & tool/feedback SFX
    "ui_confirm": -6.5,
    "ui_tab": -9.5,
    "ui_toggle_on": -8.0,
    "ui_toggle_off": -8.5,
    "ui_slider_tick": -12.0,
    "ui_photo_shutter": -6.0,
    "deco_apply": -6.0,
    "stock_snap": -6.5,
    "loyalty_scan": -5.5,
    "online_order_chime": -5.0,
    "pallet_jack_pump": -6.0,
    "trolley_roll_loop": -10.5,
    "pallet_jack_roll_loop": -10.0,
    # V5 UI feedback sounds (assets/audio/ui/)
    "tip_pop": -5.0,
    "challenge_complete": -4.0,
    "cash_reward": -4.5,
    "alert_ping": -5.0,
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
    # V4 adaptive music tracks
    "music_morning_01": -10.0,
    "music_morning_02": -10.0,
    "music_morning_03": -10.0,
    "music_morning_04": -10.0,
    "music_midday_01": -10.0,
    "music_midday_02": -10.0,
    "music_midday_03": -10.0,
    "music_midday_04": -10.0,
    "music_evening_01": -10.0,
    "music_evening_02": -10.0,
    "music_evening_03": -10.0,
    "music_evening_04": -10.0,
}


def get_spatial_hints(name: str, category: str) -> Tuple[int, float, float]:
    """Return sensible (min_interval_ms, unit_size, max_distance) hints for each asset."""
    if category == "music":
        return (0, 0.0, 0.0)
    if category == "amb":
        if name == "fridge_hum_loop":
            return (0, 3.0, 14.0)
        if name == "fluorescent_hum_loop":
            return (0, 4.0, 18.0)
        if name in {"backroom_loop", "street_day_loop", "street_night_loop"}:
            return (0, 6.0, 28.0)
        return (0, 0.0, 0.0)

    # SFX categories
    if name in {"ui_click", "ui_back", "phone_open", "phone_close", "notification", "money_in", "error_buzz", "level_up"}:
        return (60 if name == "ui_click" else 80, 0.0, 0.0)
    if name == "ui_hover":
        return (45, 0.0, 0.0)
    if name.startswith("footstep_"):
        return (180, 2.2, 12.0)
    if name in {"scanner_beep", "scanner_beep_error", "card_key"}:
        return (75, 2.5, 14.0)
    if name in {"card_approved", "card_declined", "receipt_print", "till_open", "till_close", "bag_rustle"}:
        return (120, 2.8, 14.0)
    if name.startswith("coins_") or name.startswith("notes_"):
        return (80, 2.0, 10.0)
    if name in {"door_chime"}:
        return (800, 4.0, 24.0)
    if name in {"door_slide_open", "door_slide_close"}:
        return (400, 3.5, 18.0)
    if name == "shutter_clunk":
        return (500, 5.0, 26.0)
    if name in {"fridge_door_open", "fridge_door_close", "freezer_lid_slide", "price_gun"}:
        return (120, 2.8, 14.0)
    if name.startswith("box_"):
        return (90, 3.0, 16.0)
    if name.startswith("item_"):
        return (65, 2.2, 12.0)
    if name in {"basket_pickup", "mop", "spill", "slip"}:
        return (150 if name == "slip" else 120, 2.8, 15.0)
    if name == "shoplift_alarm":
        return (800, 5.0, 28.0)
    if name in {"achievement_jingle", "extension_construction"}:
        return (500, 0.0, 0.0)
    if name == "flyer_rustle":
        return (120, 0.0, 0.0)
    if name == "cart_roll_loop":
        return (0, 2.5, 14.0)
    if name == "trolley_roll_loop":
        return (0, 2.5, 14.0)
    if name == "pallet_jack_roll_loop":
        return (0, 3.0, 16.0)
    if name == "ui_slider_tick":
        return (35, 0.0, 0.0)
    if name == "ui_tab":
        return (55, 0.0, 0.0)
    if name in {"ui_toggle_on", "ui_toggle_off"}:
        return (60, 0.0, 0.0)
    if name == "ui_confirm":
        return (70, 0.0, 0.0)
    if name == "ui_photo_shutter":
        return (200, 0.0, 0.0)
    if name == "deco_apply":
        return (150, 0.0, 0.0)
    if name == "online_order_chime":
        return (400, 0.0, 0.0)
    if name == "stock_snap":
        return (60, 2.2, 12.0)
    if name == "loyalty_scan":
        return (120, 2.5, 14.0)
    if name == "pallet_jack_pump":
        return (250, 3.0, 16.0)
    if name in {"truck_arrive", "truck_reverse_beep"}:
        return (400, 7.0, 40.0)
    if name.startswith("customer_"):
        return (600, 2.6, 12.0)
    return (80, 3.0, 15.0)


def build_manifest() -> dict:
    manifest: dict = {}
    for name in EXPECTED_SFX:
        min_ms, unit_size, max_dist = get_spatial_hints(name, "sfx")
        entry = {
            "path": f"res://assets/audio/sfx/{name}.ogg",
            "loop": name == "cart_roll_loop" or name in V4_LOOPING_SFX,
            "volume_db": VOLUME_DB[name],
            "min_interval_ms": min_ms,
            "unit_size": unit_size,
            "max_distance": max_dist,
        }
        if name in V4_FOOTSTEP_SURFACE:
            entry["surface"] = V4_FOOTSTEP_SURFACE[name]
        manifest[name] = entry
    for name in EXPECTED_UI:
        manifest[name] = {
            "path": f"res://assets/audio/ui/{name}.ogg",
            "loop": False,
            "volume_db": VOLUME_DB[name],
            "min_interval_ms": 120,
            "unit_size": 1.0,
            "max_distance": 10.0,
        }
    for name in EXPECTED_AMB:
        min_ms, unit_size, max_dist = get_spatial_hints(name, "amb")
        manifest[name] = {
            "path": f"res://assets/audio/amb/{name}.ogg",
            "loop": True,
            "volume_db": VOLUME_DB[name],
            "min_interval_ms": min_ms,
            "unit_size": unit_size,
            "max_distance": max_dist,
        }
    for name in EXPECTED_MUSIC:
        min_ms, unit_size, max_dist = get_spatial_hints(name, "music")
        entry = {
            "path": f"res://assets/audio/music/{name}.ogg",
            "loop": name == "menu_theme",
            "volume_db": VOLUME_DB[name],
            "min_interval_ms": min_ms,
            "unit_size": unit_size,
            "max_distance": max_dist,
        }
        if name in V4_MUSIC_MOOD:
            entry["mood"] = V4_MUSIC_MOOD[name]
        manifest[name] = entry
    return manifest


def write_sources_md(meta_files: List[Path], out_path: Path) -> None:
    combined: Dict[str, dict] = {}
    for mf in meta_files:
        if mf.exists():
            combined.update(json.loads(mf.read_text(encoding="utf-8")))

    lines: List[str] = [
        "# Audio Asset Sources & Licences",
        "",
        f"All {len(EXPECTED_SFX) + len(EXPECTED_UI) + len(EXPECTED_AMB) + len(EXPECTED_MUSIC)} audio assets in `assets/audio/` use free commercial licences only (CC0 1.0 Public Domain, Project / CC0 original procedural synthesis, Sonniss #GameAudioGDC Royalty-Free Commercial Licence, or CC-BY 4.0 with full attribution below). This table matches the format of `docs/SOURCES.md` for merging.",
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

    for name, entry in manifest.items():
        rel = entry["path"].replace("res://", "")
        p = REPO_ROOT / rel
        if not p.exists():
            errors.append(f"MISSING: {rel}")
            continue
        meta = probe_audio(p)
        sr = meta["sr"]
        ch = meta["channels"]
        dur = meta["duration_s"]
        codec = meta["codec"]
        container = meta["container"]

        y = read_audio(p, target_sr=44100, always_2d=False)
        peak_db = 20.0 * np.log10(max(float(np.max(np.abs(y))), 1e-12))

        if sr != 44100:
            errors.append(f"BAD SR ({sr}): {rel}")
        if "ogg" not in container or codec != "vorbis":
            errors.append(f"BAD FORMAT ({container}/{codec}): {rel}")

        if rel.startswith("assets/audio/sfx/"):
            if ch != 1:
                errors.append(f"SFX NOT MONO ({ch}ch): {rel}")
            if not (-3.5 <= peak_db <= -2.5):
                errors.append(f"SFX PEAK OUT OF RANGE ({peak_db:.2f} dBFS, target -3.0 ± 0.5): {rel}")
        elif rel.startswith("assets/audio/ui/"):
            if ch != 1:
                errors.append(f"UI NOT MONO ({ch}ch): {rel}")
            if not (0.08 <= dur <= 0.80):
                errors.append(f"UI DURATION OUT OF RANGE ({dur:.2f}s, target 0.08..0.80): {rel}")
            if not (-11.0 <= peak_db <= -7.0):
                errors.append(f"UI PEAK OUT OF RANGE ({peak_db:.2f} dBFS, target -9.0 ± 2.0): {rel}")
        elif rel.startswith("assets/audio/amb/"):
            if ch != 2:
                errors.append(f"AMB NOT STEREO ({ch}ch): {rel}")
            if dur < 8.0:
                errors.append(f"AMB TOO SHORT ({dur:.1f}s): {rel}")
        elif rel.startswith("assets/audio/music/"):
            if ch != 2:
                errors.append(f"MUSIC NOT STEREO ({ch}ch): {rel}")
            lufs = measure_lufs_file(p)
            if not (-16.8 <= lufs <= -15.2):
                errors.append(f"MUSIC LUFS OUT OF RANGE ({lufs:.2f} LUFS, target -16.0 ± 0.8): {rel}")
            if name.startswith("radio_") and name != "radio_jingle":
                if not (115.0 <= dur <= 245.0):
                    errors.append(f"RADIO TRACK DURATION OUT OF 2-4 MIN ({dur:.1f}s): {rel}")
            if name.startswith("music_"):
                if not (80.0 <= dur <= 420.0):
                    errors.append(f"ADAPTIVE MUSIC TRACK DURATION OUT OF RANGE ({dur:.1f}s): {rel}")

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
