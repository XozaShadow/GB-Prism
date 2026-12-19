#!/usr/bin/env python3
"""Generate an importable VoiceAttack profile for Helldivers 2.

The profile holds the stratagem menu key, types each code, then releases the
menu key. It does not throw the stratagem. Utility commands tap default keys.

Stratagem names, codes, and spoken phrases live in stratagems.json next to
this script. Only the Python standard library is required.

Examples
  python3 generate_profile.py
  python3 generate_profile.py --output ./Helldivers2.vap --direction-keys wasd
  python3 generate_profile.py --commands-md ./Helldivers2-commands.md --menu-key left-ctrl
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE / "stratagems.json"
DEFAULT_OUTPUT = Path("Helldivers2.vap")

# Windows virtual-key codes
VK = {
    "LEFT_CTRL": 162,
    "RIGHT_CTRL": 163,
    "LEFT_ALT": 164,
    "LEFT_SHIFT": 160,
    "UP": 38,
    "DOWN": 40,
    "LEFT": 37,
    "RIGHT": 39,
    "W": 87,
    "A": 65,
    "S": 83,
    "D": 68,
    "TAB": 9,
    "Q": 81,
    "R": 82,
    "V": 86,
    "G": 71,
    "C": 67,
    "F": 70,
    "E": 69,
    "B": 66,
    "1": 49,
    "2": 50,
    "3": 51,
    "5": 53,
}

MENU_KEYS = {
    "left-ctrl": "LEFT_CTRL",
    "right-ctrl": "RIGHT_CTRL",
    "left-alt": "LEFT_ALT",
    "left-shift": "LEFT_SHIFT",
}

ARROW_DIR = {"U": "UP", "D": "DOWN", "L": "LEFT", "R": "RIGHT"}
WASD_DIR = {"U": "W", "D": "S", "L": "A", "R": "D"}
ARROW_GLYPH = {"U": "↑", "D": "↓", "L": "←", "R": "→"}
WASD_GLYPH = {"U": "W", "D": "S", "L": "A", "R": "D"}

# InputMode 1 = Windows Game (DirectX)
DIRECTX = 1

CATS = [
    "Mission",
    "Orbital",
    "Eagle",
    "Support Weapons",
    "Backpacks",
    "Sentries",
    "Emplacements",
    "Mines",
    "Vehicles",
    "General",
]


def new_id() -> str:
    return str(uuid.uuid4())


def action(atype, duration=0, delay=0, keys=None, ctx=None, ctx2=None, x=0, y=0, z=0, inputmode=0):
    kc = "<KeyCodes />" if not keys else (
        "<KeyCodes>" + "".join(f"<unsignedShort>{k}</unsignedShort>" for k in keys) + "</KeyCodes>"
    )
    out = f'''        <CommandAction>
          <PairingSet>false</PairingSet>
          <PairingSetElse>false</PairingSetElse>
          <Ordinal>0</Ordinal>
          <ConditionMet xsi:nil="true" />
          <IndentLevel>0</IndentLevel>
          <ConditionSkip>false</ConditionSkip>
          <Id>{new_id()}</Id>
          <ActionType>{atype}</ActionType>
          <Duration>{duration}</Duration>
          <Delay>{delay}</Delay>
          {kc}
'''
    if ctx is not None:
        out += f'          <Context xml:space="preserve">{escape(ctx)}</Context>\n'
    if ctx2 is not None:
        out += f'          <Context2 xml:space="preserve">{escape(ctx2)}</Context2>\n'
    out += f'''          <X>{x}</X>
          <Y>{y}</Y>
          <Z>{z}</Z>
          <InputMode>{inputmode}</InputMode>
          <ConditionPairing>0</ConditionPairing>
          <ConditionGroup>0</ConditionGroup>
          <ConditionStartOperator>0</ConditionStartOperator>
          <ConditionStartValue>0</ConditionStartValue>
          <ConditionStartValueType>0</ConditionStartValueType>
          <ConditionStartType>0</ConditionStartType>
          <DecimalContext1>0</DecimalContext1>
          <DecimalContext2>0</DecimalContext2>
          <DateContext1>0001-01-01T00:00:00</DateContext1>
          <DateContext2>0001-01-01T00:00:00</DateContext2>
          <Disabled>false</Disabled>
          <RandomSounds />
          <IsSuffixAction>false</IsSuffixAction>
          <DecimalTransient1>0</DecimalTransient1>
        </CommandAction>
'''
    return out


class ProfileBuilder:
    def __init__(self, args: argparse.Namespace):
        self.direction_keys = args.direction_keys
        self.menu_vk_name = MENU_KEYS[args.menu_key]
        self.menu_key_label = args.menu_key.replace("-", " ").title()
        self.menu_open_delay = args.menu_open_delay
        self.key_hold = args.key_hold
        self.key_gap = args.key_gap
        self.menu_close_delay = args.menu_close_delay
        self.profile_name = args.profile_name
        self.dir_map = ARROW_DIR if self.direction_keys == "arrows" else WASD_DIR
        self.glyph_map = ARROW_GLYPH if self.direction_keys == "arrows" else WASD_GLYPH
        self.direction_vks = {VK[name] for name in self.dir_map.values()}

    def press(self, *names, hold=None):
        hold = self.key_hold if hold is None else hold
        return action("PressKey", duration=hold, keys=[VK[n] for n in names], inputmode=DIRECTX)

    def key_down(self, *names):
        return action("KeyDown", duration=0, keys=[VK[n] for n in names], inputmode=DIRECTX)

    def key_up(self, *names):
        return action("KeyUp", duration=0, keys=[VK[n] for n in names], inputmode=DIRECTX)

    def pause(self, seconds):
        return action("Pause", duration=seconds)

    def stratagem_actions(self, code: str) -> str:
        """Hold the menu key, type directions, release the menu key."""
        out = self.key_down(self.menu_vk_name) + self.pause(self.menu_open_delay)
        steps = [c for c in code.replace(" ", "").upper()]
        for i, step in enumerate(steps):
            out += self.press(self.dir_map[step], hold=self.key_hold)
            if i < len(steps) - 1:
                out += self.pause(self.key_gap)
        out += self.pause(self.menu_close_delay) + self.key_up(self.menu_vk_name)
        return out

    def code_glyphs(self, code: str) -> str:
        return " ".join(self.glyph_map[c] for c in code.replace(" ", "").upper())

    def how_stratagem(self, code: str) -> str:
        keys = "arrow keys" if self.direction_keys == "arrows" else "W/A/S/D"
        return f"Hold {self.menu_key_label}, {self.code_glyphs(code)}, release {self.menu_key_label} ({keys})"


def command(phrases, actions, category, desc, confidence=0):
    uc = "true" if confidence else "false"
    cmd_str = phrases if isinstance(phrases, str) else ";".join(phrases)
    return f'''    <Command>
      <Id>{new_id()}</Id>
      <CommandString>{escape(cmd_str)}</CommandString>
      <ActionSequence>
{actions}      </ActionSequence>
      <Async>true</Async>
      <Enabled>true</Enabled>
      <Description>{escape(desc)}</Description>
      <Category>{escape(category)}</Category>
      <UseShortcut>false</UseShortcut>
      <keyValue>0</keyValue>
      <keyShift>0</keyShift>
      <keyAlt>0</keyAlt>
      <keyCtrl>0</keyCtrl>
      <keyWin>0</keyWin>
      <keyPassthru>true</keyPassthru>
      <UseSpokenPhrase>true</UseSpokenPhrase>
      <onlyKeyUp>false</onlyKeyUp>
      <RepeatNumber>2</RepeatNumber>
      <RepeatType>0</RepeatType>
      <CommandType>0</CommandType>
      <SourceProfile>00000000-0000-0000-0000-000000000000</SourceProfile>
      <UseConfidence>{uc}</UseConfidence>
      <minimumConfidenceLevel>{confidence}</minimumConfidenceLevel>
      <UseJoystick>false</UseJoystick>
      <joystickNumber>0</joystickNumber>
      <joystickButton>0</joystickButton>
      <joystickNumber2>0</joystickNumber2>
      <joystickButton2>0</joystickButton2>
      <joystickUp>false</joystickUp>
      <KeepRepeating>false</KeepRepeating>
      <UseProcessOverride>false</UseProcessOverride>
      <ProcessOverrideActiveWindow>true</ProcessOverrideActiveWindow>
      <LostFocusStop>false</LostFocusStop>
      <PauseLostFocus>false</PauseLostFocus>
      <LostFocusBackCompat>true</LostFocusBackCompat>
      <UseMouse>false</UseMouse>
      <Mouse1>false</Mouse1>
      <Mouse2>false</Mouse2>
      <Mouse3>false</Mouse3>
      <Mouse4>false</Mouse4>
      <Mouse5>false</Mouse5>
      <MouseUpOnly>false</MouseUpOnly>
      <MousePassThru>true</MousePassThru>
      <Referrer xsi:nil="true" />
      <ExecType>0</ExecType>
      <Confidence>0</Confidence>
      <PrefixActionCount>0</PrefixActionCount>
      <UseProfileProcessOverride>false</UseProfileProcessOverride>
      <ProfileProcessOverrideActiveWindow>false</ProfileProcessOverrideActiveWindow>
      <TargetProcessSet>false</TargetProcessSet>
      <TargetProcessType>0</TargetProcessType>
      <TargetProcessLevel>0</TargetProcessLevel>
      <CompareType>0</CompareType>
      <ExecFromWildcard>false</ExecFromWildcard>
      <IsSubCommand>false</IsSubCommand>
      <IsOverride>false</IsOverride>
    </Command>
'''


def expand_dynamic(command_string: str) -> list[str]:
    """Expand VoiceAttack multipart (;) and dynamic ([a;b;] optional) phrases."""
    chunks = []
    buf = []
    depth = 0
    for ch in command_string:
        if ch == "[":
            depth += 1
            buf.append(ch)
        elif ch == "]":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == ";" and depth == 0:
            chunks.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    chunks.append("".join(buf))

    def expand_one(s):
        m = re.search(r"\[([^\]]*)\]", s)
        if not m:
            return [s]
        body = m.group(1)
        alts = body.split(";")
        optional = bool(alts and alts[-1] == "")
        if optional:
            alts = alts[:-1]
        choices = list(alts)
        if optional:
            choices.append("")
        out = []
        for alt in choices:
            replaced = s[: m.start()] + alt + s[m.end() :]
            out.extend(expand_one(replaced))
        return out

    expanded = []
    for chunk in chunks:
        expanded.extend(expand_one(chunk))
    normed = []
    for p in expanded:
        p = re.sub(r"\s+", " ", p).strip()
        if p:
            normed.append(p)
    return normed


def load_data(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if "stratagems" not in payload or "utility" not in payload:
        raise SystemExit(f"{path} must contain 'stratagems' and 'utility' arrays")
    return payload


def build_commands(data: dict, builder: ProfileBuilder) -> list[dict]:
    cmds = []
    for row in data["stratagems"]:
        code = row["code"].replace(" ", "").upper()
        desc = f"{row['name']} — {builder.code_glyphs(code)}. Inputs the code only; throw it yourself."
        if row.get("certainty", "ok") != "ok":
            desc += f" [{row['certainty']}]"
        cmds.append({
            "cat": row["category"],
            "name": row["name"],
            "code": code,
            "phrases": row["phrases"],
            "sources": row.get("sources", ""),
            "certainty": row.get("certainty", "ok"),
            "note": row.get("note", ""),
            "how": builder.how_stratagem(code),
            "xml": command(row["phrases"], builder.stratagem_actions(code), row["category"], desc),
            "kind": "stratagem",
        })
    for row in data["utility"]:
        desc = f"{row['name']} — default key {row['how']}."
        cmds.append({
            "cat": "General",
            "name": row["name"],
            "code": "",
            "phrases": row["phrases"],
            "sources": row.get("sources", ""),
            "certainty": "ok",
            "note": "",
            "how": row["how"],
            "xml": command(row["phrases"], builder.press(row["key"], hold=row["hold"]), "General", desc),
            "kind": "utility",
        })
    return cmds


def validate(cmds: list[dict]) -> tuple[list[str], dict]:
    problems = []
    owner = {}
    empty = []
    for c in cmds:
        expanded = expand_dynamic(c["phrases"])
        if not expanded:
            empty.append(c["name"])
            continue
        for p in expanded:
            key = p.casefold()
            if key in owner and owner[key] != c["name"]:
                problems.append(
                    f"PHRASE COLLISION: {p!r} is used by both {owner[key]!r} and {c['name']!r}"
                )
            else:
                owner[key] = c["name"]
    if empty:
        problems.append("EMPTY phrases for: " + ", ".join(empty))
    return problems, owner


def write_vap(cmds: list[dict], path: Path, profile_name: str) -> str:
    profile_id = new_id()
    head = f'''<?xml version="1.0" encoding="utf-8"?>
<Profile xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <HasMB>false</HasMB>
  <Id>{profile_id}</Id>
  <Name>{escape(profile_name)}</Name>
  <Commands>
'''
    foot = '''  </Commands>
  <OverrideGlobal>false</OverrideGlobal>
  <GlobalHotkeyIndex>0</GlobalHotkeyIndex>
  <GlobalHotkeyEnabled>false</GlobalHotkeyEnabled>
  <GlobalHotkeyValue>0</GlobalHotkeyValue>
  <GlobalHotkeyShift>0</GlobalHotkeyShift>
  <GlobalHotkeyAlt>0</GlobalHotkeyAlt>
  <GlobalHotkeyCtrl>0</GlobalHotkeyCtrl>
  <GlobalHotkeyWin>0</GlobalHotkeyWin>
  <GlobalHotkeyPassThru>false</GlobalHotkeyPassThru>
  <OverrideMouse>false</OverrideMouse>
  <MouseIndex>0</MouseIndex>
  <OverrideStop>false</OverrideStop>
  <StopCommandHotkeyEnabled>false</StopCommandHotkeyEnabled>
  <StopCommandHotkeyValue>0</StopCommandHotkeyValue>
  <StopCommandHotkeyShift>0</StopCommandHotkeyShift>
  <StopCommandHotkeyAlt>0</StopCommandHotkeyAlt>
  <StopCommandHotkeyCtrl>0</StopCommandHotkeyCtrl>
  <StopCommandHotkeyWin>0</StopCommandHotkeyWin>
  <StopCommandHotkeyPassThru>false</StopCommandHotkeyPassThru>
  <DisableShortcuts>false</DisableShortcuts>
  <UseOverrideListening>false</UseOverrideListening>
  <OverrideJoystickGlobal>false</OverrideJoystickGlobal>
  <GlobalJoystickIndex>0</GlobalJoystickIndex>
  <GlobalJoystickButton>0</GlobalJoystickButton>
  <GlobalJoystickNumber>0</GlobalJoystickNumber>
  <GlobalJoystickButton2>0</GlobalJoystickButton2>
  <GlobalJoystickNumber2>0</GlobalJoystickNumber2>
  <ReferencedProfile xsi:nil="true" />
  <ExportVAVersion>1.8.9</ExportVAVersion>
  <ExportOSVersionMajor>10</ExportOSVersionMajor>
  <ExportOSVersionMinor>0</ExportOSVersionMinor>
  <ExportOSVersionBuild>0</ExportOSVersionBuild>
  <ExportOSVersionServicePack>0</ExportOSVersionServicePack>
  <OverrideConfidence>false</OverrideConfidence>
  <Confidence>0</Confidence>
  <CatchAllEnabled>false</CatchAllEnabled>
  <CatchAllId xsi:nil="true" />
  <InitializeCommandEnabled>false</InitializeCommandEnabled>
  <InitializeCommandId xsi:nil="true" />
  <UseProcessOverride>false</UseProcessOverride>
  <ProcessOverrideAciveWindow>true</ProcessOverrideAciveWindow>
  <DictationCommandEnabled>false</DictationCommandEnabled>
  <DictationCommandId xsi:nil="true" />
  <EnableProfileSwitch>false</EnableProfileSwitch>
  <CategoryGroups />
  <GroupCategory>true</GroupCategory>
</Profile>
'''
    xml = head + "".join(c["xml"] for c in cmds) + foot
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(xml, encoding="utf-8", newline="\r\n")
    return xml


def unique_examples(phrase_str: str, limit: int = 6) -> str:
    seen = []
    for p in expand_dynamic(phrase_str):
        if p not in seen:
            seen.append(p)
        if len(seen) >= 20:
            break
    bare = [p for p in seen if not re.match(r"^(call in|call|drop|deploy|throw)\b", p, re.I)]
    lead = [p for p in seen if p not in bare]
    picked = (bare + lead)[:limit]
    return " / ".join(picked)


def write_md(cmds: list[dict], owner_count: int, path: Path, builder: ProfileBuilder, data: dict, vap_path: Path) -> None:
    counts = defaultdict(int)
    for c in cmds:
        counts[c["cat"]] += 1
    key_label = "dedicated arrow keys" if builder.direction_keys == "arrows" else "W/A/S/D"
    lines = [
        "# Helldivers 2 – VoiceAttack command list",
        "",
        f"Profile: **{builder.profile_name}** (file `{vap_path.name}`).",
        "",
        "## How it inputs a stratagem",
        "",
        f"Each stratagem command **holds {builder.menu_key_label}** (the default stratagem menu key), "
        f"types the code on the **{key_label}**, then **releases {builder.menu_key_label}**. "
        "It does **not** throw the stratagem — that is left to you.",
        "",
        "Helldivers 2 accepts both arrow keys and W/A/S/D for stratagem directions. "
        "Generate the profile with `--direction-keys arrows` (default) or `--direction-keys wasd` "
        "to match the binds you use in-game. VoiceAttack stores Windows virtual-key codes; "
        "arrow keys are sent as the dedicated arrows, not numpad 8/2/4/6.",
        "",
        "### Timings",
        "",
        f"- Menu open delay after menu key down: **{builder.menu_open_delay:.2f}s**",
        f"- Each direction key held for: **{builder.key_hold:.2f}s**",
        f"- Gap between direction presses: **{builder.key_gap:.2f}s**",
        f"- Delay before menu key release: **{builder.menu_close_delay:.2f}s**",
        "",
        "Change these with `--menu-open-delay`, `--key-hold`, `--key-gap`, and `--menu-close-delay`.",
        "",
        "### Sources for codes",
        "",
        "- Primary: [The Helldivers Wiki](https://helldivers.wiki.gg/wiki/Stratagems) as compiled by "
        "[SenseOS, 2 Nov 2026](https://senseos.gg/guides/helldivers-2/stratagem-codes/) "
        "(checked against patch 7.2.2, 29 Oct 2026), cross-checked against "
        "[Power Up Gaming, 28 Sep 2026](https://powerupgaming.co.uk/2026/09/28/helldivers-2-all-stratagem-codes/).",
        "- Mission basics (Reinforce, Resupply, SOS, Eagle Rearm, Hellbomb, Flag, SEAF): Wiki + Shacknews.",
        "- Extra mission objectives not on those loadout lists: HELLSTRAT and/or Utila, flagged below when only one source has the code.",
        "",
        f"**{len(cmds)} commands** in this profile: "
        + ", ".join(f"{cat} {counts[cat]}" for cat in CATS if counts[cat])
        + f". About {owner_count} spoken phrase variations after expanding the dynamic sections.",
        "",
        "Say any of the listed forms. Square brackets are VoiceAttack dynamic sections: `[call in;drop;]` means you can also skip that part.",
        "",
        "## Codes omitted or conflicting",
        "",
        "| Item | Why it is not in the profile | Codes reported |",
        "|---|---|---|",
    ]
    for row in data.get("omitted", []):
        lines.append(f"| {row['item']} | {row['why']} | {row['codes'] or '—'} |")
    lines += [
        "",
        "Utility keys **not** included: dive / prone / sprint toggle. Default binds for those actions have disagreed across public key lists, so they were left out. Sprint is hold-to-sprint by default, so a toggle command would be the wrong kind of keypress.",
        "",
    ]

    for cat in CATS:
        group = [c for c in cmds if c["cat"] == cat]
        if not group:
            continue
        lines += [f"## {cat}", ""]
        if cat == "General":
            lines += [
                "These press a single default key. They are not stratagems.",
                "",
                "| Say (examples) | Does | Key | Source |",
                "|---|---|---|---|",
            ]
            for c in group:
                lines.append(f"| {unique_examples(c['phrases'])} | {c['name']} | {c['how']} | {c['sources']} |")
            lines.append("")
            continue
        lines += [
            "| Stratagem | Code | Say (examples) | Source | Notes |",
            "|---|---|---|---|---|",
        ]
        for c in group:
            flag = ""
            if c["certainty"] == "wiki-only":
                flag = "Wiki only (newer than Power Up). "
            elif c["certainty"] == "single-source":
                flag = "**Unverified second source.** "
            note = (flag + c["note"]).strip()
            lines.append(
                f"| {c['name']} | {builder.code_glyphs(c['code'])} | {unique_examples(c['phrases'])} | {c['sources']} | {note} |"
            )
        lines.append("")

    lines += [
        "## Importing",
        "",
        f"1. In VoiceAttack, open **Import Profile** and choose `{vap_path}`.",
        f"2. Select **{builder.profile_name}** from the profile dropdown.",
        "3. This profile only presses keys, so the 'Block potentially harmful profile actions' import option should not matter.",
        "4. Enable push-to-talk in VoiceAttack options if you do not want the profile listening continuously. See the tool README for setup notes.",
        "5. If a code feels too fast or too slow, regenerate with the timing flags listed above.",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_and_count(xml_text: str, cmds: list[dict], builder: ProfileBuilder) -> int:
    root = ET.fromstring(xml_text)
    ns = ""
    if root.tag.startswith("{"):
        ns = root.tag.split("}")[0] + "}"
    commands = list(root.findall(f"{ns}Commands/{ns}Command") or root.findall(f"{ns}Command"))
    if not commands:
        cmds_el = root.find(f"{ns}Commands")
        if cmds_el is not None:
            commands = list(cmds_el)
    if len(commands) != len(cmds):
        raise SystemExit(f"XML command count {len(commands)} != data count {len(cmds)}")
    expected_dir = {letter: VK[builder.dir_map[letter]] for letter in "UDLR"}
    menu_vk = VK[builder.menu_vk_name]
    for i, (cmd, data) in enumerate(zip(commands, cmds)):
        cs = cmd.find(f"{ns}CommandString")
        if cs is None or not (cs.text or "").strip():
            raise SystemExit(f"Empty CommandString at index {i} ({data['name']})")
        if data["kind"] == "stratagem":
            sequence = cmd.find(f"{ns}ActionSequence")
            types = [a.find(f"{ns}ActionType").text for a in sequence]
            if types[0] != "KeyDown" or types[-1] != "KeyUp":
                raise SystemExit(f"{data['name']}: expected KeyDown…KeyUp, got {types[0]}…{types[-1]}")
            down_keys = [int(k.text) for k in sequence[0].find(f"{ns}KeyCodes")]
            up_keys = [int(k.text) for k in sequence[-1].find(f"{ns}KeyCodes")]
            if down_keys != [menu_vk] or up_keys != [menu_vk]:
                raise SystemExit(f"{data['name']}: menu key {down_keys}/{up_keys} != {menu_vk}")
            codes = []
            for a in sequence:
                if a.find(f"{ns}ActionType").text == "PressKey":
                    for k in a.find(f"{ns}KeyCodes"):
                        codes.append(int(k.text))
            if not codes:
                raise SystemExit(f"{data['name']}: no direction PressKey actions")
            bad = [k for k in codes if k not in builder.direction_vks]
            if bad:
                raise SystemExit(f"{data['name']}: unexpected direction key(s) {bad}")
            expected = [expected_dir[c] for c in data["code"]]
            if codes != expected:
                raise SystemExit(f"{data['name']}: directions {codes} != expected {expected}")
    return len(commands)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Generate an importable VoiceAttack .vap profile for Helldivers 2 stratagems and quick actions.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument(
        "-o", "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output path for the VoiceAttack .vap profile",
    )
    ap.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA,
        help="Stratagem and phrase data JSON",
    )
    ap.add_argument(
        "--commands-md",
        type=Path,
        help="Optional path to write a Markdown command cheat sheet",
    )
    ap.add_argument(
        "--direction-keys",
        choices=("arrows", "wasd"),
        default="arrows",
        help="Keys used to type stratagem codes",
    )
    ap.add_argument(
        "--menu-key",
        choices=tuple(MENU_KEYS),
        default="left-ctrl",
        help="Key held to open the stratagem menu",
    )
    ap.add_argument("--profile-name", default="Helldivers 2", help="VoiceAttack profile name")
    ap.add_argument("--menu-open-delay", type=float, default=0.12, help="Seconds to wait after holding the menu key")
    ap.add_argument("--key-hold", type=float, default=0.05, help="Seconds each direction key is held")
    ap.add_argument("--key-gap", type=float, default=0.04, help="Seconds between direction presses")
    ap.add_argument("--menu-close-delay", type=float, default=0.05, help="Seconds to wait before releasing the menu key")
    ap.add_argument("--validate-only", action="store_true", help="Validate data and phrases without writing files")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data = load_data(args.data)
    builder = ProfileBuilder(args)
    cmds = build_commands(data, builder)
    problems, owner = validate(cmds)
    if problems:
        print("VALIDATION FAILED:")
        for p in problems:
            print(" -", p)
        return 1
    if args.validate_only:
        print(f"OK: {len(cmds)} commands, {len(owner)} expanded unique phrases")
        return 0

    xml = write_vap(cmds, args.output, args.profile_name)
    n = parse_and_count(xml, cmds, builder)
    if args.commands_md:
        write_md(cmds, len(owner), args.commands_md, builder, data, args.output)

    counts = defaultdict(int)
    for c in cmds:
        counts[c["cat"]] += 1
    print(f"Wrote {args.output} ({args.output.stat().st_size} bytes)")
    if args.commands_md:
        print(f"Wrote {args.commands_md} ({args.commands_md.stat().st_size} bytes)")
    print(f"Commands: {n}  expanded unique phrases: {len(owner)}")
    print(f"Direction keys: {args.direction_keys}  menu key: {args.menu_key}")
    for cat in CATS:
        if counts[cat]:
            print(f"  {cat}: {counts[cat]}")
    flags = [c for c in cmds if c["certainty"] != "ok"]
    if flags:
        print("Flagged:")
        for c in flags:
            print(f"  [{c['certainty']}] {c['name']} — {c['sources']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
