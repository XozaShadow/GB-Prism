#!/usr/bin/env python3
"""Smoke test for the DIM vault audit using tiny synthetic CSV exports."""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "audit_vault.py"

WEAPON_FIELDS = [
    "Name", "Hash", "Id", "Tag", "Notes", "Rarity", "Tier", "Type", "Equippable",
    "Owner", "Locked", "Equipped", "Loadouts", "Holofoil", "Crafted", "Crafted Level",
    "Masterwork Tier", "Power", "Season", "Event", "Year", "Element", "Category",
    "Perks 0", "Perks 1", "Perks 2",
]
ARMOR_FIELDS = [
    "Name", "Hash", "Id", "Tag", "Notes", "Rarity", "Tier", "Type", "Equippable",
    "Owner", "Locked", "Equipped", "Loadouts", "Holofoil", "Power", "Season",
    "Masterwork Tier", "Weapons (Base)", "Health (Base)", "Class (Base)",
    "Grenade (Base)", "Super (Base)", "Melee (Base)",
]


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=HERE,
        check=False,
        capture_output=True,
        text=True,
    )


def write_csv(path: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fields})


def read_tagged(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description="Smoke-test the DIM vault audit.").parse_args(argv)
    help_run = run(["--help"])
    if help_run.returncode != 0 or "--weapons" not in help_run.stdout:
        print(help_run.stdout)
        print(help_run.stderr)
        print("FAIL: --help")
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        weapons = tmp_path / "weapons.csv"
        armor = tmp_path / "armor.csv"
        out = tmp_path / "out"
        write_csv(weapons, WEAPON_FIELDS, [
            {
                "Name": "Sample Rifle", "Hash": "1", "Id": "w1", "Tag": "", "Rarity": "Legendary",
                "Tier": "3", "Type": "Auto Rifle", "Power": "1900", "Season": "20", "Category": "KineticSlot",
                "Perks 0": "Arrowhead Brake*", "Perks 1": "Frenzy*", "Perks 2": "Reconstruction",
            },
            {
                "Name": "Sample Rifle", "Hash": "1", "Id": "w2", "Tag": "", "Rarity": "Legendary",
                "Tier": "1", "Type": "Auto Rifle", "Power": "1910", "Season": "20", "Category": "KineticSlot",
                "Perks 0": "Arrowhead Brake*", "Perks 1": "Pulse Monitor*",
            },
            {
                "Name": "Sample Rifle", "Hash": "2", "Id": "w3", "Tag": "", "Rarity": "Legendary",
                "Tier": "2", "Type": "Auto Rifle", "Power": "1905", "Season": "27", "Category": "KineticSlot",
                "Perks 0": "Corkscrew Rifling*", "Perks 1": "Frenzy*",
            },
            {
                "Name": "Crafted Sample", "Hash": "3", "Id": "w4", "Tag": "", "Rarity": "Legendary",
                "Tier": "4", "Type": "Hand Cannon", "Power": "1900", "Season": "18", "Category": "Energy",
                "Crafted": "crafted", "Crafted Level": "20",
                "Perks 0": "Smallbore*", "Perks 1": "Eye of the Storm*",
            },
            {
                "Name": "Exotic Sample", "Hash": "4", "Id": "w5", "Tag": "", "Rarity": "Exotic",
                "Tier": "0", "Type": "Trace Rifle", "Power": "1900", "Season": "12", "Category": "Energy",
                "Perks 0": "Exotic Sample Catalyst*",
            },
            {
                "Name": "Shiny Sample", "Hash": "5", "Id": "w6", "Tag": "", "Rarity": "Legendary",
                "Tier": "5", "Type": "Shotgun", "Power": "1900", "Season": "24", "Category": "Energy",
                "Holofoil": "true", "Perks 0": "Barrel Shroud*",
            },
        ])
        write_csv(armor, ARMOR_FIELDS, [
            {
                "Name": "Sample Helm", "Hash": "10", "Id": "a1", "Tag": "", "Rarity": "Legendary",
                "Tier": "5", "Type": "Helmet", "Equippable": "Hunter", "Power": "1900",
                "Weapons (Base)": "20", "Health (Base)": "10", "Class (Base)": "15",
                "Grenade (Base)": "12", "Super (Base)": "8", "Melee (Base)": "18",
            },
            {
                "Name": "Sample Helm", "Hash": "10", "Id": "a2", "Tag": "", "Rarity": "Legendary",
                "Tier": "2", "Type": "Helmet", "Equippable": "Hunter", "Power": "1912",
                "Weapons (Base)": "6", "Health (Base)": "6", "Class (Base)": "6",
                "Grenade (Base)": "6", "Super (Base)": "6", "Melee (Base)": "6",
            },
            {
                "Name": "Titan Helm", "Hash": "11", "Id": "a3", "Tag": "favorite", "Rarity": "Legendary",
                "Tier": "3", "Type": "Helmet", "Equippable": "Titan", "Power": "1900",
                "Weapons (Base)": "10", "Health (Base)": "10", "Class (Base)": "10",
                "Grenade (Base)": "10", "Super (Base)": "10", "Melee (Base)": "10",
            },
        ])
        result = run([
            "--weapons", str(weapons),
            "--armor", str(armor),
            "--output", str(out),
            "--playstyle", "pve",
            "--class", "hunter",
            "--group-by", "name-season",
        ])
        if result.returncode != 0:
            print(result.stdout)
            print(result.stderr)
            print("FAIL: audit run")
            return 1
        tagged_w = {row["Id"]: row for row in read_tagged(out / "destiny-weapon-tagged.csv")}
        if tagged_w["w1"]["Tag"] != "keep" or tagged_w["w2"]["Tag"] not in {"junk", "infuse"}:
            print("FAIL: weapon duplicate grouping", tagged_w["w1"]["Tag"], tagged_w["w2"]["Tag"])
            return 1
        if tagged_w["w3"]["Tag"] != "keep":
            print("FAIL: season reissue should stay its own group", tagged_w["w3"]["Tag"])
            return 1
        if tagged_w["w4"]["Tag"] != "favorite" or tagged_w["w5"]["Tag"] != "favorite" or tagged_w["w6"]["Tag"] != "favorite":
            print("FAIL: crafted/catalyst/shiny protection")
            return 1
        tagged_a = {row["Id"]: row for row in read_tagged(out / "destiny-armor-tagged.csv")}
        if tagged_a["a1"]["Tag"] != "keep" or tagged_a["a2"]["Tag"] not in {"junk", "infuse"}:
            print("FAIL: armor duplicate grouping", tagged_a["a1"]["Tag"], tagged_a["a2"]["Tag"])
            return 1
        if tagged_a["a3"]["Tag"] != "favorite":
            print("FAIL: class filter should leave other-class rows unchanged", tagged_a["a3"]["Tag"])
            return 1
        report = (out / "DIM-audit.md").read_text(encoding="utf-8")
        if "Import tags/notes from CSV" not in report:
            print("FAIL: report missing import notes")
            return 1

    print("SMOKE_OK destiny2-dim-vault-audit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
