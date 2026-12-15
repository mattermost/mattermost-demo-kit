---
name: demo-env
description: Build, run and debug a demo's Mattermost environment with the demo kit (one or more servers in their own Docker Compose project, license, plugin bundle, cast, teams, channels, roles, plugin setup hook, back-dated backstory and a clean pre-roll), and verify it in real browsers. Use when setting up the stack for a new demo, when `make up`, `make reset` or `make verify` fails, or when the opening shot shows setup noise.
---

# Demo environment

Every take starts from an identical, freshly built stack: `make reset` tears it
down and rebuilds it (about 2 minutes), and `make verify`, `rehearse` and
`record` do that themselves.

**Kit location:** three levels above this skill's folder (`<kit>/.claude/skills/<skill>`). Format:
`<kit>/docs/script-format.md` (`stack`, `cast`, `teams`, `preroll`).

## How `make up` builds the pre-roll

1. Generates `out/stack/compose.yml` from `stack.servers` (one Postgres on tmpfs per server), merges `stack.services`, and runs `docker compose up` under project `stack.project`.
2. Creates `admin` (system admin) on every server first, then the cast.
3. Creates teams and channels and adds members.
4. Uploads the license, deploys and enables every plugin bundle (the plugin id is read from the bundle).
5. Applies the kit's display defaults, `stack.config` and each server's `config`, plus per-user preferences (no tours, no join messages, theme).
6. Grants `team_admin` and `channel_admin` roles.
7. Runs `hooks/setup.py: setup(ctx)`: plugin configuration and anything the plugin must do before filming.
8. Deletes every post in the seeded channels, seeds `preroll.backstory`, and back-dates it in Postgres.
9. Runs `after_preroll(ctx)` if the hook defines it.

## Building one

1. Choose ports no other stack or demo uses, and a project name (default `meta.slug`). Never stop or reuse anything else running in Docker.
2. Pin `stack.image` to a version the plugin supports (`min_server_version`).
3. Get the plugin: prefer a published release (`stack.plugins: [{release: {repo, tag, asset}}]`, downloaded by `make fetch`). Only if the demo needs unreleased work, use a local build: the user builds it (`make dist` in the plugin repo, which needs Go and Node), sets a variable such as `PLUGIN_REPO` in `local.env`, and `bundle: ${PLUGIN_REPO}/dist/*.tar.gz` points at it.
4. Put plugin settings in `stack.config` when they are static, or in `hooks/setup.py` when they need ids or ordering. Wrap the first plugin REST call in `ctx.retry(...)`.
5. External systems: real test instances only if the user provides them; otherwise a stand-in in `services/` (`build-stand-in` skill).
6. `make up`. The summary prints `http://localhost:<port>` for each server: the user can open it in their own browser (log in as a cast member, password `password`) and walk the beats by hand. You can drive the same beats with `make rehearse ONLY=...` and read its screenshots.
7. Add `preroll.checks` for anything the opening shot must or must not show, then `make verify` (fresh stack, browser checks, screenshots in `out/verify/`). Look at the screenshots.

## Debugging

- `docker compose -p <project> logs -f mattermost-<server>` (or the stand-in's service).
- `make up` refuses to run on a live stack; use `make reset`.
- A hook step fails with HTTP 403: the acting user lacks a role; act as `s.admin`, or grant the role in `cast`.
- A plugin route 404s: it registers late; use `ctx.retry`.
- The opening shot has noise: something posted after the clear step. Move it before, or delete it in `after_preroll`.
- History or links replay on camera: see the Story section of `<kit>/docs/traps.md`.

When you find something new, add it to `<kit>/docs/traps.md`.
