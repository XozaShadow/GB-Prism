"""Decode hkaSplineCompressedAnimation (Havok 2014) to per-frame local transforms.

This module is a Python/numpy port of the algorithm in PredatorCZ/HavokLib
(`hka_spline_decompressor.cpp`), which is licensed under the GNU General Public
License version 3. See ../LICENSE and ../README.md for the attribution and
license notice that apply to this file.

Output: array [numFrames, numTracks, 10] = tx ty tz, qx qy qz qw, sx sy sz.
"""
import struct, math
import numpy as np

STT_DYNAMIC, STT_STATIC, STT_IDENTITY = 0, 1, 2

def _sub(flags, axis):  # pos/scale flags byte: bits0-3 static xyzw, bits4-7 spline xyzw
    if flags & (1 << axis): return STT_STATIC
    if flags & (1 << (axis + 4)): return STT_DYNAMIC
    return STT_IDENTITY

def _rot_type(r):
    return STT_DYNAMIC if r & 0xF0 else (STT_STATIC if r & 0x0F else STT_IDENTITY)

def _pad(p, a=4):
    r = p & (a - 1); return p if not r else p + a - r

def _finish(v, shift, wneg):
    x, y, z = v
    w = math.sqrt(max(0.0, 1.0 - x * x - y * y - z * z))
    if wneg: w = -w
    if shift == 0: return (w, x, y, z)
    if shift == 1: return (x, w, y, z)
    if shift == 2: return (x, y, w, z)
    return (x, y, z, w)

def read_quat(qt, d, p):
    if qt == 2:   # 32-bit
        c = struct.unpack_from('<I', d, p)[0]
        R = ((c >> 18) & 1023) / 1023.0; R = 1.0 - R * R
        pt = float(c & 0x3FFFF); phi = math.floor(math.sqrt(pt)); theta = 0.0
        if phi > 0: theta = (math.pi / 4) * (pt - phi * phi) / phi; phi = (math.pi / 2 / 511.0) * phi
        mag = math.sqrt(max(0.0, 1.0 - R * R))
        v = [math.sin(phi) * math.cos(theta) * mag, math.sin(phi) * math.sin(theta) * mag, math.cos(phi) * mag, R]
        for i, m in enumerate((0x10000000, 0x20000000, 0x40000000, 0x80000000)):
            if c & m: v[i] = -v[i]
        return tuple(v), p + 4
    if qt == 3:   # 40-bit
        c = int.from_bytes(d[p:p + 8].ljust(8, b'\0'), 'little') & ((1 << 40) - 1)
        f = 0.000345436
        v = [((c >> (12 * i)) & 0xFFF) - 2047 for i in range(3)]
        v = [x * f for x in v]
        return _finish(v, (c >> 36) & 3, (c >> 38) & 1), p + 5
    if qt == 4:   # 48-bit
        X, Y, Z = struct.unpack_from('<HHH', d, p)
        f = 0.000043161
        shift = ((Y >> 14) & 2) | ((X >> 15) & 1)
        v = [((t & 0x7FFF) - 16383) * f for t in (X, Y, Z)]
        return _finish(v, shift, Z >> 15), p + 6
    if qt == 7:
        return struct.unpack_from('<4f', d, p), p + 16
    raise ValueError('quant type %d unsupported' % qt)

def _knot_span(degree, u, n, knots):
    if u >= knots[n]: return n - 1
    low, high = degree, n; mid = (low + high) // 2
    while u < knots[mid] or u >= knots[mid + 1]:
        if u < knots[mid]: high = mid
        else: low = mid
        mid = (low + high) // 2
    return mid

def _point(span, degree, u, knots, cps):
    N = [1.0] + [0.0] * degree
    for i in range(1, degree + 1):
        for j in range(i - 1, -1, -1):
            den = knots[span + i - j] - knots[span - j]
            A = (u - knots[span - j]) / den if den else 0.0
            tmp = N[j] * A; N[j + 1] += N[j] - tmp; N[j] = tmp
    out = np.zeros(len(cps[0]))
    for i in range(degree + 1): out += np.asarray(cps[span - i]) * N[i]
    return out

class Curve:
    def __init__(self, knots, degree, cps): self.k, self.deg, self.cps = knots, degree, cps
    def __call__(self, u):
        if len(self.cps) == 1: return np.asarray(self.cps[0], float)
        s = _knot_span(self.deg, u, len(self.cps), self.k)
        return _point(s, self.deg, u, self.k, self.cps)

def _vec_track(d, p, flags, qt, default):
    dyn = any(_sub(flags, a) == STT_DYNAMIC for a in range(3))
    if not dyn:
        v = []
        for a in range(3):
            if _sub(flags, a) == STT_STATIC: v.append(struct.unpack_from('<f', d, p)[0]); p += 4
            else: v.append(default)
        return (lambda u, v=np.array(v): v), p
    n = struct.unpack_from('<H', d, p)[0]; deg = d[p + 2]; p += 3
    knots = list(d[p:p + n + deg + 2]); p += n + deg + 2; p = _pad(p)
    ext = [None] * 3; stat = [default] * 3
    for a in range(3):
        t = _sub(flags, a)
        if t == STT_DYNAMIC: ext[a] = struct.unpack_from('<ff', d, p); p += 8
        elif t == STT_STATIC: stat[a] = struct.unpack_from('<f', d, p)[0]; p += 4
    cps = []
    for _ in range(n + 1):
        cp = list(stat)
        for a in range(3):
            if ext[a] is None: continue
            if qt == 0: q = d[p] / 255.0; p += 1
            else: q = struct.unpack_from('<H', d, p)[0] / 65535.0; p += 2
            cp[a] = ext[a][0] + (ext[a][1] - ext[a][0]) * q
        cps.append(cp)
    p = _pad(p)
    return Curve(knots, deg, cps), p

def decode_block(d, base, ntracks, nfloat):
    masks = [d[base + 4 * i: base + 4 * i + 4] for i in range(ntracks)]
    p = _pad(base + 4 * ntracks + nfloat)
    tracks = []
    for m in masks:
        qtypes, posf, rotf, sclf = m
        pos, p = _vec_track(d, p, posf, qtypes & 3, 0.0)
        rq = ((qtypes >> 2) & 0xF) + 2
        if _rot_type(rotf) == STT_DYNAMIC:
            n = struct.unpack_from('<H', d, p)[0]; deg = d[p + 2]; p += 3
            knots = list(d[p:p + n + deg + 2]); p += n + deg + 2
            if rq in (4, 6): p = _pad(p, 2)
            elif rq in (2, 7): p = _pad(p)
            cps = []
            for _ in range(n + 1):
                q, p = read_quat(rq, d, p); cps.append(q)
            rot = Curve(knots, deg, cps)
        elif _rot_type(rotf) == STT_STATIC:
            q, p = read_quat(rq, d, p); rot = (lambda u, q=np.array(q): q)
        else:
            rot = (lambda u: np.array([0, 0, 0, 1.0]))
        p = _pad(p)
        scl, p = _vec_track(d, p, sclf, (qtypes >> 6) & 3, 1.0)
        tracks.append((pos, rot, scl))
    return tracks

def decode(anim):
    """anim: dict from hkxml.load_animation. Returns float64 [numFrames, numTracks, 10]."""
    d = anim['data']; nt = anim['numberOfTransformTracks']; nf = anim['numFrames']
    fpb = anim['maxFramesPerBlock']
    blocks = [decode_block(d, off, nt, anim['numberOfFloatTracks']) for off in anim['blockOffsets']]
    out = np.zeros((nf, nt, 10))
    for f in range(nf):
        b = min(f // (fpb - 1), len(blocks) - 1)
        u = float(f - b * (fpb - 1))
        for t, (pos, rot, scl) in enumerate(blocks[b]):
            q = np.asarray(rot(u), float); q = q / (np.linalg.norm(q) or 1.0)
            out[f, t, 0:3] = pos(u); out[f, t, 3:7] = q; out[f, t, 7:10] = scl(u)
    return out
