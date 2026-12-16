"""Demo kit command line. bin/demo runs it inside the recorder container; each demo's Makefile calls bin/demo.

  demo.py doctor [--demo DIR]          check the recording environment
  demo.py warm                         download the Kokoro weights
  demo.py setup-host                   optional Linux host mode (venv + Node) instead of the container
  demo.py new NAME                     start demos/NAME from the template
  demo.py --demo DIR plan              host paths to mount and what bin/demo must fetch (tab-separated)
  demo.py --demo DIR fetch-release REPO TAG ASSET DIR   download a release asset (GITHUB_TOKEN for private repos)
  demo.py --demo DIR config            validate demo.yaml and print the stage layout
  demo.py --demo DIR up|down|reset     demo stack
  demo.py --demo DIR voice [SCENE...]  narration
  demo.py --demo DIR audition [--voices a,b] [--scene ID]
  demo.py --demo DIR verify|rehearse|record [--scenes a,b] [--keep] [--no-reset]
  demo.py --demo DIR render [TAKE] [--draft]   assemble out/final from a recorded take (--draft: 720p/30 only)
  demo.py --demo DIR still SECONDS...  frames from the captioned cut into out/stills/ (for review)
  demo.py --demo DIR sheet [SECONDS...]   one contact sheet of the cut (default: every join and segment middle)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from demokit import env  # noqa: E402

KIT = Path(__file__).resolve().parent.parent
DIRECTOR = KIT / "engine" / "director"
WPS = 2.4  # narration words per second, for runtime estimates


def require_voice(cfg):
    from demokit import voice
    stale = voice.stale(cfg)
    if stale:
        sys.exit(f"narration is missing or out of date for {', '.join(stale)}: run `make voice` first")


def director(cfg, mode, args):
    local = DIRECTOR / "node_modules" / ".bin" / "tsx"
    tsx = str(local) if local.exists() else shutil.which("tsx")
    if not tsx:
        sys.exit("director dependencies missing: run `make setup` in the kit")
    flags = {"verify": ["--verify"], "rehearse": [], "record": ["--record"]}[mode]
    if args.scenes:
        flags += ["--scenes", args.scenes]
    if args.keep:
        flags += ["--keep"]
    r = subprocess.run([tsx, str(DIRECTOR / "director.ts"), *flags], cwd=DIRECTOR,
                       env={**os.environ, "DEMO_DIR": cfg["paths"]["demo"]})
    if r.returncode:
        sys.exit(r.returncode)


def print_layout(cfg):
    st = cfg["stage"]
    print(f"{cfg['meta']['title']}  ({cfg['meta']['slug']}, voice {cfg['meta']['voice']})")
    print(f"screen {st['screen']['width']}x{st['screen']['height']} on {st['display']}, header {st['header']['height']}px")
    for w in st["windows"]:
        what = f"{w['server']} as {w['user']} at {w['path']}" if w["kind"] == "mattermost" else w["url"]
        print(f"  window {w['name']:8} x={w['x']:<5} {w['w']}x{w['h']} scale {w['scale']}  {what}")
    for name, s in cfg["stack"]["servers"].items():
        print(f"  server {name:8} {s['url']}  theme {s['theme'] if isinstance(s['theme'], str) else 'custom'}")
    cards = sum(1 for s in cfg["scenes"] if s["card"])
    words = sum(len(s["narration"].split()) for s in cfg["scenes"])
    print(f"  {len(cfg['scenes'])} scenes ({cards} cards), {words} narration words")
    budget, limit = cfg["meta"]["budget_s"], cfg["meta"]["max_s"]
    total = 0.0
    for s in cfg["scenes"]:
        n = len(s["narration"].split())
        secs = n / WPS + (1.9 if s["card"] else 1.0)
        total += secs
        own = f" / budget {s['budget_s']}s" + ("  OVER" if secs > s["budget_s"] * 1.1 else "") if s.get("budget_s") else ""
        print(f"    {s['id']:6} {'card' if s['card'] else 'stage':5} {n:4} words  ~{secs:5.1f}s{own}")
    from demokit import edit
    for s in cfg["scenes"]:
        for warning in edit.card_warnings(s["card"]):
            print(f"  WARNING {s['id']}: {warning}")
    verdict = "OVER THE MAXIMUM" if total > limit else "over budget: cut words or scenes" if total > budget * 1.1 else "within budget"
    print(f"  estimated runtime ~{total:.0f}s ({int(total // 60)}:{total % 60:04.1f}) against a {budget}s budget "
          f"({limit}s maximum): {verdict}")


def new_demo(name):
    dest = KIT / "demos" / name
    if dest.exists():
        sys.exit(f"{dest} already exists")
    shutil.copytree(KIT / "templates" / "demo", dest)
    for f in dest.rglob("*"):
        if f.is_file() and f.suffix in {".yaml", ".md", ".html", ".py", ".ts", ""}:
            f.write_text(f.read_text().replace("__DEMO__", name))
    print(f"created {dest}; edit demo.yaml, then `make -C {dest} config`")


def fetch_release(repo, tag, pattern, dest):
    import fnmatch
    import urllib.error
    import urllib.request
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    path = "latest" if tag == "latest" else f"tags/{tag}"
    try:
        with urllib.request.urlopen(urllib.request.Request(
                f"https://api.github.com/repos/{repo}/releases/{path}", headers=headers)) as r:
            release = json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"release {repo}@{tag}: HTTP {e.code}. A private or internal repo needs the GitHub CLI (gh auth login) "
                 "on the host, or GITHUB_TOKEN set")
    assets = [a for a in release["assets"] if fnmatch.fnmatch(a["name"], pattern)]
    if not assets:
        sys.exit(f"release {repo}@{release['tag_name']} has no asset matching {pattern}")
    Path(dest).mkdir(parents=True, exist_ok=True)
    for a in assets:
        req = urllib.request.Request(a["url"], headers={**headers, "Accept": "application/octet-stream"})
        with urllib.request.urlopen(req) as r:
            (Path(dest) / a["name"]).write_bytes(r.read())
        print(f"downloaded {a['name']} ({repo}@{release['tag_name']})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", type=Path, help="demo folder (holds demo.yaml)")
    ap.add_argument("command")
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--scenes")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--no-reset", action="store_true")
    ap.add_argument("--voices", default="am_michael,af_heart,bf_emma,bm_george")
    ap.add_argument("--scene")
    ap.add_argument("--draft", action="store_true")
    args = ap.parse_args()

    if args.command == "setup-host":
        return env.setup_host()
    if args.command == "warm":
        return env.warm()
    if args.command == "fetch-release":
        return fetch_release(*args.rest)
    if args.command == "new":
        return new_demo(args.rest[0])
    if args.command == "test" and not args.demo:
        sys.exit(subprocess.run([sys.executable, "-m", "pytest", "-q", str(KIT / "tests")], cwd=KIT).returncode)

    from demokit import config
    cfg = config.load(args.demo) if args.demo else None
    if args.command == "doctor":
        sys.exit(0 if env.doctor(cfg) else 1)
    if cfg is None:
        sys.exit("--demo DIR is required for this command")

    from demokit import stack
    cmd = args.command
    if cmd == "plan":
        for m in cfg["mounts"]:
            print(f"mount\t{m}")
        for item in config.fetch_plan(cfg):
            print("\t".join(item))
        if cfg["meta"]["tts"] != "kokoro":
            print(f"host-voice\t{cfg['meta']['tts']}")
    elif cmd == "config":
        print_layout(cfg)
    elif cmd == "up":
        stack.up(cfg)
    elif cmd == "down":
        stack.down(cfg)
    elif cmd == "reset":
        stack.down(cfg)
        stack.up(cfg)
    elif cmd == "voice":
        from demokit import voice
        if cfg["meta"]["tts"] != "kokoro" and os.environ.get("DEMO_RUNNER") != "container":
            # In the container bin/demo has already run the host step; in host mode it is ours to run.
            host_py = KIT / ".cache" / "host-voice" / cfg["meta"]["tts"] / "bin" / "python"
            if not host_py.exists():
                sys.exit(f"no {cfg['meta']['tts']} host environment yet: run `make voice` once without DEMO_RUNNER=host")
            subprocess.run([str(host_py), "-I", "-B", str(KIT / "engine" / "voice_host.py"), "--demo",
                            cfg["paths"]["demo"], *args.rest], check=True)
        voice.render(cfg, set(args.rest))
    elif cmd == "audition":
        from demokit import voice
        voice.audition(cfg, args.voices.split(","), args.scene)
    elif cmd in ("verify", "rehearse", "record"):
        if cmd != "verify":
            require_voice(cfg)
        if not args.no_reset:
            stack.down(cfg)
            stack.up(cfg)
        director(cfg, cmd, args)
    elif cmd == "still":
        final = Path(cfg["paths"]["out"]) / "final" / f"{cfg['meta']['slug']}-1080p-captions.mp4"
        dest = Path(cfg["paths"]["out"]) / "stills"
        dest.mkdir(parents=True, exist_ok=True)
        for t in args.rest:
            png = dest / f"{float(t):07.2f}.png"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", t, "-i", str(final), "-frames:v", "1", str(png)],
                           check=True)
            print(png)
    elif cmd == "test":
        target = Path(cfg["paths"]["demo"]) / (args.rest[0] if args.rest else ".")
        sys.exit(subprocess.run([sys.executable, "-m", "pytest", "-q", str(target)], cwd=target).returncode)
    elif cmd == "render":
        require_voice(cfg)
        from demokit import edit
        edit.assemble(cfg, args.rest[0] if args.rest else None, draft=args.draft)
    elif cmd == "sheet":
        out = Path(cfg["paths"]["out"])
        video = out / "final" / f"{cfg['meta']['slug']}-1080p.mp4"
        if not video.exists():
            sys.exit("no cut yet: run `make render` first")
        cmd_args = ["--at", ",".join(args.rest)] if args.rest else ["--timeline", str(out / "build" / "sheet-timeline.json")]
        subprocess.run([sys.executable, str(KIT / "engine" / "brand" / "scripts" / "contact_sheet.py"), str(video),
                        *cmd_args, "--out", str(out / "stills" / "sheet.png")], check=True)
    else:
        sys.exit(f"unknown command {cmd}\n\n{__doc__}")


if __name__ == "__main__":
    main()
