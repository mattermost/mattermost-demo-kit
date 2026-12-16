"""Brings a demo's Mattermost stack up to its pre-roll state, and takes it down.

Every server gets its own Postgres on tmpfs, so `down` then `up` is a full reset.
"""
import glob
import importlib.util
import json
import os
import subprocess
import tarfile
import time
from pathlib import Path
from types import SimpleNamespace

import yaml

from .mm import MMError, Session, retry, wait_ping

BASE_ENV = {
    "TZ": "UTC",
    "MM_SERVICEENVIRONMENT": "test",
    "MM_SQLSETTINGS_DRIVERNAME": "postgres",
    "MM_SERVICESETTINGS_LISTENADDRESS": ":8065",
    "MM_SERVICESETTINGS_ENABLELOCALMODE": "true",
    "MM_SERVICESETTINGS_ENABLEONBOARDINGFLOW": "false",
    "MM_SERVICESETTINGS_ENABLETUTORIAL": "false",
    "MM_SERVICESETTINGS_ENABLEONBOARDING": "false",
    "MM_SERVICESETTINGS_ENABLEDESKTOPLANDINGPAGE": "false",
    "MM_EMAILSETTINGS_SENDEMAILNOTIFICATIONS": "false",
    "MM_EMAILSETTINGS_ENABLEPREVIEWMODEBANNER": "false",
    "MM_TEAMSETTINGS_ENABLECUSTOMBRAND": "false",
    "MM_PLUGINSETTINGS_ENABLEUPLOADS": "true",
    "MM_PLUGINSETTINGS_AUTOMATICPREPACKAGEDPLUGINS": "false",
    "MM_LOGSETTINGS_CONSOLELEVEL": "INFO",
    "MM_LOGSETTINGS_ENABLEFILE": "false",
}
BASE_CONFIG = {
    "TeamSettings": {"TeammateNameDisplay": "full_name"},
    "ServiceSettings": {"CollapsedThreads": "disabled"},
}
PG = "postgres://mmuser:mmuser_password@postgres-{s}:5432/mattermost?sslmode=disable&connect_timeout=10"


def merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def compose_file(cfg) -> Path:
    stack = cfg["stack"]
    services = {}
    for name, s in stack["servers"].items():
        services[f"postgres-{name}"] = {
            "image": "postgres:14-alpine",
            "environment": {"POSTGRES_USER": "mmuser", "POSTGRES_PASSWORD": "mmuser_password",
                            "POSTGRES_DB": "mattermost"},
            "tmpfs": ["/var/lib/postgresql/data"],
            "healthcheck": {"test": ["CMD-SHELL", "pg_isready -U mmuser -d mattermost"],
                            "interval": "3s", "timeout": "3s", "retries": 20},
        }
        env = {**BASE_ENV, **stack["env"], **s["env"],
               "MM_CONFIG": PG.format(s=name), "MM_SQLSETTINGS_DATASOURCE": PG.format(s=name),
               "MM_SERVICESETTINGS_SITEURL": s["url"], "MM_TEAMSETTINGS_SITENAME": s["site_name"]}
        services[f"mattermost-{name}"] = {
            "image": s.get("image", stack["image"]),
            "platform": s.get("platform", stack.get("platform", "linux/amd64")),
            "depends_on": {f"postgres-{name}": {"condition": "service_healthy"}},
            "ports": [f"{s['port']}:8065"],
            "tmpfs": [f"/mattermost/{d}:uid=2000,gid=2000" for d in ("config", "logs", "data", "client/plugins")]
                     + ["/mattermost/plugins:uid=2000,gid=2000,exec"],
            "environment": {k: str(v) for k, v in env.items()},
        }
    doc = {"services": services}
    if stack.get("subnet"):
        doc["networks"] = {"default": {"ipam": {"config": [{"subnet": stack["subnet"]}]}}}
    path = Path(cfg["paths"]["out"]) / "stack" / "compose.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# Generated from demo.yaml by the demo kit; do not edit.\n" + yaml.safe_dump(doc, sort_keys=False))
    return path


def compose_cmd(cfg) -> list:
    cmd = ["docker", "compose", "-p", cfg["stack"]["project"], "--project-directory", cfg["paths"]["demo"],
           "-f", str(Path(cfg["paths"]["out"]) / "stack" / "compose.yml")]
    if cfg["stack"].get("services"):
        cmd += ["-f", cfg["stack"]["services"]]
    return cmd


def compose(cfg, *args, capture=False, check=True):
    r = subprocess.run(compose_cmd(cfg) + list(args), check=False, text=True,
                       capture_output=capture, env=os.environ)
    if check and r.returncode:
        raise RuntimeError(f"docker compose {' '.join(args[:3])} failed: {(r.stderr or '').strip()[:500]}")
    return r


def plugin_bundle(pattern: str):
    hits = sorted(glob.glob(pattern), key=os.path.getmtime)
    if not hits:
        raise RuntimeError(f"no plugin bundle matches {pattern}: run `make fetch` for a release, "
                           "or build the plugin (make dist) for a local bundle")
    bundle = hits[-1]
    with tarfile.open(bundle) as tar:
        member = next(m for m in tar.getmembers() if m.name.count("/") == 1 and m.name.endswith("/plugin.json"))
        manifest = json.load(tar.extractfile(member))
    return bundle, manifest["id"]


class Server:
    def __init__(self, cfg, name):
        self.cfg, self.name = cfg, name
        self.spec = cfg["stack"]["servers"][name]
        self.api = self.spec["api"]
        self.password = cfg["stack"]["password"]
        self._sessions = {}

    @property
    def admin(self) -> Session:
        return self.session("admin")

    def session(self, user) -> Session:
        if user not in self._sessions:
            self._sessions[user] = Session(self.api, user, self.password)
        return self._sessions[user]

    def mmctl(self, *args, ok_if=()):
        r = compose(self.cfg, "exec", "-T", f"mattermost-{self.name}", "mmctl", "--local", *args,
                    capture=True, check=False)
        if r.returncode and not any(s in (r.stdout + r.stderr) for s in ok_if):
            raise RuntimeError(f"{self.name}: mmctl {' '.join(args[:3])}: {(r.stderr or r.stdout).strip()[:300]}")
        return r.stdout

    def psql(self, sql):
        compose(self.cfg, "exec", "-T", f"postgres-{self.name}", "psql", "-q", "-U", "mmuser", "-d", "mattermost",
                "-c", sql, capture=True)

    def copy_in(self, src, dst):
        compose(self.cfg, "cp", src, f"mattermost-{self.name}:{dst}", capture=True)

    def team_id(self, team):
        return self.admin.get(f"/api/v4/teams/name/{team}")["id"]

    def channel_id(self, team_channel):
        team, channel = team_channel.split("/")
        return self.admin.get(f"/api/v4/teams/name/{team}/channels/name/{channel}")["id"]


def prefs(s: Session, theme):
    entries = [
        ("advanced_settings", "join_leave", "false"),
        ("display_settings", "collapsed_reply_threads", "off"),
        ("tutorial_step", s.uid, "999"),
        ("recommended_next_steps", "hide", "true"),
        ("onboarding_task_list", "onboarding_task_list_show", "false"),
        ("onboarding_task_list", "onboarding_task_list_open", "false"),
        ("drafts", "drafts_tour_tip_showed", json.dumps({"drafts_tour_tip_showed": True})),
        ("actions_menu", "actions_menu_tutorial_state", json.dumps({"actions_menu_modal_viewed": True})),
        ("crt_thread_pane_step", s.uid, "999"),
    ]
    if theme:
        entries.append(("theme", "", json.dumps(theme)))
    s.put(f"/api/v4/users/{s.uid}/preferences",
          [{"user_id": s.uid, "category": c, "name": n, "value": v} for c, n, v in entries])


def load_hook(path):
    spec = importlib.util.spec_from_file_location("demo_setup_hook", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def is_up(cfg) -> bool:
    r = compose(cfg, "ps", "-q", capture=True, check=False)
    return bool(r.stdout.strip())


def check_external(cfg):
    stack = cfg["stack"]
    for name, s in stack["servers"].items():
        wait_ping(s["api"], timeout_s=30)
        try:
            Session(s["api"], stack["api_user"], stack["password"])
        except MMError as e:
            raise RuntimeError(f"{name}: {e}; is stack.password current for the running server?") from None
    print("External stack ready (the kit does not start, reset or stop it):")
    for name, s in stack["servers"].items():
        print(f"  {name:8} {s['url']}  (as {stack['api_user']})   [reached at {s['api']}]")


def up(cfg):
    stack = cfg["stack"]
    if stack["external"]:
        return check_external(cfg)
    compose_file(cfg)
    if is_up(cfg):
        raise RuntimeError(f"stack {stack['project']} is already running: use `make reset` for a fresh pre-roll")
    bundles = [(p, *plugin_bundle(p["bundle"])) for p in stack["plugins"]]
    for p, bundle, pid in bundles:
        print(f"plugin {pid}: {bundle}")

    compose(cfg, "up", "-d", "--build")
    servers = {name: Server(cfg, name) for name in stack["servers"]}
    for s in servers.values():
        wait_ping(s.api)
    print(f"servers up: {', '.join(servers)}")

    # admin first: Mattermost makes the first user on a fresh server a system admin.
    for s in servers.values():
        s.mmctl("user", "create", "--email", "admin@demo.invalid", "--username", "admin", "--password",
                s.password, "--firstname", "Demo", "--lastname", "Admin", "--system-admin")
    for username, c in cfg["cast"].items():
        s = servers[c["server"]]
        extra = ["--system-admin"] if c.get("system_admin") else []
        s.mmctl("user", "create", "--email", f"{username}@demo.invalid", "--username", username,
                "--password", s.password, "--firstname", c["first"], "--lastname", c["last"], *extra)
    for server, teams in cfg["teams"].items():
        s = servers[server]
        for t in teams:
            s.mmctl("team", "create", "--name", t["name"], "--display-name", t["display"])
            s.mmctl("team", "users", "add", t["name"], "admin", *t["members"])
            for ch in t["channels"]:
                flags = ["--private"] if ch.get("private") else []
                s.mmctl("channel", "create", "--team", t["name"], "--name", ch["name"],
                        "--display-name", ch["display"], *flags)
                s.mmctl("channel", "users", "add", f"{t['name']}:{ch['name']}", "admin", *ch["members"])
    print("users, teams and channels created")

    lic = stack.get("license")
    if lic and Path(lic).is_file():
        for s in servers.values():
            s.copy_in(lic, "/tmp/demo.mattermost-license")
            s.mmctl("license", "upload", "/tmp/demo.mattermost-license")
        print("license applied")
    else:
        print("warning: no license file (stack.license); the product shows its unlicensed edition")

    for p, bundle, pid in bundles:
        for name in p["servers"]:
            s = servers[name]
            s.copy_in(bundle, f"/tmp/{pid}.tar.gz")
            s.mmctl("plugin", "add", f"/tmp/{pid}.tar.gz", "--force")
            s.mmctl("plugin", "enable", pid)
    if bundles:
        print("plugins deployed")

    for name, s in servers.items():
        patch = merge(merge(BASE_CONFIG, stack["config"]), s.spec["config"])
        s.admin.put("/api/v4/config/patch", patch)
        for user in ["admin"] + [u for u, c in cfg["cast"].items() if c["server"] == name]:
            prefs(s.session(user), s.spec["theme_json"])
    print("config and user preferences applied")

    for username, c in cfg["cast"].items():
        s = servers[c["server"]]
        uid = s.session(username).uid
        for team in c["team_admin"]:
            s.admin.put(f"/api/v4/teams/{s.team_id(team)}/members/{uid}/schemeRoles",
                        {"scheme_admin": True, "scheme_user": True})
        for tc in c["channel_admin"]:
            s.admin.put(f"/api/v4/channels/{s.channel_id(tc)}/members/{uid}/schemeRoles",
                        {"scheme_admin": True, "scheme_user": True})

    hook = load_hook(stack["setup_hook"]) if stack.get("setup_hook") else None
    ctx = SimpleNamespace(cfg=cfg, servers=servers, compose=lambda *a, **k: compose(cfg, *a, **k), retry=retry)
    if hook and hasattr(hook, "setup"):
        hook.setup(ctx)
        print("setup hook done")

    preroll = cfg["preroll"]
    if preroll["clear_posts"]:
        for server, teams in cfg["teams"].items():
            s = servers[server]
            for t in teams:
                for ch in t["channels"]:
                    cid = s.channel_id(f"{t['name']}/{ch['name']}")
                    for pid in s.admin.get(f"/api/v4/channels/{cid}/posts?per_page=200")["posts"]:
                        s.admin.call("DELETE", f"/api/v4/posts/{pid}")
        print("setup and join posts cleared")

    for b in preroll["backstory"]:
        s = servers[b["server"]]
        cid = s.channel_id(b["channel"])
        ids = []
        for entry in b["posts"]:
            ids.append(s.session(entry["user"]).post("/api/v4/posts", {"channel_id": cid, "message": entry["text"]})["id"])
            time.sleep(0.05)
        if ids:
            shift = int(b["hours_ago"] * 3600000)
            id_list = ",".join(f"'{i}'" for i in ids)
            s.psql(f"UPDATE posts SET createat = createat - {shift}, updateat = updateat - {shift} WHERE id IN ({id_list});")
        print(f"{b['server']}: {len(ids)} backstory posts in {b['channel']}, {b['hours_ago']}h ago")

    if hook and hasattr(hook, "after_preroll"):
        hook.after_preroll(ctx)

    print("\nDemo stack ready (password: %s):" % stack["password"])
    for name, s in stack["servers"].items():
        users = ", ".join(["admin"] + [u for u, c in cfg["cast"].items() if c["server"] == name])
        print(f"  {name:8} {s['url']}  ({users})   [in your browser: http://localhost:{s['port']}]")


def down(cfg):
    if cfg["stack"]["external"]:
        return
    compose_file(cfg)
    compose(cfg, "down", "--remove-orphans", "--volumes")
