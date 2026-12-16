#!/usr/bin/env python3
"""Edit one demo segment from an edit decision list (EDL): keep ranges joined by
straight cuts, eased camera zoom/pan, branded supers, and optional fades to/from
black. Also renders branded title and end cards with no source video.

The look (fonts, colors, layout, fps) comes from a brand file, by default
../assets/brand/mattermost.json. Fonts are bundled in ../assets/fonts (Special
Gothic and JetBrains Mono, both OFL), so this runs the same locally and in the
cloud. A super with "image", or a card with "text_image", uses a ready-made
transparent 1920x1080 PNG instead of drawn text.

Usage:
  python3 render_segment.py edl/seg1.json
  python3 render_segment.py edl/seg1.json --preview-only   # one contact sheet, no encode
  python3 render_segment.py edl/seg1.json --draft          # 1280x720, 30 fps, fast: <out>.draft.mp4

EDL schema (times in seconds; supers and camera use OUTPUT time):
{
  "out": "edit/01-skills.mp4",
  "size": [1920, 1080], "fps": 60, "crf": 16, "preset": "veryfast",   # fps defaults to the brand's
  "brand": "../assets/brand/mattermost.json",                          # optional override

  "source": "raw/seg1_take3.webm",        # omit for a card
  "frame": "teams",                       # optional: Microsoft Teams frame, "teams" (light) or
                                          # "teams-dark" to match a dark Mattermost theme
                                          # (2732x1536, Mattermost pane at 136,96, 2596x1440), or
                                          # {"image": "my-frame.png", "x":, "y":, "w":, "h":}
                                          # Camera keyframes then refer to the whole framed picture.
  "keep": [[2.4, 9.0], [11.0, 14.0], [14.2, 31.5, "whip"]],
                                          # source ranges. Joined with a straight cut by default
                                          # (same screen); add "whip" when the next range is a
                                          # different screen (chat -> board). Cut waits; don't speed up.
  "camera": [                              # keyframes, eased in-out, held after the last
    {"t": 0.0, "zoom": 1.0},               # wide to start
    {"t": 3.0, "zoom": 1.35, "cx": 0.30, "cy": 0.85},   # push in on the message box
    {"t": 10.5, "zoom": 1.25, "anchor": "left"},        # full page: keep its LEFT edge
    {"t": 14.0, "zoom": 1.3, "anchor": "bottom-right"}  # RHS reply box, pinned to the corner
  ],
  # Position: "anchor": center | top | bottom | left | right | top-left | top-right |
  # bottom-left | bottom-right. The anchored corner/edge stays fixed as the zoom changes.
  # Fine control: cx/cy = frame centre as a fraction (with center or an edge's free axis);
  # x/y = 0..1 pins left/top (0) or right/bottom (1). Missing fields carry over.
  # "ease": "linear" for constant speed.
  # Focus keyframes (preferred): {"t": 3.0, "focus": "composer", "level": "element"} frames a
  # mark saved during recording; a list ["reply", "prompt"] frames subject + context together.
  # level: establish (1.0) | region (1.2) | element (1.35); or "zoom". Optional "anchor", "pad".
  "marks": "seg1_meta.json",              # where focus names come from (lib.js mark())

  "supers": [                              # animated: wipe/rise in, ease out at "end"
    {"type": "lower_third", "label": "MATTERMOST AGENTS", "text": "Skills · Boards MCP",
     "start": 0.6, "end": 6.0},                                   # "·" gets yellow separators
    {"type": "tag", "text": "Fictional example", "start": 0, "end": 999, "position": "top_right"}
  ],                                       # or {"image": "overlay.png", ...} for a ready-made PNG
  "fade_in_black": 0.0, "fade_out_black": 0.0,

  "card": {                                   # use instead of "source"
    "type": "title", "duration": 6.0,
    "label": "MATTERMOST AGENTS",
    "headline": ["From outage review", "to tracked work"],     # last line in the accent color
    "subhead": "An example scenario of how it all works together.",
    "footer": "RECORDED ON A TEST SERVER. TEAM AND CUSTOMER ARE FICTIONAL."
  }
  # section break: {"type": "section", "duration": 3, "label": "Part", "number": "02",
  #   "headline": "Ambient replies", "subhead": "Optional one line."}
  # end card: {"type": "end", "duration": 8, "label": "WHAT YOU SAW",
  #   "headline": "Agents in Mattermost", "accent_words": 1,      # last N words in accent
  #   "items": ["Skills", "Boards MCP", ...],                    # numbered 01, 02 ... in 3 columns
  #   "availability": "On Hub today: ...", "cta": "Pin a skill and give it a try."}
}
"""
import argparse
import json
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BRAND = os.path.join(HERE, "..", "assets", "brand", "mattermost.json")
FONT_DIRS = [
    os.environ.get("DEMO_FONTS_DIR", ""),
    os.path.join(HERE, "..", "assets", "fonts"),
    os.path.expanduser("~/Library/Fonts"), "/Library/Fonts",
    "/System/Library/Fonts/Supplemental", os.path.expanduser("~/.fonts"),
    "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/opentype/inter", "/usr/share/fonts",
]
_warned = set()
_font_cache = {}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def find_file(names):
    """Find a font by file name in FONT_DIRS (and one level of subfolders). Matching ignores
    case and allows a prefix (e.g. an ID added to an attached file's name)."""
    want = [n.lower() for n in names]
    for d in FONT_DIRS:
        if not d or not os.path.isdir(d):
            continue
        cands = []
        for root, dirs, files in os.walk(d):
            cands += [os.path.join(root, f) for f in files]
            if root.count(os.sep) - d.rstrip(os.sep).count(os.sep) >= 1:
                dirs[:] = []
        for n in want:
            for c in cands:
                if os.path.basename(c).lower().endswith(n):
                    return c
    return None


class Brand:
    def __init__(self, path):
        self.data = json.load(open(path, encoding="utf-8"))
        self.c = {k: hex_rgb(v) for k, v in self.data["colors"].items()}

    def color(self, key):
        return self.c.get(key) or hex_rgb(key)

    def font(self, role, size):
        key = (role, int(size))
        if key in _font_cache:
            return _font_cache[key]
        spec = self.data["fonts"][role]
        p = find_file(spec["files"])
        if not p:
            p = find_file(spec.get("fallback", []))
            if role not in _warned:
                _warned.add(role)
                print(f"WARNING: brand font for '{role}' ({spec['files'][0]}) not found; using "
                      f"{os.path.basename(p) if p else 'PIL default'}. Set DEMO_FONTS_DIR.", file=sys.stderr)
        f = ImageFont.truetype(p, int(size)) if p else ImageFont.load_default()
        axes = spec.get("axes")
        if axes and p and p.endswith(tuple(spec["files"])):
            try:   # variable font: set axes in the font's own order (Special Gothic: wght, wdth)
                order = [a["name"].decode().lower() if isinstance(a["name"], bytes) else str(a["name"]).lower()
                         for a in f.get_variation_axes()]
                tag = {"weight": "wght", "width": "wdth"}
                f.set_variation_by_axes([axes.get(tag.get(n, n), a["default"])
                                         for n, a in zip(order, f.get_variation_axes())])
            except Exception as e:
                print(f"WARNING: couldn't set font axes for '{role}': {e}", file=sys.stderr)
        _font_cache[key] = f
        return f


def ease(u, mode):
    u = min(max(u, 0.0), 1.0)
    if mode == "linear":
        return u
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


# ---------- camera ----------

ANCHORS = {   # named anchor -> edge pins (x/y: 0 = left/top, 1 = right/bottom); None = use cx/cy
    "center": (None, None), "top": (None, 0), "bottom": (None, 1), "left": (0, None), "right": (1, None),
    "top-left": (0, 0), "top-right": (1, 0), "bottom-left": (0, 1), "bottom-right": (1, 1),
}


def expand_anchor(k):
    """Turn {"anchor": "bottom-right"} into edge pins. The anchored corner/edge stays fixed
    on screen as the zoom changes, so the push-in heads into that corner. With "center"
    (or an edge's free axis), cx/cy say where the centre of the frame sits (default 0.5)."""
    if "anchor" not in k:
        return k
    name = str(k["anchor"]).lower().replace("_", "-").replace(" ", "-")
    if name not in ANCHORS:
        raise ValueError(f"unknown anchor {k['anchor']!r}; use one of {', '.join(ANCHORS)}")
    ax, ay = ANCHORS[name]
    k = {kk: v for kk, v in k.items() if kk not in ("anchor", "x", "y")}
    if ax is None:
        k.setdefault("cx", 0.5)
    else:
        k.pop("cx", None); k["x"] = ax
    if ay is None:
        k.setdefault("cy", 0.5)
    else:
        k.pop("cy", None); k["y"] = ay
    return k


def normalize_keys(keys):
    out, prev = [], {"t": 0.0, "zoom": 1.0, "cx": 0.5, "cy": 0.5}
    for k in sorted((expand_anchor(k) for k in (keys or [{"t": 0, "zoom": 1}])), key=lambda k: k["t"]):
        cur = dict(prev)
        cur.update({k2: v for k2, v in k.items() if k2 != "ease"})
        # an explicit x/cx (y/cy) replaces the other axis mode
        if "x" in k:
            cur.pop("cx", None)
        if "cx" in k:
            cur.pop("x", None)
        if "y" in k:
            cur.pop("cy", None)
        if "cy" in k:
            cur.pop("y", None)
        cur["ease"] = k.get("ease", "inout")
        out.append(cur)
        prev = cur
    return out


def rect_for(key, W, H):
    z = max(1.0, float(key["zoom"]))
    w, h = W / z, H / z
    if "x" in key:
        left = key["x"] * (W - w)
    else:
        left = key["cx"] * W - w / 2
    if "y" in key:
        top = key["y"] * (H - h)
    else:
        top = key["cy"] * H - h / 2
    left = min(max(left, 0.0), W - w)
    top = min(max(top, 0.0), H - h)
    return left, top, w


def camera_at(keys, t, W, H):
    if t <= keys[0]["t"]:
        return rect_for(keys[0], W, H)
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t <= b["t"]:
            u = ease((t - a["t"]) / max(1e-6, b["t"] - a["t"]), b["ease"])
            ra, rb = rect_for(a, W, H), rect_for(b, W, H)
            return tuple(x + (y - x) * u for x, y in zip(ra, rb))
    return rect_for(keys[-1], W, H)


def render_view(frame, rect, OW, OH):
    """Crop rect (left, top, width) at sub-pixel precision and scale to OWxOH,
    using area resampling for the downscale so UI text stays crisp."""
    H, W = frame.shape[:2]
    left, top, w = rect
    s = OW / w  # output pixels per source pixel
    if s < 1.0:
        sw, sh = max(1, int(round(W * s))), max(1, int(round(H * s)))
        small = cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA)
        fx, fy = sw / W, sh / H
        M = np.float32([[s / fx, 0, -left * s], [0, s / fy, -top * s]])
        # map from small-frame coords: x_out = (x_small / fx) * s - left * s
        return cv2.warpAffine(small, M, (OW, OH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    M = np.float32([[s, 0, -left * s], [0, s, -top * s]])
    return cv2.warpAffine(frame, M, (OW, OH), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


# ---------- supers & cards: layers with subtle motion ----------

def text_tracked(d, xy, s, font, fill, tracking=0.0):
    """Draw text on a baseline (anchor 'ls') with letter-spacing; returns the advance."""
    x, y = xy
    if not tracking:
        d.text((x, y), s, font=font, fill=fill, anchor="ls")
        return d.textlength(s, font=font)
    for ch in s:
        d.text((x, y), ch, font=font, fill=fill, anchor="ls")
        x += d.textlength(ch, font=font) + tracking
    return x - xy[0] - tracking


def measure_tracked(font, s, tracking=0.0):
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    if not tracking:
        return d.textlength(s, font=font)
    return sum(d.textlength(ch, font=font) + tracking for ch in s) - tracking


def ease_out(u):
    u = min(max(u, 0.0), 1.0)
    return 1 - (1 - u) ** 3


class Layer:
    """A cropped RGBA element at (x, y) with an entrance: 'rise' (fade + move up),
    'wipe' (revealed left to right), or 'fade'."""

    def __init__(self, img, x, y, delay=0.0, kind="rise", rise=None):
        a = np.asarray(img.convert("RGBA")).astype(np.float32)
        self.rgba = a
        self.x, self.y, self.delay, self.kind, self.rise = x, y, delay, kind, rise
        self.h, self.w = a.shape[:2]


def rich_layer(segments, x, baseline, delay=0.0, kind="rise", rise=None):
    """One line made of (text, font, rgb, tracking) segments, e.g. white + yellow words."""
    fonts = [f for _, f, _, _ in segments]
    asc = max(f.getmetrics()[0] for f in fonts)
    desc = max(f.getmetrics()[1] for f in fonts)
    w = int(sum(measure_tracked(f, s, tr) for s, f, _, tr in segments)) + 12
    img = Image.new("RGBA", (w + 12, asc + desc + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = 6
    for s, f, rgb, tr in segments:
        cx += text_tracked(d, (cx, 6 + asc), s, f, tuple(rgb) + (255,), tr)
    return Layer(img, x - 6, baseline - asc - 6, delay, kind, rise)


def rect_layer(w, h, rgba, x, y, delay=0.0, kind="wipe"):
    img = Image.new("RGBA", (max(1, int(w)), max(1, int(h))), rgba)
    return Layer(img, x, y, delay, kind)


def image_layer(path, OW, OH, delay=0.0, kind="rise"):
    img = Image.open(path).convert("RGBA")
    if img.size != (OW, OH):
        img = img.resize((OW, OH), Image.LANCZOS)
    box = img.getbbox() or (0, 0, 1, 1)
    return Layer(img.crop(box), box[0], box[1], delay, kind)


def composite_layer(frame, L, alpha, dx=0.0, dy=0.0, wipe=1.0):
    if alpha <= 0.002 or wipe <= 0:
        return
    src = L.rgba
    if wipe < 1.0:
        src = src[:, :max(1, int(L.w * wipe))]
    fx, fy = L.x + dx, L.y + dy
    ix, iy = int(np.floor(fx)), int(np.floor(fy))
    rx, ry = fx - ix, fy - iy
    if rx > 1e-3 or ry > 1e-3:   # sub-pixel shift keeps slow moves smooth
        M = np.float32([[1, 0, rx], [0, 1, ry]])
        src = cv2.warpAffine(src, M, (src.shape[1] + 1, src.shape[0] + 1), flags=cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    H, W = frame.shape[:2]
    h, w = src.shape[:2]
    x0, y0, x1, y1 = max(ix, 0), max(iy, 0), min(ix + w, W), min(iy + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    s = src[y0 - iy:y1 - iy, x0 - ix:x1 - ix]
    a = s[..., 3:] / 255.0 * alpha
    frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - a) + s[..., :3] * a


def draw_layers(frame, layers, t, M, dur=None):
    """Draw layers at local time t. With dur, layers also ease out over the last exit_seconds."""
    reveal, rise_px = M.get("reveal_seconds", 0.6), M.get("rise_px", 14)
    wipe_s, ex, shift = M.get("lower_third_wipe_seconds", 0.45), M.get("exit_seconds", 0.35), M.get("exit_shift_px", 10)
    out_a, out_dx = 1.0, 0.0
    if dur is not None and t > dur - ex:
        q = min(1.0, (t - (dur - ex)) / ex)
        q = q ** 2
        out_a, out_dx = 1 - q, -shift * q
    for L in layers:
        lt = t - L.delay
        if lt <= 0:
            continue
        if L.kind == "wipe":
            p = ease_out(lt / wipe_s)
            composite_layer(frame, L, out_a, dx=out_dx, wipe=p)
        else:
            p = ease_out(lt / reveal)
            r = rise_px if L.rise is None else L.rise
            dy = (1 - p) * r if L.kind == "rise" else 0.0
            composite_layer(frame, L, p * out_a, dx=out_dx, dy=dy)


def glow_panel(w, h, B, alpha, strength):
    """#0D0E1A panel with a soft blue glow from the left edge."""
    xs = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    g = (np.clip(1 - xs / 0.8, 0, 1) ** 1.8 * strength)[..., None]
    base, blue = np.array(B.color("background"), np.float32), np.array(B.color("glow"), np.float32)
    rgb = np.broadcast_to(base * (1 - g) + blue * g, (h, w, 3))
    a = np.full((h, w, 1), alpha, np.float32)
    return Image.fromarray(np.concatenate([rgb, a], -1).astype(np.uint8), "RGBA")


def lower_third_layers(sup, OW, OH, B, k):
    L = B.data["lower_third"]
    text = sup.get("text") or sup.get("title", "")
    label = sup.get("label", B.data.get("default_label", "")).upper()
    fl = B.font(L["label"]["font"], L["label"]["size"] * k)
    fm = B.font(L["text"]["font"], L["text"]["size"] * k)
    parts = [p.strip() for p in text.split("·")] if text else []
    sep = L.get("separator", "  ·  ")
    tc, sc = B.color(L["text"]["color"]), B.color(L.get("separator_color", "accent"))
    segs = []
    for i, p in enumerate(parts):
        segs.append((p, fm, tc, 0))
        if i < len(parts) - 1:
            segs.append((sep, fm, sc, 0))
    tw = sum(measure_tracked(f, s, tr) for s, f, _, tr in segs)
    lw = measure_tracked(fl, label, L["label"]["tracking"] * k) if label else 0
    pad, bar = L["pad_x"] * k, max(2, int(L["accent_bar"] * k))
    h = int(L["height"] * k if label else L["height"] * k * 0.73)
    w = int(max(tw, lw) + pad * 2 + 10 * k)
    x, y = int(L["x"] * k), int(OH - L["bottom"] * k - h)
    panel = glow_panel(w, h, B, L["panel_alpha"], L["glow_strength"])
    d = ImageDraw.Draw(panel)
    d.rectangle([0, 0, w - 1, h - 1], outline=(255, 255, 255, L["outline_alpha"]), width=1)
    d.rectangle([0, 0, bar, h], fill=B.color("accent") + (255,))
    layers = [Layer(panel, x, y, 0.0, "wipe")]
    tx = x + pad + 10 * k
    small = B.data.get("motion", {}).get("rise_px", 14) * 0.6
    if label:
        layers.append(rich_layer([(label, fl, B.color(L["label"]["color"]), L["label"]["tracking"] * k)],
                                 tx, y + 34 * k, 0.18, rise=small))
        ty = y + 84 * k
    else:
        ty = y + h / 2 + 15 * k
    if segs:
        layers.append(rich_layer(segs, tx, ty, 0.26, rise=small))
    return layers


def tag_layers(sup, OW, OH, B, k):
    T = B.data["tag"]
    text = sup.get("text", "Fictional example").upper()
    f = B.font(T["font"], T["size"] * k)
    tw = measure_tracked(f, text, T["tracking"] * k)
    px, py, bar = T["pad_x"] * k, T["pad_y"] * k, max(2, int(T["accent_bar"] * k))
    asc, _ = f.getmetrics()
    bw, bh = int(tw + px * 2 + bar), int(asc + py * 2)
    m = int(T["margin"] * k)
    pos = sup.get("position", "top_right")
    x0 = OW - m - bw if "right" in pos else m
    y0 = m if "top" in pos else OH - m - bh
    img = glow_panel(bw, bh, B, T["panel_alpha"], 0.12)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, bw - 1, bh - 1], outline=(255, 255, 255, 34), width=1)
    d.rectangle([0, 0, bar, bh], fill=B.color("accent") + (255,))
    text_tracked(d, (bar + px, py + asc), text, f, B.color(T["color"]) + (255,), T["tracking"] * k)
    return [Layer(img, x0, y0, 0.0, "wipe")]


def card_background(OW, OH, B, seed=3):
    fx = B.data["card"].get("background_fx", {})
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:OH, 0:OW].astype(np.float32)
    img = np.ones((OH, OW, 3), np.float32) * np.array(B.color("background"), np.float32)
    if fx.get("glow", True):
        def glow(cx, cy, rx, ry, a):
            dd = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
            return np.clip(1 - dd / 0.7, 0, 1) ** 1.6 * a
        g = glow(OW * .5, OH * .46, OW * .95, OH * .9, .16) + glow(OW * .78, OH * .08, OW * .7, OH * .8, .14)
        img = img * (1 - g[..., None]) + np.array(B.color("glow"), np.float32) * g[..., None]
    if fx.get("contours", True):   # faint topographic lines, as on mattermost.com
        f = rng.standard_normal((max(2, OH // 16), max(2, OW // 16))).astype(np.float32)
        f = cv2.GaussianBlur(f, (0, 0), 6)
        f = cv2.resize(f, (OW, OH), interpolation=cv2.INTER_CUBIC)
        f = (f - f.min()) / (f.max() - f.min() + 1e-6) * 18
        frac = np.abs(f - np.round(f))
        lines = np.clip(1 - frac / 0.035, 0, 1)
        fade = np.clip(1 - np.abs(yy / OH - .35) / .9, 0, 1) * np.clip(xx / OW + .2, 0, 1)
        img += (lines * fade * 10)[..., None]
    if fx.get("grain", True):
        img += rng.normal(0, 3.2, (OH, OW, 1)).astype(np.float32)
    return np.clip(img, 0, 255).astype(np.float32)


class MovingBackground:
    """Card background with a slow push-in and drift over the card's duration."""

    def __init__(self, OW, OH, B, seed, dur):
        M = B.data.get("motion", {})
        self.zoom, self.drift = M.get("card_bg_zoom", 0.04), M.get("card_bg_drift_px", 18) * OH / 1080
        self.m = int(self.drift + 4)
        self.bg = card_background(OW + 2 * self.m, OH + 2 * self.m, B, seed)
        self.OW, self.OH, self.dur = OW, OH, max(dur, 0.1)

    def at(self, t):
        u = min(max(t / self.dur, 0), 1)
        s = 1 + self.zoom * u
        cx = self.bg.shape[1] / 2 + self.drift * (u - 0.5)
        cy = self.bg.shape[0] / 2
        M = np.float32([[s, 0, self.OW / 2 - cx * s], [0, s, self.OH / 2 - cy * s]])
        return cv2.warpAffine(self.bg, M, (self.OW, self.OH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def card_layers(card, OW, OH, B, k, rp=lambda p: p):
    C = B.data["card"]
    M = B.data.get("motion", {})
    stg = M.get("stagger_seconds", 0.12)
    kind = card.get("type", "title")
    L = C["left"] * k
    layers, n = [], 0

    if card.get("text_image"):
        return [image_layer(rp(card["text_image"]), OW, OH, 0.2)]

    def nxt(step=1.0):
        nonlocal n
        d = 0.2 + n * stg
        n += step
        return d

    def F(spec):
        return B.font(spec["font"], spec["size"] * k)

    def line(role_spec, s, x, baseline, color=None, delay=None):
        layers.append(rich_layer([(s, F(role_spec), B.color(color or role_spec.get("color", "text")),
                                   role_spec.get("tracking", 0) * k)], x, baseline, nxt() if delay is None else delay))

    def wrap(spec, s, maxw):
        f = F(spec)
        out, cur = [], ""
        for w in s.split():
            t = (cur + " " + w).strip()
            if cur and measure_tracked(f, t, spec.get("tracking", 0) * k) > maxw:
                out.append(cur); cur = w
            else:
                cur = t
        return out + ([cur] if cur else []), spec["size"] * k * 1.25

    rule = B.color("rule") + (255,)
    if kind == "title":
        lines = card.get("headline") or [card.get("title", "")]
        if isinstance(lines, str):
            lines = [lines]
        if card.get("label"):
            line(C["label"], card["label"].upper(), L, 330 * k)
        y = 492 * k
        for i, ln in enumerate(lines):
            last = i == len(lines) - 1 and len(lines) > 1
            line(C["headline"], ln, L, y, C["headline"]["accent_color"] if last else None)
            y += 155 * k
        sub = card.get("subhead") or card.get("subtitle")
        if sub:
            sl, lh = wrap(C["subhead"], sub, OW - 2 * L)
            for j, ln in enumerate(sl):
                line(C["subhead"], ln, L, y - 155 * k + 99 * k + j * lh)
        if card.get("footer"):
            layers.append(rect_layer(OW - 2 * L, max(1, 1.4 * k), rule, L, 907 * k, nxt()))
            line(C["footer"], card["footer"].upper(), L, 963 * k)

    elif kind == "section":
        S = C.get("section", {})
        bar = S.get("bar", {"width": 96, "height": 6})
        layers.append(rect_layer(bar["width"] * k, bar["height"] * k, B.color("accent") + (255,), L, 400 * k, nxt()))
        num = " ".join(x for x in [card.get("label", "Part"), str(card.get("number", ""))] if x).upper()
        line(S.get("number", C["label"]), num, L, 470 * k)
        hl = card.get("headline", "")
        hs = dict(C["headline"]); hs.update(S.get("headline", {}))
        hl_lines, hlh = wrap(hs, hl, OW - 2 * L)
        y = 470 * k + hs["size"] * k * 1.05
        for ln in hl_lines:
            line(hs, ln, L, y)
            y += hs["size"] * k * 1.0
        if card.get("subhead"):
            ss = dict(C["subhead"]); ss.update(S.get("subhead", {}))
            sl, lh = wrap(ss, card["subhead"], OW - 2 * L)
            y += 10 * k
            for ln in sl:
                line(ss, ln, L, y)
                y += lh

    else:  # end card
        if card.get("label"):
            line(C["label"], card["label"].upper(), L, 232 * k)
        words = card.get("headline", "").split()
        n_acc = int(card.get("accent_words", 1)) if len(words) > 1 else 0
        spec = dict(C["headline"]); spec.update(C.get("end_headline", {}))
        fh, tr = F(spec), spec.get("tracking", 0) * k
        plain, acc = " ".join(words[:len(words) - n_acc]), " ".join(words[len(words) - n_acc:])
        segs = ([(plain + " ", fh, B.color(spec["color"]), tr)] if plain else []) + \
               ([(acc, fh, B.color(spec["accent_color"]), tr)] if acc else [])
        layers.append(rich_layer(segs, L, 365 * k, nxt()))
        items = card.get("items", [])
        cols = int(card.get("columns", 3))
        colw = (OW - 2 * L) / cols
        for i, it in enumerate(items):
            c, r = i % cols, i // cols
            x, y = L + c * colw, 478 * k + r * 91 * k
            d0 = nxt(0.5)
            layers.append(rect_layer(colw * 0.9, max(1, 1.4 * k), rule, x, y, d0))
            layers.append(rich_layer([(f"{i + 1:02d}", F(C["item_num"]), B.color(C["item_num"]["color"]), C["item_num"].get("tracking", 0) * k),
                                      ("   ", F(C["item"]), (0, 0, 0), 0),
                                      (it, F(C["item"]), B.color(C["item"]["color"]), 0)], x, y + 56 * k, d0 + 0.05))
        rows = (len(items) + cols - 1) // cols
        y = 478 * k + rows * 91 * k + 70 * k
        if card.get("availability"):
            y = max(y, 822 * k)
            al, lh = wrap(C["subhead"], card["availability"], OW - 2 * L)
            for ln in al:
                line(C["subhead"], ln, L, y)
                y += lh
            y += 92 * k - lh
        if card.get("cta"):
            line(C["cta"], card["cta"], L, max(y, 914 * k))
    return layers


def build_supers(sups, OW, OH, B, rp=lambda p: p):
    k = OH / 1080.0
    out = []
    for s in sups or []:
        kind = s.get("type", "lower_third")
        if s.get("image"):
            layers = [image_layer(rp(s["image"]), OW, OH)]
        elif kind in ("tag", "label"):
            layers = tag_layers(s, OW, OH, B, k)
        else:
            layers = lower_third_layers(s, OW, OH, B, k)
        out.append((s, layers))
    return out


def apply_supers(frame, supers, t, B):
    M = B.data.get("motion", {})
    f = frame.astype(np.float32)
    for s, layers in supers:
        st, en = s.get("start", 0), s.get("end", 1e9)
        if st <= t <= en:
            draw_layers(f, layers, t - st, M, dur=en - st)
    return np.clip(f, 0, 255).astype(np.uint8)


# ---------- io ----------

def probe(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=p=0", path]).decode().strip()
    w, h = out.split("\n")[0].split(",")[:2]
    return int(w), int(h)


def source_reader(src, keep, fps, W, H):
    if keep:
        parts, labels = [], []
        for i, (a, b) in enumerate(keep):
            parts.append(f"[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS,fps={fps}[k{i}]")
            labels.append(f"[k{i}]")
        fc = ";".join(parts) + ";" + "".join(labels) + f"concat=n={len(keep)}:v=1:a=0,format=rgb24[v]"
    else:
        fc = f"[0:v]fps={fps},format=rgb24[v]"
    cmd = ["ffmpeg", "-v", "error", "-i", src, "-filter_complex", fc, "-map", "[v]",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = W * H * 3
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    p.wait()


def parse_keep(keep):
    """keep entries: [in, out] or [in, out, "whip"|"cut"] or {"in":, "out":, "transition":}.
    The transition says how a range joins the one before it."""
    out = []
    for e in keep or []:
        if isinstance(e, dict):
            out.append((float(e["in"]), float(e["out"]), e.get("transition", "cut")))
        else:
            out.append((float(e[0]), float(e[1]), e[2] if len(e) > 2 else "cut"))
    return out


def whip_frames(A, B, fps, sub=16):
    """Whip pan from frames A to frames B (equal-length lists, output size): B slides in from
    the right with ease-in-out, each frame averaging `sub` sub-frame positions for real motion blur."""
    n = len(A)
    OH, OW = A[0].shape[:2]
    out = []
    for i in range(n):
        acc = np.zeros((OH, OW, 3), np.uint32)
        for j in range(sub):
            e = ease((i + (j + .5) / sub) / n, "inout")
            sh = int(round(e * OW))
            if sh <= 0:
                acc += A[i]
            elif sh >= OW:
                acc += B[i]
            else:
                acc[:, :OW - sh] += A[i][:, sh:]
                acc[:, OW - sh:] += B[i][:, :sh]
        out.append((acc // sub).astype(np.uint8))
    return out


class Frame:
    """A desktop frame (e.g. Microsoft Teams) with a transparent pane the recording sits in."""

    def __init__(self, path, x, y, w=None, h=None):
        img = np.asarray(Image.open(path).convert("RGBA"))
        self.rgb = img[..., :3].copy()
        self.x, self.y = int(x), int(y)
        self.w = int(w) if w else self.rgb.shape[1] - self.x
        self.h = int(h) if h else self.rgb.shape[0] - self.y
        self.H, self.W = self.rgb.shape[:2]

    def place(self, fr):
        if fr.shape[1] != self.w or fr.shape[0] != self.h:
            fr = cv2.resize(fr, (self.w, self.h), interpolation=cv2.INTER_AREA)
        out = self.rgb.copy()
        out[self.y:self.y + self.h, self.x:self.x + self.w] = fr
        return out


def segment_frames(src, ranges, fps, W, H, keys, OW, OH, whip_s, frame=None):
    """Output frames (camera applied) for the kept ranges. Straight cuts by default; a range
    marked "whip" overlaps the previous one by whip_s and joins with a whip pan. With a frame,
    each source frame is placed in the frame's pane first, so the camera moves both together."""
    SW, SH = W, H
    if frame:
        W, H = frame.W, frame.H
    N = max(2, int(round(whip_s * fps)))
    t_out = 0
    held = []                                  # previous range's last N frames, for a whip
    for ri, (a, b, _) in enumerate(ranges):
        whip_in = ri > 0 and ranges[ri][2] == "whip"
        whip_out = ri + 1 < len(ranges) and ranges[ri + 1][2] == "whip"
        count = int(round((b - a) * fps))
        head = []
        for fi, fr in enumerate(source_reader(src, [[a, b]], fps, SW, SH)):
            if fi >= count:
                break
            if frame:
                fr = frame.place(fr)
            if whip_in and fi < N:
                tc = t_out + fi                      # whip frames are output from t_out on
            elif whip_out and fi >= count - N:
                tc = t_out + fi - (count - N)        # held frames land where the whip will be
            else:
                tc = t_out
            view = render_view(fr, camera_at(keys, tc / fps, W, H), OW, OH)
            if whip_in and fi < N:
                head.append(view)
                if len(head) == N or fi == count - 1:
                    for wf in whip_frames(held[-len(head):], head, fps):
                        yield wf
                        t_out += 1
                continue
            if whip_out and fi >= count - N:
                held.append(view)
                continue
            yield view
            t_out += 1
        if not whip_out:
            held = []
        else:
            held = held[-N:]


def segment_duration(ranges, whip_s, fps):
    N = max(2, int(round(whip_s * fps)))
    total = sum(int(round((b - a) * fps)) for a, b, _ in ranges)
    total -= N * sum(1 for _, _, tr in ranges[1:] if tr == "whip")
    return total / fps


# ---------- focus keyframes: frame a marked element by the composition rules ----------

ZOOM_LEVELS = {"establish": 1.0, "region": 1.2, "element": 1.35}


def load_marks(spec, rp):
    """Marks from the take's meta file (scripts/record/lib.js mark()) or an inline list."""
    if not spec:
        return [], None
    if isinstance(spec, str):
        meta = json.load(open(rp(spec), encoding="utf-8"))
        return meta.get("marks", []), meta.get("videoSize")
    return list(spec), None


def resolve_focus(keys, marks, vsize, SW, SH, frame, supers):
    """Replace {"focus": ...} keyframes with explicit zoom and position.
    focus: a mark name, or a list (subject + context, framed together).
    level: establish | region | element (default element), or an explicit "zoom".
    anchor: optional; otherwise the frame snaps to an edge/corner the subject is near,
    or centres on it, and stays clear of an active lower third."""
    if not keys:
        return keys
    sx = SW / vsize["width"] if vsize else 1.0
    sy = SH / vsize["height"] if vsize else 1.0
    ox, oy = (frame.x, frame.y) if frame else (0, 0)
    W, H = (frame.W, frame.H) if frame else (SW, SH)
    if frame:
        sx *= frame.w / SW
        sy *= frame.h / SH
    out = []
    for k in keys:
        if "focus" not in k:
            out.append(k)
            continue
        names = k["focus"] if isinstance(k["focus"], list) else [k["focus"]]
        boxes = []
        for n in names:
            found = [m for m in marks if m["name"] == n]
            if not found:
                raise ValueError(f"focus: no mark named {n!r} (marks: {sorted({m['name'] for m in marks})})")
            x, y, w, h = found[-1]["box"]
            boxes.append((ox + x * sx, oy + y * sy, ox + (x + w) * sx, oy + (y + h) * sy))
        bx0, by0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        bx1, by1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
        pad = float(k.get("pad", 0.03)) * W
        want = float(k.get("zoom", ZOOM_LEVELS.get(k.get("level", "element"), 1.35)))
        fit = min(W / max(1, bx1 - bx0 + 2 * pad), H / max(1, by1 - by0 + 2 * pad))
        z = max(1.0, min(want, fit, 1.4))
        w, h = W / z, H / z
        t = float(k["t"])
        lt_on = any(sp.get("type", "lower_third") == "lower_third" and sp.get("start", 0) <= t <= sp.get("end", 1e9)
                    for sp, _ in (supers or []))
        new = {kk: v for kk, v in k.items() if kk not in ("focus", "level", "pad", "anchor", "zoom")}
        new["zoom"] = round(z, 3)
        how = []
        if k.get("anchor"):
            new.update({kk: v for kk, v in expand_anchor({"anchor": k["anchor"]}).items() if kk in ("x", "y")})
            if "x" not in new:
                new["cx"] = (bx0 + bx1) / 2 / W
            if "y" not in new:
                new["cy"] = (by0 + by1) / 2 / H
            how.append(f"anchor {k['anchor']}")
        else:
            near_l, near_r = bx0 < 0.08 * W, bx1 > 0.92 * W
            near_t, near_b = by0 < 0.10 * H, by1 > 0.90 * H
            if near_l != near_r:
                new["x"] = 0 if near_l else 1
            else:
                new["cx"] = (bx0 + bx1) / 2 / W
            if near_t != near_b:
                new["y"] = 0 if near_t else 1
            else:
                top = min(max((by0 + by1) / 2 - h / 2, 0), H - h)
                if lt_on:   # keep the subject above the lower third (bottom ~22% of the frame)
                    top = min(max(top, by1 + pad - 0.78 * h), H - h)
                new["cy"] = (top + h / 2) / H
            how.append({(None, None): "centre"}.get((new.get("x"), new.get("y")),
                       "snap " + "-".join(filter(None, [{0: "top", 1: "bottom"}.get(new.get("y")),
                                                         {0: "left", 1: "right"}.get(new.get("x"))]))))
        left, top, cw = rect_for(new, W, H)
        ch = cw * H / W
        warn = ""
        if bx0 < left - 1 or by0 < top - 1 or bx1 > left + cw + 1 or by1 > top + ch + 1:
            warn = "  WARNING: subject doesn't fully fit; lower the zoom or change the anchor"
        elif lt_on and by1 > top + 0.78 * ch:
            warn = "  WARNING: subject sits under the lower third; move the super or the camera"
        print(f"focus {'+'.join(names)} @ {t:.2f}s -> zoom {z:.2f}, {', '.join(how)}{warn}")
        out.append(new)
    return out


def write_sheet(items, path, B, tile_w=640, cols=3):
    """Labelled grid of preview frames: one image to look at instead of one per frame."""
    th = tile_w * 9 // 16
    lh = 24
    rows = (len(items) + cols - 1) // cols
    cols = min(cols, len(items))
    sheet = Image.new("RGB", (cols * tile_w + (cols - 1) * 4, rows * (th + lh) + (rows - 1) * 4), (13, 14, 26))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(os.path.join(HERE, "..", "assets", "fonts", "JetBrainsMono-Medium.ttf"), 14)
    except OSError:
        font = ImageFont.load_default()
    for n, (t, lab, img) in enumerate(sorted(items, key=lambda x: x[0])):
        x, y = (n % cols) * (tile_w + 4), (n // cols) * (th + lh + 4)
        sheet.paste(Image.fromarray(img).resize((tile_w, th), Image.LANCZOS), (x, y + lh))
        d.text((x + 6, y + 4), f"{t:6.2f}s  {lab}", fill=(242, 243, 245), font=font)
    sheet.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edl")
    ap.add_argument("--preview-only", action="store_true",
                    help="write one contact sheet (<out>_plan.png): 6 frames spread out plus every camera keyframe; no encode")
    ap.add_argument("--frames", action="store_true", help="with --preview-only, also write each frame as a full-size PNG")
    ap.add_argument("--draft", action="store_true", help="1280x720 at 30 fps, fast encode, to <out>.draft.mp4")
    args = ap.parse_args()
    edl = json.load(open(args.edl, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(args.edl))

    def rp(p):
        return p if os.path.isabs(p) else os.path.normpath(os.path.join(base, p))

    OW, OH = edl.get("size", [1920, 1080])
    B = Brand(rp(edl["brand"]) if edl.get("brand") else DEFAULT_BRAND)
    fps = edl.get("fps", B.data.get("motion", {}).get("fps", 60))
    out = rp(edl["out"])
    if args.draft:      # same edit, a third of the pixels and half the frames
        OW, OH, fps = OW * 2 // 3, OH * 2 // 3, 30
        out = os.path.splitext(out)[0] + ".draft.mp4"
        edl["preset"], edl["crf"] = "veryfast", 24
    os.makedirs(os.path.dirname(out), exist_ok=True)
    supers = build_supers(edl.get("supers"), OW, OH, B, rp)
    fin, fout = float(edl.get("fade_in_black", 0)), float(edl.get("fade_out_black", 0))

    if "card" in edl:
        card = edl["card"]
        dur = float(card.get("duration", 5))
        cf = float(B.data.get("motion", {}).get("card_fade_seconds", 0.6))
        # title cards fade up from black, end cards fade out to black; the whip handles the other side
        kind = card.get("type", "title")
        fin = fin or float(card.get("fade_in", cf if kind == "title" else 0))
        fout = fout or float(card.get("fade_out", cf if kind == "end" else 0))
        seed = card.get("seed", {"title": 3, "end": 7, "section": 11}.get(kind, 3))
        bgm = MovingBackground(OW, OH, B, seed, dur)
        clayers = card_layers(card, OW, OH, B, OH / 1080.0, rp)
        motion = B.data.get("motion", {})
        total = int(round(dur * fps))

        def card_frames():
            for fi in range(total):
                t = fi / fps
                f = bgm.at(t)
                draw_layers(f, clayers, t, motion)     # cards don't exit: the whip or fade does
                yield np.clip(f, 0, 255).astype(np.uint8)
        frames = card_frames()
        keys, W, H = None, OW, OH
    else:
        src = rp(edl["source"])
        W, H = probe(src)
        ranges = parse_keep(edl.get("keep"))
        if not ranges:
            ranges = [(0.0, float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                                            "-of", "csv=p=0", src]).decode().strip()), "cut")]
        whip_s = float(B.data.get("motion", {}).get("whip_seconds", 0.3))
        dur = segment_duration(ranges, whip_s, fps)
        total = int(round(dur * fps))
        frame = None
        if edl.get("frame"):
            fd = edl["frame"]
            if isinstance(fd, str):   # built-in frames: "teams" / "teams-light", "teams-dark"
                theme = "dark" if fd.endswith("dark") else "light"
                fd = {"image": os.path.join(HERE, "..", "assets", f"teams-frame-{theme}-2732x1536.png"),
                      "x": 136, "y": 96, "w": 2596, "h": 1440}
            frame = Frame(rp(fd["image"]), fd.get("x", 0), fd.get("y", 0), fd.get("w"), fd.get("h"))
        marks, vsize = load_marks(edl.get("marks"), rp)
        keys = normalize_keys(resolve_focus(edl.get("camera"), marks, vsize, W, H, frame, supers))
        frames = segment_frames(src, ranges, fps, W, H, keys, OW, OH, whip_s, frame)

    preview_at = None
    labels = {}
    if args.preview_only:
        d = dur or 10
        preview_at = {int(round(d * f * fps)) for f in (0.02, 0.2, 0.4, 0.6, 0.8, 0.97)}
        # plus every camera keyframe, where each framing decision lands (labelled on the sheet)
        if "card" not in edl:
            for kf in edl.get("camera", []):
                fi = min(int(round(float(kf["t"]) * fps)), max(0, int(d * fps) - 1))
                preview_at.add(fi)
                what = kf.get("focus") or kf.get("anchor") or f"zoom {kf.get('zoom', '')}"
                labels[fi] = ("+".join(what) if isinstance(what, list) else str(what)) + (f" ({kf['level']})" if kf.get("level") else "")
        sheet = []

    enc = None
    if not args.preview_only:
        enc = subprocess.Popen([
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{OW}x{OH}", "-r", str(fps), "-i", "-",
            "-c:v", "libx264", "-preset", edl.get("preset", "veryfast"), "-crf", str(edl.get("crf", 16)),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)

    i = 0
    for fr in frames:
        t = i / fps
        if preview_at is not None and i not in preview_at:
            i += 1
            continue
        img = fr                                       # cards and segment frames arrive at output size
        img = apply_supers(img, supers, t, B) if supers else img
        if fin and t < fin:
            img = (img.astype(np.float32) * (t / fin)).astype(np.uint8)
        if fout and total and t > total / fps - fout:
            img = (img.astype(np.float32) * max(0.0, (total / fps - t) / fout)).astype(np.uint8)
        if enc:
            enc.stdin.write(np.ascontiguousarray(img).tobytes())
        else:
            sheet.append((t, labels.get(i, ""), img))
            if args.frames:
                p = os.path.splitext(out)[0] + f"_plan_{t:06.2f}.png"
                cv2.imwrite(p, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
        i += 1

    if preview_at is not None and sheet:
        p = os.path.splitext(out)[0] + "_plan.png"
        write_sheet(sheet, p, B)
        print(f"preview sheet: {p} ({len(sheet)} frames)")

    if enc:
        enc.stdin.close()
        enc.wait()
        if enc.returncode:
            sys.exit(enc.returncode)
        print(f"Rendered {out}: {i} frames, {i / fps:.2f}s")


if __name__ == "__main__":
    main()
