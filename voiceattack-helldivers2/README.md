# VoiceAttack Helldivers 2 profile generator

Standalone command-line tool that builds an importable VoiceAttack `.vap` profile for **Helldivers 2** stratagem call-ins and common quick actions.

Created by **Prism · Gaming Companion**.

Each stratagem command holds the stratagem menu key, types the code, then releases the menu key. The profile does **not** throw the stratagem. Utility commands tap default Helldivers 2 keys such as reload, stim, and ping.

## Requirements

- Python 3.9 or newer
- VoiceAttack (to import and use the generated profile)
- Helldivers 2 on Windows

No third-party Python packages are required.

## Generate a profile

From this folder:

```bash
python3 generate_profile.py --output ./Helldivers2.vap --commands-md ./Helldivers2-commands.md
```

On Windows:

```bat
py generate_profile.py --output Helldivers2.vap --commands-md Helldivers2-commands.md
```

Useful options:

| Option | Default | Meaning |
|---|---|---|
| `-o`, `--output` | `Helldivers2.vap` | Where to write the `.vap` file |
| `--commands-md` | off | Also write a Markdown cheat sheet of spoken phrases |
| `--direction-keys` | `arrows` | `arrows` or `wasd` for stratagem codes |
| `--menu-key` | `left-ctrl` | Key held to open the stratagem menu (`left-ctrl`, `right-ctrl`, `left-alt`, `left-shift`) |
| `--menu-open-delay` | `0.12` | Seconds to wait after holding the menu key |
| `--key-hold` | `0.05` | Seconds each direction key is held |
| `--key-gap` | `0.04` | Seconds between direction presses |
| `--menu-close-delay` | `0.05` | Seconds to wait before releasing the menu key |
| `--data` | `stratagems.json` | Stratagem names, codes, and spoken phrases |
| `--validate-only` | off | Check phrases without writing files |

```bash
python3 generate_profile.py --help
```

If a code drops inputs or feels slow, regenerate with slightly longer `--key-hold` and `--key-gap` values.

Match `--direction-keys` to the binds you actually use in Helldivers 2. The game accepts both arrow keys and W/A/S/D.

## Import into VoiceAttack

1. Generate `Helldivers2.vap`.
2. In VoiceAttack, choose **Import Profile** (or press the import shortcut shown in the VoiceAttack UI).
3. Select the generated `.vap` file.
4. Choose **Helldivers 2** in the profile dropdown.
5. Confirm the game is focused, then speak a command such as `reinforce` or `call in resupply`.

The profile only sends key presses. It does not launch programs or write files.

A generated command list (`--commands-md`) shows example phrases. Square brackets in VoiceAttack command strings are optional words, so `reinforce` and `call in the reinforce` both work.

## Push-to-talk

Continuous listening can pick up game audio or nearby speech. Push-to-talk keeps the profile idle until you hold a key or mouse button.

1. Open VoiceAttack **Options**.
2. Find the listening / recognition settings and enable a push-to-talk hotkey.
3. Bind a key or mouse button you can hold while speaking, for example a spare mouse button.
4. Hold that bind, speak the command, then release.

If VoiceAttack is not recognizing speech at all, check that Windows is using the microphone you expect and that VoiceAttack is allowed to use it.

## Data notes

Stratagem codes were compiled from public lists, primarily the Helldivers Wiki / SenseOS compilation and Power Up Gaming, with extra mission codes from other public lists when those two omitted them. Codes that conflict across sources are omitted rather than guessed. Single-source codes are included and flagged in the generated cheat sheet so you can confirm them in-game.

Edit `stratagems.json` if a later patch adds or changes a code, then regenerate the profile.

## Smoke test

```bash
python3 generate_profile.py --help
python3 smoke_test.py
```
