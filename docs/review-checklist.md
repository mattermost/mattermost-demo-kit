# Review checklist

Run the matching list before each approval gate, and tell the user what you
checked. Fix what you can before asking for approval.

## G1: script and voice

- [ ] Every claim in the narration matches a row in the ground-truth table, and is credited to the component that really does it.
- [ ] Stand-ins are described only by what they let through or stop, and the outcome card discloses them.
- [ ] The arc has a cold open, an intro card that explains the screen, value beats, and an outcome card (`docs/storytelling.md`).
- [ ] No statistics, real customers, real agencies or real people. Markings, places and names are fictional.
- [ ] Each stage action that the narration describes has a distinct cue phrase for `at:`.
- [ ] Post bodies obey every content rule the demo depends on (for example `:shortcode:` emoji only).
- [ ] Total narration is 300 to 450 words; `make config` prints the estimate.
- [ ] The user has heard at least three voice auditions and picked one; names in the lexicon sound right in `preview.wav`.

## G2: rough cut (first `make render`)

- [ ] `make rehearse` passed three times in a row before recording.
- [ ] Every scene's stage time is within about 5 s of its narration (the director prints both).
- [ ] No pop-ups, tours, banners, join messages or error toasts in any frame. Scrub `out/final/<slug>-1080p.mp4`.
- [ ] Each beat's result is visible on screen when the narration mentions it (watch with sound).
- [ ] Zooms frame the right thing and hold long enough to read.
- [ ] Cards render with no missing fonts or images.

## G3: final

- [ ] Every review note from G2 is applied, and the relevant steps re-run (voice, record, render).
- [ ] Captions: no cue over 84 characters, no orphaned words, none covering a zoom target. Read the `.srt`.
- [ ] The thumbnail shows a meaningful moment.
- [ ] Deliverables exist: 1440p, 1080p plus `.srt`, 1080p with burned-in captions, thumbnail.
- [ ] The demo's `PLAN.md` records the approved script, the voice, the source take and any open items (marketing review).
