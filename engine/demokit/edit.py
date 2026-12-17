"""Builds the finished video from a recorded take, in the house look (engine/brand): animated brand
cards, stage footage with eased camera moves, lower thirds and tags, whip pans between segments,
narration and captions.

Writes <demo>/out/final/: <slug>-<height>p.mp4 (the master, at the stage screen size),
<slug>-1080p.mp4 (+ sidecar .srt), <slug>-1080p-captions.mp4 (burned in) and <slug>-thumbnail.png.
A draft writes only <slug>-draft.mp4 (720p, 30 fps) for a quick review.
"""
import copy
import glob
import json
import os
import re
import subprocess
import sys
from collections import deque
from pathlib import Path

import numpy as np

BRAND = Path(__file__).resolve().parents[1] / "brand"
sys.path.insert(0, str(BRAND / "scripts"))
import render_segment as rs  # noqa: E402  vendored from the product-demo skill; see engine/brand/README.md

CAPTURE_FPS = 30      # the director's x11grab rate
FPS, DRAFT_FPS = 60, 30
CARD_PAD = 1.4        # card holds this long past its narration
NARRATION_LEAD = 0.5  # narration starts this long into a card
ZOOM_RAMP = 0.9
CLIP_HEAD, CLIP_TAIL = 0.6, 0.4
SUPER_IN, SUPER_HOLD, SUPER_MIN = 0.6, 4.5, 2.0
CAPTION_STYLE = ("FontName=Noto Sans,FontSize=15,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,"
                 "BorderStyle=1,Outline=1.6,Shadow=0.8,MarginV=28")


def ff(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, args)], check=True)


def brand():
    return rs.Brand(str(BRAND / "assets" / "brand" / "mattermost.json"))


def chrome_binary():
    browsers = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", str(Path.home() / ".cache/ms-playwright"))
    hits = sorted(glob.glob(f"{browsers}/chromium-*/chrome-linux*/chrome"))
    if not hits:
        raise RuntimeError("no Playwright Chromium found: run `make setup` in the kit")
    return hits[-1]


def newest_take(out: Path):
    takes = sorted(p for p in (out / "takes").iterdir() if p.is_dir() and not p.name.endswith("-rehearse"))
    if not takes:
        raise RuntimeError("no recorded takes: run `make record` first")
    return takes[-1]


def render_card(html: Path, png: Path, w, h):
    """The card page on a transparent background; it is laid over the brand's moving background."""
    subprocess.run([chrome_binary(), "--headless=new", "--no-sandbox", "--hide-scrollbars",
                    "--default-background-color=00000000", "--force-device-scale-factor=1",
                    f"--window-size={w},{h}", f"--screenshot={png}", f"file://{html}"],
                   check=True, capture_output=True)


def sync_offset(capture: Path, marker_sync: float, w: int) -> float:
    """Seconds to add to marker times: where the director's magenta header flash really is."""
    if not marker_sync:
        return 0.0
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-t", "15", "-i", str(capture),
                          "-vf", f"crop=16:16:{w // 2 - 8}:6,scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         check=True, capture_output=True).stdout
    for i in range(0, len(raw) - 2, 3):
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        if r > 200 and g < 90 and b > 200:
            return (i // 3) / CAPTURE_FPS - marker_sync
    raise RuntimeError("sync flash not found in the first 15 s of the capture")


class Super:
    """A lower third or tag, drawn only over its own region of the frame."""

    def __init__(self, spec, B, OW, OH):
        layers = rs.build_supers([spec], OW, OH, B)[0][1]
        pad = int(24 * OH / 1080)
        self.x0 = max(0, int(min(L.x for L in layers)) - pad)
        self.y0 = max(0, int(min(L.y for L in layers)) - pad)
        self.x1 = min(OW, int(max(L.x + L.w for L in layers)) + pad)
        self.y1 = min(OH, int(max(L.y + L.h for L in layers)) + pad)
        self.layers = []
        for L in layers:
            L = copy.copy(L)
            L.x, L.y = L.x - self.x0, L.y - self.y0
            self.layers.append(L)
        self.spec, self.start, self.end = spec, spec["start"], spec["end"]
        self.motion = B.data.get("motion", {})

    def draw(self, frame, t):
        if not self.start <= t <= self.end:
            return
        region = frame[self.y0:self.y1, self.x0:self.x1].astype(np.float32)
        rs.draw_layers(region, self.layers, t - self.start, self.motion, dur=self.end - self.start)
        frame[self.y0:self.y1, self.x0:self.x1] = np.clip(region, 0, 255).astype(np.uint8)


def card_warnings(card, B=None):
    """Brand-card text that will not fit: the renderer does not wrap headlines or list items."""
    if not card or card.get("html"):
        return []
    B = B or brand()
    C = B.data["card"]
    avail = 1920 - 2 * C["left"]

    def width(spec, text):
        return rs.measure_tracked(B.font(spec["font"], spec["size"]), text, spec.get("tracking", 0))

    out = []
    if card.get("type") == "title":
        lines = card.get("headline") or []
        for line in [lines] if isinstance(lines, str) else lines:
            if width(C["headline"], line) > avail:
                out.append(f"title headline line too wide: {line!r} (split it or shorten it)")
    elif card.get("type") == "end":
        spec = dict(C["headline"], **C.get("end_headline", {}))
        if width(spec, card.get("headline", "")) > avail:
            out.append(f"end headline too wide: {card.get('headline')!r}")
        col = avail / int(card.get("columns", 3)) * 0.9 - width(C["item_num"], "00   ")
        out += [f"end item too wide for {card.get('columns', 3)} columns: {it!r} (try columns: 2)"
                for it in card.get("items", []) if width(C["item"], it) > col]
    return out


def card_spec(card, demo: Path, work: Path, sid, sw, sh):
    if card.get("html"):
        png = work / f"{sid}-card.png"
        render_card((demo / card["html"]).resolve(), png, sw, sh)
        return {"type": card.get("background", "title"), "seed": card.get("seed"), "text_image": str(png)}
    return dict(card)


def card_frames(spec, seconds, OW, OH, fps, B):
    kind = spec.get("type", "title")
    seed = spec.get("seed") or {"title": 3, "end": 7, "section": 11}.get(kind, 3)
    bg = rs.MovingBackground(OW, OH, B, seed, seconds)
    layers = rs.card_layers(spec, OW, OH, B, OH / 1080.0)
    motion = B.data.get("motion", {})
    for i in range(round(seconds * fps)):
        f = bg.at(i / fps)
        rs.draw_layers(f, layers, i / fps, motion)
        yield np.clip(f, 0, 255).astype(np.uint8)


def capture_frames(capture: Path, begin, count, sw, sh, cuts=()):
    """`count` capture frames from `begin`, skipping the cuts and holding the last frame if the file runs short."""
    skipped = sum(round((c["end"] - c["start"]) * CAPTURE_FPS) + 1 for c in cuts)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{begin:.3f}", "-i", str(capture),
                          "-vf", f"fps={CAPTURE_FPS}", "-frames:v", str(count + skipped),
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    size, last, k, sent = sw * sh * 3, None, 0, 0
    try:
        while sent < count:
            buf = p.stdout.read(size)
            t = begin + k / CAPTURE_FPS
            k += 1
            if len(buf) == size:
                if any(c["start"] <= t < c["end"] for c in cuts):
                    continue
                last = np.frombuffer(buf, np.uint8).reshape(sh, sw, 3)
            if last is None:
                raise RuntimeError(f"no frames in {capture} at {begin:.2f}s")
            sent += 1
            yield last
    finally:
        p.stdout.close()
        p.kill()
        p.wait()


def camera_keys(zooms, begin, lower_thirds, sw, sh):
    """Keyframes for a stage run: wide, then each zoom eased in, held and eased out. A zoom that
    starts while the previous one is still easing out pans straight across to it."""
    keys = [{"t": 0.0, "zoom": 1.0}]
    out_at = None
    checks = [(lt, None) for lt in lower_thirds]
    for i, z in enumerate(sorted(zooms, key=lambda z: z["start"])):
        s = z["start"] - begin
        r = z["rect"]
        mark = [{"name": f"zoom{i}", "box": [r["x"], r["y"], r["w"], r["h"]]}]
        land = {"t": s + ZOOM_RAMP, "focus": f"zoom{i}", "level": z.get("level") or "element"}
        framed = rs.resolve_focus([land], mark, None, sw, sh, None, checks)[0]
        if out_at is not None and out_at > s:
            keys.pop()
        else:
            keys.append({"t": s, "zoom": 1.0})
        hold_end = s + ZOOM_RAMP + z["hold"]
        keys += [framed, dict(framed, t=hold_end), {"t": hold_end + ZOOM_RAMP, "zoom": 1.0}]
        out_at = hold_end + ZOOM_RAMP
    return rs.normalize_keys(keys)


def stage_frames(capture, begin, seconds, keys, supers, sw, sh, OW, OH, fps, cuts=()):
    n = round(seconds * fps)
    src = capture_frames(capture, begin, max(1, round(seconds * CAPTURE_FPS)), sw, sh, cuts)
    cur, si = None, -1
    for i in range(n):
        want = i * CAPTURE_FPS // fps
        while si < want:
            cur = next(src, cur)
            si += 1
        t = i / fps
        left, top, w = rs.camera_at(keys, t, sw, sh)
        if w >= sw - 0.5 and (OW, OH) == (sw, sh):
            view = cur.copy()
        elif w >= sw - 0.5:
            view = rs.cv2.resize(cur, (OW, OH), interpolation=rs.cv2.INTER_AREA)
        else:
            view = rs.render_view(cur, (left, top, w), OW, OH)
        for sup in supers:
            sup.draw(view, t)
        yield view


def split_evenly(sentence, limit=84):
    """Splits one sentence into the fewest cues under `limit` characters, breaking near even
    lengths and preferring a break after a comma."""
    text_len = sum(len(w) + 1 for w, _ in sentence)
    parts = -(-text_len // limit)
    if parts <= 1:
        return [sentence]
    target = text_len / parts
    cues, cue, length, used = [], [], 0, 0
    for i, (w, ts) in enumerate(sentence):
        cue.append((w, ts))
        length += len(w) + 1
        used += len(w) + 1
        remaining = len(sentence) - i - 1
        rest_fits = text_len - used <= limit * (parts - len(cues) - 1)
        if len(cues) < parts - 1 and remaining and (
                length >= target or (w.endswith(",") and length >= target * 0.7 and rest_fits)):
            cues.append(cue)
            cue, length = [], 0
    if cue:
        cues.append(cue)
    return cues


def norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


def captions(scenes, words, starts, durations):
    """SRT cues of at most two 42-character lines, timed to the narration's words."""
    cues = []
    for scene in scenes:
        sid = scene["id"]
        if sid not in starts:
            continue
        toks = words.get(sid, [])
        timed, j = [], 0
        for w in " ".join(scene["narration"].split()).split(" "):
            k = j
            while k < len(toks) and norm(toks[k][0]) != norm(w):
                k += 1
            if k < len(toks):
                j = k + 1
                timed.append((w, starts[sid] + toks[k][1]))
            else:
                timed.append((w, timed[-1][1] if timed else starts[sid]))
        sentences, current = [], []
        for item in timed:
            current.append(item)
            if re.search(r"[.!?]$", item[0]):
                sentences.append(current)
                current = []
        if current:
            sentences.append(current)
        for sentence in sentences:
            cues.extend(split_evenly(sentence))
        cues[-1].append(("", starts[sid] + durations[sid] + 0.3))

    def fmt(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    def wrap(text):
        if len(text) <= 42:
            return text
        mid = len(text) // 2
        cut = min((i for i, ch in enumerate(text) if ch == " "), key=lambda i: abs(i - mid))
        return text[:cut] + "\n" + text[cut + 1:]

    lines = []
    for n, cue in enumerate(cues):
        words_only = [w for w, _ in cue if w]
        start = cue[0][1]
        nxt = cues[n + 1][0][1] if n + 1 < len(cues) else cue[-1][1] + 2.0
        end = cue[-1][1] if cue[-1][0] == "" else min(nxt, cue[-1][1] + 1.2)
        lines.append(f"{n + 1}\n{fmt(start)} --> {fmt(max(end, start + 1.0))}\n{wrap(' '.join(words_only))}\n")
    return "\n".join(lines)


def top_during(srt: str, windows):
    """Moves cues that overlap a zoom or a lower third to the top of the frame."""
    def secs(stamp):
        h, m, rest = stamp.split(":")
        s, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000

    out = []
    for block in srt.strip().split("\n\n"):
        lines = block.split("\n")
        a, b = (secs(x.strip()) for x in lines[1].split("-->"))
        if any(a < we and b > ws for ws, we in windows):
            lines[2] = "{\\an8}" + lines[2]
        out.append("\n".join(lines))
    return "\n\n".join(out) + "\n"


def plan_segments(scenes, recorded):
    """Script order as a list of ('card', scene) and ('stage', [scene ids]) runs."""
    segments = []
    for scene in scenes:
        if scene.get("card"):
            segments.append(("card", scene))
        elif scene["id"] in recorded:
            if segments and segments[-1][0] == "stage":
                segments[-1][1].append(scene["id"])
            else:
                segments.append(("stage", [scene["id"]]))
    return segments


def lower_third_times(scene_start, scene_end, sup, zoom_starts):
    """When a scene's lower third shows: from just after the scene starts until the first zoom
    (the subject is often at the bottom, under the super), its hold, or the scene's end."""
    start = scene_start + sup["start_s"]
    end = min([start + sup["hold_s"], scene_end - 0.2] + [z - 0.1 for z in zoom_starts if z > start])
    return start, max(end, start + SUPER_MIN)


def assemble(cfg, take=None, draft=False):
    demo, out = Path(cfg["paths"]["demo"]), Path(cfg["paths"]["out"])
    sw, sh = cfg["stage"]["screen"]["width"], cfg["stage"]["screen"]["height"]
    OW, OH, fps = (1280, 720, DRAFT_FPS) if draft else (sw, sh, FPS)
    slug = cfg["meta"]["slug"]
    take = (demo / take).resolve() if take else newest_take(out)
    markers = json.loads((take / "markers.json").read_text())
    if not markers.get("record"):
        raise RuntimeError(f"{take} is a rehearsal, not a recorded take")
    shift = sync_offset(take / "capture.mp4", markers.get("sync", 0), sw)
    cuts = markers.get("cuts", [])
    for item in markers["scenes"] + markers["zooms"] + cuts:
        item["start"] += shift
        if "end" in item:
            item["end"] += shift
    voice = out / "voice"
    durations = json.loads((voice / "durations.json").read_text())
    words = json.loads((voice / "words.json").read_text())
    work, final = out / "build", out / "final"
    work.mkdir(parents=True, exist_ok=True)
    final.mkdir(parents=True, exist_ok=True)
    B = brand()
    motion = B.data.get("motion", {})
    N = max(2, round(motion.get("whip_seconds", 0.3) * fps))
    fade_n = round(motion.get("card_fade_seconds", 0.6) * fps)
    print(f"take: {take} (marker shift {shift:+.2f}s)")

    scenes = {s["id"]: s for s in cfg["scenes"]}
    recorded = {s["id"]: s for s in markers["scenes"] if s["kind"] == "stage"}
    segs, at_frame = [], 0
    starts, zoom_windows, super_windows = {}, [], []
    for n, (kind, item) in enumerate(plan_segments(cfg["scenes"], recorded)):
        t0 = at_frame / fps
        if kind == "card":
            sid = item["id"]
            seconds = NARRATION_LEAD + durations[sid] + CARD_PAD
            spec = card_spec(item["card"], demo, work, sid, sw, sh)
            frames = (lambda spec=spec, seconds=seconds: card_frames(spec, seconds, OW, OH, fps, B))
            starts[sid] = t0 + NARRATION_LEAD
            label = f"card  {sid} ({spec.get('type', 'title')})"
        else:
            begin = recorded[item[0]]["start"] - CLIP_HEAD
            end = recorded[item[-1]]["end"] + CLIP_TAIL
            seg_cuts = [c for c in cuts if begin <= c["start"] and c["end"] <= end]

            def rel(t, begin=begin, seg_cuts=seg_cuts):
                """Seconds into this run of the cut, with the cut waits taken out."""
                return t - begin - sum(min(c["end"], t) - c["start"] for c in seg_cuts if c["start"] < t)

            seconds = rel(end)
            zooms = [dict(z, start=rel(z["start"])) for z in markers["zooms"] if begin <= z["start"] < end]
            sups = []
            for sid in item:
                sup = scenes[sid].get("super")
                if not sup:
                    continue
                a, b = rel(recorded[sid]["start"]), rel(recorded[sid]["end"])
                s, e = lower_third_times(a, b, sup, [z["start"] for z in zooms if z["scene"] == sid])
                sups.append({"type": "lower_third", "label": sup["label"], "text": sup["text"], "start": s, "end": e})
            if cfg["stage"].get("tag"):
                sups.append({"type": "tag", "text": cfg["stage"]["tag"], "start": 0.4, "end": seconds - 0.1})
            keys = camera_keys(zooms, 0, [s for s in sups if s["type"] == "lower_third"], sw, sh)
            supers = [Super(s, B, OW, OH) for s in sups]
            frames = (lambda begin=begin, seconds=seconds, keys=keys, supers=supers, seg_cuts=seg_cuts:
                      stage_frames(take / "capture.mp4", begin, seconds, keys, supers, sw, sh, OW, OH, fps, seg_cuts))
            for sid in item:
                starts[sid] = t0 + rel(recorded[sid]["start"])
            for z in zooms:
                a = t0 + z["start"]
                zoom_windows.append((a, a + z["hold"] + 2 * ZOOM_RAMP))
            super_windows += [(t0 + s["start"], t0 + s["end"]) for s in sups if s["type"] == "lower_third"]
            cut_note = f", {sum(c['end'] - c['start'] for c in seg_cuts):.1f}s of waits cut" if seg_cuts else ""
            label = f"stage {','.join(item)} ({len(zooms)} zooms, {len(sups)} supers{cut_note})"
        count = round(seconds * fps)
        segs.append({"kind": kind, "label": label, "frames": frames, "count": count, "start": at_frame,
                     "ids": [item["id"]] if kind == "card" else item})
        at_frame += count - N
    total_frames = at_frame + N
    total = total_frames / fps

    inputs, filters, labels = [], [], []
    for i, (sid, at) in enumerate(starts.items()):
        inputs += ["-i", voice / f"{sid}.wav"]
        d = int(at * 1000)
        filters.append(f"[{i}:a]adelay={d}|{d}[a{i}]")
        labels.append(f"[a{i}]")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,apad=whole_dur={total:.3f}[out]")
    ff(*inputs, "-filter_complex", ";".join(filters), "-map", "[out]", "-ac", 2, "-ar", 48000, work / "narration.wav")

    master = final / (f"{slug}-draft.mp4" if draft else f"{slug}-{sh}p.mp4")
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{OW}x{OH}", "-r", str(fps), "-i", "-", "-i", str(work / "narration.wav"),
                            "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                            "-preset", "veryfast" if draft else "medium", "-crf", "23" if draft else "16",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                            "-movflags", "+faststart", str(master)], stdin=subprocess.PIPE)
    written = 0

    def write(frame):
        nonlocal written
        if written < fade_n:
            frame = (frame.astype(np.float32) * (written / fade_n)).astype(np.uint8)
        elif written >= total_frames - fade_n:
            frame = (frame.astype(np.float32) * ((total_frames - 1 - written) / fade_n)).astype(np.uint8)
        enc.stdin.write(np.ascontiguousarray(frame).tobytes())
        written += 1

    tail = []
    for k, seg in enumerate(segs):
        it = iter(seg["frames"]())
        if k:
            head = [next(it) for _ in range(N)]
            for f in rs.whip_frames(tail, head, fps):
                write(f)
        held = deque()
        for f in it:
            held.append(f)
            if len(held) > N:
                write(held.popleft())
        tail = list(held)
        print(f"{seg['label']}: {seg['count'] / fps:.1f}s")
    for f in tail:
        write(f)
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("the encoder failed")

    srt = final / f"{slug}{'-draft' if draft else ''}.srt"
    srt.write_text(captions(cfg["scenes"], words, starts, durations))
    timeline = {"total": total, "fps": fps, "starts": starts, "zooms": zoom_windows, "supers": super_windows,
                "segments": [{"kind": s["kind"], "ids": s["ids"], "start": s["start"] / fps,
                              "duration": s["count"] / fps} for s in segs]}
    (work / "timeline.json").write_text(json.dumps(timeline, indent=2))
    (work / "sheet-timeline.json").write_text(json.dumps({"fps": fps, "clips": [
        {"start": s["start"] / fps, "duration": s["count"] / fps, "overlap": N if k else 0, "join": "whip"}
        for k, s in enumerate(segs)]}, indent=1))

    if not draft:
        burn_srt = work / "burn.srt"
        burn_srt.write_text(top_during(srt.read_text(), zoom_windows + super_windows))
        ff("-i", master, "-vf", "scale=1920:1080:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", 18,
           "-c:a", "copy", "-movflags", "+faststart", final / f"{slug}-1080p.mp4")
        ff("-i", master, "-vf", f"scale=1920:1080:flags=lanczos,subtitles={burn_srt}:force_style='{CAPTION_STYLE}'",
           "-c:v", "libx264", "-preset", "medium", "-crf", 18, "-c:a", "copy", "-movflags", "+faststart",
           final / f"{slug}-1080p-captions.mp4")
        thumb = cfg["meta"].get("thumbnail") or {}
        stage_segs = [s for s in segs if s["kind"] == "stage"]
        if thumb.get("scene") in starts:
            at = starts[thumb["scene"]] + thumb.get("offset_s", 3)
        elif stage_segs:
            at = (stage_segs[0]["start"] + stage_segs[0]["count"] / 2) / fps
        else:
            at = total / 2
        ff("-ss", f"{at:.2f}", "-i", master, "-frames:v", 1, "-vf", "scale=1920:1080:flags=lanczos",
           final / f"{slug}-thumbnail.png")

    budget, limit = cfg["meta"]["budget_s"], cfg["meta"]["max_s"]
    note = ""
    if total > limit:
        note = f"  WARNING: over the {limit:.0f}s maximum; cut picture or a scene"
    elif total > budget * 1.1:
        note = f"  WARNING: over the {budget:.0f}s budget; trim picture first"
    print(f"total {total:.1f}s ({int(total // 60)}:{total % 60:04.1f}), budget {budget:.0f}s{note} -> {master}")
