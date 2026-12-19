#!/usr/bin/env python3
"""Decode .pap Havok blobs to XML and record each binding's track map.

Analysis only (no conversion). For every unique Havok blob under --pap-dir,
run the Havok XML converter in mode 4 and record each binding's track-to-bone
list, blend hint, skeleton name, and frame count. XML is kept in <out>/xml.

  python decode_tracks.py --pap-dir PAP_DIR --out OUT_DIR --animassist ANIMASSIST

Never overwrites an existing tracks.tsv. Existing XML files are reused.
Work paths should stay short; some converters fail above ~127 characters.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor


def parse_xml(xml_path):
    text = open(xml_path, encoding='ascii', errors='replace').read()
    bindings = []
    for match in re.finditer(r'<hkobject name="#\d+" class="hkaAnimationBinding"[^>]*>(.*?)\n\t\t</hkobject>', text, re.S):
        body = match.group(1)
        tracks = re.search(r'<hkparam name="transformTrackToBoneIndices"[^>]*>(.*?)</hkparam>', body, re.S)
        skel = re.search(r'<hkparam name="originalSkeletonName">([^<]*)<', body)
        blend = re.search(r'<hkparam name="blendHint">([^<]*)<', body)
        bindings.append(dict(
            tracks=[int(x) for x in re.findall(r'-?\d+', tracks.group(1))] if tracks else [],
            skel=skel.group(1) if skel else '',
            blend=blend.group(1) if blend else '',
        ))
    frames = re.search(r'<hkparam name="numFrames">(\d+)<', text)
    return bindings, int(frames.group(1)) if frames else 0


def collect_jobs(pap_dir):
    seen = {}
    jobs = []
    for dp, _, fns in os.walk(pap_dir):
        for name in sorted(fns):
            if not name.endswith('.pap'):
                continue
            path = os.path.join(dp, name)
            data = open(path, 'rb').read()
            if data[:4] != b'pap ' or len(data) < 0x1A:
                continue
            havok_off, timeline_off = struct.unpack_from('<II', data, 0x12)
            blob = data[havok_off:timeline_off]
            sha = hashlib.sha1(blob).hexdigest()
            if sha in seen:
                continue
            rel = os.path.relpath(path, pap_dir)
            parts = rel.split(os.sep)
            race = parts[0] if len(parts) > 1 else ''
            sub = parts[-2] if len(parts) > 2 else ''
            seen[sha] = len(jobs)
            jobs.append((len(jobs), sha, race, sub, name, path, blob))
    return jobs


def run_one(job, out_dir, animassist):
    n, sha, race, sub, name, path, blob = job
    xml = os.path.join(out_dir, 'xml', '%d.xml' % n)
    hkx = os.path.join(out_dir, 'hkx', '%d.hkx' % n)
    if not (os.path.exists(xml) and os.path.getsize(xml) > 0):
        if not os.path.exists(hkx):
            open(hkx, 'wb').write(blob)
        subprocess.run([animassist, '4', 'x', hkx, xml], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    if not os.path.exists(xml) or os.path.getsize(xml) == 0:
        return (n, sha, race, sub, name, 'ERR', 0, '[]')
    bindings, frames = parse_xml(xml)
    return (n, sha, race, sub, name, 'ok', frames, json.dumps(bindings))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pap-dir', required=True, help='Folder of .pap files to inspect')
    ap.add_argument('--out', required=True, help='Output folder for XML, HKX, and tracks.tsv')
    ap.add_argument('--animassist', required=True, help='Path to animassist.exe or a compatible Havok XML converter')
    ap.add_argument('--workers', type=int, default=4, help='Parallel converter jobs')
    a = ap.parse_args(argv)
    tsv = os.path.join(a.out, 'tracks.tsv')
    if os.path.exists(tsv):
        raise SystemExit('refusing to overwrite ' + tsv)
    if not os.path.isdir(a.pap_dir):
        raise SystemExit('pap folder not found: ' + a.pap_dir)
    if not os.path.isfile(a.animassist):
        raise SystemExit('animassist converter not found: ' + a.animassist)
    os.makedirs(os.path.join(a.out, 'xml'), exist_ok=True)
    os.makedirs(os.path.join(a.out, 'hkx'), exist_ok=True)
    jobs = collect_jobs(a.pap_dir)
    print('unique blobs', len(jobs), flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(max(1, a.workers)) as pool:
        results = list(pool.map(lambda job: run_one(job, a.out, a.animassist), jobs))
    with open(tsv, 'w', newline='', encoding='utf-8') as fh:
        writer = csv.writer(fh, delimiter='\t')
        writer.writerow(['n', 'sha1', 'race', 'sub', 'name', 'status', 'numFrames', 'bindings'])
        writer.writerows(results)
    print('done', len(results), 'errors', sum(row[5] != 'ok' for row in results), 'seconds', round(time.time() - t0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
