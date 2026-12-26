"""Replay a saved generator, check stage separation and exercise failure paths."""
from pathlib import Path
import tempfile
import unittest

import driver
from images import arithmetic, check_program, parse, syntax


class ImageTests(unittest.TestCase):
    def test_round_trip(self):
        for path in ("Generator", "Compilers", "Residuals"):
            for line in (driver.HERE / f"results/{path}.antt").read_text().splitlines():
                if " = " in line:
                    text = line.split(" = ")[1]
                    tree = parse(text)
                    check_program(tree)
                    self.assertEqual(syntax(tree), text)

    def test_incomplete_images(self):
        for text in ("", "bad", "num -1", "cell lit (num 1", "dyn dyn",
                     "other.dyn", "cell lit bad", "cell bad dyn", "cell dyn (dyn))"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse(text)
        for text in ("invalid", "st", "cell lift dyn", "cell loop st", "cell call dyn"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                check_program(parse(text))

    def test_no_printer_fallback(self):
        read = parse("cell call (cell (cell lit index) (cell (cell lit (num 1)) dyn))")
        self.assertEqual(arithmetic(read, ["b0", "b1"]), "b1")
        for t in (read, "dyn", ("loop", "dyn"), ("lit", "add")):
            with self.subTest(tree=t), self.assertRaises(ValueError):
                arithmetic(t, ["b0"])


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name) / "replay"
        driver.run(cls.work, replay=True)

    def test_stages(self):
        self.assertFalse((self.work / "bootstrap").exists())
        for stage, expected in {
            "generate": {"Machine", "Generator", "Clients"},
            "specialize": {"Machine", "Compilers"},
            "example": {"Machine", "Generator"},
        }.items():
            root = self.work / stage
            self.assertEqual({p.stem for p in (root / "src").glob("*.antt")}, expected | {"Lib"})
            self.assertFalse((root / "cache/SelfMix.Mix.oantt").exists())
        driver.compare(self.work)

    def test_new_static_inputs(self):
        compiler = driver.Compilers(self.work / "other", driver.HERE / "results")
        self.assertEqual(compiler.cursor(3, 5), "(p + 5 + 5 + 5)")
        names = [f"b{i}" for i in range(6)]
        self.assertEqual(compiler.word(names, 3, 2, 17), "b3 + 17 * (b4 + 0)")
        self.assertEqual(compiler.word(names, 0, 1, 100), "b0 + 0")
        with self.assertRaisesRegex(ValueError, "out-of-range"):
            compiler.word(names, 5, 2, 17)

    def test_warm_store_cannot_mask_failure(self):
        class Broken:
            def cursor(self, *args):
                raise ValueError("unavailable compiler")

            word = cursor

        stage = driver.verify.stage
        base = self.work / "warm"
        options = dict(cache=base / "cache", sources=base / "sources", event="cold",
                       staged=True, environment={"test": "warm"}, direct=True)
        _, first = stage.prepare(base / "one", **options)
        _, second = stage.prepare(base / "two", **options)
        self.assertEqual(first, [])
        self.assertCountEqual(second, ["Take", "Offsets"])
        with self.assertRaisesRegex(ValueError, "unavailable compiler"):
            stage.prepare(base / "three", reducer=Broken(), **options)

    def rejected(self, label, file, before, after, claim):
        root = self.work / label
        files = [self.work / f"proof/src/{m}.antt" for m in
                 ("Machine", "Mix", "Clients", "Generator", "Compilers", "Residuals", "Laws")]
        driver.workspace(root, files)
        path = root / f"src/{file}.antt"
        text = path.read_text()
        self.assertEqual(text.count(before), 1)
        path.write_text(text.replace(before, after))
        result = driver.command("antt", "check", "-j", "1", root / "src",
                                cache=root / "cache", status=1)
        self.assertIn(f"TypeMismatch: in `{claim}`", result.stdout + result.stderr)

    def test_corrupt_generator(self):
        image = (self.work / "export/Generator.antt").read_text().splitlines()[-1]
        self.rejected("identity", "Generator", image, "image = dyn", "export-law")

    def test_corrupt_compiler(self):
        code = (self.work / "export/Compilers.antt").read_text().split("cursor-code = ")[1].splitlines()[0]
        self.rejected("compiler", "Compilers", code, "dyn", "cursor-law")

    def test_corrupt_printer(self):
        self.rejected("arithmetic", "Laws", "num (p + 1", "num (p + 2", "printed-advance-code")


if __name__ == "__main__":
    unittest.main()
