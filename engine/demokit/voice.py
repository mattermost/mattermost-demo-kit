"""Kokoro narration: one WAV per scene at -16 LUFS, plus durations.json, words.json and preview.wav."""
import json
import re
import subprocess
from pathlib import Path

import yaml

RATE = 24000
KIT_LEXICON = Path(__file__).resolve().parents[1] / "voice" / "base-lexicon.yaml"


def apply_lexicon(text, lexicon):
    for word, ipa in lexicon.items():
        text = re.sub(rf"\b{re.escape(word)}\b", f"[{word}](/{ipa}/)", text)
    return text


def loudnorm(src, dst):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", str(dst)], check=True)


def lexicon_for(cfg):
    lex = yaml.safe_load(KIT_LEXICON.read_text()) or {}
    demo_lex = Path(cfg["paths"]["demo"]) / "lexicon.yaml"
    if demo_lex.exists():
        lex.update(yaml.safe_load(demo_lex.read_text()) or {})
    return lex


def pipeline(voice):
    import torch
    from kokoro import KPipeline
    return KPipeline(lang_code="a" if voice.startswith("a") else "b", repo_id="hexgrad/Kokoro-82M",
                     device="cuda" if torch.cuda.is_available() else "cpu")


def synth(pipe, text, voice, speed):
    import numpy as np
    chunks, timeline, offset = [], [], 0.0
    for result in pipe(text, voice=voice, speed=speed):
        chunks.append(result.audio.numpy())
        for tok in result.tokens or []:
            if tok.start_ts is not None and any(ch.isalnum() for ch in tok.text):
                timeline.append([tok.text, round(offset + tok.start_ts, 2)])
        offset += len(chunks[-1]) / RATE
    return np.concatenate(chunks), timeline


def render(cfg, only=()):
    import numpy as np
    import soundfile as sf
    meta = cfg["meta"]
    out = Path(cfg["paths"]["out"]) / "voice"
    out.mkdir(parents=True, exist_ok=True)
    lexicon = lexicon_for(cfg)
    pipe = pipeline(meta["voice"])
    dur_file, words_file = out / "durations.json", out / "words.json"
    durations = json.loads(dur_file.read_text()) if dur_file.exists() else {}
    words = json.loads(words_file.read_text()) if words_file.exists() else {}
    ids = [s["id"] for s in cfg["scenes"]]
    durations = {k: v for k, v in durations.items() if k in ids}
    words = {k: v for k, v in words.items() if k in ids}
    for scene in cfg["scenes"]:
        if only and scene["id"] not in only:
            continue
        text = apply_lexicon(" ".join(scene["narration"].split()), lexicon)
        if not text:
            raise SystemExit(f"{scene['id']}: every scene needs narration (a card or stage beat with no voice reads as dead air)")
        audio, timeline = synth(pipe, text, meta["voice"], meta["speed"])
        words[scene["id"]] = timeline
        raw = out / f"{scene['id']}.raw.wav"
        sf.write(raw, audio, RATE)
        loudnorm(raw, out / f"{scene['id']}.wav")
        raw.unlink()
        durations[scene["id"]] = round(len(audio) / RATE, 2)
        print(f"{scene['id']}: {durations[scene['id']]:5.1f}s  {len(scene['narration'].split())} words")
    dur_file.write_text(json.dumps(durations, indent=2) + "\n")
    words_file.write_text(json.dumps(words, ensure_ascii=False) + "\n")
    texts_file = out / "texts.json"
    texts = json.loads(texts_file.read_text()) if texts_file.exists() else {}
    texts.update({s["id"]: " ".join(s["narration"].split()) for s in cfg["scenes"] if not only or s["id"] in only})
    texts_file.write_text(json.dumps({k: v for k, v in texts.items() if k in ids}, indent=2, ensure_ascii=False) + "\n")

    gap = np.zeros(48000, dtype=np.float32)
    parts = []
    for scene in cfg["scenes"]:
        data, _ = sf.read(out / f"{scene['id']}.wav", dtype="float32")
        parts += [data, gap]
    sf.write(out / "preview.wav", np.concatenate(parts), 48000)
    total = sum(durations.values())
    n_words = sum(len(s["narration"].split()) for s in cfg["scenes"])
    print(f"narration: {total:.1f}s, {n_words} words ({n_words / total * 60:.0f} wpm); {out / 'preview.wav'}")


def audition(cfg, voices, scene_id):
    import soundfile as sf
    scene = next((s for s in cfg["scenes"] if s["id"] == scene_id), None) if scene_id else None
    if scene is None:
        scene = max(cfg["scenes"], key=lambda s: len(s["narration"]))
    out = Path(cfg["paths"]["out"]) / "voice" / "auditions"
    out.mkdir(parents=True, exist_ok=True)
    text = apply_lexicon(" ".join(scene["narration"].split()), lexicon_for(cfg))
    for voice in voices:
        audio, _ = synth(pipeline(voice), text, voice, cfg["meta"]["speed"])
        raw = out / f"{voice}.raw.wav"
        sf.write(raw, audio, RATE)
        loudnorm(raw, out / f"{voice}.wav")
        raw.unlink()
        print(f"{voice}: {len(audio) / RATE:.1f}s -> {out / (voice + '.wav')}")
    print(f"auditioned scene {scene['id']}; play them and pick meta.voice")
