# Storytelling rules

These rules come from the CrossGuard demo's review rounds and from the
Mattermost product-demo standard (the `product-demo` skill). Follow them unless
the user says otherwise for a specific demo. How the video looks (cards,
supers, camera, cuts) is in `look-and-camera.md`.

## Keep it short

Shorter is better, every time. **Aim for about 2 minutes; 5 minutes is the hard
maximum.** These are the defaults (`meta.budget_s: 120`, `meta.max_s: 300`);
when the user asks for a different length, set `budget_s` (and `max_s` if it is
over five minutes) and say so in PLAN.md. If the story does not fit, cut
features or split it into two videos; never speed things up.

- **Budget first.** Agree the total with the user at intake, then give each scene a budget in seconds (`budget_s` on the scene). Narration runs at about 2.4 words a second, so the words fix each scene's length. `make config` prints every scene's estimate against its budget.
- **Every second on screen earns its place.** Something the narration names is on screen, or it is a deliberate beat (the wide opening, a result landing). Everything else goes: waits, loading, mouse travel, repeated steps, long typing.
- **When picture and narration disagree, trim the picture first:** fewer or earlier actions, shorter typing, a tighter `at:`. Lengthen narration only when the picture cannot lose anything and the extra words tell the viewer something they need. Never pad narration to cover dead picture.
- **Fewer, better scenes.** One clear payoff per scene. Merge or cut a scene whose payoff repeats another's.
- **Optional pieces are off by default in short videos:** no section cards under about 2 minutes, an intro card only when the screen needs explaining (more than one window, or a colour code).
- Report the runtime against the budget at the rough cut and the final, per scene.

## Shape

| Scene | Kind | Purpose | Length (2-minute budget) |
|---|---|---|---|
| Cold open | Title card | The stakes, in the audience's words. No product name yet. | 8 to 12 s |
| Intro (optional) | HTML card | What the plugin is, in one sentence, and **how to read the screen**: what each window is, what any colour or badge means. | 12 to 20 s |
| Setting | Stage | Who, where, when. One on-camera action that shows the plugin is set up deliberately (an admin enables or links something). | about 15 s |
| Value beats (2 to 3) | Stage | Each beat is one outcome. The feature that delivers it appears in passing. | 15 to 25 s each |
| Guardrail (optional) | Stage | What the plugin stops or flags, and who finds out. | about 20 s |
| Admin view (optional) | Stage | One glance at how an administrator sees or controls it. | about 10 s |
| Outcome | End card | A short recap of what the viewer saw, any disclosure, a call to action. | 6 to 10 s |

Longer budgets add value beats, or chapters with `section` cards, not longer scenes.

## Story

- **Stakes.** A routine task feels low-stakes. Prefer a concrete, high-consequence situation the audience recognises (an outage and its review, a security incident, a disaster response, a deadline). Then check that **every scene has a reason to exist in that story**; if a feature cannot earn its place, cut it or change what the scene produces.
- **Audience and outcome.** Know who is watching (a customer's operators, executives, an internal meeting) and what they should believe afterwards. Write it in PLAN.md.
- **Features and their status.** List every feature per scene and confirm it works on the pinned version (`research-plugin`). Never assume a feature from another server or a newer release.
- **Small cast:** one camera user per window for the whole video, and one or two others who act through the API and appear as incoming posts.
- **Pre-roll that looks lived-in:** a couple of "yesterday" posts that set up the problem.

## Fictional by default

- Fictional organisations, places, people and usernames. No real customers, agencies, units or brands other than Mattermost. Never show the user's or a colleague's real name, username or avatar, including on anything the plugin shows as "created by" or "owned by"; give ownership to a cast member.
- Fictional markings (`// DEMO`) and benign content. Content a guardrail stops is harmless (a logistics note in another language, a file of the wrong type), never anything that reads as a real leak.
- Say it on screen: the title card's footer says the scenario is fictional (and, if true, recorded on a test server). Fictional source material shown on screen (a report, notes) gets a `stage.tag` such as "Fictional example".
- Internally consistent details: owners, dates and numbers in posts and files agree with each other.

## Narration

- **Outcomes first.** Say what the user gets ("seconds later it's on the watch floor"), not what the software does ("the plugin serializes the post"). Name a feature only when the viewer needs it to follow the story.
- **What's on screen now.** Every sentence describes what the viewer sees at that moment. If a line talks about something not on screen, change the picture or drop the line.
- **Open with the stakes** in one or two sentences; **close with a short recap** of what the viewer saw and a call to action.
- **One idea per sentence**, plain spoken English, no warm-up sentences. Cut words before adding them, and never say the same thing twice.
- **No em dashes, no rule-of-three taglines, no "seamlessly" or "effortlessly", no exclamation marks.**
- **No statistics or performance numbers.** Timestamps on screen are the evidence.
- **Credit the right component.** Every claim matches the ground-truth table. If a stand-in does something (an emulated guard, a fake external service), say what happens, not that the plugin does it.
- **Stand-ins by outcome only.** Never narrate or zoom on how an emulator works; real products differ. Disclose the stand-in on the end card.
- **Cue words for actions.** Write narration so each action it describes has a distinct word or phrase to cue on (`at: "check mark"`).
- **Shape delivery with the words.** Kokoro controls pace, not emphasis: short sentences, the key word near the end, commas where a breath belongs. Read it aloud before approving; spell out abbreviations you want spoken as words, and add names to the lexicon.

## On-camera interaction

- Keep what the viewer watches being typed short. Long input is dead time; move the detail into seeded data or an `api_post` by another cast member.
- Repetitive steps (confirmations, permission dialogs, setup clicks): show one where the narration explains it, and do the rest in setup.
- Slow things (a plugin call, a cross-server relay) start before the narration needs their result, so nobody watches a spinner.
- Keep new or redesigned UI visible when it is part of the message, and name it in the narration.
- Product bugs you notice (a stray banner, a wrong label): keep them out of frame and list them for the user.

## Cards

Cards use the house look (`look-and-camera.md`): declare `title`, `section` and
`end` cards in `demo.yaml` and let the edit draw them. Use an HTML card (styled
with `cards/base.css`, transparent background) only for a diagram the brand
cards cannot draw, such as the intro's map of the windows. Card text is read
in a few seconds: short lines, sentence case, product names as Mattermost
writes them. Flag outcome claims for marketing review before a demo is shared
outside engineering.
