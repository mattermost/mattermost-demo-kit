# Plugin Demo Kit: Plan and status

Status: phases A, B, C and E built (2026-12-15). Phase D (a second plugin) waits on the choice of plugin.

## Goal

Turn the CrossGuard demo pipeline (`~/Development/mattermost/crossguard-demo`)
into a repeatable process for outcome-oriented, story-driven demo videos of
Mattermost plugins:

- **A toolkit** (`engine/`) that does the mechanical work: stack bring-up, the filmed browser stage, narration, the edit and captions.
- **Claude Code skills** (`.claude/skills/`) that run the process with the user and stop for approval at the script, the rough cut and the final cut.
- **Proof that it generalises:** the CrossGuard demo rebuilt on the kit (`demos/crossguard/`), then a second, single-server plugin.

Decisions (2026-12-15): a new git repo (the user inits and pushes it); demos
live in `demos/`; Claude skills with gates rather than a scaffold CLI or an
autonomous mode; skills are project skills in `.claude/skills/` (no install).

Revised the same day: **any Mattermost staff member clones the repo on a fresh
machine, runs Claude Code and describes a demo.** So:

- Everything runs in a recorder container (`engine/Dockerfile`, `bin/demo`). Host needs: Docker, git, gh, Claude Code. Works on macOS, Linux and Windows (WSL 2). Voice on CPU in the container; Linux GPU host mode stays optional (`DEMO_RUNNER=host`).
- Plugins come from GitHub releases (`stack.plugins[].release`), sources from `sources:`; both fetched on the host with the user's own gh/git login, so private and internal repos work without tokens in the container. A local build remains possible (`bundle:`).
- A root `CLAUDE.md` routes any demo description to the `make-demo` skill, and covers first-run setup and the license.

## What was built

| Part | Where | Notes |
|---|---|---|
| CLI | `engine/demo.py` | doctor, setup, new, config, up, down, reset, voice, audition, verify, rehearse, record, render. Each demo's Makefile includes `engine/demo.mk`. |
| Config | `engine/demokit/config.py` | One `demo.yaml` per demo: `${VAR}` expansion, `local.env`, defaults, stage layout for any number of windows. Writes `out/resolved.json` for the director. |
| Stack | `engine/demokit/stack.py` | Generates compose for N servers, plus the demo's own services; admin-first users, cast, teams, channels, license, plugins, config, preferences, roles, setup hook, post clearing, back-dated backstory. |
| Voice | `engine/demokit/voice.py` | Kokoro on GPU or CPU, auditions, base and per-demo lexicon, word timings; recording refuses stale narration. |
| Director | `engine/director/` | Generic stage from config; built-in actions (adds `click`, `press`, `goto`, `wait_text` and zooms on posts, selectors or text); hook interface (`actions`, `preflight`, `verify`, `teardown`); `--verify` mode; default header generator. |
| Edit | `engine/demokit/edit.py` | Cards and stage runs in script order (cards may sit between stage scenes), sync flash, camera, supers, whips, captions, exports, thumbnail, draft cut. |
| House look | `engine/brand/` | Brand file, fonts and drawing code vendored unchanged from the `product-demo` skill (2026-12-15), so kit videos match other Mattermost product demos. |
| Environment | `engine/demokit/env.py` | `doctor` (packages, ffmpeg filters, fonts, GPU, toolchains, ports, license, bundles) and `setup`. |
| Skills | `.claude/skills/*/SKILL.md` | make-demo, research-plugin, write-demo-script, recording-env, demo-env, build-stand-in, narration, film-demo, edit-demo. Project skills: they load when Claude Code runs in the kit repo, with no install step. |
| Knowledge | `docs/` | script-format, storytelling, traps (about 35 entries), review-checklist. |
| Template | `templates/demo/` | One server, two users side by side, cards, hooks, PLAN.md skeleton. |
| Tests | `tests/` | 20 unit tests (config, layout, captions, zooms, segment planning, template). |

## Phases

| # | Phase | Status |
|---|---|---|
| A | Extract the engine | Done |
| B | Port CrossGuard | Done. `make verify` 10/10; a recorded take and render through the kit (see below). |
| C | Skills and references | Done |
| D | Second plugin, single server, end to end with the user through G1 to G3 | **Open: choose the plugin** |
| E | README, tidy-up | Done. The old `crossguard-demo/` folder was deleted on 2026-12-15. |
| F | Adopt the `product-demo` skill's standard | Done 2026-12-15: its brand look (cards, lower thirds, tags, whips, 60 fps, focus framing capped at 1.4), runtime budget (about 2 minutes, 5 at most, overridable per demo) and writing, camera, cut and QA rules. Not adopted: its per-segment Playwright clips, the Teams frame and the `am_liam` default voice (the kit keeps `am_michael`). CrossGuard re-rendered in the new look. |

## Port acceptance (phase B)

Passed: see "Port check" below.

## Open questions

1. Which single-server plugin proves the kit (phase D)? Best: visible UI, no external dependencies or an easy stand-in.
2. Repo owner: personal GitHub, MattermostFederal, or mattermost.

## Port check (2026-12-15)

Take `demos/crossguard/out/takes/2026-12-15T17-15-36`, rendered with `make render`:

| Scene | Original take 5 | Kit take |
|---|---|---|
| s1 | 20.3 s | 20.4 s |
| s2 | 24.3 s | 24.3 s |
| s3 | 25.5 s | 25.5 s |
| s4 | 32.9 s | 32.9 s |
| s5 | 16.5 s | 16.5 s |
| Sync shift | +2.06 s | +2.06 s |
| Total cut | 2:50.5 | 2:50.6 |

Frames at 1:58 and 2:30 match the original cut (same captions, zooms and status view).
`make verify` 10/10, guard tests 20/20, engine tests 21/21.

Bugs the port found and fixed in the kit (the first two are now in `docs/traps.md`):

- PyYAML read the key `on:` as a boolean; the loader now uses YAML 1.2 booleans.
- In fast rehearsals the slash-command autocomplete swallowed Enter; `submit` now confirms the message left the box.
- The caption splitter could leave a final cue over 84 characters after an early comma break (unit test).
