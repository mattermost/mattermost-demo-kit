import numpy as np
import pytest

from demokit import edit


def timed(text, step=0.3):
    return [(w, i * step) for i, w in enumerate(text.split())]


def test_split_evenly_keeps_short_sentences_whole():
    s = timed("Short and sweet.")
    assert edit.split_evenly(s) == [s]


def test_split_evenly_balances_and_has_no_orphans():
    s = timed("The guard releases reactions, and who reacted, and nothing else, "
              "so the field gets its signal while nothing sensitive leaves the high side at all today.")
    cues = edit.split_evenly(s)
    lengths = [len(" ".join(w for w, _ in c)) for c in cues]
    assert len(cues) == 2 and all(n <= 84 for n in lengths)
    assert min(len(c) for c in cues) >= 4


def test_captions_follow_word_times():
    scenes = [{"id": "s1", "narration": "First sentence here. Second one."}]
    words = {"s1": [["First", 0.0], ["sentence", 0.4], ["here", 0.8], ["Second", 1.5], ["one", 1.9]]}
    srt = edit.captions(scenes, words, {"s1": 10.0}, {"s1": 2.4})
    blocks = srt.strip().split("\n\n")
    assert blocks[0].split("\n")[1].startswith("00:00:10,000")
    assert blocks[1].split("\n")[1].startswith("00:00:11,500")
    assert blocks[1].split("\n")[2] == "Second one."


def test_top_during_moves_only_overlapping_cues():
    srt = "1\n00:00:01,000 --> 00:00:02,000\nA\n\n2\n00:00:05,000 --> 00:00:06,000\nB\n"
    out = edit.top_during(srt, [(4.5, 7.0)])
    assert "{\\an8}B" in out and "{\\an8}A" not in out


def zoom(start, hold, x, y, w, h, scene="s1", level=None):
    return {"scene": scene, "start": start, "hold": hold, "rect": {"x": x, "y": y, "w": w, "h": h}, "level": level}


def test_camera_starts_wide_and_caps_zoom_at_1_4():
    keys = edit.camera_keys([zoom(5, 2, 1200, 700, 10, 10)], 0, [], 2560, 1440)
    assert keys[0]["zoom"] == 1.0
    assert max(k["zoom"] for k in keys) <= 1.4
    left, top, w = edit.rs.camera_at(keys, 5 + edit.ZOOM_RAMP + 1, 2560, 1440)
    assert w < 2560 and left < 1200 < left + w


def test_camera_pans_straight_across_between_close_zooms():
    keys = edit.camera_keys([zoom(5, 2, 100, 1300, 300, 100), zoom(8.5, 2, 2200, 1300, 300, 100)], 0, [], 2560, 1440)
    gap = [k for k in keys if 5 + edit.ZOOM_RAMP + 2 < k["t"] < 8.5 + edit.ZOOM_RAMP]
    assert all(k["zoom"] > 1 for k in gap)


def test_camera_returns_wide_between_distant_zooms():
    keys = edit.camera_keys([zoom(5, 2, 100, 1300, 300, 100), zoom(20, 2, 2200, 1300, 300, 100)], 0, [], 2560, 1440)
    wide = [k["t"] for k in keys if k["zoom"] == 1.0 and k["t"] > 5]
    assert wide == pytest.approx([5 + 2 * edit.ZOOM_RAMP + 2, 20, 20 + 2 * edit.ZOOM_RAMP + 2])


def test_lower_third_ends_before_the_first_zoom():
    sup = {"start_s": 0.6, "hold_s": 4.5}
    assert edit.lower_third_times(10, 40, sup, []) == (10.6, 15.1)
    assert edit.lower_third_times(10, 40, sup, [13.0])[1] == 12.9
    assert edit.lower_third_times(10, 40, sup, [11.0])[1] == 10.6 + edit.SUPER_MIN


def test_super_draws_only_inside_its_region():
    B = edit.brand()
    sup = edit.Super({"type": "lower_third", "label": "KIT", "text": "One · Two", "start": 0, "end": 5}, B, 1280, 720)
    frame = np.zeros((720, 1280, 3), np.uint8)
    sup.draw(frame, 2.0)
    ys, xs = np.nonzero(frame.any(axis=2))
    assert len(ys) and ys.min() >= sup.y0 and xs.max() < sup.x1
    assert ys.max() > 720 / 2


def test_card_warnings_flag_lines_too_wide():
    assert edit.card_warnings({"type": "title", "headline": ["Short.", "Also short."]}) == []
    warn = edit.card_warnings({"type": "title", "headline": ["A headline that is much too long to fit on one card line"]})
    assert warn and "too wide" in warn[0]
    assert edit.card_warnings({"type": "end", "headline": "Kit", "items": ["A list item that will never fit a column"]})
    assert edit.card_warnings({"html": "cards/x.html"}) == []


def test_plan_segments_splits_stage_runs_around_cards():
    scenes = [{"id": "a", "card": {"html": "x"}}, {"id": "b", "card": None}, {"id": "c", "card": None},
              {"id": "d", "card": {"html": "y"}}, {"id": "e", "card": None}]
    segs = edit.plan_segments(scenes, {"b": 1, "c": 1, "e": 1})
    assert [(k, v if k == "stage" else v["id"]) for k, v in segs] == [
        ("card", "a"), ("stage", ["b", "c"]), ("card", "d"), ("stage", ["e"])]


def test_capture_frames_skip_cut_waits(tmp_path):
    clip = tmp_path / "count.mp4"
    edit.ff("-f", "lavfi", "-i", "color=c=black:s=16x16:r=30:d=2,geq=lum='20+N*3':cb=128:cr=128",
            "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv444p", clip)
    frames = list(edit.capture_frames(clip, 0, 30, 16, 16, cuts=[{"start": 0.5, "end": 1.0}]))
    shown = [round((int(f[8, 8].mean()) * 219 / 255 + 16 - 20) / 3) for f in frames]
    assert shown == list(range(15)) + list(range(30, 45))
