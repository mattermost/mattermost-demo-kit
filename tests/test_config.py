import shutil
from pathlib import Path

import pytest
import yaml

from demokit import config

KIT = Path(__file__).resolve().parent.parent


def write(tmp_path, doc):
    (tmp_path / "demo.yaml").write_text(yaml.safe_dump(doc))
    return tmp_path


def minimal(**over):
    doc = {
        "stack": {"servers": {"main": {"port": 28099}}},
        "cast": {"alice": {"server": "main", "name": "Dr. Alice Example"}},
        "teams": {"main": [{"name": "t", "channels": [{"name": "c"}]}]},
        "stage": {"windows": [{"name": "w", "server": "main", "user": "alice", "path": "/t/channels/c"}]},
        "scenes": [{"id": "s1", "narration": "Hi.", "actions": []}],
    }
    doc.update(over)
    return doc


@pytest.mark.parametrize("demo", ["templates/demo", "demos/crossguard"])
def test_shipped_demos_load(demo):
    cfg = config.load(KIT / demo, write=False)
    assert sum(w["w"] for w in cfg["stage"]["windows"]) == cfg["stage"]["screen"]["width"]


def test_defaults_and_layout(tmp_path):
    cfg = config.load(write(tmp_path, minimal()), write=False)
    w = cfg["stage"]["windows"][0]
    assert (w["x"], w["w"], w["y"], w["h"]) == (0, 2560, 100, 1340)
    assert w["channel"] == "t/c" and w["scale"] == 0.85 and w["ready"] == "#post_textbox"
    assert cfg["stack"]["servers"]["main"]["url"] == "http://main.test:28099"
    assert cfg["cast"]["alice"]["first"] == "Dr. Alice" and cfg["cast"]["alice"]["last"] == "Example"
    assert cfg["teams"]["main"][0]["members"] == ["alice"]
    assert cfg["meta"]["slug"] == tmp_path.name


def test_flexible_widths_fill_the_screen(tmp_path):
    doc = minimal()
    doc["stage"]["windows"] = [
        {"name": "a", "server": "main", "user": "alice"},
        {"name": "p", "url": "http://x/", "width": 321},
        {"name": "b", "server": "main", "user": "alice"},
    ]
    cfg = config.load(write(tmp_path, doc), write=False)
    ws = cfg["stage"]["windows"]
    assert [w["w"] for w in ws] == [1119, 321, 1120]
    assert [w["x"] for w in ws] == [0, 1119, 1440]
    assert ws[1]["kind"] == "url" and ws[1]["scale"] == 1.0


def test_vars_expand_and_resolve_paths(tmp_path, monkeypatch):
    monkeypatch.delenv("PLUGIN_REPO", raising=False)
    doc = minimal(vars={"PLUGIN_REPO": "${PLUGIN_REPO:-../plugin}"})
    doc["stack"]["plugins"] = [{"bundle": "${PLUGIN_REPO}/dist/*.tar.gz"}]
    cfg = config.load(write(tmp_path, doc), write=False)
    assert cfg["stack"]["plugins"][0]["bundle"] == str(tmp_path.parent / "plugin") + "/dist/*.tar.gz"


def test_unset_var_without_default_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("NOPE_NOT_SET", raising=False)
    doc = minimal()
    doc["meta"] = {"title": "${NOPE_NOT_SET}"}
    with pytest.raises(config.ConfigError, match="NOPE_NOT_SET"):
        config.load(write(tmp_path, doc), write=False)


@pytest.mark.parametrize("mutate, message", [
    (lambda d: d["cast"]["alice"].update(server="other"), "cast.alice.server"),
    (lambda d: d["stage"]["windows"][0].update(width=100), "add up"),
    (lambda d: d["stage"]["windows"][0].pop("user"), "needs a user"),
    (lambda d: d["scenes"].append({"id": "s1"}), "duplicate scene"),
    (lambda d: d["stack"]["servers"]["main"].update(theme="neon"), "unknown theme"),
    (lambda d: d.update(stage={**d["stage"], "header": {"height": 20}}), "at least 40"),
])
def test_invalid_configs(tmp_path, mutate, message):
    doc = minimal()
    mutate(doc)
    with pytest.raises(config.ConfigError, match=message):
        config.load(write(tmp_path, doc), write=False)


def test_new_demo_from_template(tmp_path):
    dest = tmp_path / "harbor"
    shutil.copytree(KIT / "templates" / "demo", dest)
    for f in dest.rglob("*"):
        if f.is_file() and f.suffix in {".yaml", ".md", ".html", ".py", ".ts"}:
            f.write_text(f.read_text().replace("__DEMO__", "harbor"))
    cfg = config.load(dest, write=False)
    assert cfg["meta"]["slug"] == "harbor-demo"
    assert [s["id"] for s in cfg["scenes"] if s["card"]] == ["s0", "s0b", "s9"]


def test_yaml_1_1_booleans_stay_strings(tmp_path):
    (tmp_path / "demo.yaml").write_text(yaml.safe_dump(minimal()) + "extra: {on: ephemeral, answer: no, flag: true}\n")
    cfg = config.load(tmp_path, write=False)
    assert cfg["extra"] == {"on": "ephemeral", "answer": "no", "flag": True}


def test_release_plugins_and_sources_resolve_into_the_cache(tmp_path, monkeypatch):
    monkeypatch.delenv("SRC_REPO", raising=False)
    doc = minimal(sources={"SRC_REPO": {"git": "https://github.com/org/plugin-x.git", "ref": "v1.2.0"}})
    doc["stack"]["plugins"] = [{"release": {"repo": "org/plugin-x", "tag": "v1.2.0", "asset": "x-*.tar.gz"}}]
    doc["stack"]["services"] = "services.yml"
    doc["meta"] = {"title": "${SRC_REPO}"}
    cfg = config.load(write(tmp_path, doc), write=False)
    src = cfg["sources"][0]
    assert src["path"] == str(config.CACHE / "src" / "plugin-x@v1.2.0") and src["managed"]
    assert cfg["meta"]["title"] == src["path"]
    assert cfg["stack"]["plugins"][0]["bundle"] == str(config.CACHE / "plugins" / "org__plugin-x" / "v1.2.0" / "x-*.tar.gz")
    assert config.fetch_plan(cfg) == [
        ["git", "https://github.com/org/plugin-x.git", "v1.2.0", src["path"]],
        ["release", "org/plugin-x", "v1.2.0", "x-*.tar.gz", str(config.CACHE / "plugins" / "org__plugin-x" / "v1.2.0")],
    ]
    assert cfg["mounts"] == []


def test_user_provided_paths_are_mounted_not_fetched(tmp_path, monkeypatch):
    checkout = tmp_path / "checkout"
    lic = tmp_path / "test.mattermost-license"
    monkeypatch.setenv("SRC_REPO", str(checkout))
    monkeypatch.setenv("DEMO_LICENSE", str(lic))
    demo = tmp_path / "demo"
    demo.mkdir()
    doc = minimal(sources={"SRC_REPO": {"git": "https://example.invalid/x.git"}})
    doc["stack"]["license"] = "${DEMO_LICENSE}"
    doc["stack"]["plugins"] = [{"bundle": "${SRC_REPO}/dist/*.tar.gz"}]
    cfg = config.load(write(demo, doc), write=False)
    assert config.fetch_plan(cfg) == []
    assert set(cfg["mounts"]) == {str(checkout), str(lic), str(checkout / "dist")}


def test_demo_host_reaches_servers(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_HOST", "host.docker.internal")
    doc = minimal()
    doc["stage"]["windows"].append({"name": "panel", "url": "http://${DEMO_HOST}:28090/", "width": 400})
    doc["stage"]["windows"][0]["width"] = 2160
    cfg = config.load(write(tmp_path, doc), write=False)
    assert cfg["stack"]["servers"]["main"]["api"] == "http://host.docker.internal:28099"
    assert cfg["stage"]["windows"][1]["url"] == "http://host.docker.internal:28090/"


def external(**over):
    doc = {
        "stack": {"external": True, "password": "${DEMO_PASSWORD}", "servers": {"preview": {"port": 8066}}},
        "stage": {"windows": [{"name": "w", "server": "preview", "user": "priya", "path": "/soc/channels/alerts"}]},
        "scenes": [{"id": "s1", "narration": "Hi.", "actions": []}],
    }
    doc.update(over)
    return doc


def test_bundled_stack_is_not_external(tmp_path):
    cfg = config.load(write(tmp_path, minimal()), write=False)
    assert cfg["stack"]["external"] is False and cfg["stack"]["api_user"] == "admin"
    assert cfg["preroll"]["clear_posts"] is True


def test_external_stack_films_as_the_camera_user(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "one-off")
    cfg = config.load(write(tmp_path, external()), write=False)
    assert cfg["stack"]["api_user"] == "priya" and cfg["stack"]["password"] == "one-off"
    assert cfg["preroll"]["clear_posts"] is False and cfg["teams"] == {} and cfg["cast"] == {}
    assert cfg["stack"]["servers"]["preview"]["url"] == "http://preview.test:8066"
    assert config.fetch_plan(cfg) == []


@pytest.mark.parametrize("mutate, message", [
    (lambda d: d["stack"].update(plugins=[{"bundle": "x.tar.gz"}]), "stack.plugins"),
    (lambda d: d["stack"]["servers"]["preview"].update(theme="onyx"), "stack.servers.preview.theme"),
    (lambda d: d.update(teams={"preview": [{"name": "t"}]}), "teams"),
    (lambda d: d.update(preroll={"backstory": [{"server": "preview", "channel": "t/c", "posts": []}]}), "preroll.backstory"),
])
def test_external_stack_rejects_setup_it_would_ignore(tmp_path, monkeypatch, mutate, message):
    monkeypatch.setenv("DEMO_PASSWORD", "one-off")
    doc = external()
    mutate(doc)
    with pytest.raises(config.ConfigError, match=message):
        config.load(write(tmp_path, doc), write=False)


def test_external_server_at_its_own_url(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "one-off")
    doc = external()
    doc["stack"]["servers"]["preview"]["url"] = "https://quiet-fox.trycloudflare.com/"
    cfg = config.load(write(tmp_path, doc), write=False)
    s = cfg["stack"]["servers"]["preview"]
    assert s["url"] == s["api"] == "https://quiet-fox.trycloudflare.com"
    assert s["host"] == "quiet-fox.trycloudflare.com" and s["remote"] is True
    assert cfg["stage"]["windows"][0]["url"] == "https://quiet-fox.trycloudflare.com/soc/channels/alerts"


def test_empty_server_url_films_the_port(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "one-off")
    monkeypatch.delenv("DEMO_SITE_URL", raising=False)
    doc = external()
    doc["stack"]["servers"]["preview"]["url"] = "${DEMO_SITE_URL:-}"
    s = config.load(write(tmp_path, doc), write=False)["stack"]["servers"]["preview"]
    assert s["url"] == "http://preview.test:8066" and s["remote"] is False


@pytest.mark.parametrize("external_stack, url, message", [
    (False, "https://x.example.com", "needs stack.external"),
    (True, "https://x.example.com/team", "must be http"),
    (True, "x.example.com", "must be http"),
])
def test_server_url_validation(tmp_path, monkeypatch, external_stack, url, message):
    monkeypatch.setenv("DEMO_PASSWORD", "one-off")
    doc = external() if external_stack else minimal()
    doc["stack"]["servers"][next(iter(doc["stack"]["servers"]))]["url"] = url
    with pytest.raises(config.ConfigError, match=message):
        config.load(write(tmp_path, doc), write=False)


def test_tilde_means_the_host_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOST_HOME", "/Users/someone")
    assert config.expand_user("~/lic/x.mattermost-license") == "/Users/someone/lic/x.mattermost-license"


def test_tts_defaults_and_validation(tmp_path):
    cfg = config.load(write(tmp_path, minimal()), write=False)
    assert (cfg["meta"]["tts"], cfg["meta"]["voice"]) == ("kokoro", "am_michael")
    cfg = config.load(write(tmp_path, minimal(meta={"tts": "qwen3"})), write=False)
    assert (cfg["meta"]["voice"], cfg["meta"]["seed"]) == ("aiden", 1234) and cfg["meta"]["style"]
    with pytest.raises(config.ConfigError, match="meta.tts"):
        config.load(write(tmp_path, minimal(meta={"tts": "espeak"})), write=False)


def test_budget_defaults_and_override(tmp_path):
    meta = config.load(write(tmp_path, minimal()), write=False)["meta"]
    assert (meta["budget_s"], meta["max_s"], meta["label"]) == (120, 300, "MATTERMOST")
    meta = config.load(write(tmp_path, minimal(meta={"budget_s": 400})), write=False)["meta"]
    assert meta["max_s"] == 400


def test_cards_and_supers(tmp_path):
    scenes = [{"id": "c", "narration": "Hi.", "actions": [{"card": {"type": "title", "headline": "X"}}]},
              {"id": "s", "narration": "Hi.", "super": "One · Two", "actions": []}]
    cfg = config.load(write(tmp_path, minimal(scenes=scenes, meta={"label": "KIT"})), write=False)
    assert cfg["scenes"][1]["super"] == {"text": "One · Two", "label": "KIT", "start_s": 0.6, "hold_s": 4.5}
    for bad, message in [({"type": "poster"}, "card needs"), ({"html": "cards/missing.html"}, "not found")]:
        scenes[0]["actions"] = [{"card": bad}]
        with pytest.raises(config.ConfigError, match=message):
            config.load(write(tmp_path, minimal(scenes=scenes)), write=False)
