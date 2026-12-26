"""Integration tests for the cache across fresh Python and Chez processes."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from persistent import Definition, build
from store import Store


def diamond(k=2, d=3):
    return [
        Definition("result", "(lam xs (List Nat) (+ (app left xs) (app right xs)))",
                   ("left", "right"), "list"),
        Definition("left", "(lam xs (List Nat) (app leaf (suc (app total xs))))",
                   ("leaf", "total"), "list"),
        Definition("right", "(lam xs (List Nat) (* 2 (app leaf (app total xs))))",
                   ("leaf", "total"), "list"),
        Definition("leaf", f"(lam n Nat (+ n {k}))"),
        Definition("total", "(lam xs (List Nat) (fold 0 (lam x Nat (lam a Nat (+ x a))) xs))",
                   domain="list"),
        Definition("disconnected", f"(lam n Nat (* n {d}))"),
    ]


def child():
    request = json.load(sys.stdin)
    for definition in request["definitions"]:
        definition["imports"] = tuple(definition["imports"])
    store = Store(Path(request["root"]), **request["limits"])
    print(json.dumps(build([Definition(**d) for d in request["definitions"]],
                           request["queries"], store, environment=request["environment"])))


class PersistentTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)
        self.root = self.directory / "cache"

    def run_build(self, definitions=None, queries=None, *, root=None, environment="first",
                  error=None, **limits):
        definitions = diamond() if definitions is None else definitions
        queries = [("result", [2, 4]), ("result", []), ("leaf", 5),
                   ("disconnected", 5)] if queries is None else queries
        proc = subprocess.run(
            [sys.executable, "-B", __file__, "child"],
            input=json.dumps(dict(definitions=[vars(d) for d in definitions],
                                  queries=queries, limits=limits, environment=environment,
                                  root=str(self.root if root is None else root))),
            text=True, capture_output=True, timeout=130,
        )
        if error is not None:
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(error, proc.stderr)
            return
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def check_status(self, report, *, misses=(), rejected=()):
        expected = {name: "hit" for name in report}
        expected.update(dict.fromkeys(misses, "miss"))
        expected.update(dict.fromkeys(rejected, "rejected"))
        self.assertEqual({name: row["status"] for name, row in report.items()}, expected)
        for row in report.values():
            self.assertGreater(row["size"], 0)
            if row["status"] == "hit":
                self.assertEqual(row["compile_ns"], 0)

    def test_graph_edits_and_cold_artifact_identity(self):
        answers, cold = self.run_build()
        self.assertEqual(answers, [25, 7, 7, 15])
        self.assertEqual(set(cold), {d.name for d in diamond()})
        self.check_status(cold, misses=cold)
        self.assertTrue(all(row["saved"] for row in cold.values()))
        other_root = self.directory / "other"
        self.assertEqual(self.run_build(root=other_root)[0], answers)
        for row in cold.values():
            self.assertEqual((self.root / row["key"]).read_bytes(),
                             (other_root / row["key"]).read_bytes())
        for definitions in (diamond(), list(reversed(diamond()))):
            repeated, report = self.run_build(definitions)
            self.assertEqual(repeated, answers)
            self.check_status(report)
            self.assertEqual({name: row["key"] for name, row in report.items()},
                             {name: row["key"] for name, row in cold.items()})
        reordered = diamond()
        reordered[0] = replace(reordered[0], imports=("right", "left"))
        repeated, report = self.run_build(reordered)
        self.assertEqual(repeated, answers)
        self.check_status(report, misses=["result"])
        edited, report = self.run_build(diamond(k=8))
        self.assertEqual(edited, [43, 25, 13, 15])
        self.check_status(report, misses=["leaf", "left", "right", "result"])
        separated, report = self.run_build(diamond(k=8, d=7))
        self.assertEqual(separated, [43, 25, 13, 35])
        self.check_status(report, misses=["disconnected"])
        restored, report = self.run_build()
        self.assertEqual(restored, answers)
        self.check_status(report)

    def test_environment_and_provenance(self):
        answers, baseline = self.run_build()
        changed, report = self.run_build(environment="second")
        self.assertEqual(changed, answers)
        self.check_status(report, misses=baseline)
        self.assertTrue(all(report[name]["key"] != row["key"] for name, row in baseline.items()))
        edited = diamond()
        edited[3] = replace(edited[3], provenance="new dependency declaration")
        changed, report = self.run_build(edited)
        self.assertEqual(changed, answers)
        self.check_status(report, misses=["leaf", "left", "right", "result"])

    def test_validly_checksummed_invalid_residual_is_repaired(self):
        answers, report = self.run_build()
        store = Store(self.root)
        key = report["leaf"]["key"]
        original = store.get(key)
        self.assertIn(b"(quote 2)", original)
        for payload in (original.replace(b"(quote 2)", b"(quote 9)"),
                        original + b"(error 'unexpected-evaluation)\n",
                        b"(",
                        b"(error 'unexpected-evaluation)"):
            with self.subTest(payload=payload):
                self.assertTrue(store.put(key, payload))
                self.assertEqual(store.get(key), payload)
                repaired, report = self.run_build()
                self.assertEqual(repaired, answers)
                self.check_status(report, rejected=["leaf"])
                self.assertTrue(report["leaf"]["saved"])
                self.assertEqual(store.get(key), original)
        self.check_status(self.run_build()[1])

    def test_storage_refusal_falls_back_to_cold(self):
        expected, _ = self.run_build()
        obstructed = self.directory / "file"
        obstructed.write_bytes(b"keep")
        tiny = self.directory / "tiny"
        for root, limits in ((obstructed, {}), (tiny, {"max_bytes": 1}),
                             (tiny, {"max_entries": 0})):
            for _ in range(2):
                answers, report = self.run_build(root=root, **limits)
                self.assertEqual(answers, expected)
                self.check_status(report, misses=report)
                self.assertTrue(all(row["saved"] is False for row in report.values()))
        self.assertEqual(obstructed.read_bytes(), b"keep")

    def test_failed_build_keeps_existing_entries_and_publishes_nothing(self):
        answers, _ = self.run_build()
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        cycle = diamond()
        cycle[3] = replace(cycle[3], imports=("left",))
        self.run_build(cycle, error="cycle")
        missing = diamond()
        missing[3] = replace(missing[3], imports=("missing",))
        self.run_build(missing, error="missing import")
        invalid = diamond(k=8)
        invalid[-1] = replace(invalid[-1], source="(lam n Nat Nat)")
        self.run_build(invalid, error="module signature mismatch")
        invalid[-1] = replace(invalid[-1], source="(lam n Nat n) (lam n Nat 1)")
        self.run_build(invalid, error="expected exactly one datum")
        self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir()}, before)
        restored, report = self.run_build()
        self.assertEqual(restored, answers)
        self.check_status(report)
        changed, report = self.run_build(diamond(k=8))
        self.assertEqual(changed, [43, 25, 13, 15])
        self.check_status(report, misses=["leaf", "left", "right", "result"])

    def test_hundred_node_chain(self):
        chain = [Definition("m0", "(lam n Nat (+ n 10))")]
        for i in range(1, 100):
            dependency = f"m{i - 1}"
            chain.append(Definition(f"m{i}", f"(lam n Nat (suc (app {dependency} n)))",
                                    (dependency,)))
        queries = [("m0", 7), ("m99", 7)]
        for cold in (True, False):
            answers, report = self.run_build(list(reversed(chain)), queries)
            self.assertEqual(answers, [17, 116])
            self.assertEqual(len(report), 100)
            self.check_status(report, misses=report if cold else ())


if __name__ == "__main__":
    if sys.argv[1:] == ["child"]:
        child()
    else:
        unittest.main()
