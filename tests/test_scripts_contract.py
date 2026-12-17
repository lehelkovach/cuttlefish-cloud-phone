#!/usr/bin/env python3
"""Script contracts for the Cuttlefish host: help text, dry runs, CLI routing.

Offline: no KVM, no Cuttlefish tools, no OCI. Each test runs a script the way
a person would and checks what it promises, without side effects.
"""

import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd, timeout=30):
    env = os.environ.copy()
    env.pop("API_TOKEN", None)
    return subprocess.run(cmd, text=True, capture_output=True, env=env, timeout=timeout)


class ScriptContractTests(unittest.TestCase):
    def test_every_shell_script_parses(self):
        for script in sorted((ROOT / "scripts").glob("*.sh")):
            r = run(["bash", "-n", str(script)])
            self.assertEqual(r.returncode, 0, f"{script.name}: {r.stderr}")

    def test_installer_help_names_the_bridge_modes(self):
        r = run(["bash", str(ROOT / "scripts" / "install-cuttlefish-cloud-phone.sh"), "--help"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--bridge-mode", r.stdout)
        self.assertIn("clean", r.stdout)

    def test_deploy_help_offers_a_dry_run(self):
        r = run(["bash", str(ROOT / "scripts" / "deploy-cuttlefish-oci.sh"), "--help"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--dry-run", r.stdout)

    def test_bridge_help_offers_a_dry_run(self):
        r = run(["bash", str(ROOT / "scripts" / "cuttlefish-rtmp-bridge.sh"), "--help"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--dry-run", r.stdout)

    def test_create_golden_defaults_to_cuttlefish(self):
        text = (ROOT / "scripts" / "create-golden-image.sh").read_text()
        self.assertIn('PLATFORM="${3:-cuttlefish}"', text)

    def test_create_golden_rejects_unknown_platform(self):
        r = run(["bash", str(ROOT / "scripts" / "create-golden-image.sh"), "10.0.0.1", "img", "windows"])
        self.assertNotEqual(r.returncode, 0)


class CloudPhoneCliTests(unittest.TestCase):
    def test_unknown_command(self):
        r = run(["bash", str(ROOT / "cloud-phone"), "not-a-command"])
        self.assertEqual(r.returncode, 1)

    def test_help_lists_only_this_repos_commands(self):
        r = run(["bash", str(ROOT / "cloud-phone"), "--help"])
        out = r.stdout + r.stderr
        for cmd in ("deploy", "verify-ingest", "bridge-test", "obs-check", "api-run", "test"):
            self.assertIn(cmd, out)
        for gone in ("redroid-up", "gapps-install", "orchestrator-run", "deploy-fleet"):
            self.assertNotIn(gone, out, f"{gone} lives in another repo")

    def test_test_runner_lists_suites(self):
        r = run(["bash", str(ROOT / "scripts" / "run-tests.sh"), "--list"])
        self.assertEqual(r.returncode, 0, r.stderr)
        for suite in ("logging", "control-api", "rtmp-bridge", "ui-control"):
            self.assertIn(suite, r.stdout)

    def _plan(self, *args):
        r = run(["bash", str(ROOT / "scripts" / "run-tests.sh"), "--plan", *args])
        self.assertEqual(r.returncode, 0, r.stderr)
        return [line.strip() for line in r.stdout.splitlines() if line.strip()]

    def test_every_rung_names_existing_suites_and_together_cover_all(self):
        listed = {line.split()[0] for line in run(
            ["bash", str(ROOT / "scripts" / "run-tests.sh"), "--list"]).stdout.splitlines()
            if line.strip().endswith("(offline)")}
        covered = set()
        for rung in ("0", "1", "2"):
            plan = self._plan("--rung", rung)
            self.assertTrue(plan, f"rung {rung} selects nothing")
            self.assertTrue(set(plan) <= listed, f"rung {rung}: {set(plan) - listed} do not exist")
            covered |= set(plan)
        self.assertEqual(covered, listed, "a suite is on no rung")

    def test_plan_without_filter_is_every_suite(self):
        self.assertIn("rtmp-bridge", self._plan())
        self.assertEqual(self._plan("--suite", "logging"), ["logging"])


if __name__ == "__main__":
    unittest.main()
