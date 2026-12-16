---
name: write-demo-script
description: Write or revise a demo kit script (demo.yaml scenes, cast, pre-roll, brand title/section/end cards, HTML intro cards and lower thirds) to a runtime budget as an outcome-oriented real-life story in which a Mattermost plugin's features appear incidentally. Use when drafting a new demo's story, changing narration or scenes after review, or designing demo cards.
---

# Write a demo script

**Kit location:** three levels above this skill's folder (`<kit>/.claude/skills/<skill>`). Read
`<kit>/docs/storytelling.md` (the rules), `<kit>/docs/look-and-camera.md` (cards,
supers, camera) and `<kit>/docs/script-format.md` (the file format) first. `<kit>/demos/crossguard/demo.yaml` is an approved
example.

## Inputs

- The ground-truth table and stand-in list from `research-plugin` (in the demo's PLAN.md).
- Audience, what they should believe afterwards, and the runtime budget from the user (default about 2 minutes, 5 at most).

## Steps

1. **Pick the scenario.** Propose two or three one-paragraph scenarios to the user: a real-life, high-consequence situation, in which the plugin's best two or three outcomes happen naturally. Recommend one. Fictional names, places and markings. Check that every scene would earn its place in the story.
2. **Cast and windows.** One camera user per stage window for the whole video; one or two more who act through `api_post`. Choose the stage preset (one window, two side by side, or two servers with a middle panel) and write `stage.windows`, `cast`, `teams` and `preroll.backstory`.
3. **Scenes.** Follow the arc in `storytelling.md`. Give each scene a `budget_s` that adds up to `meta.budget_s`, and write to it (about 2.4 words a second). For each stage scene write:
   - `narration`: outcome-first, describing what is on screen at that moment, with a distinct cue phrase for each action it describes
   - `super`: the features the scene shows, as `"Feature one · Feature two"`
   - `actions`: built-in actions where possible (`docs/script-format.md`); a custom action only for a stand-in or plugin UI the built-ins cannot reach
   - `at:` cues on actions that must land on a word
4. **Cards.** A `title` card for the cold open (label, two short headline lines, one subhead, a footer saying the scenario is fictional); an HTML intro card (`cards/s0b-intro.html`, brand-styled) only if the screen needs explaining; an `end` card with a numbered recap of what the viewer saw, the stand-in disclosure as its `availability` line, and a short `cta` if the user wants one. `section` cards only for videos over about 2 minutes.
5. **Check it.** `make config` (validates, prints the layout, every scene's estimate against its budget, and any card line that will not fit). Trim words until it is within budget. Run the G1 list in `<kit>/docs/review-checklist.md`.
6. **Present it** to the user as a table: scene, narration, what the viewer sees. Then stop for approval.

## Revising after review

- Narration change: edit `demo.yaml`, then `make voice`. Check that every `at:` cue phrase still exists in the new text (the director fails fast if not).
- Scene order or action change: `make rehearse` before recording again.
- Card text: only `make render`.
- Record every approved change in PLAN.md with the date.

## Do not

- Claim the plugin does what a stand-in or the server does.
- Explain a stand-in's internals, quote statistics, or name real organisations.
- Put raw Unicode emoji in post text when a content check is in play; use `:shortcode:`.
- Seed backstory in a channel that a later on-camera step will replay (linking, importing, syncing).
