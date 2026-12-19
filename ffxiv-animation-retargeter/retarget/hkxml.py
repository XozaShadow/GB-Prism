"""Parse animassist XML packfiles (hk_2014): skeletons and hkaSplineCompressedAnimation / interleaved."""
import re
import numpy as np

def _objects(s):
    for m in re.finditer(r'<hkobject name="(#\d+)" class="(\w+)"[^>]*>(.*?)\n\t\t</hkobject>', s, re.S):
        yield m.group(1), m.group(2), m.group(3)

def _param(body, name):
    m = re.search(r'<hkparam name="%s"(?: numelements="(\d+)")?>(.*?)</hkparam>' % name, body, re.S)
    return None if not m else m.group(2).strip()

def _nums(txt, typ=float):
    return [typ(x) for x in re.findall(r'-?[\d.]+(?:e[-+]?\d+)?', txt)]

def data_section(s):
    return s[s.find('<hksection name="__data__">'):]

def load_skeleton(path):
    s = data_section(open(path, encoding='ascii', errors='replace').read())
    for oid, cls, body in _objects(s):
        if cls == 'hkaSkeleton':
            names = re.findall(r'<hkparam name="name">([^<]*)</hkparam>\s*<hkparam name="lockTranslation">', body)
            parents = _nums(_param(body, 'parentIndices'), int)
            ref = np.array(_nums(_param(body, 'referencePose')), dtype=np.float64).reshape(-1, 10)
            return dict(name=_param(body, 'name'), bones=names, parents=parents, ref=ref)
    raise ValueError('no hkaSkeleton in ' + path)

def load_animation(path):
    txt = open(path, encoding='ascii', errors='replace').read()
    s = data_section(txt)
    out = {'xml': txt}
    for oid, cls, body in _objects(s):
        if cls in ('hkaSplineCompressedAnimation', 'hkaInterleavedUncompressedAnimation'):
            out['anim_id'], out['class'] = oid, cls
            a = out
            for k in ('duration', 'blockDuration', 'blockInverseDuration', 'frameDuration'):
                v = _param(body, k); a[k] = float(v) if v else None
            for k in ('numberOfTransformTracks', 'numberOfFloatTracks', 'numFrames', 'numBlocks', 'maxFramesPerBlock', 'maskAndQuantizationSize', 'endian'):
                v = _param(body, k); a[k] = int(v) if v else None
            if cls == 'hkaSplineCompressedAnimation':
                a['blockOffsets'] = _nums(_param(body, 'blockOffsets'), int)
                a['data'] = bytes(_nums(_param(body, 'data'), int))
            else:
                a['transforms'] = np.array(_nums(_param(body, 'transforms')), dtype=np.float64).reshape(-1, a['numberOfTransformTracks'], 10)
            a['annotations'] = _param(body, 'annotationTracks')
        elif cls == 'hkaAnimationBinding':
            out['binding_id'] = oid
            out['track_to_bone'] = _nums(_param(body, 'transformTrackToBoneIndices'), int)
            out['skeleton_name'] = _param(body, 'originalSkeletonName')
            out['blendHint'] = _param(body, 'blendHint')
    return out

def load_container(path):
    """All animations + bindings of an animassist mode-4 XML, in container order."""
    txt = open(path, encoding='ascii', errors='replace').read()
    s = data_section(txt); objs = {oid: (cls, body) for oid, cls, body in _objects(s)}
    cont = next(body for cls, body in objs.values() if cls == 'hkaAnimationContainer')
    anim_ids = re.findall(r'#\d+', _param(cont, 'animations') or '')
    bind_ids = re.findall(r'#\d+', _param(cont, 'bindings') or '')
    clips = []
    for bid in bind_ids:
        cls, body = objs[bid]
        aid = _param(body, 'animation'); acls, abody = objs[aid]
        c = dict(binding_id=bid, anim_id=aid, cls=acls, track_to_bone=_nums(_param(body, 'transformTrackToBoneIndices'), int),
                 skeleton_name=_param(body, 'originalSkeletonName'), blendHint=_param(body, 'blendHint'))
        for k in ('duration', 'blockDuration', 'blockInverseDuration', 'frameDuration'):
            v = _param(abody, k); c[k] = float(v) if v else None
        for k in ('numberOfTransformTracks', 'numberOfFloatTracks', 'numFrames', 'numBlocks', 'maxFramesPerBlock'):
            v = _param(abody, k); c[k] = int(v) if v else None
        if acls == 'hkaSplineCompressedAnimation':
            c['blockOffsets'] = _nums(_param(abody, 'blockOffsets'), int); c['data'] = bytes(_nums(_param(abody, 'data'), int))
        elif acls == 'hkaInterleavedUncompressedAnimation':
            c['transforms'] = np.array(_nums(_param(abody, 'transforms')), dtype=np.float64).reshape(-1, c['numberOfTransformTracks'], 10)
        clips.append(c)
    return txt, clips
