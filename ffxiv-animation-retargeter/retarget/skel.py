"""Skeleton helpers: quaternion math, forward kinematics, bone lengths."""
import numpy as np

def qmul(a, b):
    ax, ay, az, aw = np.moveaxis(a, -1, 0); bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw*bx + ax*bw + ay*bz - az*by, aw*by - ax*bz + ay*bw + az*bx,
                     aw*bz + ax*by - ay*bx + az*bw, aw*bw - ax*bx - ay*by - az*bz], -1)
def qinv(q): return q * np.array([-1, -1, -1, 1.0])
def qrot(q, v):
    u = q[..., :3]; w = q[..., 3:4]
    t = 2 * np.cross(u, v); return v + w * t + np.cross(u, t)

def fk(parents, local):
    """local: [..., nbones, 10] (t, q, s). Returns world positions [..., nbones, 3] (scale applied to children)."""
    n = len(parents); sh = local.shape[:-2]
    wp = np.zeros(sh + (n, 3)); wq = np.zeros(sh + (n, 4)); ws = np.ones(sh + (n, 3))
    for i in range(n):
        p = parents[i]; t = local[..., i, 0:3]; q = local[..., i, 3:7]; s = local[..., i, 7:10]
        if p < 0: wp[..., i, :] = t; wq[..., i, :] = q; ws[..., i, :] = s
        else:
            wp[..., i, :] = wp[..., p, :] + qrot(wq[..., p, :], t * ws[..., p, :])
            wq[..., i, :] = qmul(wq[..., p, :], q); ws[..., i, :] = ws[..., p, :] * s
    return wp

KEY = {'head': 'j_kao', 'hips': 'j_kosi', 'neck': 'j_kubi', 'footL': 'j_asi_d_l', 'toeL': 'j_asi_e_l', 'handL': 'j_te_l',
       'kneeL': 'j_asi_c_l', 'elbowL': 'j_ude_b_l', 'shoulderL': 'j_ude_a_l', 'chest': 'j_sebo_c'}
