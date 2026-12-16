# Review checklist

Run the matching list before each approval gate, and tell the user what you
checked. Fix what you can before asking for approval.

## G1: script and voice

- [ ] The runtime budget is agreed and recorded (default about 2 minutes, 5 at most). `make config` estimates the total within budget, and each scene within its `budget_s`.
- [ ] The story has stakes, and every scene earns its place in it; no two scenes have the same payoff.
- [ ] Every claim in the narration matches a row in the ground-truth table, and is credited to the component that really does it.
- [ ] Stand-ins are described only by what they let through or stop, and the end card discloses them.
- [ ] The arc opens with the stakes on a title card, explains the screen if it needs explaining, and closes on an end card with a recap (`docs/storytelling.md`).
- [ ] Every sentence describes what is on screen at that moment.
- [ ] No statistics, em dashes, rule-of-three taglines, "seamlessly" or exclamation marks.
- [ ] Fictional throughout: no real customers, agencies, people, usernames or avatars, including "created by" and ownership labels. The title card footer says the scenario is fictional.
- [ ] Each stage action that the narration describes has a distinct cue phrase for `at:`.
- [ ] Post bodies obey every content rule the demo depends on (for example `:shortcode:` emoji only).
- [ ] Each stage scene has a `super` naming its features; card and super copy is sentence case with product names as Mattermost writes them; `make config` prints no card `WARNING`.
- [ ] The user has heard at least three voice auditions and picked one; names in the lexicon sound right in `preview.wav`.

## G2: rough cut (first `make render`)

- [ ] `make rehearse` passed three times in a row before recording.
- [ ] Every scene's stage time is within about 5 s of its narration (the director prints both), and the render's total is within budget. Over budget means trimming picture or cutting a scene, not accepting the overrun.
- [ ] `make sheet`, and look at every tile: whips land cleanly, cards are fully drawn, lower thirds are readable and not covering the action.
- [ ] Every `focus` line in the render log has no `WARNING`; pull stills at each zoom and check the subject is in frame with its context.
- [ ] No pop-ups, tours, banners, join messages, unread badges or error toasts in any frame. Scrub `out/final/<slug>-1080p.mp4`.
- [ ] Each beat's result is visible on screen when the narration mentions it (watch with sound).
- [ ] No font `WARNING` in the render log.

## G3: final

- [ ] Every review note from G2 is applied, and the relevant steps re-run (voice, record, render).
- [ ] Captions: no cue over 84 characters, no orphaned words, none covering a zoom target or a lower third. Read the `.srt`.
- [ ] The thumbnail shows a meaningful moment.
- [ ] Deliverables exist: 1440p, 1080p plus `.srt`, 1080p with burned-in captions, thumbnail.
- [ ] Runtime reported to the user, total and per scene, against the budget.
- [ ] The demo's `PLAN.md` records the approved script, the voice, the source take and any open items (marketing review).
