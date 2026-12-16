---
name: edit-demo
description: Assemble and polish a demo kit video from a recorded take in the Mattermost house look (brand title, section and end cards, lower thirds and tags, eased camera pushes, whip pans, 60 fps, narration mix, captions, 1440p/1080p exports and thumbnail), check it with contact sheets, and run review rounds. Use when running make render, changing cards, supers, zooms or captions, preparing a draft, rough or final cut for review, or applying review notes.
---

# Edit a demo

**Kit location:** three levels above this skill's folder (`<kit>/.claude/skills/<skill>`). The assembler is
`<kit>/engine/demokit/edit.py`; the look comes from `<kit>/engine/brand/` (read
`<kit>/docs/look-and-camera.md` first).

## make render

Builds `out/final/` from the newest recorded take (`TAKE=out/takes/<stamp>` for
another):

1. Finds the sync flash in the capture and shifts every marker by the measured offset (about +2 s is normal).
2. Draws each card in the brand look for its narration + about 1.9 s: `title`, `section` and `end` cards from `demo.yaml`, or an HTML card laid over the moving brand background.
3. Takes each run of consecutive stage scenes from the capture, with an eased camera push to each `zoom` subject (at most 1.4, anchored to the edge it sits near; one `focus` line per zoom in the log) and the scenes' lower thirds and tag drawn on top.
4. Joins every segment with a whip pan, fades in from black at the start and out at the end, and encodes one 60 fps master with the narration mixed in.
5. Writes captions from the narration's word timings (sentence first, then even splits, at most 84 characters and two lines), moving cues to the top while a zoom or a lower third is on screen.
6. Exports `<slug>-1440p.mp4`, `<slug>-1080p.mp4` with `<slug>.srt`, `<slug>-1080p-captions.mp4` and `<slug>-thumbnail.png`, and prints each segment's length and the total against `meta.budget_s`.

A full render of a 3-minute demo takes about 4 minutes. `make render DRAFT=1`
writes `<slug>-draft.mp4` at 720p and 30 fps in under a minute: use it for
timing and content review, and render the full cut once the draft is approved.
`out/build/timeline.json` records scene, zoom and super times in the cut, which
helps map review notes ("at 1:42") to scenes.

## Before a gate

Run the G2 or G3 list in `<kit>/docs/review-checklist.md`. Then look, one
image at a time instead of dozens of frames:

```bash
make sheet                  # out/stills/sheet.png: the start, middle and end of every whip, and each segment's middle
make sheet T="41.5 118.6"   # the same sheet for chosen moments (each zoom, each lower third)
make still T="118.6"        # one full 1080p frame, only where a tile shows a problem
```

Check every tile: whips clean, cards fully drawn, the subject of each zoom in
frame with its context and clear of supers, no banners or badges. Give the user
the file paths, the total and per-segment lengths against the budget, and a
short list of known issues and anything kept out of frame.

## Applying review notes

| Note | Change | Re-run |
|---|---|---|
| Wording | `narration` in `demo.yaml` | `make voice`, `make record`, `make render` |
| Pacing on screen | `at:`, `lead:`, `pause` | `make record`, `make render` |
| Card text | the card's fields in `demo.yaml`, or `cards/*.html` | `make render` |
| Lower third text or timing | `super` (`text`, `start_s`, `hold_s`) | `make render` |
| Zoom framing or length | `zoom` action (`on`, `hold_s`, `level`) | `make record`, `make render` |
| Caption style | `CAPTION_STYLE` in `edit.py` (kit-wide) | `make render` |
| Thumbnail moment | `meta.thumbnail` | `make render` |
| The house look itself | `engine/brand/assets/brand/mattermost.json` (kit-wide, every demo) | `make render` |

Picture runs long against the budget: trim picture first (fewer or earlier
actions, shorter typing, tighter `at:` cues), then cut a scene; lengthen
narration only as a last resort. Record each round's notes and changes in the
demo's PLAN.md.

## Cards

Prefer `type:` cards; their copy lives in `demo.yaml` and `make config` warns
when a line will not fit. HTML cards (`cards/*.html` with `cards/base.css`)
are for diagrams only: 2560x1440, transparent page, brand fonts and colours.
In a plain browser the page shows on white, so its light text is hard to see;
preview cards with `make render DRAFT=1` and `make sheet` instead.
