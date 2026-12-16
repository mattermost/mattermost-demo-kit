# Mattermost plugin demo kit

This repo makes outcome-oriented, story-driven demo videos of Mattermost
plugins: real Mattermost servers in Docker, real browsers filmed on a virtual
display, a generated voice-over, and an automatic edit. Everything runs inside
a recorder container, so the host needs only Docker, git and (for private or
internal repos) the GitHub CLI.

## When the user describes a demo

Any request to make, plan, record, re-cut or update a demo video, including a
plain description such as "a demo of Playbooks showing an incident run", is a
job for the **`make-demo` skill**. Load it and follow its phases and approval
gates. The other skills in `.claude/skills/` cover each phase.

## First session on a machine

1. `make doctor`. If the recorder image is missing, `make setup` builds it (about 10 minutes and 4 GB, once).
2. If `local.env` does not exist, copy `local.env.example` to `local.env`. Ask the user for the path to their Mattermost Enterprise test license and set `DEMO_LICENSE`. Never search the filesystem for a license or token; ask.
3. Private or internal plugin repos (for example MattermostFederal) need `gh auth login` on the host. Ask the user to run it if `make fetch` reports an access error.

## Rules

- Every kit command goes through `make` (or `bin/demo`), which runs it in the recorder container. Do not install Python, Node, ffmpeg or fonts on the host for the kit.
- A demo runs as its own Docker Compose project on its own ports. Never stop, reset or reuse containers that belong to anything else on the machine.
- Plugin code comes from `sources:` in the demo's `demo.yaml`, fetched into `.cache/src/` by `make fetch`. Read it there; never claim behaviour you have not traced in the code.
- Never commit or push unless the user asks. Never commit `local.env`, a license, `.cache/` or anything under a demo's `out/`.
- Every demo uses the house look and budget (about 2 minutes, 5 at most) unless the user asks otherwise. Change the look only in `engine/brand/assets/brand/mattermost.json`.
- New problem and fix found? Add it to `docs/traps.md`. An action or hook that a second demo needs belongs in `engine/`.
- Changing the engine: `make test`, then re-run `make rehearse` on `demos/crossguard` (the reference demo) before saying it works.

## Map

| Path | What |
|---|---|
| `engine/` | The kit: `demo.py` (CLI), `demokit/` (config, stack, voice, edit, env), `director/` (Playwright stage), `brand/` (the house look, vendored from the product-demo skill; keep it unchanged), `Dockerfile` (recorder image) |
| `bin/demo` | Runs kit commands in the recorder container; fetches releases and sources on the host |
| `docs/` | `storytelling.md` (story, runtime budget, narration), `look-and-camera.md` (cards, supers, camera, cuts), `script-format.md`, `traps.md`, `review-checklist.md` |
| `templates/demo/` | Starting point for a new demo (`make new NAME=<name>`) |
| `demos/<name>/` | One folder per demo: `demo.yaml`, `cards/`, `assets/`, `hooks/`, `services/`, `PLAN.md` |
| `demos/crossguard/` | Complete reference demo: two servers, a stand-in guard, custom header and actions |

Writing style for docs, scripts and cards: no em dashes; use commas, periods or parentheses.
