#!/usr/bin/env python3
"""Smoke tests for the FFXIV animation retargeter that do not need game files."""
from __future__ import annotations

import argparse
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "retarget")]

import paplib
from retarget import pack_sort, papslot, retarget_core, skel


def run(script: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=HERE,
        check=False,
        capture_output=True,
        text=True,
    )


def make_pap(clip: str = "cbem_pose01_2lp", model_id: int = 801) -> bytes:
    info_off = 0x1A
    havok = b"HAVOKBLB" + b"\0" * 8
    havok_off = info_off + 40
    # C009 entry: magic + size/ids + string at tail
    name = clip.encode("ascii")
    c009_body_prefix = struct.pack("<IHHIII", 0, 1, 0, 0, 0, 16)
    # string offset is relative to entry start + 8
    # We'll place the string immediately after the 0x18-byte C009 header fields.
    entry = b"C009" + struct.pack("<IHHIII", 24 + len(name) + 1, 1, 0, 30, 0, 16) + name + b"\0"
    tmlb_size = 12 + len(entry)
    tmlb = b"TMLB" + struct.pack("<II", tmlb_size, 1) + entry
    tl_off = havok_off + len(havok)
    header = bytearray(info_off)
    header[0:4] = b"pap "
    struct.pack_into("<IHHBBIII", header, 4, 0x00020001, 1, model_id, 1, 1, info_off, havok_off, tl_off)
    info = bytearray(40)
    info[0:len(name)] = name
    struct.pack_into("<HHB", info, 32, 0, 0, 0)
    return bytes(header) + bytes(info) + havok + tmlb


def tiny_skeleton(scale: float) -> dict:
    bones = [
        "n_root", "n_hara", "j_kosi", "j_sebo_a", "j_sebo_b", "j_sebo_c", "j_kubi", "j_kao",
        "j_asi_a_l", "j_asi_b_l", "j_asi_c_l", "j_asi_d_l", "j_asi_e_l",
        "j_asi_a_r", "j_asi_b_r", "j_asi_c_r", "j_asi_d_r", "j_asi_e_r",
        "j_sako_l", "j_ude_a_l", "j_ude_b_l", "j_te_l",
        "j_sako_r", "j_ude_a_r", "j_ude_b_r", "j_te_r",
    ]
    parents = [
        -1, 0, 1, 2, 3, 4, 5, 6,
        2, 8, 9, 10, 11,
        2, 13, 14, 15, 16,
        5, 18, 19, 20,
        5, 22, 23, 24,
    ]
    ref = np.zeros((len(bones), 10), dtype=np.float64)
    ref[:, 6] = 1.0  # qw? wait: layout is tx ty tz qx qy qz qw sx sy sz, so qw is index 6
    ref[:, 7:10] = 1.0
    heights = {
        "n_hara": 0.9, "j_kosi": 0.05, "j_sebo_a": 0.12, "j_sebo_b": 0.12, "j_sebo_c": 0.12,
        "j_kubi": 0.1, "j_kao": 0.12,
        "j_asi_a_l": -0.05, "j_asi_b_l": -0.35, "j_asi_c_l": -0.35, "j_asi_d_l": -0.12, "j_asi_e_l": 0.0,
        "j_asi_a_r": -0.05, "j_asi_b_r": -0.35, "j_asi_c_r": -0.35, "j_asi_d_r": -0.12, "j_asi_e_r": 0.0,
        "j_sako_l": 0.08, "j_ude_a_l": 0.0, "j_ude_b_l": -0.22, "j_te_l": -0.2,
        "j_sako_r": 0.08, "j_ude_a_r": 0.0, "j_ude_b_r": -0.22, "j_te_r": -0.2,
    }
    lateral = {
        "j_asi_a_l": 0.08, "j_asi_a_r": -0.08,
        "j_sako_l": 0.12, "j_sako_r": -0.12,
    }
    for i, name in enumerate(bones):
        ref[i, 1] = heights.get(name, 0.0) * scale
        ref[i, 0] = lateral.get(name, 0.0) * scale
    # identity quaternion is (0,0,0,1) at indices 3:7
    ref[:, 3:7] = (0.0, 0.0, 0.0, 1.0)
    return dict(name="tiny", bones=bones, parents=parents, ref=ref)


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description="Smoke-test the FFXIV animation retargeter helpers.").parse_args(argv)

    help_scripts = [
        HERE / "retarget.py",
        HERE / "retarget" / "retarget.py",
        HERE / "retarget" / "pack_sort.py",
        HERE / "retarget" / "papslot.py",
        HERE / "retarget" / "havok_hashes.py",
        HERE / "retarget" / "decode_tracks.py",
        HERE / "retarget" / "contact_metrics.py",
    ]
    for script in help_scripts:
        help_run = run(script, ["--help"])
        if help_run.returncode != 0 or "usage:" not in (help_run.stdout + help_run.stderr).lower():
            print(help_run.stdout)
            print(help_run.stderr)
            print(f"FAIL: --help for {script.name}")
            return 1

    pap = make_pap()
    parsed = paplib.Pap(pap)
    if parsed.anims[0]["name"] != "cbem_pose01_2lp" or parsed.model_id != 801:
        print("FAIL: pap parse")
        return 1
    renamed = papslot.rename_clips(pap, {"cbem_pose01_2lp": "cbem_pose02_2lp"})
    if papslot.clip_names(renamed) != ["cbem_pose02_2lp"]:
        print("FAIL: slot rename")
        return 1
    raced = papslot.set_race(renamed, "c0801")
    if paplib.Pap(raced).model_id != 801:
        print("FAIL: set_race model id")
        return 1

    src = tiny_skeleton(1.0)
    dst = tiny_skeleton(1.2)
    frames = np.repeat(src["ref"][None, :, :], 3, axis=0)
    track_to_bone = list(range(len(src["bones"])))
    out, factors = retarget_core.retarget(frames, track_to_bone, src, dst, plant_feet=True)
    if out.shape != frames.shape or factors["k_h"] <= 1.0:
        print("FAIL: retarget core")
        return 1
    world = retarget_core.pose_world(out, track_to_bone, dst)
    if world.shape != (3, len(dst["bones"]), 3):
        print("FAIL: pose_world")
        return 1

    q = np.array([0.0, 0.0, 0.0, 1.0])
    if not np.allclose(skel.qmul(q, q), q):
        print("FAIL: quaternion multiply")
        return 1

    groups = [
        {"Name": "Pose 10", "Page": 0, "Priority": 0, "Options": [{"Name": "B"}, {"Name": "None"}, {"Name": "A"}]},
        {"Name": "Pose 2", "Page": 0, "Priority": 0, "Options": [{"Name": "Zed"}, {"Name": "Default"}]},
    ]
    pack_sort.sort_meta_groups(groups)
    if [g["Name"] for g in groups] != ["Pose 2", "Pose 10"]:
        print("FAIL: group sort", [g["Name"] for g in groups])
        return 1
    if [o["Name"] for o in groups[1]["Options"]] != ["None", "A", "B"]:
        print("FAIL: option sort", groups[1]["Options"])
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        pap_path = tmp_path / "clip.pap"
        pap_path.write_bytes(pap)
        hashes = tmp_path / "hashes.tsv"
        hashed = run(HERE / "retarget" / "havok_hashes.py", ["--out", str(hashes), f"sample={tmp_path}"])
        if hashed.returncode != 0 or "1" not in hashed.stdout:
            print(hashed.stdout, hashed.stderr)
            print("FAIL: havok hashes")
            return 1
        meta = tmp_path / "meta.json"
        meta.write_text(json.dumps({"Groups": groups}), encoding="utf-8")
        sorted_meta = tmp_path / "meta.sorted.json"
        packed = run(HERE / "retarget" / "pack_sort.py", [str(meta), "-o", str(sorted_meta)])
        if packed.returncode != 0 or not sorted_meta.exists():
            print(packed.stdout, packed.stderr)
            print("FAIL: pack_sort CLI")
            return 1
        slot_out = tmp_path / "slot.pap"
        slotted = run(
            HERE / "retarget" / "papslot.py",
            [str(pap_path), str(slot_out), "--kind", "pose", "--n", "3", "--race", "c0801"],
        )
        if slotted.returncode != 0 or papslot.clip_names(slot_out.read_bytes()) != ["cbem_pose03_2lp"]:
            print(slotted.stdout, slotted.stderr)
            print("FAIL: papslot CLI")
            return 1

    print("SMOKE_OK ffxiv-animation-retargeter")
    return 0


if __name__ == "__main__":
    sys.exit(main())
