"""Simulated responses validate the evaluator, not any model's quality."""
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread
import json
import pytest

from model_eval import benchmark


@pytest.fixture
def endpoint():
    responses = []
    requests = []

    class Stub(BaseHTTPRequestHandler):
        def do_POST(self):
            assert self.path == "/v1/chat/completions"
            requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            label = responses.pop(0)
            self.send_response(503 if label is None else 200)
            self.end_headers()
            self.wfile.write(json.dumps({"choices":[{"message":{"content":label}}]}).encode())

    with HTTPServer(("127.0.0.1",0),Stub) as server:
        t=Thread(target=server.serve_forever,args=(0.02,),daemon=True)
        t.start()
        try:
            yield server.server_port, responses, requests
        finally:
            server.shutdown()
            t.join()


def test_stability_is_not_accuracy(endpoint):
    port,answers,requests=endpoint
    answers.extend(["refund","refund","track","clarify"])
    result=benchmark(port,"fixture",2,{"track":["包裹在哪里","查询进度"]})
    assert result["accuracy"]==0.25 and result["stable_rate"]==0.5
    assert len(requests)==4 and requests[0]["messages"][-1]["content"]=="包裹在哪里"


def test_error_denominator(endpoint):
    port,answers,_=endpoint
    answers.extend(["track","track — 物流",None])
    result=benchmark(port,"fixture",3,{"track":["快递"]})
    assert result["invalid"]==result["errors"]==1
    assert result["accuracy"]==1/3 and result["stable_rate"]==0


def test_unavailable(endpoint):
    port,answers,_=endpoint
    answers.extend([None,None])
    with pytest.raises(RuntimeError):
        benchmark(port,"fixture",2,{"track":["包裹"]})
