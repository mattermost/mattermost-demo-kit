---
name: recording-env
description: Set up, check and repair the demo kit's recording environment (the recorder container with its virtual display, Chromium, ffmpeg, fonts and Kokoro TTS; Docker access; GitHub access for plugin releases and sources; the optional Linux GPU host mode). Use on a fresh machine, when `make doctor` or `make setup` fails, or when a take fails because of the display, browser, capture, voice or Docker.
---

# Recording environment

Everything that records, speaks and edits runs in one Docker image, the
recorder (`engine/Dockerfile`). `bin/demo` builds it on first use and runs every
kit command in it. The kit is mounted at the same path as on the host, and the
host's Docker socket is mounted too, so the demo's Mattermost servers run as
ordinary sibling containers. Nothing appears on the user's screen.

**Kit location:** three levels above this skill's folder (`<kit>/.claude/skills/<skill>`).

## Host prerequisites

| Need | Why | Check |
|---|---|---|
| Docker (Desktop on macOS, or on Windows with WSL 2; Engine on Linux), usable without sudo | The recorder and the demo stack | `docker info` |
| About 15 GB free disk | Image (about 4 GB), Mattermost images, takes | `df -h .` |
| 4 CPUs and 8 GB RAM for Docker | Two Mattermost servers plus Chromium plus capture | Docker Desktop settings |
| git | Cloning the kit and plugin sources | `git --version` |
| GitHub CLI, logged in (`gh auth login`) | Releases and sources from private or internal repos | `gh auth status` |
| A Mattermost Enterprise test license | No "unlicensed" badge on camera | Ask the user; `DEMO_LICENSE` in `local.env` |

Nothing else goes on the host: no Python, Node, ffmpeg or fonts.

## Set up and check

```bash
make setup                      # build the recorder image, cache the Kokoro voice model (about 10 minutes, once)
make doctor                     # recorder toolchain and Docker access
make -C demos/<name> doctor     # plus the demo's ports, license, sources and plugin bundles
```

The image tag is a hash of its inputs (`engine/Dockerfile`, `engine/requirements.txt`,
the director's `package-lock.json` and every demo's `requirements.txt`), so a
change to any of them rebuilds it on the next command.

## How it reaches things

- Servers publish their ports on the host. Inside the recorder they are reached at `host.docker.internal:<port>` (`DEMO_HOST`), and the stage browsers map each server's host name (`low.test`) there. The user can open `http://localhost:<port>` in their own browser.
- Stand-in panels and APIs must use `${DEMO_HOST}` in `demo.yaml`, and `ctx.cfg.host` (TypeScript) or `ctx.cfg["host"]` (Python) in hooks. Never hard-code 127.0.0.1.
- Host paths a demo names outside the kit (a local plugin checkout, the license) are mounted read-only at the same path.
- `make fetch` (also run before every command that needs the stack) clones `sources:` with the host's git and downloads release assets with `gh`, so private repos use the user's own login and no token enters the container. Without `gh`, public releases still download, and `GITHUB_TOKEN` is passed through if set.

## Voice on CPU or GPU

The recorder runs Kokoro on CPU; a 2-minute script renders in about a minute.
A demo with `meta.tts: qwen3` renders its narration on the host's NVIDIA GPU instead: `bin/demo`
builds that environment in `.cache/host-voice/qwen3/` on first use (a few GB, needs `uv` or
`python3 -m venv`), then the recorder does alignment and loudness as usual. macOS is not supported for qwen3 yet. On a
Linux machine with an NVIDIA GPU you may use host mode instead: install
`xvfb ffmpeg fonts-noto-core fonts-noto-cjk fonts-noto-color-emoji`, run
`make setup-host`, then `export DEMO_RUNNER=host`. Same commands, same output.

## Repair

| Problem | Fix |
|---|---|
| `cannot reach the Docker engine` | Start Docker. On Linux, add the user to the `docker` group (`sudo usermod -aG docker $USER`, then log in again). |
| `no Docker socket` (Colima, OrbStack, rootless Docker) | Set `DOCKER_HOST=unix:///path/to/docker.sock`. |
| The image build fails while downloading | Network or proxy; run `make setup` again. |
| `release ...: HTTP 404` or `git clone ... failed` | No access: `gh auth login`, or ask for access to the repo. |
| `did not answer /system/ping` | A host firewall blocking Docker's bridge, or another program on the port. Check `docker ps`; pick other ports in `stack.servers`. |
| Mattermost is very slow on Apple Silicon | The server images run under emulation (`linux/amd64`). Give Docker more CPU and memory, or set `stack.platform: linux/arm64` with an image that has arm64 builds. |
| `display :99 is in use` (host mode only) | `pkill -f 'Xvfb :99'`. In the recorder each run has its own display. |

More symptoms and fixes: `<kit>/docs/traps.md`.
