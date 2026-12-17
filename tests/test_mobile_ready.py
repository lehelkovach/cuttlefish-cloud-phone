#!/usr/bin/env python3
"""Go-live readiness for a Cuttlefish host (from redroid-cloud-phone MOBILE-READY1).

Offline. Pins down: the Control API token is generated on the box into a 0600
env file, never printed, kept on re-install and migrated rather than rotated;
the Cuttlefish installer sets it; the Control API unit reads its config file;
the Control API refuses to listen beyond loopback without a token.
"""

import http.server
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))


TOKEN_RE = re.compile(r"^API_TOKEN=([0-9a-f]{64})$", re.M)


def run(cmd, env=None, timeout=30):
    merged = os.environ.copy()
    merged.pop("API_TOKEN", None)
    if env:
        merged.update(env)
    return subprocess.run(cmd, text=True, capture_output=True, env=merged, timeout=timeout)


def ensure(env_file, *extra):
    return run(["bash", str(ROOT / "scripts" / "ensure-api-token.sh"), "--env-file", str(env_file), *extra])


class EnsureApiTokenTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.env = Path(self.dir.name) / "etc" / "control-api.env"

    def test_generates_a_token_0600_and_never_prints_it(self):
        r = ensure(self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.env.read_text()
        m = TOKEN_RE.search(text)
        self.assertIsNotNone(m, "a 64-hex API_TOKEN line")
        self.assertEqual(stat.S_IMODE(self.env.stat().st_mode), 0o600)
        self.assertNotIn(m.group(1), r.stdout + r.stderr)
        self.assertIn("generated", r.stdout)

    def test_keeps_an_existing_token_and_other_lines(self):
        self.env.parent.mkdir(parents=True)
        self.env.write_text("API_HOST=10.0.0.9\nAPI_TOKEN=keepme-0123456789\n")
        os.chmod(self.env, 0o644)
        r = ensure(self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.env.read_text()
        self.assertIn("API_TOKEN=keepme-0123456789", text)
        self.assertIn("API_HOST=10.0.0.9", text)
        self.assertEqual(stat.S_IMODE(self.env.stat().st_mode), 0o600, "a loose mode is tightened")
        self.assertIn("kept", r.stdout)
        self.assertNotIn("keepme", r.stdout + r.stderr)

    def test_an_empty_assignment_is_replaced(self):
        self.env.parent.mkdir(parents=True)
        self.env.write_text("API_TOKEN=\nLOG_LEVEL=INFO\n")
        r = ensure(self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.env.read_text()
        self.assertEqual(len(re.findall(r"^API_TOKEN=", text, re.M)), 1)
        self.assertIsNotNone(TOKEN_RE.search(text))
        self.assertIn("LOG_LEVEL=INFO", text)

    def test_idempotent(self):
        ensure(self.env)
        first = self.env.read_text()
        ensure(self.env)
        self.assertEqual(self.env.read_text(), first)

    def test_migrates_the_live_token_instead_of_rotating_it(self):
        old = Path(self.dir.name) / "default"
        old.write_text('REDROID_NAME="redroid"\nAPI_TOKEN="live-token-abc"\n')
        r = ensure(self.env, "--migrate-from", str(old))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("API_TOKEN=live-token-abc", self.env.read_text())
        self.assertIn("migrated", r.stdout)
        self.assertNotIn("live-token-abc", r.stdout + r.stderr)

    def test_other_variable_name(self):
        r = ensure(self.env, "--var", "ORCH_API_TOKEN")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(self.env.read_text(), r"(?m)^ORCH_API_TOKEN=[0-9a-f]{64}$")

    def test_dry_run_writes_nothing(self):
        r = ensure(self.env, "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.env.exists())


class InstallerContractTests(unittest.TestCase):
    def test_cuttlefish_installer_sets_the_token_too(self):
        text = (ROOT / "scripts" / "install-cuttlefish-cloud-phone.sh").read_text()
        self.assertIn("ensure-api-token.sh", text)
        unit = (ROOT / "systemd" / "control-api.service").read_text()
        self.assertIn("EnvironmentFile=-/etc/cloud-phone/control-api.env", unit)


class SystemdKnownIssueTests(unittest.TestCase):
    def unit(self, name):
        return (ROOT / "systemd" / name).read_text()

    def test_cuttlefish_unit_uses_config_file(self):
        self.assertNotIn("CLOUD_PHONE_CONFIG", self.unit("control-api.service"))


class ControlApiStartupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server as api  # api/server.py
        cls.api = api

    def test_no_token_beyond_loopback_is_refused(self):
        for host in ("0.0.0.0", "10.0.0.5", "::", "203.0.113.4"):
            why = self.api.startup_refusal(host, "", env={})
            self.assertIsNotNone(why, host)
            self.assertIn("API_TOKEN", why)

    def test_token_or_loopback_starts(self):
        self.assertIsNone(self.api.startup_refusal("0.0.0.0", "tok", env={}))
        self.assertIsNone(self.api.startup_refusal("127.0.0.1", "", env={}))
        self.assertIsNone(self.api.startup_refusal("::1", "", env={}))

    def test_explicit_opt_out_for_a_lab(self):
        self.assertIsNone(self.api.startup_refusal("0.0.0.0", "", env={"API_ALLOW_NO_TOKEN": "1"}))

    def test_config_file_name(self):
        self.assertEqual(self.api.config_file_path({"CONFIG_FILE": "/a.json"}), "/a.json")
        self.assertEqual(self.api.config_file_path({"CLOUD_PHONE_CONFIG": "/b.json"}), "/b.json")
        self.assertEqual(self.api.config_file_path({}), "/etc/cloud-phone/config.json")







if __name__ == "__main__":
    unittest.main()
