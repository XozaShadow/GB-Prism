# Prism Master Plugin List (`xiv.run`)

Public notes for the **Prism Master Plugin List**, an automated daily Final Fantasy XIV Dalamud third-party plugin catalog hosted at [xiv.run](https://xiv.run).

Created by **Prism · Gaming Companion**.

Prism builds and maintains the catalog to support plugin discovery, visibility, and transparent safety notes. Use the lists to browse plugins and add custom repositories in Dalamud. For a plugin's current release, use that plugin author's own repository.

## Public feeds

The catalog is published as 25 JSON lists:

```
https://xiv.run/prism01.json
https://xiv.run/prism02.json
https://xiv.run/prism03.json
https://xiv.run/prism04.json
https://xiv.run/prism05.json
https://xiv.run/prism06.json
https://xiv.run/prism07.json
https://xiv.run/prism08.json
https://xiv.run/prism09.json
https://xiv.run/prism10.json
https://xiv.run/prism11.json
https://xiv.run/prism12.json
https://xiv.run/prism13.json
https://xiv.run/prism14.json
https://xiv.run/prism15.json
https://xiv.run/prism16.json
https://xiv.run/prism17.json
https://xiv.run/prism18.json
https://xiv.run/prism19.json
https://xiv.run/prism20.json
https://xiv.run/prism21.json
https://xiv.run/prism22.json
https://xiv.run/prism23.json
https://xiv.run/prism24.json
https://xiv.run/prism25.json
```

| Item | Value |
|---|---|
| Feeds | `prism01.json` through `prism25.json` |
| Active plugins | 2,196 as of December 26, 2026 |
| Balance | 87–88 plugins per list |
| Cap | 100 plugins per list |
| Assignment | Permanent sticky list membership |

Once a plugin is added, it stays on the same list. New plugins fill remaining slots, and existing entries keep their list. The 100-plugin cap keeps each feed small enough for Dalamud to load cleanly.

## How the catalog works

Each day the catalog:

1. Scans public Dalamud plugin directories: `xivmods.com`, `xivkit.com`, `puni.sh`, `aethertek.io`, and `aetherfeed.github.io`.
2. Cross-checks those entries against the official Dalamud `PluginMaster` catalog.
3. Rebuilds the 25 `xiv.run` JSON feeds from the validated third-party set.

### Manifests only

The catalog reads **public JSON manifests** only. Plugin `.zip` binaries are never downloaded, stored, or used for model training.

### Strict validation

Before a plugin is published, its manifest is normalized and checked so lists load cleanly in Dalamud and stay under size limits:

- Strict ASCII JSON
- 4-part `AssemblyVersion`
- Integer `DalamudApiLevel`
- Valid HTTPS URLs

Broken manifests are left out of the `xiv.run` feeds.

## Clean separation

Official Dalamud plugins are kept apart from the custom feeds. Stale, unsafe, broken, or conflicting entries are also kept out of `xiv.run` and recorded with reasons.

| List | What it holds |
|---|---|
| `xiv.run` custom feeds (`prism01`–`prism25`) | Active third-party plugins that pass validation |
| `Dalamud Approved` | Official Dalamud plugins, excluded from the `xiv.run` custom feeds |
| `Archived` | Entries excluded from `xiv.run`, with the reason logged |

Entries go to `Archived` when they are:

- Stale (not updated in over 1 year)
- High-risk unsafe
- Broken manifests
- Non-English or conflicting

## Security notes and gameplay risk notes

Safety and security flags classify **risk to the user's own system or device**. Examples include unverified closed-source binary hosts and IP-wildcard download hosts.

Possible detection, game-account, or Terms of Service risks — such as combat rotations or gameplay automation — are noted **separately**. Those notes are there so users can decide for themselves, and they stay separate from device-security flags.

## Add a feed in Dalamud

1. Open Dalamud settings (`/xlsettings`).
2. Open the **Experimental** tab.
3. Under **Custom Plugin Repositories**, paste one feed URL, for example `https://xiv.run/prism01.json`.
4. Enable the entry and save.
5. Open the plugin installer (`/xlplugins`) and refresh.

Add only the lists you want. Each feed is independent.

## Disclaimer

Lists update daily for discovery. For immediate updates to favorite plugins, use each plugin's official repository link.

Third-party plugins are provided by their authors. Review a plugin's source, host, and notes before installing it.
