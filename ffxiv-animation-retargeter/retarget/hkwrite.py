"""Write animassist-compatible XML packfiles with hkaInterleavedUncompressedAnimation, reusing the
original animation XML (binding, container, annotations) produced by animassist mode 4."""
import re
SIG = '0xa5eff3f2'   # hkaInterleavedUncompressedAnimation hk_2014.1.0-r1, confirmed by animassist mode 5 -> mode 4 round trip

def _fmt(v): return '%.7g' % v if abs(v) > 1e-12 else '0'

def strip_types(xml):
    return re.sub(r'\n\t<hksection name="__types__">.*?\n\t</hksection>\n', '\n', xml, flags=re.S)

def replace_animation(txt, anim_id, frames, sig=SIG):
    m = re.search(r'(\t\t<hkobject name="%s" class="(\w+)"[^>]*>)(.*?)(\n\t\t</hkobject>)' % re.escape(anim_id), txt, re.S)
    if not m: raise ValueError('animation object %s not found' % anim_id)
    body = m.group(3)
    def grab(k):
        mm = re.search(r'\t\t\t<hkparam name="%s"[^>]*>.*?</hkparam>' % k, body, re.S); return mm.group(0)
    nf, nt = frames.shape[:2]
    rows = ['(%s %s %s)(%s %s %s %s)(%s %s %s)' % tuple(_fmt(v) for v in frames[f, t]) for f in range(nf) for t in range(nt)]
    tr = '\n'.join('\t\t\t\t' + ' '.join(rows[i:i + 4]) for i in range(0, len(rows), 4))
    new = ('\t\t<hkobject name="%s" class="hkaInterleavedUncompressedAnimation" signature="%s">\n' % (anim_id, sig) +
           '\t\t\t<hkparam name="type">HK_INTERLEAVED_ANIMATION</hkparam>\n' +
           '\n'.join(grab(k) for k in ('duration', 'numberOfTransformTracks', 'numberOfFloatTracks', 'extractedMotion', 'annotationTracks')) + '\n' +
           '\t\t\t<hkparam name="transforms" numelements="%d">\n%s\n\t\t\t</hkparam>\n' % (nf * nt, tr) +
           '\t\t\t<hkparam name="floats" numelements="0"></hkparam>' + m.group(4))
    return txt[:m.start()] + new + txt[m.end():]

def set_skeleton_name(txt, old_race, new_race):
    return re.sub(r'(<hkparam name="originalSkeletonName">)%s_' % old_race, r'\g<1>%s_' % new_race, txt)

def interleaved_xml(orig_xml, frames, sig=SIG):   # single-clip helper (kept for the box tests)
    txt = strip_types(orig_xml)
    aid = re.search(r'<hkobject name="(#\d+)" class="hkaSplineCompressedAnimation"', txt).group(1)
    return replace_animation(txt, aid, frames, sig)
