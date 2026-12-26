# GB-Prism

Tools, catalogs, and utilities created by **Prism · Gaming Companion**.

This repository holds cleaned-up, standalone versions of Prism's gaming and modding helpers, plus public notes for Prism-maintained catalogs. Each project lives in its own folder. Local tools use command-line arguments instead of machine-specific paths and can be run without the original workstation setup.

## Tools

### [voiceattack-helldivers2](voiceattack-helldivers2/)

Generates an importable VoiceAttack `.vap` profile for Helldivers 2 stratagem call-ins and common quick actions. You can choose the output path, arrow keys or W/A/S/D for stratagem codes, and the key used to open the stratagem menu.

### [lghub-helldivers2-macros](lghub-helldivers2-macros/)

Backs up Logitech G HUB `settings.db` / `settings.json`, injects Helldivers 2 stratagem macros into the Helldivers 2 profile without overwriting existing key assignments, and verifies the result. Defaults to the standard Windows `%LOCALAPPDATA%\LGHUB` folder.

### [mod-preview-framer](mod-preview-framer/)

Frames a screenshot for XIV Mod Archive preview images and simulates the 355x200 listing thumbnail, including the bottom-left badge area. Title, border style, optional logo/watermark, and output path are command-line arguments.

### [ffxiv-animation-retargeter](ffxiv-animation-retargeter/)

Retargets Final Fantasy XIV `.pap` animations between human race skeletons, checks chair/bed/ground contact, hashes Havok blobs, and alphabetizes Penumbra pack metadata. Conversion needs numpy, extracted game skeletons, and a Havok XML converter such as AnimAssist or MultiAssist. `retarget/spline.py` is a GPL-3 port of PredatorCZ/HavokLib; see that folder's LICENSE.

### [destiny2-dim-vault-audit](destiny2-dim-vault-audit/)

Reads Destiny Item Manager CSV exports, groups duplicate weapons by name plus season/reissue, protects crafted / catalyst / shiny / favorite copies, and writes reviewable tag recommendations. Playstyle, class, and keeper flags are command-line options.

## Catalogs

### [xiv-run-plugin-catalog](xiv-run-plugin-catalog/)

Public notes for the **Prism Master Plugin List** (`xiv.run`), an automated daily Final Fantasy XIV Dalamud third-party plugin catalog. Prism publishes 25 JSON feeds, `https://xiv.run/prism01.json` through `https://xiv.run/prism25.json`, for plugin discovery, visibility, and transparent safety notes. As of December 26, 2026 the feeds list 2,196 active plugins, balanced at 87–88 plugins per list with a 100-plugin cap and permanent sticky list assignments. The catalog reads public JSON manifests only; plugin binaries are never downloaded or used for training.

## Agent Skills (`skills/`)

Agent Skills are portable playbooks: a folder with a `SKILL.md` file that starts with YAML frontmatter (`name` and `description`) and then gives step-by-step instructions. An AI assistant can load a skill when the task matches, instead of relying on a one-off prompt.

| Skill | Use it when |
|---|---|
| [destiny-dim-vault-audit](skills/destiny-dim-vault-audit/SKILL.md) | Auditing DIM CSV exports and recommending vault tags |
| [ffxiv-animation-retargeting](skills/ffxiv-animation-retargeting/SKILL.md) | Retargeting `.pap` clips and packing Penumbra animation releases |
| [ffxiv-mod-pack-and-config-workflow](skills/ffxiv-mod-pack-and-config-workflow/SKILL.md) | Organizing Penumbra libraries and editing plugin configs safely |
| [pc-gaming-controls-and-macros](skills/pc-gaming-controls-and-macros/SKILL.md) | Remapping binds, G HUB macros, and VoiceAttack profiles |

### Use a skill in Cursor

Copy a skill folder into your project or user skills directory, for example `.cursor/skills/destiny-dim-vault-audit/SKILL.md`. Cursor discovers `SKILL.md` files and can apply the matching playbook when you ask for that kind of work.

### Use a skill in Grok Bot or another assistant

Give the assistant the `SKILL.md` file, or drop the skill folder into that product's skills / instructions directory if it supports Agent Skills. The frontmatter `description` tells the assistant when to use the playbook. The body is the procedure: what to ask, which files to read, and what not to change without confirmation.

Skills in this repository stay free of personal paths and account names. Point the assistant at your own exports, game folders, and plugin configs.

## Requirements

- Python 3.9 or newer
- [Pillow](https://python-pillow.org/) for the mod preview framer only
- [numpy](https://numpy.org/) for the FFXIV animation retargeter

```bash
python3 -m pip install -r mod-preview-framer/requirements.txt
python3 -m pip install -r ffxiv-animation-retargeter/requirements.txt
```

VoiceAttack and Logitech G HUB are Windows applications. The generators and smoke tests themselves run anywhere Python 3 is available. FFXIV `.pap` conversion also needs a Windows Havok XML converter and extracted game files.

## Quick start

```bash
python3 voiceattack-helldivers2/generate_profile.py --output ./Helldivers2.vap
python3 lghub-helldivers2-macros/patch_hd2_macros.py --help
python3 mod-preview-framer/make_preview.py --help
python3 ffxiv-animation-retargeter/retarget.py --help
python3 destiny2-dim-vault-audit/audit_vault.py --help
```

Each tool folder has its own README with setup, safety notes, and examples. The catalog folder documents the public `xiv.run` feeds.

## License

Most of this repository is MIT. See [LICENSE](LICENSE).

`ffxiv-animation-retargeter/` is GPL-3.0 because it includes a port of PredatorCZ/HavokLib. See [ffxiv-animation-retargeter/LICENSE](ffxiv-animation-retargeter/LICENSE).
