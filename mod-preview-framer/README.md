# Mod preview framer

General-purpose tools for building framed mod preview images and checking how they crop on **XIV Mod Archive** listing cards.

Created by **Prism · Gaming Companion**.

- `make_preview.py` frames a screenshot at 1920x1080 (16:9) with a title banner, optional chips, and an optional logo or watermark.
- `xma_thumb_sim.py` scales framed images to XMA's 355x200 listing thumbnail and marks the bottom-left badge area.

No personal logos, names, or presets are bundled. Pass your own title, border style, logo path, and output path on the command line.

## Why 1920x1080

XMA asks for 16:9 images to avoid cropping. Listing cards are generated at 355x200, and a **NEW!** / **UPDATE** badge sits over the bottom-left of that thumbnail. Keep important title text toward the top-left, and put optional logos toward the bottom-right.

## Requirements

- Python 3.9 or newer
- Pillow

```bash
python3 -m pip install -r requirements.txt
```

The framer uses fonts from `--font-dir` when you pass one, then common system fonts such as Liberation or DejaVu. You can drop `.ttf` files into a local `fonts/` folder if you want a specific look.

## Frame a screenshot

```bash
python3 make_preview.py shot.png \
  --title "Lookout Scan" \
  --subtitle "Gear preview" \
  --version v0.9 \
  --tags "optional,cosmetic" \
  --label "UPDATE" \
  --border-style gold \
  --logo ./logo.png \
  --out preview.png
```

Windows:

```bat
py make_preview.py shot.png --title "Lookout Scan" --border-style crystal --out preview.png
```

Useful options:

| Option | Default | Meaning |
|---|---|---|
| `--title` | none | Mod name. Long names wrap to two lines |
| `--subtitle` | empty | Tagline under the title |
| `--version` | empty | Filled chip, e.g. `v0.9` |
| `--tags` | empty | Comma-separated chips |
| `--label` | empty | Short status chip such as `WIP`, `NEW`, or `UPDATE` |
| `--creator` | empty | Optional name in the info strip |
| `--border-style` | `gold` | `gold`, `crystal`, or `rose` (`--variant` is an alias) |
| `--logo` / `--watermark` | none | PNG fitted into the bottom-right slot |
| `--placeholder` | off | Draw a generic LOGO placeholder when no logo is given |
| `--size` | `xma` | `xma`, `1440p`, `4k`, `square`, or `WIDTHxHEIGHT` |
| `--fit` | `cover` | `cover` crops to fill; `contain` keeps the whole shot on a blurred backdrop |
| `--focus` | `0.5,0.5` | Crop focus for `cover` |
| `--overlay-only` | off | Write only the transparent frame |
| `--svg` | off | Also write an editable SVG |
| `--font-dir` | auto | Optional folder of fonts to prefer |
| `--out` | `<screenshot>_framed.png` | Output path |

```bash
python3 make_preview.py --help
```

Overlay only:

```bash
python3 make_preview.py --overlay-only --border-style rose --placeholder --out overlay.png
```

## Simulate an XMA thumbnail

```bash
python3 xma_thumb_sim.py preview.png --out thumb-sim.png
python3 xma_thumb_sim.py preview-a.png preview-b.png --out thumb-sim.png
```

The red rectangle marks the listing badge area. If the title or logo collides with that box after scaling, move content or crop with `--focus`.

```bash
python3 xma_thumb_sim.py --help
```

## Smoke test

```bash
python3 smoke_test.py
```
