from demokit import voice


def test_voice_key_changes_with_anything_that_changes_the_audio():
    base = {"tts": "qwen3", "voice": "aiden", "seed": 1, "style": "calm", "speed": 1.0}
    keys = {voice.voice_key(base), voice.voice_key({**base, "seed": 2}), voice.voice_key({**base, "style": "brisk"}),
            voice.voice_key({**base, "voice": "ryan"}), voice.voice_key({**base, "tts": "kokoro"})}
    assert len(keys) == 5


def test_respell_replaces_whole_words_only():
    assert voice.apply_respell("Kalo River, Kalonga.", {"Kalo": "Kahlo"}) == "Kahlo River, Kalonga."


def test_lexicon_separates_ipa_and_respellings(tmp_path):
    (tmp_path / "lexicon.yaml").write_text("Arlen: x\nrespell:\n  Kalo: Kahlo\n")
    ipa, respell = voice.lexicon_for({"paths": {"demo": str(tmp_path)}})
    assert ipa == {"Arlen": "x"} and respell == {"Kalo": "Kahlo"}
