---
name: ffxiv-mod-pack-and-config-workflow
description: Organize an FFXIV Penumbra mod library, deduplicate by hash, pair Glamourer Advanced Dyes with shape-over-texture mods, set up Dynamic Bridge outfit rotations, catalog Encore animations, follow VFXEditor conventions, sort Dalamud repos, and back up plugin configs before any write. Use when managing FFXIV mods or plugin configuration.
---

# FFXIV mod pack and config workflow

Use this playbook when a user wants help organizing Penumbra mods or editing Dalamud plugin configuration. Treat every plugin JSON/config file as live user data. Back it up, re-read it, and merge. Do not invent paths; ask for the Penumbra, Glamourer, and plugin config folders if they are unknown.

Keep public write-ups, published file names, and shared catalogs limited to the packs the user asked to organize. Do not add private library details to a public repository.

## Safety rule for every config write

Before changing Penumbra, Glamourer, Dynamic Bridge, Encore, VFXEditor, or any other plugin config:

1. Copy the current file to a timestamped backup beside it or in a backups folder.
2. Re-read the live file from disk. Do not edit a stale copy from earlier in the conversation.
3. Merge the intended change into the freshly read data. Preserve unrelated keys, collections, and mods.
4. Write the merged result, then re-read it and confirm the change landed and nothing else disappeared.
5. If the plugin is running and rewrites configs on exit, tell the user to close the game or reload the plugin at the right time rather than fighting a live overwrite.

Never replace an entire config with a generated file when a merge will do.

## Penumbra library organization and hash deduplication

- Keep one folder per mod pack. Do not mix unrelated packs in one directory.
- Read `meta.json` for name, author, version, and groups. Prefer the pack's own metadata over folder names.
- Find duplicate files by content hash, not by file name. Two `.mdl`, `.tex`, `.mtrl`, or `.pap` files with the same hash are the same asset even if the paths differ.
- When two packs ship the same file, keep one copy and point redirections at it only if the user wants a merged library. Otherwise leave each pack self-contained and just report the duplicates.
- Alphabetize groups and options with natural number order. Keep `None` / `Default` first. `ffxiv-animation-retargeter/retarget/pack_sort.py` can sort a `meta.json`.
- After moving or renaming packs, reload Penumbra and confirm the collection still enables the same options.

## Glamourer Advanced Dyes and shape-over-texture pairing

- Advanced Dyes live on the Glamourer design or item, not inside a random texture mod. Record which design uses which dye channels.
- Shape-over-texture setups often need two mods: one that changes the mesh/shape, and one that supplies the texture or material. Pair them explicitly in the collection or design notes.
- Enable the shape mod and the texture mod together, then check in game that the material still resolves. A texture-only enable with the wrong shape looks like a broken dye.
- When a design uses Advanced Dyes, apply dyes after the correct mods are on, then save the design. Re-read the Glamourer design file after saving.

## Dynamic Bridge tiered outfit rotations

- Treat Dynamic Bridge rules as ordered tiers: fallback everyday outfit, activity outfits, then rare or situational overrides.
- Each tier should name the Glamourer design or Penumbra collection it applies, plus the condition that selects it.
- Do not delete a lower tier when adding a higher one. The fallback is what shows when no condition matches.
- After editing, re-read the Dynamic Bridge config and confirm every referenced design still exists.

## Encore animation catalogs

- Catalog animations by source pack, skeleton/race, slot or emote name, and whether the clip is a start/loop/end chain.
- Keep converted race variants grouped with the original clip name so Penumbra options stay readable.
- Note missing loops or broken seams instead of listing a chain as complete.
- If retargeting is required, follow the `ffxiv-animation-retargeting` skill.

## VFXEditor custom VFX conventions

- Keep custom VFX in their own pack or clearly named group. Do not bury them inside an unrelated gear mod.
- Record the replaced vanilla path, the new file, and any color or scale tweak.
- Test the effect on the intended race and action. A VFX that looks right in the editor can still attach to the wrong bone in game.
- Back up VFXEditor and Penumbra configs before importing a new effect pack.

## Dalamud repo sorting

- Keep third-party plugin repositories in a short, labeled list: official, trusted community, and experimental.
- Sort by name. Remove dead URLs only after the user confirms.
- Do not add a repository the user did not ask for.
- After changing the repo list, have the user refresh Dalamud and confirm the expected plugins still resolve.

## Finish

Report what was backed up, what was merged, which duplicates were found, and what still needs an in-game check. Leave backups in place until the user confirms the setup looks right.
