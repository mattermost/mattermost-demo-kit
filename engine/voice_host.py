"""Host-side narration for TTS engines the recorder container can't run well (they need the host GPU).

bin/demo runs this in its own environment (<kit>/.cache/host-voice/<engine>/) before `voice` runs in the
recorder. It writes out/voice/raw/<scene>.wav and a .json recording the text and voice it was made from;
scenes whose text and voice are unchanged are skipped.

  python voice_host.py --demo DIR [SCENE...]
"""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from demokit import config, voice  # noqa: E402

QWEN3_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"


def qwen3_model():
    if platform.system() == "Darwin":
        sys.exit("qwen3 narration on macOS (MLX) is not implemented yet; use meta.tts: kokoro on this machine")
    import torch
    from qwen_tts import Qwen3TTSModel
    if not torch.cuda.is_available():
        sys.exit("qwen3 narration needs an NVIDIA GPU with CUDA on this machine; use meta.tts: kokoro instead")
    free, _ = torch.cuda.mem_get_info()
    if free < 5 * 2**30:
        print(f"warning: {free / 2**30:.1f} GB of GPU memory free; the 1.7B model needs about 4.6 GB", file=sys.stderr)
    return Qwen3TTSModel.from_pretrained(QWEN3_MODEL, device_map="cuda:0", dtype=torch.bfloat16)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", type=Path, required=True)
    ap.add_argument("scenes", nargs="*")
    args = ap.parse_args()
    cfg = config.load(args.demo, write=False)
    meta = cfg["meta"]
    if meta["tts"] != "qwen3":
        return
    raw = Path(cfg["paths"]["out"]) / "voice" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    _, respell = voice.lexicon_for(cfg)
    key = voice.voice_key(meta)

    todo = []
    for scene in cfg["scenes"]:
        if args.scenes and scene["id"] not in args.scenes:
            continue
        text = voice.spoken(scene["narration"])
        info = raw / f"{scene['id']}.json"
        if info.exists() and json.loads(info.read_text()) == {"text": text, "voice": key} and (raw / f"{scene['id']}.wav").exists():
            continue
        todo.append((scene["id"], text))
    if not todo:
        print("host narration: up to date")
        return

    import soundfile as sf
    import torch
    t = time.time()
    model = qwen3_model()
    print(f"host narration: {QWEN3_MODEL} loaded in {time.time() - t:.0f}s; voice {meta['voice']}, seed {meta['seed']}")
    for sid, text in todo:
        torch.manual_seed(meta["seed"])
        t = time.time()
        wavs, sr = model.generate_custom_voice(text=voice.apply_respell(text, respell), language="English",
                                               speaker=meta["voice"], instruct=meta["style"])
        sf.write(raw / f"{sid}.wav", wavs[0], sr)
        (raw / f"{sid}.json").write_text(json.dumps({"text": text, "voice": key}) + "\n")
        print(f"  {sid}: {len(wavs[0]) / sr:5.1f}s of audio in {time.time() - t:.1f}s")


if __name__ == "__main__":
    main()
