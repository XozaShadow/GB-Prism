#!/usr/bin/env python3
"""Inject Helldivers 2 stratagem macros into a Logitech G HUB profile.

The patcher:
  * backs up settings.db / settings.json when asked
  * keeps existing Helldivers 2 macro IDs so key assignments stay valid
  * rewrites recognized stratagem sequences to the official codes
  * converts WASD direction keys to arrows by default
  * adds unassigned macros only for official stratagems that are not already covered
  * leaves Desktop and other profiles alone

G HUB must be fully quit before writing the live database.

Examples
  python3 patch_hd2_macros.py --dry-run
  python3 patch_hd2_macros.py --backup --write
  python3 patch_hd2_macros.py --json-in ./settings.json --json-out ./settings.patched.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import uuid
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE / "stratagems.json"

# Logitech G HUB application id for Helldivers 2. Override with --app-id if needed.
HD2_APP_ID = "6d47b8c2-658a-4576-8e84-caa2ee27e058"
UUID_NS = uuid.UUID(HD2_APP_ID)

ARROW_HID = {
    "U": ("Up", "82"),
    "D": ("Down", "80"),
    "L": ("Left", "81"),
    "R": ("Right", "79"),
}
WASD_HID = {
    "U": ("W", "26"),
    "D": ("S", "22"),
    "L": ("A", "4"),
    "R": ("D", "7"),
}
GLYPH = {"U": "↑", "D": "↓", "L": "←", "R": "→"}
DELAY_MS = 200

HID_TO_DIR = {
    "82": "U",
    "80": "D",
    "81": "L",
    "79": "R",
    "26": "U",
    "4": "L",
    "22": "D",
    "7": "R",
}
WASD_HIDS = {"26", "4", "22", "7"}
ARROW_HIDS = {"82", "80", "81", "79"}

ALIASES = {
    "Eagle Strafing Run": "Eagle Strafing Run",
    "Orbital Precision Strike": "Orbital Precision Strike",
    "Rocket Sentry": "A/MLS-4X Rocket Sentry",
    "Gatling Turret": "A/G-16 Gatling Sentry",
    "Gatling Sentry": "A/G-16 Gatling Sentry",
    "Orbital 120MM HE Barrage": "Orbital 120mm HE Barrage",
    "Orbital 120mm HE Barrage": "Orbital 120mm HE Barrage",
    "Mortar Sentry": "A/M-12 Mortar Sentry",
    "Guard Dog": "AX/AR-23 Guard Dog",
    "Grenade Launcher": "GL-21 Grenade Launcher",
    "Autocannon Sentry": "A/AC-8 Autocannon Sentry",
    "Orbital Railcannnon Strike": "Orbital Railcannon Strike",
    "Orbital Railcannon Strike": "Orbital Railcannon Strike",
    "Orbital Laser": "Orbital Laser",
    "HMG Emplcaement": "E/MG-101 HMG Emplacement",
    "HMG Emplacement": "E/MG-101 HMG Emplacement",
    "Eagle 500kg Bomb": "Eagle 500kg Bomb",
    "Heavy Machine Gun": "MG-206 Heavy Machine Gun",
    "Eagle Airstrike": "Eagle Airstrike",
    "Hellbomb": "NUX-223 Hellbomb",
    "Autocannon": "AC-8 Autocannon",
    "Guard Dog Rover": "AX/LAS-5 Guard Dog Rover",
    "SEAF Artillery": "SEAF Artillery",
    "Patriot Exosuit": "EXO-45 Patriot Exosuit",
    "Resupply": "Resupply",
    "Reinforce": "Reinforce",
    "C4 Pack": "B/MD C4 Pack",
}

TYPO_FIXES = {
    "Orbital Railcannnon Strike": "Orbital Railcannon Strike",
    "HMG Emplcaement": "HMG Emplacement",
    "Orbital 120MM HE Barrage": "Orbital 120mm HE Barrage",
}

CATEGORY_COLORS = {
    "Mission": "#edf109",
    "Orbital": "#e40c0c",
    "Eagle": "#f07a0a",
    "Support Weapons": "#12fb0e",
    "Backpacks": "#0bc7e0",
    "Sentries": "#3705eb",
    "Emplacements": "#d80bf4",
    "Mines": "#a65b14",
    "Vehicles": "#f4a7d0",
}


def default_lghub_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "LGHUB"
    return Path.home() / "AppData" / "Local" / "LGHUB"


def default_settings_db() -> Path:
    return default_lghub_dir() / "settings.db"


def default_settings_json() -> Path:
    return default_lghub_dir() / "settings.json"


def kb(display: str, hid: str, down: bool | None) -> dict:
    ev: dict = {"keyboard": {"displayName": display, "hidUsage": hid}}
    if down is True:
        ev["keyboard"]["isDown"] = True
    return ev


def delay(duration_ms: int = DELAY_MS) -> dict:
    return {"delay": {"durationMs": duration_ms}}


def hid_map(direction_keys: str) -> dict[str, tuple[str, str]]:
    return ARROW_HID if direction_keys == "arrows" else WASD_HID


def sequence_components(code: str, direction_keys: str = "arrows", delay_ms: int = DELAY_MS) -> list[dict]:
    mapping = hid_map(direction_keys)
    comps: list[dict] = [kb("Ctrl", "224", True), delay(delay_ms)]
    for ch in code:
        display, hid = mapping[ch]
        comps.extend([kb(display, hid, True), delay(delay_ms), kb(display, hid, None), delay(delay_ms)])
    comps.append(kb("Ctrl", "224", None))
    return comps


def decode_direction_code(card: dict) -> str | None:
    macro = card.get("macro") or {}
    seq = macro.get("sequence") or {}
    comps = (seq.get("simpleSequence") or {}).get("components") or []
    dirs: list[str] = []
    for st in comps:
        kb_ev = st.get("keyboard")
        if not kb_ev:
            continue
        hid = str(kb_ev.get("hidUsage"))
        if hid == "224":
            continue
        if kb_ev.get("isDown") is True:
            letter = HID_TO_DIR.get(hid)
            if not letter:
                return None
            dirs.append(letter)
    return "".join(dirs) if dirs else None


def uses_wasd(card: dict) -> bool:
    macro = card.get("macro") or {}
    seq = macro.get("sequence") or {}
    comps = (seq.get("simpleSequence") or {}).get("components") or []
    for st in comps:
        kb_ev = st.get("keyboard")
        if kb_ev and str(kb_ev.get("hidUsage")) in WASD_HIDS:
            return True
    return False


def uses_arrows(card: dict) -> bool:
    macro = card.get("macro") or {}
    seq = macro.get("sequence") or {}
    comps = (seq.get("simpleSequence") or {}).get("components") or []
    for st in comps:
        kb_ev = st.get("keyboard")
        if kb_ev and str(kb_ev.get("hidUsage")) in ARROW_HIDS:
            return True
    return False


def new_macro_name(official: str, code: str) -> str:
    return f"{official} {''.join(GLYPH[c] for c in code)}"


def card_id_for(official: str, code: str) -> str:
    return str(uuid.uuid5(UUID_NS, f"lghub-hd2-stratagem-v1:{official}:{code}"))


def build_card(official: str, code: str, category: str, app_id: str, direction_keys: str, delay_ms: int) -> dict:
    return {
        "applicationId": app_id,
        "attribute": "MACRO_PLAYBACK",
        "category": category,
        "id": card_id_for(official, code),
        "macro": {
            "onboardable": True,
            "sequence": {
                "defaultDelay": delay_ms,
                "heldSequence": {},
                "pressSequence": {},
                "releaseSequence": {},
                "showUpDown": True,
                "simpleSequence": {"components": sequence_components(code, direction_keys, delay_ms)},
                "toggleSequence": {},
                "useDefaultDelay": True,
                "useSimpleActions": True,
            },
            "type": "SEQUENCE",
        },
        "name": new_macro_name(official, code),
    }


def load_items(data_path: Path) -> list[dict]:
    payload = json.loads(data_path.read_text(encoding="utf-8"))
    if "items" in payload:
        return payload["items"]
    if "categories" in payload:
        items = []
        for rows in payload["categories"].values():
            items.extend(rows)
        return items
    raise SystemExit(f"{data_path} must contain an 'items' array")


def official_lookup(items: list[dict]) -> dict[str, dict]:
    return {item["name"]: item for item in items}


def resolve_official(name: str, converted_code: str | None, by_name: dict[str, dict]) -> dict | None:
    if name in ALIASES and ALIASES[name] in by_name:
        return by_name[ALIASES[name]]
    if name in by_name:
        return by_name[name]
    for official_name, item in by_name.items():
        if name == official_name or name.startswith(official_name + " "):
            return item
    if converted_code:
        matches = [item for item in by_name.values() if item["code"] == converted_code]
        if len(matches) == 1:
            return matches[0]
    return None


def ensure_sequence_shell(macro: dict, delay_ms: int) -> dict:
    seq = macro.setdefault("sequence", {})
    seq.setdefault("defaultDelay", delay_ms)
    seq.setdefault("heldSequence", {})
    seq.setdefault("pressSequence", {})
    seq.setdefault("releaseSequence", {})
    seq.setdefault("showUpDown", True)
    seq.setdefault("toggleSequence", {})
    seq["useDefaultDelay"] = True
    seq["useSimpleActions"] = True
    seq["simpleSequence"] = {"components": seq.get("simpleSequence", {}).get("components", [])}
    macro["type"] = "SEQUENCE"
    macro.setdefault("onboardable", True)
    return seq


def find_hd2_application(settings: dict, app_id: str) -> dict | None:
    apps = (settings.get("applications") or {}).get("applications") or []
    hd2 = next((a for a in apps if a.get("applicationId") == app_id), None)
    if hd2:
        return hd2
    for app in apps:
        name = str(app.get("name") or app.get("applicationName") or "")
        if "helldivers" in name.casefold():
            return app
    return None


def fix_existing_macros(
    settings: dict,
    items: list[dict],
    app_id: str,
    direction_keys: str,
    delay_ms: int,
) -> dict:
    by_name = official_lookup(items)
    cards = settings.setdefault("cards", {}).setdefault("cards", [])
    fixed = []
    covered: set[str] = set()
    already_ok = 0
    unknown = []

    for card in cards:
        if card.get("applicationId") != app_id:
            continue
        if (card.get("macro") or {}).get("type") != "SEQUENCE":
            continue
        converted = decode_direction_code(card)
        official = resolve_official(card.get("name") or "", converted, by_name)
        if official:
            covered.add(official["name"])

        expected_new_id = card_id_for(official["name"], official["code"]) if official else None
        if official and card.get("id") == expected_new_id:
            already_ok += 1
            continue

        target_keys_ok = uses_arrows(card) if direction_keys == "arrows" else uses_wasd(card)
        if official is None:
            if converted and not target_keys_ok:
                seq = ensure_sequence_shell(card["macro"], delay_ms)
                new_comps = sequence_components(converted, direction_keys, delay_ms)
                old_comps = seq.get("simpleSequence", {}).get("components")
                if old_comps != new_comps:
                    seq["simpleSequence"]["components"] = new_comps
                    fixed.append({
                        "id": card.get("id"),
                        "name": card.get("name"),
                        "from_code": converted,
                        "to_code": converted,
                        "converted_direction_keys": True,
                        "name_fix": None,
                        "unmapped": True,
                    })
                else:
                    already_ok += 1
            else:
                unknown.append({"id": card.get("id"), "name": card.get("name"), "code": converted})
            continue

        seq = ensure_sequence_shell(card["macro"], delay_ms)
        new_comps = sequence_components(official["code"], direction_keys, delay_ms)
        old_comps = seq.get("simpleSequence", {}).get("components")
        new_name = TYPO_FIXES.get(card.get("name") or "", card.get("name") or "")
        changes = {
            "id": card.get("id"),
            "name": card.get("name"),
            "official": official["name"],
            "from_code": converted,
            "to_code": official["code"],
            "converted_direction_keys": not target_keys_ok,
            "name_fix": new_name if new_name != card.get("name") else None,
            "code_correction": converted != official["code"],
        }
        changed = False
        if old_comps != new_comps:
            seq["simpleSequence"]["components"] = new_comps
            changed = True
        if changes["name_fix"]:
            card["name"] = new_name
            changed = True
        if changed:
            fixed.append(changes)
        else:
            already_ok += 1

    return {
        "fixed": fixed,
        "already_ok": already_ok,
        "unknown": unknown,
        "covered": sorted(covered),
    }


def add_missing_macros(
    settings: dict,
    items: list[dict],
    covered: set[str],
    app_id: str,
    direction_keys: str,
    delay_ms: int,
) -> dict:
    cards = settings.setdefault("cards", {}).setdefault("cards", [])
    existing_ids = {c.get("id") for c in cards if isinstance(c, dict)}

    hd2 = find_hd2_application(settings, app_id)
    if hd2 is None:
        raise SystemExit(
            "Helldivers 2 application was not found in G HUB settings. "
            "Launch the game once with G HUB open so the profile exists, then retry."
        )
    app_id = hd2.get("applicationId") or app_id

    commands = hd2.setdefault("commands", [])
    command_ids = {c.get("cardId") for c in commands if isinstance(c, dict)}

    colors = hd2.setdefault("categoryColors", [])
    existing_tags = {c.get("tag") for c in colors if isinstance(c, dict)}
    for tag, hexcolor in CATEGORY_COLORS.items():
        if tag not in existing_tags:
            colors.append({"hex": hexcolor, "tag": tag})
            existing_tags.add(tag)

    added_cards = 0
    added_commands = 0
    skipped = 0
    names = []
    for item in items:
        if item["name"] in covered:
            continue
        card = build_card(item["name"], item["code"], item["category"], app_id, direction_keys, delay_ms)
        cid = card["id"]
        if cid in existing_ids:
            skipped += 1
        else:
            cards.append(card)
            existing_ids.add(cid)
            added_cards += 1
            names.append(card["name"])
        if cid not in command_ids:
            commands.append({"cardId": cid, "category": item["category"], "name": card["name"]})
            command_ids.add(cid)
            added_commands += 1
        covered.add(item["name"])

    return {
        "added_cards": added_cards,
        "added_commands": added_commands,
        "skipped_existing": skipped,
        "names": names,
        "application_id": app_id,
    }


def patch_settings(
    settings: dict,
    items: list[dict],
    app_id: str = HD2_APP_ID,
    direction_keys: str = "arrows",
    delay_ms: int = DELAY_MS,
) -> dict:
    hd2 = find_hd2_application(settings, app_id)
    if hd2 and hd2.get("applicationId"):
        app_id = hd2["applicationId"]
    fix_stats = fix_existing_macros(settings, items, app_id, direction_keys, delay_ms)
    add_stats = add_missing_macros(settings, items, set(fix_stats["covered"]), app_id, direction_keys, delay_ms)
    return {"fix": fix_stats, "add": add_stats}


def read_db_blob(db_path: Path) -> tuple[sqlite3.Connection, bytes, int]:
    con = sqlite3.connect(str(db_path), timeout=30)
    con.execute("PRAGMA journal_mode=WAL")
    row = con.execute("SELECT _id, file FROM data").fetchone()
    if not row:
        con.close()
        raise SystemExit(f"{db_path} has no data row.")
    return con, row[1], row[0]


def write_db_blob(con: sqlite3.Connection, row_id: int, blob: bytes) -> None:
    con.execute(
        "UPDATE data SET file = ?, _date_created = current_timestamp WHERE _id = ?",
        (blob, row_id),
    )
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.commit()


def load_settings_from_db(db_path: Path) -> dict:
    con, blob, _ = read_db_blob(db_path)
    try:
        return json.loads(blob.decode("utf-8"))
    finally:
        con.close()


def load_settings_from_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def backup_settings(source: Path, backup_dir: Path) -> list[Path]:
    backup_dir.mkdir(parents=True, exist_ok=True)
    copied = []
    candidates = [source]
    if source.suffix == ".db":
        candidates.extend([Path(str(source) + "-wal"), Path(str(source) + "-shm")])
        json_sibling = source.with_name("settings.json")
        if json_sibling.exists():
            candidates.append(json_sibling)
    elif source.name == "settings.json":
        db_sibling = source.with_name("settings.db")
        if db_sibling.exists():
            candidates.extend([
                db_sibling,
                Path(str(db_sibling) + "-wal"),
                Path(str(db_sibling) + "-shm"),
            ])
    seen = set()
    for src in candidates:
        if src in seen or not src.exists():
            continue
        seen.add(src)
        dest = backup_dir / src.name
        shutil.copy2(src, dest)
        copied.append(dest)
    return copied


def summarize(stats: dict) -> None:
    fix = stats["fix"]
    add = stats["add"]
    print(json.dumps({
        "fixed_count": len(fix["fixed"]),
        "already_ok": fix["already_ok"],
        "unknown_existing": len(fix["unknown"]),
        "covered_official": len(fix["covered"]),
        "added_cards": add["added_cards"],
        "added_commands": add["added_commands"],
        "skipped_existing_new": add["skipped_existing"],
        "application_id": add.get("application_id"),
        "code_corrections": [
            {
                "name": f["name"],
                "id": f["id"],
                "from": f.get("from_code"),
                "to": f.get("to_code"),
                "name_fix": f.get("name_fix"),
                "converted_direction_keys": f.get("converted_direction_keys"),
                "code_correction": f.get("code_correction"),
            }
            for f in fix["fixed"]
        ],
        "unknown": fix["unknown"],
        "new_macro_names": add["names"],
    }, indent=2, ensure_ascii=False))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Patch Logitech G HUB settings with Helldivers 2 stratagem macros.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--db", type=Path, default=None, help="Path to G HUB settings.db")
    ap.add_argument("--json-in", type=Path, help="Read settings JSON instead of settings.db")
    ap.add_argument("--json-out", type=Path, help="Write patched settings JSON to this file")
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Official stratagem list JSON")
    ap.add_argument("--app-id", default=HD2_APP_ID, help="G HUB application id for Helldivers 2")
    ap.add_argument("--direction-keys", choices=("arrows", "wasd"), default="arrows",
                    help="Direction keys written into stratagem macros")
    ap.add_argument("--delay-ms", type=int, default=DELAY_MS, help="Delay between macro events, in milliseconds")
    ap.add_argument("--backup", action="store_true", help="Copy settings files to --backup-dir before writing")
    ap.add_argument("--backup-dir", type=Path, help="Backup folder (default: ./backups/<timestamp>)")
    ap.add_argument("--write", "--write-db", dest="write", action="store_true",
                    help="Write the patched settings back to --db or --json-in")
    ap.add_argument("--dry-run", action="store_true", help="Show what would change without writing")
    return ap.parse_args(argv)


def resolve_input(args: argparse.Namespace) -> tuple[str, Path]:
    if args.json_in:
        return "json", args.json_in
    if args.db:
        return "db", args.db
    db = default_settings_db()
    js = default_settings_json()
    if db.exists():
        return "db", db
    if js.exists():
        return "json", js
    raise SystemExit(
        f"No G HUB settings found. Expected {db} or {js}. "
        "Pass --db or --json-in explicitly."
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    items = load_items(args.data)
    kind, source = resolve_input(args)
    if not source.exists():
        raise SystemExit(f"Settings file not found: {source}")

    if kind == "json":
        settings = load_settings_from_json(source)
        con = None
        row_id = None
    else:
        con, blob, row_id = read_db_blob(source)
        settings = json.loads(blob.decode("utf-8"))

    stats = patch_settings(settings, items, args.app_id, args.direction_keys, args.delay_ms)
    blob_out = json.dumps(settings, indent=2, ensure_ascii=False).encode("utf-8")
    summarize(stats)

    if args.backup:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_dir = args.backup_dir or (HERE / "backups" / stamp)
        copied = backup_settings(source, backup_dir)
        print("Backup:")
        for path in copied:
            print(f"  {path}")

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_bytes(blob_out)
        print(f"Wrote JSON {args.json_out} ({len(blob_out)} bytes)")

    if args.write and not args.dry_run:
        if kind == "json":
            source.write_bytes(blob_out)
            print(f"Updated {source}")
        else:
            if con is None:
                con, _, row_id = read_db_blob(source)
            write_db_blob(con, row_id, blob_out)
            print(f"Updated {source}")
    elif args.dry_run:
        print("Dry run: no settings files were written.")

    if con is not None:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
