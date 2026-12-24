# FFXIV animation retargeter

Standalone tools for retargeting Final Fantasy XIV `.pap` animations between human race skeletons, checking contact and hand quality, hashing Havok blobs, and alphabetizing Penumbra pack metadata.

Created by **Prism · Gaming Companion**.

The converter copies joint rotations and scales translations by destination bone lengths. It does not stretch or squash the destination mesh. Foot planting, optional seat/contact modes, and an optional palms-together hand fix are available from the CLI.

## License and attribution

`retarget/spline.py` is a Python/numpy port of the Havok 2014 spline decompressor in [PredatorCZ/HavokLib](https://github.com/PredatorCZ/HavokLib) (`hka_spline_decompressor.cpp`), which is licensed under the **GNU General Public License v3**.

Because this package imports that module, **ffxiv-animation-retargeter is distributed under GPL-3.0**. See [LICENSE](LICENSE). The rest of the GB-Prism repository stays under the MIT license in the repository root.

Havok is a trademark of Microsoft. This package does not ship Havok SDK binaries or game files.

## Requirements

- Python 3.9 or newer
- [numpy](https://numpy.org/)
- Extracted game files for the source and destination races, including  
  `chara/human/<race>/skeleton/base/b0001/skl_<race>b0001.sklb`
- A Havok 2014 XML converter with the AnimAssist / MultiAssist command-line modes used below. Common choices are [AnimAssist](https://github.com/0ceal0t/AnimAssist) or [MultiAssist](https://github.com/ilmheg/MultiAssist) (`animassist.exe`). Conversion is Windows-oriented because those converters are Windows binaries. Parsing, hashing, pack sorting, and the smoke tests run anywhere Python 3 is available.

```bash
python3 -m pip install -r requirements.txt
```

Pass every path on the command line. The tools do not assume a particular install folder.

## Retarget one clip or a folder

```bash
python3 retarget.py \
  --src c1201 --dst c0801 \
  --game ./game-extract \
  --animassist ./animassist.exe \
  --work ./retarget-work \
  input.pap output.pap
```

Batch mode converts every `.pap` in a folder and writes `retarget-report.json`, including start/loop/end seam checks:

```bash
python3 retarget.py \
  --src c1201 --dst c0801 \
  --game ./game-extract \
  --animassist ./animassist.exe \
  --batch ./in-paps ./out-paps
```

Useful options:

| Option | Default | Meaning |
|---|---|---|
| `--src` / `--dst` | required | Race ids such as `c0101`, `c0801`, `c1201` |
| `--game` | required | Extracted game folder with `chara/human/...` skeletons |
| `--animassist` | required | Path to the Havok XML converter |
| `--work` | `./retarget-work` | Scratch folder for intermediate Havok files |
| `--rot` | `copy` | `copy` keeps source joint angles; `delta` applies them on the destination rest pose |
| `--no-plant` | off | Skip destination foot planting |
| `--plant-mode` | `full` | `full`, `contact` (beds / lying clips), or `seat` (chairs) |
| `--seat-refs` | none | JSON of destination seated pelvis offsets |
| `--hand-refs` | none | JSON of clips that should get the palms-together hand fix |
| `--rest-bones` | none | Comma-separated bones held at the destination rest pose |
| `--slot-map` | none | JSON that emits a clip under another pose slot name |
| `--compress` | off | Havok predictive compression (smaller files; verify in game before shipping) |

The converter refuses to overwrite an existing output file.

```bash
python3 retarget.py --help
```

## Quality checks and pack helpers

Hash Havok blobs so duplicate animations across races or packs can be found:

```bash
python3 retarget/havok_hashes.py --out hashes.tsv extracted=./game-extract pack=./my-pack
```

Decode unique blobs and record track-to-bone maps (needs the converter):

```bash
python3 retarget/decode_tracks.py \
  --pap-dir ./in-paps \
  --out ./decode-out \
  --animassist ./animassist.exe
```

Measure chair, ground, or bed contact from converter XML:

```bash
python3 retarget/contact_metrics.py \
  --skeleton ./retarget-work/skl_c0801.xml \
  --anim-xml ./retarget-work/c0801_clip.xml \
  --kind chair
```

Rename a clip onto another pose slot and/or race id:

```bash
python3 retarget/papslot.py pose01.pap pose02.pap --kind pose --n 2 --race c0801
```

Alphabetize a Penumbra `meta.json` so groups and options stay in natural order, with `None` / `Default` kept first:

```bash
python3 retarget/pack_sort.py meta.json --in-place
```

Each helper supports `--help`.

## Suggested release check

1. Convert a small start/loop/end chain and read the seam report.
2. Compare chair, bed, or clap clips against a native destination clip with `contact_metrics.py` and, for palms-together motion, the hand-fix refs.
3. Deduplicate identical Havok blobs with `havok_hashes.py` before packing.
4. Sort the Penumbra metadata, then load the pack in Penumbra and play the clips on the destination race.

## Smoke test

The smoke test builds a tiny synthetic `.pap`, runs the parsers and pack helpers, and checks `--help`. It does not need game files or `animassist.exe`.

```bash
python3 smoke_test.py
```
