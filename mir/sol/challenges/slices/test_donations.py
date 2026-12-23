"""Check the arena scan against the Spaced Donations Scheme entry."""

from pathlib import Path
import tempfile
import unittest

import bootstrap
from donations import generate_body

from fixtures import cases, MAX


class DonationsTest(unittest.TestCase):
    def test_native(self):
        limit = MAX
        slots, body = generate_body()
        with tempfile.TemporaryDirectory() as directory:
            scan = bootstrap.native(Path(directory), [(slots, None)], [body])
            for values, answer in cases("spaced"):
                for start in (0, 3, 16 - len(values)):
                    words = [limit] * 16
                    words[start:start + len(values)] = values
                    arena = (bootstrap.Word * len(words))(*words)
                    self.assertEqual(scan(arena, start, len(values)), answer, (start, values))
                    self.assertEqual(list(arena), words)

            words = [limit] * 65536
            words[-4:] = [limit - 1, 0, 0, 1]
            arena = (bootstrap.Word * len(words))(*words)
            self.assertEqual(scan(arena, 65532, 4), limit)
            self.assertEqual(scan(arena, 65536, 0), 0)
            self.assertEqual(list(arena), words)


if __name__ == "__main__":
    unittest.main()
