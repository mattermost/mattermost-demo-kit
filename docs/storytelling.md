# Storytelling rules

These rules come from the CrossGuard demo's review rounds. Follow them unless
the user says otherwise for a specific demo.

## Shape

A demo runs 2:30 to 3:30 and follows this arc:

| Scene | Kind | Purpose | Length |
|---|---|---|---|
| Cold open | Card | The problem, in the audience's words. No product name yet. | 15 to 20 s |
| Intro | Card | What the plugin is, in one sentence, and **how to read the screen**: what each window is, and what any colour or badge means. | 20 to 25 s |
| Setting | Stage | Who, where, when. One on-camera action that shows the plugin is set up deliberately (an admin enables or links something). | about 20 s |
| Value beats (2 to 4) | Stage | Each beat is one outcome. The feature that delivers it appears in passing. | 20 to 30 s each |
| Guardrail | Stage | What the plugin stops or flags, and who finds out. Optional but strong. | 25 to 30 s |
| Admin view | Stage | One glance at how an administrator sees or controls it. | about 15 s |
| Outcome | Card | Three or four outcome lines, the Mattermost logo, and any disclosure. | 10 to 15 s |

## Narration

- **Outcomes first.** Say what the user gets ("seconds later it's on the watch floor"), not what the software does ("the plugin serializes the post"). Name a feature only when the viewer needs it to follow the story.
- **One idea per sentence**, at about 140 words per minute. A stage scene's narration should take a little longer than its actions; the director pads to the narration.
- **No statistics or performance numbers.** Timestamps on screen are the evidence.
- **Credit the right component.** Every claim must match the ground-truth table. If a stand-in does something (an emulated guard, a fake external service), say what happens, not that the plugin does it.
- **Stand-ins by outcome only.** Never narrate or zoom on how an emulator works; real products differ. Disclose the stand-in on the outcome card.
- **Cue words for actions.** Write narration so the action it describes has a distinct word or phrase to cue on (`at: "check mark"`).
- **Read it aloud** before approving. Kokoro reads exactly what is written: spell out abbreviations you want spoken as words, and add names to the lexicon.

## Scenario

- **A real-life situation** the audience recognises, with stakes (a deadline, a safety risk, a customer waiting). Features show up because the story needs them.
- **Fictional and neutral:** invented places, people, organisations and markings (`// DEMO`). No real customers, agencies, units or brands other than Mattermost.
- **Small cast:** one camera user per window for the whole video, and one or two others who act through the API and appear as incoming posts.
- **Pre-roll that looks lived-in:** a couple of "yesterday" posts that set up the problem.
- Content the guardrail scene stops should be benign (a logistics note in another language, a file of the wrong type), never anything that reads as a real leak.

## Cards

- 2560x1440 HTML pages in the demo's `cards/`, styled with `base.css`. Large type: card text is read in a few seconds.
- The outcome card carries the Mattermost logo unaltered (`assets/`), and a disclosure line when a stand-in or fictional scenario is used.
- Flag outcome claims and logo use for marketing review before a demo is shared outside engineering.
