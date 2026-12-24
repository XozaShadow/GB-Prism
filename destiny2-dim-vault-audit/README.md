# Destiny 2 DIM vault audit

Standalone command-line tool that reads Destiny Item Manager (DIM) CSV exports, groups duplicate weapons and armor, and writes reviewable tag recommendations.

Created by **Prism · Gaming Companion**.

The audit never talks to Bungie.net or DIM. It only reads the CSVs you export and writes new files. You decide what to import.

## What it does

- Groups weapons by **name + season/version** so reissues stay separate from the original release. `--group-by name` collapses every copy of a name into one group.
- Groups armor by **name + slot + class**.
- Protects, by default, existing DIM favorites, crafted weapons, exotic weapons with a selected catalyst, and shiny / holofoil drops.
- Keeps one recommended copy per group, unless a favorite copy is already protected. A non-favorite copy is kept as well only when it is clearly better for the chosen playstyle.
- Tags surplus copies `infuse` when they have higher Power than a kept copy in the same slot, otherwise `junk`.
- Leaves equipped or loadout extras tagged `keep` and says so in Notes.
- Never junks or infuses the only copy of an item.

Scoring uses DIM columns only: perk options, selected perks, gear tier, masterwork, Power, and armor base stats. PvE, PvP, and balanced playstyles change which perks and armor stats weigh more. There is no bundled personal wishlist.

## Requirements

- Python 3.9 or newer
- DIM CSV exports for weapons and/or armor

No third-party Python packages are required.

## Export CSVs from DIM

1. Open [DIM](https://destinyitemmanager.com/) and sign in.
2. Go to **Settings** or **Organizer**.
3. Export the **Weapons** and **Armor** spreadsheets. DIM writes one CSV per category and always includes every column.
4. Keep the original files. They are the undo path if you later import tags.

Column names can change as DIM changes. The audit looks up columns by name (`Name`, `Id`, `Hash`, `Tag`, `Season`, `Holofoil`, `Crafted`, `Perks 0`, armor `Weapons (Base)`, and so on) and treats missing optional columns as empty.

## Run the audit

```bash
python3 audit_vault.py \
  --weapons ./destiny-weapon.csv \
  --armor ./destiny-armor.csv \
  --output ./dim-audit \
  --playstyle pve \
  --class hunter \
  --group-by name-season
```

Windows:

```bat
py audit_vault.py --weapons destiny-weapon.csv --armor destiny-armor.csv --output dim-audit --playstyle pvp
```

Useful options:

| Option | Default | Meaning |
|---|---|---|
| `--weapons` | none | DIM weapon CSV |
| `--armor` | none | DIM armor CSV |
| `--output` | `./dim-audit` | Folder for tagged CSVs, a minimal import CSV, `summary.json`, and `DIM-audit.md` |
| `--playstyle` | `pve` | `pve`, `pvp`, or `balanced` |
| `--class` | `all` | `all`, `hunter`, `titan`, or `warlock` for armor |
| `--group-by` | `name-season` | `name-season` or `name` |
| `--armor-stats` | playstyle default | Comma-separated stats, highest priority first, e.g. `Weapons,Melee,Class,Grenade,Super,Health` |
| `--protect-favorites` / `--no-protect-favorites` | on | Keep existing DIM `favorite` tags |
| `--protect-crafted` / `--no-protect-crafted` | on | Treat crafted weapons as favorites |
| `--protect-catalyst` / `--no-protect-catalyst` | on | Treat exotic weapons with a selected catalyst as favorites |
| `--protect-shiny` / `--no-protect-shiny` | on | Treat holofoil / shiny drops as favorites |
| `--protect-exotic-t5` | off | Also favorite Tier 5 exotics |
| `--protect-equipped` / `--no-protect-equipped` | on | Keep equipped or loadout extras instead of junking them |
| `--protect-locked` | off | Keep manually locked, untagged extras |

```bash
python3 audit_vault.py --help
```

## Review and import tags safely

1. Open `DIM-audit.md` and the tagged CSVs.
2. Check every `junk` and `infuse` row. Masterworked copies lose materials if dismantled. Infuse only when the fuel really has higher Power than the named target.
3. Confirm favorite protections match how you actually play. Turn a protection off if you want those copies scored like everything else.
4. In DIM, open **Settings** or **Organizer** and use **Import tags/notes from CSV**. DIM matches rows by `Id` and overwrites `Tag` and `Notes`. Extra columns are ignored.
5. If **Sync item lock state with tag** is on, `favorite` / `keep` / `archive` lock items and `junk` / `infuse` unlock them. Review locks after import.
6. To undo, re-import the original export CSVs.

Do not dismantle from the recommendations alone. Search DIM for `tag:junk` and inspect the list first.

## Smoke test

```bash
python3 smoke_test.py
```
