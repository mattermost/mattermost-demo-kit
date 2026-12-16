#!/usr/bin/env python3
"""One labelled image of many frames from a video: look at one picture instead of many.

  python3 contact_sheet.py final/demo.mp4                    # joins + each clip's middle, from
                                                             # final/demo.timeline.json if present,
                                                             # else 12 frames spread evenly
  python3 contact_sheet.py raw/seg1_t1.webm --every 2        # a frame every 2 s
  python3 contact_sheet.py raw/seg1_t1.webm --at 6.2,11.3,21.8
  python3 contact_sheet.py edit/01.mp4 --count 8 --out qa/01.png

Each tile is labelled with its time (and the join or clip it belongs to). Default output:
<video>_sheet.png. Tiles are 480 px wide, 4 per row: enough to judge framing, cuts, whips and
supers; open a single full-size frame only when a tile shows a problem.
"""
import argparse
import json
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
MONO = os.path.join(HERE, "..", "assets", "fonts", "JetBrainsMono-Medium.ttf")


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", path]).decode().strip()
    try:
        return float(out)
    except ValueError:   # webm from Playwright often has no container duration
        out = subprocess.check_output(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0",
                                       "-show_entries", "stream=nb_read_packets,r_frame_rate", "-of", "csv=p=0",
                                       path]).decode().strip().split(",")
        num, den = out[0].split("/")
        return int(out[1]) / (float(num) / float(den))


def grab(path, t, w):
    h = w * 9 // 16
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", path, "-frames:v", "1",
                          "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    if len(raw) != w * h * 3:
        return Image.new("RGB", (w, h), (40, 0, 0))
    return Image.fromarray(np.frombuffer(raw, np.uint8).reshape(h, w, 3))


def plan(args, dur):
    if args.at:
        return [(float(t), "") for t in args.at.split(",")]
    if args.every:
        n = int(dur / args.every) + 1
        return [(i * args.every, "") for i in range(n) if i * args.every < dur]
    tl = args.timeline or os.path.splitext(args.video)[0] + ".timeline.json"
    if os.path.exists(tl) and not args.count:
        d = json.load(open(tl))
        fps = d.get("fps", 60)
        pts = []
        for i, c in enumerate(d["clips"]):
            if i and c["overlap"] > 0:                      # whip / fade: start, middle, end of the move
                a, k = c["start"], c["overlap"] / fps
                pts += [(a, f"{c['join']} in"), (a + k / 2, f"{c['join']} mid"), (a + k, f"{c['join']} out")]
            elif i:
                pts += [(c["start"] - 1 / fps, "before cut"), (c["start"], "cut")]
            pts.append((c["start"] + c["duration"] / 2, f"clip {i} middle"))
        return pts
    n = args.count or 12
    return [(dur * (i + 0.5) / n, "") for i in range(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--at", help="comma-separated times in seconds")
    ap.add_argument("--every", type=float)
    ap.add_argument("--count", type=int)
    ap.add_argument("--timeline")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--width", type=int, default=480)
    ap.add_argument("--out")
    args = ap.parse_args()

    dur = duration(args.video)
    pts = [(min(max(0.0, t), max(0.0, dur - 0.05)), lab) for t, lab in plan(args, dur)]
    w, h = args.width, args.width * 9 // 16
    lh = 22
    cols = min(args.cols, len(pts))
    rows = (len(pts) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w + (cols - 1) * 4, rows * (h + lh) + (rows - 1) * 4), (13, 14, 26))
    try:
        font = ImageFont.truetype(MONO, 13)
    except OSError:
        font = ImageFont.load_default()
    d = ImageDraw.Draw(sheet)
    for i, (t, lab) in enumerate(pts):
        x, y = (i % cols) * (w + 4), (i // cols) * (h + lh + 4)
        sheet.paste(grab(args.video, t, w), (x, y + lh))
        d.text((x + 6, y + 4), f"{t:6.2f}s  {lab}", fill=(242, 243, 245), font=font)
    out = args.out or os.path.splitext(args.video)[0] + "_sheet.png"
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    sheet.save(out)
    print(f"{out}  ({len(pts)} frames of {dur:.2f}s)")


if __name__ == "__main__":
    main()
