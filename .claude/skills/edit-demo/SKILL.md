---
name: edit-demo
description: Assemble and polish a demo kit video from a recorded take (title, intro and outcome cards, zoom punch-ins, narration mix, captions, 1440p/1080p exports and thumbnail), and run review rounds. Use when running make render, changing cards, zooms or captions, preparing a rough or final cut for review, or applying review notes.
---

# Edit a demo

**Kit location:** three levels above this skill's folder (`<kit>/.claude/skills/<skill>`). The assembler is
`<kit>/engine/demokit/edit.py`.

## make render

Builds `out/final/` from the newest recorded take (`TAKE=out/takes/<stamp>` for
another):

1. Finds the sync flash in the capture and shifts every marker by the measured offset (about +2 s is normal).
2. Renders each card's HTML to PNG and turns it into a clip with a slow push-in, lasting narration + 1.9 s.
3. Cuts each run of consecutive stage scenes from the capture, with zooms eased in and out over 0.7 s (at most 2x).
4. Places each scene's narration at its start and mixes.
5. Writes captions from the narration's word timings (sentence first, then even splits, at most 84 characters and two lines), moving cues to the top while a zoom is on screen.
6. Exports `<slug>-1440p.mp4`, `<slug>-1080p.mp4` with `<slug>.srt`, `<slug>-1080p-captions.mp4` and `<slug>-thumbnail.png`.

It prints each segment's length and the total. `out/build/timeline.json`
records scene start times in the cut, which helps map review notes ("at 1:42")
to scenes.

## Before a gate

Run the G2 or G3 list in `<kit>/docs/review-checklist.md`. Pull stills at each
scene start, each zoom and each beat the narration names, and read them (times
are in `out/build/timeline.json`). The user watches the file with sound.

```bash
make still T="42 102.5"      # frames of the captioned cut into out/stills/; read them to check
```

Give the user the file paths, the total length and the scene timings.

## Applying review notes

| Note | Change | Re-run |
|---|---|---|
| Wording | `narration` in `demo.yaml` | `make voice`, `make record`, `make render` |
| Pacing on screen | `at:`, `lead:`, `pause` | `make record`, `make render` |
| Card text or design | `cards/*.html` | `make render` |
| Zoom framing or length | `zoom` action (`on`, `hold_s`) | `make record`, `make render` |
| Caption style | `CAPTION_STYLE` in `edit.py` (kit-wide) | `make render` |
| Thumbnail moment | `meta.thumbnail` | `make render` |

Record each round's notes and changes in the demo's PLAN.md.

## Cards

2560x1440 HTML in the demo's `cards/`, using `cards/base.css`. Open one in a
browser to iterate; `make render` re-renders all of them. Use the Mattermost
logo from the template's `assets/`, unaltered.
