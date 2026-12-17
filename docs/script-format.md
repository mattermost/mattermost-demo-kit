# demo.yaml reference

One file per demo holds the stack, the stage, the cast and the script. Every
command reads it; `make config` validates it and prints the stage layout.
`demos/crossguard/demo.yaml` is a full worked example.

Strings may use `${VAR}` and `${VAR:-default}`. Values come from your shell,
then `<kit>/local.env` (gitignored, for machine-specific settings such as
`DEMO_LICENSE`), then `sources:` and `vars:`. A `vars` value that starts with
`./`, `../` or `~` becomes an absolute path (`~` is the host user's home, also
inside the recorder). `${DEMO_HOST}` is where published ports are reachable:
`host.docker.internal` in the recorder, `127.0.0.1` in host mode. Use it for
any stand-in URL.

## Top level

```yaml
sources:                    # git checkouts the demo needs; make fetch clones them into <kit>/.cache/src/
  PLUGIN_SRC: {git: "https://github.com/mattermost/mattermost-plugin-example.git", ref: v1.4.0}
  # PLUGIN_SRC set in local.env (an existing checkout) is used and mounted instead of cloning

vars:                       # optional; exported to compose, hooks and later ${...}
  SCHEMA_DIR: ${PLUGIN_SRC}/schema

meta:
  title: "Example: A Day at Harbor Ops"   # shown nowhere on screen; for humans
  slug: example-demo        # output file names; default: the folder name
  tts: kokoro               # kokoro (default, runs anywhere) or qwen3 (Qwen3-TTS 1.7B, Linux + NVIDIA GPU)
  voice: am_michael         # kokoro: am_michael, af_heart, bf_emma, ... (make audition); qwen3: aiden, ryan, ...
  speed: 1.0                # kokoro only
  seed: 1234                # qwen3: same seed + same text = identical audio
  style: "Speak as a calm, confident product-video narrator ..."   # qwen3: delivery instruction
  narration_tail_s: 0.6     # silence after a stage scene's narration
  label: HARBOR OPS         # lower-third label (the product area); default MATTERMOST
  budget_s: 120             # target runtime (default 120); make config and make render report against it
  max_s: 300                # hard maximum (default 300, or budget_s if larger)
  thumbnail: {scene: s3, offset_s: 6}   # default: middle of the first stage run
```

## stack

```yaml
stack:
  project: example-demo     # docker compose project; default: meta.slug
  image: mattermost/mattermost-enterprise-edition:10.11   # pin it
  license: ${DEMO_LICENSE:-}
  password: password        # every user's password
  subnet: 192.168.80.0/24   # optional fixed subnet
  platform: linux/amd64     # default; linux/arm64 runs natively on Apple Silicon if the image has it
  plugins:
    - release: {repo: mattermost/mattermost-plugin-example, tag: v1.4.0, asset: "*.tar.gz"}   # make fetch downloads it
      servers: [main]                       # default: every server
    # - bundle: ${PLUGIN_REPO}/dist/*.tar.gz   # or a local build (newest match); plugin id read from the bundle
  env: {MM_FEATUREFLAGS_SOMETHING: "true"}  # extra env on every server
  config: {PluginSettings: {Plugins: {com.example: {Setting: true}}}}   # config patch on every server
  servers:
    main: {port: 28085, site_name: Harbor Ops, theme: denim}   # host defaults to main.test
    # second: {port: 28086, theme: onyx, env: {...}, config: {...}, image: ...}
  services: services/compose.yml   # optional extra containers (stand-ins); paths relative to the demo
  setup_hook: hooks/setup.py       # optional plugin-specific setup
```

- Pick ports no other stack uses (the dev stack, the test stack, other demos).
- Themes: `denim` (default), `onyx`, or a full theme object.
- In `services/compose.yml` a server's container is `mattermost-<name>`, reachable on port 8065, and its database is `postgres-<name>`.
- The kit sets the defaults listed in `docs/traps.md` (no tours, no banners, full names, CRT off).

### An external stack

To film a Mattermost that something else starts and seeds (for example a
mattermost-preview dataset), set `external: true`. The kit then only checks the
servers answer and that `api_user` can sign in; it never starts, resets or
stops them, so reset them yourself before each take.

```yaml
stack:
  external: true
  password: ${DEMO_PASSWORD}  # the camera user's current password; DEMO_* shell variables reach the recorder
  api_user: priya.raman       # who the director signs in as for lookups; default: the first window's user
  servers:
    preview: {port: 8066, site_name: Meridian SOC}   # host defaults to preview.test, mapped to ${DEMO_HOST}
```

- `teams`, `preroll.backstory`, `preroll.clear_posts`, `plugins`, `license`, `services`, `setup_hook`, `env`, `config`, `image` and `theme` are setup the kit would skip, so `make config` rejects them.
- `cast` is optional and only names people in the stage header.
- Only users who can sign in with `password` can act: actions with another `user:` (such as `api_post`) fail unless the server lets that user sign in too.
- The demo folder can live outside the kit: `bin/demo --demo /path/to/demo <command>` mounts it at the same path.
- A server that isn't on this machine (a tunnel, a cloud instance) takes `url: https://<host>` instead of `port`; the browser and the API both use that address. `url: ${DEMO_SITE_URL:-}` films the local port unless the variable is set.

### hooks/setup.py

Runs after users, teams, channels, license, plugins, config and roles, and
before posts are cleared and backstory is seeded.

```python
def setup(ctx):             # required if the file exists
    s = ctx.servers["main"]          # also: s.api, s.spec, s.password
    s.admin.put("/api/v4/config/patch", {...})        # s.session("user") for anyone else
    team = s.team_id("harbor")
    channel = s.channel_id("harbor/ops")
    ctx.retry(lambda: s.admin.post(f"/plugins/com.example/api/v1/..."))   # plugin routes register late
    s.mmctl("plugin", "list")
    s.psql("UPDATE ...")

def after_preroll(ctx):     # optional: runs last, e.g. reset a stand-in
    urllib.request.urlopen(urllib.request.Request(f"http://{ctx.cfg['host']}:28090/reset", method="POST"))
```

## cast and teams

```yaml
cast:
  rkim:  {server: main, name: "Rosa Kim", role: "Harbor master",
          team_admin: [harbor], channel_admin: [harbor/ops], system_admin: false}
  tobi:  {server: main, name: "Tobi Adeyemi", role: "Pilot"}

teams:
  main:
    - name: harbor
      display: Harbor Operations
      members: [rkim, tobi]      # default: every cast member on that server
      channels:
        - {name: ops, display: Ops Desk}      # members default to the team's; private: true for private
```

`admin` (system admin) exists on every server and joins every team and channel.

## preroll

```yaml
preroll:
  clear_posts: true          # delete every post in the seeded channels (join and setup noise)
  backstory:
    - server: main
      channel: harbor/ops
      hours_ago: 21          # shows under "Yesterday"
      posts:
        - {user: tobi, text: "Fog bank rolling in at the north channel."}
  checks:                    # make verify; the kit also checks for join posts and banners
    - {window: main, visible: "Fog bank"}
    - {window: main, absent: "Welcome"}
```

## stage

```yaml
stage:
  screen: [2560, 1440]       # the capture; the edit exports 1440p and 1080p
  scale: 0.85                # default zoom for Mattermost windows (fits a full layout)
  header: {height: 100}      # or {height: 100, html: stage/header.html} for a custom header
  tag: "Fictional example"   # optional: a tag, top right, over every stage run
  windows:                   # left to right; widths must add up to the screen width
    - {name: main, server: main, user: rkim, path: /harbor/channels/ops,
       label: {title: "Harbor Ops", subtitle: "Rosa Kim, harbor master", badge: "INTERNAL", color: "#1c58d9"}}
    - {name: panel, url: "http://${DEMO_HOST}:28090/", width: 400}    # any web page, e.g. a stand-in's UI
  actions_hook: hooks/actions.ts   # optional extra actions
```

- A window without `width` shares what is left. Useful presets:
  - one window: `[{name: main, ...}]`
  - two users side by side: two windows of 1280
  - two servers and a middle panel: 1120 + 320 + 1120
- A Mattermost window waits for `ready` (default `#post_textbox`) before the take starts. Set `ready: null` for pages with no message box.
- The header's centre must stay plain: the director flashes it for audio sync.

## scenes

```yaml
scenes:
  - id: s0
    title: Cold open
    narration: >-
      Every scene needs narration.
    actions:
      - card:                                   # a card scene has only this action
          type: title
          label: A Harbor Ops story
          headline: ["Fog on the water.", "Pilots on the move."]   # second line in yellow
          subhead: "One plain line."
          footer: "A fictional scenario, recorded on a test server."
  - id: s1
    title: Fog
    super: "Weather alerts · Slash commands"   # lower third: the features this scene shows
    budget_s: 20                                # optional; make config reports against it
    narration: >-
      ...
    actions:
      - type: {window: main, text: "/weather north", submit: true, at: "checks", lead: 0.5}
```

### Cards

The edit draws cards in the house look (`docs/look-and-camera.md`). Card
headlines and list items do not wrap; `make config` warns when one will not fit.

| `type` | Fields |
|---|---|
| `title` | `label`, `headline` (one or two lines; the last of two is yellow), `subhead`, `footer` |
| `section` | `label` (default "Part"), `number`, `headline`, `subhead` |
| `end` | `label`, `headline`, `accent_words` (last N words yellow, default 1), `items` (numbered), `columns` (default 3), `availability`, `cta` |

`card: {html: cards/x.html}` lays a page styled with `cards/base.css` over the
brand background instead; keep the page transparent. Optional on any card:
`seed` (the background's pattern), and on HTML cards `background: title|section|end`.

A card lasts its narration plus about 1.9 s.

### Lower thirds

`super: "<text>"` on a stage scene, or `super: {text, label, start_s, hold_s}`.
Write features as `"Skills · Boards MCP"`; the dots turn yellow. It shows from
`start_s` (0.6 s) into the scene for `hold_s` (4.5 s), and always ends before
the scene's first zoom.

Any action can take `at: "<phrase>"` (start when the narrator reaches that
phrase, from `out/voice/words.json`) and `lead: <seconds>` (start that much
earlier). Without `at`, an action follows the previous one. Pacing applies only
to `make record`; `make rehearse` runs flat out.

`cut: true` on an action, usually a wait for something slow such as an AI
answer, cuts its middle from the video: the picture jumps from the start of the
wait to its end, and the narration carries on over the join. Later `at:` cues
in the scene are timed as if the wait were that short.

### Built-in actions

Posts go to the action's window's channel. API actions can use
`server` + `channel` (`team/channel`) instead of `window`.

| Action | Parameters | Does |
|---|---|---|
| `card` | `type` and its fields, or `html` | Marks a card scene (drawn by the edit, not filmed) |
| `reveal` | (any) | No-op marker for the first stage beat |
| `pause` | seconds | Waits (0.3 s at most when rehearsing) |
| `type` | `window, text, submit?, ref?, into?` | Clicks the message box (or `into` selector), types like a person, optionally sends; `ref` names the sent post |
| `paste` | `window, text, submit?, ref?, into?` | Types up to the first CJK character and pastes the rest |
| `api_post` | `window\|server+channel, user, text, ref?, root_ref?, file?` | Posts as another cast member; `file` is relative to the demo |
| `api_edit` | `window\|server+channel, user, ref, text` | Edits a post |
| `react` | `window, ref, emoji` | Hovers the post, opens the picker, picks the emoji |
| `click` | `window, text\|selector, exact?, timeout_s?` | Moves the cursor and clicks |
| `press` | `window, key` | A key press (`Escape`, `Control+K`) |
| `goto` | `window, path` | Navigates the window, then waits for its `ready` selector |
| `wait_post` | `window, contains, with_file?, timeout_s?` | Waits for a post containing the text |
| `wait_reaction` | `window, ref, emoji` | Waits until the reaction exists and renders |
| `wait_ephemeral` | `window, contains` | Waits for an only-you post; remembers it for `zoom on: ephemeral` |
| `wait_text` | `window, contains?, selector?, timeout_s?` | Waits for any UI text (modals, sidebars, plugin views) |
| `assert_absent` | `window, contains` | Fails if a post containing the text is present |
| `zoom` | `window, on, hold_s, level?` | Marks a camera push for the edit. `on`: `ephemeral`, `post:<ref>`, `selector:<css>`, `text:<string>`; `level`: `element` (1.35, default) or `region` (1.2) |

### hooks/actions.ts

```ts
import type {Hook} from '../../../engine/director/types.ts';

export const actions: Hook['actions'] = {
    wait_widget: async (ctx, p, scene) => {
        await ctx.pages[p.window].locator('.widget').waitFor();
    },
};
export const preflight: Hook['preflight'] = async (ctx) => { /* before the stage opens */ };
export const verify: Hook['verify'] = async (ctx, check) => { check('stand-in is up', true); };
export const teardown: Hook['teardown'] = async (ctx) => {};
```

`ctx` gives the pages, `api`, `channelId`, `refs`, `waitUntil`, `click`,
`typeHuman`, `sleep`, `at`, `sceneStart` and `markers` (see
`engine/director/types.ts`). A hook action used by two demos belongs in the
engine instead.

## Outputs

| Path | Made by |
|---|---|
| `out/resolved.json` | every command (the expanded config) |
| `out/voice/<scene>.wav`, `durations.json`, `words.json`, `texts.json`, `preview.wav` | `make voice` |
| `out/voice/raw/<scene>.wav` (qwen3 only, rendered on the host GPU) | `make voice` |
| `out/voice/auditions/<voice>.wav` | `make audition` |
| `out/verify/*.png` | `make verify` |
| `out/takes/<stamp>/capture.mp4`, `markers.json` | `make record` (`-rehearse` takes have no capture) |
| `out/final/<slug>-1440p.mp4` (60 fps master), `-1080p.mp4`, `-1080p-captions.mp4`, `.srt`, `-thumbnail.png` | `make render` |
| `out/final/<slug>-draft.mp4`, `-draft.srt` (720p, 30 fps, about 40 s to make) | `make render DRAFT=1` |
| `out/build/timeline.json` (scene starts, zooms, supers, segments in the cut) | `make render` |
| `out/stills/<seconds>.png` | `make still T="..."` |
| `out/stills/sheet.png` (every join and segment middle, or `T="..."`) | `make sheet` |
| `<kit>/.cache/src/`, `<kit>/.cache/plugins/` | `make fetch` (shared by all demos) |
