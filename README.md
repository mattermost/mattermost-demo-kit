# Mattermost plugin demo kit

Describe a demo to Claude Code and get a finished video: real Mattermost
servers in Docker, real browsers filmed on a virtual display, a generated
voice-over, and an automatic edit in the Mattermost house look: brand title and
end cards, lower thirds, camera pushes, whip pans and captions. Claude researches
the plugin, writes the story and script, builds the demo environment, films
it and edits it, and stops for your approval at the script, the rough cut and
the final cut.

Works on macOS, Linux and Windows (WSL 2). Everything runs in Docker.

## You need

- **Docker** (Docker Desktop, or Docker Engine on Linux), with about 15 GB free disk, and 4 CPUs and 8 GB of memory for Docker
- **git**, and the **GitHub CLI** logged in (`gh auth login`) for private or internal plugin repos
- **Claude Code**
- A **Mattermost Enterprise test license** file (without one, the product shows an unlicensed badge on camera)

## Start

```bash
git clone <this repo> && cd mattermost-demo-kit
claude
```

Then describe the demo, for example:

> Make a customer-facing demo of the Playbooks plugin: an on-call engineer
> runs an incident from alert to retrospective.

Demos aim for about 2 minutes (5 at most) unless you ask for another length.

On the first run Claude builds the recorder image (about 10 minutes, once),
asks for your license path, and saves it in `local.env` (never committed).
From there it works through the phases, and asks you to approve:

1. **Script and voice:** the story, scene by scene, and three narrator voices to pick from.
2. **Rough cut:** a quick 720p draft of the whole video.
3. **Final cut:** after your review notes are applied.

Results land in `demos/<name>/out/final/`: a 1440p 60 fps master, 1080p with
a caption file, 1080p with burned-in captions, and a thumbnail.

## By hand

Every step is a `make` target in the demo's folder (`make help`):

```bash
make new NAME=example        # demos/example/ from the template
cd demos/example             # edit demo.yaml: stack, stage, cast, script (docs/script-format.md)
make config                  # validate; show the layout and each scene's length against the budget
make fetch                   # plugin release and source
make audition                # hear voices; set meta.voice
make voice                   # narration
make verify                  # fresh stack, browser checks, screenshots in out/verify/
make rehearse                # unpaced run asserting every beat
make record                  # filmed take
make render DRAFT=1          # quick 720p/30 cut for review
make render                  # out/final/
make sheet                   # one contact sheet of every join and segment, for review
make still T="30 95"         # full frames of the cut
```

`make up` starts a demo's servers and prints their addresses
(`http://localhost:<port>`, password `password`) if you want to click around.

## What's inside

```
CLAUDE.md          how Claude uses this repo
.claude/skills/    make-demo (the whole production) plus one skill per phase
engine/            the kit: demo.py (CLI), demokit/ (config, stack, voice, edit), director/ (Playwright), brand/ (the house look), Dockerfile
bin/demo           runs kit commands in the recorder container
docs/              storytelling.md, look-and-camera.md, script-format.md, traps.md, review-checklist.md
templates/demo/    starting point for a new demo
demos/<name>/      one folder per demo; demos/crossguard/ is the complete reference
tests/             engine unit tests (make test)
```

| Skill | For |
|---|---|
| `make-demo` | The whole production, from your description to the final cut |
| `research-plugin` | What the plugin really does, traced in its code |
| `write-demo-script` | Story, cast, scenes and cards |
| `recording-env` | Docker, the recorder image, GitHub access, fixing the environment |
| `demo-env` | The demo's Mattermost servers and opening state |
| `build-stand-in` | Emulating an outside system the story needs |
| `narration` | Voices, pronunciation, timing |
| `film-demo` | Rehearsing, recording, custom actions |
| `edit-demo` | Cards, supers, camera, captions, exports, review rounds |

**Narration engines:** Kokoro (default) runs anywhere. Qwen3-TTS 1.7B (`meta.tts: qwen3`)
sounds more natural but needs Linux with an NVIDIA GPU (about 5 GB free video memory);
the kit sets up its host environment on first use. Claude asks which one you want.

**Linux host mode:** `make setup-host` and `export DEMO_RUNNER=host` run the kit on the
host instead of the container. Optional; the container is the default everywhere.

Never commit `local.env`, a license, `.cache/` or anything under `out/`; `.gitignore` covers them.
