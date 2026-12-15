"""Narration: one WAV per scene at -16 LUFS, plus durations.json, words.json, texts.json and preview.wav.

Backends (meta.tts):
  kokoro  Kokoro-82M, in the recorder; word times come from the model.
  qwen3   Qwen3-TTS 1.7B CustomVoice, synthesized on the host GPU by engine/voice_host.py (bin/demo
          runs it first) into out/voice/raw/; this module loudness-normalizes it and finds word times
          by forced alignment (torchaudio MMS), since the model gives none.
"""
import json
import re
import subprocess
from pathlib import Path

import yaml

RATE = 24000
KIT_LEXICON = Path(__file__).resolve().parents[1] / "voice" / "base-lexicon.yaml"
QWEN3_STYLE = "Speak as a calm, confident product-video narrator: warm, clear and measured, with natural emphasis."


def voice_key(meta) -> str:
    """Identifies everything that changes the audio, so a change forces a re-render."""
    if meta["tts"] == "qwen3":
        return f"qwen3/{meta['voice']}/seed{meta['seed']}/{meta['style']}"
    return f"kokoro/{meta['voice']}/speed{meta['speed']}"


def spoken(text: str) -> str:
    return " ".join(text.split())


def lexicon_for(cfg):
    """(ipa, respell): flat `Word: IPA` entries are for Kokoro; a `respell:` map is for engines without phoneme input."""
    lex = yaml.safe_load(KIT_LEXICON.read_text()) or {}
    demo_lex = Path(cfg["paths"]["demo"]) / "lexicon.yaml"
    if demo_lex.exists():
        lex.update(yaml.safe_load(demo_lex.read_text()) or {})
    respell = lex.pop("respell", None) or {}
    return lex, respell


def apply_ipa(text, ipa):
    for word, phonemes in ipa.items():
        text = re.sub(rf"\b{re.escape(word)}\b", f"[{word}](/{phonemes}/)", text)
    return text


def apply_respell(text, respell):
    for word, sounds_like in respell.items():
        text = re.sub(rf"\b{re.escape(word)}\b", sounds_like, text)
    return text


def loudnorm(src, dst):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", str(dst)], check=True)


# ---------- Kokoro ----------

def kokoro_pipeline(voice):
    import torch
    from kokoro import KPipeline
    return KPipeline(lang_code="a" if voice.startswith("a") else "b", repo_id="hexgrad/Kokoro-82M",
                     device="cuda" if torch.cuda.is_available() else "cpu")


def kokoro_synth(pipe, text, voice, speed):
    import numpy as np
    chunks, timeline, offset = [], [], 0.0
    for result in pipe(text, voice=voice, speed=speed):
        chunks.append(result.audio.numpy())
        for tok in result.tokens or []:
            if tok.start_ts is not None and any(ch.isalnum() for ch in tok.text):
                timeline.append([tok.text, round(offset + tok.start_ts, 2)])
        offset += len(chunks[-1]) / RATE
    return np.concatenate(chunks), RATE, timeline


# ---------- forced alignment ----------

_aligner = {}


def align(audio, sr, text):
    """Word start times for `text` in `audio` (torchaudio MMS forced aligner, CPU), and a mean confidence 0..1.

    The aligner always places every word, so a low confidence is the sign of a skipped or garbled word."""
    import torch
    import torchaudio
    if not _aligner:
        bundle = torchaudio.pipelines.MMS_FA
        _aligner.update(bundle=bundle, model=bundle.get_model(), tokenizer=bundle.get_tokenizer(),
                        aligner=bundle.get_aligner())
    a = _aligner
    wav = torch.from_numpy(audio).float().unsqueeze(0)
    wav = torchaudio.functional.resample(wav, sr, a["bundle"].sample_rate)
    words = text.split()
    norm = [re.sub(r"[^a-z']", "", w.lower().replace("’", "'")) for w in words]
    keep = [i for i, w in enumerate(norm) if w]
    with torch.inference_mode():
        emission, _ = a["model"](wav)
        spans = a["aligner"](emission[0], a["tokenizer"]([norm[i] for i in keep]))
    ratio = wav.size(1) / emission.size(1) / a["bundle"].sample_rate
    timeline = [[words[keep[j]], round(s[0].start * ratio, 2)] for j, s in enumerate(spans)]
    scores = [t.score for s in spans for t in s]
    return timeline, sum(scores) / max(len(scores), 1)


# ---------- render ----------

def render(cfg, only=()):
    import numpy as np
    import soundfile as sf
    meta = cfg["meta"]
    out = Path(cfg["paths"]["out"]) / "voice"
    out.mkdir(parents=True, exist_ok=True)
    ipa, _ = lexicon_for(cfg)
    key = voice_key(meta)
    dur_file, words_file, texts_file = out / "durations.json", out / "words.json", out / "texts.json"
    ids = [s["id"] for s in cfg["scenes"]]

    def keep(path):
        data = json.loads(path.read_text()) if path.exists() else {}
        return {k: v for k, v in data.items() if k in ids}
    durations, words, texts = keep(dur_file), keep(words_file), keep(texts_file)
    pipe = kokoro_pipeline(meta["voice"]) if meta["tts"] == "kokoro" else None

    low_confidence = []
    for scene in cfg["scenes"]:
        sid = scene["id"]
        if only and sid not in only:
            continue
        text = spoken(scene["narration"])
        if not text:
            raise SystemExit(f"{sid}: every scene needs narration (a card or stage beat with no voice reads as dead air)")
        if meta["tts"] == "kokoro":
            audio, sr, timeline = kokoro_synth(pipe, apply_ipa(text, ipa), meta["voice"], meta["speed"])
            note = ""
        else:
            raw, info = out / "raw" / f"{sid}.wav", out / "raw" / f"{sid}.json"
            if not info.exists() or json.loads(info.read_text()) != {"text": text, "voice": key}:
                raise SystemExit(f"{sid}: no host render for the current narration and voice; run `make voice` "
                                 "(bin/demo renders on the host GPU first)")
            audio, sr = sf.read(raw, dtype="float32")
            timeline, confidence = align(audio, sr, text)
            note = f"  alignment confidence {confidence:.2f}"
            if confidence < 0.6:
                low_confidence.append(sid)
        words[sid] = timeline
        tmp = out / f"{sid}.tmp.wav"
        sf.write(tmp, audio, sr)
        loudnorm(tmp, out / f"{sid}.wav")
        tmp.unlink()
        durations[sid] = round(len(audio) / sr, 2)
        texts[sid] = {"text": text, "voice": key}
        print(f"{sid}: {durations[sid]:5.1f}s  {len(text.split())} words{note}")
    dur_file.write_text(json.dumps(durations, indent=2) + "\n")
    words_file.write_text(json.dumps(words, ensure_ascii=False) + "\n")
    texts_file.write_text(json.dumps(texts, indent=2, ensure_ascii=False) + "\n")

    gap = np.zeros(48000, dtype=np.float32)
    parts = []
    for scene in cfg["scenes"]:
        data, _ = sf.read(out / f"{scene['id']}.wav", dtype="float32")
        parts += [data, gap]
    sf.write(out / "preview.wav", np.concatenate(parts), 48000)
    total = sum(durations.values())
    n_words = sum(len(s["narration"].split()) for s in cfg["scenes"])
    print(f"narration ({meta['tts']}/{meta['voice']}): {total:.1f}s, {n_words} words "
          f"({n_words / total * 60:.0f} wpm); {out / 'preview.wav'}")
    if low_confidence:
        print(f"warning: low alignment confidence in {', '.join(low_confidence)}: listen for a skipped or repeated word")


def stale(cfg) -> list:
    """Scene ids whose narration text or voice changed since the last render."""
    texts = Path(cfg["paths"]["out"]) / "voice" / "texts.json"
    done = json.loads(texts.read_text()) if texts.exists() else {}
    key = voice_key(cfg["meta"])
    return [s["id"] for s in cfg["scenes"] if done.get(s["id"]) != {"text": spoken(s["narration"]), "voice": key}]


def audition(cfg, voices, scene_id):
    import soundfile as sf
    if cfg["meta"]["tts"] != "kokoro":
        raise SystemExit("make audition supports Kokoro voices only for now; set meta.voice and run make voice")
    scene = next((s for s in cfg["scenes"] if s["id"] == scene_id), None) if scene_id else None
    if scene is None:
        scene = max(cfg["scenes"], key=lambda s: len(s["narration"]))
    out = Path(cfg["paths"]["out"]) / "voice" / "auditions"
    out.mkdir(parents=True, exist_ok=True)
    text = apply_ipa(spoken(scene["narration"]), lexicon_for(cfg)[0])
    for voice in voices:
        audio, sr, _ = kokoro_synth(kokoro_pipeline(voice), text, voice, cfg["meta"]["speed"])
        tmp = out / f"{voice}.tmp.wav"
        sf.write(tmp, audio, sr)
        loudnorm(tmp, out / f"{voice}.wav")
        tmp.unlink()
        print(f"{voice}: {len(audio) / sr:.1f}s -> {out / (voice + '.wav')}")
    print(f"auditioned scene {scene['id']}; play them and pick meta.voice")
