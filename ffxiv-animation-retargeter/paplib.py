"""Minimal FFXIV .pap parser / clip renamer.
Layout (verified on game files): 
 0x00 'pap ' | 0x04 u32 version (0x00020001) | 0x08 u16 animCount | 0x0A u16 modelId
 0x0C u8 modelType | 0x0D u8 variant | 0x0E u32 infoOffset | 0x12 u32 havokOffset | 0x16 u32 timelineOffset
 info: animCount * 40 bytes: name[32] (NUL padded), u16 type, u16 havokIndex, u8 isFace, pad[3]
 havok: Havok tagfile/packfile blob [havokOffset, timelineOffset)
 timeline: animCount * TMLB blocks (4-byte aligned), each holding C009 entries whose string is the clip name.
"""
import struct, re

class Pap:
    def __init__(self, data):
        self.data = bytearray(data)
        d = self.data
        if d[:4] != b'pap ': raise ValueError('bad magic %r' % bytes(d[:4]))
        (self.version, self.count, self.model_id, self.model_type, self.variant,
         self.info_off, self.havok_off, self.tl_off) = struct.unpack_from('<IHHBBIII', d, 4)
        self.anims = []
        for i in range(self.count):
            o = self.info_off + 40 * i
            raw = bytes(d[o:o+32]); name = raw.split(b'\0')[0].decode('ascii')
            typ, hidx, face = struct.unpack_from('<HHB', d, o + 32)
            self.anims.append(dict(name=name, type=typ, havok_index=hidx, face=face, name_off=o))
        if self.info_off + 40 * self.count != self.havok_off: raise ValueError('info table does not end at havok')
        if not (self.havok_off < self.tl_off <= len(d)): raise ValueError('bad offsets')
        self.havok_magic = bytes(d[self.havok_off:self.havok_off+8])
        # timeline blocks
        self.tmlb = []
        p = self.tl_off
        while p < len(d) and len(self.tmlb) < self.count:
            if d[p:p+4] != b'TMLB':
                p += 1; continue
            size, n = struct.unpack_from('<II', d, p + 4)
            self.tmlb.append(dict(off=p, size=size, entries=n, c009=self._c009(p, size)))
            p += size
        if len(self.tmlb) != self.count: raise ValueError('TMLB count %d != anim count %d' % (len(self.tmlb), self.count))

    def _c009(self, base, size):
        d = self.data; out = []
        for m in re.finditer(b'C009', bytes(d[base:base+size])):
            o = base + m.start()
            sz, eid, t, dur, unk, soff = struct.unpack_from('<IHHIII', d, o + 4)
            # verified: string offset (u32 at +0x14) is relative to entry start + 8 (after magic+size)
            s = o + 8 + soff
            if s < base + size:
                txt = bytes(d[s:d.index(b'\0', s)]).decode('ascii', 'replace')
                out.append(dict(off=o, str_off=s, text=txt))
        return out

    def occurrences(self, name):
        b = name.encode(); return [m.start() for m in re.finditer(re.escape(b), bytes(self.data))]

    def timeline_string_refs(self, name):
        """All NUL-terminated occurrences of `name` in the timeline region that start a string."""
        d = bytes(self.data); b = name.encode() + b'\0'; out = []
        p = d.find(b, self.tl_off)
        while p != -1:
            if d[p-1] < 0x20: out.append(p)   # preceded by NUL / u16 id high byte, not part of a longer name
            p = d.find(b, p + 1)
        return out

    def rename(self, old, new):
        """Rename clip `old` -> `new` in the 32-byte info-table name field and every timeline string that
        names it (C009 and any other TMB entry). Same length: in-place byte replace. Different length:
        only allowed when the string is the last thing in the file (tail of the last TMLB), whose size
        field is then updated. Returns number of strings changed."""
        if len(new) > 31: raise ValueError('name too long: ' + new)
        hits = 0
        for a in self.anims:
            if a['name'] == old:
                o = a['name_off']; self.data[o:o+32] = new.encode().ljust(32, b'\0'); hits += 1
        refs = self.timeline_string_refs(old)
        if len(old) == len(new):
            for s in refs:
                self.data[s:s+len(old)] = new.encode(); hits += 1
        elif refs:
            last = self.tmlb[-1]
            if len(refs) != 1 or refs[0] + len(old) + 1 != len(self.data) or last['off'] + last['size'] != len(self.data):
                raise ValueError('variable-length rename of %s not at file tail; unsupported' % old)
            s = refs[0]
            self.data[s:] = new.encode() + b'\0'
            struct.pack_into('<I', self.data, last['off'] + 4, last['size'] + len(new) - len(old))
            hits += 1
        return hits

def load(path):
    return Pap(open(path, 'rb').read())
