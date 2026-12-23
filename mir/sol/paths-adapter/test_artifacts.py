"""Exercise both stale-file cases without editing a real production run."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check


class ArtifactTests(unittest.TestCase):
    def test_require_both_files_from_the_same_run(self):
        with tempfile.TemporaryDirectory() as work:
            binary, quote = Path(work) / "binary", Path(work) / "quotation"
            binary.write_bytes(b"mir")
            quote.write_bytes(b"code")
            with patch.object(check, "BINARY_SHA256", check.hashlib.sha256(b"mir").hexdigest()), \
                    patch.object(check, "QUOTE_SHA256", check.hashlib.sha256(b"code").hexdigest()):
                check.check_artifacts(binary, quote)
                for path in (binary, quote):
                    original = path.read_bytes()
                    path.write_bytes(original[:-1] + b"!")
                    with self.assertRaisesRegex(ValueError, path.name):
                        check.check_artifacts(binary, quote)
                    path.write_bytes(original)
