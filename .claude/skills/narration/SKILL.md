---
name: narration
description: Generate and tune a demo's voice-over with the demo kit's local Kokoro TTS (voice auditions, pronunciation lexicon, per-scene WAVs with word timings, pacing and cue phrases). Use when picking a narrator voice, fixing a mispronounced word, re-rendering narration after a script change, or when narration and on-screen action drift apart.
---

# Narration

**Kit location:** three levels above this skill's folder (`<kit>/.claude/skills/<skill>`).

## Commands (in the demo folder)

| Command | Output |
|---|---|
| `make audition` | Kokoro only: the longest scene in four voices: `out/voice/auditions/<voice>.wav`. `VOICES=am_michael,bf_emma SCENE=s3` to choose. For qwen3, set `meta.voice` and render one scene (`make voice SCENES=s3`) per candidate. |
| `make voice` | Per-scene `out/voice/<id>.wav` at -16 LUFS, `durations.json`, `words.json` (word start times for `at:` cues), `texts.json` and `preview.wav` (every scene, one second apart). `SCENES="s2 s3"` re-renders a subset. |

`make rehearse`, `record` and `render` refuse to run while any scene's narration
has changed since its last `make voice`.

## Picking a voice

## Engines (meta.tts)

| | `kokoro` (default) | `qwen3` |
|---|---|---|
| Model | Kokoro-82M | Qwen3-TTS 1.7B CustomVoice |
| Runs | In the recorder on CPU, anywhere (about a minute per script) | On the host's NVIDIA GPU (about 4.6 GB of video memory, about 1.4x real time); bin/demo builds its environment in `.cache/host-voice/qwen3/` on first use. macOS (MLX) not supported yet. |
| Voices | `am_michael`, `af_heart`, `bf_emma`, `bm_george`, ... | `aiden` (paces like `am_michael`), `ryan` (about 40% slower) and the other CustomVoice speakers |
| Delivery | `speed` | `style`: a plain-English instruction |
| Word times | From the model | Forced alignment (torchaudio MMS) in the recorder; `make voice` prints a confidence per scene and warns when one suggests a skipped or repeated word |
| Pronunciation | IPA entries in `lexicon.yaml` | A `respell:` map in `lexicon.yaml` (sounds-like spellings) |
| Reproducible | Always | With the same `seed`, text and software |

Pick qwen3 only when the demo's maker has a Linux machine with an NVIDIA GPU; anyone re-rendering the demo needs one too.

Kokoro voice ids start with a language and gender: `am_` American male,
`af_` American female, `bm_`/`bf_` British. Good defaults: `am_michael`
(used for CrossGuard), `af_heart`, `bf_emma`, `bm_george`. Let the user listen
and choose; set `meta.voice`. `meta.speed` (default 1.0) changes pace for the
whole demo; prefer editing words to changing speed.

## Pronunciation

Add `Word: IPA` lines to the demo's `lexicon.yaml` (Kokoro and misaki phoneme
set); they apply as `[Word](/IPA/)` at render time, so captions keep the plain
word. For qwen3, add a `respell:` map instead (`respell: {Kalo: Kahlo}`): the
engine hears the respelling, and captions and alignment keep the real word. Words every demo needs go in `<kit>/engine/voice/base-lexicon.yaml`.
Examples: `CrossGuard: kɹˈɔsɡɑɹd`, `Arlen: ˈɑɹlən`, `Kalo: kˈɑlO`. Re-render,
then listen in `preview.wav`.

To spell out an acronym, write it with spaces or periods in the narration only
if captions can show it the same way; otherwise use the lexicon.

## Timing

- A stage scene lasts `max(its actions, narration + narration_tail_s)`. The director logs both per scene; aim for actions within about 5 s of the narration.
- If actions run long: move beats earlier with `at:` and `lead:`, start slow cross-server waits earlier, or add a sentence.
- If narration runs long: cut words. Do not speed the voice.
- `at:` matches whole words from `words.json`, case and punctuation ignored. Pick phrases that occur once in the scene.
