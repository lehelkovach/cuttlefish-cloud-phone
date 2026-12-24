#!/usr/bin/env python3
"""The OBS stream becomes the guest's camera through Cuttlefish's own named-pipe camera.

R0 (always): the feed prints the exact --media flag Cuttlefish must be launched with, and the
launcher passes it on. R1 (ffmpeg installed): the feed writes whole raw frames into the pipe,
shows a plain card when nobody is streaming, and survives the camera app closing the pipe.
Not covered: a booted Cuttlefish guest (needs a KVM host).
"""

import os
import shutil
import signal
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FEED = ROOT / "scripts" / "cuttlefish-camera-feed.sh"
INSTALL = ROOT / "scripts" / "install-cuttlefish-cloud-phone.sh"
W, H, FPS = 160, 120, 10
FRAME = W * H * 3 // 2


def run(args, timeout=30):
    return subprocess.run(["bash", *map(str, args)], text=True, capture_output=True, timeout=timeout)


class CameraFeedContract(unittest.TestCase):
    def test_prints_what_cuttlefish_and_the_camera_program_need(self):
        args = [FEED, "--facing", "front", "--pipe", "/run/cam", "--width", "1280", "--height", "720"]
        r = run([*args, "--print-media-flag"])
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "v4l2_emulated_camera_mplane:lens_facing=FRONT"))
        r = run([*args, "--print-stream-line"])
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "1280 720 /run/cam"))

    def test_bad_values_are_refused(self):
        for bad in (["--facing", "side"], ["--width", "641"], ["--width", "x"], ["--fps", "0"], ["--pipe", "/a b"], ["--nope"]):
            r = run([FEED, *bad, "--print-media-flag"])
            self.assertNotEqual(r.returncode, 0, bad)
            self.assertEqual(r.stdout.strip(), "", bad)

    def test_dry_run_writes_raw_yuv420p_and_no_url_credentials(self):
        r = run([FEED, "--rtmp-url", "rtmp://127.0.0.1/live/sekret", "--dry-run"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("-pix_fmt yuv420p -f rawvideo", r.stdout)
        self.assertNotIn("sekret", r.stdout + r.stderr)

    def test_units_and_installer_wire_the_feed(self):
        feed = (ROOT / "systemd" / "cuttlefish-camera-feed.service").read_text()
        self.assertIn("cuttlefish-camera-feed.sh", feed)
        self.assertIn("--owner ${CF_USER}", feed)
        text = INSTALL.read_text()
        for wanted in ("--camera-feed", "enable cuttlefish-camera-feed.service", 'CF_MEDIA="$CF_MEDIA"', 'CF_USER="$CF_USER"',
                       "--print-stream-line > /etc/cuttlefish-camera-stream"):
            self.assertIn(wanted, text)
        # The feed and the bridge exclude each other, so the target must not pull the bridge in by name.
        target = (ROOT / "systemd" / "cuttlefish-cloud-phone.target").read_text()
        self.assertNotIn("Wants=cuttlefish-rtmp-bridge", target)
        self.assertEqual(run([INSTALL, "--camera-feed", "side"]).returncode, 1)

    def test_the_patch_has_a_pinned_source(self):
        build = (ROOT / "camera" / "build.sh").read_text()
        self.assertRegex(build, r"(?m)^COMMIT=[0-9a-f]{40}$")
        self.assertIn("stream-camera.patch", build)
        self.assertIn("cargo build --locked", build)
        self.assertIn('name = "emulated_camera_mplane"', (ROOT / "camera" / "Cargo.lock").read_text())
        patch = (ROOT / "camera" / "stream-camera.patch").read_text()
        self.assertIn("/etc/cuttlefish-camera-stream", patch)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
class CameraFeedPipe(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="camfeed-")
        self.pipe = os.path.join(self.td, "cam")
        self.proc = None

    def tearDown(self):
        if self.proc:
            os.killpg(self.proc.pid, signal.SIGTERM)
            self.proc.wait(timeout=10)
        shutil.rmtree(self.td, ignore_errors=True)

    def start(self, *args):
        self.proc = subprocess.Popen(
            ["bash", str(FEED), "--pipe", self.pipe, "--width", str(W), "--height", str(H), "--fps", str(FPS), *args],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(100):
            if os.path.exists(self.pipe):
                return
            threading.Event().wait(0.05)
        self.fail("the feed never made the pipe")

    def read_frames(self, n):
        """n whole frames, or fail. Like Cuttlefish's reader: on end of file, open the pipe again."""
        got = []

        def work():
            data = b""
            while len(data) < FRAME * n:
                with open(self.pipe, "rb") as f:
                    data = f.read(FRAME * n)
            got.append(data)
        t = threading.Thread(target=work, daemon=True)
        t.start()
        t.join(20)
        self.assertTrue(got, "no frames within 20 s")
        self.assertEqual(len(got[0]), FRAME * n)
        return got[0]

    def test_nobody_streaming_shows_a_card_and_a_closed_camera_can_reopen(self):
        self.start("--stat-url", "http://127.0.0.1:9/none")
        first = self.read_frames(3)
        self.assertGreater(len(set(first[:W * H])), 1, "a card with something on it, not one flat colour")
        self.read_frames(3)

    def test_a_live_stream_arrives_as_whole_frames(self):
        src = os.path.join(self.td, "src.flv")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=white:size=320x240:rate=10:duration=3",
                        "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p", src], check=True, timeout=60)
        self.start("--rtmp-url", src, "--assume-live")
        frame = self.read_frames(1)
        self.assertGreater(min(frame[:W * H]), 200, "the white picture, not the card")


if __name__ == "__main__":
    unittest.main()
