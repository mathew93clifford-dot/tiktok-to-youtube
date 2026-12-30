"""Offline tests: a local web server plays TikTok, and a fake object plays YouTube."""
import http.server
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import httplib2
from googleapiclient.errors import HttpError

import tiktok_to_youtube as t


class FakeTikTok(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        kind = {"/photo": "image/jpeg", "/expired": "text/html"}.get(self.path, "video/mp4")
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", "5000")
        self.end_headers()
        self.wfile.write(b"x" * 5000)


class FakeYouTube:
    def __init__(self):
        self.sent, self.error = [], None

    def videos(self):
        return self

    def insert(self, **kwargs):
        self.body = kwargs["body"]
        return self

    def next_chunk(self, num_retries):
        if self.error:
            raise self.error
        self.sent.append(self.body)
        return None, {"id": f"id{len(self.sent)}"}


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.yt = FakeYouTube()
        for name, value in dict(VIDEOS=self.dir / "videos", EXPORT=self.dir / "export.json",
                                CAPTIONS=self.dir / "captions.json", STATE=self.dir / "posted.json",
                                youtube=lambda: self.yt).items():
            p = mock.patch.object(t, name, value)
            p.start()
            self.addCleanup(p.stop)

    def add_videos(self, count):
        t.VIDEOS.mkdir()
        for i in range(count):
            (t.VIDEOS / f"Whip {i}.mp4").write_bytes(b"x")

    def test_get_keeps_only_your_public_videos(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeTikTok)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"

        def post(day, path="/v", who="Public"):
            return {"Date": f"2026-01-0{day} 10:00:00", "Link": url + path, "Likes": "3",
                    "WhoCanView": who, "Title": f"Whip {day} #emoto"}

        t.EXPORT.write_text(json.dumps({
            "Post": {"Posts": {"VideoList": [post(1), post(1), post(2), post(3, "/photo"),
                                             post(4, "/expired"), post(5, who="Friends")]}},
            "Watch": {"VideoList": [{"Date": "x", "Link": url + "/someone-else"}]}}))
        with mock.patch.dict("os.environ", {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}):
            t.get()
        self.assertEqual(len(list(t.VIDEOS.iterdir())), 3)

    def test_private_test_is_never_scheduled(self):
        self.add_videos(2)
        t.run(test=True)
        self.assertEqual(len(self.yt.sent), 1)
        self.assertEqual(self.yt.sent[0]["status"]["privacyStatus"], "private")
        self.assertNotIn("publishAt", self.yt.sent[0]["status"])

    def test_no_double_posts_and_no_shared_times(self):
        self.add_videos(8)
        with mock.patch.object(t, "MAX_UPLOADS_PER_RUN", 3):
            for _ in range(4):
                t.run()
        self.assertEqual(len({b["snippet"]["title"] for b in self.yt.sent}), 8)
        self.assertEqual(len(self.yt.sent), 8)
        self.assertEqual(len({b["status"]["publishAt"] for b in self.yt.sent}), 8)

    def test_daily_limit_keeps_video_waiting(self):
        self.add_videos(1)
        self.yt.error = HttpError(httplib2.Response({"status": 400}), b"uploadLimitExceeded")
        t.run()
        self.assertEqual(t.load(t.STATE), {})

    def test_lost_connection_is_not_retried_blindly(self):
        self.add_videos(1)
        self.yt.error = ConnectionResetError()
        t.run()
        self.yt.error = None
        t.run()
        self.assertEqual(self.yt.sent, [])

    def test_titles_are_accepted_by_youtube(self):
        title, _ = t.title_and_description(Path("a.mp4"), {"a.mp4": "Big <whip> #emoto " + "word " * 60})
        self.assertLessEqual(len(title), 100)
        self.assertNotRegex(title, "[<>#]")


if __name__ == "__main__":
    unittest.main()
