"""Check the generated rolling arena syntax and its native behavior."""

import os
from pathlib import Path
import tempfile
import unittest

import backend
import bootstrap
import reflect
from compile import HEADER
from generate import generate, generate_body


class GenerateTest(unittest.TestCase):
    def test_native(self):
        for seeds in ((1, 1), (1, 1, 2), (7, 23), (2**64 - 1, 3, 5)):
            with self.subTest(seeds=seeds), tempfile.TemporaryDirectory() as directory:
                dest = Path(directory)
                slots, body = generate_body(seeds)
                env = dict(os.environ)
                env.setdefault("ANTT_CACHE_DIR", str(dest / "cache"))
                lib = reflect.prepare(dest, HEADER + """
use Mixer.MIRFront as Front
use Mixer.ReflectCheck as Check
from std.Option use none, some

abbrev source : List Function
source = """ + generate(seeds) + """
abbrev program : Pipeline.Module
program = elim (Front.recover source) [ some ps ↦ ps | none ↦ [] ]

pub recognized : Front.recover source ≡ some program
recognized = refl

pub checked : Check.valid program ≡ true
checked = refl

pub exact : Pipeline.compiled program ≡ source
exact = refl

abbrev pub bodies : List Body
bodies = map (λ f. f.body) source
""", env)
                trees = backend.decode(reflect.normal(lib, "bodies", env))
                self.assertEqual(trees, [body])
                residual = bootstrap.native(dest, [(slots, None)], trees)
                arena = (bootstrap.Word * 16)(*range(16))
                expected = list(seeds)
                for n in range(100):
                    if n >= len(seeds):
                        expected.append(sum(expected[-len(seeds):]) % 2**64)
                    self.assertEqual(residual(arena, n, 123), expected[n], n)
                self.assertEqual(list(arena), list(range(16)))

    def test_invalid_seeds(self):
        for seeds in ((), (1,), (1, 2, 3, 4), (True, 1), (-1, 1), (0, 2**64)):
            with self.subTest(seeds=seeds), self.assertRaises(ValueError):
                generate(seeds)


if __name__ == "__main__":
    unittest.main()
