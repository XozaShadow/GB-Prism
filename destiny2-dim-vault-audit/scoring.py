"""Playstyle-aware scoring for DIM weapon and armor rows."""
from __future__ import annotations

from csvio import as_int, perk_columns, truthy

PVE_PERKS = {
    "bait and switch", "explosive light", "reconstruction", "envious assassin",
    "frenzy", "one for all", "rewind rounds", "fourth time's the charm",
    "triple tap", "firing line", "focused fury", "target lock", "controlled burst",
    "envious arsenal", "bait and switch", "cascade point", "explosive payload",
    "incandescent", "voltshot", "destabilizing rounds", "hatchling", "headstone",
    "demolitionist", "wellspring", "pugilist", "adrenaline junkie", "golden tricorn",
    "surrounded", "vorpal weapon", "lasting impression", "chain reaction",
    "auto-loading holster", "lead from gold", "field prep", "overflow",
}
PVP_PERKS = {
    "kill clip", "opening shot", "snapshot sights", "rangefinder", "eye of the storm",
    "moving target", "zen moment", "tap the trigger", "under pressure", "quickdraw",
    "slideshot", "iron grip", "closing time", "precision instrument", "keep away",
    "lone wolf", "perpetual motion", "fragile focus", "heating up", "rapid hit",
    "headseeker", "kill clip", "multikill clip", "harmony", "successful warm-up",
}

PVE_ARMOR = {"Weapons": 1.2, "Grenade": 1.1, "Melee": 1.0, "Super": 1.0, "Class": 0.9, "Health": 0.6}
PVP_ARMOR = {"Health": 1.2, "Class": 1.1, "Weapons": 1.0, "Melee": 0.9, "Grenade": 0.8, "Super": 0.7}
BALANCED_ARMOR = {"Weapons": 1.0, "Health": 1.0, "Class": 1.0, "Grenade": 1.0, "Super": 1.0, "Melee": 1.0}


def normalize_perk(name: str) -> str:
    text = (name or "").strip()
    if text.endswith("*"):
        text = text[:-1]
    if text.lower().startswith("enhanced "):
        text = text[9:]
    return text.strip()


def selected_perks(row: dict[str, str], columns: list[str]) -> list[str]:
    out = []
    for col in columns:
        raw = row.get(col, "")
        if raw.endswith("*"):
            out.append(normalize_perk(raw))
    return out


def all_perks(row: dict[str, str], columns: list[str]) -> list[str]:
    return [normalize_perk(row.get(col, "")) for col in columns if row.get(col, "").strip()]


def perk_option_count(row: dict[str, str], columns: list[str]) -> int:
    return sum(1 for col in columns if row.get(col, "").strip())


def playstyle_hits(perks: list[str], playstyle: str) -> int:
    names = {p.casefold() for p in perks if p}
    if playstyle == "pvp":
        wanted = PVP_PERKS
    elif playstyle == "balanced":
        wanted = PVE_PERKS | PVP_PERKS
    else:
        wanted = PVE_PERKS
    return sum(1 for name in names if name in wanted)


def weapon_score(row: dict[str, str], columns: list[str], playstyle: str) -> dict[str, float | int | str]:
    options = perk_option_count(row, columns)
    selected = selected_perks(row, columns)
    hits = playstyle_hits(selected or all_perks(row, columns), playstyle)
    tier = as_int(row.get("Tier", ""), 0)
    masterwork = as_int(row.get("Masterwork Tier", ""), 0)
    power = as_int(row.get("Power", ""), 0)
    crafted = 1 if row.get("Crafted", "").strip().lower() == "crafted" or as_int(row.get("Crafted Level", ""), 0) > 0 else 0
    enhanced = 1 if any((row.get(col, "") or "").startswith("Enhanced ") for col in columns) else 0
    exotic = 1 if row.get("Rarity", "") == "Exotic" else 0
    shiny = 1 if truthy(row.get("Holofoil", "")) else 0
    score = (
        2.0 * options
        + 3.0 * hits
        + 1.5 * (tier if tier > 0 else 2)
        + 0.15 * masterwork
        + 0.01 * power
    )
    return {
        "score": score,
        "options": options,
        "hits": hits,
        "tier": tier,
        "masterwork": masterwork,
        "power": power,
        "tiebreak": (masterwork >= 2, crafted, enhanced, exotic, shiny, masterwork, power),
    }


def armor_stat_weights(playstyle: str, override: str = "") -> dict[str, float]:
    if override:
        names = [part.strip() for part in override.split(",") if part.strip()]
        weights = {}
        rank = float(len(names))
        for name in names:
            weights[name] = rank
            rank -= 1.0
        for stat in BALANCED_ARMOR:
            weights.setdefault(stat, 0.4)
        return weights
    if playstyle == "pvp":
        return dict(PVP_ARMOR)
    if playstyle == "balanced":
        return dict(BALANCED_ARMOR)
    return dict(PVE_ARMOR)


def armor_score(row: dict[str, str], weights: dict[str, float]) -> dict[str, float | int]:
    total = 0.0
    stats = {}
    for stat, weight in weights.items():
        base_key = f"{stat} (Base)"
        value = as_int(row.get(base_key, "") or row.get(stat, ""), 0)
        stats[stat] = value
        total += value * weight
    tier = as_int(row.get("Tier", ""), 0)
    masterwork = as_int(row.get("Masterwork Tier", ""), 0)
    power = as_int(row.get("Power", ""), 0)
    return {
        "score": total + 8.0 * (1 if tier == 5 else 0) + 0.2 * masterwork + 0.01 * power,
        "stat_total": total,
        "tier": tier,
        "masterwork": masterwork,
        "power": power,
        "stats": stats,
    }


def catalyst_complete(row: dict[str, str], columns: list[str]) -> bool:
    if row.get("Rarity", "") != "Exotic":
        return False
    for col in columns:
        raw = row.get(col, "")
        if "Catalyst" in raw and raw.endswith("*") and "Empty Catalyst" not in raw:
            return True
    return False


def is_crafted(row: dict[str, str]) -> bool:
    return row.get("Crafted", "").strip().lower() == "crafted" or as_int(row.get("Crafted Level", ""), 0) > 0
