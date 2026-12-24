---
name: pc-gaming-controls-and-macros
description: Remap PC game keybinds around default controls without conflicts, set up Logitech G HUB per-game macros without overwriting existing binds, and build VoiceAttack .vap profiles that use push-to-talk. Use when configuring game controls, G HUB macros, or VoiceAttack profiles.
---

# PC gaming controls and macros

Use this playbook when a user wants cleaner keyboard/mouse binds, Logitech G HUB macros, or a VoiceAttack profile. Preserve the game's default controls unless the user asks to replace a specific bind. Never overwrite an existing assignment just to make room for a macro.

If this repository's `lghub-helldivers2-macros` or `voiceattack-helldivers2` tools are relevant, use them as examples of the safe pattern: backup first, patch only the target profile, keep existing IDs and binds.

## 1. Inventory the current controls

Ask for or read:

- The game and whether it uses default keyboard/mouse binds
- Current in-game keybind list, including hold vs toggle actions
- Push-to-talk key for voice chat
- Logitech G HUB profile for that game, if any
- VoiceAttack profile, if any

Write down every action the user wants on a key, mouse button, G-key, or spoken phrase. Flag collisions before changing anything.

## 2. Remap around the defaults

- Start from the game's default binds. Move a default only when it blocks a requested action.
- Prefer unused keys, mouse side buttons, or modifiers over stealing WASD, jump, crouch, interact, reload, or push-to-talk.
- Keep hold-to-activate actions on hold. Do not turn push-to-talk, aim, or a stratagem menu into a toggle unless the user asks.
- One physical input should not fire two combat actions.
- After remapping, list the final binds in a short table: action, key, and whether it is still the default.

## 3. Logitech G HUB macros without clobbering binds

G HUB overwrites `settings.db` while it is running. Before any patch:

1. Ask the user to quit G HUB from the tray icon.
2. Confirm `lghub`, `lghub_agent`, `lghub_system_tray`, and `lghub_updater` are not running.
3. Back up `%LOCALAPPDATA%\LGHUB\settings.db` and `settings.json`.
4. Edit only the target game profile.

Rules while patching:

- Keep existing macro IDs so current G-key and button assignments stay valid.
- Do not overwrite a key or button that already has a bind. Add new macros unassigned, or use a key the user named.
- Leave Desktop and other game profiles alone.
- If a patch goes wrong, restore the backup with G HUB still quit, then start G HUB again.

For Helldivers 2 stratagem macros, `lghub-helldivers2-macros` already follows this pattern. Read that folder's README before adapting it to another game.

## 4. VoiceAttack profiles and push-to-talk

- A `.vap` profile should listen only when the user wants it to. Prefer a VoiceAttack push-to-talk or a listening hotkey over always-on recognition in noisy games.
- Do not bind VoiceAttack push-to-talk to the same key as the game's voice-chat push-to-talk unless the user wants both to share it and understands the overlap.
- Spoken commands should use the game's current binds, not assumed defaults, if the user remapped anything.
- For Helldivers 2, stratagem commands should open the stratagem menu, type the code, and release the menu key. They should not throw the stratagem unless the user asks.
- `voiceattack-helldivers2/generate_profile.py` can build a starter `.vap`. Import it in VoiceAttack, then test one harmless command before using it in a match.

## 5. Verify

- In game, press each changed bind once in a safe area.
- Confirm G HUB still shows the old assignments plus the new macros.
- Confirm VoiceAttack hears a command only while push-to-talk or listening is active.
- Leave backups until the user says the setup feels right.

Report the final bind table, what was left at default, and where the backups are.
