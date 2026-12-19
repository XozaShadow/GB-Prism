#!/usr/bin/env python3
"""
make_preview.py - frame a screenshot for XIV Mod Archive preview images.

Takes a screenshot, crops or scales it to the target size (default 1920x1080,
16:9, which is what XMA expects) and draws a border, title banner, info strip,
and optional logo/watermark. Only needs Pillow:

  python3 -m pip install pillow

Examples
  python3 make_preview.py shot.png --title "Lookout Scan" --subtitle "Gear preview" \\
      --version v0.9 --tags "optional,cosmetic" --logo ./logo.png --out preview.png
  python3 make_preview.py --overlay-only --border-style crystal --out overlay.png
  python3 make_preview.py shot.png --title "Lookout Scan" --svg preview.svg

Run  python3 make_preview.py -h  for every option.
"""
from __future__ import annotations

import argparse
import os
import sys
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")

# Optional bundled fonts, then common system fallbacks. Each entry is a list of
# filenames searched in --font-dir, ./fonts, and standard OS font folders.
FONT_CANDIDATES = {
    "title": [
        "Cinzel-VariableFont_wght.ttf",
        "LiberationSerif-Bold.ttf",
        "DejaVuSerif-Bold.ttf",
        "Times New Roman.ttf",
        "times.ttf",
        "Georgia.ttf",
    ],
    "brand": [
        "Cinzel-VariableFont_wght.ttf",
        "LiberationSerif-Bold.ttf",
        "DejaVuSerif-Bold.ttf",
        "Times New Roman.ttf",
        "times.ttf",
    ],
    "sub": [
        "Marcellus-Regular.ttf",
        "LiberationSerif-Regular.ttf",
        "DejaVuSerif.ttf",
        "Georgia.ttf",
        "times.ttf",
    ],
    "chip": [
        "Lato-Bold.ttf",
        "LiberationSans-Bold.ttf",
        "DejaVuSans-Bold.ttf",
        "Arial Bold.ttf",
        "arialbd.ttf",
    ],
    "small": [
        "Lato-Regular.ttf",
        "LiberationSans-Regular.ttf",
        "DejaVuSans.ttf",
        "Arial.ttf",
        "arial.ttf",
    ],
}
SVG_FONTS = {
    "title": ("serif", 700),
    "brand": ("serif", 700),
    "sub": ("serif", 400),
    "chip": ("sans-serif", 700),
    "small": ("sans-serif", 400),
}

SYSTEM_FONT_DIRS = [
    FONT_DIR,
    "/usr/share/fonts/truetype/liberation",
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/truetype",
    "/usr/share/fonts",
    "/Library/Fonts",
    "/System/Library/Fonts",
    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
]

# ----------------------------------------------------------------- variants
# panel = banner/strip background, accent = lines, hi = highlight/facets
VARIANTS = {
    "gold": dict(
        panel=(10, 11, 18), panel_a=0.80, accent=(206, 168, 96), hi=(250, 232, 176),
        text=(252, 245, 228), sub=(226, 206, 156), chip_text=(246, 236, 210),
        chip_fill_text=(18, 16, 14), glow=(255, 196, 92), glow_a=0.45,
        edge=(0, 0, 0), edge_a=0.42, shadow=(0, 0, 0), shadow_a=0.75, slot_a=0.45,
    ),
    "crystal": dict(
        panel=(6, 14, 28), panel_a=0.80, accent=(104, 190, 250), hi=(222, 246, 255),
        text=(244, 251, 255), sub=(160, 214, 246), chip_text=(226, 242, 255),
        chip_fill_text=(6, 18, 34), glow=(90, 190, 255), glow_a=0.70,
        edge=(0, 6, 18), edge_a=0.45, shadow=(0, 4, 14), shadow_a=0.75, slot_a=0.45,
    ),
    "rose": dict(
        panel=(253, 248, 247), panel_a=0.84, accent=(196, 124, 132), hi=(238, 190, 168),
        text=(66, 38, 48), sub=(158, 94, 104), chip_text=(110, 60, 72),
        chip_fill_text=(255, 250, 248), glow=(255, 255, 255), glow_a=0.55,
        edge=(255, 244, 244), edge_a=0.26, shadow=(255, 255, 255), shadow_a=0.55, slot_a=0.60,
        logo_ph=(196, 124, 132),
    ),
}
LABEL_COLORS = {
    "wip": (52, 120, 180),
    "update": (52, 160, 112),
    "new": (180, 120, 52),
}

SIZES = {"xma": (1920, 1080), "16x9": (1920, 1080), "1080p": (1920, 1080),
         "1440p": (2560, 1440), "square": (1080, 1080), "4k": (3840, 2160)}

_font_cache = {}
_font_dirs = list(SYSTEM_FONT_DIRS)


def set_font_dirs(extra=None):
    dirs = []
    if extra:
        dirs.append(extra)
    dirs.extend(SYSTEM_FONT_DIRS)
    seen = set()
    _font_dirs[:] = []
    for d in dirs:
        if d and d not in seen:
            seen.add(d)
            _font_dirs.append(d)
    _font_cache.clear()


def _find_font_file(filename):
    for folder in _font_dirs:
        path = os.path.join(folder, filename)
        if os.path.isfile(path):
            return path
        # Recursive search is expensive; only walk the optional bundled folder.
        if folder == FONT_DIR and os.path.isdir(folder):
            for root, _, files in os.walk(folder):
                if filename in files:
                    return os.path.join(root, filename)
    return None


def font(key, size):
    k = (key, int(round(size)))
    if k not in _font_cache:
        loaded = None
        for filename in FONT_CANDIDATES[key]:
            path = _find_font_file(filename)
            if not path:
                continue
            try:
                loaded = ImageFont.truetype(path, max(1, int(round(size))))
                break
            except OSError:
                continue
        if loaded is None:
            print("warning: no TrueType font found, using Pillow default", file=sys.stderr)
            loaded = ImageFont.load_default()
        _font_cache[k] = loaded
    return _font_cache[k]


def text_width(key, size, s, track=0.0):
    f = font(key, size)
    if not s:
        return 0
    return sum(f.getlength(c) for c in s) + track * (len(s) - 1)


def fit_size(key, s, size, max_w, track, min_size):
    while text_width(key, size, s, track) > max_w and size > min_size:
        size -= 1
    return size


def rgba(c, a=1.0):
    return (c[0], c[1], c[2], int(round(255 * a)))


def diamond(cx, cy, rx, ry=None):
    ry = rx if ry is None else ry
    return [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]


def hgrad(x0, x1, stops):
    return {"dir": "h", "a": x0, "b": x1, "stops": stops}


def vgrad(y0, y1, stops):
    return {"dir": "v", "a": y0, "b": y1, "stops": stops}


# ------------------------------------------------------------------ layout
def build(W, H, v, c):
    """Return a list of drawing ops.  c = content dict (title None = overlay only)."""
    P = VARIANTS[v]
    u = min(W, H) / 1080.0
    ops = []
    base, acc, txt = "base", "accent", "text"
    A, HI, PN = P["accent"], P["hi"], P["panel"]

    def poly(pts, fill=None, stroke=None, sw=0, layer=base, closed=True, oid=None):
        ops.append(dict(t="poly", pts=pts, fill=fill, stroke=stroke, sw=sw, layer=layer,
                        closed=closed, id=oid))

    def line(pts, color, w, layer=acc):
        ops.append(dict(t="poly", pts=pts, fill=None, stroke=color, sw=w, layer=layer,
                        closed=False, id=None))

    def text(x, y, s, key, size, color, track=0.0, anchor="l", oid=None, shadow=True):
        ops.append(dict(t="text", x=x, y=y, s=s, font=key, size=size, color=color,
                        track=track, anchor=anchor, id=oid, shadow=shadow))

    # --- soft edge shade so thin lines read on any screenshot
    ops.append(dict(t="edge", e=120 * u, color=P["edge"], a=P["edge_a"], layer=base, id="edge-shade"))

    # --- geometry
    M, d = 26 * u, 9 * u
    L = 176 * u
    s_right, s_bottom = W - M - 18 * u, H - M - 18 * u
    s_left, s_top = s_right - L, s_bottom - L
    gap = 18 * u

    # --- border (open path, breaks around logo slot)
    outer = [(W - M, s_top - gap), (W - M, M), (M, M), (M, H - M), (s_left - gap, H - M)]
    inner = [(W - M - d, s_top - gap), (W - M - d, M + d), (M + d, M + d),
             (M + d, H - M - d), (s_left - gap, H - M - d)]
    line(outer, rgba(A), 2.4 * u)
    line(inner, rgba(A, 0.55), 1.1 * u)
    # terminals at the break
    poly(diamond(W - M - d / 2, s_top - gap, 7 * u), rgba(HI), rgba(A), 1.2 * u, acc)
    poly(diamond(s_left - gap, H - M - d / 2, 7 * u), rgba(HI), rgba(A), 1.2 * u, acc)

    # --- corner ornaments (TL, TR, BL)
    for sx, sy, ox, oy in ((1, 1, 0, 0), (-1, 1, W, 0), (1, -1, 0, H)):
        cx, cy = ox + sx * (M + d / 2), oy + sy * (M + d / 2)
        # bracket bars riding on the outer line
        line([(cx + sx * 26 * u, oy + sy * M), (cx + sx * 132 * u, oy + sy * M)], rgba(HI), 3.6 * u)
        line([(ox + sx * M, cy + sy * 26 * u), (ox + sx * M, cy + sy * 132 * u)], rgba(HI), 3.6 * u)
        poly(diamond(cx + sx * 138 * u, oy + sy * M, 5.5 * u), rgba(HI), None, 0, acc)
        poly(diamond(ox + sx * M, cy + sy * 138 * u, 5.5 * u), rgba(HI), None, 0, acc)
        # inner echo lines
        line([(cx + sx * 34 * u, oy + sy * (M + d + 7 * u)), (cx + sx * 84 * u, oy + sy * (M + d + 7 * u))],
             rgba(A, 0.8), 1.1 * u)
        line([(ox + sx * (M + d + 7 * u), cy + sy * 34 * u), (ox + sx * (M + d + 7 * u), cy + sy * 84 * u)],
             rgba(A, 0.8), 1.1 * u)
        # crystal
        poly(diamond(cx, cy, 20 * u, 20 * u), rgba(PN, 0.92), rgba(A), 2 * u, acc)
        poly([(cx, cy - 11 * u), (cx + 11 * u, cy), (cx - 11 * u, cy)], rgba(HI), None, 0, acc)
        poly([(cx - 11 * u, cy), (cx + 11 * u, cy), (cx, cy + 11 * u)], rgba(A), None, 0, acc)

    # --- edge midpoint gems
    for gx, gy in ((W / 2, M + d / 2), (M + d / 2, H / 2), (W - M - d / 2, min(H / 2, s_top - gap - 60 * u)),
                   (min(W / 2, s_left - gap - 60 * u), H - M - d / 2)):
        poly(diamond(gx, gy, 10 * u), rgba(PN, 0.92), rgba(A), 1.6 * u, acc)
        poly(diamond(gx, gy, 4 * u), rgba(HI), None, 0, acc)

    # --- logo slot: cut-corner octagon
    k = 30 * u
    oct_ = lambda x0, y0, x1, y1, k: [(x0 + k, y0), (x1 - k, y0), (x1, y0 + k), (x1, y1 - k),
                                     (x1 - k, y1), (x0 + k, y1), (x0, y1 - k), (x0, y0 + k)]
    poly(oct_(s_left, s_top, s_right, s_bottom, k), rgba(PN, P["slot_a"]), None, 0, base, oid="logo-slot-bg")
    poly(oct_(s_left, s_top, s_right, s_bottom, k), None, rgba(A), 2.2 * u, acc)
    i7 = 8 * u
    poly(oct_(s_left + i7, s_top + i7, s_right - i7, s_bottom - i7, k - 3 * u), None, rgba(A, 0.5), 1 * u, acc)
    scx, scy = (s_left + s_right) / 2, (s_top + s_bottom) / 2
    for gx, gy in ((scx, s_top), (s_left, scy), (scx, s_bottom), (s_right, scy)):
        poly(diamond(gx, gy, 6 * u), rgba(HI), rgba(A), 1 * u, acc)
    pad = 20 * u
    logo_box = (s_left + pad, s_top + pad, s_right - pad, s_bottom - pad)
    if c.get("logo"):
        ops.append(dict(t="image", box=logo_box, path=c["logo"], layer=txt, id="logo"))
    elif c.get("placeholder"):
        text(scx, scy + 34 * u, "X", "title", 118 * u, rgba(P.get("logo_ph", HI), 0.9), 0, "m",
             "logo-placeholder", False)
        text(scx, s_bottom - 30 * u, "LOGO", "chip", 14 * u, rgba(P["sub"], 0.95), 5 * u, "m",
             "logo-placeholder-label", False)

    # --- title banner (top-left)
    title, subtitle = c.get("title"), c.get("subtitle") or ""
    bx, by = M + d + 22 * u, M + d + 22 * u
    bar = 6 * u
    pl, pr, tail = 34 * u, 60 * u, 170 * u
    tsize = 96 * u
    max_tw = W * 0.56 - pl
    lines = [title] if title else []
    if title:
        tsize = fit_size("title", title, tsize, max_tw, 1.5 * u, 70 * u)
        words = title.split()
        if text_width("title", tsize, title, 1.5 * u) > max_tw and len(words) > 1:
            # too long for one line at a thumbnail-legible size -> balanced two-line title
            best = min(range(1, len(words)), key=lambda i: max(
                text_width("title", 80 * u, " ".join(words[:i]), 1.5 * u),
                text_width("title", 80 * u, " ".join(words[i:]), 1.5 * u)))
            lines = [" ".join(words[:best]), " ".join(words[best:])]
            tsize = min(fit_size("title", ln, 84 * u, max_tw, 1.5 * u, 44 * u) for ln in lines)
        else:
            tsize = fit_size("title", title, tsize, max_tw, 1.5 * u, 44 * u)
        tw = max(text_width("title", tsize, ln, 1.5 * u) for ln in lines)
    else:
        tw = W * 0.34
    ssize = 38 * u
    if subtitle:
        while text_width("sub", ssize, subtitle, 1.5 * u) > max_tw and ssize > 22 * u:
            ssize -= 1 * u
    sw_ = text_width("sub", ssize, subtitle, 1.5 * u) if subtitle else (tw * 0.7 if not title else 0)
    content_w = max(tw, sw_)
    t_base = by + 28 * u + tsize * 0.72
    t_last = t_base + (len(lines) - 1) * tsize * 1.02
    rule_y = t_last + 24 * u
    s_base = rule_y + 20 * u + ssize * 0.74
    b_bottom = (s_base if (subtitle or not title) else rule_y) + 26 * u
    bx1 = bx + bar + pl + content_w + pr + tail
    pa = P["panel_a"]
    fade = [(0, rgba(PN, pa)), ((bx1 - tail - bx) / (bx1 - bx), rgba(PN, pa * 0.92)), (1, rgba(PN, 0))]
    poly([(bx, by), (bx1, by), (bx1, b_bottom), (bx, b_bottom)], hgrad(bx, bx1, fade), oid="title-banner")
    hl = [(0, rgba(A, 1)), (0.55, rgba(A, 0.8)), (1, rgba(A, 0))]
    poly([(bx, by), (bx1, by), (bx1, by + 1.6 * u), (bx, by + 1.6 * u)], hgrad(bx, bx1, hl), layer=acc)
    poly([(bx, b_bottom - 1.6 * u), (bx1, b_bottom - 1.6 * u), (bx1, b_bottom), (bx, b_bottom)],
         hgrad(bx, bx1, hl), layer=acc)
    poly([(bx, by), (bx + bar, by), (bx + bar, b_bottom), (bx, b_bottom)], rgba(A), layer=acc)
    poly(diamond(bx + bar / 2, by, 7 * u), rgba(HI), rgba(A), 1 * u, acc)
    poly(diamond(bx + bar / 2, b_bottom, 7 * u), rgba(HI), rgba(A), 1 * u, acc)
    tx = bx + bar + pl
    # rule with gem
    rl = max(min(content_w, 520 * u), 200 * u)
    poly(diamond(tx + 6 * u, rule_y, 6 * u, 6 * u), rgba(HI), None, 0, acc)
    poly([(tx + 18 * u, rule_y - 0.8 * u), (tx + 18 * u + rl, rule_y - 0.8 * u),
          (tx + 18 * u + rl, rule_y + 0.8 * u), (tx + 18 * u, rule_y + 0.8 * u)],
         hgrad(tx + 18 * u, tx + 18 * u + rl, [(0, rgba(A)), (1, rgba(A, 0))]), layer=acc)
    for i, ln in enumerate(lines):
        text(tx, t_base + i * tsize * 1.02, ln, "title", tsize, rgba(P["text"]), 1.5 * u, "l",
             "title" if i == 0 else f"title-line{i + 1}")
    if subtitle:
        text(tx + 2 * u, s_base, subtitle, "sub", ssize, rgba(P["sub"]), 1.5 * u, "l", "subtitle")

    # --- info strip (bottom-left)
    sh = 56 * u
    yb = s_bottom - 4 * u
    ys = yb - sh
    xs = M + d + 22 * u
    cy = (ys + yb) / 2
    creator = c.get("creator")
    chips = []
    if c.get("version"):
        chips.append(("fill", c["version"]))
    for t in c.get("tags") or []:
        if t.strip():
            chips.append(("outline", t.strip()))
    if c.get("label"):
        chips.append(("label", c["label"]))
    def chip_label(kind, label):
        if kind == "label":
            return label.upper()
        return label if kind == "fill" else label.upper()

    limit = s_left - gap - 30 * u
    x_start = xs + 28 * u
    brand_w = 0
    if creator or title is None:
        brand_w = 24 * u + (text_width("brand", 25 * u, creator.upper(), 4 * u) + 22 * u if creator else 0)
    # shrink chips (down to 75%) before dropping any that still do not fit
    for k_ in [1.0, 0.94, 0.88, 0.82, 0.75]:
        csize, ctrack, ch, cpx, cgap = 19 * u * k_, 1.6 * u * k_, 32 * u * k_, 15 * u * k_, 10 * u * k_
        total = sum(text_width("chip", csize, chip_label(kd, lb), ctrack) + 2 * cpx + cgap for kd, lb in chips)
        if x_start + brand_w + total <= limit:
            break
    x = x_start
    items = []
    if creator or title is None:
        poly(diamond(x + 7 * u, cy, 7 * u), rgba(HI), rgba(A), 1 * u, acc)
        x += 24 * u
        if creator:
            items.append(("brand", x, creator.upper()))
            x += text_width("brand", 25 * u, creator.upper(), 4 * u) + 22 * u
    placed = []
    for kind, label in chips:
        lab = chip_label(kind, label)
        w = text_width("chip", csize, lab, ctrack) + 2 * cpx
        if x + w > limit:
            print(f"warning: chip '{label}' does not fit, skipped", file=sys.stderr)
            continue
        placed.append((kind, label, lab, x, w))
        x += w + cgap
    if title is None and not placed:
        x = xs + W * 0.30
    sx1 = min(max(x, xs + 260 * u) + 20 * u + 140 * u, s_left - 12 * u)
    sx1 = max(sx1, xs + 200 * u)
    fade2 = [(0, rgba(PN, pa)), (max(0.0, (sx1 - 140 * u - xs) / (sx1 - xs)), rgba(PN, pa * 0.9)),
             (1, rgba(PN, 0))]
    poly([(xs, ys), (sx1, ys), (sx1, yb), (xs, yb)], hgrad(xs, sx1, fade2), oid="info-strip")
    poly([(xs, ys), (sx1, ys), (sx1, ys + 1.4 * u), (xs, ys + 1.4 * u)], hgrad(xs, sx1, hl), layer=acc)
    poly([(xs, ys), (xs + 4 * u, ys), (xs + 4 * u, yb), (xs, yb)], rgba(A), layer=acc)
    for key, ix, s_ in items:
        text(ix, cy + 25 * u * 0.36, s_, key, 25 * u, rgba(P["text"]), 4 * u, "l", "creator")
    for kind, label, lab, cx_, w in placed:
        box = (cx_, cy - ch / 2, cx_ + w, cy + ch / 2)
        if kind == "fill":
            ops.append(dict(t="rrect", box=box, r=ch / 2, fill=rgba(A), stroke=None, sw=0, layer=acc))
            col = rgba(P["chip_fill_text"])
        elif kind == "label":
            rc = LABEL_COLORS.get(label.lower(), (120, 120, 120))
            ops.append(dict(t="rrect", box=box, r=ch / 2, fill=rgba(rc), stroke=rgba((255, 255, 255), 0.35),
                            sw=1 * u, layer=acc))
            col = rgba((255, 255, 255))
        else:
            ops.append(dict(t="rrect", box=box, r=ch / 2, fill=rgba(A, 0.12), stroke=rgba(A, 0.9),
                            sw=1.4 * u, layer=acc))
            col = rgba(P["chip_text"])
        text(cx_ + w / 2, cy + csize * 0.36, lab, "chip", csize, col, ctrack, "m",
             "chip-" + "".join(ch_ for ch_ in label.lower() if ch_.isalnum()), False)
    return ops


# -------------------------------------------------------------- PIL backend
def _grad_image(g, w, h, ox, oy, ss):
    n = 512
    strip = Image.new("RGBA", (n, 1))
    stops = g["stops"]
    for i in range(n):
        t = i / (n - 1)
        for j in range(len(stops) - 1):
            p0, c0 = stops[j]
            p1, c1 = stops[j + 1]
            if t <= p1 or j == len(stops) - 2:
                f = 0 if p1 == p0 else min(1, max(0, (t - p0) / (p1 - p0)))
                strip.putpixel((i, 0), tuple(int(round(c0[q] + (c1[q] - c0[q]) * f)) for q in range(4)))
                break
    a, b = g["a"] * ss, g["b"] * ss
    out = Image.new("RGBA", (w, h))
    if g["dir"] == "h":
        lo, hi = min(a, b), max(a, b)
        seg = strip if b >= a else strip.transpose(Image.FLIP_LEFT_RIGHT)
        L_ = max(1, int(round(hi - lo)))
        seg = seg.resize((L_, 1), Image.BILINEAR).resize((L_, h))
        left = Image.new("RGBA", (1, 1), seg.getpixel((0, 0)))
        right = Image.new("RGBA", (1, 1), seg.getpixel((L_ - 1, 0)))
        full = Image.new("RGBA", (w, h))
        x0 = int(round(lo - ox))
        if x0 > 0:
            full.paste(left.resize((x0, h)), (0, 0))
        full.paste(seg, (x0, 0))
        if x0 + L_ < w:
            full.paste(right.resize((w - x0 - L_, h)), (x0 + L_, 0))
        return full
    else:
        lo, hi = min(a, b), max(a, b)
        seg = strip if b >= a else strip.transpose(Image.FLIP_LEFT_RIGHT)
        L_ = max(1, int(round(hi - lo)))
        seg = seg.resize((L_, 1), Image.BILINEAR).rotate(-90, expand=True).resize((w, L_))
        full = Image.new("RGBA", (w, h))
        y0 = int(round(lo - oy))
        if y0 > 0:
            full.paste(Image.new("RGBA", (w, y0), seg.getpixel((0, 0))), (0, 0))
        full.paste(seg, (0, y0))
        if y0 + L_ < h:
            full.paste(Image.new("RGBA", (w, h - y0 - L_), seg.getpixel((0, L_ - 1))), (0, y0 + L_))
        return full


def _composite(layer, img, pos):
    tmp = Image.new("RGBA", layer.size)
    tmp.paste(img, pos)
    layer.alpha_composite(tmp)


def _draw_text_pil(layer, op, ss):
    f = font(op["font"], op["size"] * ss)
    s, tr = op["s"], op["track"] * ss
    w = sum(f.getlength(ch) for ch in s) + tr * (len(s) - 1)
    x = op["x"] * ss
    if op["anchor"] == "m":
        x -= w / 2
    elif op["anchor"] == "r":
        x -= w
    d = ImageDraw.Draw(layer)
    for ch in s:
        d.text((x, op["y"] * ss), ch, font=f, fill=op["color"], anchor="ls")
        x += f.getlength(ch) + tr


def render_pil(W, H, v, ops, ss=2):
    P = VARIANTS[v]
    SW, SH = W * ss, H * ss
    layers = {k: Image.new("RGBA", (SW, SH)) for k in ("base", "accent", "text", "shadowsrc")}
    for op in ops:
        if op["t"] == "poly":
            layer = layers[op["layer"]]
            pts = [(x * ss, y * ss) for x, y in op["pts"]]
            fill = op["fill"]
            if isinstance(fill, dict):
                xs_ = [p[0] for p in pts]; ys_ = [p[1] for p in pts]
                x0, y0 = int(min(xs_)), int(min(ys_))
                x1, y1 = int(max(xs_)) + 2, int(max(ys_)) + 2
                w, h = x1 - x0, y1 - y0
                g = _grad_image(fill, w, h, x0, y0, ss)
                mask = Image.new("L", (w, h))
                ImageDraw.Draw(mask).polygon([(x - x0, y - y0) for x, y in pts], fill=255)
                ga = g.getchannel("A")
                from PIL import ImageChops
                g.putalpha(ImageChops.multiply(ga, mask))
                _composite(layer, g, (x0, y0))
            elif fill:
                tmp = Image.new("RGBA", (SW, SH))
                ImageDraw.Draw(tmp).polygon(pts, fill=fill)
                layer.alpha_composite(tmp)
            if op["stroke"]:
                tmp = Image.new("RGBA", (SW, SH))
                pp = pts + [pts[0]] if op["closed"] else pts
                ImageDraw.Draw(tmp).line(pp, fill=op["stroke"], width=max(1, int(round(op["sw"] * ss))),
                                         joint="curve")
                layer.alpha_composite(tmp)
        elif op["t"] == "edge":
            q = 8  # work at 1/8 res, the shade is soft anyway
            mw, mh = max(1, SW // q), max(1, SH // q)
            e = op["e"] * ss / q
            m = Image.new("L", (mw, mh), 255)
            ImageDraw.Draw(m).rectangle([e * 0.55, e * 0.55, mw - e * 0.55, mh - e * 0.55], fill=0)
            m = m.filter(ImageFilter.GaussianBlur(e * 0.4)).resize((SW, SH), Image.BILINEAR)
            m = m.point(lambda p_, a_=op["a"]: int(p_ * a_))
            sh_ = Image.new("RGBA", (SW, SH), op["color"] + (0,))
            sh_.putalpha(m)
            layers[op["layer"]].alpha_composite(sh_)
        elif op["t"] == "rrect":
            layer = layers[op["layer"]]
            tmp = Image.new("RGBA", (SW, SH))
            b = [z * ss for z in op["box"]]
            ImageDraw.Draw(tmp).rounded_rectangle(b, radius=op["r"] * ss, fill=op["fill"], outline=op["stroke"],
                                                  width=max(1, int(round(op["sw"] * ss))) if op["stroke"] else 0)
            layer.alpha_composite(tmp)
        elif op["t"] == "text":
            _draw_text_pil(layers["text"], op, ss)
            if op["shadow"]:
                _draw_text_pil(layers["shadowsrc"], dict(op, color=(0, 0, 0, 255)), ss)
        elif op["t"] == "image":
            logo = Image.open(op["path"]).convert("RGBA")
            b = [z * ss for z in op["box"]]
            bw, bh = int(b[2] - b[0]), int(b[3] - b[1])
            logo = ImageOps.contain(logo, (bw, bh), Image.LANCZOS)
            pos = (int(b[0] + (bw - logo.width) / 2), int(b[1] + (bh - logo.height) / 2))
            _composite(layers["text"], logo, pos)
    u = min(W, H) / 1080.0
    out = layers["base"]
    # glow under accents
    ga = layers["accent"].getchannel("A").filter(ImageFilter.GaussianBlur(7 * u * ss))
    ga = ga.point(lambda p: int(p * P["glow_a"]))
    glow = Image.new("RGBA", (SW, SH), P["glow"] + (0,))
    glow.putalpha(ga)
    out.alpha_composite(glow)
    out.alpha_composite(layers["accent"])
    # text shadow
    sa = layers["shadowsrc"].getchannel("A").filter(ImageFilter.GaussianBlur(5 * u * ss))
    sa = sa.point(lambda p: int(min(255, p * P["shadow_a"] * 1.3)))
    shadow = Image.new("RGBA", (SW, SH), P["shadow"] + (0,))
    shadow.putalpha(sa)
    out.alpha_composite(shadow, (0, int(2 * u * ss)))
    out.alpha_composite(layers["text"])
    return out.resize((W, H), Image.LANCZOS) if ss != 1 else out


# -------------------------------------------------------------- SVG backend
def render_svg(W, H, v, ops, background=None):
    """background = href (relative to the SVG file) of the screenshot, or None."""
    P = VARIANTS[v]
    u = min(W, H) / 1080.0
    defs, body = [], {"base": [], "accent": [], "text": []}
    gid = [0]

    def col(c):
        return f'fill="rgb({c[0]},{c[1]},{c[2]})" fill-opacity="{c[3] / 255:.3f}"'

    def scol(c):
        return f'stroke="rgb({c[0]},{c[1]},{c[2]})" stroke-opacity="{c[3] / 255:.3f}"'

    for op in ops:
        oid = f' id="{op["id"]}"' if op.get("id") else ""
        if op["t"] == "poly":
            pts = " ".join(f"{x:.2f},{y:.2f}" for x, y in op["pts"])
            attrs = []
            f = op["fill"]
            if isinstance(f, dict):
                gid[0] += 1
                g = f"g{gid[0]}"
                x1, y1, x2, y2 = ((f["a"], 0, f["b"], 0) if f["dir"] == "h" else (0, f["a"], 0, f["b"]))
                stops = "".join(f'<stop offset="{p:.4f}" stop-color="rgb({c[0]},{c[1]},{c[2]})" '
                                f'stop-opacity="{c[3] / 255:.3f}"/>' for p, c in f["stops"])
                defs.append(f'<linearGradient id="{g}" gradientUnits="userSpaceOnUse" x1="{x1:.2f}" y1="{y1:.2f}" '
                            f'x2="{x2:.2f}" y2="{y2:.2f}">{stops}</linearGradient>')
                attrs.append(f'fill="url(#{g})"')
            elif f:
                attrs.append(col(f))
            else:
                attrs.append('fill="none"')
            if op["stroke"]:
                attrs.append(scol(op["stroke"]) + f' stroke-width="{op["sw"]:.2f}" stroke-linejoin="round"'
                             f' stroke-linecap="round"')
            tag = "polygon" if op["closed"] else "polyline"
            body[op["layer"]].append(f'<{tag}{oid} points="{pts}" {" ".join(attrs)}/>')
        elif op["t"] == "edge":
            # SVG version: four overlapping gradient rects (no blur filter needed, works in Photopea)
            e, c_ = op["e"], op["color"]
            cs = f'stop-color="rgb({c_[0]},{c_[1]},{c_[2]})"'
            rects = []
            for n, (x1_, y1_, x2_, y2_, rx, ry, rw, rh) in enumerate((
                    (0, 0, 0, e, 0, 0, W, e), (0, H, 0, H - e, 0, H - e, W, e),
                    (0, 0, e, 0, 0, 0, e, H), (W, 0, W - e, 0, W - e, 0, e, H))):
                defs.append(f'<linearGradient id="edge{n}" gradientUnits="userSpaceOnUse" x1="{x1_:.2f}" '
                            f'y1="{y1_:.2f}" x2="{x2_:.2f}" y2="{y2_:.2f}"><stop offset="0" {cs} '
                            f'stop-opacity="{op["a"] * 0.85:.3f}"/><stop offset="0.45" {cs} '
                            f'stop-opacity="{op["a"] * 0.35:.3f}"/><stop offset="1" {cs} stop-opacity="0"/>'
                            f'</linearGradient>')
                rects.append(f'<rect x="{rx:.2f}" y="{ry:.2f}" width="{rw:.2f}" height="{rh:.2f}" fill="url(#edge{n})"/>')
            body[op["layer"]].append(f'<g{oid}>' + "".join(rects) + "</g>")
        elif op["t"] == "rrect":
            x0, y0, x1, y1 = op["box"]
            st = (scol(op["stroke"]) + f' stroke-width="{op["sw"]:.2f}"') if op["stroke"] else ""
            body[op["layer"]].append(f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" '
                                     f'rx="{op["r"]:.2f}" {col(op["fill"])} {st}/>')
        elif op["t"] == "text":
            fam, wt = SVG_FONTS[op["font"]]
            anchor = {"l": "start", "m": "middle", "r": "end"}[op["anchor"]]
            filt = ' filter="url(#tshadow)"' if op["shadow"] else ""
            body["text"].append(
                f'<text{oid} x="{op["x"]:.2f}" y="{op["y"]:.2f}" font-family="{fam}" font-weight="{wt}" '
                f'font-size="{op["size"]:.2f}" letter-spacing="{op["track"]:.2f}" text-anchor="{anchor}" '
                f'{col(op["color"])}{filt}>{escape(op["s"])}</text>')
        elif op["t"] == "image":
            x0, y0, x1, y1 = op["box"]
            href = op.get("href") or os.path.basename(op["path"])
            body["text"].append(f'<image{oid} x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" '
                                f'href="{escape(href)}" preserveAspectRatio="xMidYMid meet"/>')
    g, sh = P["glow"], P["shadow"]
    defs.append(f'<filter id="glow" x="-10%" y="-10%" width="120%" height="120%">'
                f'<feGaussianBlur in="SourceAlpha" stdDeviation="{7 * u:.2f}" result="b"/>'
                f'<feFlood flood-color="rgb({g[0]},{g[1]},{g[2]})" flood-opacity="{P["glow_a"]:.2f}"/>'
                f'<feComposite in2="b" operator="in" result="g"/>'
                f'<feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
    defs.append(f'<filter id="tshadow" x="-10%" y="-30%" width="120%" height="160%">'
                f'<feGaussianBlur in="SourceAlpha" stdDeviation="{5 * u:.2f}"/>'
                f'<feOffset dy="{2 * u:.2f}" result="o"/>'
                f'<feFlood flood-color="rgb({sh[0]},{sh[1]},{sh[2]})" flood-opacity="{min(1, P["shadow_a"] * 1.3):.2f}"/>'
                f'<feComposite in2="o" operator="in" result="s"/>'
                f'<feMerge><feMergeNode in="s"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
    bg = ""
    if background:
        bg = (f'<g id="screenshot" inkscape:label="Screenshot (replace me)" inkscape:groupmode="layer">'
              f'<image x="0" y="0" width="{W}" height="{H}" href="{escape(background)}" '
              f'preserveAspectRatio="xMidYMid slice"/></g>\n')
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<!-- Mod preview frame, border style "{v}", {W}x{H}. '
            f'Edit the <text> elements (ids: title, subtitle, creator, chip-*). '
            f'Replace group "logo-slot-content" with your logo. -->\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
            f'width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n<defs>{"".join(defs)}</defs>\n{bg}'
            f'<g id="frame-panels" inkscape:label="Frame panels" inkscape:groupmode="layer">\n'
            + "\n".join(body["base"]) +
            f'\n</g>\n<g id="frame-lines" inkscape:label="Frame lines" inkscape:groupmode="layer" filter="url(#glow)">\n'
            + "\n".join(body["accent"]) +
            f'\n</g>\n<g id="logo-slot-content" inkscape:label="Text + logo" inkscape:groupmode="layer">\n'
            + "\n".join(body["text"]) + "\n</g>\n</svg>\n")


# ------------------------------------------------------------------ helpers
def fit_screenshot(path, W, H, mode="cover", focus=(0.5, 0.5)):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if mode == "contain":
        bg = ImageOps.fit(im, (W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(min(W, H) / 30))
        bg = Image.blend(bg, Image.new("RGB", (W, H), (0, 0, 0)), 0.35)
        fg = ImageOps.contain(im, (W, H), Image.LANCZOS)
        bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
        return bg.convert("RGBA")
    return ImageOps.fit(im, (W, H), Image.LANCZOS, centering=focus).convert("RGBA")


def parse_size(s):
    if s.lower() in SIZES:
        return SIZES[s.lower()]
    w, h = s.lower().split("x")
    return int(w), int(h)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Frame a mod screenshot for XIV Mod Archive preview images.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("screenshot", nargs="?", help="input screenshot (png/jpg). Omit with --overlay-only")
    ap.add_argument("--title", help='mod name, e.g. "Lookout Scan"')
    ap.add_argument("--subtitle", default="", help='tagline, e.g. "Gear preview"')
    ap.add_argument("--version", default="", help='e.g. "v0.9"')
    ap.add_argument("--tags", default="", help='comma separated chips, e.g. "optional,cosmetic"')
    ap.add_argument("--label", default="", help='optional short chip such as "WIP", "NEW", or "UPDATE"')
    ap.add_argument("--creator", default="", help="optional name in the info strip; omitted when empty")
    ap.add_argument("--border-style", "--variant", dest="border_style", default="gold",
                    choices=sorted(VARIANTS), help="border / colour style")
    ap.add_argument("--logo", "--watermark", dest="logo", help="optional logo or watermark PNG")
    ap.add_argument("--placeholder", action="store_true", help="draw a generic LOGO placeholder when no --logo is given")
    ap.add_argument("--font-dir", help="optional folder of .ttf/.otf fonts to prefer")
    ap.add_argument("--size", default="xma", help="xma (1920x1080, default), 1440p, 4k, square, or WxH")
    ap.add_argument("--fit", default="cover", choices=["cover", "contain"],
                    help="cover = crop to fill (default); contain = whole shot on blurred backdrop")
    ap.add_argument("--focus", default="0.5,0.5", help="crop focus x,y in 0..1 for --fit cover (default centre)")
    ap.add_argument("--overlay-only", action="store_true", help="output just the transparent frame PNG")
    ap.add_argument("--svg", help="also write an editable SVG to this path")
    ap.add_argument("--jpg-quality", type=int, default=95, help="quality if --out ends in .jpg")
    ap.add_argument("--out", help="output file (default: <screenshot>_framed.png)")
    a = ap.parse_args(argv)

    if not a.screenshot and not a.overlay_only:
        ap.error("give a screenshot, or use --overlay-only")
    if a.logo and not os.path.exists(a.logo):
        ap.error(f"logo not found: {a.logo}")
    if a.screenshot and not os.path.exists(a.screenshot):
        ap.error(f"screenshot not found: {a.screenshot}")
    set_font_dirs(a.font_dir)
    W, H = parse_size(a.size)
    content = dict(title=a.title, subtitle=a.subtitle, version=a.version,
                   tags=[t for t in a.tags.split(",") if t.strip()], label=a.label,
                   creator=a.creator, logo=a.logo, placeholder=a.placeholder)
    if a.overlay_only and not a.title:
        content.update(title=None, subtitle="", version="", tags=[], label="", creator="")
    ops = build(W, H, a.border_style, content)
    frame = render_pil(W, H, a.border_style, ops)
    if a.overlay_only:
        out = a.out or f"overlay_{a.border_style}_{W}x{H}.png"
        out_dir = os.path.dirname(os.path.abspath(out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        frame.save(out)
    else:
        fx, fy = (float(z) for z in a.focus.split(","))
        img = fit_screenshot(a.screenshot, W, H, a.fit, (fx, fy))
        img.alpha_composite(frame)
        out = a.out or os.path.splitext(a.screenshot)[0] + "_framed.png"
        out_dir = os.path.dirname(os.path.abspath(out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        if out.lower().endswith((".jpg", ".jpeg")):
            img.convert("RGB").save(out, quality=a.jpg_quality, subsampling=0)
        else:
            img.convert("RGB").save(out)
    print("wrote", out)
    if a.svg:
        bgref = None if a.overlay_only else os.path.relpath(os.path.abspath(a.screenshot),
                                                             os.path.dirname(os.path.abspath(a.svg))).replace("\\", "/")
        svgdir = os.path.dirname(os.path.abspath(a.svg)) or "."
        os.makedirs(svgdir, exist_ok=True)
        for op in ops:
            if op["t"] == "image":
                op["href"] = os.path.relpath(os.path.abspath(op["path"]), svgdir).replace("\\", "/")
        with open(a.svg, "w", encoding="utf-8") as fh:
            fh.write(render_svg(W, H, a.border_style, ops, bgref))
        print("wrote", a.svg)


if __name__ == "__main__":
    main()
