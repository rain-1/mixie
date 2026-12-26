"""Exercise the sealed-round lifecycle with synthetic files and tools."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import replay


class RoundTests(unittest.TestCase):
    def setUp(self):
        # The development workflow may set TMPDIR to a path inside the repository.
        temporary = tempfile.TemporaryDirectory(prefix="holdout9-test-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.custody = root / "custody"
        self.commitment = root / "commitment.json"
        self.freeze = root / "freeze.json"
        self.private = self.custody / "round-1.json"
        self.opened = self.custody / "round-1.opened.json"

        self.tools = {name: {"path": f"/synthetic/{name}", "sha256": sha}
                      for name, sha in replay.STOCK.items()}
        tools = patch.object(replay, "toolchain", return_value=self.tools)
        self.addCleanup(tools.stop)
        self.toolchain = tools.start()
        run = patch.object(replay, "replay", side_effect=self.synthetic_judgments)
        self.addCleanup(run.stop)
        self.run = run.start()
        with patch.object(replay.secrets, "token_hex", side_effect=("1" * 64, "2" * 64)):
            replay.seal(self.custody, self.commitment)
        self.sealed = replay.verify_commitment(self.commitment)
        argv = ["replay.py", "--commitment", str(self.commitment),
                "freeze", "round-1", str(self.freeze)]
        with patch("sys.argv", argv), contextlib.redirect_stdout(io.StringIO()):
            replay.main()
        self.run.reset_mock()

    @staticmethod
    def synthetic_judgments(cases, tools, private_root):
        return {name: {"synthetic": {"status": 0}} for name in cases}

    def open(self):
        return replay.open_round(self.commitment, self.sealed, "round-1",
                                 self.private, self.freeze)

    def test_consumed_before_replay_and_refuses_reuse(self):
        def verify_consumed(cases, tools, private_root):
            self.assertTrue(self.opened.is_file())
            return self.synthetic_judgments(cases, tools, private_root)

        self.run.side_effect = verify_consumed
        self.assertEqual(self.open(), self.sealed["splits"][1]["checks"])
        self.assertTrue(self.opened.exists())
        with self.assertRaises(FileExistsError):
            self.open()
        self.run.assert_called_once()

    def test_changed_candidate_before_open(self):
        self.toolchain.return_value = {}
        with self.assertRaisesRegex(ValueError, "Frozen executables changed"):
            self.open()
        self.assertFalse(self.opened.exists())
        self.run.assert_not_called()

    def test_modified_seed_consumes_round(self):
        original = replay.read(self.private)
        self.private.write_bytes(replay.canonical(original | {"seed": "3" * 64}))
        with self.assertRaisesRegex(ValueError, "Reserved input or stock judgment changed"):
            self.open()
        self.assertTrue(self.opened.exists())
        self.run.assert_not_called()

    def test_modified_stock_judgment_consumes_round(self):
        original = replay.read(self.private)
        changed = original["judgments"]
        next(iter(changed.values()))["synthetic"]["status"] = 1
        self.private.write_bytes(replay.canonical(original))
        with self.assertRaisesRegex(ValueError, "Reserved input or stock judgment changed"):
            self.open()
        self.assertTrue(self.opened.exists())
        self.run.assert_not_called()

    def test_differing_candidate_judgment_consumes_round(self):
        self.run.side_effect = None
        self.run.return_value = {}
        with self.assertRaisesRegex(ValueError, "Candidate judgment differs from stock"):
            self.open()
        self.assertTrue(self.opened.exists())

    def test_existing_commitment_is_preserved(self):
        original = self.commitment.read_bytes()
        another_custody = self.custody.with_name("another")
        with patch.object(replay.secrets, "token_hex", side_effect=("3" * 64, "4" * 64)):
            with self.assertRaises(FileExistsError):
                replay.seal(another_custody, self.commitment)
        self.assertEqual(self.commitment.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
