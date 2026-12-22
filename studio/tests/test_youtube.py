"""YouTube upload tests: python3 -m unittest discover studio/tests

Device sign-in, token refresh, a chunked upload that resumes after a dropped
connection, and the guards: private by default, no double uploads, dry run."""
import json
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HERE)]
import youtube  # noqa: E402


class FakeHttp:
    def __init__(self, replies):
        self.replies = list(replies)   # (status, headers, body) or an Exception
        self.calls = []

    def request(self, method, url, headers=None, data=None, timeout=60):
        self.calls.append((method, url, headers or {}, data))
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        status, headers, body = r
        return status, headers, body if isinstance(body, bytes) else json.dumps(body).encode()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        (self.home / "client.json").write_text(json.dumps(
            {"installed": {"client_id": "cid", "client_secret": "sec"}}))
        self.now = 1000.0
        self.said = []

    def tearDown(self):
        self.tmp.cleanup()

    def yt(self, replies):
        self.http = FakeHttp(replies)
        return youtube.YouTube(self.home, self.http, clock=lambda: self.now,
                               sleep=lambda s: None, out=self.said.append)

    def signed_in(self):
        (self.home / "token.json").write_text(json.dumps(
            {"access_token": "at", "refresh_token": "rt", "expires_at": self.now + 999}))


class SignIn(Base):
    def test_device_flow_waits_then_keeps_the_token(self):
        yt = self.yt([
            (200, {}, {"device_code": "dc", "user_code": "ABCD-EFGH",
                       "verification_url": "https://www.google.com/device", "interval": 5,
                       "expires_in": 1800}),
            (428, {}, {"error": "authorization_pending"}),
            (200, {}, {"access_token": "at", "refresh_token": "rt", "expires_in": 3600}),
        ])
        yt.login()
        self.assertIn("ABCD-EFGH", self.said[0])
        sent = urllib.parse.parse_qs(self.http.calls[0][3].decode())
        self.assertEqual(sent["scope"], [youtube.SCOPE])
        tok = json.loads((self.home / "token.json").read_text())
        self.assertEqual(tok["refresh_token"], "rt")
        self.assertEqual((self.home / "token.json").stat().st_mode & 0o777, 0o600)

    def test_refused_sign_in_stops(self):
        yt = self.yt([(200, {}, {"device_code": "dc", "user_code": "X", "interval": 1,
                                 "verification_url": "u", "expires_in": 60}),
                      (403, {}, {"error": "access_denied"})])
        with self.assertRaises(SystemExit) as e:
            yt.login()
        self.assertIn("access_denied", str(e.exception))

    def test_expired_access_token_is_refreshed(self):
        (self.home / "token.json").write_text(json.dumps(
            {"access_token": "old", "refresh_token": "rt", "expires_at": 0}))
        yt = self.yt([(200, {}, {"access_token": "new", "expires_in": 3600})])
        self.assertEqual(yt.access_token(), "new")
        self.assertEqual(json.loads((self.home / "token.json").read_text())["refresh_token"], "rt")


class Upload(Base):
    def setUp(self):
        super().setUp()
        self.signed_in()
        self.video = self.home / "short.mp4"
        self.video.write_bytes(b"x" * 25)
        youtube.CHUNK = 10

    def test_chunks_resume_after_a_dropped_connection(self):
        yt = self.yt([
            (200, {"location": "https://up/session"}, b""),
            (308, {"range": "bytes=0-9"}, b""),
            OSError("connection reset"),
            (308, {"range": "bytes=0-19"}, b""),        # status check after the failure
            (200, {}, {"id": "VID123"}),
        ])
        row = yt.upload(self.video, "Pine needles", "desc", ["garden"])
        self.assertEqual(row["id"], "VID123")
        start = self.http.calls[0]
        meta = json.loads(start[3])
        self.assertEqual(meta["status"], {"privacyStatus": "private", "selfDeclaredMadeForKids": False})
        self.assertEqual(start[2]["X-Upload-Content-Length"], "25")
        self.assertEqual(self.http.calls[-1][2]["Content-Range"], "bytes 20-24/25")
        self.assertTrue(any("studio.youtube.com/video/VID123" in s for s in self.said))

        # The same file again is skipped, unless asked.
        self.yt([]).upload(self.video, "Pine needles")
        self.assertIn("Already uploaded", self.said[-1])

    def test_never_public_and_dry_run_sends_nothing(self):
        with self.assertRaises(SystemExit):
            self.yt([]).upload(self.video, "T", privacy="public")
        yt = self.yt([])
        yt.upload(self.video, "T", dry_run=True)
        self.assertFalse(self.http.calls)
        self.assertIn('"privacyStatus": "private"', self.said[-1])

    def test_title_rules(self):
        for bad in ("", "x" * 101, "a <b>"):
            with self.assertRaises(SystemExit):
                self.yt([]).upload(self.video, bad)


if __name__ == "__main__":
    unittest.main()
