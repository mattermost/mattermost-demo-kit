import json
from urllib.parse import quote

import pytest

from conftest import (CHANNEL, CHINESE, ENGLISH, EPOCH, EXAMPLES, MSG_PATH, TOKEN, conn_test, post, reaction,
                      status, users)

CHINESE_CODEPOINTS = "U+8D27 U+8239 U+5468 U+56DB U+62B5 ..."


def file_headers(name: str, kind: str = "attachment") -> dict:
    return {
        "X-Crossguard-File-Key": quote("team-a/general/f01filexxxxxxxxxxxxxxxxxxx"),
        "X-Crossguard-Kind": kind,
        "X-Team-Name": "team-a",
        "X-Channel-Name": "general",
        "X-Post-Id": "p01postaaaaaaaaaaaaaaaaaaa",
        "X-File-Id": "f01filexxxxxxxxxxxxxxxxxxx",
        "X-Creator-Id": "u01aliceaaaaaaaaaaaaaaaaaa",
        "X-File-Size": "11",
        "X-Filename": quote(name),
    }


async def test_up_valid_post_forwarded_byte_identical_with_receiver_status(env):
    env.high.status = 200
    body = post(ENGLISH, 1)
    resp = await env.send("relay-up", body)
    assert resp.status == 200
    [got] = env.high.received
    assert got.path == MSG_PATH + "relay-up"
    assert got.body == body
    assert got.headers["X-Crossguard-Token"] == TOKEN
    assert got.headers["Content-Type"] == "application/xml"
    ev = env.guard.ring[-1]
    assert (ev["verdict"], ev["display"], ev["kind"], ev["status"]) == ("PASS", "post", "Post+Users", 200)
    assert (ev["channel"], ev["seq"], ev["out_seq"]) == (CHANNEL, 1, 1)


async def test_up_receiver_error_status_passed_back(env):
    env.high.status = 503
    resp = await env.send("relay-up", post(ENGLISH, 1))
    assert resp.status == 503


async def test_up_chinese_post_blocked_with_codepoints_in_message_order(env):
    resp = await env.send("relay-up", post(CHINESE, 1))
    assert resp.status == 202
    assert env.high.received == []
    ev = env.guard.ring[-1]
    assert (ev["verdict"], ev["display"], ev["rule"], ev["field"]) == ("BLOCKED", "post", "charset", "Message")
    assert ev["reason"] == f"Characters outside accredited set: {CHINESE_CODEPOINTS}"


async def test_renumbering_after_drop_and_replays(env):
    assert (await env.send("relay-up", post(ENGLISH, 1))).status == 202
    assert (await env.send("relay-up", post(CHINESE, 2))).status == 202
    third = post(ENGLISH, 3)
    assert (await env.send("relay-up", third)).status == 202
    renumbered = third.replace(b"<Sequence>3</Sequence>", b"<Sequence>2</Sequence>")
    assert len(env.high.received) == 2
    assert env.high.received[1].body == renumbered

    # A replay of an already forwarded envelope keeps its forwarded number.
    assert (await env.send("relay-up", third)).status == 202
    assert env.high.received[2].body == renumbered

    # A replayed drop stays dropped and is not counted twice.
    assert (await env.send("relay-up", post(CHINESE, 2))).status == 202
    assert len(env.high.received) == 3
    state = env.guard.seq[("relay-up", CHANNEL, EPOCH)]
    assert state.dropped == {2}
    fourth = post(ENGLISH, 4)
    await env.send("relay-up", fourth)
    assert env.high.received[3].body == fourth.replace(b"<Sequence>4</Sequence>", b"<Sequence>3</Sequence>")
    assert env.guard.ring[-1]["out_seq"] == 3


async def test_down_users_and_reactions_forwarded(env):
    for body, display in ((users(1), "other"), (reaction(2), "reaction")):
        resp = await env.send("relay-down", body)
        assert resp.status == 202
        assert env.low.received[-1].body == body
        assert env.guard.ring[-1]["verdict"] == "PASS"
        assert env.guard.ring[-1]["display"] == display
    assert len(env.low.received) == 2


async def test_down_post_held(env):
    resp = await env.send("relay-down", post(ENGLISH, 1))
    assert resp.status == 202
    assert env.low.received == []
    ev = env.guard.ring[-1]
    assert (ev["verdict"], ev["display"], ev["reason"]) == ("HELD", "post", "Not releasable: Post")


async def test_down_status_held_as_other(env):
    resp = await env.send("relay-down", status(1))
    assert resp.status == 202
    assert env.low.received == []
    assert (env.guard.ring[-1]["verdict"], env.guard.ring[-1]["display"]) == ("HELD", "other")


async def test_down_hold_renumbers_following_reaction(env):
    await env.send("relay-down", post(ENGLISH, 1))
    body = reaction(2)
    await env.send("relay-down", body)
    assert env.low.received[0].body == body.replace(b"<Sequence>2</Sequence>", b"<Sequence>1</Sequence>")


async def test_down_file_held(env):
    resp = await env.send_file("relay-down", b"hello world", file_headers("report.pdf"))
    assert resp.status == 202
    assert env.low.received == []
    ev = env.guard.ring[-1]
    assert (ev["verdict"], ev["display"]) == ("HELD", "file")


async def test_up_ascii_file_forwarded_with_headers(env):
    headers = file_headers("route-survey.pdf")
    resp = await env.send_file("relay-up", b"hello world", headers)
    assert resp.status == 202
    [got] = env.high.received
    assert got.body == b"hello world"
    for k, v in headers.items():
        assert got.headers[k] == v
    assert got.headers["X-Crossguard-Token"] == TOKEN
    assert (env.guard.ring[-1]["verdict"], env.guard.ring[-1]["display"]) == ("PASS", "file")


async def test_up_file_with_non_ascii_filename_blocked(env):
    resp = await env.send_file("relay-up", b"hello world", file_headers("résumé 货船.pdf"))
    assert resp.status == 202
    assert env.high.received == []
    ev = env.guard.ring[-1]
    assert (ev["verdict"], ev["display"], ev["rule"]) == ("BLOCKED", "file", "filename")
    assert ev["reason"] == "Filename characters outside accredited set: U+00E9 U+8D27 U+8239"


async def test_up_profile_image_counts_as_other(env):
    headers = {"X-Crossguard-File-Key": "k1", "X-Crossguard-Kind": "profile_image",
               "X-User-Id": "u01aliceaaaaaaaaaaaaaaaaaa"}
    resp = await env.send_file("relay-up", b"\x89PNG", headers)
    assert resp.status == 202
    assert env.guard.ring[-1]["display"] == "other"


@pytest.mark.parametrize("conn,side", [("relay-up", "high"), ("relay-down", "low")])
async def test_test_envelope_passes(env, conn, side):
    env.high.status = env.low.status = 200
    resp = await env.send(conn, conn_test())
    assert resp.status == 200
    assert getattr(env, side).received[0].body == conn_test()
    assert (env.guard.ring[-1]["verdict"], env.guard.ring[-1]["display"]) == ("PASS", "test")


async def test_unknown_conn_is_401(env):
    assert (await env.send("from-nowhere", post(ENGLISH, 1))).status == 401
    resp = await env.send_file("from-nowhere", b"x", file_headers("a.txt"))
    assert resp.status == 401
    assert env.high.received == env.low.received == []
    assert len(env.guard.ring) == 0


async def test_events_never_carry_text_filenames_or_token(env):
    await env.send("relay-up", post(ENGLISH, 1))
    await env.send("relay-up", post(CHINESE, 2))
    await env.send("relay-down", post(ENGLISH, 1))
    await env.send_file("relay-up", b"x", file_headers("café menu.txt"))
    await env.send_file("relay-up", b"x", file_headers("route-survey.pdf"))
    await env.send_file("relay-down", b"x", file_headers("route-survey.pdf"))
    assert len(env.guard.ring) == 6
    dumped = "\n".join(json.dumps(ev, ensure_ascii=False) + json.dumps(ev) for ev in env.guard.ring)
    for secret in (ENGLISH, "cargo ship", CHINESE, "货船", "shipping agent", "café", "menu.txt",
                   "route-survey", TOKEN):
        assert secret not in dumped


async def test_up_every_example_passes(env):
    for path in sorted(EXAMPLES.glob("*.xml")):
        await env.send("relay-up", path.read_bytes())
        assert env.guard.ring[-1]["verdict"] == "PASS", path.name


async def test_down_only_user_reaction_and_test_examples_pass(env):
    passed = set()
    for path in sorted(EXAMPLES.glob("*.xml")):
        await env.send("relay-down", path.read_bytes())
        if env.guard.ring[-1]["verdict"] == "PASS":
            passed.add(path.name)
    assert passed == {"09_reaction_add.xml", "10_reaction_remove.xml", "11_reaction_custom_emoji.xml",
                      "12_test.xml", "19_user_with_timezone_and_props.xml", "21_metadata_orphan_reaction.xml"}


async def read_sse(resp) -> tuple[str, object]:
    raw = (await resp.content.readuntil(b"\n\n")).decode()
    event, data = "message", None
    for line in raw.splitlines():
        if line.startswith("event: "):
            event = line[7:]
        elif line.startswith("data: "):
            data = json.loads(line[6:])
    return event, data


async def test_sse_snapshot_live_and_reset(env):
    await env.send("relay-up", post(ENGLISH, 1))
    await env.send("relay-up", post(CHINESE, 2))
    resp = await env.client.get("/events")
    event, data = await read_sse(resp)
    assert event == "snapshot"
    assert [e["verdict"] for e in data] == ["PASS", "BLOCKED"]

    await env.send("relay-down", reaction(1))
    event, data = await read_sse(resp)
    assert (event, data["display"], data["verdict"]) == ("message", "reaction", "PASS")

    assert (await env.client.post("/reset")).status == 204
    event, _ = await read_sse(resp)
    assert event == "reset"
    assert len(env.guard.ring) == 0
    resp.close()

    # Reset keeps sequence state, so renumbering carries on.
    third = post(ENGLISH, 3)
    await env.send("relay-up", third)
    assert env.high.received[-1].body == third.replace(b"<Sequence>3</Sequence>", b"<Sequence>2</Sequence>")

    resp = await env.client.get("/events")
    event, data = await read_sse(resp)
    assert event == "snapshot" and len(data) == 1
    resp.close()


async def test_healthz(env):
    resp = await env.client.get("/healthz")
    assert resp.status == 200
    assert (await resp.json())["status"] == "ok"
