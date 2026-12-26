import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class ReportTest(unittest.TestCase):
    def run_report(self, *args, seed="1"):
        return subprocess.run(
            [sys.executable, "-B", HERE / "report.py", *args],
            capture_output=True, env={**os.environ, "PYTHONHASHSEED": seed},
        )

    def test_deterministic_and_current(self):
        expected = (HERE / "results.md").read_bytes()
        for seed in ("1", "2"):
            result = self.run_report(seed=seed)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, expected)

    def test_missing_and_malformed_archives(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            bad = directory / "bad.json"
            for flag, path in (("--table", bad), ("--profile9", directory)):
                result = self.run_report(flag, path)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b"invalid archive:", result.stderr)
                self.assertEqual(result.stdout, b"")
            bad.write_text("{broken")
            (directory / "phases.jsonl").write_text('{"kind":"sample"}\n')
            for flag, path in (("--table", bad), ("--profile9", directory)):
                result = self.run_report(flag, path)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b"invalid archive:", result.stderr)
                self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
