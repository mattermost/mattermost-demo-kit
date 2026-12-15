---
name: build-stand-in
description: Build a small stand-in service for a demo (an emulated external system such as a cross-domain guard, a third-party API, a webhook source or an identity provider) that enforces just enough behaviour for the story, runs as a container in the demo stack, and can show an on-stage panel. Use when a plugin demo depends on a system that is not available, too heavy, or not filmable.
---

# Build a stand-in

A stand-in does exactly what the story needs and no more. It is never the
point of the demo: narrate it by outcome only and disclose it on the outcome card.

**Kit location:** three levels above this skill's folder (`<kit>/.claude/skills/<skill>`). The worked example is
`<kit>/demos/crossguard/services/cds/` (an XSD-validating guard with an
on-stage decision panel, about 280 lines plus tests).

## Contract

1. **Lives in `services/<name>/`** with a Dockerfile, and is wired in `services/compose.yml`. Reach servers at `http://mattermost-<server>:8065`; publish a host port only if the stage or the director needs it.
2. **Enforces the story's rules and nothing else.** Write the rules down in the demo's PLAN.md, with why each is needed.
3. **Behaves like the real thing at the protocol level**, especially in how it fails: find out how the plugin treats each status code before choosing one. (CrossGuard's sender retries forever on most 4xx, so its guard answers 202 when it drops a message.)
4. **Never logs content or credentials**: identifiers, counts, verdicts and codes only. Pass auth headers through untouched.
5. **Has `GET /healthz`** (with an activity counter) **and `POST /reset`**, so the pre-roll and the director can wait for it to go quiet and clear it between takes.
6. **Has an event feed** (`GET /events`, server-sent events) if the director must wait on its decisions, and a panel page at `/` if it appears on stage. Keep the panel readable at 320 px wide.
7. **Has unit tests**, in the demo's `requirements.txt` toolchain, run by a demo Makefile target (`make test-guard` in CrossGuard). Use the plugin's own examples or fixtures as test input where they exist.

## Wiring

- `hooks/setup.py`: point the plugin at the stand-in (for example `endpoint_url=http://<service>:8080`), and reset it in `after_preroll`.
- `hooks/actions.ts`: a `preflight` that waits for the stand-in to go quiet and resets it, a `wait_<thing>` action that watches its feed, and a `verify` check that it answers.
- Stage: a `url` window pointing at its panel, if it is shown.

## Narration and cards

- Say what happens ("the guard stops the message at the boundary"), not how ("it validates against the schema and renumbers the sequence").
- Never zoom on its internals or logs.
- Outcome card disclosure, for example: *"The guard shown is a demonstration stand-in. In production, CrossGuard works with your accredited cross-domain solution."*
