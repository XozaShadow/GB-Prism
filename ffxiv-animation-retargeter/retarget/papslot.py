#!/usr/bin/env python3
"""Emit a .pap under a different slot (clip name) and/or race: the fields that identify a clip/slot inside a .pap.
Measured on native Miqo'te F files (pose01 vs pose02 loop, s_pose01 vs s_pose02, c0801 vs c1401):
  1. info-table name (32-byte field in the 40-byte entry)             -> rewritten here
  2. timeline TMLB/C009 string (the clip name, NUL-terminated, tail of its TMLB; TMLB size field) -> rewritten here
  3. header model id (u16 @0x0A) and Havok skeleton name 'cNNNN_0:mdl:n_root' (same length)        -> set_race()
  4. havok/timeline offsets @0x12/@0x16 follow from the length of the info table / Havok blob (unchanged by a rename)
Nothing else in the Havok blob names the clip (no animation name, hash or CRC of the name was found).
Not rewritten: other timeline blocks (chair slots s_poseNN>=2 carry extra C118 events in their own native timeline).
  papslot.rename_clips(data, {old: new}) / set_race(data, 'c1401') / slot_name(name, 'pose', 2)"""
import argparse
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import paplib

def slot_name(name, kind_prefix, n):
    """cbem_pose01_2lp -> cbem_pose02_2lp  (kind_prefix: 'pose' | 's_pose' | 'j_pose' | 'l_pose')"""
    out, k = re.subn(r'(?<![a-z_])%s\d\d' % re.escape(kind_prefix) if False else r'((?:^|_)%s)\d\d' % re.escape(kind_prefix), r'\g<1>%02d' % n, name)
    if not k: raise ValueError('no %s slot in %s' % (kind_prefix, name))
    return out

def rename_clips(data, mapping):
    """Rename clips (info table + every timeline string). Any length: the string must be the tail of its TMLB block."""
    p = paplib.Pap(data); d = bytearray(data)
    if len(set(mapping.values())) != len(mapping): raise ValueError('duplicate new names')
    for a in p.anims:
        if a['name'] in mapping:
            if len(mapping[a['name']]) > 31: raise ValueError('name too long')
    # process timeline blocks back to front so offsets of earlier blocks stay valid
    todo = []
    for i, a in enumerate(p.anims):
        new = mapping.get(a['name'])
        if new is None: continue
        t = p.tmlb[i]; refs = [c for c in t['c009'] if c['text'] == a['name']]
        if not refs: raise ValueError('no C009 string for %s' % a['name'])
        todo.append((i, a, new, t, refs))
    for i, a, new, t, refs in sorted(todo, key=lambda x: -x[0]):
        for c in refs:
            s = c['str_off']; e = s + len(a['name']) + 1
            if len(new) == len(a['name']): d[s:e - 1] = new.encode()
            else:
                if e != t['off'] + t['size']: raise ValueError('variable-length rename: string of %s is not at its block tail' % a['name'])
                d[s:e] = new.encode() + b'\0'; struct.pack_into('<I', d, t['off'] + 4, t['size'] + len(new) - len(a['name']))
        o = a['name_off']; d[o:o + 32] = new.encode().ljust(32, b'\0')
    out = bytes(d); q = paplib.Pap(out)       # re-parse = validation
    assert [x['name'] for x in q.anims] == [mapping.get(x['name'], x['name']) for x in p.anims]
    for x, t in zip(q.anims, q.tmlb): assert [c['text'] for c in t['c009']] == [x['name']], (x['name'], t['c009'])
    return out

def set_race(data, race):
    """header model id + Havok skeleton name (same length, when present) -> race, e.g. 'c1401'"""
    p = paplib.Pap(data); d = bytearray(data); struct.pack_into('<H', d, 0x0A, int(race[1:]))
    hk = bytes(d[p.havok_off:p.tl_off]); n = 0
    for m in re.finditer(rb'c\d{4}(?=_0:mdl:n_root)', hk):
        d[p.havok_off + m.start():p.havok_off + m.end()] = race.encode(); n += 1
    # many native files carry no skeleton name in their Havok blob at all (e.g. emote amazed.pap); then only the model id is a race field
    q = paplib.Pap(bytes(d)); assert q.model_id == int(race[1:]); return bytes(d)

def clip_names(data): return [a['name'] for a in paplib.Pap(data).anims]
def skeleton_names(data):
    p = paplib.Pap(data); return sorted({m.decode() for m in re.findall(rb'c\d{4}_0:mdl:n_root', bytes(data[p.havok_off:p.tl_off]))})


def main(argv=None):
    ap = argparse.ArgumentParser(description='Rename .pap clip slots and/or rewrite the race model id.')
    ap.add_argument('inp', help='Source .pap')
    ap.add_argument('out', help='Destination .pap (refuses to overwrite)')
    ap.add_argument('--kind', default='', help='Slot kind prefix: pose, s_pose, j_pose, or l_pose')
    ap.add_argument('--n', type=int, default=0, help='Destination slot number used with --kind')
    ap.add_argument('--rename', action='append', default=[], metavar='OLD=NEW', help='Explicit clip rename; repeatable')
    ap.add_argument('--race', default='', help='Destination race id, e.g. c0801')
    a = ap.parse_args(argv)
    if os.path.exists(a.out):
        raise SystemExit('refusing to overwrite ' + a.out)
    data = open(a.inp, 'rb').read()
    mapping = {}
    if a.kind:
        if a.n <= 0:
            raise SystemExit('--n must be a positive slot number when --kind is set')
        for name in clip_names(data):
            mapping[name] = slot_name(name, a.kind, a.n)
    for item in a.rename:
        if '=' not in item:
            raise SystemExit('rename must look like OLD=NEW: ' + item)
        old, new = item.split('=', 1)
        mapping[old] = new
    if mapping:
        data = rename_clips(data, mapping)
    if a.race:
        data = set_race(data, a.race)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or '.', exist_ok=True)
    open(a.out, 'wb').write(data)
    print('wrote', a.out, 'clips', clip_names(data), 'skeletons', skeleton_names(data))


if __name__ == '__main__':
    main()
