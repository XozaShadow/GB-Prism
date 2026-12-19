---
name: destiny-dim-vault-audit
description: Audit a user's Destiny 2 DIM CSV exports, gather playstyle and class preferences, protect favorites/crafted/exotic-catalyst/shiny drops, deduplicate by weapon name plus season or reissue, and produce reviewable tag recommendations. Use when the user wants vault cleanup, duplicate grouping, or DIM tag/notes suggestions.
---

# Destiny 2 DIM vault audit

Use this playbook when a user wants help cleaning a Destiny 2 vault from DIM spreadsheet exports. Produce recommendations the user can review. Do not import tags, dismantle items, or change DIM settings unless the user explicitly asks and confirms.

If the `destiny2-dim-vault-audit` tool from this repository is available, prefer it for the mechanical grouping and scoring, then review the output with the user.

## 1. Gather preferences before scoring

Ask only what is still unknown:

- Playstyle focus: PvE, PvP, or balanced
- Guardian class to audit, or all classes
- Whether weapon duplicates should be grouped by **name + season/version** (default) or by name only
- Armor stat priority, if the user has one
- Protection rules:
  - existing DIM favorites
  - crafted / shaped weapons
  - exotic weapons with a catalyst inserted or completed
  - shiny / holofoil drops
  - equipped or loadout extras
  - optional: Tier 5 exotics, manually locked items

Do not assume a personal wishlist, a specific vault size, or that every exotic is a keeper.

## 2. Get the DIM exports

Tell the user to export CSVs from DIM:

1. Open DIM and sign in.
2. Go to **Settings** or **Organizer**.
3. Export the Weapons and Armor spreadsheets.
4. Keep the original files. They are the undo path.

Work from those CSVs. DIM column names can change; look up fields by header (`Name`, `Hash`, `Id`, `Tag`, `Notes`, `Season`, `Holofoil`, `Crafted`, `Perks N`, armor base stats) instead of by column index.

## 3. Protect keepers first

Mark an item favorite, and do not deduplicate it away, when it matches a protection the user accepted:

- `Tag` is already `favorite`
- `Holofoil` is true
- weapon is crafted (`Crafted` = `crafted` or `Crafted Level` > 0)
- exotic weapon has a selected catalyst perk that is not an empty catalyst socket

Singletons stay `keep` or `favorite`. The only copy of an item is not junk.

Equipped or in-loadout extras stay `keep` and get a note that a better copy is kept elsewhere, unless the user turned that protection off.

## 4. Group duplicates

Weapons:

- Default group key: weapon **Name + Season**, plus event/version when DIM provides it
- Same name from a later reissue is a different group, so the user keeps at least one copy of each release
- Adept or separately named variants stay in their own groups because the name differs

Armor:

- Group key: **Name + Type + Equippable/class**
- If the user named a class, audit that class and leave other classes unchanged

## 5. Choose the keep and tag the rest

Inside each group:

1. Favorite copies stay favorite.
2. Among the remaining copies, keep the one that best matches the playstyle: more useful selected perks, more perk options, higher tier, then masterwork and Power.
3. If the group already has favorites, keep another copy only when it is clearly better than every favorite.
4. Surplus copies become `infuse` only when they have higher Power than a kept copy in the same slot and that keeper has not already taken fuel. Otherwise tag them `junk`.
5. Write a short note that says why: only copy, best of N, favorite reason, infuse target, or extra copy.

If `destiny2-dim-vault-audit/audit_vault.py` is present:

```bash
python3 destiny2-dim-vault-audit/audit_vault.py \
  --weapons ./destiny-weapon.csv \
  --armor ./destiny-armor.csv \
  --output ./dim-audit \
  --playstyle pve \
  --class hunter \
  --group-by name-season
```

Pass `--no-protect-*` flags only when the user declined that protection.

## 6. Produce a reviewable report

Give the user:

- Tag counts before and after
- Favorite list with the protection reason
- Duplicate groups that lose copies
- Every `junk` / `infuse` recommendation, especially masterworked items
- Anything uncertain, such as missing catalyst text or a DIM column that was absent

Do not present the list as already applied.

## 7. Import only after review

If the user wants to import:

1. They inspect `tag:junk` in DIM first.
2. DIM **Settings** or **Organizer** → **Import tags/notes from CSV**.
3. Rows match by `Id`. `Tag` and `Notes` are overwritten.
4. If tag-lock sync is on, keep/favorite lock and junk/infuse unlock.
5. Undo by re-importing the original export.

Never dismantle, infuse, or import on the user's behalf without an explicit yes after they have seen the recommendations.
