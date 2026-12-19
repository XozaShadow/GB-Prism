#!/usr/bin/env python3
"""Hand-contact fix for retargeted clips (v1.1c): clap, pray, applaud and any other 'palms together' motion.

Rotations are copied between races, so when a wide-shouldered / long-armed source (Roegadyn M, Hrothgar M, ...) claps, the copied arms of a narrower
destination overshoot and the hands cross. For every frame where the SOURCE palms are close (palm distance / arm length under D1, fading out at D2) we
put the destination palms where the source palms were, in chest coordinates, scaled by the arm-length ratio (hands meeting on the chest centre line stay
on the centre line), force the left palm to stay on the left (lateral separation >= SEP_MIN, never crossing), and solve a two-bone arm IK
(j_ude_a, j_ude_b; elbow pole = the retargeted elbow) so the destination palms reach those points. Frames whose source palms are apart are untouched (weight 0 = bit-identical).
Palm point = middle of the segment j_te .. j_naka_a (wrist to middle-finger base)."""
import numpy as np
import skel
D1, D2 = 0.30, 0.55       # source palm distance / arm length: full fix below D1, none above D2 (weight fades between)
C1, C2 = 0.20, 0.45       # separation scale: rho (destination-native / source-native min palm distance, i.e. 'palms touching') below C1, arm-length ratio above C2
SEP_MIN = 0.004           # metres, destination left-minus-right palm separation along the shoulder axis (>= 0: never crossing)
SIDES = ('l', 'r')
def _fkq(parents, local):
    n = len(parents); sh = local.shape[:-2]
    wp = np.zeros(sh + (n, 3)); wq = np.zeros(sh + (n, 4)); ws = np.ones(sh + (n, 3))
    for i in range(n):
        p = parents[i]; t = local[..., i, 0:3]; q = local[..., i, 3:7]; s = local[..., i, 7:10]
        if p < 0: wp[..., i, :] = t; wq[..., i, :] = q; ws[..., i, :] = s
        else:
            wp[..., i, :] = wp[..., p, :] + skel.qrot(wq[..., p, :], t * ws[..., p, :])
            wq[..., i, :] = skel.qmul(wq[..., p, :], q); ws[..., i, :] = ws[..., p, :] * s
    return wp, wq, ws
def _local(frames, tb, sk):
    nb = len(sk['bones']); loc = np.repeat(sk['ref'][None], len(frames), 0)
    for t, b in enumerate(tb):
        if b < nb: loc[:, b] = frames[:, t]
    return loc
def _smooth(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def _fromto(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); c = np.cross(a, b); d = float(np.dot(a, b))
    if d < -0.999999:
        ax = np.cross(a, [1, 0, 0]); ax = ax if np.linalg.norm(ax) > 1e-6 else np.cross(a, [0, 1, 0]); ax /= np.linalg.norm(ax); return np.array([*ax, 0.0])
    q = np.array([*c, 1 + d]); return q / np.linalg.norm(q)
def _ids(sk):
    B = sk['bones'].index; ids = {}
    for s in SIDES:
        ids[s] = dict(a=B('j_ude_a_' + s), b=B('j_ude_b_' + s), h=B('j_te_' + s), n=B('j_naka_a_' + s))
    ids['sebo'] = B('j_sebo_c'); return ids
def _arm_len(sk, i):
    W = _fkq(sk['parents'], sk['ref'][None])[0][0]
    return float(np.linalg.norm(W[i['a']] - W[i['b']]) + np.linalg.norm(W[i['b']] - W[i['h']]) + 0.5 * np.linalg.norm(W[i['h']] - W[i['n']]))
def palms(wp, i): return {s: 0.5 * (wp[..., i[s]['h'], :] + wp[..., i[s]['n'], :]) for s in SIDES}
def measure(frames, tb, sk):
    """(min palm distance, min signed lateral separation left-minus-right along the shoulder axis) of a clip on skeleton sk, plus per-frame arrays."""
    i = _ids(sk); wp, wq, ws = _fkq(sk['parents'], _local(frames, tb, sk)); P = palms(wp, i)
    lat = wp[:, i['l']['a']] - wp[:, i['r']['a']]; lat /= np.linalg.norm(lat, axis=1, keepdims=True)
    d = np.linalg.norm(P['l'] - P['r'], axis=1); sep = np.einsum('fi,fi->f', P['l'] - P['r'], lat)
    return float(d.min()), float(sep.min()), d, sep
def hand_fix(out, src_frames, tb, src, dst, rho=None, d1=D1, d2=D2, sep_min=SEP_MIN):
    """out = retargeted frames (dst skeleton). Returns (new frames, info)."""
    isr, ids = _ids(src), _ids(dst)
    for s in SIDES:
        for k in 'ab':
            if ids[s][k] not in set(tb): return out, dict(active=0)       # arm bones not animated: nothing to do
    ls = _local(src_frames, tb, src); wps, wqs, wss = _fkq(src['parents'], ls); Ps = palms(wps, isr)
    arm_s, arm_d = _arm_len(src, isr['l']), _arm_len(dst, ids['l']); r = arm_d / arm_s
    dn = np.linalg.norm(Ps['l'] - Ps['r'], axis=1) / arm_s
    dmin = float(dn.min()); d1, d2 = dmin + 0.13, dmin + 0.38; c1 = dmin * 1.25 + 0.03; c2 = c1 + 0.25   # thresholds relative to this clip's own 'palms touching' distance (clap 0.17, pray 0.4 arm lengths)
    w = 1.0 - _smooth((dn - d1) / (d2 - d1))
    if rho is None: rho = float(np.linalg.norm(dst['ref'][ids['l']['h'], 0:3]) / np.linalg.norm(src['ref'][isr['l']['h'], 0:3]))   # fallback: wrist-to-palm bone ratio
    lam = rho + (r - rho) * _smooth((dn - c1) / (c2 - c1))      # separation scale per frame
    # second trigger: palms far apart in the source but the narrower destination's copied arms cross (arm across the chest, 'think' / hand-on-elbow poses)
    ld0 = _local(out, tb, dst); wpd0, wqd0, _ = _fkq(dst['parents'], ld0); Pd0 = palms(wpd0, ids)
    lat0 = skel.qrot(skel.qinv(wqd0[0, ids['sebo']]), wpd0[0, ids['l']['a']] - wpd0[0, ids['r']['a']]); ax0 = int(np.argmax(np.abs(lat0))); sg0 = np.sign(lat0[ax0])
    ss = sg0 * skel.qrot(skel.qinv(wqs[:, isr['sebo']]), Ps['l'] - Ps['r'])[:, ax0] / arm_s
    sd = sg0 * skel.qrot(skel.qinv(wqd0[:, ids['sebo']]), Pd0['l'] - Pd0['r'])[:, ax0] / arm_d
    wc = _smooth((ss - sd - 0.03) / 0.10) * (ss > -0.02)
    w = np.maximum(w, wc)
    act = np.where(w > 1e-4)[0]
    info = dict(active=int(len(act)), arm_ratio=round(r, 3))
    if not len(act): return out, info
    ld = _local(out, tb, dst); wpd, wqd, wsd = _fkq(dst['parents'], ld); Pd = palms(wpd, ids)
    def chest(wp, wq, i, f):
        C = 0.5 * (wp[f, i['l']['a']] + wp[f, i['r']['a']]); return C, wq[f, i['sebo']]
    out = out.copy(); trk = {b: t for t, b in enumerate(tb)}
    par = dst['parents']
    # lateral axis (index in chest-local coords, sign so left > right at rest)
    C0, q0 = chest(*_fkq(dst['parents'], dst['ref'][None])[:2], ids, 0) if False else (None, None)
    for f in act:
        Cs, qs = chest(wps, wqs, isr, f); Cd, qd = chest(wpd, wqd, ids, f)
        loc = {s: skel.qrot(skel.qinv(qs), Ps[s][f] - Cs) * r for s in SIDES}
        mid = 0.5 * (loc['l'] + loc['r']); vec = (loc['l'] - loc['r']) * (lam[f] / r); loc = {'l': mid + 0.5 * vec, 'r': mid - 0.5 * vec}
        # lateral axis in chest coords of the destination: from its own shoulders
        latd = skel.qrot(skel.qinv(qd), wpd[f, ids['l']['a']] - wpd[f, ids['r']['a']]); ax = int(np.argmax(np.abs(latd))); sg = np.sign(latd[ax])
        sep = sg * (loc['l'][ax] - loc['r'][ax]); sep_src = sg * (skel.qrot(skel.qinv(qs), Ps['l'][f] - Ps['r'][f]))[ax]
        if sep < sep_min and sep_src > -0.02 * arm_s:   # never cross - unless the SOURCE deliberately crosses its arms (arms folded on the chest, sleeping poses): keep that
            m = 0.5 * (loc['l'][ax] + loc['r'][ax]); loc['l'][ax] = m + sg * sep_min / 2; loc['r'][ax] = m - sg * sep_min / 2
        for s in SIDES:
            T = Cd + skel.qrot(qd, loc[s]); T = (1 - w[f]) * Pd[s][f] + w[f] * T
            _arm_ik(out, ld, wpd, wqd, wsd, ids[s], par, trk, f, T)
    return out, info
def _arm_ik(out, ld, wpd, wqd, wsd, i, par, trk, f, T, iters=4):
    a, b, h, n = i['a'], i['b'], i['h'], i['n']
    pa = par[a]; pp, pq, ps = wpd[f, pa], wqd[f, pa], wsd[f, pa]
    loc = {k: ld[f, k].copy() for k in (a, b, h, n)}
    def chain():
        pA = pp + skel.qrot(pq, loc[a][0:3] * ps); qA = skel.qmul(pq, loc[a][3:7]); sA = ps * loc[a][7:10]
        pB = pA + skel.qrot(qA, loc[b][0:3] * sA); qB = skel.qmul(qA, loc[b][3:7]); sB = sA * loc[b][7:10]
        pH = pB + skel.qrot(qB, loc[h][0:3] * sB); qH = skel.qmul(qB, loc[h][3:7]); sH = sB * loc[h][7:10]
        pN = pH + skel.qrot(qH, loc[n][0:3] * sH)
        return pA, qA, pB, qB, pH, pN
    for _ in range(iters):
        pA, qA, pB, qB, pH, pN = chain(); palm = 0.5 * (pH + pN); Tw = T - (palm - pH)
        l1, l2 = np.linalg.norm(pB - pA), np.linalg.norm(pH - pB); v = Tw - pA; dist = np.linalg.norm(v)
        if dist < 1e-6: break
        u = v / dist; dd = float(np.clip(dist, abs(l1 - l2) + 1e-4, l1 + l2 - 1e-4)); aa = (l1 * l1 - l2 * l2 + dd * dd) / (2 * dd); hh = np.sqrt(max(l1 * l1 - aa * aa, 0.0))
        pole = (pB - pA) - np.dot(pB - pA, u) * u
        pole = pole / np.linalg.norm(pole) if np.linalg.norm(pole) > 1e-6 else np.cross(u, [0, 0, 1.0])
        E2 = pA + aa * u + hh * pole
        q1 = _fromto(pB - pA, E2 - pA); W1 = E2 + skel.qrot(q1, pH - pB); Tt = pA + u * dd
        q2 = _fromto(W1 - E2, Tt - E2)
        qA2 = skel.qmul(q1, qA); qB2 = skel.qmul(q2, skel.qmul(q1, qB))
        la = skel.qmul(skel.qinv(pq), qA2); lb = skel.qmul(skel.qinv(qA2), qB2)
        if np.dot(la, loc[a][3:7]) < 0: la = -la
        if np.dot(lb, loc[b][3:7]) < 0: lb = -lb
        loc[a][3:7] = la / np.linalg.norm(la); loc[b][3:7] = lb / np.linalg.norm(lb)
    out[f, trk[a], 3:7] = loc[a][3:7]; out[f, trk[b], 3:7] = loc[b][3:7]


