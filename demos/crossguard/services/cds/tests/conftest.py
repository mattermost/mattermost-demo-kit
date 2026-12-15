import os
import sys
from pathlib import Path
from types import SimpleNamespace
from xml.sax.saxutils import escape

import pytest
import xmlschema
from aiohttp import web

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from guard import Guard, Route, build_app  # noqa: E402

REPO = Path(os.environ.get("CROSSGUARD_REPO") or Path(__file__).resolve().parents[5].parent / "mattermost-plugin-crossguard")
PROFILE = REPO / "schema/profiles/infodas-sgwx"
EXAMPLES = PROFILE / "examples"
TOKEN = "demo-token-0123456789abcdefghijklmnopqrstuv"
MSG_PATH = "/plugins/crossguard/api/v1/relay/messages/"
FILE_PATH = "/plugins/crossguard/api/v1/relay/files/"
ENGLISH = "Translation: cargo ship arrives at Pier 3 on Thursday with drinking water and generators."
CHINESE = "Forwarding from the donor's shipping agent: 货船周四抵达三号码头，载有饮用水和发电机。"
EXAMPLE_MSG = "Morning team. Standup at 9:30 in the usual room, see you there."
CHANNEL = "ch0aaaaaaaaaaaaaaaaaaaaaaa"
EPOCH = "epoch01aaaaaaaaaaaaaaaaaaa"


def example(name: str) -> str:
    return (EXAMPLES / name).read_text(encoding="utf-8")


def with_seq(xml: str, seq: int) -> str:
    start, end = xml.index("<Sequence>"), xml.index("</Sequence>")
    return xml[:start] + f"<Sequence>{seq}</Sequence>" + xml[end + len("</Sequence>"):]


def post(message: str, seq: int) -> bytes:
    xml = example("01_post_simple.xml").replace(EXAMPLE_MSG, escape(message))
    return with_seq(xml, seq).encode()


def reaction(seq: int) -> bytes:
    return with_seq(example("09_reaction_add.xml"), seq).encode()


def users(seq: int) -> bytes:
    return with_seq(example("19_user_with_timezone_and_props.xml"), seq).encode()


def status(seq: int) -> bytes:
    return with_seq(example("15_status_dnd.xml"), seq).encode()


def conn_test() -> bytes:
    return example("12_test.xml").encode()


class Upstream:
    def __init__(self):
        self.received = []
        self.status = 202

    async def handle(self, request):
        self.received.append(SimpleNamespace(path=request.path, headers=dict(request.headers),
                                             body=await request.read()))
        return web.Response(status=self.status)

    def app(self):
        app = web.Application(client_max_size=10 * 1024 * 1024)
        app.router.add_post("/{tail:.*}", self.handle)
        return app


@pytest.fixture(scope="session")
def schema():
    return xmlschema.XMLSchema(str(PROFILE / "crossguard-infodas-sgwx.xsd"))


@pytest.fixture
async def env(aiohttp_server, aiohttp_client, schema):
    high, low = Upstream(), Upstream()
    high_srv, low_srv = await aiohttp_server(high.app()), await aiohttp_server(low.app())
    guard = Guard([
        Route("relay-up", str(high_srv.make_url("")).rstrip("/"), "up"),
        Route("relay-down", str(low_srv.make_url("")).rstrip("/"), "down"),
    ], schema)
    client = await aiohttp_client(build_app(guard))

    async def send(conn: str, body: bytes, headers=None):
        h = {"X-Crossguard-Token": TOKEN, "Content-Type": "application/xml", **(headers or {})}
        return await client.post(MSG_PATH + conn, data=body, headers=h)

    async def send_file(conn: str, body: bytes, headers: dict):
        h = {"X-Crossguard-Token": TOKEN, "Content-Type": "application/octet-stream", **headers}
        return await client.post(FILE_PATH + conn, data=body, headers=h)

    return SimpleNamespace(guard=guard, client=client, high=high, low=low, send=send, send_file=send_file)
