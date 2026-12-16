# Look, camera and cuts

Every demo uses the same Mattermost house look, shared with the `product-demo`
skill's videos: the same brand file, fonts, cards, supers and motion. The edit
(`make render`) applies it; a demo only supplies the words. Change the look in
`engine/brand/assets/brand/mattermost.json`, never in a demo or in the code.

## What the edit does

| Element | How it looks | In demo.yaml |
|---|---|---|
| **Title card** | Mono label, a two-line heavy headline with the **second line in yellow**, one subhead line, a thin rule, a mono footer saying the scenario is fictional. Fades up from black. | `card: {type: title, label, headline: [line1, line2], subhead, footer}` |
| **Section card** | Yellow bar, yellow mono number ("PART 02"), the section name, optional subhead. For chaptering videos over about 2 minutes. | `card: {type: section, number: "02", headline, subhead}` |
| **End card** | Mono label ("WHAT YOU SAW"), headline with the last word(s) in yellow, a numbered list (`01` to `0n`), an availability or disclosure line, an optional yellow call to action. Fades out to black. | `card: {type: end, label, headline, accent_words: 1, items: [...], columns: 3, availability, cta}` |
| **HTML card** | Your page (brand fonts and colours from `cards/base.css`) laid over the moving brand background. Only for diagrams. | `card: {html: cards/x.html}` |
| **Lower third** | Bottom-left dark panel, yellow bar, a mono label (the product area) and the scene's features in bold, separated by yellow dots. Shows from just after the scene starts until its first zoom, at most 4.5 s. | `super: "Feature one · Feature two"` on a stage scene; label from `meta.label` |
| **Tag** | Small dark panel, top right, mono capitals. Persistent over every stage run. | `stage.tag: "Fictional example"` |
| **Joins** | A whip pan (0.3 s horizontal slide with motion blur) between every card and stage run. Fades only from black at the very start and to black at the very end. | automatic |
| **Camera** | Eased pushes to the subject of each `zoom`, held, then eased back out; between nearby zooms the camera pans across instead. | `zoom: {window, on, hold_s, level}` |
| **Frame rate** | 60 fps output (the capture is 30 fps; camera moves and whips render at 60). | automatic |

**Typography.** Special Gothic (heavy, bold and regular weights, tuned to
stand in for mattermost.com's Trade Gothic Next) and JetBrains Mono for labels,
both SIL Open Font License and bundled in `engine/brand/assets/fonts/`. Trade
Gothic Next is licensed through Adobe Fonts and must never be requested,
attached or bundled.

**Colour.** Background `#0D0E1A`, glow `#1C58D9`, accent yellow `#FFBC1F`,
text `#F4F5F7`, body `#DDDFE4`, muted `#A8ACB3`, rules `#464C5C`.

**Copy on screen.** Sentence case for headlines and features, capitals only in
mono labels, product and feature names as Mattermost writes them, no
exclamation marks. Card headlines do not wrap: `make config` warns when a line
or list item will not fit.

## Camera and composition

Every camera move shows the viewer the thing the narration is talking about,
with enough of the surrounding UI that they know where it is. Plan the camera
from the narration, not from the recording.

- **One subject per beat.** For each sentence, decide the subject (the one element it is about) and its context (the nearest container that says where it lives). The `zoom` action's `on:` names the subject; pick a target that includes its context when the subject alone is tiny (the post, not just its badge).
- **Zoom levels.** `level: element` (1.35, the default) for one post, notice, button or field; `level: region` (1.2) for a panel, a thread, a table or a modal. The edit never goes above 1.4, where the 1440p capture stays sharp at 1080p, and lowers the zoom when the subject does not fit.
- **Anchoring is automatic.** A subject near an edge or corner keeps that edge in frame (the composer and newest posts anchor to the bottom, a right-hand window to the right); others are centred. The render prints one `focus` line per zoom and a `WARNING` when the subject does not fit or sits under a lower third.
- **Arrive before the action, hold after it.** Place the `zoom` just as the subject appears, and hold (`hold_s`) at least 1.5 s or until the sentence about it ends. One move per beat; never stack a zoom on a whip or a super's entrance.
- **Safe areas.** While a lower third is on (bottom left, bottom ~22%), keep subjects out of it: the edit ends a scene's lower third before its first zoom, so start zooms on bottom subjects after the opening seconds. While a tag is on, keep the top-right corner clear.
- **Readable text.** Text the viewer must read should be about 16 px tall in the 1080p cut. A two-window stage at `scale: 0.85` puts body text well under that even at 1.4, so never make the narration depend on reading a post word for word: say what it means.
- **Check it.** `make sheet` writes one contact sheet of every join and segment middle; `make sheet T="41.5 118.6"` shows chosen moments. Look at every tile: subject fully in frame, readable, clear of supers, with a landmark (window header, channel name) visible.

## Cut rules

- **Same screen, no cut; a different screen, a whip.** A stage run is one continuous shot of the whole stage; the edit whips between it and every card.
- **Cut waits; don't speed them up.** The kit cannot cut inside a stage run, so keep waits out of the picture: start slow work earlier with `at:` and `lead:`, or let it happen during narration that is about something else on screen.
- **Don't hang on confirmations.** A success message gets about 3 s on screen before the next beat.
- **Picture follows the voice.** The action a sentence names happens on the word that names it (`at:` cues).
- **Show the admin story where admins actually work** (the System Console or the plugin's own admin view), unless a per-object setting is the point.
