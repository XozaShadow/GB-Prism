# Logitech G HUB Helldivers 2 macros

Standalone tools that back up Logitech G HUB settings, inject Helldivers 2 stratagem macros into the Helldivers 2 profile, and verify the result.

Created by **Prism · Gaming Companion**.

The patcher keeps existing Helldivers 2 macro IDs, so current G-key or button assignments stay valid. It rewrites recognized stratagem sequences to the official codes, converts WASD direction input to arrow keys by default, and adds unassigned macros only for official stratagems that are not already present. Desktop and other profiles are left alone.

## Safety first

G HUB overwrites `settings.db` while it is running. Always:

1. Right-click the G HUB tray icon and choose **Quit**.
2. In Task Manager, confirm `lghub`, `lghub_agent`, `lghub_system_tray`, and `lghub_updater` are gone.
3. Back up settings before writing.
4. Keep the backup until you have opened G HUB and confirmed the Helldivers 2 profile looks right.

Default Windows locations:

- `%LOCALAPPDATA%\LGHUB\settings.db`
- `%LOCALAPPDATA%\LGHUB\settings.json`

If a patch goes wrong, quit G HUB, copy the backup files back into `%LOCALAPPDATA%\LGHUB`, then start G HUB again.

These scripts never quit G HUB for you, and they refuse to write while any `lghub*` process is running when you use the PowerShell helper.

## Requirements

- Windows with Logitech G HUB installed
- A Helldivers 2 profile already present in G HUB (launch the game once with G HUB open if needed)
- Python 3.9 or newer on PATH

No third-party Python packages are required.

## Apply with PowerShell

From this folder, after quitting G HUB:

```powershell
powershell -ExecutionPolicy Bypass -File .\apply-hd2-macros.ps1
```

Dry run, no writes:

```powershell
powershell -ExecutionPolicy Bypass -File .\apply-hd2-macros.ps1 -DryRun
```

Custom paths:

```powershell
powershell -ExecutionPolicy Bypass -File .\apply-hd2-macros.ps1 `
  -DbPath "$env:LOCALAPPDATA\LGHUB\settings.db" `
  -BackupRoot ".\backups" `
  -DirectionKeys arrows
```

The helper writes a timestamped backup under `.\backups\<yyyyMMdd-HHmmss>\`, patches settings, then runs the verifier.

## Apply with Python

Inspect the live database without writing:

```bash
python3 patch_hd2_macros.py --dry-run
```

Back up and write the default G HUB database:

```bash
python3 patch_hd2_macros.py --backup --write
```

Work from copies:

```bash
python3 patch_hd2_macros.py --db ./settings.db --json-out ./settings.patched.json --dry-run
python3 patch_hd2_macros.py --json-in ./settings.json --json-out ./settings.patched.json
```

Verify against the backup taken before the patch:

```bash
python3 verify_hd2.py --live "%LOCALAPPDATA%\LGHUB\settings.db" --backup ".\backups\YYYYMMDD-HHMMSS\settings.db"
```

Useful options:

| Option | Meaning |
|---|---|
| `--db` | Path to `settings.db` (defaults to `%LOCALAPPDATA%\LGHUB\settings.db`) |
| `--json-in` / `--json-out` | Read or write `settings.json` instead of the database |
| `--direction-keys arrows\|wasd` | Direction keys written into macros (default: arrows) |
| `--delay-ms` | Delay between macro events (default: 200) |
| `--backup` / `--backup-dir` | Copy settings files before writing |
| `--write` | Write the patched settings back |
| `--dry-run` | Report changes without writing |
| `--app-id` | Override the Helldivers 2 G HUB application id if needed |

```bash
python3 patch_hd2_macros.py --help
python3 verify_hd2.py --help
```

## What changes

- Existing Helldivers 2 sequence macros keep their IDs.
- Known short names such as `Hellbomb` or `Rocket Sentry` are matched to the official stratagem list.
- Obvious name typos are corrected.
- Missing official stratagems are added as unassigned macros named like `SOS Beacon ↑↓→↑`.
- Existing key assignments are not overwritten.

After a successful apply, start G HUB, open the Helldivers 2 profile, and bind any new macros yourself.

## Smoke test

The smoke test builds a temporary fake G HUB database. It does not need Windows or G HUB:

```bash
python3 smoke_test.py
```
