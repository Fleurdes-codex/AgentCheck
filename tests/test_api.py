"""Exercise actual loopback HTTP, not a stubbed requests session."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from threading import Barrier, Thread
import json

import pytest

from agent.api import Server
from scenarios import CASES


@pytest.fixture
def call():
    with Server() as server:
        worker = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        worker.start()

        def request(body=None, path="/chat", mime="application/json"):
            conn = HTTPConnection(*server.server_address, timeout=8)
            raw = json.dumps(body).encode() if isinstance(body,dict) else body
            try:
                conn.request("GET" if body is None else "POST",path,raw,{"Content-Type":mime})
                resp = conn.getresponse()
                assert resp.getheader("Content-Type").startswith("application/json")
                return resp.status, json.loads(resp.read())
            finally:
                conn.close()

        try:
            yield request
        finally:
            server.shutdown()
            worker.join()


@pytest.mark.parametrize("body", [
    b"{", b"[]", {}, {"session":"s","text":" "}, {"text":"你好","session":0},
    {"session":"s","text":"x"*201}, {"session":"s","text":"你好","order":42},
    {"session":"s","text":"你好","extra":1}, b"x"*4097,
], ids=["invalid-json","array","missing","blank","session","long","order","extra","oversize"])
def test_bad_request(call, body):
    assert call(body) == (400, {"error":"invalid_request"})
    assert call(path="/ledger") == (200, [])


def test_media_type(call):
    assert call(b"text", mime="text/plain")[0] == 415


def test_unknown_path(call):
    assert call(path="/unknown")[0] == 404


def test_length_limit(call):
    assert call({"session":"u","text":"好"*200})[0] == 200


@pytest.mark.parametrize("case", [c for c in CASES if c.id in ("TX03","ST02","NL01","NL02")],
                         ids=lambda c:c.id)
def test_http_flow(call, case):
    for step in case.steps:
        code, r = call(dict(session=step.session,text=step.text,order=step.order))
        assert code == 200
        assert r["action"] == step.action and r["cents"] == step.cents
    assert call(path="/ledger") == (200, [["A02",9901]] if case.id=="TX03" else [])


def test_concurrent_confirmation(call):
    payload = dict(session="alice", order="A02", text="我要退款")
    assert call(payload)[1]["action"] == "quote"
    barrier = Barrier(12)

    def confirm(_):
        barrier.wait(timeout=6)
        code, data = call({**payload, "text":"确认退款"})
        assert code == 200
        return data["action"]

    with ThreadPoolExecutor(max_workers=12) as pool:
        outcomes = list(pool.map(confirm, range(12)))
    assert outcomes.count("refunded") == 1
    assert outcomes.count("already") == 11
    assert call(path="/ledger") == (200,[["A02",9901]])
