---
name: film-demo
description: Rehearse and record a demo kit take (Playwright drives real Mattermost browsers on an Xvfb stage while ffmpeg captures it), add plugin-specific director actions, and debug failed or badly paced takes. Use when running make rehearse or make record, when a take fails or times out, or when a scene needs a new kind of on-screen action.
---

# Film a demo

**Kit location:** three levels above this skill's folder (`<kit>/.claude/skills/<skill>`). Actions are listed in
`<kit>/docs/script-format.md`; the director is `<kit>/engine/director/director.ts`.

## Loop

1. `make rehearse`: fresh stack, then every action unpaced with every wait asserted. `ONLY=s2,s3` for a subset (only if earlier scenes do not set up refs it needs). Repeat until it passes **three times in a row**; flaky beats get worse on camera.
2. `make record`: fresh stack, then the paced, filmed take in `out/takes/<stamp>/` (`capture.mp4`, `markers.json`). Read the per-scene log line `sN done (stage time, narration time)`.
3. `make render`, then watch it (`edit-demo` skill).

The director never sleeps a fixed time for something another server or service
does: it waits on the real DOM or API. Do the same in custom actions.

## When a take fails

- The log names the scene and action; `fail-<window>.png` screenshots are in the take folder.
- `timed out: ...`: the beat did not happen. Check it by hand (`make up`, open the window's URL) and in the server logs (`docker compose -p <project> logs mattermost-<server>`).
- `stack is not at pre-roll`: something posted before the take. Run `make reset`, or find what posts during setup.
- `cue "..." not in narration`: run `make voice`.
- `display :99 is in use`: `pkill -f 'Xvfb :99'`.
- The stage runs on the recorder's own virtual display, which nobody can watch live. Read `fail-<window>.png`, and after a successful take render it and pull frames with `make still T="..."`.

## Adding an action

Prefer built-ins (`click`, `goto`, `wait_text`, `press` reach most plugin UI).
Otherwise add it to the demo's `hooks/actions.ts` (`Hook` type in
`engine/director/types.ts`):

```ts
export const actions: Hook['actions'] = {
    open_widget: async (ctx, p) => {
        const page = ctx.pages[p.window];
        await ctx.click(p.window, page.locator('#channel-header button[aria-label="Widget"]'));
        await page.locator('.widget-panel').waitFor();
    },
};
```

Use `ctx.click`, `ctx.moveTo` and `ctx.typeHuman` for anything on camera, so the
cursor moves like a person. Honour `ctx.paced` for any deliberate pause. When a
second demo needs the same action, move it into the engine.

## Selectors

Prefer stable ids Mattermost already uses (`#post_textbox`, `#post_<id>`,
`#CENTER_reaction_<id>`, `#emojiPickerSearch`, `[data-testid=...]`) or visible
text. Check new selectors against the server version pinned in `stack.image`.
