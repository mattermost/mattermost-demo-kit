"""Loads a demo's demo.yaml: expands ${VAR} references, fills defaults and lays out the stage.

The resolved config is written to <demo>/out/resolved.json, which the director reads.
"""
import json
import os
import re
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parents[2]
CACHE = KIT / ".cache"
CARD_TYPES = ("title", "section", "end")
DEFAULT_IMAGE = "mattermost/mattermost-enterprise-edition:latest"
VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")
THEMES = {
    "denim": None,
    "onyx": {"sidebarBg": "#202228", "sidebarText": "#ffffff", "sidebarUnreadText": "#ffffff",
             "sidebarTextHoverBg": "#25262a", "sidebarTextActiveBorder": "#4a7ce8",
             "sidebarTextActiveColor": "#ffffff", "sidebarHeaderBg": "#24272d", "sidebarHeaderTextColor": "#ffffff",
             "sidebarTeamBarBg": "#292c33", "onlineIndicator": "#3db887", "awayIndicator": "#f5ab00",
             "dndIndicator": "#d24b4e", "mentionBg": "#4b7ce7", "mentionColor": "#ffffff",
             "centerChannelBg": "#191b1f", "centerChannelColor": "#e3e4e8", "newMessageSeparator": "#1adbdb",
             "linkColor": "#5d89ea", "buttonBg": "#4a7ce8", "buttonColor": "#ffffff", "errorTextColor": "#da6c6e",
             "mentionHighlightBg": "#0d6e6e", "mentionHighlightLink": "#a4f4f4", "codeTheme": "monokai"},
}


class ConfigError(Exception):
    pass


class Loader(yaml.SafeLoader):
    """YAML 1.2 booleans: PyYAML's 1.1 rules turn keys like `on:` (zoom) and values like `no` into bools."""


Loader.yaml_implicit_resolvers = {
    k: [r for r in v if r[0] != "tag:yaml.org,2002:bool"] for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),
                             list("tTfF"))


def expand(value, env):
    if isinstance(value, str):
        def sub(m):
            name, default = m.group(1), m.group(2)
            if env.get(name):
                return env[name]
            if default is not None:
                return default
            raise ConfigError(f"${{{name}}} is not set and has no default")
        return VAR.sub(sub, value)
    if isinstance(value, list):
        return [expand(v, env) for v in value]
    if isinstance(value, dict):
        return {k: expand(v, env) for k, v in value.items()}
    return value


def expand_user(value: str) -> str:
    """`~` means the host user's home, also inside the recorder container (HOST_HOME)."""
    if value == "~" or value.startswith("~/"):
        return os.environ.get("HOST_HOME", str(Path.home())) + value[1:]
    return value


def demo_path(demo: Path, value: str) -> str:
    if value.startswith(("./", "../")):
        return str((demo / value).resolve())
    return expand_user(value)


def local_env() -> dict:
    """<kit>/local.env (gitignored): machine-specific KEY=VALUE settings such as DEMO_LICENSE."""
    path = KIT / "local.env"
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                out[key.strip()] = expand_user(value.strip())
    return out


def repo_name(url: str) -> str:
    return url.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1]


def split_name(full: str):
    first, _, last = full.rpartition(" ")
    return (first, last) if first else (full, "")


def load(demo: Path, write=True) -> dict:
    demo = demo.resolve()
    src = demo / "demo.yaml"
    if not src.exists():
        raise ConfigError(f"no demo.yaml in {demo}")
    raw = yaml.load(src.read_text(), Loader=Loader) or {}

    env = {**local_env(), **os.environ}
    host = env.get("DEMO_HOST") or "127.0.0.1"
    env["DEMO_HOST"] = host
    sources = []
    for name, src in (raw.pop("sources", None) or {}).items():
        given = env.get(name)
        path = given or str(CACHE / "src" / f"{repo_name(src['git'])}@{src.get('ref', 'HEAD')}")
        env[name] = path
        os.environ[name] = path
        sources.append({"var": name, "git": src["git"], "ref": src.get("ref"), "path": path, "managed": not given})
    resolved_vars = {}
    for name, value in (raw.pop("vars", None) or {}).items():
        value = demo_path(demo, expand(str(value), env))
        resolved_vars[name] = value
        env[name] = value
        os.environ[name] = value
    cfg = expand(raw, env)
    cfg["vars"] = resolved_vars
    cfg["sources"] = sources
    cfg["host"] = host
    cfg["paths"] = {"demo": str(demo), "kit": str(KIT), "out": str(demo / "out"), "cache": str(CACHE)}

    meta = cfg.setdefault("meta", {})
    meta.setdefault("slug", demo.name)
    meta.setdefault("title", demo.name)
    meta.setdefault("tts", "kokoro")
    if meta["tts"] not in ("kokoro", "qwen3"):
        raise ConfigError("meta.tts must be kokoro or qwen3")
    meta.setdefault("voice", "am_michael" if meta["tts"] == "kokoro" else "aiden")
    meta.setdefault("speed", 1.0)
    meta.setdefault("seed", 1234)
    meta.setdefault("style", "Speak as a calm, confident product-video narrator: warm, clear and measured, "
                             "with natural emphasis.")
    meta.setdefault("narration_tail_s", 0.6)
    meta.setdefault("budget_s", 120)
    meta.setdefault("max_s", max(300, meta["budget_s"]))
    meta.setdefault("label", "MATTERMOST")

    stack = cfg.setdefault("stack", {})
    stack.setdefault("external", False)
    if stack["external"]:
        check_external(cfg)
    stack.setdefault("project", meta["slug"])
    stack.setdefault("image", DEFAULT_IMAGE)
    stack.setdefault("password", "password")
    stack.setdefault("plugins", [])
    stack.setdefault("env", {})
    stack.setdefault("config", {})
    if stack.get("license"):
        stack["license"] = demo_path(demo, stack["license"])
    for key in ("services", "setup_hook"):
        if stack.get(key):
            stack[key] = str((demo / stack[key]).resolve())
    servers = stack.get("servers") or {}
    if not servers:
        raise ConfigError("stack.servers needs at least one server")
    for name, s in servers.items():
        s.setdefault("site_name", name)
        s.setdefault("theme", "denim")
        s.setdefault("env", {})
        s.setdefault("config", {})
        if s.get("url"):
            # A server elsewhere (a tunnel, a cloud instance): the browser and the API both use its own address.
            if not stack["external"]:
                raise ConfigError(f"stack.servers.{name}.url needs stack.external: true")
            m = re.match(r"^(https?)://([^/:]+)(?::\d+)?/?$", s["url"])
            if not m:
                raise ConfigError(f"stack.servers.{name}.url must be http(s)://host[:port], not {s['url']!r}")
            s["url"] = s["api"] = s["url"].rstrip("/")
            s["host"] = m.group(2)
            s["remote"] = True
            s.pop("port", None)
        else:
            if "port" not in s:
                raise ConfigError(f"stack.servers.{name}.port is required")
            s.setdefault("host", f"{name}.test")
            s["url"] = f"http://{s['host']}:{s['port']}"
            s["api"] = f"http://{host}:{s['port']}"
            s["remote"] = False
        if isinstance(s["theme"], str):
            if s["theme"] not in THEMES:
                raise ConfigError(f"unknown theme {s['theme']}; use one of {', '.join(THEMES)} or a theme dict")
            s["theme_json"] = THEMES[s["theme"]]
        else:
            s["theme_json"] = s["theme"]
    for p in stack["plugins"]:
        if "release" in p:
            r = p["release"]
            r.setdefault("tag", "latest")
            r.setdefault("asset", "*.tar.gz")
            r["dir"] = str(CACHE / "plugins" / r["repo"].replace("/", "__") / r["tag"])
            p["bundle"] = str(Path(r["dir"]) / r["asset"])
        elif "bundle" in p:
            p["bundle"] = demo_path(demo, p["bundle"])
        else:
            raise ConfigError("each stack.plugins entry needs `release: {repo, tag, asset}` or `bundle: <path glob>`")
        p.setdefault("servers", list(servers))

    cast = cfg.setdefault("cast", {})
    for username, c in cast.items():
        if c.get("server") not in servers:
            raise ConfigError(f"cast.{username}.server must be one of {', '.join(servers)}")
        c.setdefault("name", username)
        c["first"], c["last"] = split_name(c["name"])
        c.setdefault("team_admin", [])
        c.setdefault("channel_admin", [])

    teams = cfg.setdefault("teams", {})
    for server, entries in teams.items():
        if server not in servers:
            raise ConfigError(f"teams.{server}: unknown server")
        for t in entries:
            t.setdefault("display", t["name"])
            t.setdefault("members", [u for u, c in cast.items() if c["server"] == server])
            for ch in t.setdefault("channels", []):
                ch.setdefault("display", ch["name"])
                ch.setdefault("members", t["members"])

    preroll = cfg.setdefault("preroll", {})
    preroll.setdefault("clear_posts", not stack["external"])
    preroll.setdefault("backstory", [])
    preroll.setdefault("checks", [])
    for b in preroll["backstory"]:
        b.setdefault("hours_ago", 21)

    cfg["stage"] = layout(cfg.get("stage") or {}, servers, demo)
    camera = next((w["user"] for w in cfg["stage"]["windows"] if w["kind"] == "mattermost"), "admin")
    stack.setdefault("api_user", camera if stack["external"] else "admin")
    cfg.setdefault("scenes", [])
    seen = set()
    for scene in cfg["scenes"]:
        if scene["id"] in seen:
            raise ConfigError(f"duplicate scene id {scene['id']}")
        seen.add(scene["id"])
        scene.setdefault("title", scene["id"])
        scene.setdefault("narration", "")
        scene.setdefault("actions", [])
        scene["card"] = next((a["card"] for a in scene["actions"] if "card" in a), None)
        card = scene["card"]
        if card is not None:
            if not isinstance(card, dict) or not (card.get("html") or card.get("type") in CARD_TYPES):
                raise ConfigError(f"scene {scene['id']}: card needs `type: {'|'.join(CARD_TYPES)}` or `html: <file>`")
            if card.get("html") and not (demo / card["html"]).is_file():
                raise ConfigError(f"scene {scene['id']}: card file {card['html']} not found")
        sup = scene.get("super")
        if sup is not None:
            if card is not None:
                raise ConfigError(f"scene {scene['id']}: a card scene has no lower third")
            sup = {"text": sup} if isinstance(sup, str) else dict(sup)
            if not sup.get("text"):
                raise ConfigError(f"scene {scene['id']}: super needs text")
            sup.setdefault("label", meta["label"])
            sup.setdefault("start_s", 0.6)
            sup.setdefault("hold_s", 4.5)
            scene["super"] = sup

    cfg["mounts"] = outside_paths(cfg)
    if write:
        out = demo / "out"
        out.mkdir(exist_ok=True)
        (out / "resolved.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    return cfg


EXTERNAL_UNUSED = {
    "stack": ("plugins", "license", "services", "setup_hook", "env", "config", "image", "subnet"),
    "server": ("env", "config", "image", "theme"),
}


def check_external(cfg):
    """An external stack is started, seeded and reset by something else; the kit only films it."""
    stack = cfg["stack"]
    unused = [f"stack.{k}" for k in EXTERNAL_UNUSED["stack"] if stack.get(k)]
    for name, s in (stack.get("servers") or {}).items():
        unused += [f"stack.servers.{name}.{k}" for k in EXTERNAL_UNUSED["server"] if s.get(k)]
    if cfg.get("teams"):
        unused.append("teams")
    preroll = cfg.get("preroll") or {}
    unused += [f"preroll.{k}" for k in ("clear_posts", "backstory") if preroll.get(k)]
    if unused:
        raise ConfigError(f"stack.external: true, so the kit does not set up the servers; remove {', '.join(unused)}")


def outside_paths(cfg) -> list:
    """Host paths outside the kit that the recorder container must also mount (same path, read-only)."""
    paths = [v for v in cfg["vars"].values() if v.startswith("/")]
    paths += [s["path"] for s in cfg["sources"] if not s["managed"]]
    if cfg["stack"].get("license"):
        paths.append(cfg["stack"]["license"])
    paths += [str(Path(p["bundle"]).parent) for p in cfg["stack"]["plugins"] if "release" not in p]
    out = []
    for p in paths:
        p = str(Path(p))
        if not Path(p).is_relative_to(KIT) and p not in out and "*" not in p:
            out.append(p)
    return out


def fetch_plan(cfg) -> list:
    """What must be downloaded on the host (with the user's own git and gh logins) before the stack can start."""
    plan = []
    for s in cfg["sources"]:
        if s["managed"]:
            plan.append(["git", s["git"], s["ref"] or "", s["path"]])
    for p in cfg["stack"]["plugins"]:
        if "release" in p:
            r = p["release"]
            plan.append(["release", r["repo"], r["tag"], r["asset"], r["dir"]])
    return plan


def layout(stage: dict, servers: dict, demo: Path) -> dict:
    width, height = stage.get("screen", [2560, 1440])
    header = stage.get("header") or {}
    header.setdefault("height", 100)
    if header["height"] < 40:
        raise ConfigError("stage.header.height must be at least 40: the edit finds the sync flash in it")
    if header.get("html"):
        header["html"] = str((demo / header["html"]).resolve())
    windows = stage.get("windows") or []
    if not windows:
        raise ConfigError("stage.windows needs at least one window")
    fixed = sum(w.get("width", 0) for w in windows)
    flexible = [w for w in windows if "width" not in w]
    if flexible:
        share = (width - fixed) // len(flexible)
        for w in flexible:
            w["width"] = share
        flexible[-1]["width"] += width - fixed - share * len(flexible)
    if sum(w["width"] for w in windows) != width:
        raise ConfigError(f"stage window widths must add up to the screen width ({width})")
    x = 0
    for w in windows:
        if "server" in w:
            if w["server"] not in servers:
                raise ConfigError(f"stage window {w['name']}: unknown server {w['server']}")
            if "user" not in w:
                raise ConfigError(f"stage window {w['name']}: a server window needs a user")
            w["kind"] = "mattermost"
            w.setdefault("path", "/")
            w["url"] = servers[w["server"]]["url"] + w["path"]
            w.setdefault("scale", stage.get("scale", 0.85))
            w.setdefault("ready", "#post_textbox")
            m = re.match(r"^/([^/]+)/channels/([^/?#]+)", w["path"])
            w["channel"] = f"{m.group(1)}/{m.group(2)}" if m else None
        elif "url" in w:
            w["kind"] = "url"
            w.setdefault("scale", 1.0)
            w.setdefault("ready", None)
        else:
            raise ConfigError(f"stage window {w['name']}: give either server+user or url")
        w.update(x=x, y=header["height"], w=w["width"], h=height - header["height"])
        x += w["width"]
    return {"screen": {"width": width, "height": height}, "display": stage.get("display", ":99"),
            "header": header, "windows": windows, "actions_hook": stage.get("actions_hook"), "tag": stage.get("tag")}
