"""Builds the finished video from a recorded take: cards, stage footage with zooms, narration, captions.

Writes <demo>/out/final/: <slug>-1440p.mp4, <slug>-1080p.mp4 (+ sidecar .srt),
<slug>-1080p-captions.mp4 (burned in) and <slug>-thumbnail.png.
"""
import glob
import json
import os
import re
import subprocess
from pathlib import Path

FPS = 30
CARD_PAD = 1.4        # card holds this long past its narration
NARRATION_LEAD = 0.5  # narration starts this long into a card
FADE = 0.5
ZOOM_RAMP = 0.7
ZOOM_MAX = 2.0
CLIP_HEAD, CLIP_TAIL = 0.6, 0.4
CAPTION_STYLE = ("FontName=Noto Sans,FontSize=15,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,"
                 "BorderStyle=1,Outline=1.6,Shadow=0.8,MarginV=28")


def ff(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, args)], check=True)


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
    subprocess.run([chrome_binary(), "--headless=new", "--no-sandbox", "--hide-scrollbars",
                    "--force-device-scale-factor=1", f"--window-size={w},{h}", f"--screenshot={png}",
                    f"file://{html}"], check=True, capture_output=True)


def card_clip(png: Path, seconds: float, out: Path, w, h):
    frames = round(seconds * FPS)
    ff("-loop", "1", "-framerate", FPS, "-i", png, "-frames:v", frames,
       "-vf", f"zoompan=z='1+0.035*on/{frames}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps={FPS},"
              f"fade=t=in:st=0:d={FADE},fade=t=out:st={seconds - FADE:.3f}:d={FADE},format=yuv420p",
       "-c:v", "libx264", "-preset", "medium", "-crf", "14", out)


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
            return (i // 3) / FPS - marker_sync
    raise RuntimeError("sync flash not found in the first 15 s of the capture")


def zoom_exprs(zooms, begin, w, h):
    """zoompan z/x/y expressions over input frame index `in`, easing into and out of each zoom."""
    if not zooms:
        return "1", "0", "0"
    t = f"(in/{FPS})"
    z_terms, cx_terms, cy_terms = [], [], []
    for zm in zooms:
        r = zm["rect"]
        target_w = max(r["w"] * 1.5, r["h"] * 1.5 * w / h, w / ZOOM_MAX)
        z = min(w / target_w, ZOOM_MAX)
        cx, cy = r["x"] + r["w"] / 2, r["y"] + r["h"] / 2
        s = zm["start"] - begin
        e1, e2 = s + ZOOM_RAMP, s + ZOOM_RAMP + zm["hold"]
        e3 = e2 + ZOOM_RAMP
        u_in = f"(({t}-{s:.3f})/{ZOOM_RAMP})"
        u_out = f"(1-({t}-{e2:.3f})/{ZOOM_RAMP})"

        def smooth(u):
            return f"({u}*{u}*(3-2*{u}))"
        weight = (f"if(between({t},{s:.3f},{e1:.3f}),{smooth(u_in)},"
                  f"if(between({t},{e1:.3f},{e2:.3f}),1,"
                  f"if(between({t},{e2:.3f},{e3:.3f}),{smooth(u_out)},0)))")
        z_terms.append(f"{weight}*{z - 1:.4f}")
        cx_terms.append(f"{weight}*{cx - w / 2:.1f}")
        cy_terms.append(f"{weight}*{cy - h / 2:.1f}")
    z = "1+" + "+".join(z_terms)
    x = f"max(0,min(iw-iw/zoom,{w / 2}+{'+'.join(cx_terms)}-iw/zoom/2))"
    y = f"max(0,min(ih-ih/zoom,{h / 2}+{'+'.join(cy_terms)}-ih/zoom/2))"
    return z, x, y


def stage_clip(capture: Path, begin: float, end: float, zooms, out: Path, w, h):
    z, x, y = zoom_exprs(zooms, begin, w, h)
    seconds = end - begin
    ff("-ss", f"{begin:.3f}", "-to", f"{end:.3f}", "-i", capture,
       "-vf", f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={w}x{h}:fps={FPS},"
              f"fade=t=in:st=0:d={FADE},fade=t=out:st={seconds - FADE:.3f}:d={FADE},format=yuv420p",
       "-c:v", "libx264", "-preset", "medium", "-crf", "14", out)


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
    """Moves cues that overlap a zoom to the top of the frame, where the zoom target never is."""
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


def assemble(cfg, take=None):
    demo, out = Path(cfg["paths"]["demo"]), Path(cfg["paths"]["out"])
    w, h = cfg["stage"]["screen"]["width"], cfg["stage"]["screen"]["height"]
    slug = cfg["meta"]["slug"]
    take = Path(take).resolve() if take else newest_take(out)
    markers = json.loads((take / "markers.json").read_text())
    if not markers.get("record"):
        raise RuntimeError(f"{take} is a rehearsal, not a recorded take")
    shift = sync_offset(take / "capture.mp4", markers.get("sync", 0), w)
    for item in markers["scenes"] + markers["zooms"]:
        item["start"] += shift
        if "end" in item:
            item["end"] += shift
    voice = out / "voice"
    durations = json.loads((voice / "durations.json").read_text())
    words = json.loads((voice / "words.json").read_text())
    work, final = out / "build", out / "final"
    work.mkdir(parents=True, exist_ok=True)
    final.mkdir(parents=True, exist_ok=True)
    print(f"take: {take} (marker shift {shift:+.2f}s)")

    recorded = {s["id"]: s for s in markers["scenes"] if s["kind"] == "stage"}
    clips, starts, zoom_windows, stage_spans, t = [], {}, [], [], 0.0
    for n, (kind, item) in enumerate(plan_segments(cfg["scenes"], recorded)):
        if kind == "card":
            sid = item["id"]
            png = work / f"{sid}.png"
            render_card(demo / item["card"]["html"], png, w, h)
            seconds = NARRATION_LEAD + durations[sid] + CARD_PAD
            clip = work / f"{n:02d}-{sid}.mp4"
            card_clip(png, seconds, clip, w, h)
            starts[sid] = t + NARRATION_LEAD
            print(f"card  {sid}: {seconds:.1f}s")
        else:
            begin = recorded[item[0]]["start"] - CLIP_HEAD
            end = recorded[item[-1]]["end"] + CLIP_TAIL
            zooms = [z for z in markers["zooms"] if begin <= z["start"] < end]
            clip = work / f"{n:02d}-stage.mp4"
            stage_clip(take / "capture.mp4", begin, end, zooms, clip, w, h)
            for sid in item:
                starts[sid] = t + recorded[sid]["start"] - begin
            for z in zooms:
                a = t + z["start"] - begin
                zoom_windows.append((a, a + z["hold"] + 2 * ZOOM_RAMP))
            stage_spans.append((t, t + end - begin))
            seconds = end - begin
            print(f"stage {','.join(item)}: {seconds:.1f}s with {len(zooms)} zooms")
        clips.append(clip)
        t += seconds
    total = t

    (work / "concat.txt").write_text("".join(f"file '{p}'\n" for p in clips))
    ff("-f", "concat", "-safe", 0, "-i", work / "concat.txt", "-c", "copy", work / "video.mp4")

    inputs, filters, labels = [], [], []
    for i, (sid, at) in enumerate(starts.items()):
        inputs += ["-i", voice / f"{sid}.wav"]
        d = int(at * 1000)
        filters.append(f"[{i}:a]adelay={d}|{d}[a{i}]")
        labels.append(f"[a{i}]")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,apad=whole_dur={total:.3f}[out]")
    ff(*inputs, "-filter_complex", ";".join(filters), "-map", "[out]", "-ac", 2, "-ar", 48000, work / "narration.wav")

    srt = final / f"{slug}.srt"
    srt.write_text(captions(cfg["scenes"], words, starts, durations))
    burn_srt = work / "burn.srt"
    burn_srt.write_text(top_during(srt.read_text(), zoom_windows))

    master = final / f"{slug}-1440p.mp4"
    ff("-i", work / "video.mp4", "-i", work / "narration.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
       "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", master)
    ff("-i", master, "-vf", "scale=1920:1080:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", 18,
       "-c:a", "copy", "-movflags", "+faststart", final / f"{slug}-1080p.mp4")
    ff("-i", master, "-vf", f"scale=1920:1080:flags=lanczos,subtitles={burn_srt}:force_style='{CAPTION_STYLE}'",
       "-c:v", "libx264", "-preset", "slow", "-crf", 18, "-c:a", "copy", "-movflags", "+faststart",
       final / f"{slug}-1080p-captions.mp4")

    thumb = cfg["meta"].get("thumbnail") or {}
    if thumb.get("scene") in starts:
        at = starts[thumb["scene"]] + thumb.get("offset_s", 3)
    elif stage_spans:
        a, b = stage_spans[0]
        at = (a + b) / 2
    else:
        at = total / 2
    ff("-ss", f"{at:.2f}", "-i", master, "-frames:v", 1, "-vf", "scale=1920:1080:flags=lanczos",
       final / f"{slug}-thumbnail.png")
    (work / "timeline.json").write_text(json.dumps({"total": total, "starts": starts, "zooms": zoom_windows}, indent=2))
    print(f"total {total:.1f}s ({int(total // 60)}:{total % 60:04.1f}) -> {final}")
