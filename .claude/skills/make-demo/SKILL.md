---
name: make-demo
description: Produce an outcome-oriented, story-driven demo video of a Mattermost plugin with the demo kit, starting from the user's description of the demo and ending with the final cut, stopping for approval at script, rough cut and final. Use whenever the user describes a demo they want, or asks to make, plan, record, re-cut or update a demo video for any Mattermost plugin, or to resume one under demos/.
---

# Make a plugin demo video

You run the whole production with the user. The kit does the mechanical work;
you write the plugin-specific parts and keep the user in the loop at the gates.

**Kit location:** this skill's folder is `<kit>/.claude/skills/make-demo`, so
the kit root is three levels up. Every demo lives in `<kit>/demos/<name>/` and
is driven by `make` in that folder (`make help` lists the targets). Every kit
command runs in the recorder container; the host needs only Docker, git and gh.

Read before starting: `<kit>/docs/storytelling.md`, `<kit>/docs/look-and-camera.md`,
`<kit>/docs/script-format.md`, `<kit>/docs/traps.md`. Every demo uses the
Mattermost house look (brand cards, lower thirds, whip pans) and the house
runtime budget: about 2 minutes, 5 at most, unless the user asks otherwise. `<kit>/demos/crossguard/` is a complete worked example
(two servers, a stand-in guard, custom header and actions); read its
`demo.yaml` and `PLAN.md` when you need a pattern.

## Phases and gates

Keep `<demo>/PLAN.md` current: decisions, the ground-truth table, findings, and
which take the cut came from. Update it at the end of every phase.

| # | Phase | Do | Skill |
|---|---|---|---|
| 0 | Environment | `make -C <kit> doctor`; `make -C <kit> setup` if the recorder image is missing. Make sure `local.env` has `DEMO_LICENSE` (ask the user for the path). | `recording-env` |
| 1 | Intake | From the user's description, identify the plugin and its GitHub repo (`gh repo view mattermost/mattermost-plugin-<name>`, or ask), and what they want the demo to show. Ask once, in one message, only what the description leaves open: audience (customer-facing or internal) and what they should believe afterwards, target length (default about 2 minutes, 5 at most; set `meta.budget_s`), plugin version (default: latest release), anything that must or must not appear, and the **narration engine** (always ask unless the user named one; see below). `make -C <kit> new NAME=<name>`; in its `demo.yaml` set `sources:` (the plugin repo, at the release tag) and `stack.plugins` (the release); `make fetch`. Record the brief in PLAN.md. | |
| 1b | Research | Read the fetched source in `<kit>/.cache/src/`. Write the ground-truth table, what the plugin does not do, the setup it needs, and the stand-in list into PLAN.md. | `research-plugin` |
| 2 | Story and script | Propose two or three scenarios with real stakes; after the user picks, write the cast and scenes in `demo.yaml` with a `budget_s` and a `super` per scene, write the title and end cards (and an HTML intro card if the screen needs explaining), `make config` until it is within budget with no card warnings. Let the user hear voices: `make audition` for Kokoro; for Qwen3, `make voice SCENES=<one scene>` per candidate voice. | `write-demo-script`, `narration` |
| **G1** | **Script and voice approval** | Show the script as a table (scene, narration, what happens on screen) and the audition files. Run the G1 list in `docs/review-checklist.md`. Stop until the user approves. | |
| 3 | Spikes | Prove each risky beat on a throwaway run before building everything: can the camera user run the command, does the content check really pass or block this text, does enabling X replay history. Fold findings into the script and PLAN.md. | `demo-env` |
| 4 | Stack and stand-ins | Plugin setup in `hooks/setup.py`; stand-ins in `services/`; `make verify` passes. | `demo-env`, `build-stand-in` |
| 5 | Voice and filming | `make voice`; `make rehearse` passes three times in a row; `make record`. | `narration`, `film-demo` |
| 6 | Assembly | `make render DRAFT=1` (under a minute), `make sheet`, fix what the sheet shows. Run the G2 list. | `edit-demo` |
| **G2** | **Rough cut approval** | Give the user `out/final/<slug>-draft.mp4`, its runtime against the budget per scene, and known issues. Stop for review notes. | |
| 7 | Review rounds | Apply notes: script or voice changes need `make voice`, then `make record`, then a render; card, super or caption changes need only a render. Usually one or two rounds, each on a draft. Then the full `make render` (about 4 minutes). | `edit-demo` |
| **G3** | **Final approval** | Run the G3 list on the full render, then stop for approval. | |
| 8 | Wrap-up | Mark PLAN.md final with the source take; `make down`; list the deliverables with full paths; note open items such as marketing review. | |

## Narration engine

Unless the user's request names one, ask which engine to use, as part of the intake question:

- **Kokoro** (default): runs anywhere, inside the recorder, in about a minute per script. Good, slightly synthetic voice; anyone can re-render the demo.
- **Qwen3-TTS 1.7B**: a more natural voice with a plain-English style instruction, but it needs a Linux machine with an NVIDIA GPU (about 5 GB of free video memory), and so does anyone who later re-voices the demo. Not available on macOS yet.

Set `meta.tts` (and `meta.voice`) from the answer and record the choice in PLAN.md. Details: the `narration` skill.

## Rules

- Never skip a gate, and never treat silence or your own earlier summary as approval.
- Plugin behaviour comes from the plugin's code, not from guesses. When the story needs something the plugin does not do, either change the story or build a stand-in, and say which in PLAN.md.
- Describe stand-ins only by outcome, and disclose them on the end card.
- Keep it fictional: no real names, usernames or avatars on screen, including owners and "created by" labels.
- Over budget means trimming picture or cutting a scene, never speeding anything up; lengthen narration only as a last resort.
- Ask the user for credentials (licenses, tokens); never search the filesystem for them. The license path goes in `<kit>/local.env`.
- Do not stop, reset or reuse anything else running in Docker; demos run in their own compose project on their own ports. Pick ports no other demo in `demos/` uses.
- The user cannot see the recorder's display. Show progress with files: `out/verify/*.png`, failure screenshots in the take folder, and `make still T="..."` frames of the cut, which you can also look at yourself.
- New trap found? Add it to `<kit>/docs/traps.md` straight away. A hook action that a second demo also needs moves into the engine.
- Do not commit or push unless the user asks. Tell them what changed.
