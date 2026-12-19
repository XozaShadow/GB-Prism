#!/usr/bin/env python3
"""Audit Destiny 2 DIM CSV exports and recommend reviewable tags.

Reads DIM weapon and/or armor spreadsheets, groups duplicates, protects
configured keepers, and writes tagged CSVs plus a Markdown report. Nothing is
imported into DIM automatically.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from csvio import as_int, perk_columns, read_csv, truthy, write_csv
from scoring import (
    armor_score,
    armor_stat_weights,
    catalyst_complete,
    is_crafted,
    weapon_score,
)

CLEARLY_BETTER_WEAPON = 6.0
CLEARLY_BETTER_ARMOR = 1.10


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--weapons", default="", help="DIM destiny-weapon CSV export")
    ap.add_argument("--armor", default="", help="DIM destiny-armor CSV export")
    ap.add_argument("--output", default="./dim-audit", help="Folder for tagged CSVs and the report")
    ap.add_argument("--playstyle", default="pve", choices=("pve", "pvp", "balanced"), help="Perk and armor-stat weighting")
    ap.add_argument("--class", dest="guardian_class", default="all", choices=("all", "hunter", "titan", "warlock"), help="Limit armor to one class")
    ap.add_argument("--group-by", default="name-season", choices=("name-season", "name"), help="Weapon duplicate grouping")
    ap.add_argument("--armor-stats", default="", help="Comma-separated armor stats, highest priority first")
    ap.add_argument("--protect-favorites", dest="protect_favorites", action="store_true", default=True)
    ap.add_argument("--no-protect-favorites", dest="protect_favorites", action="store_false")
    ap.add_argument("--protect-crafted", dest="protect_crafted", action="store_true", default=True)
    ap.add_argument("--no-protect-crafted", dest="protect_crafted", action="store_false")
    ap.add_argument("--protect-catalyst", dest="protect_catalyst", action="store_true", default=True)
    ap.add_argument("--no-protect-catalyst", dest="protect_catalyst", action="store_false")
    ap.add_argument("--protect-shiny", dest="protect_shiny", action="store_true", default=True)
    ap.add_argument("--no-protect-shiny", dest="protect_shiny", action="store_false")
    ap.add_argument("--protect-exotic-t5", dest="protect_exotic_t5", action="store_true", default=False)
    ap.add_argument("--protect-equipped", dest="protect_equipped", action="store_true", default=True)
    ap.add_argument("--no-protect-equipped", dest="protect_equipped", action="store_false")
    ap.add_argument("--protect-locked", dest="protect_locked", action="store_true", default=False)
    return ap.parse_args(argv)


def weapon_group_key(row: dict[str, str], group_by: str) -> tuple[str, ...]:
    name = row.get("Name", "")
    if group_by == "name":
        return (name,)
    season = row.get("Season", "") or row.get("Year", "") or "unknown"
    version = row.get("Event", "")
    return (name, season, version)


def armor_group_key(row: dict[str, str]) -> tuple[str, ...]:
    return (row.get("Name", ""), row.get("Type", ""), row.get("Equippable", ""))


def class_matches(row: dict[str, str], guardian_class: str) -> bool:
    if guardian_class == "all":
        return True
    equippable = (row.get("Equippable", "") or "").strip().lower()
    return (not equippable) or equippable == guardian_class or equippable == "any"


def favorite_reasons(row: dict[str, str], columns: list[str], args: argparse.Namespace, armor: bool = False) -> list[str]:
    reasons = []
    if args.protect_favorites and row.get("Tag", "").strip().lower() == "favorite":
        reasons.append("existing favorite")
    if args.protect_shiny and truthy(row.get("Holofoil", "")):
        reasons.append("shiny")
    if not armor and args.protect_crafted and is_crafted(row):
        reasons.append("crafted")
    if not armor and args.protect_catalyst and catalyst_complete(row, columns):
        reasons.append("exotic catalyst")
    if args.protect_exotic_t5 and row.get("Rarity", "") == "Exotic" and as_int(row.get("Tier", ""), 0) == 5:
        reasons.append("exotic tier 5")
    return reasons


def extra_flags(row: dict[str, str], args: argparse.Namespace) -> list[str]:
    flags = []
    if args.protect_equipped and truthy(row.get("Equipped", "")):
        flags.append("equipped")
    if args.protect_equipped and row.get("Loadouts", "").strip():
        flags.append("in loadout")
    if args.protect_locked and truthy(row.get("Locked", "")) and not row.get("Tag", "").strip():
        flags.append("locked")
    return flags


def choose_keeper(ids: list[int], scores: dict[int, dict], favs: set[int], margin: float, armor: bool) -> tuple[int | None, str]:
    others = [i for i in ids if i not in favs]
    if not others:
        return None, ""
    ranked = sorted(others, key=lambda i: (scores[i]["score"], scores[i].get("tiebreak", ()), scores[i]["power"]), reverse=True)
    best = ranked[0]
    if not favs:
        return best, ""
    fav_best = max(scores[i]["score"] for i in favs)
    if armor:
        if scores[best]["score"] >= fav_best * margin:
            return best, "clearly better stats than favorite copy"
        return None, ""
    if scores[best]["score"] >= fav_best + margin:
        return best, "clearly better roll than favorite copy"
    return None, ""


def assign_infuse(rows: list[dict[str, str]], status: dict[int, str], scores: dict[int, dict], same_slot) -> dict[int, int]:
    used: set[int] = set()
    infl: dict[int, int] = {}
    keepers = [i for i, state in status.items() if state in {"favorite", "keep"}]
    for i, state in status.items():
        if state != "fuel":
            continue
        target = None
        for keeper in sorted(keepers, key=lambda k: scores[k]["power"]):
            if keeper not in used and scores[i]["power"] > scores[keeper]["power"] and same_slot(i, keeper):
                target = keeper
                break
        infl[i] = target if target is not None else -1
        if target is not None:
            used.add(target)
    return infl


def audit_weapons(path: str, args: argparse.Namespace) -> tuple[list[str], list[dict[str, str]], dict]:
    fields, rows = read_csv(path)
    columns = perk_columns(fields)
    scores = {i: weapon_score(row, columns, args.playstyle) for i, row in enumerate(rows)}
    groups: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        groups[weapon_group_key(row, args.group_by)].append(i)

    status: dict[int, str] = {}
    notes: dict[int, str] = {}
    info = {}
    for key, ids in groups.items():
        favs = {i for i in ids if favorite_reasons(rows[i], columns, args)}
        keeper, why = choose_keeper(ids, scores, favs, CLEARLY_BETTER_WEAPON, armor=False)
        for i in favs:
            status[i] = "favorite"
        if keeper is not None:
            status[keeper] = "keep"
        for i in ids:
            if i in status:
                continue
            status[i] = "flag" if extra_flags(rows[i], args) else "fuel"
        info[key] = {"ids": ids, "favs": sorted(favs), "keeper": keeper, "why": why}

    infl = assign_infuse(
        rows,
        status,
        scores,
        lambda i, k: rows[i].get("Category", "") == rows[k].get("Category", "") or rows[i].get("Name") == rows[k].get("Name"),
    )

    tagged = [dict(row) for row in rows]
    for key, group in info.items():
        n = len(group["ids"])
        for i in group["ids"]:
            row = tagged[i]
            state = status[i]
            scored = scores[i]
            if state == "favorite":
                row["Tag"] = "favorite"
                row["Notes"] = "favorite: " + ", ".join(favorite_reasons(rows[i], columns, args))
            elif state == "keep":
                row["Tag"] = "keep"
                if n == 1:
                    row["Notes"] = f"only copy: {scored['options']} perk options"
                elif group["favs"]:
                    row["Notes"] = "keep: " + group["why"]
                else:
                    row["Notes"] = f"best of {n}: {scored['options']} opts, {scored['hits']} playstyle perks"
            elif state == "flag":
                row["Tag"] = "keep"
                row["Notes"] = "extra " + "/".join(extra_flags(rows[i], args)) + "; best copy kept elsewhere"
            else:
                target = infl.get(i, -1)
                if target >= 0:
                    row["Tag"] = "infuse"
                    row["Notes"] = f"infuse -> {rows[target].get('Name', '')} ({scores[target]['power']}->{scored['power']})"
                else:
                    row["Tag"] = "junk"
                    row["Notes"] = f"extra copy; kept copy has {scores[group['keeper'] if group['keeper'] is not None else (group['favs'] or [i])[0]]['options']} opts"
            if len(rows[i].get("Notes", "")) and rows[i].get("Tag") == row["Tag"]:
                # Keep a user's existing note when the tag did not change.
                if rows[i].get("Notes") and row["Notes"] and rows[i]["Notes"] not in row["Notes"]:
                    row["Notes"] = (rows[i]["Notes"] + " | " + row["Notes"])[:180]
            notes[i] = row["Notes"]
    summary = {
        "count": len(rows),
        "groups": len(groups),
        "duplicate_groups": sum(1 for ids in groups.values() if len(ids) > 1),
        "tags": _tag_counts(tagged),
        "favorites": sum(1 for row in tagged if row.get("Tag") == "favorite"),
    }
    return fields, tagged, summary


def audit_armor(path: str, args: argparse.Namespace) -> tuple[list[str], list[dict[str, str]], dict]:
    fields, rows = read_csv(path)
    weights = armor_stat_weights(args.playstyle, args.armor_stats)
    indexed = [(i, row) for i, row in enumerate(rows) if class_matches(row, args.guardian_class)]
    scores = {i: armor_score(row, weights) for i, row in indexed}
    groups: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for i, row in indexed:
        groups[armor_group_key(row)].append(i)

    status: dict[int, str] = {}
    info = {}
    dummy_columns: list[str] = []
    for key, ids in groups.items():
        favs = {i for i in ids if favorite_reasons(rows[i], dummy_columns, args, armor=True)}
        keeper, why = choose_keeper(ids, scores, favs, CLEARLY_BETTER_ARMOR, armor=True)
        for i in favs:
            status[i] = "favorite"
        if keeper is not None:
            status[keeper] = "keep"
        for i in ids:
            if i in status:
                continue
            status[i] = "flag" if extra_flags(rows[i], args) else "fuel"
        info[key] = {"ids": ids, "favs": sorted(favs), "keeper": keeper, "why": why}

    infl = assign_infuse(
        rows,
        status,
        scores,
        lambda i, k: rows[i].get("Type") == rows[k].get("Type") and rows[i].get("Equippable") == rows[k].get("Equippable"),
    )

    tagged = [dict(row) for row in rows]
    for group in info.values():
        n = len(group["ids"])
        for i in group["ids"]:
            row = tagged[i]
            state = status[i]
            scored = scores[i]
            if state == "favorite":
                row["Tag"] = "favorite"
                row["Notes"] = "favorite: " + ", ".join(favorite_reasons(rows[i], dummy_columns, args, armor=True))
            elif state == "keep":
                row["Tag"] = "keep"
                if n == 1:
                    row["Notes"] = f"only copy: T{scored['tier']}"
                elif group["favs"]:
                    row["Notes"] = "keep: " + group["why"]
                else:
                    row["Notes"] = f"best of {n}: T{scored['tier']} stat score {scored['stat_total']:.0f}"
            elif state == "flag":
                row["Tag"] = "keep"
                row["Notes"] = "extra " + "/".join(extra_flags(rows[i], args)) + "; best copy kept elsewhere"
            else:
                target = infl.get(i, -1)
                if target >= 0:
                    row["Tag"] = "infuse"
                    row["Notes"] = f"infuse -> {rows[target].get('Name', '')} ({scores[target]['power']}->{scored['power']})"
                else:
                    row["Tag"] = "junk"
                    kept = group["keeper"] if group["keeper"] is not None else (group["favs"] or [i])[0]
                    row["Notes"] = f"extra: T{scored['tier']} vs kept T{scores[kept]['tier']}"
    summary = {
        "count": len(indexed),
        "skipped_other_class": len(rows) - len(indexed),
        "groups": len(groups),
        "duplicate_groups": sum(1 for ids in groups.values() if len(ids) > 1),
        "tags": _tag_counts([tagged[i] for i, _ in indexed]),
        "favorites": sum(1 for i, _ in indexed if tagged[i].get("Tag") == "favorite"),
        "stat_weights": weights,
    }
    return fields, tagged, summary


def _tag_counts(rows: list[dict[str, str]]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row.get("Tag", "") or "(none)"] += 1
    return dict(counts)


def write_report(path: Path, args: argparse.Namespace, weapon_summary: dict | None, armor_summary: dict | None) -> None:
    lines = [
        "# DIM vault audit",
        "",
        "Review these recommendations before importing tags into DIM. keep/favorite usually lock items; junk/infuse usually unlock them if tag-lock sync is on.",
        "",
        f"- Playstyle: `{args.playstyle}`",
        f"- Weapon grouping: `{args.group_by}`",
        f"- Class filter: `{args.guardian_class}`",
        f"- Protect favorites: {args.protect_favorites}",
        f"- Protect crafted: {args.protect_crafted}",
        f"- Protect exotic catalysts: {args.protect_catalyst}",
        f"- Protect shiny / holofoil: {args.protect_shiny}",
        f"- Protect equipped / loadout extras: {args.protect_equipped}",
        "",
    ]
    if weapon_summary:
        lines += [
            "## Weapons",
            "",
            f"{weapon_summary['count']} weapons in {weapon_summary['groups']} groups "
            f"({weapon_summary['duplicate_groups']} with duplicates). "
            f"{weapon_summary['favorites']} marked favorite.",
            "",
            "Tag counts: " + ", ".join(f"{k} {v}" for k, v in sorted(weapon_summary["tags"].items())),
            "",
        ]
    if armor_summary:
        lines += [
            "## Armor",
            "",
            f"{armor_summary['count']} armor pieces in {armor_summary['groups']} groups "
            f"({armor_summary['duplicate_groups']} with duplicates). "
            f"{armor_summary['favorites']} marked favorite.",
            "",
            "Tag counts: " + ", ".join(f"{k} {v}" for k, v in sorted(armor_summary["tags"].items())),
            "",
        ]
    lines += [
        "## Import",
        "",
        "1. Open the tagged CSV and scan every `junk` / `infuse` row.",
        "2. In DIM, use Settings or Organizer → Import tags/notes from CSV.",
        "3. To undo, re-import the original export.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.weapons and not args.armor:
        raise SystemExit("pass --weapons and/or --armor")
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    weapon_summary = armor_summary = None
    if args.weapons:
        fields, tagged, weapon_summary = audit_weapons(args.weapons, args)
        write_csv(out / "destiny-weapon-tagged.csv", fields, tagged)
        write_csv(
            out / "destiny-weapon-import-minimal.csv",
            ["Name", "Hash", "Id", "Tag", "Notes"],
            tagged,
        )
    if args.armor:
        fields, tagged, armor_summary = audit_armor(args.armor, args)
        write_csv(out / "destiny-armor-tagged.csv", fields, tagged)
        write_csv(
            out / "destiny-armor-import-minimal.csv",
            ["Name", "Hash", "Id", "Tag", "Notes"],
            tagged,
        )
    write_report(out / "DIM-audit.md", args, weapon_summary, armor_summary)
    (out / "summary.json").write_text(
        json.dumps({"weapons": weapon_summary, "armor": armor_summary}, indent=2),
        encoding="utf-8",
    )
    print(f"wrote audit to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
