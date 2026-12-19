#!/usr/bin/env python3
"""Verify a patched G HUB Helldivers 2 profile against a pre-patch backup.

Checks that:
  * original Helldivers 2 macro IDs are still present
  * recognized stratagem macros use the official codes
  * existing key assignments are unchanged
  * newly added macros are not bound to keys
  * Desktop and other profiles are unchanged
  * every official stratagem is covered

Examples
  python3 verify_hd2.py --live ./settings.db --backup ./backups/20260101-120000/settings.db
  python3 verify_hd2.py --live-json ./settings.json --backup-json ./settings.before.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from patch_hd2_macros import (
    ARROW_HIDS,
    HD2_APP_ID,
    HID_TO_DIR,
    WASD_HIDS,
    default_settings_db,
    default_settings_json,
    find_hd2_application,
    load_items,
    load_settings_from_db,
    load_settings_from_json,
    resolve_official,
)

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE / "stratagems.json"
TYPO_NAMES = {
    "Orbital Railcannnon Strike",
    "HMG Emplcaement",
    "Orbital 120MM HE Barrage",
}


def load_settings(db: Path | None, json_path: Path | None, *, allow_defaults: bool) -> dict:
    if json_path:
        return load_settings_from_json(json_path)
    if db:
        return load_settings_from_db(db)
    if allow_defaults:
        fallback_db = default_settings_db()
        fallback_json = default_settings_json()
        if fallback_db.exists():
            return load_settings_from_db(fallback_db)
        if fallback_json.exists():
            return load_settings_from_json(fallback_json)
    raise SystemExit("No settings file found. Pass --live/--backup or --live-json/--backup-json.")


def decode(card: dict) -> tuple[str, set[str]]:
    comps = (card.get("macro") or {}).get("sequence", {}).get("simpleSequence", {}).get("components") or []
    dirs = []
    used: set[str] = set()
    for st in comps:
        kb = st.get("keyboard")
        if not kb or kb.get("isDown") is not True:
            continue
        hid = str(kb.get("hidUsage"))
        if hid == "224":
            continue
        if hid in WASD_HIDS:
            used.add("wasd")
            dirs.append(HID_TO_DIR[hid])
        elif hid in ARROW_HIDS:
            used.add("arrows")
            dirs.append(HID_TO_DIR[hid])
        else:
            used.add(hid)
            dirs.append("?")
    return "".join(dirs), used


def sequences(settings: dict, app_id: str) -> list[dict]:
    return [
        c
        for c in settings.get("cards", {}).get("cards", [])
        if c.get("applicationId") == app_id and (c.get("macro") or {}).get("type") == "SEQUENCE"
    ]


def collect_macro_ids(obj) -> set[str]:
    found: set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            for key in ("macroId", "cardId"):
                value = node.get(key)
                if isinstance(value, str):
                    found.add(value)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(obj)
    return found


def profile_for(settings: dict, app_id: str) -> dict | None:
    for profile in settings.get("profiles", {}).get("profiles", []):
        if profile.get("applicationId") == app_id:
            return profile
    return None


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Verify Helldivers 2 G HUB macros against a backup taken before patching.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--live", type=Path, help="Patched settings.db")
    ap.add_argument("--backup", type=Path, help="Backup settings.db from before the patch")
    ap.add_argument("--live-json", type=Path, help="Patched settings JSON")
    ap.add_argument("--backup-json", type=Path, help="Backup settings JSON from before the patch")
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Official stratagem list JSON")
    ap.add_argument("--app-id", default=HD2_APP_ID, help="G HUB application id for Helldivers 2")
    ap.add_argument("--direction-keys", choices=("arrows", "wasd"), default="arrows",
                    help="Expected direction keys after patching")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    items = load_items(args.data)
    by_name = {item["name"]: item for item in items}

    live_s = load_settings(args.live, args.live_json, allow_defaults=True)
    if not args.backup and not args.backup_json:
        raise SystemExit("Pass --backup or --backup-json so the verifier can compare assignments.")
    bak_s = load_settings(args.backup, args.backup_json, allow_defaults=False)

    hd2 = find_hd2_application(live_s, args.app_id) or find_hd2_application(bak_s, args.app_id)
    app_id = (hd2 or {}).get("applicationId") or args.app_id

    problems: list[str] = []
    live_seq = sequences(live_s, app_id)
    bak_seq = sequences(bak_s, app_id)
    bak_ids = {c["id"] for c in bak_seq}
    live_by = {c["id"]: c for c in live_seq}
    bak_by = {c["id"]: c for c in bak_seq}
    print(f"backup HD2 sequences: {len(bak_seq)}")
    print(f"live HD2 sequences: {len(live_seq)}")

    missing = [cid for cid in bak_ids if cid not in live_by]
    if missing:
        problems.append(f"missing original IDs: {missing}")
    print(f"original IDs kept: {len(bak_ids) - len(missing)} / {len(bak_ids)}")

    expected_kind = "arrows" if args.direction_keys == "arrows" else "wasd"
    unexpected_kind = "wasd" if expected_kind == "arrows" else "arrows"
    leftover = 0
    bad_codes = []
    typo_left = []
    ok_fixed = 0
    for cid in bak_ids:
        if cid not in live_by:
            continue
        card = live_by[cid]
        code, used = decode(card)
        if unexpected_kind in used:
            leftover += 1
        official = resolve_official(card.get("name") or "", code, by_name)
        if official is None:
            official = resolve_official(bak_by[cid].get("name") or "", decode(bak_by[cid])[0], by_name)
        if official and code != official["code"]:
            bad_codes.append((card.get("name"), cid, code, official["code"]))
        if (card.get("name") or "") in TYPO_NAMES:
            typo_left.append(card.get("name"))
        if official and code == official["code"] and unexpected_kind not in used:
            ok_fixed += 1
    print(f"original macros with official codes: {ok_fixed}")
    print(f"{unexpected_kind} remaining on original: {leftover}")
    print(f"wrong official codes: {len(bad_codes)}")
    for row in bad_codes:
        print("  BAD", row)
    print(f"typos remaining: {typo_left}")
    if leftover:
        problems.append(f"{leftover} original macros still use {unexpected_kind}")
    if bad_codes:
        problems.append(f"{len(bad_codes)} original macros have the wrong official code")
    if typo_left:
        problems.append(f"typos remaining: {typo_left}")

    new_ones = [c for c in live_seq if c["id"] not in bak_ids]
    print(f"new macros: {len(new_ones)}")

    live_profile = profile_for(live_s, app_id)
    bak_profile = profile_for(bak_s, app_id)
    if live_profile and bak_profile:
        if live_profile.get("assignments") != bak_profile.get("assignments"):
            problems.append("Helldivers 2 profile assignments list changed")
        else:
            print("Helldivers 2 profile assignments list unchanged")
    elif bak_profile and not live_profile:
        problems.append("Helldivers 2 profile missing after patch")

    assigned_ids = collect_macro_ids(live_s.get("profiles", {}))
    assigned_ids |= collect_macro_ids(live_profile or {})
    assigned_new = [c for c in new_ones if c["id"] in assigned_ids]
    print(f"new macros assigned to keys: {len(assigned_new)}")
    if assigned_new:
        problems.append("some new macros were assigned to keys")

    covered = set()
    for card in live_seq:
        code, _ = decode(card)
        official = resolve_official(card.get("name") or "", code, by_name)
        if official:
            covered.add(official["name"])
    print(f"official stratagems covered: {len(covered)} / {len(items)}")
    missing_off = [item["name"] for item in items if item["name"] not in covered]
    if missing_off:
        problems.append(f"uncovered official: {missing_off}")

    bak_non = {
        c["id"]: c
        for c in bak_s.get("cards", {}).get("cards", [])
        if c.get("applicationId") != app_id
    }
    changed_non = 0
    for card in live_s.get("cards", {}).get("cards", []):
        if card.get("applicationId") != app_id and card.get("id") in bak_non and card != bak_non[card["id"]]:
            changed_non += 1
    print(f"changed non-HD2 cards: {changed_non}")
    if changed_non:
        problems.append(f"{changed_non} non-HD2 cards changed")

    bak_other_profiles = [
        p for p in bak_s.get("profiles", {}).get("profiles", [])
        if p.get("applicationId") != app_id
    ]
    live_other_profiles = {
        p.get("applicationId"): p
        for p in live_s.get("profiles", {}).get("profiles", [])
        if p.get("applicationId") != app_id
    }
    for profile in bak_other_profiles:
        live_p = live_other_profiles.get(profile.get("applicationId"))
        if live_p != profile:
            problems.append(f"non-HD2 profile changed: {profile.get('applicationId')}")

    print("PROBLEMS:" if problems else "VERIFY_OK")
    for problem in problems:
        print(" -", problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
