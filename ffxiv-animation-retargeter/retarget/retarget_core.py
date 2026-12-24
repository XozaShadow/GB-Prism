"""Pointwise skeleton retarget for FFXIV human animations (same bone hierarchy, different proportions).

For every frame independently (so clips that met at a seam still meet after conversion):
  rotation    : copied (same joint angles)            [--rot delta: q_dst_ref * q_src_ref^-1 * q]
  translation : t_out = t_dst_ref + (t - t_src_ref) * k_bone
                k_bone = |t_dst_ref| / |t_src_ref| (bone length ratio), or the height ratio for
                zero-length bones; root/hips (n_hara, j_kosi) use the hip-height ratio
  scale       : s_out = s * s_dst_ref / s_src_ref
  additive clips (blendHint ADDITIVE): rotation copied, translation scaled by k only.
Optional foot planting (default on in retarget.py): per-frame vertical shift of n_hara so
the lowest ankle/toe lands at the destination skeleton's own rest-pose foot height, plus the
source animation's lift off *its* rest foot height (in metres, not scaled by the hip ratio).
The old hip-ratio plant floated Lala->Roe pose 1 by ~2 cm; this matches the destination's
natural ground clearance instead. Still pointwise, so chain seams are preserved.
Composition is exact: retarget(A->Hub->B) == retarget(A->B) (k factors multiply, ref terms cancel)."""
import numpy as np
import skel

HIP_BONES = ('n_hara', 'j_kosi')
FEET = ('j_asi_d_l', 'j_asi_d_r', 'j_asi_e_l', 'j_asi_e_r')

def _world_y(sk, name):
    W = skel.fk(sk['parents'], sk['ref'][None])[0]; return W[sk['bones'].index(name)][1]

def factors(src, dst, track_to_bone):
    """Per-track scale factors, shared by every clip of a src->dst pair."""
    k_h = _world_y(dst, 'j_kao') / _world_y(src, 'j_kao')
    k_hip = _world_y(dst, 'j_kosi') / _world_y(src, 'j_kosi')
    ks, srcref, dstref = [], [], []
    missing = []
    for b in track_to_bone:
        name = src['bones'][b]
        if name not in dst['bones']:             # e.g. tail bones on a tail-less skeleton: leave the track untouched
            missing.append(name); ks.append(1.0); srcref.append(src['ref'][b]); dstref.append(src['ref'][b]); continue
        db = dst['bones'].index(name)
        if db != b: raise ValueError('bone %s has index %d in src but %d in dst; binding remap not implemented' % (name, b, db))
        sr, dr = src['ref'][b], dst['ref'][db]
        ls, ld = np.linalg.norm(sr[0:3]), np.linalg.norm(dr[0:3])
        k = k_hip if name in HIP_BONES else (ld / ls if ls > 1e-5 else k_h)
        ks.append(k); srcref.append(sr); dstref.append(dr)
    return dict(k=np.array(ks), src=np.array(srcref), dst=np.array(dstref), k_h=k_h, k_hip=k_hip, missing=missing)

def retarget(frames, track_to_bone, src, dst, rot='copy', additive=False, plant_feet=False, plant_mode='full', seat_ref=None, rest_bones=(), seat_lock=False, seat_floor=None, hand=None):
    F = factors(src, dst, track_to_bone); k = F['k'][None, :, None]
    out = frames.copy()
    rest_t = [t for t, b in enumerate(track_to_bone) if b < len(src['bones']) and src['bones'][b] in rest_bones and src['bones'][b] in dst['bones']]
    if additive:
        out[..., 0:3] = frames[..., 0:3] * k
        for t in rest_t: out[:, t, 0:3] = 0.0; out[:, t, 3:7] = (0.0, 0.0, 0.0, 1.0); out[:, t, 7:10] = 1.0   # additive identity
        return out, F
    out[..., 0:3] = F['dst'][None, :, 0:3] + (frames[..., 0:3] - F['src'][None, :, 0:3]) * k
    if rot == 'delta':
        out[..., 3:7] = skel.qmul(skel.qmul(F['dst'][None, :, 3:7], skel.qinv(F['src'][None, :, 3:7])), frames[..., 3:7])
    sr = np.where(np.abs(F['src'][:, 7:10]) > 1e-6, F['src'][:, 7:10], 1.0)
    out[..., 7:10] = frames[..., 7:10] * (F['dst'][:, 7:10] / sr)[None]
    for t in rest_t:   # gender-specific bones (e.g. j_mune_l/r): Hrothgar M / Roegadyn M clips scale them to 0 and move them 1-1.8 m; hold the destination's own rest pose
        out[:, t, :] = dst['ref'][dst['bones'].index(src['bones'][track_to_bone[t]])][None]
    F['rest_tracks'] = len(rest_t)
    if hand is not None:   # v1.1c: palms-together motion (clap, pray, applaud): keep the destination palms meeting instead of crossing (hand_fix.py)
        import hand_fix
        out, F['hand'] = hand_fix.hand_fix(out, frames, track_to_bone, src, dst, rho=hand.get('rho'))
    if plant_feet:
        out, plant = plant_to_destination_ground(out, frames, track_to_bone, src, dst, plant_mode, seat_ref, seat_lock, seat_floor)
        F['plant'] = plant
    return out, F

def rest_lowest_foot_y(sk, names=FEET):
    """World Y of the lowest ankle or toe in the skeleton rest pose (the race's ground clearance)."""
    W = skel.fk(sk['parents'], sk['ref'][None])[0]
    return float(min(W[sk['bones'].index(n), 1] for n in names if n in sk['bones']))

SEAT_STAND, SEAT_SEATED = 25.0, 60.0   # source thigh pitch from vertical (deg): standing below, fully seated above
BED_FLOOR = 0.015   # m; lowest joint centre height seen in native bed clips is 0.015
BODY_CONTACT = ('j_kosi', 'j_sebo_a', 'j_sebo_b', 'j_sebo_c', 'j_kubi', 'j_kao', 'j_sako_l', 'j_sako_r', 'j_ude_a_l', 'j_ude_a_r',
                'j_ude_b_l', 'j_ude_b_r', 'j_te_l', 'j_te_r', 'j_asi_a_l', 'j_asi_a_r', 'j_asi_b_l', 'j_asi_b_r')
CONTACT_FULL, CONTACT_NONE = 0.02, 0.10   # source foot lift (m): plant fully below, not at all above (liedown mode)

def seat_weight(sp, sk):
    """Per-frame 'seated' weight 0..1 from the thigh pitch (race independent; a Lalafell's seated pelvis is higher than its standing one)."""
    ang = np.zeros(len(sp))
    for a_, b_ in (('j_asi_a_l', 'j_asi_b_l'), ('j_asi_a_r', 'j_asi_b_r')):
        if a_ in sk['bones'] and b_ in sk['bones']:
            v = sp[:, sk['bones'].index(b_)] - sp[:, sk['bones'].index(a_)]
            ang = np.maximum(ang, np.degrees(np.arccos(np.clip(-v[:, 1] / (np.linalg.norm(v, axis=1) + 1e-9), -1, 1))))
    w = np.clip((ang - SEAT_STAND) / (SEAT_SEATED - SEAT_STAND), 0.0, 1.0)
    return w * w * (3 - 2 * w)

def seated_pelvis(frames, track_to_bone, sk):
    """Median world pelvis position over the seated frames of a clip (None if never seated)."""
    P = pose_world(frames, track_to_bone, sk); w = seat_weight(P, sk)
    return np.median(P[w > 0.5, sk['bones'].index('j_kosi'), :], axis=0) if (w > 0.5).any() else None

FLOOR_LOW_BED = ('j_kosi', 'j_sebo_a', 'j_sebo_b', 'j_sebo_c', 'j_kubi', 'j_kao', 'j_sako_l', 'j_sako_r', 'j_ude_a_l', 'j_ude_a_r', 'j_asi_a_l', 'j_asi_a_r', 'j_asi_b_l', 'j_asi_b_r')
FLOOR_LOW = FLOOR_LOW_BED + ('j_asi_c_l', 'j_asi_c_r', 'j_asi_d_l', 'j_asi_d_r', 'j_asi_e_l', 'j_asi_e_r')
FLOOR_BED_EXT = FLOOR_LOW + ('j_ude_b_l', 'j_ude_b_r', 'j_te_l', 'j_te_r')   # v1.1c: Lalafell bed clips - hands, forearms, shins and feet must not sink into the mattress either

def plant_to_destination_ground(out, src_frames, track_to_bone, src, dst, mode='full', seat_ref=None, seat_lock=False, seat_floor=None):
    """Shift n_hara so the lowest foot matches dst rest clearance + the source's own foot lift."""
    src_rest = rest_lowest_foot_y(src)
    dst_rest = rest_lowest_foot_y(dst)
    sp = pose_world(src_frames, track_to_bone, src)
    dp = pose_world(out, track_to_bone, dst)
    fi_s = [src['bones'].index(n) for n in FEET if n in src['bones']]
    fi_d = [dst['bones'].index(n) for n in FEET if n in dst['bones']]
    lift = sp[:, fi_s, 1].min(1) - src_rest
    want = dst_rest + lift
    have = dp[:, fi_d, 1].min(1)
    hara = [i for i, b in enumerate(track_to_bone) if src['bones'][b] == 'n_hara']
    if not hara:
        return out, dict(applied=False)
    out = out.copy()
    shift = want - have
    if mode == 'contact':
        # lying/kneeling clips: the feet are often held far off the bed while the body is low. Forcing them to
        # dst_rest+lift (metres, unscaled) then drags the whole body under the bed (-0.5 m seen Lala->Miqo bed start).
        # Plant only while the source feet are (nearly) on the surface; fade out smoothly as they leave it.
        w = np.clip((CONTACT_NONE - lift) / (CONTACT_NONE - CONTACT_FULL), 0.0, 1.0)
        shift = shift * (w * w * (3 - 2 * w))
    out[:, hara[0], 1] += shift
    if mode == 'seat':
        # chair clips: the game's seat is at a fixed world height, so the seated pelvis must NOT follow the hip-ratio scale.
        # Keep the source clip's own pelvis motion but put its seated level where the destination's native clip seats it (seat_ref = offset in metres from the destination's own native
        # file for the same slot; one offset per start/loop/end chain so seams stay closed). Without a ref, keep the source's absolute pelvis position.
        # w = 1 while the source thigh is seated (pitch), 0 standing (smooth, per frame => chain seams survive; standing parts of
        # transitions keep the normal scaled + foot-planted motion).
        ks = src['bones'].index('j_kosi'); kd = dst['bones'].index('j_kosi')
        w = np.ones(len(sp)) if seat_lock else seat_weight(sp, src)   # lock: seated for the whole clip (loops / pose-change starts never foot-plant; a dangling Lalafell foot dragged the body down)
        tgt = sp[:, ks, :].copy()
        if seat_ref is not None and (w > 0.5).any():
            tgt = tgt + w[:, None] * np.asarray(seat_ref)[None]   # seat_ref = (destination native seated pelvis - source seated pelvis), metres
        dp2 = pose_world(out, track_to_bone, dst)
        out[:, hara[0], 0:3] += w[:, None] * (tgt - dp2[:, kd, :])
        if seat_floor is not None:
            # no joint under the floor / bed: per-frame lift (never lower). Same pose -> same lift, so chain seams stay closed.
            # Fixes Lalafell -> Miqo'te transitions (longer legs at the Lalafell's low pelvis went up to 0.40 m under the floor).
            y0, which = seat_floor[0], seat_floor[1]; cap = seat_floor[2] if len(seat_floor) > 2 else None
            dp3 = pose_world(out, track_to_bone, dst); fi = [dst['bones'].index(n) for n in (FLOOR_LOW_BED if which == 'bed' else FLOOR_BED_EXT if which == 'bed_ext' else FLOOR_LOW) if n in dst['bones']]
            lift = np.maximum(0.0, y0 - dp3[:, fi, 1].min(1))
            if which == 'bed_ext':   # torso set as before (full lift) + hands / forearms / shins / feet: extra lift capped at cap metres (keeps the torso hover small)
                fb = [dst['bones'].index(n) for n in FLOOR_LOW_BED if n in dst['bones']]; lb = np.maximum(0.0, y0 - dp3[:, fb, 1].min(1))
                lift = lb + np.minimum(np.maximum(lift - lb, 0.0), cap if cap is not None else 0.01)
            out[:, hara[0], 1] += lift
    if mode == 'contact':
        # surface floor: bigger/longer limbs than the source (e.g. Lala -> Roe, arms flat on the bed) can push hands/torso
        # below the bed after scaling. Lift (never lower) the body just enough that none of them goes under BED_FLOOR.
        dp2 = pose_world(out, track_to_bone, dst)
        fi = [dst['bones'].index(n) for n in BODY_CONTACT if n in dst['bones']]
        out[:, hara[0], 1] += np.maximum(0.0, BED_FLOOR - dp2[:, fi, 1].min(1))
    return out, dict(applied=True, src_rest=src_rest, dst_rest=dst_rest,
                     lift_min=float(lift.min()), lift_max=float(lift.max()),
                     err_before=float((have - want).mean()),
                     err_after=0.0)  # exact in this frame-wise shift

def pose_world(frames, track_to_bone, sk):
    """Full local pose (ref for untracked bones) -> world positions [F, nbones, 3]."""
    nb = len(sk['bones']); loc = np.repeat(sk['ref'][None], len(frames), 0)
    for t, b in enumerate(track_to_bone):
        if b < nb: loc[:, b] = frames[:, t]
    return skel.fk(sk['parents'], loc)
