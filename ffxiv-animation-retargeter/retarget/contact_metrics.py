"""Contact metrics for chair / ground / bed clips (world pose on the skeleton the clip plays on).
chair:         per frame seat contact = lowest of the two hip joints and the two mid-thigh points (thigh underside proxy); median over seated
               frames (thigh pitch > 60 deg blend > 0.5; all frames if none).
ground:        per frame lowest body joint (torso, shoulders, upper arms, hips, thighs, knees, shins, feet, toes); median over seated frames.
bed:           same without shins/feet/toes (feet hang off the bed edge or point down; the native's lowest joint is a knee/shoulder); median over all frames.
xz:            median pelvis (j_kosi) x, z over the same frames.  floor: lowest body joint (n_root excluded) over the clip."""
import numpy as np
import retarget_core as rc
LOW_BED = ['j_kosi', 'j_sebo_a', 'j_sebo_b', 'j_sebo_c', 'j_kubi', 'j_kao', 'j_sako_l', 'j_sako_r', 'j_ude_a_l', 'j_ude_a_r', 'j_asi_a_l', 'j_asi_a_r', 'j_asi_b_l', 'j_asi_b_r']
LOW = LOW_BED + ['j_asi_c_l', 'j_asi_c_r', 'j_asi_d_l', 'j_asi_d_r', 'j_asi_e_l', 'j_asi_e_r']
BODY = [b for b in rc.BODY_CONTACT] + ['j_asi_c_l', 'j_asi_c_r', 'j_asi_d_l', 'j_asi_d_r', 'j_asi_e_l', 'j_asi_e_r']
def metric(P, sk, kind):
    B = sk['bones'].index
    w = rc.seat_weight(P, sk); m = (w > 0.5) if kind != 'bed' and (w > 0.5).any() else np.ones(len(P), bool)
    if kind in ('bed', 'ground'):
        fi_ = [B(n) for n in (LOW_BED if kind == 'bed' else LOW) if n in sk['bones']]
        y = P[:, fi_, 1].min(1)
    else:
        al, ar, bl, br = (P[:, B(n), :] for n in ('j_asi_a_l', 'j_asi_a_r', 'j_asi_b_l', 'j_asi_b_r'))
        y = np.min([al[:, 1], ar[:, 1], 0.5 * (al[:, 1] + bl[:, 1]), 0.5 * (ar[:, 1] + br[:, 1])], axis=0)
    k = B('j_kosi'); fi = [B(n) for n in BODY if n in sk['bones']]
    return dict(contact=float(np.median(y[m])), x=float(np.median(P[m, k, 0])), z=float(np.median(P[m, k, 2])), pelvis_y=float(np.median(P[m, k, 1])),
                floor=float(P[:, fi, 1].min()), seated_frames=int(m.sum()), frames=len(P), contact_series=y)


def main(argv=None):
    import argparse
    import json
    import os
    import sys

    here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [here, os.path.dirname(here)]
    import hkxml
    import spline

    ap = argparse.ArgumentParser(description='Measure chair, ground, or bed contact from Havok XML.')
    ap.add_argument('--skeleton', required=True, help='Skeleton XML from the Havok converter')
    ap.add_argument('--anim-xml', required=True, help='Animation XML from the Havok converter')
    ap.add_argument('--kind', default='chair', choices=('chair', 'ground', 'bed'))
    a = ap.parse_args(argv)
    sk = hkxml.load_skeleton(a.skeleton)
    _txt, clips = hkxml.load_container(a.anim_xml)
    if not clips:
        raise SystemExit('no animation clips in ' + a.anim_xml)
    clip = clips[0]
    frames = spline.decode(clip) if clip['cls'] == 'hkaSplineCompressedAnimation' else clip['transforms']
    pose = rc.pose_world(frames, clip['track_to_bone'], sk)
    result = metric(pose, sk, a.kind)
    series = result.pop('contact_series')
    result['contact_min'] = float(series.min())
    result['contact_max'] = float(series.max())
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
