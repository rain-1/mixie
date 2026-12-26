"""Integration checks for refusal at the joint audit boundary."""

import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import live


class JointRefusalTest(unittest.TestCase):
    def setUp(self):
        fixture = os.environ.get("OANTT_REFUSAL_STORE")
        if not fixture:
            self.skipTest("set OANTT_REFUSAL_STORE to a verified warm live store")
        self.v = live.v
        scratch = tempfile.TemporaryDirectory(prefix="incremental-refusal-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.store = self.root / "state"
        shutil.copytree(fixture, self.store)
        self.before = {
            path.relative_to(self.store): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in self.store.rglob("*") if path.is_file()
        }
        self.assertTrue(self.before)

    def assert_refused(self, audit, failure, message):
        with patch.object(self.v, "audit", side_effect=audit) as checked, \
                patch.object(self.v, "command", side_effect=AssertionError("unexpected rebuild")) as build, \
                patch.object(self.v.cas, "publish", wraps=self.v.cas.publish) as publish:
            with self.assertRaisesRegex(failure, message):
                live.run(live.BASE, self.root / "work", self.store)
        checked.assert_called_once()
        build.assert_not_called()
        publish.assert_not_called()
        after = {
            path.relative_to(self.store): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in self.store.rglob("*") if path.is_file()
        }
        self.assertEqual(after, self.before)

    def test_failed_joint_audit_aborts_warm_verification(self):
        def fail_audit(cache, names, log):
            raise RuntimeError("injected joint checker failure")

        self.assert_refused(fail_audit, RuntimeError, "injected joint checker failure")

    def test_incomplete_audit_report_aborts_warm_verification(self):
        def incomplete_audit(cache, names, log):
            log.write_text("kernel: new\npassed\n")

        self.assert_refused(incomplete_audit, ValueError, "incomplete scale replay")

    def test_cache_changed_during_audit_aborts_before_reporting(self):
        def change_object(cache, names, log):
            path = next(cache.glob("*.oantt"))
            path.write_bytes(b"stale object")

        with patch.object(self.v.reporting, "read", wraps=self.v.reporting.read) as report:
            self.assert_refused(change_object, ValueError, "object SHA-256 differs")
        report.assert_not_called()


if __name__ == "__main__":
    unittest.main()
