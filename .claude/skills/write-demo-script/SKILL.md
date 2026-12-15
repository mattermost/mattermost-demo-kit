---
name: write-demo-script
description: Write or revise a demo kit script (demo.yaml scenes, cast, pre-roll and title/intro/outcome cards) as an outcome-oriented real-life story in which a Mattermost plugin's features appear incidentally. Use when drafting a new demo's story, changing narration or scenes after review, or designing demo cards.
---

# Write a demo script

**Kit location:** three levels above this skill's folder (`<kit>/.claude/skills/<skill>`). Read
`<kit>/docs/storytelling.md` (the rules) and `<kit>/docs/script-format.md`
(the file format) first. `<kit>/demos/crossguard/demo.yaml` is an approved
example.

## Inputs

- The ground-truth table and stand-in list from `research-plugin` (in the demo's PLAN.md).
- Audience and target length from the user.

## Steps

1. **Pick the scenario.** Propose two or three one-paragraph scenarios to the user: a real-life situation with stakes, in which the plugin's best two to four outcomes happen naturally. Recommend one. Fictional names, places and markings.
2. **Cast and windows.** One camera user per stage window for the whole video; one or two more who act through `api_post`. Choose the stage preset (one window, two side by side, or two servers with a middle panel) and write `stage.windows`, `cast`, `teams` and `preroll.backstory`.
3. **Scenes.** Follow the arc in `storytelling.md`. For each stage scene write:
   - `narration`: outcome-first, about 140 words a minute, with a distinct cue phrase for each action it describes
   - `actions`: built-in actions where possible (`docs/script-format.md`); a custom action only for a stand-in or plugin UI the built-ins cannot reach
   - `at:` cues on actions that must land on a word
4. **Cards.** Copy and adapt `cards/` from the template: cold open (`s0-title.html`), intro that names each window and any colour code (`s0b-intro.html`), outcome (`s9-outcomes.html`) with three or four outcome lines, the logo, and the disclosure line if there is a stand-in. Preview one with `make render` later, or open the HTML in a browser now.
5. **Check it.** `make config` (validates, prints the layout and the narration length). Run the G1 list in `<kit>/docs/review-checklist.md`.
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
