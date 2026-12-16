# Known traps

Every entry cost time on a real demo. The kit already handles the ones marked
**(kit)**; the rest are things a demo's script, hooks or stand-ins must get
right. Add a new trap here the moment you find one, with its symptom and fix.

## Recorder and host

| Symptom | Cause | Fix |
|---|---|---|
| `git clone` of a GitHub source fails with "could not read Username" | The host's git has no HTTPS credentials (it may use SSH) | **(kit)** GitHub sources clone with `gh repo clone`, using the gh login |
| A stand-in or server is unreachable from the stage | The URL says 127.0.0.1, which inside the recorder is the recorder itself | Use `${DEMO_HOST}` in `demo.yaml` and `ctx.cfg.host` in hooks |
| A file the demo names is missing inside the recorder | Host paths outside the kit are only visible if mounted | **(kit)** paths in `vars`, user-set `sources`, the license and local bundles are mounted read-only at the same path; anything else belongs in the demo folder or `.cache/` |
| Files in the kit end up owned by root (Linux) | The recorder ran as root | **(kit)** on Linux it runs as your user, with the Docker socket's group |

## Mattermost server

| Symptom | Cause | Fix |
|---|---|---|
| A cast member is a system admin, and a permission beat looks wrong | The first user created on a fresh server becomes system admin | **(kit)** `admin` is always created first |
| License upload fails: "test or development license ... production environment" | Test licenses need a test service environment | **(kit)** `MM_SERVICEENVIRONMENT=test` |
| "ENTRY EDITION" badge in the header | No license | Put `DEMO_LICENSE=<path>` in `<kit>/local.env` |
| A "Preview Mode" banner across the top | Email preview banner | **(kit)** `MM_EMAILSETTINGS_ENABLEPREVIEWMODEBANNER=false` (not `SERVICESETTINGS`) |
| The browser lands on "Open in the desktop app?" | Desktop landing page | **(kit)** `MM_SERVICESETTINGS_ENABLEDESKTOPLANDINGPAGE=false` |
| "X joined the channel" posts in the opening shot | Join and leave messages, plus setup posts | **(kit)** `join_leave` preference off, and `preroll.clear_posts` |
| Tours, tips and the onboarding checklist pop up mid-take | Per-user onboarding preferences | **(kit)** preferences set for every user |
| Replies vanish into a thread instead of showing inline | Collapsed reply threads | **(kit)** CRT off by default (`ServiceSettings.CollapsedThreads: disabled`); turn it back on in `stack.config` if the story needs threads |
| Remote or plugin users show as `user:remote-name` | Username display | **(kit)** `TeammateNameDisplay=full_name` |
| A slash command answers "submitted for approval" instead of acting | The user lacks the role (for example, channel admin without team admin) | Give the camera user the least role that works: `cast.<u>.team_admin` / `channel_admin`, and test it in `make verify` |
| A plugin REST call 404s right after `plugin enable` | The plugin's routes register a moment later | Wrap the first plugin call in `ctx.retry(...)` in `hooks/setup.py` |
| Back-dated posts show today's time | The API cannot set `create_at` for a normal user | **(kit)** `preroll.backstory` rewrites `createat` in Postgres |
| `mmctl` license upload, then `rm` fails | The server image has no `rm` | **(kit)** leave the file in `/tmp`; the container is tmpfs-backed anyway |
| Two servers on `localhost` share cookies | Cookies ignore the port | **(kit)** each server has its own host name (`<name>.test`), mapped to 127.0.0.1 in the stage browsers |
| An ephemeral (only-you) post never appears | It is pushed over the websocket only | Wait for it with `wait_ephemeral` after the stage is up; never post it during setup |
| Plugin secrets break after a config change in a hook | `GET /api/v4/config` masks secrets as `***`; writing that back stores the mask | Never write back a fetched config; `PUT /api/v4/config/patch` with only the keys you change |
| A real person's name shows on screen ("by Doug", an owner, an avatar) | Something the plugin shows was created by the admin or the user's own account | Create it as a cast member, or transfer ownership to one in `hooks/setup.py` |
| An unread badge or a bot DM appears in the sidebar mid-take | New bot messages bring hidden DMs back and mark channels unread | In setup, view every channel for each camera user (`POST /api/v4/channels/members/<uid>/view`) and hide DMs with the `direct_channel_show` preference; do it after anything that posts |

## Browser and stage

| Symptom | Cause | Fix |
|---|---|---|
| Chromium crashes on Xvfb | Sandbox and AppArmor | **(kit)** Playwright launches with `--no-sandbox` |
| A "Chrome for Testing" infobar eats the top of each window | Test build banner | **(kit)** `--test-type --disable-infobars` |
| Windows come out about 15% too small and overlap | Chromium reads `--window-position` and `--window-size` in device-independent pixels | **(kit)** both are divided by the window's scale |
| Browser login succeeds but the page shows the login screen | Mattermost sets the session cookie only when `X-Requested-With: XMLHttpRequest` is sent | **(kit)** the stage login sends it |
| Stage login fails: `getaddrinfo ENOTFOUND low.test` | Playwright's request API ignores the browser's host mapping; it only worked where `/etc/hosts` happened to list the name | **(kit)** the director logs in at the API address and gives the browser the session cookies |
| No mouse pointer in the footage | Playwright input never moves the X pointer, and x11grab draws none (`-draw_mouse 0`) | **(kit)** an injected cursor overlay with a click ripple |
| Unfocused windows show a "New Messages" line | Only one window has real focus | **(kit)** focus emulation over CDP. The line that does show as posts arrive is real product behaviour; keep it |
| The emoji picker click misses | The picker's `data-testid` is not the emoji name | **(kit)** `react` searches the name and clicks the first `emojiItem` |
| Typing CJK text does nothing or garbles | `keyboard.type` cannot type IME text | **(kit)** `paste` types up to the first CJK character and inserts the rest |
| A slash command stays in the message box (fast rehearsals) | The autocomplete list opens after typing ends and swallows Enter | **(kit)** `submit` confirms the box cleared, and dismisses the list and retries if not |
| `make record` fails: display :99 in use | A stale Xvfb from a crashed take | `pkill -f 'Xvfb :99'` (only that Xvfb) |
| Mattermost never finishes loading after an injected script | A MutationObserver that changes classes Mattermost also sets (for example removing `announcement-bar--fixed`) loops with the app | Hide UI with CSS only in any init script or hook; never fight Mattermost's own class changes |
| A plugin's page sits on the loading screen | Opening a plugin route as the first page, before the app has hydrated | `goto` a normal channel first, wait for `#post_textbox`, then go to the plugin route |
| An interactive dialog's select cannot be clicked | `[class*="control"]` also matches Bootstrap's `.form-control` | Target `input[id^="react-select"]` inside the dialog |

## Capture, voice and edit

| Symptom | Cause | Fix |
|---|---|---|
| Narration lands about 2 s early against the footage | ffmpeg's `-progress` clock lags the x11grab capture | **(kit)** the director flashes the header magenta; the edit finds the flash and shifts every marker |
| Zooms jitter or look soft | ffmpeg's `zoompan` rounds to whole pixels, and pushing past about 1.4x upscales the 1440p capture | **(kit)** the edit moves the camera at sub-pixel precision in Python (from the brand renderer) and caps zoom at 1.4 |
| Captions cover the thing a zoom is showing, or a lower third | Zoom targets and lower thirds sit low in the frame, where captions are | **(kit)** cues that overlap a zoom or a lower third move to the top (`{\an8}`) |
| A card headline runs off the edge | Brand cards do not wrap headlines or list items | `make config` warns; split the line, shorten it, or use `columns: 2` on an end card |
| A lower third covers what the scene is about | The composer and newest posts sit bottom-left, under the super | **(kit)** the lower third ends before the scene's first zoom; otherwise set `super.start_s` / `hold_s` so it shows while nothing happens at the bottom |
| A caption ends with one orphaned word | Splitting by length only | **(kit)** split by sentence first, then evenly, preferring commas |
| A name is mispronounced | Kokoro guesses from spelling | Add `Word: IPA` to the demo's `lexicon.yaml`, re-run `make voice`, listen to `out/voice/preview.wav` |
| An action parameter is missing (`zoom` fails reading `on`) | PyYAML follows YAML 1.1, where `on`, `off`, `yes` and `no` are booleans | **(kit)** the loader treats only `true` and `false` as booleans |
| qwen3 narration fails with CUDA out of memory | The 1.7B model needs about 4.6 GB of video memory, and another process (a second model, a game, GPU-heavy browser tabs) holds the rest | Close what holds the GPU (`nvidia-smi` lists it); `voice_host.py` warns when under 5 GB is free |
| qwen3 word times or captions drift | The model gives no word times; they come from forced alignment | **(kit)** `make voice` prints a confidence per scene and warns below 0.6; listen to that scene for a skipped or repeated word |
| An `at:` cue fails: "not in narration" | Narration changed after `make voice` | Re-run `make voice`. The kit refuses to record with stale narration |
| A scene overruns its narration | Real crossings or waits are slower than the words | Move the beat earlier with `at:` and `lead:`, or add words; the edit keeps the stage time either way |

## Story

| Symptom | Cause | Fix |
|---|---|---|
| Viewers do not know what they are looking at | The first stage scene starts mid-story | Add an HTML intro card after the cold open that names each window and any colour code |
| The demo sells the emulator, not the plugin | Narration or zooms dwell on a stand-in's internals | Describe a stand-in only by what it lets through or stops. Zoom on plugin surfaces |
| A claim is not true of the product | Narration credits the plugin with a stand-in's behaviour | Check every claim against the ground-truth table (`research-plugin` skill) |
| A content check passes something the story needs blocked (or blocks something it needs passed) | Raw Unicode emoji or symbols in post text | Use `:shortcode:` emoji in post text, and test every post body against the real rules in `make rehearse` |
| Pre-roll history crosses or syncs in the wrong order | Linking or enabling a feature replays existing posts | Seed backstory only where it will not be replayed, or link before seeding |
