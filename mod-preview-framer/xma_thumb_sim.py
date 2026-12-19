#!/usr/bin/env python3
"""Preview how framed images look as XIV Mod Archive listing thumbnails.

XMA listing cards are 355x200. A "NEW!" / "UPDATE" badge (about 160x40) sits
over the bottom-left corner. This tool scales each framed image to that size
and marks the badge area so you can check that titles and logos stay readable.

Examples
  python3 xma_thumb_sim.py preview.png --out thumb-sim.png
  python3 xma_thumb_sim.py a.png b.png --out thumb-sim.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

DEFAULT_SIZE = (355, 200)
# left, top, right, bottom of the badge overlay on a 355x200 thumbnail
DEFAULT_BADGE = (16, 152, 176, 192)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Simulate XIV Mod Archive listing thumbnails and badge crop.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("images", nargs="+", help="framed preview images to simulate")
    ap.add_argument("-o", "--out", required=True, help="output PNG path")
    ap.add_argument("--width", type=int, default=DEFAULT_SIZE[0], help="thumbnail width")
    ap.add_argument("--height", type=int, default=DEFAULT_SIZE[1], help="thumbnail height")
    ap.add_argument(
        "--badge",
        default="16,152,176,192",
        help="badge rectangle as left,top,right,bottom in thumbnail pixels",
    )
    ap.add_argument("--gap", type=int, default=10, help="gap between thumbnails")
    ap.add_argument("--no-badge", action="store_true", help="do not draw the badge overlay")
    return ap.parse_args(argv)


def parse_badge(text: str) -> tuple[int, int, int, int]:
    parts = [int(p.strip()) for p in text.split(",")]
    if len(parts) != 4:
        raise SystemExit("--badge must be left,top,right,bottom")
    return parts[0], parts[1], parts[2], parts[3]


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    badge = parse_badge(args.badge)
    thumbs = []
    for path in args.images:
        image_path = Path(path)
        if not image_path.exists():
            raise SystemExit(f"image not found: {image_path}")
        im = Image.open(image_path).convert("RGBA").resize((args.width, args.height), Image.LANCZOS)
        if not args.no_badge:
            overlay = Image.new("RGBA", im.size)
            ImageDraw.Draw(overlay).rectangle(
                list(badge),
                fill=(255, 40, 40, 110),
                outline=(255, 80, 80, 255),
            )
            im.alpha_composite(overlay)
        thumbs.append(im)

    canvas_w = (args.width + args.gap) * len(thumbs) - args.gap
    out = Image.new("RGBA", (canvas_w, args.height), (52, 58, 64, 255))
    for i, im in enumerate(thumbs):
        out.paste(im, (i * (args.width + args.gap), 0))
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path)
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
