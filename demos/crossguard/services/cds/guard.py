"""Demo guard: a stand-in cross-domain solution on the CrossGuard Direct path.

Not a real CDS. It enforces only the demo rules:
  relay-up   (low to high): envelopes and attachment filenames must validate
             against the infodas-sgwx XSD.
  relay-down (high to low): only users and reactions are released; files never.
Dropped envelopes are answered 202, because the Direct sender retries any other
4xx forever. The guard renumbers <Sequence> after a drop so the receiver's
sequencer does not hold later envelopes for its 30 s gap timeout; a real CDS
would not rewrite envelopes.

Events (stdout, GUARD_EVENTS file, GET /events) carry identifiers and code
points only, never message text, filenames or the token.
"""

import asyncio
import collections
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from urllib.parse import unquote

import aiohttp
import xmlschema
from aiohttp import web
from xmlschema.validators.facets import XsdPatternFacets

NS = "{urn:mattermost:crossguard:2}"
MSG_PREFIX = "/plugins/crossguard/api/v1/relay/messages/"
FILE_PREFIX = "/plugins/crossguard/api/v1/relay/files/"
DOWN_ALLOWED = {"ChannelId", "Users", "Reactions"}
CHARSET_PATTERN = re.compile(r"\[.*\]\{0,\d+\}", re.S)
MAX_CODEPOINTS = 5
RING_SIZE = 200
KEEPALIVE_S = 15


@dataclass
class Route:
    name: str
    upstream: str
    direction: str  # "up" or "down"


@dataclass
class SeqState:
    dropped: set = field(default_factory=set)
    mapping: dict = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def out_seq(self, orig: int) -> int:
        if orig not in self.mapping:
            self.mapping[orig] = orig - sum(1 for d in self.dropped if d < orig)
        return self.mapping[orig]


def sse(event: str | None, data) -> bytes:
    head = f"event: {event}\n" if event else ""
    return f"{head}data: {json.dumps(data, ensure_ascii=True)}\n\n".encode()


def charset_violation(err) -> str | None:
    facet = err.validator
    if not isinstance(facet, XsdPatternFacets) or not isinstance(err.obj, str):
        return None
    if not all(CHARSET_PATTERN.fullmatch(r) for r in facet.regexps):
        return None
    # A "[class]{0,N}" pattern matches a single character exactly when the class admits it.
    bad = []
    for c in err.obj:
        if c not in bad and not any(p.match(c) for p in facet.patterns):
            bad.append(c)
    if not bad:
        return None
    listed = " ".join(f"U+{ord(c):04X}" for c in bad[:MAX_CODEPOINTS])
    return listed + (" ..." if len(bad) > MAX_CODEPOINTS else "")


class Guard:
    def __init__(self, routes, schema, events_path=""):
        self.routes = {r.name: r for r in routes}
        self.schema = schema
        self.filename_type = schema.types["FileNameType"]
        self.seq: dict[tuple, SeqState] = {}
        self.events_path = events_path
        self.ring: collections.deque = collections.deque(maxlen=RING_SIZE)
        self.listeners: set[asyncio.Queue] = set()
        self.next_id = 1
        self.session: aiohttp.ClientSession | None = None

    def broadcast(self, msg: bytes | None):
        for q in list(self.listeners):
            q.put_nowait(msg)

    def emit(self, **ev):
        ev = {"id": self.next_id, "ts": round(time.time(), 3), **ev}
        self.next_id += 1
        line = json.dumps(ev, ensure_ascii=True)
        print(line, flush=True)
        if self.events_path:
            with open(self.events_path, "a") as f:
                f.write(line + "\n")
        self.ring.append(ev)
        self.broadcast(sse(None, ev))

    def inspect_up(self, body: bytes):
        err = next(self.schema.iter_errors(body.decode("utf-8", errors="replace")), None)
        if err is None:
            return None
        field_name = (err.path or "").rsplit("/", 1)[-1] or "envelope"
        listed = charset_violation(err)
        if listed:
            return "charset", f"Characters outside accredited set: {listed}", field_name
        return "schema", f"Schema violation at {field_name}", field_name

    @staticmethod
    def inspect_down(sync):
        extra = sorted({c.tag.removeprefix(NS) for c in sync} - DOWN_ALLOWED) if sync is not None else ["SyncMsg"]
        if not extra:
            return None
        return "not-releasable", f"Not releasable: {', '.join(extra)}", None

    async def forward(self, request, route, body):
        headers = {k: v for k, v in request.headers.items()
                   if k.lower().startswith("x-") or k.lower() == "content-type"}
        try:
            async with self.session.post(route.upstream + request.path, data=body, headers=headers) as resp:
                await resp.read()
                return resp.status
        except (aiohttp.ClientError, TimeoutError) as e:
            print(f"upstream {route.name} unreachable: {type(e).__name__}", file=sys.stderr, flush=True)
            return 502

    async def messages(self, request):
        route = self.routes.get(request.match_info["conn"])
        if route is None:
            return web.Response(status=401)
        d = route.direction
        body = await request.read()
        try:
            root = ET.fromstring(body)
        except ET.ParseError:
            self.emit(direction=d, verdict="BLOCKED", display="other", kind="unparseable",
                      rule="parse", reason="Not well-formed XML")
            return web.Response(status=202)

        etype = root.get("type", "")
        if etype != "sync_msg":
            status = await self.forward(request, route, body)
            self.emit(direction=d, verdict="PASS", display="test" if etype == "test" else "other",
                      kind=etype or "unknown", status=status)
            return web.Response(status=status)

        sync = root.find(f"{NS}SyncMsg")
        parts = {c.tag.removeprefix(NS) for c in sync} if sync is not None else set()
        display = "post" if "Post" in parts else "reaction" if "Reactions" in parts else "other"
        channel = sync.findtext(f"{NS}ChannelId", "") if sync is not None else ""
        finding = self.inspect_up(body) if d == "up" else self.inspect_down(sync)

        epoch, seq_text = root.findtext(f"{NS}Epoch", ""), root.findtext(f"{NS}Sequence", "")
        orig = int(seq_text) if seq_text.isdigit() else 0
        state = self.seq.setdefault((route.name, channel, epoch), SeqState())
        base = dict(direction=d, display=display, kind="+".join(sorted(parts - {"ChannelId"})),
                    channel=channel, seq=orig)
        async with state.lock:
            if finding:
                rule, reason, field_name = finding
                if orig and orig not in state.mapping:
                    state.dropped.add(orig)
                extra = {"field": field_name} if field_name else {}
                self.emit(verdict="BLOCKED" if d == "up" else "HELD", rule=rule, reason=reason, **base, **extra)
                return web.Response(status=202)
            new = state.out_seq(orig) if orig else orig
            if new != orig:
                body = body.replace(f"<Sequence>{orig}</Sequence>".encode(),
                                    f"<Sequence>{new}</Sequence>".encode(), 1)
            status = await self.forward(request, route, body)
            self.emit(verdict="PASS", out_seq=new, status=status, **base)
            return web.Response(status=status)

    async def files(self, request):
        route = self.routes.get(request.match_info["conn"])
        if route is None:
            return web.Response(status=401)
        body = await request.read()
        kind = request.headers.get("X-Crossguard-Kind", "")
        base = dict(direction=route.direction, display="file" if kind == "attachment" else "other",
                    kind=f"file:{kind}", post=request.headers.get("X-Post-Id", ""),
                    file=request.headers.get("X-File-Id", ""))
        if route.direction == "down":
            self.emit(verdict="HELD", rule="files-down", reason="Files not releasable", **base)
            return web.Response(status=202)
        if kind == "attachment":
            err = next(self.filename_type.iter_errors(unquote(request.headers.get("X-Filename", ""))), None)
            if err is not None:
                listed = charset_violation(err)
                reason = f"Filename characters outside accredited set: {listed}" if listed else "Invalid filename"
                self.emit(verdict="BLOCKED", rule="filename", reason=reason, **base)
                return web.Response(status=202)
        status = await self.forward(request, route, body)
        self.emit(verdict="PASS", size=len(body), status=status, **base)
        return web.Response(status=status)

    async def events(self, request):
        resp = web.StreamResponse(headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache"})
        await resp.prepare(request)
        q: asyncio.Queue = asyncio.Queue()
        self.listeners.add(q)
        try:
            await resp.write(sse("snapshot", list(self.ring)))
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), KEEPALIVE_S)
                except TimeoutError:
                    msg = b": keepalive\n\n"
                if msg is None:
                    break
                await resp.write(msg)
        except ConnectionResetError:
            pass
        finally:
            self.listeners.discard(q)
        return resp

    async def reset(self, _request):
        self.ring.clear()
        self.broadcast(sse("reset", {}))
        return web.Response(status=204)

    async def healthz(self, _request):
        return web.json_response({"status": "ok", "events": len(self.ring), "listeners": len(self.listeners)})

    async def on_startup(self, _app):
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=600))

    async def on_shutdown(self, _app):
        self.broadcast(None)

    async def on_cleanup(self, _app):
        await self.session.close()


def build_app(guard: Guard, static_dir: str | None = None) -> web.Application:
    app = web.Application(client_max_size=110 * 1024 * 1024)
    app.router.add_post(MSG_PREFIX + "{conn}", guard.messages)
    app.router.add_post(FILE_PREFIX + "{conn}", guard.files)
    app.router.add_get("/events", guard.events)
    app.router.add_post("/reset", guard.reset)
    app.router.add_get("/healthz", guard.healthz)
    if static_dir and os.path.isdir(static_dir):
        index = os.path.join(static_dir, "index.html")
        app.router.add_get("/", lambda _r: web.FileResponse(index, headers={"Cache-Control": "no-store"}))
        app.router.add_static("/static", static_dir)
    app.on_startup.append(guard.on_startup)
    app.on_shutdown.append(guard.on_shutdown)
    app.on_cleanup.append(guard.on_cleanup)
    return app


def main():
    routes = [
        Route("relay-up", os.environ.get("UP_UPSTREAM", "http://mattermost-b:8065"), "up"),
        Route("relay-down", os.environ.get("DOWN_UPSTREAM", "http://mattermost-a:8065"), "down"),
    ]
    schema = xmlschema.XMLSchema(os.environ.get("GUARD_XSD", "/schema/crossguard-infodas-sgwx.xsd"))
    guard = Guard(routes, schema, os.environ.get("GUARD_EVENTS", ""))
    web.run_app(build_app(guard, os.environ.get("GUARD_STATIC", "/app/panel")),
                port=int(os.environ.get("PORT", "8080")), shutdown_timeout=2,
                print=lambda *_: print("guard listening", file=sys.stderr))


if __name__ == "__main__":
    main()
