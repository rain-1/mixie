"""Corruption controls for the offline modular trace checker."""
import hashlib
import json
import unittest

from validate import validate


def fixture():
    def key(*parts):
        return hashlib.sha256(repr(parts).encode()).hexdigest()

    stock = key("stock")
    for round_no in range(4):
        for arm, (mode, group, modules, laws) in enumerate((
            ("a", "stock", 91, 6), ("shared", "shared", 94, 12),
            ("aa", "stock", 91, 6), ("isolated", "isolated", 93, 10),
        )):
            for stage, event in enumerate(("cold", "restart", "proof", "offsets", "common")):
                checks = {}
                clients = [("table", modules, laws, 1)]
                if mode == "isolated":
                    clients.append(("codec", 44, 2, 2))
                for name, size, count, stable_until in clients:
                    checks[name] = dict(
                        elaboration_ns=10, modules=size,
                        graph=key(group, name, 0 if stage <= stable_until else stage),
                        kernels={kernel: dict(cpu_ns=10, laws=count,
                                              signatures=stock if group == "stock" else key(group, name))
                                 for kernel in ("new", "proved")},
                    )
                ids, hits = {}, []
                if group != "stock":
                    ids = dict(Take=key("Take", stage == 4), Offsets=key("Offsets", max(stage - 2, 0)))
                    hits = [[], ["Take", "Offsets"], ["Take", "Offsets"], ["Take"], []][stage]
                yield dict(round=round_no, mode=mode, event=event, cpu=2 + (round_no + arm) % 4,
                           cpu_ns=100, wall_ns=110, prep_ns=10, rss_kib=1, ids=ids, hits=hits,
                           checks=checks, statements=stock)


def encode(rows):
    return [json.dumps(row) + "\n" for row in rows]


class ValidateTests(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(validate(encode(fixture())), 80)

    def test_bad_rows(self):
        for row, path, value, message in (
            (35, ("cpu",), 5, "CPU rotation"),
            (22, ("event",), "warm", "expected round"),
            (11, ("wall_ns",), True, "wall time"),
            (11, ("cpu_ns",), 1, "component CPU time"),
            (6, ("hits",), ["Take", "Take"], "source hits"),
            (6, ("ids", "Offsets"), "e" * 64, "source key"),
            (6, ("checks", "table", "modules"), 93, "graph size"),
            (7, ("checks", "table", "graph"), "z" * 64, "graph"),
            (6, ("checks", "table", "kernels", "proved", "signatures"), "e" * 64, "signature"),
            (17, ("checks", "codec", "kernels", "new", "laws"), 1, "law count"),
        ):
            with self.subTest(path=path):
                rows = list(fixture())
                target = rows[row]
                for field in path[:-1]:
                    target = target[field]
                target[path[-1]] = value
                with self.assertRaisesRegex(ValueError, message):
                    validate(encode(rows))

    def test_bad_archive(self):
        lines = encode(fixture())
        for archive, message in (
            (lines[:-1], "got 79"),
            (lines + lines[:1], "extra row"),
            (lines[:79] + ['{"broken":\n'], "line 80"),
            (lines[:79] + [lines[-1].rstrip()], "unterminated"),
            (['{"round":0,"round":0}\n'], "duplicate field"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                validate(archive)


if __name__ == "__main__":
    unittest.main()
