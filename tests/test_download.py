import http.server
import os
import tempfile
import threading
import unittest

from steamos_deck_flasher.download import DownloadCancelled, DownloadError, download
from steamos_deck_flasher.urlpolicy import UrlNotAllowed, UrlPolicy

DATA = bytes(range(256)) * 2000  # 512000 bytes


class Handler(http.server.BaseHTTPRequestHandler):
    ignore_range = False
    truncate_once = False
    hits = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        Handler.hits.append((self.path, self.headers.get("Range")))
        if self.path == "/redir":
            self.send_response(302)
            self.send_header("Location", "/file")
            self.end_headers()
            return
        if self.path == "/evil":
            self.send_response(302)
            self.send_header("Location", "http://evil.example/x")
            self.end_headers()
            return
        rng = self.headers.get("Range")
        start = 0
        if rng and not Handler.ignore_range:
            start = int(rng.split("=")[1].split("-")[0])
            if start >= len(DATA):
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % len(DATA))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, len(DATA) - 1, len(DATA)))
        else:
            self.send_response(200)
        body = DATA[start:]
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if Handler.truncate_once and not rng:
            Handler.truncate_once = False
            self.wfile.write(body[:100000])
            return
        self.wfile.write(body)


class DownloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.t.start()
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_address[1]
        cls.policy = UrlPolicy.for_tests_only("127.0.0.1")

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        Handler.ignore_range = False
        Handler.truncate_once = False
        Handler.hits = []
        self.tmp = tempfile.TemporaryDirectory()
        self.dest = os.path.join(self.tmp.name, "img.bz2")

    def tearDown(self):
        self.tmp.cleanup()

    def read(self, p):
        with open(p, "rb") as f:
            return f.read()

    def test_plain_download_and_progress(self):
        events = []
        download(self.base + "/file", self.dest, policy=self.policy, progress=events.append)
        self.assertEqual(self.read(self.dest), DATA)
        self.assertFalse(os.path.exists(self.dest + ".part"))
        self.assertEqual(events[-1].done, len(DATA))
        self.assertEqual(events[-1].total, len(DATA))
        self.assertTrue(all(e.speed >= 0 for e in events))
        self.assertEqual(events[-1].eta, 0)

    def test_follows_safe_redirect(self):
        download(self.base + "/redir", self.dest, policy=self.policy)
        self.assertEqual(self.read(self.dest), DATA)

    def test_redirect_to_other_host_refused(self):
        with self.assertRaises(UrlNotAllowed):
            download(self.base + "/evil", self.dest, policy=self.policy)
        self.assertFalse(os.path.exists(self.dest))

    def test_official_policy_refuses_local_url(self):
        with self.assertRaises(UrlNotAllowed):
            download(self.base + "/file", self.dest)
        self.assertEqual(Handler.hits, [])

    def test_resume_uses_range(self):
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA[:1000])
        download(self.base + "/file", self.dest, policy=self.policy)
        self.assertEqual(self.read(self.dest), DATA)
        self.assertEqual(Handler.hits[0][1], "bytes=1000-")

    def test_server_ignores_range_restarts(self):
        Handler.ignore_range = True
        with open(self.dest + ".part", "wb") as f:
            f.write(b"garbage")
        download(self.base + "/file", self.dest, policy=self.policy)
        self.assertEqual(self.read(self.dest), DATA)

    def test_complete_part_416(self):
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA)
        download(self.base + "/file", self.dest, policy=self.policy)
        self.assertEqual(self.read(self.dest), DATA)

    def test_oversized_part_restarts(self):
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA + b"extra")
        download(self.base + "/file", self.dest, policy=self.policy)
        self.assertEqual(self.read(self.dest), DATA)

    def test_cancel_keeps_part_then_resumes(self):
        n = []

        def cancel():
            n.append(1)
            return len(n) > 2
        with self.assertRaises(DownloadCancelled):
            download(self.base + "/file", self.dest, policy=self.policy, cancel=cancel)
        self.assertFalse(os.path.exists(self.dest))
        self.assertTrue(os.path.getsize(self.dest + ".part") > 0)
        download(self.base + "/file", self.dest, policy=self.policy)
        self.assertEqual(self.read(self.dest), DATA)

    def test_truncated_transfer_detected(self):
        Handler.truncate_once = True
        with self.assertRaises(DownloadError):
            download(self.base + "/file", self.dest, policy=self.policy)
        self.assertFalse(os.path.exists(self.dest))
        download(self.base + "/file", self.dest, policy=self.policy)
        self.assertEqual(self.read(self.dest), DATA)

    def test_http_error(self):
        with self.assertRaises(DownloadError):
            self._404()

    def _404(self):
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
        s = http.server.HTTPServer(("127.0.0.1", 0), H)
        t = threading.Thread(target=s.serve_forever, daemon=True)
        t.start()
        try:
            download("http://127.0.0.1:%d/x" % s.server_address[1], self.dest, policy=self.policy)
        finally:
            s.shutdown()
            s.server_close()

    def test_connection_refused(self):
        with self.assertRaises(DownloadError):
            download("http://127.0.0.1:1/x", self.dest, policy=self.policy, timeout=2)


if __name__ == "__main__":
    unittest.main()
