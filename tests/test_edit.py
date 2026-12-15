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


def test_zoom_exprs_identity_without_zooms():
    assert edit.zoom_exprs([], 0, 2560, 1440) == ("1", "0", "0")


def test_zoom_is_capped():
    z, _, _ = edit.zoom_exprs([{"start": 1, "hold": 2, "rect": {"x": 100, "y": 100, "w": 10, "h": 10}}], 0, 2560, 1440)
    assert "*1.0000" in z  # a tiny target still zooms at most 2x


def test_plan_segments_splits_stage_runs_around_cards():
    scenes = [{"id": "a", "card": {"html": "x"}}, {"id": "b", "card": None}, {"id": "c", "card": None},
              {"id": "d", "card": {"html": "y"}}, {"id": "e", "card": None}]
    segs = edit.plan_segments(scenes, {"b": 1, "c": 1, "e": 1})
    assert [(k, v if k == "stage" else v["id"]) for k, v in segs] == [
        ("card", "a"), ("stage", ["b", "c"]), ("card", "d"), ("stage", ["e"])]
