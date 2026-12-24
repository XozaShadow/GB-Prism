#!/usr/bin/env python3
"""Retarget FFXIV human .pap animations between race skeletons (no stretch / squish).

  python retarget.py --src c1201 --dst c0801 --game GAME_DIR --animassist ANIMASSIST in.pap out.pap
  python retarget.py --src c1201 --dst c0801 --game GAME_DIR --animassist ANIMASSIST --batch IN_DIR OUT_DIR
Options: --rot copy|delta (default copy)  --no-plant (skip foot planting)  --compress (predictive)
         --game DIR (extracted game files with chara/human/cXXXX/skeleton/...)
         --animassist PATH  --work DIR
Pipeline: pap -> havok tagfile -> animassist 4 (XML) -> spline decode -> pointwise retarget ->
interleaved XML -> animassist 5 (tagfile) -> verify by re-decoding -> new pap (dst model id,
original timeline). Conversion needs a Havok 2014 XML converter such as animassist.exe.
Never overwrites outputs. Batch mode verifies chain seams (X_start last frame == X_loop first
frame, loop -> end) before and after conversion and prints a report."""
import argparse, os, re, subprocess, sys, struct, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import paplib, hkxml, hkwrite, spline, papslot, retarget_core as rc

def run_aa(aa, args, out):
    # animassist writes its output, then often crashes on exit (0xC0000005); judge by the output file
    if os.path.exists(out): os.remove(out)
    subprocess.run([aa] + args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    if not os.path.exists(out) or os.path.getsize(out) == 0: raise RuntimeError('animassist %s produced no output' % args[0])
    if out.endswith('.xml') and not open(out, 'rb').read()[-64:].strip().endswith(b'</hkpackfile>'):
        raise RuntimeError('animassist XML truncated: ' + out)

class Ctx:
    def __init__(s, a):
        s.aa, s.game, s.work, s.rot, s.plant = a.animassist, a.game, a.work, a.rot, not a.no_plant
        s.plant_mode = a.plant_mode; s.seat_refs = json.load(open(a.seat_refs)) if a.seat_refs else {}; s.cur = ''; s.slot_map = json.load(open(a.slot_map)) if a.slot_map else {}
        s.hand_refs = json.load(open(a.hand_refs)) if getattr(a, 'hand_refs', '') else {}; s.compress = getattr(a, 'compress', False); s.rest_bones = tuple(x for x in (getattr(a, 'rest_bones', '') or '').split(',') if x)
        os.makedirs(s.work, exist_ok=True); s.skel = {}
    def skeleton(s, race):
        if race not in s.skel:
            xml = os.path.join(s.work, 'skl_%s.xml' % race)
            if not os.path.exists(xml):
                p = os.path.join(s.game, 'chara', 'human', race, 'skeleton', 'base', 'b0001', 'skl_%sb0001.sklb' % race)
                d = open(p, 'rb').read(); hk = os.path.join(s.work, 'skl_%s.hkx' % race)
                open(hk, 'wb').write(d[struct.unpack_from('<I', d, 12)[0]:])
                run_aa(s.aa, ['1', hk, xml], xml)
            s.skel[race] = hkxml.load_skeleton(xml)
        return s.skel[race]

def decode_pap(ctx, path, tag):
    P = paplib.load(path)
    hk = os.path.join(ctx.work, tag + '.hkx'); xml = os.path.join(ctx.work, tag + '.xml')
    open(hk, 'wb').write(bytes(P.data[P.havok_off:P.tl_off]))
    run_aa(ctx.aa, ['4', 'x', hk, xml], xml)
    txt, clips = hkxml.load_container(xml)
    for c in clips:
        c['frames'] = spline.decode(c) if c['cls'] == 'hkaSplineCompressedAnimation' else c['transforms']
    return P, txt, clips

def convert(ctx, src, dst, inp, outp, tag):
    if os.path.exists(outp): raise SystemExit('refusing to overwrite ' + outp)
    S, D = ctx.skeleton(src), ctx.skeleton(dst)
    P, txt, clips = decode_pap(ctx, inp, tag)
    xml = hkwrite.strip_types(txt); results = []
    for c in clips:
        add = (c['blendHint'] or '').startswith('ADDITIVE')
        sr = ctx.seat_refs.get(os.path.basename(inp)); lock = False
        fl = None
        if isinstance(sr, dict): lock = bool(sr.get('lock')); fl = ((float(sr['floor']), sr.get('floor_set', 'low')) + ((float(sr['cap']),) if 'cap' in sr else ())) if 'floor' in sr else None; sr = sr.get('ref')
        out, F = rc.retarget(c['frames'], c['track_to_bone'], S, D, rot=ctx.rot, additive=add, plant_feet=ctx.plant and not add, plant_mode=ctx.plant_mode, seat_ref=sr,
                             rest_bones=ctx.rest_bones, seat_lock=lock, seat_floor=fl, hand=(ctx.hand_refs.get(os.path.basename(inp)) if not add else None))
        c['out'] = out; xml = hkwrite.replace_animation(xml, c['anim_id'], out)
        results.append(dict(frames=len(out), tracks=out.shape[1], additive=add, k_h=round(F['k_h'], 4), rest_tracks=F.get('rest_tracks', 0), seat_lock=lock))
    xml = hkwrite.set_skeleton_name(xml, src, dst)
    xin = os.path.join(ctx.work, tag + '_rt.xml'); hko = os.path.join(ctx.work, tag + '_rt.hkx')
    open(xin, 'w', encoding='ascii').write(xml)
    run_aa(ctx.aa, ['5', xin, hko], hko)
    # verify: decode the new tagfile and compare
    chk = os.path.join(ctx.work, tag + '_chk.xml'); run_aa(ctx.aa, ['4', 'x', hko, chk], chk)
    _, back = hkxml.load_container(chk)
    for c, b in zip(clips, back):
        err = float(np.abs(b['transforms'] - c['out']).max())
        if err > 1e-4: raise RuntimeError('re-encode mismatch %.2e' % err)
    if ctx.compress:   # Havok predictive compression via animassist mode 9 (file ~20x smaller; in-game support per MultiAssist docs)
        S_hk = os.path.join(ctx.work, 'skl_%s.hkx' % dst); px = os.path.join(ctx.work, tag + '_pred.xml'); ph = os.path.join(ctx.work, tag + '_pred.hkx')
        run_aa(ctx.aa, ['9', S_hk, hko, px], px)
        if 'hkaPredictiveCompressedAnimation' not in open(px, encoding='ascii', errors='replace').read(): raise RuntimeError('mode 9 did not compress')
        run_aa(ctx.aa, ['5', px, ph], ph); hko = ph
        results.append(dict(compressed='predictive'))
    newhk = open(hko, 'rb').read()
    d = P.data
    head = bytearray(d[:P.havok_off]); tl = bytes(d[P.tl_off:])
    struct.pack_into('<H', head, 0x0A, int(dst[1:]))                     # model id -> destination race
    struct.pack_into('<I', head, 0x16, P.havok_off + len(newhk))         # timeline offset
    pad = (-(P.havok_off + len(newhk))) % 4                               # keep timeline 4-aligned like the game files
    if pad:
        newhk += b'\0' * pad; struct.pack_into('<I', head, 0x16, P.havok_off + len(newhk))
    data = bytes(head) + newhk + tl
    sm = ctx.slot_map.get(os.path.basename(inp))
    if sm:                                                                # cross-slot: clip names (info table + timeline) -> destination slot
        mp = sm['names'] if 'names' in sm else {a['name']: papslot.slot_name(a['name'], sm['kind'], sm['n']) for a in P.anims}
        data = papslot.rename_clips(data, mp); P = paplib.Pap(data)
    Q = paplib.Pap(data)                                                  # re-parse
    assert [a['name'] for a in Q.anims] == [a['name'] for a in P.anims] and len(Q.tmlb) == len(P.tmlb)
    os.makedirs(os.path.dirname(os.path.abspath(outp)), exist_ok=True)
    open(outp, 'wb').write(data)
    return dict(file=os.path.basename(inp), out=outp, bytes=len(data), clips=results), clips

def pose_gap(fa, fb):
    """(max translation gap in m, max rotation gap in degrees) between two poses; q and -q are the same rotation."""
    dt = float(np.abs(fa[:, 0:3] - fb[:, 0:3]).max())
    qa, qb = fa[:, 3:7], fb[:, 3:7]
    sgn = np.where(np.sum(qa * qb, -1, keepdims=True) < 0, -1.0, 1.0)
    chord = np.linalg.norm(qa - sgn * qb, axis=-1)                       # stable for tiny angles
    return dt, float(np.degrees(4 * np.arcsin(np.clip(chord / 2, 0, 1))).max())

def seams(frames_by_part):
    """Gaps at chain joins: start[-1] vs loop[0], loop[-1] vs end[0], loop[-1] vs loop[0] (wrap)."""
    r = {}
    for a, b in (('start', 'loop'), ('loop', 'end'), ('loop', 'loop')):
        if a in frames_by_part and b in frames_by_part:
            fa, fb = frames_by_part[a], frames_by_part[b]
            if fa.shape[1] == fb.shape[1]: r['%s->%s' % (a, b)] = pose_gap(fa[-1], fb[0])
    return r

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', required=True); ap.add_argument('--dst', required=True)
    ap.add_argument('--batch', action='store_true'); ap.add_argument('inp'); ap.add_argument('out')
    ap.add_argument('--rot', default='copy', choices=('copy', 'delta')); ap.add_argument('--no-plant', action='store_true'); ap.add_argument('--plant-mode', default='full', choices=('full', 'contact', 'seat'), help='contact = fade the plant out while source feet are off the surface (bed/sleep clips)')
    ap.add_argument('--seat-refs', default='', help='JSON {file.pap: [x,y,z]} native seated pelvis of the destination (seat mode)')
    ap.add_argument('--slot-map', default='', help='JSON {in.pap: {"kind": "pose|s_pose|j_pose", "n": 2} or {"names": {old: new}}}: emit the file under another slot name (cross-slot)')
    ap.add_argument('--rest-bones', default='', help='comma list of bones held at the destination rest pose (e.g. j_mune_l,j_mune_r for male -> female)')
    ap.add_argument('--hand-refs', default='', help='JSON {file.pap: {"rho": x}}: files that get the hand-contact fix (hand_fix.py)')
    ap.add_argument('--compress', action='store_true', help='Havok predictive compression (smaller; not yet verified in game)')
    ap.add_argument('--game', required=True, help='Folder of extracted game files containing chara/human/<race>/skeleton/...')
    ap.add_argument('--animassist', required=True, help='Path to animassist.exe or another Havok 2014 XML converter with the same CLI')
    ap.add_argument('--work', default=os.path.join(os.getcwd(), 'retarget-work'), help='Scratch folder for Havok XML and tagfiles')
    a = ap.parse_args()
    if not os.path.isfile(a.animassist):
        raise SystemExit('animassist converter not found: ' + a.animassist)
    if not os.path.isdir(a.game):
        raise SystemExit('game folder not found: ' + a.game)
    ctx = Ctx(a)
    jobs = [(a.inp, a.out)] if not a.batch else [(os.path.join(a.inp, f), os.path.join(a.out, f)) for f in sorted(os.listdir(a.inp)) if f.endswith('.pap')]
    report, chains = [], {}
    for inp, outp in jobs:
        tag = '%s_%s_%s' % (a.src, a.dst, os.path.basename(inp)[:-4])
        try:
            r, clips = convert(ctx, a.src, a.dst, inp, outp, tag)
        except Exception as e:
            print('FAIL', os.path.basename(inp), e); report.append(dict(file=os.path.basename(inp), error=str(e))); continue
        print('OK  ', r['file'], '->', r['out'], r['bytes'], 'bytes', r['clips'])
        report.append(r)
        m = re.match(r'(.+)_(start|loop|end)\.pap$', os.path.basename(inp)) or re.match(r'(bed_liedown)_(start|loop|end)\.pap$', os.path.basename(inp))
        if m:
            ch = chains.setdefault(m.group(1), {'src': {}, 'out': {}})
            ch['src'][m.group(2)] = clips[0]['frames']; ch['out'][m.group(2)] = clips[0]['out']
    for name, ch in chains.items():
        s, o = seams(ch['src']), seams(ch['out'])
        if s: print('SEAM', name, ' '.join('%s src=%.4fm/%.2fdeg out=%.4fm/%.2fdeg' % (k, s[k][0], s[k][1], o[k][0], o[k][1]) for k in s))
        for r in report:
            if r.get('file', '').startswith(name + '_'): r['seams'] = dict(source=s, converted=o)
    if a.batch:
        json.dump(report, open(os.path.join(a.out, 'retarget-report.json'), 'w'), indent=1)

if __name__ == '__main__':
    main()
