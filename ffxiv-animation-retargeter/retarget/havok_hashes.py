#!/usr/bin/env python3
"""Hash the Havok blob of every .pap under one or more roots.

  python havok_hashes.py --out hashes.tsv label=ROOT [label=ROOT ...]

Each ROOT may be a game extract that contains chara/human, or a folder of .pap
files. The TSV columns are root, race, sub, name, sha1.
"""
import argparse
import csv
import hashlib
import os
import struct
import sys


def pap_rows(label, root):
    human = os.path.join(root, 'chara', 'human')
    walk_root = human if os.path.isdir(human) else root
    rows = []
    for dp, _, fns in os.walk(walk_root):
        for name in fns:
            if not name.endswith('.pap'):
                continue
            path = os.path.join(dp, name)
            data = open(path, 'rb').read()
            if data[:4] != b'pap ' or len(data) < 0x1A:
                continue
            havok_off, timeline_off = struct.unpack_from('<II', data, 0x12)
            rel = os.path.relpath(dp, walk_root).split(os.sep)
            race = rel[0] if rel and rel[0] != '.' else ''
            sub = rel[-1] if rel and rel[0] != '.' else ''
            rows.append([label, race, sub, name, hashlib.sha1(data[havok_off:timeline_off]).hexdigest()])
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', required=True, help='Output TSV path')
    ap.add_argument('roots', nargs='+', help='label=path pairs')
    a = ap.parse_args(argv)
    if os.path.exists(a.out):
        raise SystemExit('refusing to overwrite ' + a.out)
    rows = []
    for arg in a.roots:
        if '=' not in arg:
            raise SystemExit('root must look like label=path: ' + arg)
        label, root = arg.split('=', 1)
        if not os.path.isdir(root):
            raise SystemExit('root folder not found: ' + root)
        rows.extend(pap_rows(label, root))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or '.', exist_ok=True)
    with open(a.out, 'w', newline='', encoding='utf-8') as fh:
        csv.writer(fh, delimiter='\t').writerows([['root', 'race', 'sub', 'name', 'sha1']] + rows)
    print(len(rows))
    return 0


if __name__ == '__main__':
    sys.exit(main())
