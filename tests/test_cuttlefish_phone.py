"""scripts/cuttlefish-phone.sh and setup-cuttlefish-host.sh against stand-ins for cvd, adb and pgrep."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHONE = ROOT / "scripts" / "cuttlefish-phone.sh"
HOST = ROOT / "scripts" / "setup-cuttlefish-host.sh"

CVD = r'''#!/bin/bash
echo "cvd $*" >> "$T/calls"
case "$1" in
  fleet) if [ -e "$T/phone" ]; then echo '{"groups":[{"instances":[{"status":"x"}]}]}'; else echo '{"groups":[]}'; fi ;;
  create) [ -e "$T/create-fails" ] && exit 1; touch "$T/phone" "$T/up" ;;
  start) if [ -s "$T/start-fails" ]; then sed -i 1d "$T/start-fails"; exit 1; fi; touch "$T/up" ;;
  stop) rm -f "$T/up" ;;
  reset) rm -f "$T/up" "$T/phone" ;;
esac
'''
ADB = r'''#!/bin/bash
echo "adb $*" >> "$T/calls"
[ "$1" = connect ] && exit 0
shift 3
[ -e "$T/up" ] || exit 1
case "$*" in
  "getprop sys.boot_completed") echo 1 ;;
  "pm list packages com.android.camera2") echo package:com.android.camera2 ;;
  "wm dismiss-keyguard") echo x >> "$T/dismissed"; [ "$(wc -l < "$T/dismissed")" -ge 3 ] && touch "$T/open" ;;
  "dumpsys window policy") [ -e "$T/open" ] && echo "    showing=false" || echo "    showing=true" ;;
  *uiautomator*) echo '<node text="NEXT" class="b" bounds="[300,1150][420,1230]" />' ;;
esac
'''


class Phone(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(prefix="cfphone-")
        self.addCleanup(self.td.cleanup)
        self.t = Path(self.td.name)
        for name, text in {"cvd": CVD, "adb": ADB, "sleep": '#!/bin/bash\necho "sleep $*" >> "$T/calls"\n', "pgrep": "#!/bin/bash\nexit 1\n"}.items():
            (self.t / name).write_text(text)
            (self.t / name).chmod(0o755)

    def run_phone(self, *args, **env):
        user = subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()
        return subprocess.run(["bash", str(PHONE), *args], text=True, capture_output=True, timeout=30, env={
            "PATH": f"{self.t}:{os.environ['PATH']}", "HOME": str(self.t), "T": str(self.t), "CF_USER": user,
            "CF_DIR": "/img", "CF_CPUS": "6", "CF_BOOT_SECONDS": "1", **env})

    def calls(self):
        f = self.t / "calls"
        return f.read_text().splitlines() if f.exists() else []

    def test_first_start_makes_the_phone_with_its_camera(self):
        r = self.run_phone("start", CF_MEDIA="v4l2_emulated_camera_mplane:lens_facing=BACK")
        self.assertEqual(r.returncode, 0, r.stderr)
        create = [c for c in self.calls() if c.startswith("cvd create")]
        self.assertEqual(create, ["cvd create --product_path=/img --host_path=/img --cpus=6 --memory_mb=8192 "
                                  "--gpu_mode=guest_swiftshader --report_anonymous_usage_stats=n "
                                  "--media=v4l2_emulated_camera_mplane:lens_facing=BACK"])
        # The camera app's first question is answered in the middle of its button, once.
        self.assertEqual(sum("input tap 360 1190" in c for c in self.calls()), 1)

    def test_a_stopped_phone_is_started_and_never_made_anew(self):
        (self.t / "phone").touch()
        self.assertEqual(self.run_phone("start", CF_MEDIA="v4l2_emulated_camera_mplane:lens_facing=BACK").returncode, 0)
        # A bare `cvd start` uses Cuttlefish's defaults: the phone came back without its camera.
        self.assertIn("cvd start --cpus=6 --memory_mb=8192 --gpu_mode=guest_swiftshader --report_anonymous_usage_stats=n "
                      "--media=v4l2_emulated_camera_mplane:lens_facing=BACK", self.calls())
        self.assertFalse([c for c in self.calls() if "create" in c or "reset" in c or "input tap" in c])

    def test_every_start_ends_past_the_lock_screen(self):
        """After a stop and a start the phone sat on its lock screen, and the camera opened behind it."""
        for made_before in (False, True):
            with self.subTest(made_before=made_before):
                for f in ("calls", "dismissed", "open", "up"):
                    (self.t / f).unlink(missing_ok=True)
                self.assertEqual(self.run_phone("start").returncode, 0)
                self.assertTrue((self.t / "open").exists(), "it asks again until the lock screen is gone")
                self.assertEqual(any("locksettings set-disabled true" in c for c in self.calls()), True)

    def test_a_phone_listed_as_running_after_a_power_cut_is_stopped_then_started(self):
        (self.t / "phone").touch()
        (self.t / "start-fails").write_text("once\n")
        self.assertEqual(self.run_phone("start").returncode, 0)
        self.assertEqual([c.split(" --")[0] for c in self.calls() if c.startswith(("cvd start", "cvd stop"))],
                         ["cvd start", "cvd stop", "cvd start"])

    def test_a_phone_that_does_not_start_keeps_its_data(self):
        (self.t / "phone").touch()
        (self.t / "start-fails").write_text("1\n2\n3\n")
        r = self.run_phone("start")
        self.assertEqual(r.returncode, 1)
        self.assertIn("data is kept", r.stderr)
        self.assertTrue((self.t / "phone").exists())
        self.assertFalse([c for c in self.calls() if "reset" in c or "create" in c])

    def test_stop_writes_to_disk_first_and_status_says_where_it_is(self):
        self.assertEqual(self.run_phone("status").stdout.strip(), "none")
        self.run_phone("start")
        self.assertEqual(self.run_phone("status").stdout.strip(), "up")
        (self.t / "calls").unlink()
        self.assertEqual(self.run_phone("stop").returncode, 0)
        calls = self.calls()
        self.assertLess(next(i for i, c in enumerate(calls) if c.endswith("shell sync")), calls.index("cvd stop"))
        self.assertEqual(self.run_phone("status").stdout.strip(), "stopped")
        self.assertEqual(self.run_phone("stop").returncode, 0)

    def test_stop_gives_android_time_to_write_first(self):
        """A setting changed in the second before a stop was gone after the next start."""
        (self.t / "phone").touch()
        (self.t / "up").touch()
        self.assertEqual(self.run_phone("stop").returncode, 0)
        c = self.calls()
        pause = next((i for i, x in enumerate(c) if x.startswith("sleep ") and int(x.split()[1]) >= 10), None)
        self.assertIsNotNone(pause)
        self.assertLess(pause, next(i for i, x in enumerate(c) if x.endswith(" sync")))
        self.assertLess(next(i for i, x in enumerate(c) if x.endswith(" sync")), c.index("cvd stop"))

    def test_failures_are_failures(self):
        (self.t / "create-fails").touch()
        self.assertEqual(self.run_phone("start").returncode, 1)
        self.assertEqual(self.run_phone().returncode, 2)
        self.assertEqual(self.run_phone("print", CF_CPUS="six").returncode, 1)


class Firewall(unittest.TestCase):
    def test_the_phone_reaches_the_internet_but_no_private_network(self):
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td) / "ipt"
            fake.write_text('#!/bin/bash\n[ "$1" = -I ] && echo "${*:2}" >> "%s/rules"; exit 0\n' % td)
            fake.chmod(0o755)
            r = subprocess.run(["bash", str(ROOT / "scripts" / "cuttlefish-firewall.sh")], text=True, capture_output=True,
                               env={"PATH": os.environ["PATH"], "IPTABLES": str(fake), "CF_API_FROM": "10.0.1.0/24"})
            self.assertEqual(r.returncode, 0, r.stderr)
            rules = (Path(td) / "rules").read_text().splitlines()[::-1]  # as the kernel reads them
        accept = rules.index("FORWARD -i cvd-+ -j ACCEPT")
        for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16"):
            self.assertLess(rules.index(f"FORWARD -i cvd-+ -d {net} -j REJECT"), accept)
        self.assertIn("INPUT -p tcp --dport 1935 -j ACCEPT", rules)
        self.assertEqual([r for r in rules if "8080" in r], ["INPUT -p tcp --dport 8080 -s 10.0.1.0/24 -j ACCEPT"])


class HostSetup(unittest.TestCase):
    def test_print_and_bad_values(self):
        r = subprocess.run(["bash", str(HOST), "--print", "--user", "bob"], text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("dir: /home/bob/cf", r.stdout)
        self.assertRegex(r.stdout, r"build: aosp-android-latest-release/aosp_cf_(x86_64|arm64)_only_phone-userdebug")
        for bad in (["--user", "root"], ["--user", "a b"], ["--dir", "rel"], ["--build", "x;y"], ["--nope"]):
            self.assertNotEqual(subprocess.run(["bash", str(HOST), "--print", *bad], capture_output=True).returncode, 0, bad)

    def test_an_image_carries_no_phone_no_key_and_no_token(self):
        steps = (ROOT / "scripts" / "prepare-golden-image.sh").read_text().split("Stopping Cuttlefish services", 1)[1]
        for gone in ("cuttlefish-phone.sh erase", "rm -f /etc/cloud-phone/ingest-key", "rm -f /etc/cloud-phone/control-api.env"):
            self.assertIn(gone, steps)

    def test_what_a_host_needs_is_there(self):
        text = HOST.read_text()
        for wanted in ("userns,", "/etc/tmpfiles.d/", "dpkg-divert", "signed-by="):
            self.assertIn(wanted, text)


if __name__ == "__main__":
    unittest.main()
