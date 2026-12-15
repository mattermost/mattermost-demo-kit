"""CrossGuard pre-roll: one Remote per side through the stand-in guard, team authorized, channels linked.

The low outbound link is left for s1 to make on camera.
"""
import json
import urllib.request

SECRET = "demo-guard-direct-shared-secret-0123456789abcdef"
TEAM, CHANNEL = "port-arlen", "port-arlen/typhoon-kestrel"


def direct(name, endpoint="", fmt="", profile="", warn=False, files=False):
    conn = {"name": name, "provider": "crossguard-direct", "file_transfer_enabled": files,
            "crossguard_direct": {"shared_secret": SECRET}}
    if endpoint:
        conn["crossguard_direct"].update(endpoint_url=endpoint, remote_conn_name=name)
    if fmt:
        conn["message_format"] = fmt
    if profile:
        conn.update(constraint_profile=profile, constraint_warn_authors=warn)
    return conn


REMOTES = {
    "low": {"remote": "jtf-ops", "links": ["inbound:jtf-ops/relay-down"],
            "config": [{"name": "jtf-ops", "display_name": "JTF Operations Center", "id": "crossguard:jtf-ops",
                        "outbound": [direct("relay-up", "http://cds:8080", "xml", "infodas-sgwx", True, True)],
                        "inbound": [direct("relay-down")]}]},
    "high": {"remote": "coalition-net", "links": ["outbound:coalition-net/relay-down", "inbound:coalition-net/relay-up"],
             "config": [{"name": "coalition-net", "display_name": "Coalition Relief Network",
                         "id": "crossguard:coalition-net",
                         "outbound": [direct("relay-down", "http://cds:8080", "xml")],
                         "inbound": [direct("relay-up", files=True)]}]},
}


def setup(ctx):
    for name, r in REMOTES.items():
        s = ctx.servers[name]
        s.admin.put("/api/v4/config/patch",
                    {"PluginSettings": {"Plugins": {"crossguard": {"remotes": json.dumps(r["config"])}}}})
        team = s.team_id(TEAM)
        ctx.retry(lambda: s.admin.post(f"/plugins/crossguard/api/v1/teams/{team}/init?remote={r['remote']}"))
        channel = s.channel_id(CHANNEL)
        for key in r["links"]:
            s.admin.post(f"/plugins/crossguard/api/v1/channels/{channel}/init?connection_name={key}")
        print(f"{name}: remote {r['remote']}, team authorized, linked {', '.join(r['links'])}")


def after_preroll(ctx):
    urllib.request.urlopen(urllib.request.Request(f"http://{ctx.cfg['host']}:28080/reset", method="POST"), timeout=5)
    print("guard: decision log reset")
