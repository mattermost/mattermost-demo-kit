# CrossGuard Demo Video: Production Plan

Status: FINAL (approved 2026-12-15), re-rendered in the house look the same day (section 13, card copy awaiting review). Deliverables in out/final/; source take out/takes/2026-12-15T17-40-11 (kit). Voice: am_michael.

## 1. Goal

A 3:30 to 4:00 minute video that sells CrossGuard on outcomes, told as a
story. The features come up incidentally as the story unfolds:

- Side-by-side low-side and high-side browsers, with a live guard panel between them.
- Posts, edits, threads and an image travel from the low side to the high side in seconds.
- Only emoji reactions travel from the high side to the low side. A high-side text reply is visibly held back.
- A post containing Chinese characters is stopped at the boundary, and its author is told right away.
- A generated narrator voice (Kokoro, running locally on the GPU) with burned-in captions.

Deliverables:

- `crossguard-demo-1080p.mp4` (H.264/AAC, the primary file).
- `crossguard-demo-1440p.mp4` (a master for zoom crops).
- A sidecar `.srt` caption file.
- A thumbnail.
- The whole pipeline in this folder, so the video can be re-rendered after a UI or script change with one command.

## 2. Ground truth: what the product does, and what the guard does

Research in the plugin repo found two gaps between the requested demo and
what the plugin does today. Your decision closes both: a small software
CDS (the "demo guard") sits in the transport path. It enforces only the
rules this demo needs. The narration must credit each behaviour to the
right component.

| Behaviour on screen | Who does it | Source |
|---|---|---|
| Posts, edits, threads, files and reactions relayed | CrossGuard plus the core shared-channels framework | `server/hooks.go:182`, `server/inbound.go:332` |
| Explicit opt-in (team, then channel, inbound accept) | CrossGuard | `/crossguard init-team`, `init-channel`, `server/prompt.go` |
| The author gets an instant non-conformance notice for Chinese text | CrossGuard (`infodas-sgwx` profile, `constraint_warn_authors`) | `server/hooks.go:662-670` |
| The Chinese post never reaches the high side | **Demo guard** (validates against the infodas-sgwx XSD) | Plugin is report-only: `server/hooks.go:866`, `server/wire/enforce.go:30-35` |
| Only reactions cross from high to low | **Demo guard** (allow-list on envelope content) | The plugin has no per-type filter (`server/config/config.go:136-212`) |
| Every decision is auditable, and no content is logged | CrossGuard logs plus the demo guard's decision log | CLAUDE.md logging rules |

The exact author notice text:

> This message was sent to {remote}, but it does not conform to the Infodas
> SGWX compliance profile for this connection, so the cross-domain guard may
> reject it: its message text contains characters that are not allowed
> (U+8D27, U+8239, ...).

The narration must not claim CrossGuard blocked the post. It flags the
post, and the guard stops it. That split is a real selling point:
CrossGuard works *with* an accredited CDS and does not replace it.

The final card carries a disclosure line: *"Guard shown is a demonstration
stand-in. In production, CrossGuard works with your accredited
cross-domain solution."* All classification markings are notional
(`UNCLASSIFIED // DEMO`, `SECRET // DEMO`).

## 3. Story

**Setting (fictional):** Typhoon Kestrel has hit the island of Port Arlen.

- **Low side (green):** the *Coalition Relief Network*, unclassified. Coalition liaison officers and NGO partners work here.
- **High side (red):** the *JTF Operations Center*, classified. The watch floor fuses field reports with sensitive sources.
- **Before CrossGuard:** field reports reached the watch floor by email-to-print, USB transfer, or someone retyping them, and nothing came back.

**Cast** (local demo users, with generated initials avatars and no real photos):

| Side | Username | Display name | Role |
|---|---|---|---|
| Low | `sortiz` | Lt. Sam Ortiz | Coalition liaison at the port |
| Low | `pnair` | Priya Nair | NGO logistics coordinator |
| High | `amorgan` | Capt. Alex Morgan | JTF watch officer |
| High | `jlee` | Jordan Lee | Intelligence analyst |

Channels are linked on both sides: `typhoon-kestrel` on low, and
`typhoon-kestrel-ops` on high.

### Scene list and draft narration

Timings assume a narrator pace of about 150 words per minute. The
narration is a draft for review.

**S0. Cold open (0:00-0:20).** Title card: two network zones with a guard
between them.

> When disaster strikes, the people with ground truth and the people with
> the full picture work on different networks. Every hour a report spends
> crossing that gap is an hour of decisions made blind.

**S1. Two worlds (0:20-0:40).** Reveal the three-panel stage: low (green
banner), guard (idle), high (red banner). An admin runs
`/crossguard init-channel` on low, and the link confirmation post appears.

> Port Arlen, day two after Typhoon Kestrel. Coalition partners coordinate
> on an unclassified network. The Joint Task Force runs operations on a
> classified one. With CrossGuard, an administrator links one channel to
> the other, and nothing crosses that they haven't explicitly approved.

**S2. Ground truth flows up (0:40-1:25).**

- Sam posts: *"Route 4 bridge over the Kalo River is out. Convoys rerouting via Route 9, adds about 40 minutes."*
- The guard shows PASS (schema valid), and the post lands on the high side in seconds as `sortiz` from the coalition remote.
- Priya posts a shelter photo: *"Arlen High School shelter at 80% (412 of 520). Need water and cots by 1800."*
- The photo crosses.
- Priya edits 412 to 436, and the edit appears on the high side.

> Sam reports a washed-out bridge. Seconds later it's on the watch floor,
> same author, same timestamp, no email chain, no USB stick, no one
> retyping it. Priya's shelter update follows, photo included. And when
> she corrects the numbers, the correction follows too. The high side is
> working from the field's latest picture, not yesterday's.

**S3. Acknowledged, not exposed (1:25-2:10).**

- On the high side, Jordan replies in the thread with notional detail: *"Imagery shows the second span is down too. Holding the Route 9 assessment at this level."*
- The guard shows HELD (text is not releasable high to low), and nothing appears on the low side.
- Alex reacts ✅ to the bridge post and 👀 to the shelter post.
- The guard shows PASS (reaction), and the reactions appear on the low side.
- Sam sees ✅.

> On the high side, analysts discuss what they know, and it stays there.
> The guard won't release their words. But the field still needs to know
> they've been heard. So the watch officer answers the way anyone would,
> with a reaction. A check mark: actioned. Eyes: we're on it. The guard
> releases reactions, and who reacted, and nothing else. The field gets its signal.
> Nothing sensitive leaves.

**S4. Content the guard can't inspect (2:10-2:55).**

- Priya pastes a message forwarded from a donor's shipping agent: *"货船周四抵达三号码头，载有饮用水和发电机。"* ("The cargo ship arrives at Pier 3 on Thursday with drinking water and generators.")
- The CrossGuard ephemeral notice appears to Priya at once.
- The guard shows BLOCKED (characters outside the accredited set), and nothing appears on the high side.
- Priya posts the English translation, it crosses, and Alex reacts 👍.

> Priya forwards an update straight from a donor's shipping agent, in
> Chinese. The guard's accredited policy only admits text it can inspect,
> so it stops the message at the boundary. Priya doesn't have to find out
> tomorrow. CrossGuard checks every message against the guard's own
> schema before it leaves, and tells her the moment she hits send. She
> posts the translation, and seconds later the watch floor knows
> water and generators land Thursday.

**S5. Proof for the accreditor (2:55-3:25).**

- Zoom on the guard's decision log: PASS, HELD and BLOCKED, by identifier only.
- Cut to a high-side `/crossguard status` and the admin console Remotes page.

> Every crossing and every refusal is recorded, by identifier, never by
> content. CrossGuard speaks the guard's schema, works over the
> transports your accreditation already allows, and keeps policy where it
> belongs: in the guard.

**S6. Outcome close (3:25-3:45).**

- Outcome card:
  - *Field reports in seconds, not hours.*
  - *One-way by policy, enforced at the guard.*
  - *Auditable, schema-bound, accreditation-friendly.*
  - *Your people stay in Mattermost.*
- Mattermost logo and disclosure line.

> Faster decisions. No new spillage risk. One familiar place to work.
> CrossGuard for Mattermost.

All outcome claims are qualitative or shown on screen. The video quotes
no performance statistics, and the on-screen timestamps are the
evidence.

## 4. Architecture

```
 low.test (A)                   demo guard (cds)                   high.test (B)
 Mattermost + CrossGuard  --->  POST /relay/messages/{conn}  --->  Mattermost + CrossGuard
   outbound: crossguard-direct    validate XSD (infodas-sgwx)        inbound: crossguard-direct
   endpoint_url=http://cds:8080   allow-list per direction
   format=xml, profile=infodas    renumber Sequence after drops
   warn_authors=true              SSE decision feed -> guard panel
 Mattermost + CrossGuard  <---  POST /relay/messages/{conn}  <---  outbound: crossguard-direct
   inbound: crossguard-direct                                       endpoint_url=http://cds:8080
```

### 4.1 Demo guard (`cds/`)

The guard is written in Python 3.12 with `aiohttp` and `xmlschema`, and
runs as a container named `cds` on the demo compose network. The Direct
transport allows http to a dotless host, so no TLS is needed for the demo.

It implements the "What the appliance must do" contract in
`docs/relay-https-interface.md`:

- It forwards the method, path, `X-Crossguard-Token`, `Content-Type`, every `X-` file header, and the body.
- On a pass, it returns the receiver's own status.
- It never logs the token or the body.

Rules, chosen by `{connName}` in the path:

- **Low to high, messages:**
  - Validate the envelope against `schema/profiles/infodas-sgwx/crossguard-infodas-sgwx.xsd`, read from the plugin repo at build time.
  - On a pass, forward it.
  - On a failure, drop it, answer `202`, and emit `BLOCKED` with the first violation's code points (code points only, never text).
- **Low to high, files:** pass attachments whose filename matches the profile's printable-ASCII rule. Otherwise answer `202` and emit `BLOCKED`.
- **High to low, messages:** pass an envelope only if its `SyncMsg` contains nothing but `ChannelId`, `Users` and `Reactions`.
  - `Users` must pass. Core applies a remote reaction only when the reacting user already exists locally as a remote user (`platform/services/sharedchannel/sync_recv.go:814-820`).
  - Anything else (posts, statuses, memberships, acknowledgements) is dropped with `202` and emits `HELD`.
- **High to low, files:** turned off at the connection (`file_transfer_enabled=false`). The guard also drops any file with `202`.
- **Test envelopes** (`type="test"`): always pass, so the admin console's connection test works.

Why it answers `202` on drops: the Direct sender treats any other 4xx as
a failure. The shared-channels framework would then retry the same
envelope forever and stall the channel (`server/provider/crossguard_direct_provider.go:174-186`).

**Sequence renumbering** is a demo convenience, and it is required:

- The receiver's sequencer holds later envelopes behind a gap for 30 s (`server/transport/inbound_sequencer.go:18`).
- Every guard drop would otherwise freeze the next message for half a minute on camera.
- The guard keeps a map per `(connName, ChannelId, Epoch)` from the original to the forwarded `Sequence`:
  - Dropped envelopes do not consume a number.
  - A replayed envelope reuses its mapping.
  - It rewrites only the `<Sequence>` text node, by byte replacement, so the rest of the envelope stays byte-identical.
- The envelope has no signature or binding today, so this is safe for the demo.
- The guard README states plainly that a real CDS would not do this.

**Decision feed:**

- `GET /events` (SSE) and `GET /` serve the guard panel: a tall, narrow dark page.
- It shows a direction lane per side and animated tokens: green PASS, amber HELD, red BLOCKED.
- Each token carries a type, a channel and a reason code.
- The page also keeps a running decision log (`decisions.jsonl`) for S5.

Size: about 300 lines of Python plus a static page. Unit tests use the
repo's `schema/profiles/infodas-sgwx/examples/*.xml`:

- every example passes low to high
- `24_post_unicode.xml` is checked against the expected verdict
- only the reaction and user examples pass high to low

### 4.2 Demo stack (`stack/`)

- **Separate compose project** `crossguard-demo` on its own ports (for example 28075 and 28076) and its own data directory, so filming never touches your dev stack or the test stack. It reuses `docker-compose.dev.yml` through `-p crossguard-demo` with a port override file, adds the `cds` service, and drops NATS, Azurite and Service Bus.
- **Plugin:** the current `dist/*.tar.gz` from `make dist`, uploaded with mmctl.
- **Config:** one Remote per side, not the dev baseline. Remote display names are *JTF Operations Center* (seen from low) and *Coalition Relief Network* (seen from high).
  - Low: outbound `relay-up`, Direct to `http://cds:8080`, `remote_conn_name=relay-up`, xml, `infodas-sgwx`, warn authors on, file transfer on. Inbound `relay-down`, Direct.
  - High: inbound `relay-up`. Outbound `relay-down`, Direct to `http://cds:8080`, xml, file transfer off.
  - The guard routes `relay-up` to `mattermost-b` and `relay-down` to `mattermost-a`.
- **Seed** (`seed.sh`, idempotent, mmctl plus the REST API):
  - the four users, plus admins
  - the "Port Arlen JTF" team on both sides
  - the channels
  - avatars rendered from initials (SVG to PNG)
  - Denim theme on low and Onyx on high
  - onboarding, tours and "What's new" dismissed
  - an S2 photo, a royalty-free or self-made image of a flooded street, stored in `assets/`
- **Linking:** `init-team` and `init-channel` through the REST API, using the logic in `.preview/deploy.sh`, except the S1 `init-channel` on low, which is filmed.
- **`make demo-reset`** tears down the project and rebuilds it to the exact pre-roll state in under 3 minutes, so every take starts clean.

### 4.3 Narration (`voice/`)

- **Kokoro-82M** (`pip install kokoro soundfile`, PyTorch with CUDA) on the RTX 3070. It needs about 1 GB of VRAM and also runs on CPU.
- espeak-ng comes bundled through `espeakng-loader`, so no system install is needed.
- **Voice:** audition `af_heart`, `am_michael`, `bf_emma` and `bm_george` on the S3 paragraph, then pick one.
- **Lexicon overrides**, using Kokoro's inline `[word](/phonemes/)` syntax:
  - CrossGuard
  - Mattermost
  - JTF (letters)
  - CDS (letters)
  - Arlen
  - Kalo
- **Output:** one WAV per scene, normalised to -16 LUFS (`ffmpeg loudnorm`), plus `durations.json`. The director uses it to pace each scene.

### 4.4 Single source of truth (`script/demo.yaml`)

Each scene holds:

- `id`
- `narration` (TTS text with lexicon markup)
- `caption` (plain text, for the SRT)
- `actions` (an ordered list such as `type{side,user,text}`, `react{side,user,post_ref,emoji}`, `attach`, `edit`, `slash`, `wait_for{side,selector}`, `zoom{panel,rect}`, `pause{ms}`)
- `min_duration`

Both the voice step and the director read this file. A wording change is
then one edit followed by `make render`.

### 4.5 Director (`director/`, Playwright plus TypeScript)

**Stage:**

- `Xvfb :99 -screen 0 2560x1440x24` (already installed).
- Three headed Chromium windows in `--app` mode at fixed positions and sizes:
  - low: 1120x1340 at 0,100
  - guard: 320x1340 at 1120,100
  - high: 1120x1340 at 1440,100
- A 100 px stage header window shows chapter titles and side labels with the classification-style banners. These are stage graphics, not a Mattermost feature.
- Chromium at about 85% zoom, so a full Mattermost layout fits in each panel.

**Human-looking input:**

- An injected cursor overlay with a click ripple, because Playwright input does not move the X cursor.
- Typing with `keyboard.type(text, {delay: 45-70 ms})`.
- Pastes for the Chinese message (a realistic "forwarded" paste) and for long text.

**Waits:** every cross-side beat waits on the real DOM, for example the
post text appearing in the high panel, never a fixed sleep. Each scene then
pads to `max(action time, narration duration + 0.6 s)`.

**Capture:** `ffmpeg -f x11grab -framerate 30 -video_size 2560x1440 -i :99`
writes a lossless-ish file (`-c:v libx264 -crf 12 -preset veryfast`). The
director writes `markers.json` with the wall-clock offset at which each
scene starts.

**Two passes:**

- `make rehearse` runs headless at speed and asserts every wait succeeds.
- `make record` runs the filmed take.

### 4.6 Edit and assembly (`edit/`, ffmpeg only)

- Title cards (S0, S6) are HTML pages rendered with Playwright, then turned into short clips (Ken Burns via `zoompan`).
- Zoom and punch-in shots (S4 notice, S5 log) use `crop` plus `scale` on the 1440p master, driven by the `zoom` actions in `demo.yaml`.
- Narration WAVs are placed at the `markers.json` offsets (`adelay` plus `amix`).
- An optional music bed (CC0, ducked with `sidechaincompress`) is chosen by you. Without one, the video uses narration plus quiet UI sounds.
- Captions are generated from `caption` and the scene timings:
  - burned in for social cuts
  - shipped as a sidecar `.srt` for the main file
- Output: a 1080p H.264 file (`-crf 18`, `-movflags +faststart`), the 1440p master, and a thumbnail frame from S3.

### 4.7 Folder layout

```
crossguard-demo/
  PLAN.md          this file
  Makefile         demo-up, demo-reset, voice, rehearse, record, render, all
  script/demo.yaml
  cds/             guard service, panel page, tests, Dockerfile
  stack/           compose override, seed.sh, remotes-low.json, remotes-high.json
  voice/           tts.py, lexicon.yaml, out/
  director/        package.json, stage.ts, actions.ts, cursor.js
  edit/            cards/, assemble.sh
  assets/          avatars, photo, logo (official Mattermost asset, unaltered)
  out/             final renders
```

## 5. Phases

| # | Phase | Exit criteria | Est. |
|---|---|---|---|
| 0 | **Spikes** | (a) `xmlschema` validates the infodas XSD and rejects `24_post_unicode.xml` but accepts `01_post_simple.xml`; (b) Kokoro runs on the GPU and one voice sample sounds right; (c) Xvfb, 3 windows and x11grab give a crisp 30 fps 10 s clip with CJK text rendering correctly (Noto CJK is installed); (d) on the demo stack, a high-side reaction with only the Users and Reactions envelopes passed applies on low. | 0.5 d |
| 1 | **Script lock** | `demo.yaml` narration and actions reviewed by you (and marketing or PM, if wanted). Voice picked. | 0.5 d |
| 2 | **Demo guard** | Rules, renumbering and SSE panel done; unit tests green; connection test passes through it. | 1 d |
| 3 | **Demo stack** | `make demo-reset` reaches pre-roll state; a manual run of every scene beat works in the browsers. | 1 d |
| 4 | **Voice** | Per-scene WAVs at -16 LUFS; lexicon fixes; `durations.json`. | 0.5 d |
| 5 | **Director** | `make rehearse` passes 3 runs in a row; `make record` gives a clean raw take. | 1.5 d |
| 6 | **Assembly** | `make render` builds the cut with narration, cards, zooms and captions. | 1 d |
| 7 | **Review loop** | You review; fix and re-render (usually 2 rounds); final export and thumbnail. | 1 d |

Total: about 7 working days. Phases 2 and 4 can run in parallel with 3.

## 5a. Phase 0 results (2026-12-14)

All four spikes pass. Scripts are in `spikes/`, the guard is a first cut in
`cds/guard.py`, and the demo stack is `stack/up.sh` and `stack/down.sh`.

| Spike | Result |
|---|---|
| (a) XSD in the guard | `xmlschema` loads the infodas-sgwx XSD in 0.07 s; all 24 examples pass; the Chinese post fails at `Post/Message` in under 1 ms; the English translation passes. |
| (b) Kokoro | Renders about 25 s of audio in about 1 s on the GPU (about 1 GB VRAM). `espeakng-loader` bundles espeak-ng, so no sudo is needed. Auditions are in `spikes/voice/out/`, and the voice still needs your pick. |
| (c) Stage | Xvfb at 2560x1440 with three `--app` windows, captured by x11grab at a steady 30 fps; CJK and emoji render crisply. |
| (d) Relay through the guard | Low post reaches high in 2.9 s with the same post id. The Chinese post is blocked. The next post arrives 2.3 s later, so renumbering works and there is no gap stall. The high reply is held. The ✅ reaction reaches low in 2.3 s. |

Changes these results force:

- **Chromium flags:** Chromium needs `--no-sandbox` (AppArmor), and `--test-type --disable-infobars` to hide the Chrome-for-Testing bar. x11grab needs `-draw_mouse 0`, because the cursor is an injected overlay.
- **No raw emoji in post text:** a raw Unicode emoji (✅) in post text also fails the infodas charset. The script uses `:shortcode:` emoji only, which is what Mattermost's autocomplete inserts. Reactions carry the shortcode name and pass.
- **Narration accuracy, users:** the high-side users' profiles (name and username) come down along with their reactions; core needs them. S3 says *"reactions, and who reacted, and nothing else"*.
- **Narration accuracy, timing:** a crossing takes about 2 to 3 s, so S4's "thirty seconds later" becomes "seconds later".
- **Remote users on screen:** remote users appear as `sortiz:cross-guard--coalition-relief-network`. Set `TeamSettings.TeammateNameDisplay=full_name`, so the UI shows "Lt. Sam Ortiz" with the shared-channel icon.
- **Pre-roll noise:** join messages and the CrossGuard "connection linked" bot posts sit in the channel, and the low side's link posts also cross up. Fixes:
  - turn off join and leave messages (user preference)
  - leave the low outbound link for S1 to do on camera
  - seed a few "yesterday" posts so the channel looks lived-in
- **Guard panel filter:** the guard sees many `Users`, `Statuses` and `MembershipChanges` envelopes. The panel shows only posts, reactions and files, and counts the rest.
- **Charset reason order:** the guard's charset reason lists code points in value order. The panel should list them in message order, to match CrossGuard's own notice.

## 6. Risks and mitigations

| Risk | Mitigation |
|---|---|
| A viewer thinks CrossGuard itself enforces reactions-only or blocks Chinese text | The narration credits the guard (section 2); the disclosure is on the final card. |
| Sequencer gap stalls after guard drops | Guard renumbering (4.1). Fallback: trim the dead time in the edit. |
| High-side statuses or membership envelopes flood the HELD lane | Filter what the panel shows: only post-carrying drops show as HELD, and the rest are counted quietly. |
| Mattermost UI pop-ups (tours, "What's new", plugin nags) | Seed dismisses them; the director asserts that no modal is open before each scene. |
| Timing jitter between takes | DOM-driven waits, plus scene padding to narration length; the rehearse gate. |
| Kokoro mispronounces product or place names | Lexicon overrides, then an audition pass in phase 4. |
| Ephemeral notice is lost if the websocket is not connected | The director waits for the websocket to connect before S4; the notice is asserted in rehearse. |
| The plugin UI or wire format changes before filming | `make all` re-renders end to end; the guard tests catch XSD drift. |
| Real-world sensitivity of the scenario | Fictional place, storm, people and markings; a neutral humanitarian setting; the Chinese text is a benign logistics message. |

## 7. Open questions for you

1. Audience and channel: customer-facing (website or sales) or internal enablement? This sets tone, music and how much admin-console footage S5 needs.
2. Should S1 film the high-side inbound Accept prompt as well? It adds about 10 s and shows two-sided consent.
3. Brand review: does marketing need to approve logo use and the outcome claims in S6?
4. Music bed: none, or a CC0 track you pick?

## 8. Phase 1 notes (2026-12-14)

- **Script:** `script/demo.yaml` holds narration, cast, pre-roll and per-scene actions. `voice/tts.py` renders it with `voice/lexicon.yaml`.
- **Voice:** `am_michael` at speed 1.0, about 140 words per minute.
- **Runtime:** 315 words of narration, which is 2:13 of speech.
  - The whole video should run about 2:45 to 3:15 with cards, crossings and zoom holds.
  - That is shorter than the original 3:30 target, which suits a business audience.
  - Lengthen it only if review asks for more.
- **Staging change:** there is one camera user per window for the whole video: Sam on low, Alex on high.
  - Sam links the channel in S1, as channel admin. He also forwards the Chinese message in S4, because only the author sees CrossGuard's notice.
  - Priya's posts and Jordan's posts are made through the API and appear as incoming messages.
- **Pre-roll:**
  - The low outbound link is left for S1 to do on camera.
  - Each side gets "yesterday" posts that set up the "emailing a route survey" pain.
  - Collapsed reply threads are off, so Jordan's reply renders inline.
- **To verify in phase 3:**
  - Does linking on camera pull existing low history across?
  - Can a non-admin `amorgan` run `/crossguard status`? If not, make him team admin.
  - Does Sam need channel admin for `init-channel`?
- **Script approved 2026-12-14.** Open-question defaults, which you can change later:
  - customer-facing tone
  - no filmed Accept prompt
  - narration only, with no music bed
  - the official Mattermost logo used unaltered, with marketing review before release

## 9. Phase 2 and 3 notes (2026-12-14)

**Guard (phase 2)**

- `cds/guard.py` and `cds/panel/index.html` are done, with 20 pytest tests passing (`cd cds && ../.venv/bin/python -I -m pytest`).
- The panel has two lanes (LOW to HIGH, HIGH to LOW), animated tokens through a central gate, verdict cards, a decision log and footer counters for other envelopes.
- Events carry `display` (post, reaction, file, test, other). Director waits match on `display`, not `kind`.
- `POST /reset` clears the panel between takes.

**Stack (phase 3)**

- `stack/up.sh` gives a fresh pre-roll in about 2 minutes, via `stack/preroll.py`.
- `director/verify.ts` passes 11 of 11 browser checks:
  - pre-roll is clean (no join or bot posts, no banner)
  - the high backstory shows under "Yesterday"
  - the S1 link notice appears on both sides
  - Sam sees CrossGuard's notice, "(Only visible to you)"
  - the Chinese post never reaches the high side
  - Alex can run `/crossguard status`, which needs no admin rights
- Fixes found along the way:
  - `EnableDesktopLandingPage=false`
  - `EmailSettings.EnablePreviewModeBanner=false`
  - Playwright logins send `X-Requested-With: XMLHttpRequest`, or Mattermost sets no session cookie
- **Low backstory dropped.** Linking in S1 syncs the channel's existing posts to the high side, where they would land out of order below today's link notice.

**Open items**

- **Resolved: license.** `stack/up.sh` uploads your Enterprise test license (`DEMO_LICENSE`, defaulting to the path you gave). A test license needs `MM_SERVICEENVIRONMENT=test`. The badge is gone.
- A "New Messages" divider appears in panels that are not focused. Phase 5 marks each channel as viewed before every scene.

## 10. Phase 5 notes (2026-12-14)

**Commands**

- `make record` resets the stack, builds the stage and films a take, writing `out/takes/<stamp>/capture.mp4` and `markers.json`.
- `make rehearse` runs the same take unpaced and asserts every beat.
- A take runs 2:20, including stage build-up.
- The director is `director/director.ts`, with `director/stage/header.html` and `director/stage/cursor.js`.

**Sync to narration**

- `voice/tts.py` writes `words.json`, the per-word timings from Kokoro.
- Actions with `at: "<phrase>"` (plus optional `lead`) start on that phrase, for example the check mark reaction on "a check mark".

**Results**

- One rehearsal and two recorded takes pass every beat.
- Measured scene lengths against narration:

| Scene | Stage time | Narration |
|---|---|---|
| S1 | 20.3 s | 19.7 s |
| S2 | 24.3 s | 23.7 s |
| S3 | 25.5 s | 24.9 s |
| S4 | 32.5 s | 27.8 s |
| S5 | 17.1 s | 16.5 s |

- S4 runs about 5 s past its narration, which the edit can hold or trim.

**Fixes found**

- Chromium reads `--window-position` and `--window-size` in DIP, so windows at device scale factor 0.85 get both divided by 0.85.
- The emoji picker's `data-testid` is not the emoji name, so the director searches the full name and clicks the first `emojiItem`.
- The pre-roll's own deletes sync lazily to the guard, so the director waits for the guard to be quiet for 8 s before resetting it.

**Kept on purpose**

- Mattermost's "New Messages" divider shows on the high side as posts arrive. It is real product behaviour, and it highlights the arrivals.

**Review aid**

- `out/takes/<stamp>/rough-cut.mp4` is the stage footage at 1080p with narration placed at each scene start. It has no cards, zooms or captions yet.

## 11. Phase 6 notes (2026-12-15)

**Assembly**

- `edit/assemble.py [take]` builds `out/final/` from the newest recorded take in about a minute.
- The cut runs 2:51: title card, intro card, the stage (with zooms) and the outcome card, joined with fades.
- Narration is placed at each scene's start. Captions are timed to the narration's words.
- Exports:
  - 1440p master
  - 1080p, with a sidecar `.srt`
  - 1080p with burned-in captions
  - thumbnail

**New intro scene (draft)**

- `s0b`, "Meet CrossGuard", is a 23.6 s card. It says what CrossGuard is, what the left, middle and right windows are, and how to read the guard's green, amber and red.
- It was added after the rough-cut review asked for more context, and is not yet approved.

**Sync**

- ffmpeg's progress clock lags the grab by about 2 s.
- The director flashes the header magenta at a known time. The assembler finds the flash in the footage and shifts every marker (+2.06 s on both takes).

**Zooms**

- Zooms use `zoompan` with `d=1` (ffmpeg 6.1 cannot size a crop per frame). They ease in and out over 0.7 s, capped at 2x.
- Captions that overlap a zoom move to the top of the frame (`{\an8}`), because zoom targets sit near the bottom of the windows.

**Roles fix**

- Mattermost makes the first user on a fresh server a system admin, and `up.sh` used to create Sam and Alex first. `admin` is now created first, so the cast are regular users.
- A channel admin who is not a team admin only *requests* a link ("submitted for team admin approval"). Sam is therefore team admin of the coalition team, which is still least privilege for "an administrator links".
- With Alex as a regular user, the S5 status reply is the team view, not the system-admin view.

## 12. Review round 1 (2026-12-15)

**Changes**

- The intro (`s0b`) is approved as drafted.
- **S5 refocused on CrossGuard.** The stand-in guard is not the point of the demo, and real CDS appliances differ. So:
  - the "recorded by identifier, never by content" line is gone
  - the zoom on the guard's decision log is gone
  - S5 is now "Administrator view": Alex runs `/crossguard status` on the first line, and the zoom holds 7 s on the team status view
- New S5 narration: "Administrators can see at a glance which channels are linked, and over which connections. CrossGuard speaks your guard's schema, works over the transports your accreditation already allows, and keeps policy where it belongs: in the guard."
- **Captions:** cues now split by sentence, then evenly, preferring commas. No orphaned sentence ends; the longest cue is 83 characters.

**Result**

- Take 5 (`out/takes/2026-12-15T00-23-40`) runs 2:50 in all.

## 13. House look (2026-12-15)

Re-rendered in the kit's Mattermost house look (brand file and renderer from the
`product-demo` skill), from the kit take `out/takes/2026-12-15T17-40-11` with
Kokoro `am_michael`. Narration and footage are unchanged; total 2:50.

- **Cold open (`s0`)** is a brand title card. New copy, pending your review: headline "Ground truth here. / The full picture there." (the approved line did not fit the card), subhead "Typhoon Kestrel, Port Arlen. Two networks, one response.", footer "A fictional scenario. All names and markings are notional." The two-network diagram moved to the intro.
- **Intro (`s0b`)** keeps its window map as an HTML card in the brand fonts and colours, headline "Two networks, one guard."
- **Outcome (`s6`)** is a brand end card: "What you saw", "CrossGuard for Mattermost", items "Faster decisions", "No new spillage risk", "One familiar place to work", "Policy stays in the guard", and the stand-in disclosure. The Mattermost logo is gone (brand end cards carry none); no call to action.
- **Lower thirds** (label CROSSGUARD): Channel linking; Posts · Files · Edits; Reactions cross back; Checked before send; Connection status.
- **Camera:** zooms are now 1.35 (was up to 2x), anchored bottom (S4 notice) and bottom-right (S5 status).
- `meta.budget_s: 180`: this demo predates the kit's 2-minute default.
