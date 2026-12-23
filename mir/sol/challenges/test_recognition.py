"""Structural recurrence recognition tests."""

import unittest

from recurrence import WORD, recognize


def copy(slot):
    return "copy", str(slot)


def constant(value):
    return "constant", WORD, str(value)


def guard(index, seed, reverse=False):
    a, b = copy(1), constant(index)
    return [
        ("assign", "3", ("binary", "eq", WORD, b, a) if reverse else ("binary", "eq", WORD, a, b)),
        ("cond", copy(3), ("seq", ("return", constant(seed)), "skip"), "skip"),
    ]


def shift(dst, offset):
    return "assign", str(dst), ("binary", ("sub", "wrapping"), WORD, copy(1), constant(offset))


def call(dst, src):
    return "call", str(dst), ("function", "0", "[]"), [copy(0), copy(src), constant(0)]


def add(dst, a, b):
    return "assign", str(dst), ("binary", ("add", "wrapping"), WORD, copy(a), copy(b))


class RecognitionTest(unittest.TestCase):
    def setUp(self):
        self.body = [
            *guard(1, 23, reverse=True), *guard(0, 7),
            shift(5, 2), shift(6, 1), call(7, 5), call(8, 6), add(9, 8, 7),
            ("return", copy(9)),
        ]

    def test_seed_values_and_guard_order(self):
        self.assertEqual(recognize(self.body), (7, 23))

    def test_three_terms(self):
        body = [
            *self.body[:4], *guard(2, 51), *self.body[4:-1],
            shift(10, 3), call(11, 10), add(12, 11, 9), ("return", copy(12)),
        ]
        self.assertEqual(recognize(body), (7, 23, 51))

    def test_rejects_near_misses(self):
        cases = {
            "unsupported width": [*guard(0, 7), shift(5, 1), call(6, 5), ("return", copy(6))],
            "missing guard": self.body[2:],
            "duplicate guard": [*guard(0, 7), *self.body[2:]],
            "seed outside u64": [*guard(1, 1 << 64), *self.body[2:]],
            "no decrease": [*self.body[:4], shift(5, 0), *self.body[5:]],
            "underflow": [*self.body[:4], shift(5, 3), *self.body[5:]],
            "duplicate offset": [*self.body[:4], shift(5, 1), *self.body[5:]],
            "dead definition": [*self.body[:-1], shift(10, 1), self.body[-1]],
            "reused definition": [*self.body[:8], add(9, 8, 8), self.body[-1]],
            "overwritten definition": [*self.body[:8], add(8, 8, 7), ("return", copy(8))],
            "foreign call": [
                *self.body[:6],
                ("call", "7", ("function", "1", "[]"), [copy(0), copy(5), constant(0)]),
                *self.body[7:],
            ],
        }
        for label, body in cases.items():
            with self.subTest(label=label):
                self.assertIsNone(recognize(body))


if __name__ == "__main__":
    unittest.main()
