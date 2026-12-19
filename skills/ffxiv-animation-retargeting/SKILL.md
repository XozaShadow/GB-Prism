---
name: ffxiv-animation-retargeting
description: Retarget Final Fantasy XIV .pap animations across race skeletons, run contact and hand quality checks, and assemble clean alphabetized multi-pack Penumbra releases. Use when converting emotes, poses, or loops from one playable race to another.
---

# FFXIV animation retargeting

Use this playbook when a user wants `.pap` animations moved from one FFXIV human skeleton to another, then packed for Penumbra. Work from paths the user provides. Do not assume a local game install, race, or pack name.

If `ffxiv-animation-retargeter` from this repository is available, use its CLIs. `retarget/spline.py` is a GPL-3 port of PredatorCZ/HavokLib; keep that attribution if you redistribute the code.

## 1. Confirm inputs

Collect:

- Source and destination race ids (`c0101`, `c0801`, `c1201`, and so on)
- Folder of extracted game files with `chara/human/<race>/skeleton/base/b0001/skl_<race>b0001.sklb`
- Path to a Havok 2014 XML converter such as AnimAssist or MultiAssist `animassist.exe`
- Input `.pap` files or a folder of them
- Output folder that does not already contain the destination files
- Clip type: standing, chair/seat, bed/contact, clap/pray/hand contact, start/loop/end chain

Conversion needs the converter binary. Parsing, hashing, and pack sorting do not.

## 2. Retarget without stretching the destination

The destination mesh keeps its own proportions. Copy or delta-apply rotations, scale translations by bone length, then plant feet to the destination rest clearance.

Single clip:

```bash
python3 ffxiv-animation-retargeter/retarget.py \
  --src c1201 --dst c0801 \
  --game ./game-extract \
  --animassist ./animassist.exe \
  --work ./retarget-work \
  input.pap output.pap
```

Folder of clips:

```bash
python3 ffxiv-animation-retargeter/retarget.py \
  --src c1201 --dst c0801 \
  --game ./game-extract \
  --animassist ./animassist.exe \
  --batch ./in-paps ./out-paps
```

Choose options from the clip type:

- `--plant-mode full` for standing motion
- `--plant-mode contact` for beds and lying clips
- `--plant-mode seat` plus `--seat-refs` for chairs
- `--hand-refs` for palms-together motion such as clap, pray, or applaud
- `--rest-bones` when gender-specific bones should stay at the destination rest pose
- `--slot-map` only when the user wants the clip emitted under another pose slot

Refuse to overwrite existing outputs. Keep a scratch `--work` folder with short paths; some converters fail on long paths.

## 3. Check quality before packing

For start/loop/end sets, read the seam report. The last frame of `start` should meet the first frame of `loop`, and `loop` should meet `end`.

Contact:

```bash
python3 ffxiv-animation-retargeter/retarget/contact_metrics.py \
  --skeleton ./retarget-work/skl_c0801.xml \
  --anim-xml ./converted.xml \
  --kind chair
```

Use `--kind bed` or `--kind ground` when that is the surface. Compare against a native destination clip of the same slot when the user has one.

Hands: for clap/pray clips, confirm the destination palms meet and do not cross unless the source clip deliberately crosses the arms.

Play the converted clip on the destination race in Penumbra before calling the pack done. Watch feet, seat height, mattress clipping, and hand contact.

## 4. Deduplicate and assemble the Penumbra pack

Hash Havok blobs so identical animations are not shipped twice:

```bash
python3 ffxiv-animation-retargeter/retarget/havok_hashes.py \
  --out hashes.tsv extracted=./game-extract pack=./my-pack
```

If a converted blob matches an existing file, reuse or omit the duplicate instead of adding another copy.

When writing Penumbra metadata, alphabetize groups and options. Keep `None` / `Default` first:

```bash
python3 ffxiv-animation-retargeter/retarget/pack_sort.py meta.json --in-place
```

For a multi-pack release:

- One folder per pack, with `meta.json` and the files that pack actually redirects
- Natural alphabetical order (`Pose 2` before `Pose 10`)
- Clear option names; no leftover scratch XML, HKX, or converter logs
- A short readme that names the destination races and any known clip limits

## 5. Report back

Tell the user:

- Which races and clips converted
- Seam, contact, and hand-check results
- Any clip that failed conversion or needs a seat/hand ref
- Where the pack and report were written

Do not claim a clip is game-ready until it has been checked on the destination skeleton.
