# House look

The Mattermost demo-video look, shared with the `product-demo` skill (taken
from the Agents COM demo, which followed mattermost.com). `engine/demokit/edit.py`
imports the drawing code from here, so kit videos match that skill's videos.

| Path | What | Origin |
|---|---|---|
| `assets/brand/mattermost.json` | Colours, font roles and sizes, card, lower-third and tag layout, motion | product-demo skill, unchanged |
| `assets/fonts/` | Special Gothic (variable) and JetBrains Mono, with their SIL Open Font License texts | product-demo skill, unchanged |
| `scripts/render_segment.py` | Brand cards, lower thirds, tags, camera framing (`resolve_focus`), whips | product-demo skill, unchanged; the kit imports its functions and does not run it |
| `scripts/contact_sheet.py` | One labelled image of many frames (`make sheet`) | product-demo skill, unchanged |

Keep the vendored files unchanged so a newer version of the skill can be
dropped in: copy the skill's `assets/brand/`, `assets/fonts/`,
`scripts/render_segment.py` and `scripts/contact_sheet.py` over these, then run
`make test` and re-render `demos/crossguard` (`make render DRAFT=1`). Put kit
behaviour in `engine/demokit/edit.py`, not here.

To change the look for every demo, edit `mattermost.json` (colours, sizes,
`fonts.*.axes` for weight and width, `motion`). Never add Trade Gothic Next,
mattermost.com's font: it is licensed through Adobe Fonts and must not be
bundled or uploaded.
