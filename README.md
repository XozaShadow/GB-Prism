# GB-Prism

Tools and utilities created by **Prism · Gaming Companion**.

This repository holds cleaned-up, standalone versions of Prism's gaming and modding helpers. Each tool lives in its own folder, uses command-line arguments instead of machine-specific paths, and can be run without the original workstation setup.

## Tools

### [voiceattack-helldivers2](voiceattack-helldivers2/)

Generates an importable VoiceAttack `.vap` profile for Helldivers 2 stratagem call-ins and common quick actions. You can choose the output path, arrow keys or W/A/S/D for stratagem codes, and the key used to open the stratagem menu.

### [lghub-helldivers2-macros](lghub-helldivers2-macros/)

Backs up Logitech G HUB `settings.db` / `settings.json`, injects Helldivers 2 stratagem macros into the Helldivers 2 profile without overwriting existing key assignments, and verifies the result. Defaults to the standard Windows `%LOCALAPPDATA%\LGHUB` folder.

### [mod-preview-framer](mod-preview-framer/)

Frames a screenshot for XIV Mod Archive preview images and simulates the 355x200 listing thumbnail, including the bottom-left badge area. Title, border style, optional logo/watermark, and output path are command-line arguments.

## Requirements

- Python 3.9 or newer
- [Pillow](https://python-pillow.org/) for the mod preview framer only

```bash
python3 -m pip install -r mod-preview-framer/requirements.txt
```

VoiceAttack and Logitech G HUB are Windows applications. The generators and smoke tests themselves run anywhere Python 3 is available.

## Quick start

```bash
python3 voiceattack-helldivers2/generate_profile.py --output ./Helldivers2.vap
python3 lghub-helldivers2-macros/patch_hd2_macros.py --help
python3 mod-preview-framer/make_preview.py --help
```

Each tool folder has its own README with setup, safety notes, and examples.

## License

MIT. See [LICENSE](LICENSE).
