---
name: research-plugin
description: Research a Mattermost plugin's code to find what a demo can truthfully show, and produce the demo's ground-truth table (each on-screen behaviour, the component that really does it, and the source line) plus the list of external systems that need a stand-in. Use at the start of a demo, or when checking a demo script's claims against the product.
---

# Research a plugin for a demo

The ground-truth table is what keeps the narration honest. Every claim in the
script must trace to a row in it.

## Steps

0. **Get the source:** the demo's `sources:` entry (the plugin repo at the release tag being demoed) is cloned by `make fetch` into `<kit>/.cache/src/<repo>@<tag>/`. Read it there. Research the same version the demo installs.
1. **Read the plugin's own docs first:** README, `plugin.json` (settings, `min_server_version`), any `docs/` or in-product help, and its CLAUDE.md files. Note the plugin id.
2. **Find the user-visible surfaces:**
   - slash commands (search for `RegisterCommand` and the command handler)
   - webapp registrations (`registry.register...`: channel header buttons, post types, right-hand sidebar, modals, root components)
   - custom post types and ephemeral messages (`SendEphemeralPost`)
   - REST endpoints the webapp calls
   - admin console settings (`settings_schema` in `plugin.json`)
3. **Find the triggers:** hooks such as `MessageHasBeenPosted`, `ReactionHasBeenAdded`, scheduled jobs, webhooks. Each one is a possible story beat.
4. **Find the dependencies:** external services, other plugins, server features or feature flags (for example shared channels), licence tier, and the minimum server version. Anything external needs either a real test instance or a stand-in (`build-stand-in` skill).
5. **Find the permissions:** which role each command or action needs. Demos run as regular users unless the story says otherwise, and the kit creates `admin` first so cast members are not accidentally system admins.
6. **Trace each candidate beat end to end** in the code before it goes in the script: what the user does, what the plugin does, what appears where, and what stops it. Read the code paths, do not infer from names.

## Output: add to the demo's PLAN.md

```markdown
## Ground truth

| Behaviour on screen | Who does it | Source |
|---|---|---|
| Posting `/weather north` shows a forecast card | Plugin (slash command) | `server/command.go:88` |
| The card refreshes every 10 minutes | Plugin (job) | `server/job.go:31` |
| The forecast data | **Stand-in** weather API (plugin calls `WeatherURL`) | `server/client.go:20` |

## Stand-ins

- Weather API: returns canned forecasts for three named places; panel not shown on screen.

## Setup the demo needs

- Plugin settings: `WeatherURL=http://weather:8080`, ...
- Server: feature flag X, licence tier Y, version >= Z.
- Roles: the camera user must be team admin to run `/weather subscribe`.
```

Also list what the plugin does **not** do that someone might assume (for example, "the plugin reports violations but does not block them"). Those are the claims the narration must avoid.

## Pitfalls

- A feature can depend on server behaviour the plugin does not control (sync, permissions, websocket-only events). Credit the server in the table.
- Flags and settings can change behaviour silently; record the exact settings the demo relies on, so `stack.config` and `hooks/setup.py` reproduce them.
- If a needed behaviour exists only on an unmerged branch, say so to the user before scripting around it.
