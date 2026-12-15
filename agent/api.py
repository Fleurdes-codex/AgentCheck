"""Run with python -m agent.api. Only loopback and synthetic data."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .service import Shop


class Handler(BaseHTTPRequestHandler):
    def send(self, status, data):
        content = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path == "/ledger":
            self.send(200, self.server.shop.ledger())
        else:
            self.send(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/chat":
            return self.send(404, {"error": "not_found"})
        if self.headers.get_content_type() != "application/json":
            return self.send(415, {"error": "expected_json"})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 4096:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or set(data) - {"session", "text", "order"}:
                raise ValueError
            result = self.server.shop.turn(data.get("session"), data.get("text"), data.get("order", ""))
        except ValueError:
            return self.send(400, {"error": "invalid_request"})
        self.send(200, result)


class Server(ThreadingHTTPServer):
    request_queue_size = 32

    def __init__(self, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.shop = Shop()

    def server_close(self):
        super().server_close()
        self.shop.close()


if __name__ == "__main__":
    with Server(8765) as server:
        print("AgentCheck   http://127.0.0.1:8765/chat   Ctrl+C to stop")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
