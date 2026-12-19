#!/usr/bin/env python3
"""Smoke test for the mod preview framer and XMA thumbnail simulator."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
FRAMER = HERE / "make_preview.py"
THUMB = HERE / "xma_thumb_sim.py"


def run(script: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=HERE,
        check=False,
        capture_output=True,
        text=True,
    )


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description="Smoke-test the mod preview framer and XMA thumbnail simulator.").parse_args(argv)
    for script in (FRAMER, THUMB):
        help_run = run(script, ["--help"])
        if help_run.returncode != 0 or "usage:" not in help_run.stdout:
            print(help_run.stdout)
            print(help_run.stderr)
            print(f"FAIL: --help for {script.name}")
            return 1

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        shot = tmp_path / "shot.png"
        logo = tmp_path / "logo.png"
        framed = tmp_path / "framed.png"
        overlay = tmp_path / "overlay.png"
        sim = tmp_path / "thumb-sim.png"

        image = Image.new("RGB", (1280, 720), (40, 70, 110))
        ImageDraw.Draw(image).rectangle([80, 80, 600, 400], fill=(180, 140, 70))
        image.save(shot)

        mark = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        ImageDraw.Draw(mark).ellipse([16, 16, 240, 240], fill=(230, 230, 230, 255))
        mark.save(logo)

        framed_run = run(FRAMER, [
            str(shot),
            "--title", "Lookout Scan",
            "--subtitle", "Gear preview",
            "--version", "v0.9",
            "--tags", "optional,cosmetic",
            "--label", "UPDATE",
            "--border-style", "gold",
            "--logo", str(logo),
            "--out", str(framed),
        ])
        if framed_run.returncode != 0 or not framed.exists():
            print(framed_run.stdout)
            print(framed_run.stderr)
            print("FAIL: make_preview")
            return 1
        with Image.open(framed) as im:
            if im.size != (1920, 1080):
                print("FAIL: framed size", im.size)
                return 1

        overlay_run = run(FRAMER, [
            "--overlay-only",
            "--border-style", "crystal",
            "--placeholder",
            "--out", str(overlay),
        ])
        if overlay_run.returncode != 0 or not overlay.exists():
            print(overlay_run.stdout)
            print(overlay_run.stderr)
            print("FAIL: overlay-only")
            return 1

        thumb_run = run(THUMB, [str(framed), "--out", str(sim)])
        if thumb_run.returncode != 0 or not sim.exists():
            print(thumb_run.stdout)
            print(thumb_run.stderr)
            print("FAIL: xma_thumb_sim")
            return 1
        with Image.open(sim) as im:
            if im.size[1] != 200:
                print("FAIL: thumbnail height", im.size)
                return 1

    print("SMOKE_OK mod-preview-framer")
    return 0


if __name__ == "__main__":
    sys.exit(main())
