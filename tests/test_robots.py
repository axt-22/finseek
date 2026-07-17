import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawler.robots import RobotsChecker

ROBOTS_TXT = b"""User-agent: *
Disallow: /private/
Allow: /
"""


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/robots.txt":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(ROBOTS_TXT)
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<html><body>ok</body></html>")

    def log_message(self, format, *args):
        pass  # silence test output


def _start_server():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def test_robots_allows_and_disallows_correctly():
    server, port = _start_server()
    try:
        time.sleep(0.1)
        checker = RobotsChecker(user_agent="TestBot/1.0")
        base = f"http://127.0.0.1:{port}"
        assert checker.can_fetch(f"{base}/public/page") is True
        assert checker.can_fetch(f"{base}/private/secret") is False
    finally:
        server.shutdown()


def test_robots_defaults_to_allow_when_unreachable():
    checker = RobotsChecker(user_agent="TestBot/1.0", timeout=1)
    # Port 9 is reserved/unused -> connection should fail -> default allow.
    assert checker.can_fetch("http://127.0.0.1:9/some-page") is True
