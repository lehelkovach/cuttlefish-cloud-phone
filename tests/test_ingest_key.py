#!/usr/bin/env python3
"""The stream key: who may publish, and is a stream arriving (GET /ingest, POST /ingest/key).

Offline with a fake status page; R1 (nginx-rtmp and ffmpeg installed) publishes for real to
nginx with this repository's config and a wrong, then the right key.
"""

import io
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

import ingest  # noqa: E402
import server as control_api  # noqa: E402

KEY = "k3y-for-tests-0123456789"
STAT = ('<rtmp><server><application><name>live</name><live><stream><name>cam</name><time>5000</time>'
        '%s</stream></live></application></server></rtmp>')
AUTH = {"Authorization": "Bearer t0ken"}
MODULE = "/usr/lib/nginx/modules/ngx_rtmp_module.so"


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="ingest-")
        self.addCleanup(shutil.rmtree, self.td, ignore_errors=True)
        self.keyfile = os.path.join(self.td, "key")
        self.enterContext(patch.object(ingest, "KEY_FILE", self.keyfile))
        self.enterContext(patch.object(control_api, "API_TOKEN", "t0ken"))
        self.client = control_api.app.test_client()

    def publish(self, name, addr="127.0.0.1", **headers):
        return self.client.post("/ingest/publish", data={"app": "live", "name": name, "call": "publish"},
                                environ_base={"REMOTE_ADDR": addr}, headers=headers)


class IngestKey(Base):
    def setUp(self):
        super().setUp()
        self.dropped = []
        self.enterContext(patch.object(ingest, "drop_publisher", lambda: self.dropped.append(1)))

    def set_key(self, key):
        return self.client.post("/ingest/key", json={"stream_key": key}, headers=AUTH)

    def test_before_any_key_the_documented_name_works_and_nothing_else(self):
        self.assertEqual(self.publish("cam").status_code, 200)
        self.assertEqual(self.publish("other").status_code, 403)

    def test_only_the_key_publishes_and_it_becomes_cam(self):
        self.assertEqual(self.set_key(KEY).get_json(), {"success": True})
        r = self.publish(KEY)
        self.assertEqual((r.status_code, r.headers["Location"]), (302, "cam"))
        for name in ("cam", "", KEY + "x", KEY[:-1]):
            self.assertEqual(self.publish(name).status_code, 403, name)

    def test_a_new_key_or_none_ends_the_old_one_and_drops_the_publisher(self):
        self.set_key(KEY)
        self.set_key("another-key-0123456789")
        self.assertEqual(self.publish(KEY).status_code, 403)
        self.set_key(None)
        for name in (KEY, "another-key-0123456789", "cam", ""):
            self.assertEqual(self.publish(name).status_code, 403, name)
        self.assertEqual(len(self.dropped), 3)

    def test_the_key_is_kept_as_a_hash_readable_by_the_owner_only(self):
        self.set_key(KEY)
        self.assertNotIn(KEY, Path(self.keyfile).read_text())
        self.assertEqual(os.stat(self.keyfile).st_mode & 0o777, 0o600)

    def test_bad_keys_are_refused_and_change_nothing(self):
        self.set_key(KEY)
        for bad in ("short", "has space in it 01234", "slash/0123456789abc", 7, "", "x" * 200):
            self.assertEqual(self.set_key(bad).status_code, 400, repr(bad))
        self.assertEqual(self.client.post("/ingest/key", json={}, headers=AUTH).status_code, 400)
        self.assertEqual(self.publish(KEY).status_code, 302)

    def test_the_key_is_never_logged(self):
        seen = io.StringIO()
        h = logging.StreamHandler(seen)
        logging.getLogger().addHandler(h)
        self.addCleanup(logging.getLogger().removeHandler, h)
        self.set_key(KEY)
        self.publish(KEY)
        self.publish(KEY + "wrong")
        logs = self.client.get("/logs?n=500").get_data(as_text=True)
        self.assertNotIn(KEY, seen.getvalue() + logs)

    def test_routes_need_the_token_and_the_hook_only_answers_this_machine(self):
        self.assertEqual(self.client.get("/ingest").status_code, 401)
        self.assertEqual(self.client.post("/ingest/key", json={"stream_key": KEY}).status_code, 401)
        self.assertEqual(self.publish("cam", addr="203.0.113.9").status_code, 403)


class IngestStatus(Base):
    def get(self, xml):
        with patch.object(ingest, "read_stat", lambda: xml):
            return self.client.get("/ingest", headers=AUTH)

    def test_publishing_with_a_start_time(self):
        body = self.get(STAT % "<publishing/>").get_json()
        self.assertIs(body["publishing"], True)
        self.assertRegex(body["since"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_a_stream_only_being_watched_is_not_publishing(self):
        self.assertEqual(self.get(STAT % "").get_json()["publishing"], False)

    def test_an_unreadable_status_page_is_an_error_not_a_no(self):
        self.assertEqual(self.get(None).status_code, 503)
        self.assertEqual(self.get("<broken").status_code, 503)


@unittest.skipUnless(shutil.which("nginx") and shutil.which("ffmpeg") and os.path.exists(MODULE), "nginx-rtmp not installed")
class IngestForReal(Base):
    """nginx with this repository's config (ports moved), the real API behind it, ffmpeg as OBS."""

    def setUp(self):
        super().setUp()
        from werkzeug.serving import make_server
        self.api = make_server("127.0.0.1", 0, control_api.app, threaded=True)
        threading.Thread(target=self.api.serve_forever, daemon=True).start()
        self.addCleanup(self.api.shutdown)
        conf = (ROOT / "config" / "nginx-rtmp.conf").read_text()
        for a, b in (("listen 1935", "listen 127.0.0.1:19351"), ("127.0.0.1:8081", "127.0.0.1:18081"),
                     ("127.0.0.1:8080", f"127.0.0.1:{self.api.server_port}"), ("/run/nginx.pid", f"{self.td}/pid"),
                     ("/var/log/nginx", self.td), ("worker_processes ", "daemon off;\nworker_processes ")):
            self.assertIn(a, conf)
            conf = conf.replace(a, b)
        Path(self.td, "n.conf").write_text(conf)
        self.nginx = subprocess.Popen(["nginx", "-p", self.td, "-c", f"{self.td}/n.conf"], stderr=subprocess.DEVNULL)
        self.addCleanup(self.nginx.wait, 10)
        self.addCleanup(self.nginx.terminate)
        self.enterContext(patch.object(ingest, "NGINX_URL", "http://127.0.0.1:18081"))
        time.sleep(0.7)

    def stream(self, name):
        p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-nostdin", "-re", "-f", "lavfi", "-i",
                              "testsrc2=size=160x120:rate=10", "-c:v", "libx264", "-preset", "ultrafast", "-g", "10",
                              "-f", "flv", f"rtmp://127.0.0.1:19351/live/{name}"], stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait, 10)
        self.addCleanup(p.kill)
        return p

    def publishing(self):
        return self.client.get("/ingest", headers=AUTH).get_json().get("publishing")

    def wait(self, want):
        for _ in range(60):
            if self.publishing() is want:
                return True
            time.sleep(0.1)
        return False

    def test_wrong_key_refused_right_key_accepted_and_a_change_drops_it(self):
        self.client.post("/ingest/key", json={"stream_key": KEY}, headers=AUTH)
        wrong = self.stream("cam")
        self.assertNotEqual(wrong.wait(10), 0)
        self.assertIs(self.publishing(), False)
        right = self.stream(KEY)
        self.assertTrue(self.wait(True), "the right key publishes")
        stat = urllib.request.urlopen("http://127.0.0.1:18081/stat", timeout=5).read().decode()
        self.assertIn("<name>cam</name>", stat.replace("\n", ""))
        self.client.post("/ingest/key", json={"stream_key": None}, headers=AUTH)
        right.wait(10)
        self.assertTrue(self.wait(False), "taking the key away ends the stream")
        for f in ("access.log", "error.log"):
            if Path(self.td, f).exists():
                self.assertNotIn(KEY, Path(self.td, f).read_text(), f)

    def test_whoever_asks_finds_the_stream_every_time(self):
        """nginx-rtmp keeps a stream inside the worker it arrived at: with several, a viewer or a status
        request that lands on another one finds nothing (seen on a real 8-CPU host, 2026-12-24)."""
        self.client.post("/ingest/key", json={"stream_key": KEY}, headers=AUTH)
        for turn in range(2):
            obs = self.stream(KEY)
            self.assertTrue(self.wait(True), f"publishes, turn {turn}")
            self.assertEqual({self.publishing() for _ in range(20)}, {True})
            views = [subprocess.Popen(["ffmpeg", "-loglevel", "error", "-nostdin", "-rw_timeout", "4000000", "-i",
                                       "rtmp://127.0.0.1:19351/live/cam", "-frames:v", "1", "-f", "null", "-"],
                                      stderr=subprocess.DEVNULL) for _ in range(6)]
            self.assertEqual([v.wait(20) for v in views], [0] * 6)
            obs.kill()
            self.assertTrue(self.wait(False), f"ends, turn {turn}")


if __name__ == "__main__":
    unittest.main()
