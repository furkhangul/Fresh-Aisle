#!/usr/bin/env python3
"""Optimize Fresh Aisle GLBs in-place:
1. Create assets/textures/metal_brushed/orm.png (R=AO 255, G=roughness, B=metallic).
2. Enforce backface culling (doubleSided: false) on all opaque/solid materials,
   keeping doubleSided: true ONLY on glass, leaves, labels, and thin planes.
3. Replace embedded copies of shared textures (assets/textures/* and
   assets/characters/shared/*) with external relative glTF URIs and compact
   the GLB binary chunk to drop all redundant bytes.
4. Set gltf/embedded_image_handling=2 in existing .glb.import files and delete
   extracted <glb_stem>_*.png sidecar files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
from PIL import Image
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ASSETS_DIR = os.path.join(REPO_ROOT, "assets")

DOUBLE_SIDED_ALLOW = {
    "fridge_glass",
    "freezer_glass",
    "door_glass",
    "butcher_glass",
    "deli_glass",
    "plant_leaf",
    "tag_white",
    "tag_accent",
    "screen_mat",
    "win_glass",
    "facade_window",
    "facade_win_b",
    "tree_foliage",
    "tree_foliage_sun",
    # V4 seasonal dressing thin/translucent materials
    "banner_fabric",
    "bunting_fabric",
    "cobweb_mat",
    "foliage_leaf",
    "lantern_glass",
    "poster_canvas",
    "ribbon_thin",
}

SHARED_CHAR_NAME_MAP = {
    "body_female_nrm": os.path.join("characters", "shared", "body_female_nrm.png"),
    "body_female_rgh": os.path.join("characters", "shared", "body_female_rgh.png"),
    "body_male_nrm": os.path.join("characters", "shared", "body_male_nrm.png"),
    "body_male_rgh": os.path.join("characters", "shared", "body_male_rgh.png"),
}


def build_metal_orm() -> None:
    d = os.path.join(ASSETS_DIR, "textures", "metal_brushed")
    rgh = np.array(Image.open(os.path.join(d, "roughness.png")).convert("L"), dtype=np.uint8)
    met = np.array(Image.open(os.path.join(d, "metallic.png")).convert("L"), dtype=np.uint8)
    ao = np.full_like(rgh, 255)
    orm = np.stack([ao, rgh, met], axis=-1)
    out = os.path.join(d, "orm.png")
    tmp = out + ".tmp.png"
    Image.fromarray(orm, mode="RGB").save(tmp, "PNG")
    os.replace(tmp, out)
    print(f"Created {os.path.relpath(out, REPO_ROOT)} ({os.path.getsize(out)} B)")


def build_hash_map() -> dict[str, str]:
    hmap: dict[str, str] = {}
    for base in ("textures", os.path.join("characters", "shared")):
        root = os.path.join(ASSETS_DIR, base)
        if not os.path.isdir(root):
            continue
        for dp, _, files in os.walk(root):
            for f in sorted(files):
                if not f.endswith(".png") or f == "orm.png":
                    continue
                p = os.path.join(dp, f)
                h = hashlib.md5(open(p, "rb").read()).hexdigest()
                hmap.setdefault(h, p)
    return hmap


def read_glb(path: str) -> tuple[dict, bytes]:
    with open(path, "rb") as fp:
        magic, ver, _length = struct.unpack("<III", fp.read(12))
        if magic != 0x46546C67 or ver != 2:
            raise ValueError(f"Not a GLB v2 file: {path}")
        clen, ctype = struct.unpack("<II", fp.read(8))
        if ctype != 0x4E4F534A:
            raise ValueError(f"Missing JSON chunk: {path}")
        j = json.loads(fp.read(clen).decode("utf-8"))
        blen, btype = struct.unpack("<II", fp.read(8))
        if btype != 0x004E4942:
            raise ValueError(f"Missing BIN chunk: {path}")
        bdata = fp.read(blen)
    return j, bdata


def write_glb_atomic(path: str, j: dict, bdata: bytes) -> int:
    pad_b = (4 - (len(bdata) % 4)) % 4
    bdata = bdata + (b"\x00" * pad_b)
    j_bytes = json.dumps(j, separators=(",", ":")).encode("utf-8")
    pad_j = (4 - (len(j_bytes) % 4)) % 4
    j_bytes = j_bytes + (b" " * pad_j)
    total = 12 + 8 + len(j_bytes) + 8 + len(bdata)
    tmp = path + ".tmp"
    with open(tmp, "wb") as fp:
        fp.write(struct.pack("<III", 0x46546C67, 2, total))
        fp.write(struct.pack("<II", len(j_bytes), 0x4E4F534A))
        fp.write(j_bytes)
        fp.write(struct.pack("<II", len(bdata), 0x004E4942))
        fp.write(bdata)
    os.replace(tmp, path)
    return total


def compact_buffer_views(j: dict, bdata: bytes) -> bytes:
    """Keep only bufferViews still referenced by accessors or images."""
    used: set[int] = set()
    for acc in j.get("accessors", []):
        if "bufferView" in acc:
            used.add(acc["bufferView"])
        if "sparse" in acc:
            sp = acc["sparse"]
            if "indices" in sp and "bufferView" in sp["indices"]:
                used.add(sp["indices"]["bufferView"])
            if "values" in sp and "bufferView" in sp["values"]:
                used.add(sp["values"]["bufferView"])
    for img in j.get("images", []):
        if "bufferView" in img:
            used.add(img["bufferView"])

    old_bvs = j.get("bufferViews", [])
    remap: dict[int, int] = {}
    new_bvs: list[dict] = []
    chunks: list[bytes] = []
    offset = 0

    for old_idx, bv in enumerate(old_bvs):
        if old_idx not in used:
            continue
        start = bv.get("byteOffset", 0)
        length = bv["byteLength"]
        raw = bdata[start : start + length]
        # 4-byte align each bufferView
        pad = (4 - (offset % 4)) % 4
        if pad:
            chunks.append(b"\x00" * pad)
            offset += pad
        nbv = dict(bv)
        nbv["buffer"] = 0
        nbv["byteOffset"] = offset
        nbv["byteLength"] = length
        remap[old_idx] = len(new_bvs)
        new_bvs.append(nbv)
        chunks.append(raw)
        offset += length

    # Remap all references
    for acc in j.get("accessors", []):
        if "bufferView" in acc:
            acc["bufferView"] = remap[acc["bufferView"]]
        if "sparse" in acc:
            sp = acc["sparse"]
            if "indices" in sp and "bufferView" in sp["indices"]:
                sp["indices"]["bufferView"] = remap[sp["indices"]["bufferView"]]
            if "values" in sp and "bufferView" in sp["values"]:
                sp["values"]["bufferView"] = remap[sp["values"]["bufferView"]]
    for img in j.get("images", []):
        if "bufferView" in img:
            img["bufferView"] = remap[img["bufferView"]]

    new_bin = b"".join(chunks)
    pad = (4 - (len(new_bin) % 4)) % 4
    if pad:
        new_bin += b"\x00" * pad
    j["bufferViews"] = new_bvs
    j["buffers"] = [{"byteLength": len(new_bin)}]
    return new_bin


def optimize_glb(path: str, hmap: dict[str, str]) -> tuple[int, int, int, int]:
    orig_size = os.path.getsize(path)
    j, bdata = read_glb(path)
    glb_dir = os.path.dirname(path)
    bvs = j.get("bufferViews", [])
    images = j.get("images", [])
    textures = j.get("textures", [])

    # 1. Backface culling check
    for m in j.get("materials", []):
        mname = m.get("name", "")
        if mname in DOUBLE_SIDED_ALLOW:
            m["doubleSided"] = True
        else:
            m["doubleSided"] = False

    # 2. Direct hash matching for embedded images (plus canonical shared char name fallback)
    externalized = 0
    for img in images:
        if "bufferView" not in img:
            continue
        bv = bvs[img["bufferView"]]
        raw = bdata[bv.get("byteOffset", 0) : bv.get("byteOffset", 0) + bv["byteLength"]]
        h = hashlib.md5(raw).hexdigest()
        target_abs = hmap.get(h)
        if target_abs is None:
            iname = img.get("name", "")
            for key, rel_shared in SHARED_CHAR_NAME_MAP.items():
                if iname == key or iname.startswith(key + "."):
                    cand = os.path.join(ASSETS_DIR, rel_shared)
                    if os.path.isfile(cand):
                        target_abs = cand
                        break
        if target_abs is not None:
            rel = os.path.relpath(target_abs, glb_dir).replace(os.sep, "/")
            img.pop("bufferView", None)
            img.pop("mimeType", None)
            img["uri"] = rel
            externalized += 1

    # 3. For materials whose baseColorTexture/normalTexture already points to
    #    assets/textures/<folder>/(albedo|normal).png, also point their
    #    metallicRoughnessTexture to roughness.png (or orm.png for metal_brushed).
    for m in j.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})
        mr_ref = pbr.get("metallicRoughnessTexture")
        if not mr_ref:
            continue
        tex_folder: str | None = None
        for tref in (pbr.get("baseColorTexture"), m.get("normalTexture")):
            if not tref:
                continue
            src = textures[tref["index"]].get("source")
            if src is None:
                continue
            uri = images[src].get("uri", "")
            if uri.startswith("../textures/"):
                parts = uri.split("/")
                if len(parts) >= 4:
                    tex_folder = parts[2]
                    break
        if not tex_folder:
            continue
        mr_src = textures[mr_ref["index"]].get("source")
        if mr_src is None:
            continue
        mr_img = images[mr_src]
        if "bufferView" not in mr_img:
            continue
        folder_abs = os.path.join(ASSETS_DIR, "textures", tex_folder)
        orm_abs = os.path.join(folder_abs, "orm.png")
        rgh_abs = os.path.join(folder_abs, "roughness.png")
        target = orm_abs if (tex_folder == "metal_brushed" and os.path.isfile(orm_abs)) else rgh_abs
        if os.path.isfile(target):
            rel = os.path.relpath(target, glb_dir).replace(os.sep, "/")
            mr_img.pop("bufferView", None)
            mr_img.pop("mimeType", None)
            mr_img["uri"] = rel
            if tex_folder == "metal_brushed":
                pbr["metallicFactor"] = 1.0
                pbr["roughnessFactor"] = 1.0
            externalized += 1

    # 4. Compact binary chunk if anything changed
    new_bin = compact_buffer_views(j, bdata)
    new_size = write_glb_atomic(path, j, new_bin)

    ds_count = sum(1 for m in j.get("materials", []) if m.get("doubleSided", False))
    return orig_size, new_size, externalized, ds_count


def _iter_glb_dirs():
    for sub in ("products", "props", "building", "characters", "seasonal"):
        root = os.path.join(ASSETS_DIR, sub)
        if not os.path.isdir(root):
            continue
        for dp, _dirs, _files in os.walk(root):
            yield dp


def update_import_files_and_remove_sidecars(only_paths: set[str] | None = None) -> tuple[int, int]:
    imp_updated = 0
    sidecars_removed = 0
    only_dirs = {os.path.dirname(p) for p in only_paths} if only_paths else None
    only_stems_by_dir: dict[str, set[str]] = {}
    if only_paths:
        for p in only_paths:
            only_stems_by_dir.setdefault(os.path.dirname(p), set()).add(os.path.splitext(os.path.basename(p))[0])

    for d in _iter_glb_dirs():
        if only_dirs is not None and d not in only_dirs:
            continue
        stems = (
            sorted(only_stems_by_dir.get(d, set()))
            if only_paths is not None
            else [f[:-4] for f in os.listdir(d) if f.endswith(".glb")]
        )
        for f in sorted(os.listdir(d)):
            p = os.path.join(d, f)
            if not os.path.isfile(p):
                continue
            if f.endswith(".glb.import"):
                glb_path = p[:-7]
                if only_paths is not None and glb_path not in only_paths:
                    continue
                txt = open(p, "r", encoding="utf-8").read()
                if "gltf/embedded_image_handling=1" in txt:
                    txt = txt.replace("gltf/embedded_image_handling=1", "gltf/embedded_image_handling=2")
                    open(p, "w", encoding="utf-8").write(txt)
                    imp_updated += 1
            elif f.endswith(".png") and any(f.startswith(s + "_") for s in stems):
                os.remove(p)
                sidecars_removed += 1
                imp = p + ".import"
                if os.path.isfile(imp):
                    os.remove(imp)
    return imp_updated, sidecars_removed


def main() -> None:
    parser = argparse.ArgumentParser(description="Optimize Fresh Aisle GLBs in-place")
    parser.add_argument(
        "--paths",
        nargs="*",
        default=None,
        help="Optional list of specific GLB paths (repo-relative or absolute) to optimize instead of all GLBs",
    )
    parser.add_argument(
        "--skip-orm",
        action="store_true",
        help="Do not regenerate assets/textures/metal_brushed/orm.png",
    )
    parser.add_argument(
        "--imports-only",
        action="store_true",
        help="Only flip .glb.import embedded_image_handling=2 and delete extracted sidecar PNGs",
    )
    args = parser.parse_args()

    only_paths: set[str] | None = None
    if args.paths:
        only_paths = set()
        for raw_p in args.paths:
            abs_p = raw_p if os.path.isabs(raw_p) else os.path.join(REPO_ROOT, raw_p)
            abs_p = os.path.abspath(abs_p)
            if os.path.isdir(abs_p):
                for dp, _, files in os.walk(abs_p):
                    for fn in files:
                        if fn.endswith(".glb"):
                            only_paths.add(os.path.abspath(os.path.join(dp, fn)))
            elif os.path.isfile(abs_p):
                only_paths.add(abs_p)
            else:
                print(f"WARN: path not found: {raw_p}")

    if not args.imports_only:
        if not args.skip_orm and only_paths is None:
            build_metal_orm()
        hmap = build_hash_map()
        print(f"Indexed {len(hmap)} shared PNG hashes.")

        tot_before = tot_after = tot_ext = tot_ds = tot_mats = tot_glbs = 0
        if only_paths is not None:
            targets = sorted(only_paths)
            for p in targets:
                orig, new, ext, ds = optimize_glb(p, hmap)
                j, _ = read_glb(p)
                tot_mats += len(j.get("materials", []))
                tot_before += orig
                tot_after += new
                tot_ext += ext
                tot_ds += ds
                tot_glbs += 1
                print(
                    f"  {os.path.relpath(p, REPO_ROOT):52s} | {orig/1048576:5.2f} -> {new/1048576:5.2f} MB "
                    f"| ext={ext:2d} | ds={ds:2d}"
                )
        else:
            for sub in ("products", "props", "building", "characters", "seasonal"):
                sb = sa = se = sds = sc = 0
                sub_root = os.path.join(ASSETS_DIR, sub)
                if not os.path.isdir(sub_root):
                    continue
                for dp, _, files in os.walk(sub_root):
                    for f in sorted(files):
                        if not f.endswith(".glb"):
                            continue
                        p = os.path.join(dp, f)
                        orig, new, ext, ds = optimize_glb(p, hmap)
                        j, _ = read_glb(p)
                        tot_mats += len(j.get("materials", []))
                        sb += orig
                        sa += new
                        se += ext
                        sds += ds
                        sc += 1
                tot_before += sb
                tot_after += sa
                tot_ext += se
                tot_ds += sds
                tot_glbs += sc
                print(
                    f"  {sub:12s}: {sc:3d} GLBs | {sb/1048576:6.2f} -> {sa/1048576:6.2f} MB "
                    f"| externalized={se:3d} | doubleSided={sds:2d}"
                )

        print(
            f"TOTAL: {tot_glbs} GLBs | {tot_before/1048576:.2f} -> {tot_after/1048576:.2f} MB "
            f"| externalized={tot_ext} | doubleSided={tot_ds}/{tot_mats}"
        )

    imp_up, sc_rm = update_import_files_and_remove_sidecars(only_paths)
    print(f"Updated {imp_up} .glb.import files (embedded_image_handling=2); removed {sc_rm} sidecar PNGs.")


if __name__ == "__main__":
    main()
