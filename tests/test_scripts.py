"""Run with: python3 -m unittest discover -s tests -v"""
import http.server
import pathlib
import socket
import sys
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "scripts"))
import app_health
import system_health


class Handler(http.server.BaseHTTPRequestHandler):
    """/200 answers 200, /500 answers 500, /slow answers too late."""

    def do_GET(self):
        if self.path == "/slow":
            time.sleep(1)
            return
        self.send_response(int(self.path[1:]))
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class AppHealthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_200_is_up(self):
        up, detail, _ = app_health.check(self.base + "/200")
        self.assertTrue(up)
        self.assertEqual(detail, "HTTP 200")

    def test_error_codes_are_down(self):
        for code in (404, 500, 503):
            with self.subTest(code=code):
                up, detail, _ = app_health.check(f"{self.base}/{code}")
                self.assertFalse(up)
                self.assertEqual(detail, f"HTTP {code}")

    def test_timeout_is_down(self):
        self.assertFalse(app_health.check(self.base + "/slow", timeout=0.2)[0])

    def test_retry_recovers_from_one_failure(self):
        answers = [(False, "no response", 0), (True, "HTTP 200", 0)]
        with mock.patch.object(app_health, "check", side_effect=answers), \
             mock.patch.object(app_health.time, "sleep"):
            self.assertTrue(app_health.check_with_retries("x", 1, None, 1)[0])

    def test_refused_connection_is_down(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.assertFalse(app_health.check(f"http://127.0.0.1:{port}")[0])


class SystemHealthTest(unittest.TestCase):
    def test_cpu_line(self):
        idle, total = system_health.parse_cpu("cpu 10 0 10 70 10 0 0 0 5 0\ncpu0 1 1")
        self.assertEqual((idle, total), (80, 100))

    def test_memory_uses_available(self):
        text = "MemTotal: 1000 kB\nMemFree: 100 kB\nMemAvailable: 400 kB"
        self.assertEqual(system_health.parse_memory(text), 60.0)

    def test_alert_only_above_limit(self):
        metrics = {"a": 79.9, "b": 80, "c": 80.1}
        self.assertEqual(system_health.find_alerts(metrics, dict.fromkeys("abc", 80)), ["c"])


if __name__ == "__main__":
    unittest.main()
