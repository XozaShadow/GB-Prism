#!/usr/bin/env python3
"""Smoke test for the G HUB Helldivers 2 macro tools using a fake settings database."""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATCHER = HERE / "patch_hd2_macros.py"
VERIFIER = HERE / "verify_hd2.py"
HD2 = "6d47b8c2-658a-4576-8e84-caa2ee27e058"
DESK = "11111111-1111-1111-1111-111111111111"
EXISTING_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
DESK_CARD = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"


def wasd_sequence(code: str) -> list[dict]:
    hid = {"U": ("W", "26"), "D": ("S", "22"), "L": ("A", "4"), "R": ("D", "7")}
    comps = [{"keyboard": {"displayName": "Ctrl", "hidUsage": "224", "isDown": True}}, {"delay": {"durationMs": 50}}]
    for ch in code:
        display, usage = hid[ch]
        comps.extend([
            {"keyboard": {"displayName": display, "hidUsage": usage, "isDown": True}},
            {"delay": {"durationMs": 50}},
            {"keyboard": {"displayName": display, "hidUsage": usage}},
            {"delay": {"durationMs": 50}},
        ])
    comps.append({"keyboard": {"displayName": "Ctrl", "hidUsage": "224"}})
    return comps


def fake_settings() -> dict:
    return {
        "applications": {
            "applications": [
                {
                    "applicationId": HD2,
                    "name": "HELLDIVERS 2",
                    "commands": [{"cardId": EXISTING_ID, "category": "Mission", "name": "Reinforce"}],
                    "categoryColors": [],
                }
            ]
        },
        "cards": {
            "cards": [
                {
                    "applicationId": HD2,
                    "attribute": "MACRO_PLAYBACK",
                    "category": "Mission",
                    "id": EXISTING_ID,
                    "name": "Reinforce",
                    "macro": {
                        "type": "SEQUENCE",
                        "onboardable": True,
                        "sequence": {
                            "simpleSequence": {"components": wasd_sequence("UDRLU")},
                        },
                    },
                },
                {
                    "applicationId": DESK,
                    "attribute": "MACRO_PLAYBACK",
                    "id": DESK_CARD,
                    "name": "Desktop sample",
                    "macro": {
                        "type": "SEQUENCE",
                        "sequence": {"simpleSequence": {"components": []}},
                    },
                },
            ]
        },
        "profiles": {
            "profiles": [
                {
                    "applicationId": HD2,
                    "assignments": [{"cardId": EXISTING_ID, "slotId": "g1"}],
                },
                {
                    "applicationId": DESK,
                    "assignments": [{"cardId": DESK_CARD, "slotId": "g2"}],
                },
            ]
        },
    }


def write_db(path: Path, settings: dict) -> None:
    if path.exists():
        path.unlink()
    con = sqlite3.connect(str(path))
    con.execute("CREATE TABLE data (_id INTEGER PRIMARY KEY, file BLOB, _date_created TEXT)")
    blob = json.dumps(settings, indent=2).encode("utf-8")
    con.execute("INSERT INTO data (_id, file, _date_created) VALUES (1, ?, current_timestamp)", (blob,))
    con.commit()
    con.close()


def read_db(path: Path) -> dict:
    con = sqlite3.connect(str(path))
    blob = con.execute("SELECT file FROM data").fetchone()[0]
    con.close()
    return json.loads(blob.decode("utf-8"))


def run(script: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=HERE,
        check=False,
        capture_output=True,
        text=True,
    )


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description="Smoke-test the G HUB Helldivers 2 macro tools with a fake settings database.").parse_args(argv)
    for script in (PATCHER, VERIFIER):
        help_run = run(script, ["--help"])
        if help_run.returncode != 0 or "usage:" not in help_run.stdout:
            print(help_run.stdout)
            print(help_run.stderr)
            print(f"FAIL: --help for {script.name}")
            return 1

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        live = tmp_path / "settings.db"
        backup = tmp_path / "settings.backup.db"
        write_db(live, fake_settings())
        write_db(backup, fake_settings())

        dry = run(PATCHER, ["--db", str(live), "--dry-run"])
        if dry.returncode != 0:
            print(dry.stdout)
            print(dry.stderr)
            print("FAIL: dry-run")
            return 1
        before = read_db(live)
        if before["cards"]["cards"][0]["macro"]["sequence"]["simpleSequence"]["components"][2]["keyboard"]["hidUsage"] != "26":
            print("FAIL: dry-run wrote to the database")
            return 1

        patched = run(PATCHER, ["--db", str(live), "--write", "--direction-keys", "arrows"])
        if patched.returncode != 0:
            print(patched.stdout)
            print(patched.stderr)
            print("FAIL: patch write")
            return 1

        live_settings = read_db(live)
        reinforce = next(c for c in live_settings["cards"]["cards"] if c["id"] == EXISTING_ID)
        hid_downs = [
            st["keyboard"]["hidUsage"]
            for st in reinforce["macro"]["sequence"]["simpleSequence"]["components"]
            if st.get("keyboard", {}).get("isDown") and st["keyboard"]["hidUsage"] != "224"
        ]
        if hid_downs != ["82", "80", "79", "81", "82"]:
            print("FAIL: Reinforce was not converted to arrows", hid_downs)
            return 1
        assignments = live_settings["profiles"]["profiles"][0]["assignments"]
        if assignments != [{"cardId": EXISTING_ID, "slotId": "g1"}]:
            print("FAIL: existing assignment changed", assignments)
            return 1
        desk = next(c for c in live_settings["cards"]["cards"] if c["id"] == DESK_CARD)
        if desk["name"] != "Desktop sample":
            print("FAIL: desktop card changed")
            return 1

        verify = run(VERIFIER, ["--live", str(live), "--backup", str(backup)])
        if verify.returncode != 0 or "VERIFY_OK" not in verify.stdout:
            print(verify.stdout)
            print(verify.stderr)
            print("FAIL: verify")
            return 1

        json_in = tmp_path / "settings.json"
        json_out = tmp_path / "settings.patched.json"
        json_in.write_text(json.dumps(fake_settings(), indent=2), encoding="utf-8")
        json_patch = run(PATCHER, ["--json-in", str(json_in), "--json-out", str(json_out)])
        if json_patch.returncode != 0 or not json_out.exists():
            print(json_patch.stdout)
            print(json_patch.stderr)
            print("FAIL: json patch")
            return 1
        json_verify = run(VERIFIER, ["--live-json", str(json_out), "--backup-json", str(json_in)])
        if json_verify.returncode != 0 or "VERIFY_OK" not in json_verify.stdout:
            print(json_verify.stdout)
            print(json_verify.stderr)
            print("FAIL: json verify")
            return 1

    print("SMOKE_OK lghub-helldivers2-macros")
    return 0


if __name__ == "__main__":
    sys.exit(main())
