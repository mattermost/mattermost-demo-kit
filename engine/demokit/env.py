"""Recording-environment checks (`doctor`), Kokoro warm-up, and the optional Linux host-mode setup.

By default every kit command runs inside the recorder image (engine/Dockerfile, via bin/demo),
which has all of this preinstalled; doctor then confirms the image and the demo's inputs.
"""
import glob
import importlib.util
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
IN_CONTAINER = os.environ.get("DEMO_RUNNER") == "container"


def run(*cmd, cwd=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, cwd=cwd)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def doctor(cfg=None) -> bool:
    results = []
    fix_tools = "rebuild the recorder image: make setup" if IN_CONTAINER else "see the recording-env skill"

    def check(name, ok, detail="", fix=""):
        results.append(ok)
        print(f"{'ok  ' if ok else 'FAIL'}  {name}{': ' + detail if detail else ''}")
        if not ok and fix:
            print(f"      fix: {fix}")

    def note(ok, text):
        print(f"{'ok  ' if ok else 'note'}  {text}")

    print(f"runner: {'recorder container' if IN_CONTAINER else 'host'}")
    for tool in ("Xvfb", "ffmpeg", "docker", "node"):
        check(f"{tool} available", shutil.which(tool) is not None, fix=fix_tools)
    code, out = run("ffmpeg", "-hide_banner", "-filters")
    check("ffmpeg has zoompan, subtitles (libass), loudnorm",
          code == 0 and all(f" {f} " in out for f in ("zoompan", "subtitles", "loudnorm")), fix=fix_tools)
    code, out = run("ffmpeg", "-hide_banner", "-devices")
    check("ffmpeg has x11grab", code == 0 and "x11grab" in out, fix=fix_tools)
    code, out = run("docker", "compose", "version")
    check("docker compose reaches the Docker engine", code == 0 and run("docker", "info")[0] == 0,
          out.splitlines()[0] if out else "", fix="is Docker running, and (in the container) is the socket mounted?")

    code, fonts = run("fc-list", ":", "family")
    for family in ("Noto Sans", "Noto Sans CJK", "Noto Color Emoji"):
        check(f"font {family}", family in fonts, fix=fix_tools)

    fonts_dir = KIT / "engine" / "brand" / "assets" / "fonts"
    check("brand fonts (Special Gothic, JetBrains Mono)",
          all((fonts_dir / f).is_file() for f in ("SpecialGothic-Variable.ttf", "JetBrainsMono-Medium.ttf")),
          fix="restore engine/brand/assets/fonts from git")

    for mod in ("kokoro", "soundfile", "yaml", "torch", "cv2", "PIL"):
        check(f"python module {mod}", importlib.util.find_spec(mod) is not None, fix=fix_tools)
    code, _ = run("node", "-e", "require.resolve('playwright')", cwd=KIT / "engine" / "director")
    check("director packages (playwright, tsx)", code == 0, fix=fix_tools)
    browsers = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", Path.home() / ".cache/ms-playwright"))
    check("Playwright Chromium", bool(list(browsers.glob("chromium-*/chrome-linux*/chrome"))), fix=fix_tools)
    hf = Path(os.environ.get("HF_HOME", Path.home() / ".cache/huggingface")) / "hub/models--hexgrad--Kokoro-82M"
    note(hf.exists(), f"Kokoro weights {'cached' if hf.exists() else 'not cached yet; the first make voice downloads about 330 MB'}")
    if importlib.util.find_spec("torch"):
        import torch
        note(True, f"voice runs on {'GPU (' + torch.cuda.get_device_name(0) + ')' if torch.cuda.is_available() else 'CPU'}")

    if cfg:
        host = cfg["host"]
        for name, s in cfg["stack"]["servers"].items():
            if s["remote"]:
                note(True, f"{name}: {s['url']} (not checked here)")
                continue
            busy = socket.socket().connect_ex((host, s["port"])) == 0
            if cfg["stack"]["external"]:
                note(busy, f"port {s['port']} ({name}): {'answering' if busy else 'nothing there yet; start the external server'}")
            else:
                note(not busy, f"port {s['port']} ({name}): {'in use (fine if this demo is up)' if busy else 'free'}")
        lic = cfg["stack"].get("license")
        found = bool(lic) and Path(lic).is_file()
        note(found, "license: " + ("found" if found else "none; put DEMO_LICENSE=<path> in local.env, or the UI shows an unlicensed badge"))
        for src in cfg["sources"]:
            check(f"source {src['var']}", Path(src["path"]).is_dir(), src["path"], fix="make fetch")
        for p in cfg["stack"]["plugins"]:
            check(f"plugin bundle {p['bundle']}", bool(glob.glob(p["bundle"])),
                  fix="make fetch" if "release" in p else "build the plugin (make dist in its repo)")

    failed = results.count(False)
    print(f"\n{len(results) - failed}/{len(results)} checks passed")
    return failed == 0


def warm():
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", device="cpu")
    for _ in pipe("Ready.", voice="am_michael"):
        pass
    print("Kokoro weights cached")


def setup_host():
    """Linux host mode (optional, for an NVIDIA GPU): a venv and Node packages instead of the container."""
    venv = KIT / ".venv"
    if not venv.exists():
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    pip = [str(venv / "bin" / "python"), "-m", "pip", "install", "-q"]
    subprocess.run(pip + ["-r", str(KIT / "engine" / "requirements.txt")], check=True)
    for req in sorted(KIT.glob("demos/*/requirements.txt")):
        subprocess.run(pip + ["-r", str(req)], check=True)
    director = KIT / "engine" / "director"
    subprocess.run(["npm", "ci", "--silent"], cwd=director, check=True)
    subprocess.run(["npx", "playwright", "install", "chromium"], cwd=director, check=True)
    subprocess.run([str(venv / "bin" / "python"), "-I", str(KIT / "engine" / "demo.py"), "warm"], check=True)
    print("host mode ready: set DEMO_RUNNER=host to use it")
