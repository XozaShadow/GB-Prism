#!/usr/bin/env python3
"""Lightweight smoke test for the VoiceAttack profile generator."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "generate_profile.py"


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=HERE,
        check=False,
        capture_output=True,
        text=True,
    )


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description="Smoke-test the VoiceAttack Helldivers 2 profile generator.").parse_args(argv)
    help_run = run(["--help"])
    if help_run.returncode != 0 or "direction-keys" not in help_run.stdout:
        print(help_run.stdout)
        print(help_run.stderr)
        print("FAIL: --help")
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        vap = tmp_path / "Helldivers2.vap"
        md = tmp_path / "commands.md"
        gen = run([
            "--output", str(vap),
            "--commands-md", str(md),
            "--direction-keys", "arrows",
        ])
        if gen.returncode != 0:
            print(gen.stdout)
            print(gen.stderr)
            print("FAIL: generate arrows profile")
            return 1
        root = ET.parse(vap).getroot()
        commands = root.find("Commands")
        if commands is None or len(list(commands)) < 100:
            print("FAIL: expected a full command list")
            return 1
        text = vap.read_text(encoding="utf-8")
        if "Helldivers 2" not in text:
            print("FAIL: profile name missing")
            return 1
        md_text = md.read_text(encoding="utf-8")
        if "Importing" not in md_text or "Reinforce" not in md_text:
            print("FAIL: cheat sheet incomplete")
            return 1

        wasd = tmp_path / "Helldivers2-wasd.vap"
        gen_wasd = run(["--output", str(wasd), "--direction-keys", "wasd", "--menu-key", "left-ctrl"])
        if gen_wasd.returncode != 0:
            print(gen_wasd.stdout)
            print(gen_wasd.stderr)
            print("FAIL: generate WASD profile")
            return 1
        wasd_text = wasd.read_text(encoding="utf-8")
        # VK_W = 87 should appear for WASD direction presses
        if "<unsignedShort>87</unsignedShort>" not in wasd_text:
            print("FAIL: WASD profile did not emit W key codes")
            return 1

        validate = run(["--validate-only"])
        if validate.returncode != 0:
            print(validate.stdout)
            print(validate.stderr)
            print("FAIL: --validate-only")
            return 1

    print("SMOKE_OK voiceattack-helldivers2")
    return 0


if __name__ == "__main__":
    sys.exit(main())
